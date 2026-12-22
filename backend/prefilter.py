"""本地粗筛：在 AI 打分前，用板块「搜索要求」快速过滤明显无关的文章，减少 DeepSeek 调用。

复用两个 GitHub 开源项目：
  - jieba（fxsjy/jieba，MIT）：中文分词，从搜索要求里提取关键词；
  - rapidfuzz（maxbachmann/RapidFuzz，MIT）：C++ 实现的极快模糊匹配，
    兜底判断标题/正文是否触及关键词（比 difflib 快几十倍，且对中文有效）。

定位：只做「明显无关才跳过」的保守过滤——只有当标题/正文与所有关键词都不沾边时才跳过，
     不改变相关文章的判定，避免误杀；未配置搜索要求的板块一律全量打分（保持旧行为）。
"""
from __future__ import annotations

import logging

from . import db
from .retrieval import tokenize

log = logging.getLogger("prefilter")

# 搜索要求里的功能词/泛词，不作为筛选关键词
_STOP = {
    "重点", "关注", "聚焦", "忽略", "排除", "过滤", "只", "仅", "收录", "相关",
    "无关", "内容", "资讯", "新闻", "信息", "板块", "本", "该", "的", "了", "与",
    "和", "及", "或", "等", "不", "不要", "要", "是", "以及", "这些", "那些",
    "中", "内", "方面", "领域", "主题", "话题", "涉及", "包含", "包括", "比如",
    "例如", "如", "有关", "主要", "优先", "内容", "文章", "报告", "研究",
}


def _keywords(req: str) -> list[str]:
    """从搜索要求里提取关键词：分词后去停用词、去单字、去重。"""
    out: list[str] = []
    for t in tokenize(req):
        if len(t) < 2:
            continue
        if t in _STOP:
            continue
        if t not in out:
            out.append(t)
    return out


def _fuzzy_hit(kw: str, text: str, threshold: int = 70) -> bool:
    """关键词是否出现在文本里（含子串/近似匹配，中文友好）。"""
    if not kw or not text:
        return False
    if kw in text:
        return True
    try:
        from rapidfuzz import fuzz
        return fuzz.partial_ratio(kw, text) >= threshold
    except Exception:  # noqa: BLE001
        return False


def should_score(board_id: str, title: str, body: str) -> bool:
    """判断文章是否值得送 DeepSeek 打分。

    - 未配置搜索要求：一律 True（保持旧行为，全量打分）。
    - 配置了搜索要求：标题/正文与所有关键词都不沾边 → False（跳过，省 token）。
    """
    req = db.get_search_req(board_id)
    if not req:
        return True
    kws = _keywords(req)
    if not kws:
        return True
    title_l = (title or "").lower()
    body_l = (body or "")[:600].lower()
    full = f"{title_l} {body_l}"
    # 1) 精确词元命中
    if set(tokenize(full)) & set(kws):
        return True
    # 2) 模糊匹配兜底
    for kw in kws:
        if _fuzzy_hit(kw, title_l) or _fuzzy_hit(kw, body_l):
            return True
    return False
