"""板块抓取编排：按信源类型调度，去重后入库，返回本轮新增条目。"""
from __future__ import annotations

import asyncio
import logging

from .. import config, db, dedup
from . import base

log = logging.getLogger("sources")


async def _fetch_source(src: dict) -> list[dict]:
    """按 type 分发到具体抓取原语。"""
    typ = src["type"]
    if typ == "rss":
        return await base.fetch_rss(src["url"])
    if typ == "github":
        return await base.fetch_github(src["url"])
    if typ == "arxiv":
        return await base.fetch_arxiv(src["url"])
    if typ == "youtube":
        return await base.fetch_youtube(src["url"])
    if typ == "bilibili":
        return await base.fetch_bilibili(src["url"], src.get("person", ""))
    if typ == "api" and "huggingface" in src["url"]:
        return await base.fetch_hf_papers(src["url"])
    log.warning("未知信源类型: %s (%s)", typ, src["id"])
    return []


async def refresh_board(board_id: str) -> dict:
    """刷新单个板块：抓取 → 去重 → 入库。返回统计信息。"""
    if board_id not in config.BOARD_IDS:
        return {"error": "未知板块", "board_id": board_id}

    sources = config.sources_for(board_id)
    # 取近 7 天指纹作为去重基准（随抓取滚动更新）
    existing = db.get_candidates_for_sim(board_id, days=7)

    results = await asyncio.gather(
        *(_fetch_source(s) for s in sources),
        return_exceptions=True,
    )

    new_count = 0
    dup_count = 0
    for src, result in zip(sources, results):
        if isinstance(result, Exception):
            log.error("信源 %s 抛异常: %s", src["id"], result)
            db.record_source_status(src["id"], ok=False, error=str(result))
            continue
        db.record_source_status(src["id"], ok=True)
        for item in result:
            item["board_id"] = board_id
            item["source_id"] = src["id"]
            item["source_name"] = src["name"]
            item["simhash"] = dedup.simhash(item["title"] + " " + item.get("content", "")[:1000])
            item["norm_title"] = dedup.normalize_title(item["title"])
            item["content_vector"] = dedup.content_vector(
                item["title"] + " " + item.get("content", "")[:1500]
            )

            if dedup.is_duplicate(item, existing):
                dup_count += 1
                continue
            if db.insert_article(item):
                new_count += 1
                # 把新条目加入指纹池，供同轮后续信源比对
                existing.append({
                    "simhash": item["simhash"],
                    "norm_title": item["norm_title"],
                    "content_vector": item["content_vector"],
                })

    return {
        "board_id": board_id,
        "sources": len(sources),
        "new": new_count,
        "duplicates": dup_count,
    }


async def refresh_all(board_ids: list[str] | None = None) -> list[dict]:
    """刷新多个板块（并发），供定时任务与手动触发共用。"""
    ids = board_ids or config.BOARD_IDS
    results = await asyncio.gather(
        *(refresh_board(b) for b in ids),
        return_exceptions=True,
    )
    out = []
    for b, r in zip(ids, results):
        out.append(r if isinstance(r, dict) else {"board_id": b, "error": str(r)})
    return out
