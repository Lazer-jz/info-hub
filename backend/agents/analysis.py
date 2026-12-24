"""结构化分析：按所选「分析框架」分解 → 分支研究 →（可选）假设检验 → 按框架成文。

产出事件流（供 SSE）：run.start / agent.start / agent.result / agent.error / run.complete。
若传入 run_id，则把各阶段输入/输出写入 agent_artifacts 表。
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import AsyncIterator

from .. import config, db
from . import registry
from .core import Agent, LLMClient
from .frameworks import DEFAULT_FRAMEWORK, FRAMEWORKS
from .memory import remember
from .research import _research_subtask

log = logging.getLogger("agents.analysis")


async def _refine(report: str, question: str, llm: LLMClient) -> str:
    """批判官挑错 → 修订主编改稿（最多 1 轮）。"""
    try:
        fb = await registry.CRITIC.run(f"问题：{question}\n\n【报告】\n{report}", llm)
    except Exception as e:  # noqa: BLE001
        log.warning("批判失败: %s", e)
        return report
    if not isinstance(fb, dict) or not fb.get("problems"):
        return report
    try:
        return await registry.REVISER.run(
            f"【原问题】{question}\n\n【报告草稿】\n{report}\n\n【批判意见】\n{json.dumps(fb, ensure_ascii=False)}", llm
        )
    except Exception as e:  # noqa: BLE001
        log.warning("修订失败: %s", e)
        return report


async def deep_analysis(board_id: str, question: str, framework_id: str = DEFAULT_FRAMEWORK,
                        llm: LLMClient | None = None, run_id: int | None = None,
                        skip_critic: bool = False, skip_memory: bool = False) -> AsyncIterator[dict]:
    """按指定分析框架执行一次结构化分析，逐阶段 yield 事件；run_id 非空则记录 artifacts。"""
    llm = llm or LLMClient()
    fw = FRAMEWORKS.get(framework_id, FRAMEWORKS[DEFAULT_FRAMEWORK])
    structure_agent = Agent(
        name="structure", system=fw["structure"],
        model=config.DEEPSEEK_REASONER_MODEL, temperature=0.2,
        max_tokens=1500, json_mode=True, thinking="enabled",
    )
    editor_agent = Agent(
        name="editor", system=fw["editor"],
        model=config.DEEPSEEK_REASONER_MODEL, temperature=0.3,
        max_tokens=6000, json_mode=False, thinking="enabled",
    )
    seq = 0
    yield {"event": "run.start", "board_id": board_id, "question": question,
           "mode": "analysis", "framework": framework_id, "framework_name": fw["name"]}

    # 1) 按框架分解
    yield {"event": "agent.start", "agent": "structure"}
    try:
        structure = await structure_agent.run(f"问题：{question}", llm)
    except Exception as e:  # noqa: BLE001
        yield {"event": "agent.error", "agent": "structure", "message": str(e)}
        yield {"event": "run.complete", "status": "failed"}
        return
    branches = structure.get("branches") if isinstance(structure, dict) else []
    if not branches:
        tree = structure.get("issue_tree") if isinstance(structure, dict) else {}
        branches = tree.get("branches") if isinstance(tree, dict) else []
    hypotheses = structure.get("hypotheses") if isinstance(structure, dict) else []
    if not branches:
        branches = [question]
    seq += 1
    if run_id:
        db.add_agent_artifact(run_id, "structure", seq,
                              json.dumps({"question": question, "framework": framework_id}, ensure_ascii=False),
                              json.dumps(structure, ensure_ascii=False), "ok", 0)
    yield {"event": "agent.result", "agent": "structure",
           "payload": {"branches": len(branches), "hypotheses": len(hypotheses), "framework": fw["name"]}}

    # 2) 分支研究（并行）
    yield {"event": "agent.start", "agent": "researcher", "payload": {"count": len(branches)}}
    subtasks = [{"id": f"b{i}", "question": b} for i, b in enumerate(branches, 1)]
    branch_results = await asyncio.gather(
        *(_research_subtask(board_id, s, llm) for s in subtasks), return_exceptions=True
    )
    branch_results = [r if isinstance(r, dict) else {"error": str(r)} for r in branch_results]
    seq += 1
    if run_id:
        db.add_agent_artifact(run_id, "researcher", seq,
                              json.dumps({"branches": branches}, ensure_ascii=False),
                              json.dumps(branch_results, ensure_ascii=False), "ok", 0)
    yield {"event": "agent.result", "agent": "researcher", "payload": {"done": len(branch_results)}}

    # 3) 假设检验（仅「问题树/假设驱动」框架）
    hypo = {"tests": []}
    if fw.get("uses_hypothesis"):
        yield {"event": "agent.start", "agent": "hypothesis"}
        try:
            hypo = await registry.HYPOTHESIS.run(
                f"【假设】\n{json.dumps(hypotheses, ensure_ascii=False)}\n\n"
                f"【证据材料】\n{json.dumps(branch_results, ensure_ascii=False)}", llm
            )
        except Exception as e:  # noqa: BLE001
            hypo = {"tests": []}
            yield {"event": "agent.error", "agent": "hypothesis", "message": str(e)}
        seq += 1
        if run_id:
            db.add_agent_artifact(run_id, "hypothesis", seq,
                                  json.dumps({"hypotheses": hypotheses}, ensure_ascii=False),
                                  json.dumps(hypo, ensure_ascii=False), "ok", 0)
        yield {"event": "agent.result", "agent": "hypothesis",
               "payload": {"tests": len(hypo.get("tests", [])) if isinstance(hypo, dict) else 0}}

    # 4) 按框架成文
    yield {"event": "agent.start", "agent": "editor"}
    ctx = {
        "question": question,
        "framework": fw["name"],
        "structure": structure,
        "branch_findings": branch_results,
        "hypothesis_tests": hypo,
    }
    try:
        report = await editor_agent.run(json.dumps(ctx, ensure_ascii=False), llm)
    except Exception as e:  # noqa: BLE001
        yield {"event": "agent.error", "agent": "editor", "message": str(e)}
        yield {"event": "run.complete", "status": "failed"}
        return
    seq += 1
    if run_id:
        db.add_agent_artifact(run_id, "editor", seq,
                              json.dumps(ctx, ensure_ascii=False), report, "ok", 0)
    yield {"event": "agent.result", "agent": "editor", "payload": {"report": report}}

    # 5) 批判改稿（可选，1 轮）
    if config.CRITIC_ENABLED and not skip_critic:
        yield {"event": "agent.start", "agent": "critic"}
        report = await _refine(report, question, llm)
        yield {"event": "agent.result", "agent": "critic", "payload": {"report": report}}

    # 6) 记忆（仅记录真实运行；失败不影响主流程）
    if config.MEMORY_ENABLED and run_id is not None and not skip_memory:
        try:
            await remember(board_id, question, report)
        except Exception as e:  # noqa: BLE001
            log.warning("记忆保存失败: %s", e)

    yield {"event": "run.complete", "status": "done", "report": report}
