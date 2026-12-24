"""阅读深度本地判定（零 token）：在 AI 未输出 depth 时兜底。

判定目标：把每条资讯归为「精读(deep)」或「扫读(skim)」，供用户分级阅读。
信号（确定性、可解释）：
  1. 信息密度 —— 正文长度；
  2. 数据/论证信号 —— 数字、百分比、指标、研究/实验/报告等关键词；
  3. 综合质量分 importance（相关性 × 权威因子）；
  4. 决策相关核心板块加权。

说明：这只是兜底；正常流程由 DeepSeek 在摘要时顺带输出 depth（同一请求、零额外延迟），
     本函数仅在 AI 未返回 depth、或回填历史数据时使用。
"""
from __future__ import annotations

import re

from . import config

# 数据/论证信号：命中越多，越需要精读原文（看统计口径、样本、推导过程）
_DATA_PATTERN = re.compile(
    r"\d+(?:\.\d+)?%?|百分点|同比|环比|翻倍|指数|PMI|CPI|PPI|GDP|利率|收益率|"
    r"样本|对照组|随机|实验|研究|论文|报告|结论|证明|表明|数据显示|统计|"
    r"亿美元|万亿元|股价|估值|增速|回落|攀升|突破|创"
)


def infer_read_depth(board_id: str, article: dict) -> str:
    """返回 'deep'（精读）或 'skim'（扫读）。"""
    title = article.get("title", "") or ""
    content = article.get("content", "") or ""
    summary = article.get("summary", "") or ""
    importance = float(article.get("importance", 0) or 0)

    clen = len(content or "")
    # 正文几乎为空（仅标题/一句话）：无正文可读，判扫读
    if clen < 30:
        return "skim"

    text = f"{title} {content[:1500]} {summary}"
    score = 0

    # 1) 信息密度
    if clen >= 600:
        score += 2
    elif clen >= 200:
        score += 1

    # 2) 数据/论证信号
    hits = len(_DATA_PATTERN.findall(text))
    if hits >= 3:
        score += 3
    elif hits >= 1:
        score += 1

    # 3) 综合质量分（相关性 × 权威）
    if importance >= 7:
        score += 2
    elif importance >= 4:
        score += 1

    # 4) 决策相关核心板块加权（经济/金融/领先指标）
    if board_id in config.READ_DEPTH_DEEP_BOARDS:
        score += 1

    return "deep" if score >= 4 else "skim"
