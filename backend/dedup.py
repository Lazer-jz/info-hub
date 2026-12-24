"""三级去重（借鉴 ai-news-brief，但去掉本地向量模型以适配 16GB 内存机器）。

第一级：SimHash 指纹，汉明距离 <= 3 视为近似重复（转载/镜像）。
第二级：标题归一化 + 字符 bigram Jaccard / SequenceMatcher，识别跨媒体同事件改写。
第三级：语义向量——jieba 词频向量（L2 归一化）+ 余弦相似度，识别「标题不同但内容实质相同」的跨源改写。

纯 Python + jieba（已在依赖中）实现，不加载 sentence-transformers，内存占用极低、零 token。
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import unicodedata
from collections import Counter
from difflib import SequenceMatcher

from . import config

_PUNCT = re.compile(r"[\s\W_]+", re.UNICODE)

# 语义向量：取词频最高的前 N 个词元，L2 归一化后作稀疏向量（json 存储）
_VEC_TOP = 120


def normalize_title(title: str) -> str:
    """归一化标题：NFKC、去标点、统一大小写，用于跨源比对。"""
    t = unicodedata.normalize("NFKC", title or "").lower()
    t = _PUNCT.sub("", t)
    return t


def _tokens(text: str) -> list[str]:
    """中英混合分词：中文按字符 bigram，英文按单词。"""
    text = unicodedata.normalize("NFKC", text or "").lower()
    words = re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]", text)
    toks: list[str] = []
    for w in words:
        if re.match(r"[\u4e00-\u9fff]", w):
            # 相邻汉字组成 bigram
            toks.append(w)
        else:
            toks.append(w)
    bigrams = []
    han = [w for w in words if re.match(r"[\u4e00-\u9fff]", w)]
    for i in range(len(han) - 1):
        bigrams.append(han[i] + han[i + 1])
    return toks + bigrams


def simhash(text: str) -> str:
    """返回 64 位 SimHash 的十六进制字符串。"""
    toks = _tokens(text)
    if not toks:
        return "0" * 16
    v = [0] * 64
    for tok in toks:
        h = int.from_bytes(hashlib.md5(tok.encode("utf-8")).digest()[:8], "big")
        for i in range(64):
            v[i] += 1 if (h >> i) & 1 else -1
    bits = 0
    for i in range(64):
        if v[i] > 0:
            bits |= 1 << i
    return f"{bits:016x}"


def hamming(h1: str, h2: str) -> int:
    try:
        x = int(h1, 16) ^ int(h2, 16)
    except (ValueError, TypeError):
        return 64
    return bin(x).count("1")


def _bigrams(s: str) -> set[str]:
    return {s[i:i + 2] for i in range(max(0, len(s) - 1))}


def _semantic_tokens(text: str) -> list[str]:
    """语义向量用分词：中文用 jieba 切词，英文/数字按单词。"""
    text = unicodedata.normalize("NFKC", text or "").lower()
    if not text:
        return []
    toks: list[str] = []
    # 英文/数字连续串
    toks += [w for w in re.findall(r"[a-z0-9]{2,}", text)]
    # 中文用 jieba 分词（已加入依赖），失败回退到单字
    han_spans = re.findall(r"[\u4e00-\u9fff]+", text)
    if han_spans:
        try:
            import jieba
            for span in han_spans:
                toks += [w for w in jieba.cut(span) if w.strip()]
        except Exception:  # noqa: BLE001
            toks += [c for c in "".join(han_spans)]
    return toks


def content_vector(text: str) -> str:
    """返回语义向量（json 字符串）：词频 top-N + L2 归一化。

    归一化后，两向量的点积即余弦相似度，可直接比较。
    """
    toks = _semantic_tokens(text)
    if not toks:
        return "{}"
    # 高频词更能代表主题，但短文本词频多为 1，故直接取 top-N 词频并 L2 归一化
    top = Counter(toks).most_common(_VEC_TOP)
    norm = math.sqrt(sum(c * c for _, c in top))
    if norm == 0:
        return "{}"
    vec = {w: c / norm for w, c in top}
    return json.dumps(vec, ensure_ascii=False, separators=(",", ":"))


def _parse_vector(s: str) -> dict[str, float]:
    try:
        v = json.loads(s or "{}")
        return v if isinstance(v, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


def content_similarity(va: str, vb: str) -> float:
    """两个语义向量的余弦相似度（L2 归一化后即点积）。"""
    a = _parse_vector(va)
    b = _parse_vector(vb)
    if not a or not b:
        return 0.0
    # 只对共同词元求点积，稀疏且快
    common = a.keys() & b.keys()
    if not common:
        return 0.0
    return sum(a[w] * b[w] for w in common)


def title_similarity(a: str, b: str) -> float:
    na, nb = normalize_title(a), normalize_title(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    # SequenceMatcher 对短标题敏感，bigram Jaccard 对改写鲁棒，取较大者
    seq = SequenceMatcher(None, na, nb).ratio()
    ga, gb = _bigrams(na), _bigrams(nb)
    jac = len(ga & gb) / len(ga | gb) if (ga | gb) else 0.0
    return max(seq, jac)


def is_duplicate(candidate: dict, existing: list[dict]) -> bool:
    """判断候选文章是否与已有文章重复。
    candidate: {title, simhash, norm_title, content_vector}
    existing : db.get_candidates_for_sim() 返回的列表
    """
    ch = candidate.get("simhash", "")
    ct = candidate.get("norm_title") or normalize_title(candidate.get("title", ""))
    cv = candidate.get("content_vector", "")
    for e in existing:
        if ch and e.get("simhash") and hamming(ch, e["simhash"]) <= config.SIMHASH_THRESHOLD:
            return True
        et = e.get("norm_title", "")
        if ct and et and title_similarity(ct, et) >= config.TITLE_SIM_THRESHOLD:
            return True
        # 第三级：语义向量余弦相似度（识别标题不同但内容实质相同的跨源改写）
        ev = e.get("content_vector", "")
        if cv and ev and content_similarity(cv, ev) >= config.CONTENT_SIM_THRESHOLD:
            return True
    return False
