"""联网搜索：为「AI 对话」补充板块之外的最新信息。

复用两个 GitHub 开源项目：
  - ddgs（deedy5/duckduckgo_search，MIT）：DuckDuckGo 搜索，免 API Key；
  - trafilatura（adbar/trafilatura，Apache-2.0）：抓取结果页正文，让 AI 基于真实网页内容作答，
    而不是只看一行摘要，从而提升准确率。

可靠性：DuckDuckGo 在部分网络下不可达，此时自动回退到 Bing 网页搜索 RSS（免 Key、覆盖广）。
所有网络调用都带超时，搜索失败时静默降级，不影响「仅基于板块资讯」的原有回答能力。
"""
from __future__ import annotations

import asyncio
import html as _html
import logging
import re
import time
import urllib.parse

import feedparser
import httpx

from . import config
from . import source_credibility

log = logging.getLogger("websearch")

# ddgs 在部分网络（如中国大陆）会全引擎超时并在 INFO 级别刷屏；压掉它的日志噪音。
# 是否启用 ddgs 由 config.WEBSEARCH_DDGS_ENABLED 控制（默认关，走 Bing RSS）。
logging.getLogger("ddgs").setLevel(logging.CRITICAL)
logging.getLogger("ddgs.ddgs").setLevel(logging.CRITICAL)

# 搜索结果内存缓存（TTL 10 分钟），重复问题秒回
_SEARCH_CACHE: dict[str, tuple[float, list[dict]]] = {}
_SEARCH_CACHE_TTL = 600.0

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0 Safari/537.36")

_TAG = re.compile(r"<[^>]+>")
# 去除问题里的口语化指令/承接前缀，避免污染搜索词
_FILLERS = [
    re.compile(r"^\s*(联网|在线|实时)?(帮我|请|麻烦|你)?(搜索|查一查|搜一搜|查查|搜|找找|查|找|想想|说说|讲讲|聊聊)(一下|下)?[:：\s]*"),
    re.compile(r"^\s*(那么|那|请问|我想问|想问下|想问|麻烦问下|请问下|顺便问下|那个|我想知道|我想了解|帮我看看|顺便|另外)[\s:：，,]*"),
]


def _clean_query(query: str) -> str:
    q = (query or "").strip()
    for _ in range(5):
        new = q
        for pat in _FILLERS:
            new = pat.sub("", new).strip()
        if new == q:
            break
        q = new
    return q


def _prepare_query(query: str) -> str:
    """术语内部连字符（如「GPT-4」「杨-米尔斯」）会被搜索引擎当作 NOT 排除符，
    只给连字符所在的那个词加引号（而不是整个查询），避免过度限制召回。
    """
    q = _clean_query(query or "")
    q = re.sub(r"[^\s\"'\-–]+[-–][^\s\"'\-–]+",
               lambda m: '"' + m.group(0).replace('"', '').replace('“', '').replace('”', '') + '"',
               q)
    return q


def _clean(s: str) -> str:
    s = _TAG.sub(" ", s or "")
    s = _html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def _search_ddgs(query: str, max_results: int) -> list[dict]:
    from ddgs import DDGS
    out: list[dict] = []
    with DDGS() as d:
        for r in d.text(query, max_results=max_results):
            href = (r.get("href") or "").strip()
            if not href:
                continue
            out.append({
                "title": (r.get("title") or "").strip(),
                "url": href,
                "snippet": _clean(r.get("body") or ""),
            })
    return out


def _search_bing(query: str, max_results: int) -> list[dict]:
    url = f"https://www.bing.com/search?q={urllib.parse.quote(query)}&format=rss&count={max_results}"
    resp = httpx.get(url, timeout=10, follow_redirects=True,
                     headers={"User-Agent": UA, "Accept": "*/*"})
    resp.raise_for_status()
    feed = feedparser.parse(resp.content)
    out: list[dict] = []
    for e in feed.entries[:max_results]:
        link = (e.get("link") or "").strip()
        if not link:
            continue
        out.append({
            "title": (e.get("title") or "").strip(),
            "url": link,
            "snippet": _clean(e.get("description") or e.get("summary") or ""),
        })
    return out


def _fetch_text(url: str) -> str:
    """抓取结果页正文（trafilatura），失败返回空串。"""
    try:
        import trafilatura
        resp = httpx.get(url, timeout=10, follow_redirects=True,
                         headers={"User-Agent": UA, "Accept": "*/*"})
        text = trafilatura.extract(resp.content) or trafilatura.extract(resp.text) or ""
        return _clean(text)[:1200]
    except Exception:  # noqa: BLE001
        return ""


async def _run(fn, *args, timeout: float):
    """在子线程执行阻塞调用，带超时；异常/超时返回 None。"""
    try:
        return await asyncio.wait_for(asyncio.to_thread(fn, *args), timeout)
    except Exception:  # noqa: BLE001
        return None


async def search_web(query: str, max_results: int = 6, enrich_top: int = 2) -> list[dict]:
    """联网搜索并补全正文。返回 [{title, url, snippet, excerpt}]，失败返回 []。

    - 两个后端并行尝试，谁的可用用谁，避免单后端超时拖慢整体；
    - 仅对摘要过短的结果抓正文（提升准确率同时控制耗时）。
    """
    q = _prepare_query(query or "")
    if not q:
        return []

    cache_key = f"{q}|{max_results}|{enrich_top}"
    _now = time.time()
    _hit = _SEARCH_CACHE.get(cache_key)
    if _hit and _now - _hit[0] < _SEARCH_CACHE_TTL:
        return _hit[1]

    if config.WEBSEARCH_DDGS_ENABLED:
        ddgs_res, bing_res = await asyncio.gather(
            _run(_search_ddgs, q, max_results, timeout=4),
            _run(_search_bing, q, max_results, timeout=7),
        )
        merged = (bing_res or []) + (ddgs_res or [])   # Bing 优先
    else:
        merged = (await _run(_search_bing, q, max_results, timeout=8)) or []

    results: list[dict] = []
    seen: set[str] = set()
    for r in merged:
        u = r.get("url", "")
        if u in seen:
            continue
        seen.add(u)
        results.append(r)
        if len(results) >= max_results:
            break
    if not results:
        return []

    enrich_items = [r for r in results[:enrich_top] if len(r.get("snippet") or "") < 60]
    if enrich_items:
        texts = await asyncio.gather(
            *(_run(_fetch_text, r["url"], timeout=6) for r in enrich_items)
        )
        for r, t in zip(enrich_items, texts):
            if isinstance(t, str) and t:
                r["excerpt"] = t
    # 附上来源可信度（本地规则评分，零 token），供 AI 参考与前端展示
    for r in results:
        r["credibility"] = source_credibility.score_source(r.get("url", ""), r.get("title", ""))
    _SEARCH_CACHE[cache_key] = (time.time(), results)
    if len(_SEARCH_CACHE) > 200:
        oldest = min(_SEARCH_CACHE, key=lambda k: _SEARCH_CACHE[k][0])
        _SEARCH_CACHE.pop(oldest, None)
    return results
