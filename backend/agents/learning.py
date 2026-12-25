"""学习加速器：费曼复述检查 + 跨领域迁移。"""
from __future__ import annotations

import logging

from . import registry
from .core import LLMClient

log = logging.getLogger("agents.learning")


async def feynman_check(framework_content: str, user_text: str, llm: LLMClient | None = None) -> str:
    """费曼式复述检查：学生复述理解，教练指出偏差并纠正。"""
    llm = llm or LLMClient()
    prompt = (
        f"【领域认知框架（学生刚看过的）】\n{framework_content[:4000]}\n\n"
        f"【学生的复述（用自己的话）】\n{user_text}"
    )
    try:
        return await registry.FEYNMAN.run(prompt, llm)
    except Exception as e:  # noqa: BLE001
        log.warning("费曼检查失败: %s", e)
        return f"⚠️ 费曼检查失败：{e}"


async def transfer_insight(board_a: str, board_b: str, fa: dict | None, fb: dict | None,
                           llm: LLMClient | None = None) -> str:
    """跨领域迁移：判断 A 领域的底层逻辑能否迁移到 B 领域。"""
    llm = llm or LLMClient()

    def _brief(f, name):
        if not f:
            return f"{name}：暂无认知框架"
        return (
            f"{name}：\n- 一句话定位：{f.get('一句话定位', '')}\n"
            f"- 底层逻辑：{f.get('底层逻辑', '')}\n"
            f"- 当前阶段：{f.get('当前阶段', '')}"
        )

    prompt = (
        f"【领域 A】\n{_brief(fa, board_a)}\n\n"
        f"【领域 B】\n{_brief(fb, board_b)}\n\n"
        "请判断 A 领域的底层逻辑能否迁移到 B 领域。"
    )
    try:
        return await registry.TRANSFER.run(prompt, llm)
    except Exception as e:  # noqa: BLE001
        log.warning("领域迁移失败: %s", e)
        return f"⚠️ 领域迁移失败：{e}"


async def compare_insight(board_a: str, board_b: str, fa: dict | None, fb: dict | None,
                          llm: LLMClient | None = None) -> str:
    """智能领域对比：输出共识/差异/可迁移洞察/置信度的综合报告。"""
    llm = llm or LLMClient()

    def _brief(f, name):
        if not f:
            return f"{name}：暂无认知框架"
        return (
            f"{name}：\n- 一句话定位：{f.get('一句话定位', '')}\n"
            f"- 底层逻辑：{f.get('底层逻辑', '')}\n"
            f"- 核心原理：{'；'.join(f.get('核心原理', []) or [])}\n"
            f"- 当前阶段：{f.get('当前阶段', '')}\n"
            f"- 发展路径：{'；'.join(f.get('发展路径', []) or [])}"
        )

    prompt = (
        f"【领域 A：{board_a}】\n{_brief(fa, board_a)}\n\n"
        f"【领域 B：{board_b}】\n{_brief(fb, board_b)}\n\n"
        "请输出精准的跨领域对比洞察。"
    )
    try:
        return await registry.COMPARATOR.run(prompt, llm)
    except Exception as e:  # noqa: BLE001
        log.warning("领域对比失败: %s", e)
        return f"⚠️ 领域对比失败：{e}"
