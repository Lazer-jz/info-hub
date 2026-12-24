"""S6：Memory 记忆官（长期主题跟踪）+ 长期记忆检索。

用 BM25（jieba 分词，复用现有检索栈）做记忆召回，不引入 embedding、不额外花钱；
压缩成记忆条目走 MEMORY 角色（flash）。
"""
from __future__ import annotations

import json
import logging
from typing import Any

from .. import config, db
from . import registry
from .core import LLMClient

log = logging.getLogger("agents.memory")


async def remember(board_id: str, question: str, answer: str, llm: LLMClient | None = None) -> int | None:
    """把一次问答压缩成记忆条目并入库，返回记忆 id；未开启/失败返回 None。"""
    if not config.MEMORY_ENABLED:
        return None
    llm = llm or LLMClient()
    try:
        obj = await registry.MEMORY.run(f"问题：{question}\n\n回答：{answer[:2000]}", llm)
    except Exception as e:  # noqa: BLE001
        log.warning("记忆压缩失败: %s", e)
        return None
    if not isinstance(obj, dict):
        return None
    topic = (obj.get("topic") or "").strip() or question
    summary = (obj.get("summary") or "").strip() or answer[:400]
    tags = obj.get("tags") or []
    return db.save_memory(board_id, topic, summary, tags)


def recall(question: str, board_id: str | None = None, top_k: int = 5) -> list[dict]:
    """BM25 召回与问题相关的记忆条目。"""
    items = db.list_memories(board_id, limit=200)
    if not items:
        return []
    q = (question or "").strip()
    if not q:
        return items[:top_k]
    docs = [f"{m['topic']} {m['content']} {' '.join(json.loads(m.get('tags') or '[]'))}" for m in items]
    try:
        from rank_bm25 import BM25Okapi
        from ..retrieval import tokenize
        bm25 = BM25Okapi([tokenize(d) for d in docs])
        scores = bm25.get_scores(tokenize(q))
        order = sorted(range(len(items)), key=lambda i: scores[i], reverse=True)
        picked = [items[i] for i in order if scores[i] > 0][:top_k]
        return picked or items[:top_k]
    except Exception as e:  # noqa: BLE001
        log.warning("记忆召回失败，回退最新: %s", e)
        return items[:top_k]


def memory_context(question: str, board_id: str | None = None) -> str:
    """返回与问题相关的历史记忆（供研究/分析 Agent 注入上下文）。"""
    try:
        items = recall(question, board_id)
    except Exception:  # noqa: BLE001
        return ""
    if not items:
        return ""
    lines = ["【长期记忆（相关历史结论）】"]
    for m in items[:5]:
        lines.append(f"- {m['topic']}：{m['content'][:200]}")
    return "\n".join(lines)
