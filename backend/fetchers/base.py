"""通用抓取原语：RSS/Atom、JSON API、网页正文提取。

借鉴 trafilatura（正文抽取 benchmark 最佳）与 ai-news-brief 的三级抓取降级。
所有网络调用带超时与重试，失败不影响其它信源。
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import feedparser
import httpx

from .. import config

log = logging.getLogger("fetcher")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0 Safari/537.36")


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
        })
    return items
