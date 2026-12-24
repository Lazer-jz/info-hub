"""来源可信度评分：纯本地、确定性，不调用 LLM、不产生 token 开支。

借鉴 GitHub 信息可信度工具的思路（Entropia 的 Support Index 单源审计、
Local Deep Research 的期刊声誉评分），用「内置域名权威表 + 时效 + 可访问性」
对单条来源给出 0-100 的「来源可信度」分与高/中/低三档；并聚合出板块简报的置信度。

设计要点：
  - 零网络、零 token：全部基于本地规则，符合「不使用不产生开支」的原则；
  - 确定性：同一来源总是给出同一分数，可回溯、可审计；
  - 保守：未知域名给基础分而非高分，宁低勿高。
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from urllib.parse import urlparse

# ---------- 域名权威分级 ----------
# Tier 1（权威）：政府/国际组织/央行、顶级学术期刊与预印本、权威通讯社、AI 巨头官方。
_TIER1 = {
    "who.int", "un.org", "worldbank.org", "imf.org", "federalreserve.gov",
    "ecb.europa.eu", "nasa.gov", "noaa.gov", "nih.gov", "cdc.gov", "nsf.gov",
    "nature.com", "science.org", "thelancet.com", "nejm.org", "cell.com",
    "pnas.org", "plos.org", "aaas.org", "arxiv.org", "biorxiv.org", "medrxiv.org",
    "pubmed.ncbi.nlm.nih.gov", "ieee.org", "acm.org", "springer.com", "elsevier.com",
    "sciencedirect.com", "openai.com", "deepmind.google", "anthropic.com",
    "huggingface.co", "github.com", "reuters.com", "apnews.com", "bbc.com", "bbc.co.uk",
    "nytimes.com", "economist.com", "ft.com", "bloomberg.com", "wsj.com",
}

# Tier 2（可靠）：主流科技/财经媒体、知名学会、头部公司博客、权威机构。
_TIER2 = {
    "techcrunch.com", "theverge.com", "wired.com", "arstechnica.com",
    "technologyreview.com", "quantamagazine.org", "scientificamerican.com",
    "cnn.com", "cnbc.com", "marketwatch.com", "phys.org", "sciencedaily.com",
    "medicalxpress.com", "spectrum.ieee.org", "france24.com", "npr.org",
    "mit.edu", "stanford.edu", "harvard.edu", "berkeley.edu", "ox.ac.uk", "cam.ac.uk",
    "billboard.com", "variety.com", "nme.com", "indiewire.com", "cartoonbrew.com",
    "dpreview.com", "aeon.co", "dailynous.com", "philosophersmag.com",
    "mongabay.com", "ens-newswire.com", "braingate.org", "blackrockneurotech.com",
    "roboticsandautomationnews.com", "weaviate.io", "pinecone.io", "ams.org",
    "edweek.org", "educationweek.org", "psychologicalscience.org", "artforum.com",
}

# 可疑特征（内容农场 / 短链 / 可疑 TLD），命中直接降为 Tier 4。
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


def _tier_of(domain: str) -> int:
    """返回 1/2/3/4；未知域名给 Tier 3。"""
    if not domain:
        return 3
    if domain in _JUNK_SUFFIX or domain in _SHORTLINK_DOMAINS:
        return 4
    if domain in _TIER1:
        return 1
    if domain in _TIER2:
        return 2
    # 子域名后缀匹配：news.mongabay.com -> mongabay.com
    parts = domain.split(".")
    for i in range(1, max(1, len(parts) - 1)):
        cand = ".".join(parts[i:])
        if cand in _TIER1:
            return 1
        if cand in _TIER2:
            return 2
    if domain.endswith(".gov"):
        return 1
    if domain.endswith(".edu") or domain.endswith(".ac.uk"):
        return 2
    if _IP_RE.match(domain):
        return 4
    return 3


_TIER_SCORE = {1: 70, 2: 55, 3: 38, 4: 15}
_TIER_LABEL = {1: "权威", 2: "可靠", 3: "一般", 4: "可疑"}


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
    """对单个来源打分，返回 {score, level, tier, label, reasons[]}。"""
    domain = _domain_of(url)
    tier = _tier_of(domain)
    domain_score = _TIER_SCORE[tier]
    recency = _recency_score(published_at)
    access = _accessibility_score(url, domain)

    score = domain_score + recency + access
    score = max(0, min(100, score))
    level = "高" if score >= 75 else ("中" if score >= 50 else "低")

    reasons = [f"域名权威：{_TIER_LABEL[tier]}（{domain or '未知域名'}）"]
    if recency == 0:
        reasons.append("时效未知或已超过一年")
    elif recency < 12:
        reasons.append("时效较旧")
    if not domain:
        reasons.append("缺少可识别域名")
    if tier == 4:
        reasons.append("域名命中可疑/短链特征，建议谨慎采信")
    return {
        "score": score,
        "level": level,
        "tier": tier,
        "label": _TIER_LABEL[tier],
        "domain": domain,
        "reasons": reasons,
    }


_AUTH_FACTOR = {1: 1.0, 2: 0.92, 3: 0.78, 4: 0.45}


def authority_factor(url: str = "", source_name: str = "") -> float:
    """返回权威因子（0.45~1.0），用于多维评分 importance = 相关性 × 权威因子。

    权威来源（Tier1，如央行/顶级期刊/通讯社）不打折；可靠来源（Tier2）轻微打折；
    一般来源（Tier3）明显打折；可疑来源（Tier4）大幅降权。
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
    for a in articles:
        r = score_source(a.get("url", ""), a.get("source_name", ""), a.get("published_at"))
        scores.append(r["score"])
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
