"""通用抓取原语：RSS/Atom、JSON API、网页正文提取。

借鉴 trafilatura（正文抽取 benchmark 最佳）与 ai-news-brief 的三级抓取降级。
所有网络调用带超时与重试，失败不影响其它信源。
"""
from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import feedparser
import httpx

from .. import config

log = logging.getLogger("fetcher")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0 Safari/537.36")

_bili_sem: "asyncio.Semaphore | None" = None


def _bili_semaphore() -> "asyncio.Semaphore":
    """Bilibili 并发限流：人物较多时避免触发风控。"""
    global _bili_sem
    if _bili_sem is None:
        _bili_sem = asyncio.Semaphore(4)
    return _bili_sem


def _http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=config.HTTP_TIMEOUT,
        follow_redirects=True,
        headers={"User-Agent": UA, "Accept": "*/*"},
    )


def _parse_date(entry: dict) -> str | None:
    for key in ("published_parsed", "updated_parsed"):
        tp = entry.get(key)
        if tp:
            try:
                return datetime(*tp[:6], tzinfo=timezone.utc).isoformat(timespec="seconds")
            except Exception:
                pass
    raw = entry.get("published") or entry.get("updated")
    if raw:
        try:
            return parsedate_to_datetime(raw).isoformat(timespec="seconds")
        except Exception:
            return raw
    return None


def _clean_html(html: str) -> str:
    """正文提取：优先 trafilatura，失败退回简单去标签。"""
    if not html:
        return ""
    try:
        import trafilatura
        text = trafilatura.extract(html, include_comments=False, include_tables=False) or ""
        if text.strip():
            return text[: config.MAX_CONTENT_CHARS]
    except Exception as e:  # noqa: BLE001
        log.debug("trafilatura 失败，回退正则: %s", e)
    import re
    text = re.sub(r"<script[\s\S]*?</script>", " ", html, flags=re.I)
    text = re.sub(r"<style[\s\S]*?</style>", " ", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[: config.MAX_CONTENT_CHARS]


async def fetch_rss(url: str, limit: int = None) -> list[dict[str, Any]]:
    """抓取 RSS/Atom，返回标准化条目列表。"""
    limit = limit or config.MAX_ARTICLES_PER_SOURCE
    async with _http_client() as client:
        for attempt in range(config.HTTP_RETRIES + 1):
            try:
                resp = await client.get(url)
                resp.raise_for_status()
                feed = feedparser.parse(resp.content)
                items = []
                for entry in feed.entries[:limit]:
                    title = (entry.get("title") or "").strip()
                    link = (entry.get("link") or "").strip()
                    if not title or not link:
                        continue
                    summary_raw = entry.get("summary") or entry.get("description") or ""
                    content = _clean_html(entry.get("content", [{}])[0].get("value", "") if entry.get("content") else summary_raw)
                    items.append({
                        "title": title,
                        "url": link,
                        "published_at": _parse_date(entry),
                        "content": content or summary_raw[: config.MAX_CONTENT_CHARS],
                        "author": entry.get("author", ""),
                    })
                return items
            except Exception as e:  # noqa: BLE001
                log.warning("RSS 抓取失败 %s (第%d次): %s", url, attempt + 1, e)
                if attempt < config.HTTP_RETRIES:
                    await asyncio.sleep(1.5 * (attempt + 1))
        return []


async def fetch_json(url: str, headers: dict = None) -> Any:
    async with _http_client() as client:
        for attempt in range(config.HTTP_RETRIES + 1):
            try:
                h = dict(headers or {})
                resp = await client.get(url, headers=h)
                resp.raise_for_status()
                return resp.json()
            except Exception as e:  # noqa: BLE001
                log.warning("JSON 抓取失败 %s (第%d次): %s", url, attempt + 1, e)
                if attempt < config.HTTP_RETRIES:
                    await asyncio.sleep(1.5 * (attempt + 1))
        return None


async def fetch_github(kind: str) -> list[dict[str, Any]]:
    """GitHub 官方 API：高星榜 / 近期高增长工具。"""
    headers = {"Accept": "application/vnd.github+json"}
    if config.GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {config.GITHUB_TOKEN}"
    if kind == "top":
        q = "stars:>50000"
        sort = "stars"
    elif kind == "trending":
        # 近 30 天创建的仓库按星排序，近似「高增长」（日期动态，避免写死过期）
        since = (datetime.now(timezone.utc) - timedelta(days=30)).strftime("%Y-%m-%d")
        q = f"stars:>500 pushed:>{since}"
        sort = "stars"
    else:
        q, sort = "stars:>10000", "stars"
    url = f"https://api.github.com/search/repositories?q={q}&sort={sort}&order=desc&per_page=25"
    data = await fetch_json(url, headers)
    if not data or "items" not in data:
        return []
    items = []
    for repo in data["items"]:
        desc = repo.get("description") or ""
        items.append({
            "title": f"{repo['full_name']}  ⭐{repo['stargazers_count']:,}",
            "url": repo["html_url"],
            "published_at": repo.get("pushed_at"),
            "content": (
                f"项目：{repo['full_name']}\n"
                f"语言：{repo.get('language') or '-'}\n"
                f"Stars：{repo['stargazers_count']:,}\n"
                f"Forks：{repo.get('forks_count', 0):,}\n"
                f"描述：{desc}\n"
                f"Topics：{', '.join(repo.get('topics', [])[:10])}"
            ),
            "author": repo.get("owner", {}).get("login", ""),
        })
    return items


async def fetch_hf_papers(url: str) -> list[dict[str, Any]]:
    """HuggingFace Daily Papers JSON → 标准化条目（含点赞热度信号）。"""
    data = await fetch_json(url)
    if not isinstance(data, list):
        return []
    items = []
    for p in data[: config.MAX_ARTICLES_PER_SOURCE]:
        paper = p.get("paper", {})
        title = paper.get("title") or ""
        pid = paper.get("id") or ""
        if not title:
            continue
        upvotes = int(p.get("upvotes") or p.get("numUpvotes") or 0)
        link = f"https://huggingface.co/papers/{pid}" if pid else ""
        heat = f"  🔥{upvotes}" if upvotes else ""
        items.append({
            "title": title + heat,
            "url": link,
            "published_at": paper.get("publishedAt"),
            "content": (paper.get("summary") or "")[: config.MAX_CONTENT_CHARS],
            "author": ", ".join(a.get("name", "") for a in paper.get("authors", [])[:5]),
            "heat": upvotes,
        })
    return items


_ARXIV_ID_RE = re.compile(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})")


def _arxiv_id_from_link(link: str) -> str:
    m = _ARXIV_ID_RE.search(link or "")
    return m.group(1) if m else ""


async def _semantic_scholar_citations(arxiv_ids: list[str]) -> dict[str, int]:
    """Semantic Scholar 批量查询引用数（热度信号）。失败返回空，不影响主流程。"""
    ids = [i for i in arxiv_ids if i]
    if not ids:
        return {}
    url = "https://api.semanticscholar.org/graph/v1/paper/batch"
    params = {"fields": "externalIds,citationCount"}
    try:
        async with _http_client() as client:
            resp = await client.post(url, params=params, json={"ids": [f"arXiv:{i}" for i in ids]})
            resp.raise_for_status()
            data = resp.json()
    except Exception as e:  # noqa: BLE001
        log.warning("Semantic Scholar 引用查询失败: %s", e)
        return {}
    out: dict[str, int] = {}
    for paper, aid in zip(data or [], ids):
        if isinstance(paper, dict) and isinstance(paper.get("citationCount"), (int, float)):
            out[aid] = int(paper["citationCount"])
        else:
            out[aid] = 0
    return out


async def fetch_arxiv(category: str) -> list[dict[str, Any]]:
    """arXiv API 抓取最新论文，并用 Semantic Scholar 补充引用数（热度信号）。"""
    query = (
        "https://export.arxiv.org/api/query?"
        f"search_query=cat:{category}&sortBy=submittedDate&sortOrder=descending"
        f"&max_results={config.MAX_ARTICLES_PER_SOURCE}"
    )
    try:
        async with _http_client() as client:
            resp = await client.get(query)
            resp.raise_for_status()
            feed = feedparser.parse(resp.content)
    except Exception as e:  # noqa: BLE001
        log.warning("arXiv API 抓取失败 %s: %s", category, e)
        return []
    papers: list[dict[str, Any]] = []
    for e in feed.entries:
        link = (e.get("link") or "").strip()
        title = (e.get("title") or "").strip()
        if not title or not link:
            continue
        summary = e.get("summary") or e.get("description") or ""
        papers.append({
            "arxiv_id": _arxiv_id_from_link(link),
            "title": title,
            "url": link,
            "published_at": _parse_date(e),
            "content": (summary or "")[: config.MAX_CONTENT_CHARS],
            "author": ", ".join(a.get("name", "") for a in e.get("authors", [])[:5]),
        })
    citations = await _semantic_scholar_citations([p["arxiv_id"] for p in papers])
    for p in papers:
        cit = citations.get(p["arxiv_id"], 0)
        p["heat"] = cit
        if cit:
            p["title"] = f"{p['title']}  📊{cit}"
    return papers


async def fetch_youtube(query: str) -> list[dict[str, Any]]:
    """YouTube Data API 搜索人物访谈/播客视频（近 90 天、高播放优先）。需 YOUTUBE_API_KEY。"""
    if not config.YOUTUBE_API_KEY:
        return []
    since = (datetime.now(timezone.utc) - timedelta(days=90)).strftime("%Y-%m-%dT%H:%M:%SZ")
    async with _http_client() as client:
        try:
            resp = await client.get(
                "https://www.googleapis.com/youtube/v3/search",
                params={"part": "snippet", "q": query, "type": "video",
                        "maxResults": 12, "order": "viewCount", "publishedAfter": since,
                        "key": config.YOUTUBE_API_KEY},
            )
            resp.raise_for_status()
            items = resp.json().get("items", [])
            ids = [it["id"]["videoId"] for it in items if "videoId" in it.get("id", {})]
            if not ids:
                return []
            resp2 = await client.get(
                "https://www.googleapis.com/youtube/v3/videos",
                params={"part": "statistics,snippet", "id": ",".join(ids),
                        "key": config.YOUTUBE_API_KEY},
            )
            resp2.raise_for_status()
            vmap = {v["id"]: v for v in resp2.json().get("items", [])}
        except Exception as e:  # noqa: BLE001
            log.warning("YouTube 抓取失败 %s: %s", query, e)
            return []
    out: list[dict[str, Any]] = []
    for it in items:
        vid = it.get("id", {}).get("videoId", "")
        sn = it.get("snippet", {})
        title = (sn.get("title") or "").strip()
        if not title or not vid:
            continue
        v = vmap.get(vid, {})
        views = int(v.get("statistics", {}).get("viewCount", 0) or 0)
        published = sn.get("publishedAt", "")
        desc = (sn.get("description") or "")[: config.MAX_CONTENT_CHARS]
        out.append({
            "title": title + (f"  👁{views:,}" if views else ""),
            "url": f"https://www.youtube.com/watch?v={vid}",
            "published_at": published,
            "content": desc,
            "author": sn.get("channelTitle", ""),
            "heat": views,
        })
    return out


async def fetch_bilibili(query: str) -> list[dict[str, Any]]:
    """Bilibili 搜索人物访谈/播客视频（高播放优先，近 180 天）。"""
    try:
        from bilibili_api import search as bili_search
    except ImportError:
        log.warning("未安装 bilibili-api-python，跳过 Bilibili 抓取")
        return []
    now_ts = int(datetime.now(timezone.utc).timestamp())
    since_ts = now_ts - 180 * 86400
    async with _bili_semaphore():
        try:
            result = await bili_search.search(query, page=1)
        except Exception as e:  # noqa: BLE001
            log.warning("Bilibili 搜索失败 %s: %s", query, e)
            return []
    out: list[dict[str, Any]] = []
    for group in (result or {}).get("result", []) if isinstance(result, dict) else []:
        if not isinstance(group, dict) or group.get("result_type") != "video":
            continue
        for v in group.get("data", []) if isinstance(group.get("data"), list) else []:
            if not isinstance(v, dict):
                continue
            title = re.sub(r"<[^>]+>", "", v.get("title") or "").strip()
            bvid = v.get("bvid") or ""
            if not title or not bvid:
                continue
            plays = int(v.get("play", 0) or 0)
            pubdate = int(v.get("pubdate", 0) or 0)
            if pubdate and pubdate < since_ts:
                continue  # 过滤过旧视频（时效性）
            published = (datetime.fromtimestamp(pubdate, tz=timezone.utc).isoformat(timespec="seconds")
                         if pubdate else None)
            out.append({
                "title": title + (f"  ▶{plays:,}" if plays else ""),
                "url": f"https://www.bilibili.com/video/{bvid}",
                "published_at": published,
                "content": (v.get("description") or "")[: config.MAX_CONTENT_CHARS],
                "author": v.get("author") or "",
                "heat": plays,
            })
    # 按播放量倒序（高播放优先）
    out.sort(key=lambda x: x["heat"], reverse=True)
    return out
