"""深度研究：Plan-Execute-Synthesize（规划 → 并行研究 → 综合成文）。

产出事件流（供 SSE）：run.start / agent.start / agent.result / agent.error / run.complete。
若传入 run_id，则把各阶段的输入/输出写入 agent_artifacts 表，可审计、可回放。
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import AsyncIterator

from .. import config, db, retrieval, websearch
from . import registry
from .core import LLMClient
from .memory import remember

log = logging.getLogger("agents.research")


async def _gather_materials(board_id: str, question: str) -> list[dict]:
    """并行：联网搜索 + 本板块 BM25 检索，合并成去重后的材料清单。"""
    web_res, local_res = await asyncio.gather(
        websearch.search_web(question, max_results=4),
        asyncio.to_thread(retrieval.retrieve, board_id, question, 5),
        return_exceptions=True,
    )
    materials: list[dict] = []
    for r in (web_res if isinstance(web_res, list) else []):
        materials.append({
            "id": f"w{len(materials) + 1}",
            "title": r.get("title", ""),
            "url": r.get("url", ""),
            "content": (r.get("excerpt") or r.get("snippet") or "")[:600],
        })
    for a in (local_res if isinstance(local_res, list) else []):
        materials.append({
            "id": f"l{len(materials) + 1}",
            "title": a.get("title", ""),
            "url": a.get("url", ""),
            "content": (a.get("summary") or a.get("content") or "")[:600],
        })
    # 注入知识图谱关联事实（跨板块实体关系，零 token 符号检索）
    from .graph import graph_context
    gctx = graph_context(question)
    if gctx:
        materials.insert(0, {"id": "g1", "title": "知识图谱关联", "url": "", "content": gctx})
    # 注入长期记忆（相关历史结论，零 token 的 BM25 召回）
    from .memory import memory_context
    mctx = memory_context(question, board_id)
    if mctx:
        materials.insert(0, {"id": "m1", "title": "长期记忆", "url": "", "content": mctx})
    return materials


async def _research_subtask(board_id: str, subtask: dict, llm: LLMClient) -> dict:
    q = subtask.get("question", "")
    materials = await _gather_materials(board_id, q)
    if not materials:
        return {"id": subtask.get("id"), "question": q, "findings": [], "note": "未检索到材料"}
    block = "\n\n".join(
        f"[{m['id']}] {m['title']}（{m['url']}）：{m['content']}" for m in materials
    )
    obj = await registry.RESEARCHER.run(f"子问题：{q}\n\n【材料】\n{block}", llm)
    findings = obj.get("findings") if isinstance(obj, dict) else []
    return {"id": subtask.get("id"), "question": q, "findings": findings}


async def deep_research(board_id: str, question: str, llm: LLMClient | None = None,
                        run_id: int | None = None) -> AsyncIterator[dict]:
    """执行一次深度研究，逐阶段 yield 事件；run_id 非空则记录 artifacts。"""
    llm = llm or LLMClient()
    seq = 0
    yield {"event": "run.start", "board_id": board_id, "question": question}

    # 1) Planner 规划
    yield {"event": "agent.start", "agent": "planner"}
    try:
        plan = await registry.PLANNER.run(f"问题：{question}", llm)
    except Exception as e:  # noqa: BLE001
        yield {"event": "agent.error", "agent": "planner", "message": str(e)}
        yield {"event": "run.complete", "status": "failed"}
        return
    subtasks = plan.get("subtasks") if isinstance(plan, dict) else []
    if not subtasks:
        subtasks = [{"id": "t1", "question": question}]
    seq += 1
    if run_id:
        db.add_agent_artifact(run_id, "planner", seq,
                              json.dumps({"question": question}, ensure_ascii=False),
                              json.dumps(plan, ensure_ascii=False), "ok", 0)
    yield {"event": "agent.result", "agent": "planner", "payload": {"subtasks": len(subtasks)}}

    # 2) 并行研究
    yield {"event": "agent.start", "agent": "researcher", "payload": {"count": len(subtasks)}}
    results = await asyncio.gather(
        *(_research_subtask(board_id, s, llm) for s in subtasks), return_exceptions=True
    )
    results = [r if isinstance(r, dict) else {"error": str(r)} for r in results]
    seq += 1
    if run_id:
        db.add_agent_artifact(run_id, "researcher", seq,
                              json.dumps({"subtasks": subtasks}, ensure_ascii=False),
                              json.dumps(results, ensure_ascii=False), "ok", 0)
    yield {"event": "agent.result", "agent": "researcher", "payload": {"done": len(results)}}

    # 3) 综合成文
    yield {"event": "agent.start", "agent": "editor"}
    ctx = json.dumps(results, ensure_ascii=False)
    try:
        report = await registry.EDITOR.run(f"原问题：{question}\n\n【各子任务研究结果】\n{ctx}", llm)
    except Exception as e:  # noqa: BLE001
        yield {"event": "agent.error", "agent": "editor", "message": str(e)}
        yield {"event": "run.complete", "status": "failed"}
        return
    seq += 1
    if run_id:
        db.add_agent_artifact(run_id, "editor", seq,
                              json.dumps({"results": results}, ensure_ascii=False),
                              report, "ok", 0)
    yield {"event": "agent.result", "agent": "editor", "payload": {"report": report}}
    # 记忆（仅记录真实运行；失败不影响主流程）
    if config.MEMORY_ENABLED and run_id is not None:
        try:
            await remember(board_id, question, report)
        except Exception as e:  # noqa: BLE001
            log.warning("记忆保存失败: %s", e)
    yield {"event": "run.complete", "status": "done", "report": report}
