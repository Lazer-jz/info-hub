"""全能分析师：框架路由 + 多框架并行分析 + 冲突消解合成。

借鉴的 GitHub/论文技术：
- RouteLLM（lm-sys/RouteLLM）：按匹配度/复杂度路由，只上真正需要的框架，省 token；
- Tree of Thoughts（princeton-nlp/tree-of-thought-lm）与 Self-Consistency：多框架并行 = 多条推理路径，再聚合；
- MetaGPT / AutoGen 多智能体 + 冲突消解：SYNTHESIZER 分阶段合并分歧输出，而非简单拼接。
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import AsyncIterator

from .. import config, db
from . import analysis, registry
from .core import LLMClient
from .frameworks import DEFAULT_FRAMEWORK, FRAMEWORKS, framework_name

log = logging.getLogger("agents.meta")


async def _collect_report(gen) -> dict:
    """消费 deep_analysis 生成器，返回最终报告与所用框架名。"""
    report = None
    framework = None
    async for ev in gen:
        if ev.get("event") == "run.start":
            framework = ev.get("framework_name") or ev.get("framework")
        if ev.get("event") == "run.complete" and ev.get("report"):
            report = ev["report"]
    return {"framework": framework, "report": report}


async def meta_analysis(board_id: str, question: str, llm: LLMClient | None = None,
                        run_id: int | None = None) -> AsyncIterator[dict]:
    """全能分析：自动选框架 → 多框架并行分析 → 首席分析师合成（共识/分歧/置信度）。"""
    llm = llm or LLMClient()
    yield {"event": "run.start", "board_id": board_id, "question": question, "mode": "meta"}

    # 1) 路由：按问题自动选最匹配的框架（1-3 个）
    yield {"event": "agent.start", "agent": "router"}
    fw_desc = "；".join(f"{k}={v['name']}" for k, v in FRAMEWORKS.items())
    try:
        routing = await registry.ROUTER.run(f"问题：{question}\n\n可用框架：{fw_desc}", llm)
    except Exception as e:  # noqa: BLE001
        yield {"event": "agent.error", "agent": "router", "message": str(e)}
        yield {"event": "run.complete", "status": "failed"}
        return
    selected = routing.get("frameworks") if isinstance(routing, dict) else None
    if not selected:
        selected = [DEFAULT_FRAMEWORK]
    selected = [f for f in selected if f in FRAMEWORKS][:3] or [DEFAULT_FRAMEWORK]
    reasons = routing.get("reasons", []) if isinstance(routing, dict) else []
    seq = 1
    if run_id:
        db.add_agent_artifact(run_id, "router", seq,
                              json.dumps({"question": question}, ensure_ascii=False),
                              json.dumps(routing, ensure_ascii=False), "ok", 0)
    yield {"event": "agent.result", "agent": "router",
           "payload": {"frameworks": selected,
                       "names": [framework_name(f) for f in selected],
                       "reasons": reasons}}

    # 2) 多框架并行分析（不重复批判/记忆，交给 synthesizer 统一处理）
    yield {"event": "agent.start", "agent": "framework_analysis", "payload": {"count": len(selected)}}
    results = await asyncio.gather(
        *(_collect_report(analysis.deep_analysis(board_id, question, framework_id=f,
                                                 llm=llm, skip_critic=True, skip_memory=True))
          for f in selected),
        return_exceptions=True,
    )
    results = [r if isinstance(r, dict) else {"framework": "?", "report": f"分析失败：{r}"} for r in results]
    seq += 1
    if run_id:
        db.add_agent_artifact(run_id, "framework_analysis", seq,
                              json.dumps({"question": question, "frameworks": selected}, ensure_ascii=False),
                              json.dumps(results, ensure_ascii=False), "ok", 0)
    yield {"event": "agent.result", "agent": "framework_analysis", "payload": {"done": len(results)}}

    # 3) 首席分析师合成（共识 / 分歧 / 置信度）
    yield {"event": "agent.start", "agent": "synthesizer"}
    parts = []
    for r in results:
        name = r.get("framework") or "?"
        parts.append(f"### 框架：{name}\n{r.get('report') or '（无报告）'}")
    synth_input = f"问题：{question}\n\n" + "\n\n".join(parts)
    try:
        final = await registry.SYNTHESIZER.run(synth_input, llm)
    except Exception as e:  # noqa: BLE001
        yield {"event": "agent.error", "agent": "synthesizer", "message": str(e)}
        yield {"event": "run.complete", "status": "failed"}
        return
    seq += 1
    if run_id:
        db.add_agent_artifact(run_id, "synthesizer", seq, synth_input, final, "ok", 0)
    yield {"event": "agent.result", "agent": "synthesizer", "payload": {"report": final}}

    # 记忆（仅真实运行）
    if config.MEMORY_ENABLED and run_id is not None:
        from .memory import remember
        try:
            await remember(board_id, question, final)
        except Exception as e:  # noqa: BLE001
            log.warning("记忆保存失败: %s", e)

    yield {"event": "run.complete", "status": "done", "report": final}
