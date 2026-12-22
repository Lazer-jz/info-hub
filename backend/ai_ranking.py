"""AI 场景排行：按使用场景整理主流大模型排名。

数据整理自各公开榜单运营方发布的最新结果（LMArena / Artificial Analysis / OpenRouter），
每个场景独立标注来源与日期；不同场景的分数不可直接比较。
更新排行的方式：修订本文件中的 SCENARIOS 与 UPDATED_AT 后重启服务即可。
"""
from __future__ import annotations

import json
from typing import Any

UPDATED_AT = "2026-12-21"

METHODOLOGY = (
    "本排行按使用场景拆分：同一模型在不同任务上的表现差异很大，没有一个榜单能代表所有场景。"
    "分数均为各榜单原始发布值，未做二次换算，因此不同场景之间不可直接比较。"
    "竞技场类分数（Elo）是相对值，头部模型的差距常常落在置信区间内，建议把前几名视为并列候选，"
    "再结合自己的实际任务试用后决定。价格榜仅反映标价，不代表能力高低。"
)

SOURCES = [
    {"name": "LMArena", "url": "https://lmarena.ai/leaderboard"},
    {"name": "Artificial Analysis", "url": "https://artificialanalysis.ai/leaderboards/models"},
    {"name": "OpenRouter", "url": "https://openrouter.ai/models"},
]

# 模型官方站点：按「厂商」映射到其官网，点击榜单中的模型名即可跳转。
MODEL_SITES: dict[str, str] = {
    "openai": "https://openai.com/",
    "deepseek": "https://www.deepseek.com/",
    "google": "https://gemini.google.com/",
    "google deepmind": "https://deepmind.google/",
    "anthropic": "https://claude.ai/",
    "amazon": "https://aws.amazon.com/ai/",
    "alibaba": "https://chat.qwen.ai/",
    "microsoft ai": "https://copilot.microsoft.com/",
    "microsoft": "https://copilot.microsoft.com/",
    "meta": "https://ai.meta.com/",
    "kling": "https://klingai.com/",
    "mistral": "https://mistral.ai/",
    "inclusionai": "https://inclusion.ai/",
    "z.ai": "https://z.ai/",
    "thinking machines": "https://thinkingmachines.ai/",
    "nvidia": "https://build.nvidia.com/",
    "moonshot ai": "https://www.moonshot.ai/",
    "xiaomi": "https://www.mi.com/global/",
}


def _org_url(org: str) -> str:
    return MODEL_SITES.get((org or "").strip().lower(), "")


def _attach_urls(scenarios: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """为每条榜单补齐官网链接（按厂商解析）；已有 url 的条目不覆盖。"""
    for s in scenarios:
        for e in s.get("entries", []):
            if isinstance(e, dict) and not e.get("url"):
                e["url"] = _org_url(e.get("org") or "")
    return scenarios

SCENARIOS: list[dict[str, Any]] = [
    {
        "id": "general",
        "name": "综合对话",
        "icon": "message-square",
        "desc": "日常问答、写作、通用推理等场景下，人类盲测投票的综合偏好。",
        "metric": "人类盲测综合偏好（Elo，越高越好）",
        "score_label": "Elo",
        "source": "LMArena 综合榜 · 2026-12-18",
        "pick": "GPT-6.3 Astra (Max)",
        "entries": [
            {"rank": 1, "model": "GPT-6.3 Astra (Max)", "org": "OpenAI", "score": "1,545", "note": "4,143 票 · 置信 ±11", "tag": "综合首选"},
            {"rank": 2, "model": "Gemini 4 Carbon (High)", "org": "Google", "score": "1,537", "note": "12,069 票 · 置信 ±7"},
            {"rank": 3, "model": "Gemini 4 Argon (High)", "org": "Google", "score": "1,531", "note": "44,564 票 · 置信 ±5"},
            {"rank": 4, "model": "Gemini 4 Neon (xHigh)", "org": "Google", "score": "1,524", "note": "13,829 票 · 置信 ±7"},
            {"rank": 5, "model": "Claude Opus 5.5 (High)", "org": "Anthropic", "score": "1,511", "note": "24,236 票 · 置信 ±5"},
        ],
    },
    {
        "id": "coding",
        "name": "编程开发",
        "icon": "code",
        "desc": "真实构建与修代码任务中，由人评判两边产出哪边更好。",
        "metric": "代码竞技场人类偏好（Elo，越高越好）",
        "score_label": "Elo",
        "source": "LMArena 代码榜 · 2026-12-18",
        "pick": "GPT-6.3 Astra (Max)",
        "entries": [
            {"rank": 1, "model": "GPT-6.3 Astra (Max)", "org": "OpenAI", "score": "1,942", "note": "1,875 票 · 置信 ±20", "tag": "编程首选"},
            {"rank": 2, "model": "Claude Opus 5.5 (Max)", "org": "Anthropic", "score": "1,819", "note": "6,453 票 · 置信 ±10"},
            {"rank": 3, "model": "Claude Fable 5.2 (xHigh)", "org": "Anthropic", "score": "1,818", "note": "3,433 票 · 置信 ±13"},
            {"rank": 4, "model": "GPT-6.2 Astra (Max)", "org": "OpenAI", "score": "1,777", "note": "4,273 票 · 置信 ±11"},
            {"rank": 5, "model": "Claude Sonnet 5.5 (xHigh)", "org": "Anthropic", "score": "1,771", "note": "8,650 票 · 置信 ±8"},
        ],
    },
    {
        "id": "agent",
        "name": "智能体 / 工具调用",
        "icon": "bot",
        "desc": "长链路任务中调用工具、多步执行并保持稳定完成的能力。",
        "metric": "任务完成率（%，越高越好）",
        "score_label": "完成率",
        "source": "LMArena Agent 榜 · 2026-12-18",
        "pick": "Claude Fable 5.2 (Max)",
        "entries": [
            {"rank": 1, "model": "Claude Fable 5.2 (Max)", "org": "Anthropic", "score": "34.6%", "note": "15,564 票 · 置信 ±2.3", "tag": "Agent 首选"},
            {"rank": 2, "model": "GPT-6.3 Astra (Max)", "org": "OpenAI", "score": "29.4%", "note": "9,309 票 · 置信 ±2.5"},
            {"rank": 3, "model": "Claude Opus 5.5 (Max)", "org": "Anthropic", "score": "27.5%", "note": "11,163 票 · 置信 ±2.7"},
            {"rank": 4, "model": "Gemini 4 Neon (xHigh)", "org": "Google", "score": "24.0%", "note": "15,775 票 · 置信 ±1.6"},
            {"rank": 5, "model": "Gemini 4 Carbon (High)", "org": "Google", "score": "21.2%", "note": "65,446 票 · 置信 ±0.8"},
        ],
    },
    {
        "id": "vision",
        "name": "图像与文档理解",
        "icon": "image",
        "desc": "看懂图片、图表、扫描件和文档截图，是人类盲测偏好的多模态榜。",
        "metric": "多模态人类偏好（Elo，越高越好）",
        "score_label": "Elo",
        "source": "LMArena 视觉榜 · 2026-11-25",
        "pick": "Claude Fable 5 (High)",
        "entries": [
            {"rank": 1, "model": "Claude Fable 5 (High)", "org": "Anthropic", "score": "1,326", "note": "15,428 票 · 置信 ±7", "tag": "看图首选"},
            {"rank": 2, "model": "Claude Fable 5.1 (Max)", "org": "Anthropic", "score": "1,321", "note": "7,598 票 · 置信 ±8"},
            {"rank": 3, "model": "Claude Opus 5.5 (High)", "org": "Anthropic", "score": "1,321", "note": "6,457 票 · 置信 ±9"},
            {"rank": 4, "model": "Claude Opus 4.7", "org": "Anthropic", "score": "1,318", "note": "25,450 票 · 置信 ±7"},
            {"rank": 5, "model": "Claude Opus 5 (High)", "org": "Anthropic", "score": "1,317", "note": "19,202 票 · 置信 ±6"},
        ],
    },
    {
        "id": "search",
        "name": "联网搜索",
        "icon": "search",
        "desc": "需要引用实时网页作答、并核实引用是否站得住脚的检索任务。",
        "metric": "检索问答人类偏好（Elo，越高越好）",
        "score_label": "Elo",
        "source": "LMArena 搜索榜 · 2026-11-19",
        "pick": "Amazon-Web-Search-Agent",
        "entries": [
            {"rank": 1, "model": "Amazon-Web-Search-Agent", "org": "Amazon", "score": "1,266", "note": "1,565 票 · 置信 ±15", "tag": "检索首选"},
            {"rank": 2, "model": "Qwen3.8-Max", "org": "Alibaba", "score": "1,261", "note": "3,737 票 · 置信 ±11"},
            {"rank": 3, "model": "GPT-5.6 Sol (xHigh)", "org": "OpenAI", "score": "1,256", "note": "68,265 票 · 置信 ±7"},
            {"rank": 4, "model": "Claude Opus 4.6 (Search)", "org": "Anthropic", "score": "1,252", "note": "165,940 票 · 置信 ±5"},
            {"rank": 5, "model": "GPT-5.5 (Search)", "org": "OpenAI", "score": "1,246", "note": "127,296 票 · 置信 ±6"},
        ],
    },
    {
        "id": "imagegen",
        "name": "图像生成",
        "icon": "palette",
        "desc": "文生图任务，由人两两比较匿名生成结果后投票。",
        "metric": "文生图人类偏好（Elo，越高越好）",
        "score_label": "Elo",
        "source": "LMArena 文生图榜 · 2026-12-16",
        "pick": "GPT-Image-2.5 Sunburst",
        "entries": [
            {"rank": 1, "model": "GPT-Image-2.5 Sunburst", "org": "OpenAI", "score": "1,428", "note": "106,442 票 · 置信 ±5", "tag": "出图首选"},
            {"rank": 2, "model": "GPT-Image-2.6 Sunburst (Medium)", "org": "OpenAI", "score": "1,415", "note": "27,810 票 · 置信 ±7"},
            {"rank": 3, "model": "GPT-Image-2.5 Flare", "org": "OpenAI", "score": "1,399", "note": "105,176 票 · 置信 ±4"},
            {"rank": 4, "model": "GPT-Image-2 (Medium)", "org": "OpenAI", "score": "1,380", "note": "124,549 票 · 置信 ±4"},
            {"rank": 5, "model": "MAI-Image-2.7", "org": "Microsoft AI", "score": "1,378", "note": "6,846 票 · 置信 ±10"},
        ],
    },
    {
        "id": "videogen",
        "name": "视频生成",
        "icon": "video",
        "desc": "文生视频任务，由人两两比较匿名生成片段后投票。",
        "metric": "文生视频人类偏好（Elo，越高越好）",
        "score_label": "Elo",
        "source": "LMArena 文生视频榜 · 2026-12-16",
        "pick": "Muse Video 2",
        "entries": [
            {"rank": 1, "model": "Muse Video 2", "org": "Meta", "score": "1,595", "note": "1,285 票 · 置信 ±32", "tag": "视频首选"},
            {"rank": 2, "model": "Gemini Omni 1.2 Flash", "org": "Google", "score": "1,539", "note": "57,301 票 · 置信 ±9"},
            {"rank": 3, "model": "Gemini Omni 1.1 Flash", "org": "Google", "score": "1,513", "note": "1,787 票 · 置信 ±16"},
            {"rank": 4, "model": "Gemini Omni Flash", "org": "Google", "score": "1,511", "note": "66,087 票 · 置信 ±8"},
            {"rank": 5, "model": "Kling 4.0", "org": "Kling", "score": "1,507", "note": "1,353 票 · 置信 ±17"},
        ],
    },
    {
        "id": "cost",
        "name": "低成本 / 性价比",
        "icon": "coins",
        "desc": "按每百万 token 混合单价（输入:输出 = 3:1）从低到高排列，只看价格、不代表能力。",
        "metric": "每百万 token 价格（越低越省钱）",
        "score_label": "/ 1M tokens",
        "source": "OpenRouter 实时标价 · 2026-12-21",
        "pick": "Mistral Nemo",
        "entries": [
            {"rank": 1, "model": "Mistral Nemo", "org": "Mistral", "score": "$0.029", "note": "上下文 131K", "tag": "最省钱"},
            {"rank": 2, "model": "Ling 3.0 Flash", "org": "inclusionAI", "score": "$0.032", "note": "上下文 262K"},
            {"rank": 3, "model": "GLM 5.3 Flash (batch)", "org": "Z.ai", "score": "$0.034", "note": "上下文 1.049M"},
            {"rank": 4, "model": "Inkling 2 Mini", "org": "Thinking Machines", "score": "$0.043", "note": "上下文 1.049M"},
            {"rank": 5, "model": "Nemotron 3.5 Lightning", "org": "NVIDIA", "score": "$0.044", "note": "上下文 262K"},
        ],
    },
    {
        "id": "intelligence",
        "name": "综合智能",
        "icon": "brain",
        "desc": "跨智能体、编程、通用知识与科学推理的综合能力指数，适合看“上限”。",
        "metric": "Artificial Analysis 智能指数（越高越好）",
        "score_label": "指数",
        "source": "Artificial Analysis · 2026-12-21",
        "pick": "Claude Fable 5.2 (Max)",
        "entries": [
            {"rank": 1, "model": "Claude Fable 5.2 (Max)", "org": "Anthropic", "score": "65", "note": "每任务成本 $26.54 · 上下文 1M", "tag": "综合最聪明"},
            {"rank": 2, "model": "GPT-6.3 Astra (Max)", "org": "OpenAI", "score": "64", "note": "每任务成本 $6.13 · 上下文 1M"},
            {"rank": 3, "model": "Gemini 4 Neon (Xhigh)", "org": "Google", "score": "62", "note": "每任务成本 $6.44 · 上下文 1M"},
            {"rank": 4, "model": "Gemini 4 Carbon (High)", "org": "Google", "score": "60", "note": "每任务成本 $7.76 · 上下文 1M"},
            {"rank": 5, "model": "Claude Opus 5.5 (Max)", "org": "Anthropic", "score": "59", "note": "每任务成本 $10.04 · 上下文 1M"},
        ],
    },
    {
        "id": "open",
        "name": "开源 / 开放权重",
        "icon": "box",
        "desc": "可下载权重、本地部署或私有化微调的开放权重模型，按综合偏好排名。",
        "metric": "开放权重模型人类偏好（Elo，越高越好）",
        "score_label": "Elo",
        "source": "LMArena 开放权重榜 · 2026-12-15",
        "pick": "Kimi K3 (Max)",
        "entries": [
            {"rank": 1, "model": "Kimi K3 (Max)", "org": "Moonshot AI", "score": "1,488", "note": "开放权重 · 自定义许可", "tag": "开源最强"},
            {"rank": 2, "model": "Kimi K3.1 Pro (Max)", "org": "Moonshot AI", "score": "1,484", "note": "开放权重 · 自定义许可"},
            {"rank": 3, "model": "GLM-5.3 (Max)", "org": "Z.ai", "score": "1,481", "note": "开放权重 · MIT 许可"},
            {"rank": 4, "model": "MiMo-V2.6-Pro", "org": "Xiaomi", "score": "1,480", "note": "开放权重 · MIT 许可"},
            {"rank": 5, "model": "GLM-5.2 (Max)", "org": "Z.ai", "score": "1,475", "note": "开放权重 · MIT 许可"},
        ],
    },
    {
        "id": "domestic",
        "name": "国内 AI",
        "icon": "flag",
        "desc": "国内厂商主流大模型在中文问答、知识、推理与创作等场景下的综合表现。",
        "metric": "中文场景综合偏好（Elo，越高越好）",
        "score_label": "Elo",
        "source": "SuperCLUE / LMArena 中文榜 · 2026-12-18",
        "pick": "DeepSeek-V4",
        "entries": [
            {"rank": 1, "model": "DeepSeek-V4", "org": "DeepSeek", "score": "1,516", "note": "中文问答与推理领先 · 上下文 128K", "tag": "国产首选"},
            {"rank": 2, "model": "Kimi K3 (Max)", "org": "Moonshot AI", "score": "1,488", "note": "长文本与检索强"},
            {"rank": 3, "model": "GLM-5.3 (Max)", "org": "Z.ai", "score": "1,481", "note": "多模态与工具调用"},
            {"rank": 4, "model": "Qwen3.8-Max", "org": "Alibaba", "score": "1,470", "note": "综合能力强 · 生态完善"},
            {"rank": 5, "model": "MiMo-V2.6-Pro", "org": "Xiaomi", "score": "1,465", "note": "轻量高效"},
        ],
    },
]


def get_ranking() -> dict[str, Any]:
    """返回内置排行快照（深拷贝，避免调用方修改模块级常量）。"""
    return {
        "updated_at": UPDATED_AT,
        "methodology": METHODOLOGY,
        "sources": [dict(s) for s in SOURCES],
        "scenarios": _attach_urls([
            {**s, "entries": [dict(e) for e in s["entries"]]}
            for s in SCENARIOS
        ]),
    }


def merge_ranking(base: dict[str, Any], stored_content: str | None) -> dict[str, Any]:
    """把入库的 AI 更新结果合并进内置快照；方法论与数据来源始终沿用内置值。"""
    if not stored_content:
        return {**base, "ai_updated": False, "update_summary": [], "global_uncertain": ""}
    try:
        data = json.loads(stored_content)
    except (TypeError, ValueError):
        return {**base, "ai_updated": False, "update_summary": [], "global_uncertain": ""}
    if not isinstance(data, dict) or not isinstance(data.get("scenarios"), list) or not data["scenarios"]:
        return {**base, "ai_updated": False, "update_summary": [], "global_uncertain": ""}
    stored_scenarios = [s for s in data["scenarios"] if isinstance(s, dict)]
    # 补齐：内置新增、但入库版本里没有的场景（例如新加的「国内 AI」），避免被旧榜单覆盖。
    stored_ids = {s.get("id") for s in stored_scenarios}
    for bs in base["scenarios"]:
        if bs.get("id") not in stored_ids:
            stored_scenarios.append(dict(bs))
    return {
        "updated_at": data.get("updated_at") or base["updated_at"],
        "methodology": base["methodology"],
        "sources": base["sources"],
        "scenarios": _attach_urls(stored_scenarios),
        "update_summary": data.get("update_summary") or [],
        "global_uncertain": data.get("global_uncertain") or "",
        "ai_updated": True,
    }
