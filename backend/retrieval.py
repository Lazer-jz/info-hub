"""本地信息检索：为「AI 对话」按问题相关度挑选参考材料。

复用两个 GitHub 开源项目：
  - jieba（fxsjy/jieba，MIT）：中文分词，让中文提问与中文摘要能按词匹配；
  - rank_bm25（dorianbrown/rank_bm25，Apache-2.0）：BM25 词法检索，纯 Python + NumPy，
    对几百篇量级足够快、零外部服务。

目的：对话上下文不再「无脑取最新 N 条」，而是选取与当前问题最相关的材料，
     回答更聚焦、引用更准、送入 LLM 的 token 更少。
"""
from __future__ import annotations

import logging
import re

from . import db

log = logging.getLogger("retrieval")

_CJK = re.compile(r"[\u4e00-\u9fff]")
_WORD = re.compile(r"[A-Za-z0-9]+")

_jieba_ready = False


def _ensure_jieba() -> None:
    global _jieba_ready
    if _jieba_ready:
        return
    try:
        import jieba
        jieba.setLogLevel(logging.WARNING)  # 关闭 "Building prefix dict..." 输出
        jieba.initialize()
        _jieba_ready = True
    except Exception as e:  # noqa: BLE001
        log.warning("jieba 初始化失败，退化到纯英文分词: %s", e)


def tokenize(text: str) -> list[str]:
    """中英混合分词：中文交给 jieba，英文/数字按词切分。返回去重后的词元列表。"""
    s = (text or "").lower()
    tokens: list[str] = []
    if _CJK.search(s):
        _ensure_jieba()
        try:
            import jieba
            tokens += [t.strip() for t in jieba.lcut_for_search(s) if t.strip()]
        except Exception:  # noqa: BLE001
            pass
    # 英文/数字词（纯英文文本或中英混合都补上，便于匹配模型名等专有词）
    tokens += [t for t in _WORD.findall(s) if len(t) > 1]

    seen: set[str] = set()
    out: list[str] = []
    for t in tokens:
        if not t:
            continue
        # 仅保留中文词元或英文/数字词元，丢弃纯标点（如 jieba 切出的 "-"）
        if not (_CJK.search(t) or _WORD.fullmatch(t)):
            continue
        # 单个汉字意义有限，丢弃；单个英文单词保留（如 "ai"）
        if _CJK.search(t) and len(t) < 2:
            continue
        if t in seen:
            continue
        seen.add(t)
        out.append(t)
    return out


def _doc_text(a: dict) -> str:
    """参与检索的字段：中文摘要优先，辅以标题、标签。"""
    parts = [
        a.get("summary") or "",
        a.get("title") or "",
        " ".join(a.get("tags") or []),
    ]
    return " ".join(p for p in parts if p)


def retrieve(board_id: str, question: str, top_k: int = 8) -> list[dict]:
    """返回与问题最相关的文章列表（按相关度降序）。

    - 无问题或问题为空：直接返回最新文章，保持旧行为。
    - 检索失败 / 无词匹配：回退为最新文章。
    """
    articles = db.list_articles(board_id, limit=120, min_importance=0)
    if not articles:
        return []
    q = (question or "").strip()
    if not q:
        return articles[:top_k]

    corpus = [_doc_text(a) for a in articles]
    try:
        from rank_bm25 import BM25Okapi
        tokenized = [tokenize(d) for d in corpus]
        bm25 = BM25Okapi(tokenized)
        scores = bm25.get_scores(tokenize(q))
    except Exception as e:  # noqa: BLE001
        log.warning("BM25 检索失败，回退最新文章: %s", e)
        return articles[:top_k]

    # 相关度降序；并列时保持原有时间顺序（list_articles 已按时间降序）。
    order = sorted(range(len(articles)), key=lambda i: scores[i], reverse=True)
    picked = [articles[i] for i in order if scores[i] > 0]
    if len(picked) < top_k:
        for i in order:
            if articles[i] not in picked:
                picked.append(articles[i])
            if len(picked) >= top_k:
                break
    return picked[:top_k]
