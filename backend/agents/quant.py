"""S5：Quant 建模官（确定性计算）与 Visualizer 图表官。

原则：LLM 只「写公式 + 给变量 + 列假设」，绝不自己算结果；所有算术由白名单 AST 求值器
safe_eval 确定性完成，杜绝 LLM 心算 / 编数。
"""
from __future__ import annotations

import ast
import logging
import math
import operator
from typing import Any

from . import registry
from .core import LLMClient

log = logging.getLogger("agents.quant")

_BINOPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
    ast.FloorDiv: operator.floordiv,
}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_FUNCS = {"abs": abs, "round": round, "min": min, "max": max, "sum": sum,
          "sqrt": math.sqrt, "log": math.log, "log10": math.log10, "pow": pow}


def safe_eval(expr: str, variables: dict[str, float]) -> float:
    """白名单求值：仅允许数字、变量、+ - * / ** // %、一元正负与少量数学函数。"""
    tree = ast.parse((expr or "").strip(), mode="eval")

    def _walk(node):
        if isinstance(node, ast.Expression):
            return _walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float, bool)):
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id in variables:
                return float(variables[node.id])
            raise ValueError(f"未知变量：{node.id}")
        if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
            return _BINOPS[type(node.op)](_walk(node.left), _walk(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
            return _UNARY[type(node.op)](_walk(node.operand))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS:
            return _FUNCS[node.func.id](*[_walk(a) for a in node.args])
        raise ValueError(f"不支持的表达式节点：{type(node).__name__}")

    return _walk(tree)


async def quant_calc(task: str, data: str = "", llm: LLMClient | None = None) -> dict[str, Any]:
    """确定性计算：LLM 给公式与变量，safe_eval 算结果。"""
    llm = llm or LLMClient()
    try:
        plan = await registry.QUANT.run(f"任务：{task}\n\n【数据】\n{data}", llm)
    except Exception as e:  # noqa: BLE001
        return {"task": task, "ok": False, "note": f"建模失败：{e}"}
    if not isinstance(plan, dict):
        return {"task": task, "ok": False, "note": "输出格式非法"}
    assumptions = plan.get("assumptions") or []
    expr = (plan.get("expression") or "").strip()
    if not expr:
        return {"task": task, "ok": False, "note": "数据不足或无法建模", "assumptions": assumptions}
    variables = plan.get("variables") or {}
    try:
        result = safe_eval(expr, variables)
    except Exception as e:  # noqa: BLE001
        return {"task": task, "ok": False, "note": f"计算失败：{e}",
                "expression": expr, "variables": variables}
    return {"task": task, "ok": True, "expression": expr, "variables": variables,
            "result": result, "unit": plan.get("unit", ""), "assumptions": assumptions}


async def visualize(data: str, llm: LLMClient | None = None) -> dict[str, Any]:
    """把数据转成图表规格（Markdown 表格 + Mermaid）。"""
    llm = llm or LLMClient()
    try:
        obj = await registry.VISUALIZER.run(f"数据：\n{data}\n\n请生成可视化。", llm)
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "note": f"可视化失败：{e}"}
    if isinstance(obj, dict):
        obj["ok"] = True
        return obj
    return {"ok": False, "note": "输出格式非法"}
