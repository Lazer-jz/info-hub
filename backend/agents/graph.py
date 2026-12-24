"""知识图谱（Graph 关联官）：实体/关系抽取 + 跨板块关联查询。

零嵌入依赖、零本地模型：用 DeepSeek（flash）抽取实体与关系，用 SQLite 存符号图，
查询走符号遍历（实体名匹配 + 关系一跳/两跳），满足「跨源实体关系关联」。
"""
from __future__ import annotations

import json
import logging
from typing import Any

from .. import config, db
from . import registry
from .core import LLMClient

log = logging.getLogger("agents.graph")

_BATCH = 10          # 每批送入 LLM 的文章数
_MAX_ARTICLES = 60   # 单次抽取最多处理多少篇（控制 token）


async def extract_graph(board_id: str, articles: list[dict], llm: LLMClient | None = None) -> int:
    """从文章摘要批量抽取实体/关系并入库，返回新增关系数。"""
    if not config.GRAPH_ENABLED:
        return 0
    llm = llm or LLMClient()
    items = [a for a in articles if (a.get("summary") or a.get("content"))][:_MAX_ARTICLES]
    if not items:
        return 0
    total = 0
    for i in range(0, len(items), _BATCH):
        batch = items[i:i + _BATCH]
        block = "\n\n".join(
            f"[{j + 1}] {a.get('title', '')}\n摘要：{(a.get('summary') or a.get('content', ''))[:200]}"
            for j, a in enumerate(batch)
        )
        try:
            obj = await registry.GRAPH_EXTRACTOR.run(f"【材料】\n{block}\n\n请抽取其中实体与实体间关系。", llm)
        except Exception as e:  # noqa: BLE001
            log.warning("图谱抽取失败 %s: %s", board_id, e)
            continue
        if not isinstance(obj, dict):
            continue
        db.upsert_entities(obj.get("entities") or [])
        total += db.add_relations(obj.get("relations") or [], evidence=board_id)
    return total


def graph_context(question: str) -> str:
    """返回与问题相关的图谱事实（供研究/分析 Agent 注入上下文）。零 token 的符号检索。"""
    q = question or ""
    try:
        names = [n for n in db.list_entity_names() if n and n in q]
    except Exception:  # noqa: BLE001
        return ""
    if not names:
        return ""
    try:
        rels = db.relations_for_entities(names)
    except Exception:  # noqa: BLE001
        return ""
    if not rels:
        return ""
    lines = ["【知识图谱关联（跨板块）】"]
    for r in rels[:20]:
        lines.append(f"- {r['head']} —{r['relation']}→ {r['tail']}")
    return "\n".join(lines)


def query_entity(entity: str, max_hops: int = 1) -> dict:
    """查询某实体及其邻居（一跳/两跳）。"""
    entity = (entity or "").strip()
    if not entity:
        return {"entity": entity, "neighbors": [], "relations": []}
    rels = db.relations_for_entities([entity])
    neighbors = {entity}
    for r in rels:
        neighbors.add(r["head"])
        neighbors.add(r["tail"])
    if max_hops > 1:
        rels2 = db.relations_for_entities(list(neighbors))
        seen = {(r["head"], r["relation"], r["tail"]) for r in rels}
        rels = rels + [r for r in rels2 if (r["head"], r["relation"], r["tail"]) not in seen]
        for r in rels2:
            neighbors.add(r["head"])
            neighbors.add(r["tail"])
    return {"entity": entity, "neighbors": sorted(neighbors), "relations": rels}
