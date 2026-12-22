"""APScheduler 定时任务：按板块配置的间隔自动刷新 + 每日清理旧数据。"""
from __future__ import annotations

import asyncio
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from . import config, db, summarizer
from .fetchers import sources as source_fetchers

log = logging.getLogger("scheduler")

_scheduler: AsyncIOScheduler | None = None
_running: set[str] = set()   # 防止同一板块并发刷新


async def refresh_and_summarize(board_id: str, ai_process: bool = True) -> dict:
    """抓取 →（可选）摘要评分 → 生成简报 → 小白解读。带并发锁。

    ai_process=False 时只抓取入库，不调用 DeepSeek，零 token 开支。
    手动刷新默认 ai_process=True；定时抓取按 config.AUTO_AI_PROCESS 决定。
    """
    if board_id in _running:
        return {"board_id": board_id, "skipped": "该板块正在刷新中"}
    _running.add(board_id)
    try:
        result = await source_fetchers.refresh_board(board_id)
        if ai_process and result.get("new", 0) > 0:
            try:
                s = await summarizer.summarize_board(board_id)
                result["summarized"] = s.get("scored", 0)
                result["explained"] = s.get("explained", False)
            except summarizer.NoApiKeyError:
                result["summarized"] = 0
                result["warning"] = "未配置 DeepSeek Key，已抓取但未摘要"
        elif not ai_process:
            result["summarized"] = 0
            result["skipped_ai"] = True
        return result
    finally:
        _running.discard(board_id)


async def _auto_refresh(board_id: str) -> dict:
    """定时任务入口：是否调用 AI 由 AUTO_AI_PROCESS 决定。"""
    return await refresh_and_summarize(board_id, ai_process=config.AUTO_AI_PROCESS)


def start() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        return
    _scheduler = AsyncIOScheduler(timezone="Asia/Shanghai")

    # 定时抓取默认关闭：不打开软件时不联网、不调用 AI、零开支。
    if config.AUTO_FETCH_ENABLED:
        for board in config.BOARDS:
            minutes = board["interval"]
            if minutes <= 0:
                continue
            _scheduler.add_job(
                _auto_refresh,
                trigger="interval",
                minutes=minutes,
                args=[board["id"]],
                id=f"refresh_{board['id']}",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
            )
        log.info("定时抓取已启用，AI 处理=%s", config.AUTO_AI_PROCESS)
    else:
        log.info("定时抓取已关闭（默认），仅手动刷新时联网与调用 AI")

    # 每天凌晨 3 点清理过期文章（纯本地操作，不联网、不花钱）
    _scheduler.add_job(
        lambda: db.purge_old(),
        trigger="cron", hour=3, minute=0,
        id="purge_old", replace_existing=True,
    )

    _scheduler.start()
    log.info("调度器已启动，注册 %d 个任务", len(_scheduler.get_jobs()))


def shutdown() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        log.info("调度器已关闭")


def is_running() -> bool:
    return bool(_scheduler and _scheduler.running)
