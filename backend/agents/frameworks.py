"""分析框架库：结构化分析可选的多种著名方法论。

每个框架提供：
  - name / summary / origin / when：名称、一句话概述、权威出处、适用场景（供前端展示）
  - structure：STRUCTURE 角色如何「分解问题」的 prompt（统一输出 {"branches": [...], "hypotheses": [...]}）
  - editor：EDITOR 角色如何「按该框架成文」的 prompt（报告大纲）
  - uses_hypothesis：是否运行「假设检验」步骤（问题树/假设驱动用，其余框架不适用）
"""
from __future__ import annotations

FRAMEWORKS: dict[str, dict] = {
    "issue_tree": {
        "name": "问题树 / MECE（麦肯锡）",
        "summary": "把复杂问题拆成互斥且穷尽的子问题，逐层向下找答案。",
        "origin": "麦肯锡咨询；芭芭拉·明托《金字塔原理》提出 MECE（相互独立、完全穷尽）。",
        "when": "通用问题求解、咨询诊断、结构化汇报与假设驱动分析。",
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
        "summary": "从五种竞争力量判断一个行业的竞争强度与盈利能力。",
        "origin": "迈克尔·波特（Michael Porter）《竞争战略》(1980)，哈佛商学院。",
        "when": "行业分析、进入/退出决策、竞争格局研判。",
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
        "summary": "从内外部正反两面（优势/劣势/机会/威胁）快速摸底现状。",
        "origin": "源自哈佛商学院肯尼斯·安德鲁斯（1960s）的战略规划框架。",
        "when": "快速摸底、战略规划、项目/产品可行性评估。",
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
        "summary": "从政治/经济/社会/技术/环境/法律六个维度扫描宏观环境。",
        "origin": "源自弗朗西斯·阿吉拉尔《Scanning the Business Environment》(1967) 的 ETPS，后扩展为 PEST/PESTEL。",
        "when": "宏观环境分析、市场进入、政策与趋势研判。",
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
        "summary": "把 ROE 拆成利润率×周转率×杠杆，看清钱从哪来。",
        "origin": "杜邦公司 1920 年代首创的净资产收益率（ROE）三因素分解法。",
        "when": "财务分析、公司体检、ROE 归因与短板定位。",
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
        "summary": "拆到不可再分的基本事实再推理，不被类比与惯例带偏。",
        "origin": "源自亚里士多德；埃隆·马斯克大力倡导（“归结到最基本的事实再重新推理”）。",
        "when": "创新突破、反共识思考、成本重构与底层逻辑推演。",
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
        "summary": "把经济看成「交易+信贷」，用债务周期解释繁荣与萧条。",
        "origin": "瑞·达利欧（Ray Dalio）《原则》与《经济机器是如何运行的》，桥水基金。",
        "when": "宏观经济、周期位置判断、大类资产配置。",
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


def _lens(name: str, summary: str, origin: str, when: str, branches: str, editor_hint: str) -> dict:
    """生成一个「思维模型/思考视角」框架（可分析时选用）。"""
    return {
        "name": name,
        "summary": summary,
        "origin": origin,
        "when": when,
        "structure": (
            f"你是{name}的分析师。用「{name}」这个思维模型，把问题分解为这几个维度：{branches}。\n"
            '输出 JSON：{"branches":["维度1","维度2"],"hypotheses":[]}。只输出 JSON。'
        ),
        "editor": (
            f"你是{name}的分析师。用「{name}」视角分析该问题，输出中文 Markdown 报告：先一句话结论，再分点说明（{editor_hint}）。"
            "只依据给定材料与常识，不编造具体数字或事件。"
        ),
        "uses_hypothesis": False,
    }


# 经典思维模型（芒格 / 达利欧 / 塔勒布 等），分析时可作为「视角」选用
_MENTAL_FRAMEWORKS = {
    "compounding": _lens("复利思维", "微小优势长期累积会滚成巨大差距",
                         "爱因斯坦称“复利是宇宙间最强大的力量”；查理·芒格与巴菲特长期强调复利的威力。",
                         "长期投资、习惯养成、判断一件事是否具备复利效应。",
                         "复利机制、增长率、时间窗口、中断风险",
                         "是否具备复利效应、拐点在哪、值不值得长期投入"),
    "circle_competence": _lens("能力圈", "只在自己真懂的范围内下重注",
                               "沃伦·巴菲特与查理·芒格的投资哲学（“待在自己的能力圈内”）。",
                               "投资决策、职业选择、判断何时该下重注。",
                               "自己是否真懂、懂多深、边界在哪、如何扩展",
                               "是否在能力圈内、该不该碰、如何扩大能力圈"),
    "opportunity_cost": _lens("机会成本", "选 A 的代价是放弃 B",
                              "经济学基础概念，由奥地利学派弗里德里希·冯·维塞尔（19 世纪）命名。",
                              "任何取舍决策、资源配置、比较不同选项的真实代价。",
                              "所有可选项、各自收益、被放弃的最好选项",
                              "每个选择的机会成本、哪个才是最优解"),
    "survivorship": _lens("幸存者偏差", "只看到成功者，忽略了失败的沉默大多数",
                          "统计学家亚伯拉罕·瓦尔德（二战装甲研究）提出；纳西姆·塔勒布《随机漫步的傻瓜》普及。",
                          "评估成功案例、看统计结论、创业与投资决策。",
                          "样本是否被筛选、失败的案例、真实成功率",
                          "结论是否被幸存者偏差扭曲、真实胜率多少"),
    "feedback_loop": _lens("反馈回路", "系统会自我强化或自我平衡",
                           "控制论（诺伯特·维纳，1948）与系统动力学（杰伊·福瑞斯特）。",
                           "理解复杂系统、自我强化/自我平衡的现象。",
                           "正反馈/负反馈回路、增强因素、平衡因素",
                           "这个系统的反馈回路是什么、会走向哪里"),
    "second_order": _lens("二阶效应", "多想一步「然后呢」",
                          "源自系统思维；霍华德·马克斯《投资最重要的事》强调“第二层思维”。",
                          "决策前多想一步，评估连锁反应与延迟后果。",
                          "直接结果、二阶/三阶后果、时间延迟",
                          "除了直接结果，还有哪些二阶效应被忽视"),
    "bayesian": _lens("贝叶斯思维", "先给个概率，随新证据不断更新判断",
                      "托马斯·贝叶斯（18 世纪）贝叶斯定理；纳特·西尔弗《信号与噪声》普及。",
                      "概率判断、用新证据持续更新观点。",
                      "先验概率、新证据、如何更新判断",
                      "先验是什么、新证据如何改变你的判断"),
    "antifragile": _lens("反脆弱", "不是扛住冲击，而是从波动与压力中获益",
                         "纳西姆·尼古拉斯·塔勒布《反脆弱》(Antifragile, 2012)。",
                         "风险管理、系统设计、个人成长与压力应对。",
                         "脆弱点、冗余、可选择性、是否从波动受益",
                         "该系统是脆弱/强韧/反脆弱，如何变得反脆弱"),
}
FRAMEWORKS.update(_MENTAL_FRAMEWORKS)


def framework_meta(fid: str) -> dict | None:
    """取某框架的展示元信息（名称/概述/出处/适用场景）。"""
    fw = FRAMEWORKS.get(fid)
    if not fw:
        return None
    return {
        "id": fid,
        "name": fw["name"],
        "summary": fw.get("summary", ""),
        "origin": fw.get("origin", ""),
        "when": fw.get("when", ""),
    }


# 全部分析框架的展示元信息（含权威出处与适用场景）
ALL_FRAMEWORKS_META = [framework_meta(k) for k in FRAMEWORKS]

# 思维模型浏览列表（名称 + 一句话 + 出处 + 适用场景）
MENTAL_MODELS = [framework_meta(k) for k in _MENTAL_FRAMEWORKS]


def framework_ids() -> list[str]:
    return list(FRAMEWORKS.keys())


def framework_name(fid: str) -> str:
    fw = FRAMEWORKS.get(fid)
    return fw["name"] if fw else fid
