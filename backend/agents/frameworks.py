"""分析框架库：结构化分析可选的多种著名方法论。

每个框架提供：
  - structure：STRUCTURE 角色如何「分解问题」的 prompt（统一输出 {"branches": [...], "hypotheses": [...]}）
  - editor：EDITOR 角色如何「按该框架成文」的 prompt（报告大纲）
  - uses_hypothesis：是否运行「假设检验」步骤（问题树/假设驱动用，其余框架不适用）
"""
from __future__ import annotations

FRAMEWORKS: dict[str, dict] = {
    "issue_tree": {
        "name": "问题树 / MECE（麦肯锡）",
        "structure": (
            "你是结构化分析师（麦肯锡式）。把问题用「问题树」分解为 3-5 个互斥且穷尽（MECE）的分支，"
            "并提出 2-4 个可检验假设。\n"
            '输出 JSON：{"branches":["分支1","分支2"],"hypotheses":["假设1"]}。只输出 JSON。'
        ),
        "editor": (
            "你是麦肯锡式咨询分析师。综合问题树与分支发现，写结论先行、以上统下的中文报告（Markdown）：\n"
            "## 执行摘要（结论先行）\n## 问题树（MECE 分解）\n## 关键发现（按分支，标注来源）\n"
            "## 假设检验（每条 verdict + 依据）\n## 洞察与建议（可执行、分优先级）\n## 风险与不确定性\n## 参考来源\n"
            "只依据给定材料，不编造；判断与建议明确标注，不冒充事实。"
        ),
        "uses_hypothesis": True,
    },
    "five_forces": {
        "name": "波特五力",
        "structure": (
            "你是行业竞争分析师。用「波特五力」把问题分解为 5 个分支：供应商议价力、买方议价力、"
            "新进入者威胁、替代品威胁、现有竞争格局。\n"
            '输出 JSON：{"branches":["供应商议价力","买方议价力","新进入者威胁","替代品威胁","现有竞争"],"hypotheses":[]}。只输出 JSON。'
        ),
        "editor": (
            "你是行业分析师。按波特五力框架逐项评估五力强弱，判断行业整体吸引力，输出中文 Markdown 报告：\n"
            "## 行业吸引力结论（一句话）\n## 五力逐项分析（每项：强/中/弱 + 依据）\n## 综合判断与建议\n"
            "只依据给定材料，不编造。"
        ),
        "uses_hypothesis": False,
    },
    "swot": {
        "name": "SWOT",
        "structure": (
            "你是战略分析师。用 SWOT 把问题分解为 4 个分支：优势（内部）、劣势（内部）、机会（外部）、威胁（外部）。\n"
            '输出 JSON：{"branches":["优势","劣势","机会","威胁"],"hypotheses":[]}。只输出 JSON。'
        ),
        "editor": (
            "你是战略分析师。按 SWOT 框架输出中文 Markdown 报告：\n"
            "## 优势\n## 劣势\n## 机会\n## 威胁\n## 战略建议（发挥优势+抓住机会、弥补劣势+规避威胁）\n"
            "只依据给定材料，不编造。"
        ),
        "uses_hypothesis": False,
    },
    "pestel": {
        "name": "PESTEL",
        "structure": (
            "你是宏观环境分析师。用 PESTEL 把问题分解为 6 个分支：政治、经济、社会、技术、环境、法律。\n"
            '输出 JSON：{"branches":["政治","经济","社会","技术","环境","法律"],"hypotheses":[]}。只输出 JSON。'
        ),
        "editor": (
            "你是宏观分析师。按 PESTEL 框架输出中文 Markdown 报告：\n"
            "## 政治 / 经济 / 社会 / 技术 / 环境 / 法律 六维度（各列关键信号与影响）\n## 综合判断\n"
            "只依据给定材料，不编造。"
        ),
        "uses_hypothesis": False,
    },
    "dupont": {
        "name": "杜邦分析",
        "structure": (
            "你是财务分析师。用杜邦分析把问题分解为 3 个分支：利润率、资产周转率、财务杠杆"
            "（核心公式 ROE = 利润率 × 周转率 × 杠杆）。\n"
            '输出 JSON：{"branches":["利润率","资产周转率","财务杠杆"],"hypotheses":[]}。只输出 JSON。'
        ),
        "editor": (
            "你是财务分析师。按杜邦分析输出中文 Markdown 报告：\n"
            "## ROE 三要素逐项拆解\n## 钱从哪来（哪个要素贡献最大）\n## 短板与改进方向\n"
            "只依据给定材料，数字一律用材料给出的值，不得自行计算或编造。"
        ),
        "uses_hypothesis": False,
    },
    "first_principles": {
        "name": "第一性原理",
        "structure": (
            "你是第一性原理思维分析师。把问题拆到不可再分的基本事实 / 物理或商业底层约束，"
            "再基于这些约束推理（不要类比、不要随大流）。\n"
            '输出 JSON：{"branches":["基本事实/约束1","基本事实/约束2"],"hypotheses":[]}。只输出 JSON。'
        ),
        "editor": (
            "你是第一性原理思维导师。输出中文 Markdown 报告：\n"
            "## 基本事实与底层约束\n## 基于第一性原理的推理\n## 颠覆性或反共识的洞见\n"
            "只依据给定材料与常识推理，不编造具体数字或事件。"
        ),
        "uses_hypothesis": False,
    },
    "dalio_debt": {
        "name": "达利欧·债务周期",
        "structure": (
            "你是宏观周期分析师（达利欧式）。把经济问题分解为：短期债务周期、长期债务周期、"
            "信贷与利率、当前所处阶段。\n"
            '输出 JSON：{"branches":["短期债务周期","长期债务周期","信贷与利率","当前所处阶段"],"hypotheses":[]}。只输出 JSON。'
        ),
        "editor": (
            "你是宏观周期分析师。按达利欧「经济机器 + 债务周期」框架输出中文 Markdown 报告：\n"
            "## 经济如何运行（交易 + 信贷）\n## 短期债务周期\n## 长期债务周期\n## 当前处在周期哪个位置\n## 对资产配置的含义\n"
            "只依据给定材料与周期常识归纳，不编造具体数字。"
        ),
        "uses_hypothesis": False,
    },
}

DEFAULT_FRAMEWORK = "issue_tree"


def framework_ids() -> list[str]:
    return list(FRAMEWORKS.keys())


def framework_name(fid: str) -> str:
    fw = FRAMEWORKS.get(fid)
    return fw["name"] if fw else fid
