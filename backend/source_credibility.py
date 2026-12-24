"""来源可信度评分：纯本地、确定性，不调用 LLM、不产生 token 开支。

用两个维度评估来源，避免把「知名度 / 域名」误当成「权威性」：
  - 权威层级 tier（1-4）：决定「来源可信度分数」与重要性权威因子；
  - 信源类型 kind：区分 同行评审 / 官方机构 / 通讯社 / 主流媒体 / 学术机构 /
    预印本 / 官方信源(企业博客) / 新闻稿 / 平台 / 一般 / 可疑，
    让用户看清来源的性质与中立性，而不是一个笼统的「权威/可靠」标签。
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from urllib.parse import urlparse

# ---------- 信源类型定义 ----------
# kind -> (tier 权威层级, 中文标签, 域名权威基础分 0-70)
# tier 反映「是否可作为事实依据」，kind 标签反映「来源性质与中立性」。
_KINDS = {
    "journal":    (1, "同行评审", 70),
    "official":   (1, "官方机构", 70),
    "wire":       (1, "通讯社",   70),
    "media":      (2, "主流媒体", 55),
    "academic":   (2, "学术机构", 55),
    "preprint":   (3, "预印本",   40),
    "blog":       (3, "官方信源", 42),
    "aggregator": (3, "新闻稿",   38),
    "platform":   (3, "平台",     40),
    "unknown":    (3, "一般",     38),
    "junk":       (4, "可疑",     15),
}

# 权威层级 -> 重要性权威因子（importance = 相关性 × 因子）
_AUTH_FACTOR = {1: 1.0, 2: 0.92, 3: 0.78, 4: 0.45}

# ---------- 域名 -> 类型 ----------
# 同行评审期刊 / 学术协会 / 学术出版商
_JOURNAL = {
    "nature.com", "science.org", "thelancet.com", "nejm.org", "cell.com",
    "pnas.org", "plos.org", "aaas.org", "ieee.org", "acm.org",
    "springer.com", "elsevier.com", "sciencedirect.com",
    "pubmed.ncbi.nlm.nih.gov", "psychologicalscience.org", "ams.org",
}
# 政府 / 国际组织 / 央行 / 统计机构
_OFFICIAL = {
    "who.int", "un.org", "worldbank.org", "imf.org", "federalreserve.gov",
    "ecb.europa.eu", "europa.eu", "nasa.gov", "noaa.gov", "nih.gov",
    "cdc.gov", "nsf.gov", "stats.gov.cn", "oecd.org",
}
# 通讯社 / 电讯
_WIRE = {
    "reuters.com", "apnews.com", "bbc.com", "bbc.co.uk", "afp.com", "xinhuanet.com",
}
# 主流 / 专业 / 行业媒体
_MEDIA = {
    "npr.org", "france24.com", "ft.com", "nytimes.com", "economist.com",
    "bloomberg.com", "wsj.com", "cnn.com", "cnbc.com", "marketwatch.com",
    "techcrunch.com", "theverge.com", "wired.com", "arstechnica.com",
    "technologyreview.com", "quantamagazine.org", "scientificamerican.com",
    "billboard.com", "variety.com", "nme.com", "indiewire.com",
    "cartoonbrew.com", "dpreview.com", "artforum.com",
    "aeon.co", "dailynous.com", "philosophersmag.com",
    "mongabay.com", "edweek.org", "educationweek.org",
    "lithub.com", "theatlantic.com", "harpers.org",
    "reutersagency.com",
}
# 预印本（未经同行评审）
_PREPRINT = {"arxiv.org", "biorxiv.org", "medrxiv.org"}
# 官方 / 企业自营博客（对自身信息权威，但有立场）
_BLOG = {
    "openai.com", "deepmind.google", "anthropic.com",
    "blackrockneurotech.com", "braingate.org", "weaviate.io", "pinecone.io",
}
# 新闻稿聚合 / 转载
_AGGREGATOR = {
    "phys.org", "sciencedaily.com", "medicalxpress.com",
    "roboticsandautomationnews.com", "ens-newswire.com",
}
# 平台 / 社区托管
_PLATFORM = {"github.com", "huggingface.co"}

_DOMAIN_KIND: dict[str, str] = {}
for _kind, _domains in (
    ("journal", _JOURNAL), ("official", _OFFICIAL), ("wire", _WIRE),
    ("media", _MEDIA), ("preprint", _PREPRINT), ("blog", _BLOG),
    ("aggregator", _AGGREGATOR), ("platform", _PLATFORM),
):
    for _d in _domains:
        _DOMAIN_KIND[_d] = _kind

# 可疑特征（内容农场 / 短链 / 可疑 TLD），命中直接降为 junk
_JUNK_SUFFIX = {
    "examiner.com", "hubpages.com", "thefrisky.com", "shareably.net", "viralthread.com",
    "newsbreak.com", "buzzfeednews.com",
}
_SHORTLINK_DOMAINS = {"bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd", "buff.ly"}

_IP_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")


def _domain_of(url: str) -> str:
    """提取纯域名（去掉协议、www、路径、端口）。"""
    u = (url or "").strip()
    if not u:
        return ""
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", u):
        u = "https://" + u
    try:
        host = urlparse(u).hostname or ""
    except ValueError:
        host = ""
    host = host.lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def _classify(domain: str) -> str:
    """域名 -> 信源类型；未知域名给 unknown，政府/教育域名按 TLD 规则识别。"""
    domain = (domain or "").lower().strip()
    if not domain:
        return "unknown"
    if domain in _JUNK_SUFFIX or domain in _SHORTLINK_DOMAINS or _IP_RE.match(domain):
        return "junk"
    if domain in _DOMAIN_KIND:
        return _DOMAIN_KIND[domain]
    # 子域名后缀匹配：news.mongabay.com -> mongabay.com
    parts = domain.split(".")
    for i in range(1, max(1, len(parts) - 1)):
        cand = ".".join(parts[i:])
        if cand in _DOMAIN_KIND:
            return _DOMAIN_KIND[cand]
    # 政府 / 教育域名 TLD 规则（覆盖 .gov、.gov.cn、.gov.uk、.edu.cn、.ac.uk、.ac.cn 等）
    if "gov" in parts:
        return "official"
    if "edu" in parts or "ac" in parts:
        return "academic"
    return "unknown"


def _tier_of(domain: str) -> int:
    return _KINDS[_classify(domain)][0]


def _parse_time(value) -> datetime | None:
    """解析多种时间格式；失败返回 None（视为无时间）。"""
    if not value:
        return None
    s = str(value).strip()
    if not s:
        return None
    # 常见 ISO 格式
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d", "%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S %Z"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    # email.utils 能解析 RFC 2822
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(s)
    except Exception:  # noqa: BLE001
        return None


def _recency_score(published_at) -> int:
    """时效 0-20 分：越新越高，无时间 0 分。"""
    dt = _parse_time(published_at)
    if dt is None:
        return 0
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    age_days = (datetime.now(timezone.utc) - dt).days
    if age_days < 0:
        age_days = 0
    if age_days <= 7:
        return 20
    if age_days <= 30:
        return 16
    if age_days <= 90:
        return 12
    if age_days <= 180:
        return 8
    if age_days <= 365:
        return 4
    return 0


def _accessibility_score(url: str, domain: str) -> int:
    """可访问性 0-10 分：https、非 IP、非短链。"""
    score = 0
    if (url or "").strip().startswith("https://"):
        score += 6
    if domain and not _IP_RE.match(domain):
        score += 2
    if domain not in _SHORTLINK_DOMAINS:
        score += 2
    return score


def score_source(url: str = "", source_name: str = "", published_at=None) -> dict:
    """对单个来源打分，返回 {score, level, tier, kind, label, type_label, domain, reasons[]}。

    - score/level：来源可信度（域名权威基础分 + 时效 + 可访问性）；
    - kind/label：信源类型（同行评审 / 官方机构 / 通讯社 / 主流媒体 / 学术机构 /
      预印本 / 官方信源 / 新闻稿 / 平台 / 一般 / 可疑）。
    """
    domain = _domain_of(url)
    kind = _classify(domain)
    tier, label, base = _KINDS[kind]
    recency = _recency_score(published_at)
    access = _accessibility_score(url, domain)

    score = max(0, min(100, base + recency + access))
    level = "高" if score >= 75 else ("中" if score >= 50 else "低")

    reasons = [f"信源类型：{label}（{domain or '未知域名'}）"]
    if kind == "preprint":
        reasons.append("预印本未经同行评审，结论需谨慎采信")
    elif kind == "blog":
        reasons.append("官方/企业自营信源，对自身信息权威，但有立场")
    elif kind == "aggregator":
        reasons.append("新闻稿聚合/转载，非一手采编")
    if recency == 0:
        reasons.append("时效未知或已超过一年")
    elif recency < 12:
        reasons.append("时效较旧")
    if not domain:
        reasons.append("缺少可识别域名")
    if kind == "junk":
        reasons.append("域名命中可疑/短链特征，建议谨慎采信")

    return {
        "score": score,
        "level": level,
        "tier": tier,
        "kind": kind,
        "label": label,
        "type_label": label,
        "domain": domain,
        "reasons": reasons,
    }


def authority_factor(url: str = "", source_name: str = "") -> float:
    """返回权威因子（0.45~1.0），用于多维评分 importance = 相关性 × 权威因子。

    同行评审/官方机构/通讯社不打折；主流媒体轻微打折；预印本/官方博客/新闻稿/平台
    明显打折；可疑来源大幅降权。
    """
    domain = _domain_of(url)
    tier = _tier_of(domain)
    return _AUTH_FACTOR.get(tier, 0.78)


def score_articles(articles: list[dict]) -> dict:
    """聚合多条来源，得出板块简报置信度。

    返回 {score, level, avg_source, sufficiency, low_count, total, reasons[]}。
    置信度 = 来源均值 × 0.6 + 材料充分性 × 0.4 − 低可信源惩罚。
    """
    if not articles:
        return {"score": 0, "level": "低", "avg_source": 0, "sufficiency": 0,
                "low_count": 0, "total": 0, "reasons": ["无材料"]}

    scores = []
    low_count = 0
    kind_counter: dict[str, int] = {}
    for a in articles:
        r = score_source(a.get("url", ""), a.get("source_name", ""), a.get("published_at"))
        scores.append(r["score"])
        kind_counter[r["kind"]] = kind_counter.get(r["kind"], 0) + 1
        if r["level"] == "低":
            low_count += 1

    avg_source = sum(scores) / len(scores)
    total = len(articles)
    sufficiency = min(100, total * 10)  # 10 条以上满分
    low_ratio = low_count / total
    penalty = 10 if low_ratio > 0.3 else 0

    confidence = avg_source * 0.6 + sufficiency * 0.4 - penalty
    confidence = max(0, min(100, round(confidence, 1)))
    level = "高" if confidence >= 75 else ("中" if confidence >= 50 else "低")

    reasons = [f"来源可信度均值 {avg_source:.0f}/100（{total} 条）",
               f"材料充分性 {sufficiency:.0f}/100"]
    for kind, cnt in kind_counter.items():
        if kind in ("preprint", "blog", "aggregator") and cnt:
            reasons.append(f"含 {cnt} 条{_KINDS[kind][1]}（需谨慎）")
    if low_count:
        reasons.append(f"含 {low_count} 条低可信来源")
    if penalty:
        reasons.append("低可信来源占比超 30%，已下调置信度")

    return {
        "score": confidence,
        "level": level,
        "avg_source": round(avg_source, 1),
        "sufficiency": sufficiency,
        "low_count": low_count,
        "total": total,
        "reasons": reasons,
    }
