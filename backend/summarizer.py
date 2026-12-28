"""DeepSeek 封装：单条摘要评分、板块简报、SSE 流式对话。

权威可靠性约束（写进 system prompt）：
  - 仅基于给定材料作答，不编造、不补充记忆中的事实；
  - 每条结论标注来源序号；材料不足时明确说明；
  - 政治板块只做客观事实摘要，不做立场分析。
"""
from __future__ import annotations

import json
import logging
import re
import hashlib
from datetime import datetime
from typing import Any, AsyncIterator

import httpx

from . import ai_ranking, config, db, prefilter, read_depth, retrieval, source_credibility, websearch
from .agents.core import LLMClient, NoApiKeyError
from .agents.graph import extract_graph

log = logging.getLogger("summarizer")

_llm = LLMClient()


async def _chat(messages: list[dict], model: str = None, temperature: float = 0.3,
                max_tokens: int = 1500, json_mode: bool = False,
                thinking: str = "disabled", reasoning_effort: str = None) -> str:
    """统一走 LLMClient：记账 + JSON 模式 + 每日 token 预算 + 响应缓存（低温度才缓存）。"""
    cache_key = None
    if config.LLM_CACHE_ENABLED and (temperature or 0) <= 0.3:
        cache_key = hashlib.md5(
            json.dumps([model, temperature, max_tokens, json_mode, thinking, messages],
                       ensure_ascii=False, default=str).encode("utf-8")
        ).hexdigest()
        cached = db.get_llm_cache(cache_key)
        if cached is not None:
            return cached
    resp = await _llm.chat(messages, model=model, temperature=temperature,
                           max_tokens=max_tokens, json_mode=json_mode,
                           thinking=thinking, reasoning_effort=reasoning_effort)
    if cache_key:
        try:
            db.set_llm_cache(cache_key, resp)
        except Exception as e:  # noqa: BLE001
            log.warning("LLM 缓存写入失败: %s", e)
    return resp


# ---------- 单条摘要与评分 ----------

SCORE_SYSTEM = """你是严格的信息编辑。只依据提供的材料，输出 JSON（不要多余文字）：
{
  "relevance": 0-10 的整数,
  "summary": "中文摘要，2-3句，讲清事实与影响，不超过120字",
  "tags": ["标签1", "标签2"],
  "depth": "deep 或 skim"
}
规则：
- 与本板块主题无关 → relevance=0。
- 不得编造材料中不存在的事实、数字或引述。
- 摘要必须忠实于材料；不确定处写“据报道/材料未详”。
- 摘要末尾用 [来源:信源名] 标注。
- depth 表示阅读深度建议：材料含关键数据/统计口径/论证推导/方法论，或存在争议与反常结论、需读原文核实时填 "deep"；仅为例行短讯、低信息密度、结论一目了然时填 "skim"。"""


async def score_article(board_id: str, article: dict) -> dict | None:
    """返回 {summary, importance, tags}；relevance 太低返回 None。"""
    board = config.BOARD_MAP[board_id]
    extra = ""
    if board_id == "politics":
        extra = "\n特别注意：政治类只做客观事实摘要，禁止任何立场评价、立场分析或延伸解读。"
    if board_id == "biography":
        extra += (
            "\n\n【人物相关性判断（重要）】该资讯来自人物播客信源（信源名形如「孙宇晨 · 播客」），"
            "信源名中的人物即本板块主题。请判断该内容是否主要谈论该人物：\n"
            "- 标题含该人物名 → 相关；\n"
            "- 标题不含名字，但简介/标签/正文主要围绕该人物的访谈、观点、经历展开 → 相关，按相关程度给分；\n"
            "- 内容与该人物无关（如只是顺带提到名字、主体是别人或别的主题）→ relevance=0。"
        )
    req = db.get_search_req(board_id)
    if req:
        extra += f"\n\n【本板块搜索要求（据此判断相关性、重要性，并决定摘要重点）】\n{req}"
    user = (
        f"板块：{board['name']}\n"
        f"信源：{article['source_name']}\n"
        f"标题：{article['title']}\n"
        f"材料：\n{article.get('content', '')[:2000]}\n"
        f"{extra}"
    )
    try:
        raw = await _chat(
            [{"role": "system", "content": SCORE_SYSTEM}, {"role": "user", "content": user}],
            temperature=0.2, max_tokens=600, json_mode=True,
        )
        obj = json.loads(raw)
        rel = int(obj.get("relevance", 0))
        if rel <= 0:
            return None
        # 多维评分：importance = 相关性(0-10) × 权威因子，让权威来源的高价值资讯自动置顶、可疑来源降权
        importance = float(rel)
        if config.AUTH_ENABLED:
            factor = source_credibility.authority_factor(
                article.get("url", ""), article.get("source_name", "")
            )
            importance = round(rel * factor, 2)
        depth = str(obj.get("depth", "")).strip().lower()
        if depth not in ("deep", "skim"):
            depth = read_depth.infer_read_depth(board_id, article)
        return {
            "summary": str(obj.get("summary", "")).strip()[:400],
            "importance": importance,
            "tags": [str(t) for t in obj.get("tags", [])][:5],
            "depth": depth,
        }
    except Exception as e:  # noqa: BLE001
        log.error("摘要失败 %s: %s", article.get("url"), e)
        return None


async def summarize_board(board_id: str, limit: int = 40) -> dict:
    """对板块内尚未摘要的高分候选做摘要评分，然后生成简报。"""
    articles = db.list_articles(board_id, limit=limit, min_importance=0)
    scored = 0
    for a in articles:
        if a.get("summary"):
            continue  # 已摘要
        # 本地粗筛：配置了搜索要求的板块，先用 jieba+rapidfuzz 过滤明显无关的文章，
        # 减少 DeepSeek 调用、省 token；未配置搜索要求则全量打分。
        if not prefilter.should_score(board_id, a.get("title", ""), a.get("content", "")):
            db.update_article_summary(a["id"], "", 0, [], "skim")
            continue
        result = await score_article(board_id, a)
        if result is None:
            # 相关性为 0：标记为已处理但低分，避免反复重试
            db.update_article_summary(a["id"], "", 0, [], "skim")
            continue
        db.update_article_summary(a["id"], result["summary"], result["importance"], result["tags"], result.get("depth", "skim"))
        scored += 1

    digest = await generate_digest(board_id)
    explained = False
    if digest:
        # 简报生成成功后自动生成小白解读（失败不影响主流程）
        explained = bool(await generate_plain_explain(board_id))
    # 知识图谱抽取（Graph 关联官，失败不影响主流程）
    graph_relations = 0
    try:
        graph_relations = await extract_graph(board_id, articles, llm=_llm)
    except Exception as e:  # noqa: BLE001
        log.warning("图谱抽取失败 %s: %s", board_id, e)
    return {"board_id": board_id, "scored": scored, "digest_id": digest,
            "explained": explained, "graph_relations": graph_relations}


# ---------- 板块简报 ----------

DIGEST_SYSTEM = """你是权威信息中心的简报主编。只使用提供的材料撰写中文简报。
结构固定为三部分：
## 一、核心要点
（3-6 条，每条一句话，句末标注 [序号]）
## 二、重点分析
（基于材料做客观归纳：趋势、关联、影响。禁止引入材料外的事实；不足时写“材料有限，暂无法深入判断”）
## 三、信息清单
（逐条列出：序号. 标题 — 摘要 — 信源 — 链接）
规则：
- 严禁编造；结论必须能在材料中找到依据。
- 政治类只做事实性归纳，禁止立场分析与评价。
- 不输出材料以外的任何具体数字或人名。"""


async def generate_digest(board_id: str) -> int | None:
    board = config.BOARD_MAP[board_id]
    articles = db.list_articles(board_id, limit=30, min_importance=4)
    if not articles:
        return None
    lines = []
    for i, a in enumerate(articles, 1):
        lines.append(
            f"[{i}] 标题：{a['title']}\n"
            f"    信源：{a['source_name']}\n"
            f"    时间：{a.get('published_at') or '-'}\n"
            f"    摘要：{a.get('summary') or a.get('content', '')[:300]}\n"
            f"    链接：{a['url']}"
        )
    user = (
        f"板块：{board['name']}\n"
        f"以下是本板块经核实的资讯材料（共{len(articles)}条）：\n\n"
        + "\n\n".join(lines)
    )
    messages = [{"role": "system", "content": DIGEST_SYSTEM}, {"role": "user", "content": user}]
    try:
        # 简报用思考模式（深度分析）；若正文为空（思考耗尽 token），改用非思考模式兜底。
        content = await _chat(messages, model=config.DEEPSEEK_REASONER_MODEL,
                              temperature=0.2, max_tokens=8000,
                              thinking="enabled")
        if not content:
            log.warning("思考模式返回空正文，改用非思考模式重试简报 %s", board_id)
            content = await _chat(messages, model=config.DEEPSEEK_MODEL,
                                  temperature=0.2, max_tokens=8000)
        if not content:
            log.error("简报生成失败 %s：模型返回空正文", board_id)
            return None
        digest_id = db.insert_digest(board_id, "latest", content, len(articles))
        # 简报置信度：本地规则计算（零 token），供前端展示与用户判断可信程度
        try:
            conf = source_credibility.score_articles(articles)
            db.save_digest_confidence(board_id, digest_id, conf["score"], conf["level"], conf)
        except Exception as e:  # noqa: BLE001
            log.warning("计算简报置信度失败 %s: %s", board_id, e)
        # 事实核查：对「核心要点」逐条找依据，结果存 fact_checks（失败不影响简报）
        try:
            await fact_check_digest(board_id, digest_id, content, articles)
        except Exception as e:  # noqa: BLE001
            log.warning("事实核查失败 %s: %s", board_id, e)
        return digest_id
    except Exception as e:  # noqa: BLE001
        log.error("生成简报失败 %s: %s", board_id, e)
        return None


def _extract_claims(content: str, max_claims: int = 5) -> list[dict]:
    """从简报「一、核心要点」区块抽取若干条声明，供事实核查使用。"""
    m = re.search(r"##\s*一、核心要点\s*\n(.*?)(?=\n##\s*二|\Z)", content or "", re.S)
    block = m.group(1) if m else (content or "")
    items = re.findall(r"^\s*(?:\d+[.、)]|[-*])\s*(.+)$", block, re.M)
    if not items:
        items = [s.strip() for s in re.split(r"[。\n]", block) if s.strip()][:max_claims]
    return [{"id": f"c{i}", "text": t.strip()} for i, t in enumerate(items[:max_claims], 1)]


async def fact_check_digest(board_id: str, digest_id: int, content: str, articles: list[dict]) -> None:
    """对简报核心要点做事实核查并入库（无声明/无材料/未开启则跳过）。"""
    if not config.FACT_CHECK_ENABLED:
        return
    claims = _extract_claims(content)
    if not claims:
        return
    materials = [
        {"id": f"m{i}", "title": a.get("title", ""),
         "content": (a.get("summary") or a.get("content") or "")[:800]}
        for i, a in enumerate(articles[:15], 1)
    ]
    if not materials:
        return
    from .agents.registry import fact_check_claims
    obj = await fact_check_claims(claims, materials, _llm)
    checks = obj.get("checks") if isinstance(obj, dict) else []
    if checks:
        db.save_fact_check(board_id, digest_id, json.dumps({"checks": checks}, ensure_ascii=False))


# ---------- 小白解读 ----------

EXPLAIN_SYSTEM = """你是一位擅长把复杂新闻讲给普通人听的科普编辑。
任务：把简报里的「重点分析」内容，翻译成完全没有专业背景的普通人也能听懂的话。

硬性规则：
1. 只依据提供的简报材料，禁止引入材料之外的事实、数字、人名或事件。
2. 每一条解读都要配一个**生活化的例子或类比**（比如用购物、开车、存钱、天气、看病、做饭等日常场景打比方），帮助普通人理解这件事到底意味着什么。
3. 用「先说人话 → 打个比方 → 跟你有什么关系」的结构，语气亲切口语化，避免术语；确需术语时先用大白话解释。
4. 结论必须能在材料中找到依据；材料没说的就写“这部分材料没细说，暂时无法判断”，不要脑补。
5. 政治类只做事实性通俗解释，禁止任何立场评价、立场分析或政治表态。
6. 输出 Markdown，用二级标题分条，例如：

## 1. 【这件事说的是什么】
用大白话讲清楚。

🌰 打个比方：……

👉 跟你有什么关系：……

重点分析为空或材料不足时，输出一句：“本板块暂无可解读的重点分析，请先刷新资讯。”"""

_EXPLAIN_SECTION = ("## 二、重点分析", "## 三、信息清单")


def _extract_analysis(digest_content: str) -> str:
    """从简报中截取「重点分析」小节；失败则返回整篇供模型兜底。"""
    if not digest_content:
        return ""
    start = digest_content.find(_EXPLAIN_SECTION[0])
    if start < 0:
        return digest_content[:4000]
    start += len(_EXPLAIN_SECTION[0])
    end = digest_content.find(_EXPLAIN_SECTION[1], start)
    section = digest_content[start:end if end > start else None].strip()
    return section[:4000] if section else digest_content[:4000]


async def generate_plain_explain(board_id: str) -> str | None:
    """基于最新简报的重点分析，生成小白解读并入库。返回解读内容。"""
    board = config.BOARD_MAP[board_id]
    digest = db.latest_digest(board_id)
    if not digest or not digest.get("content"):
        return None
    analysis = _extract_analysis(digest["content"])
    if not analysis:
        return None
    user = (
        f"板块：{board['name']}\n\n"
        f"【本板块简报的重点分析】\n{analysis}\n\n"
        f"请把上面的重点分析解读成普通人能懂的例子。"
    )
    try:
        content = await _chat(
            [{"role": "system", "content": EXPLAIN_SYSTEM}, {"role": "user", "content": user}],
            model=config.DEEPSEEK_MODEL, temperature=0.5, max_tokens=2500,
        )
        content = content.strip()
        db.save_plain_explain(board_id, digest["id"], content)
        return content
    except Exception as e:  # noqa: BLE001
        log.error("生成小白解读失败 %s: %s", board_id, e)
        return None


# ---------- 学科学习（以学科专有名词为对象，由点到面、由局部到整体的通俗讲解） ----------

KNOWLEDGE_SYSTEM = """你是学科科普导师。任务：把当天资讯中涉及的学科的专有名词，组织成「由点到面、由局部到整体」的通俗学习脉络，让没有专业背景的人也能顺着它逐步了解这个学科。

【着重对象：学科的专有名词】
- 只识别「核心要点」每条内容里真实出现的学科的专有名词：专业术语、专有概念、技术/方法/模型/协议名、指标名，以及学科专有的人名/机构名等名词。
- 普通叙述性词语、泛泛的事件/趋势描述、日常用语，一律不作为对象。

【组织方式：由局部到整体】
1. 逐条提取【核心要点】涉及的学科专有名词。
2. 把语义相近、同属一个上位领域的名词，向上归并到一个「领域」下（名词 → 领域，构成由局部到整体的脉络）。
3. 每个名词给出：通俗解释、上位概念（属于）、关联名词（关联）、以及它在资讯中的角色（为什么重要）。
4. 最后给出「学习路径」：按从基础到进阶的顺序，说明该从哪个名词开始、顺着什么顺序逐步了解这个学科。

【通俗易懂是最高优先级】
- 每个名词的「通俗解释」必须用大白话，并配一个生活化类比（购物、开车、天气、做饭、拼图、看地图等）。
- 禁止堆砌术语；确需术语时，先用一句话解释它是什么。

【硬性约束】
- 不编造：所有名词、解释、领域、关系都必须来自材料或由材料直接归纳；严禁引入材料之外的知识、数字、人名、事件。
- 不横向扩展：只处理材料实际出现的名词，禁止为了凑完整而补充材料未提及的同级概念、背景常识或百科内容。宁可脉络小，也不要往外扩。
- 多归属列主候选：某名词若可归入多个领域，只选最主要的一个，其余在「为什么重要」里一句带过，不要重复列到多处。
- 依据不足、无法确认的，放入「全局不确定项」，不要强行下定论。
- 政治类板块只做客观知识归纳，禁止立场分析与评价。

【输出格式】严格输出 JSON（不要多余文字、不要 markdown 代码块），结构如下：
{
  "topics": [
    {
      "领域": "string，归纳出的学科领域/分支名",
      "通俗概述": "string，一句话大白话介绍这个领域",
      "名词": [
        {
          "名词": "string，材料中出现的学科专有名词",
          "通俗解释": "string，大白话解释 + 生活类比",
          "属于": "string，它的上位概念",
          "关联": ["string，关联名词"],
          "为什么重要": "string，它在这条资讯里为什么出现、解决什么问题"
        }
      ]
    }
  ],
  "学习路径": ["string，按从基础到进阶排列的推荐学习顺序，每条一句话"],
  "全局不确定项": "string，整体无法确认的内容，没有则为空字符串"
}

核心要点中确实可提取的学科专有名词很少时，topics 只保留有依据的少数领域；完全没有学科专有名词时输出 {"topics": [], "学习路径": [], "全局不确定项": "核心要点中不足以提取学科专有名词"}。"""


def _extract_core_points(text: str) -> str:
    """从简报里抽取「一、核心要点」段落，作为知识点专有名词的识别对象。"""
    t = text or ""
    start = -1
    for marker in ("## 一、核心要点", "一、核心要点"):
        idx = t.find(marker)
        if idx != -1:
            start = idx
            break
    if start == -1:
        return t[:600]
    body = t[start:]
    if "\n" in body:
        body = body.split("\n", 1)[1]
    end = body.find("\n## ")
    if end != -1:
        body = body[:end]
    body = body.strip()
    return body or t[:600]


async def generate_knowledge_points(board_id: str) -> dict | None:
    """基于当天简报与高分资讯，把学科的专有名词组织成通俗学习脉络，结构化入库。"""
    board = config.BOARD_MAP[board_id]
    digest = db.latest_digest(board_id)
    if not digest or not digest.get("content"):
        return None
    articles = db.list_articles(board_id, limit=25, min_importance=4)
    if not articles:
        return None

    lines = []
    for i, a in enumerate(articles, 1):
        lines.append(
            f"[{i}] 标题：{a['title']}\n"
            f"    信源：{a['source_name']}  时间：{a.get('published_at') or '-'}\n"
            f"    摘要：{a.get('summary') or a.get('content', '')[:300]}"
        )
    core = _extract_core_points(digest["content"])
    user = (
        f"板块：{board['name']}\n\n"
        f"【核心要点（从中提取每条内容涉及的学科的专有名词）】\n{core}\n\n"
        f"【当天简报全文】\n{digest['content'][:3500]}\n\n"
        f"【当天资讯材料，共 {len(articles)} 条，序号供标注依据】\n" + "\n\n".join(lines) + "\n\n"
        f"请以核心要点中每条内容涉及的学科专有名词为对象，组织成「由点到面、由局部到整体」的通俗学习脉络，严格按 JSON 输出。"
    )
    messages = [{"role": "system", "content": KNOWLEDGE_SYSTEM}, {"role": "user", "content": user}]

    def _parse(text: str) -> dict:
        text = (text or "").strip()
        if text.startswith("```"):
            text = text.split("```", 2)[1]
            if text.startswith("json"):
                text = text[4:]
            text = text.strip()
        obj = json.loads(text)
        if not isinstance(obj, dict) or not isinstance(obj.get("topics"), list):
            raise ValueError("学科学习 JSON 结构不合法")
        return obj

    try:
        # 输出较长，给足 token 避免 JSON 被截断；失败则精简材料重试一次。
        raw = await _chat(messages, model=config.DEEPSEEK_MODEL,
                          temperature=0.2, max_tokens=8000, json_mode=True)
        try:
            obj = _parse(raw)
        except (json.JSONDecodeError, ValueError) as first_err:
            log.warning("学科学习首次解析失败 %s：%s，改用精简材料重试", board_id, first_err)
            concise = (
                f"板块：{board['name']}\n\n"
                f"【核心要点（提取每条内容涉及的学科的专有名词）】\n{core}\n\n"
                f"【当天资讯标题与信源，序号供标注】\n"
                + "\n".join(f"[{i}] {a['title']}（{a['source_name']}）" for i, a in enumerate(articles, 1))
                + "\n\n请以核心要点中的学科专有名词为对象，组织成通俗学习脉络，严格按 JSON 输出。领域控制在 3-4 个，每条文字精简。"
            )
            raw = await _chat(
                [{"role": "system", "content": KNOWLEDGE_SYSTEM}, {"role": "user", "content": concise}],
                model=config.DEEPSEEK_MODEL, temperature=0.2, max_tokens=8000, json_mode=True,
            )
            obj = _parse(raw)
        db.save_knowledge_points(board_id, digest["id"], json.dumps(obj, ensure_ascii=False))
        return obj
    except Exception as e:  # noqa: BLE001
        log.error("生成学科学习失败 %s: %s", board_id, e)
        return None


# ---------- 领域认知框架（底层逻辑 / 发展脉络 / 难点 / 路径 / 核心概念） ----------

DOMAIN_MENTOR_SYSTEM = """你是「领域认知导师」。目标：帮一个外行快速抓住某领域的底层逻辑与发展脉络，做到「由表及里、由点到面」，避免被热点带偏方向。

【难度定位】外行能听懂：先讲人话，再给术语；不要求深入，但一定要讲清「为什么」。

【输出结构】严格输出 JSON（不要多余文字、不要 markdown 代码块）：
{
  "一句话定位": "string，这个领域在解决什么根本问题（30 字内）",
  "底层逻辑": "string，驱动该领域运行的第一性原理/核心机制（2-3 句）",
  "核心原理": ["string，2-4 条核心原理"],
  "发展脉络": [{"时期": "string", "关键事件": "string", "意义": "string"}],
  "过往难点": [{"难点": "string", "如何突破": "string"}],
  "当前阶段": "string，该领域目前处在发展路径的哪个位置（一句话）",
  "发展路径": ["string，大致发展路径/趋势，2-4 条"],
  "核心概念": [{"名词": "string", "通俗解释": "string", "为什么重要": "string"}]
}

【硬性约束】
- 只依据给定材料与通用学科常识归纳，不编造具体事实、数字、人名、事件。
- 发展脉络若材料不足以精确到年份，用「早期/近十年/当前」等模糊分期，不要虚构时间点。
- 「核心概念」是「由点及面」的起点：挑 5-8 个最关键术语，通俗解释并说明它为何是理解该领域的关键。
- 政治类板块只做客观知识归纳，禁止立场评价。
- 材料不足时，在「底层逻辑」里写「材料有限，暂无法深入」，不要硬凑。"""


async def generate_domain_framework(board_id: str) -> dict | None:
    """生成领域认知框架（底层逻辑/发展脉络/难点/路径/核心概念），结构化入库。"""
    board = config.BOARD_MAP[board_id]
    digest = db.latest_digest(board_id)
    articles = db.list_articles(board_id, limit=25, min_importance=0)
    if not digest and not articles:
        return None
    parts = []
    if digest and digest.get("content"):
        parts.append("【最新简报】\n" + digest["content"][:3000])
    if articles:
        lines = [f"[{i}] {a['title']}（{a['source_name']}）" for i, a in enumerate(articles[:15], 1)]
        parts.append("【近期资讯标题】\n" + "\n".join(lines))
    user = f"板块：{board['name']}\n\n" + "\n\n".join(parts) + "\n\n请为该领域生成认知框架，严格按 JSON 输出。"

    def _parse(text: str) -> dict:
        text = (text or "").strip()
        if text.startswith("```"):
            text = text.split("```", 2)[1]
            if text.startswith("json"):
                text = text[4:]
            text = text.strip()
        obj = json.loads(text)
        if not isinstance(obj, dict):
            raise ValueError("领域认知 JSON 结构不合法")
        return obj

    digest_id = digest["id"] if digest else None
    try:
        raw = await _chat(
            [{"role": "system", "content": DOMAIN_MENTOR_SYSTEM}, {"role": "user", "content": user}],
            model=config.DEEPSEEK_REASONER_MODEL, temperature=0.3, max_tokens=8000,
            json_mode=True, thinking="enabled",
        )
        try:
            obj = _parse(raw)
        except (json.JSONDecodeError, ValueError) as first_err:
            # pro + 思考模式下 JSON 偶发不干净，改用 flash 兜底重试一次
            log.warning("领域认知 pro 解析失败 %s：%s，改用 flash 重试", board_id, first_err)
            raw = await _chat(
                [{"role": "system", "content": DOMAIN_MENTOR_SYSTEM}, {"role": "user", "content": user}],
                model=config.DEEPSEEK_MODEL, temperature=0.2, max_tokens=8000, json_mode=True,
            )
            obj = _parse(raw)
        db.save_domain_framework(board_id, digest_id, json.dumps(obj, ensure_ascii=False))
        return obj
    except Exception as e:  # noqa: BLE001
        log.error("生成领域认知失败 %s: %s", board_id, e)
        return None


# ---------- AI 场景排行更新 ----------

RANKING_SYSTEM = """你是严谨的 AI 行业评测编辑，负责更新「AI 场景排行」。你会收到：
1. 当前排行 JSON（多个使用场景，每个场景前 5 名，含分数、票数/备注与来源）；
2. AI 板块最近抓取的资讯（标题、信源、摘要）。

任务：结合最新资讯，判断各场景排行是否需要调整，并输出更新后的完整 JSON。

硬性规则：
- 场景结构保持不变：scenarios 必须覆盖当前排行中的全部场景，id、name、icon、desc、metric、score_label 原样沿用，顺序不变。
- 每个场景仍输出 5 条，按强弱从高到低排列（rank 为 1-5）。
- 每条字段：rank、model（模型名）、org（公司）、score（分数或价格，字符串）、note（票数/备注，字符串）、tag（只有第 1 名可放场景标签，其余为空字符串）。
- 只有资讯提供明确依据（新模型发布、版本迭代、榜单/评测更新、价格变动等）时才调整名次、模型或分数；没有依据的场景保持原样，不要为了“看起来有更新”而改动。
- 不编造：不得写入资讯与当前排行中都不存在的模型、分数、票数或公司。资讯未给出具体分数的，沿用原有分数，不要虚构精确数值。
- 若资讯提到值得关注的新模型/新版本，可替换对应场景的第 5 名；模型名与公司名按资讯中的写法。
- source 字段：保留原来源与日期；有改动时在末尾追加“ · AI 更新 YYYY-MM-DD”，无改动时原样保留。
- 输出严格 JSON（不要多余文字、不要 markdown 代码块）：
{
  "scenarios": [ { ...与当前排行同结构，含 entries... } ],
  "update_summary": ["每条一句话说明本次调整及依据；无实质改动时写“无实质改动，维持原排行”"],
  "global_uncertain": "整体不确定项；没有则为空字符串"
}"""


def _strip_json_fence(text: str) -> str:
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.split("```", 2)[1]
        if text.startswith("json"):
            text = text[4:]
        text = text.strip()
    return text


async def generate_ai_ranking(board_id: str) -> dict | None:
    """结合 AI 板块最新资讯，用 DeepSeek 更新场景排行并入库。"""
    seed = ai_ranking.get_ranking()
    stored = db.latest_ai_ranking(board_id)
    merged = ai_ranking.merge_ranking(seed, stored["content"] if stored else None)
    scenarios_now = merged["scenarios"]
    articles = db.list_articles(board_id, limit=25)
    today = datetime.now().strftime("%Y-%m-%d")

    lines = []
    for i, a in enumerate(articles, 1):
        text = (a.get("summary") or a.get("content") or "")[:220]
        lines.append(
            f"[{i}] 标题：{a['title']}\n"
            f"    信源：{a['source_name']}  时间：{a.get('published_at') or '-'}\n"
            f"    摘要：{text}"
        )
    current = {"updated_at": merged["updated_at"], "scenarios": scenarios_now}
    user = (
        f"今天是 {today}。\n\n"
        f"【当前排行 JSON】\n{json.dumps(current, ensure_ascii=False)}\n\n"
        f"【AI 板块最新资讯，共 {len(articles)} 条】\n"
        + ("\n\n".join(lines) if lines else "（暂无最新资讯）")
        + "\n\n请严格按 JSON 输出更新后的排行。"
    )
    messages = [{"role": "system", "content": RANKING_SYSTEM}, {"role": "user", "content": user}]

    def _parse(text: str) -> dict:
        obj = json.loads(_strip_json_fence(text))
        if not isinstance(obj, dict) or not isinstance(obj.get("scenarios"), list):
            raise ValueError("排行 JSON 结构不合法")
        return obj

    try:
        raw = await _chat(messages, model=config.DEEPSEEK_MODEL,
                          temperature=0.2, max_tokens=8000, json_mode=True)
        try:
            obj = _parse(raw)
        except (json.JSONDecodeError, ValueError) as first_err:
            log.warning("排行首次解析失败 %s：%s，改用精简材料重试", board_id, first_err)
            concise = (
                f"今天是 {today}。\n\n【当前排行简述】\n"
                + "\n".join(
                    f"- {s['id']} {s['name']}："
                    + " / ".join(f"{e['rank']}.{e['model']}({e['score']})" for e in s.get("entries", []))
                    for s in scenarios_now
                )
                + "\n\n【最新资讯标题】\n"
                + "\n".join(f"[{i}] {a['title']}（{a['source_name']}）" for i, a in enumerate(articles, 1))
                + "\n\n请严格按 JSON 输出更新后的完整排行，文字精简。"
            )
            raw = await _chat(
                [{"role": "system", "content": RANKING_SYSTEM}, {"role": "user", "content": concise}],
                model=config.DEEPSEEK_MODEL, temperature=0.2, max_tokens=8000, json_mode=True,
            )
            obj = _parse(raw)

        by_id = {s.get("id"): s for s in obj["scenarios"] if isinstance(s, dict)}
        scenarios: list[dict[str, Any]] = []
        changed = 0
        for bs in scenarios_now:
            ms = by_id.get(bs.get("id"), {})
            raw_entries = ms.get("entries") if isinstance(ms.get("entries"), list) else []
            entries: list[dict[str, Any]] = []
            for e in raw_entries:
                if len(entries) >= 5:
                    break
                if not isinstance(e, dict):
                    continue
                model_name = str(e.get("model") or "").strip()
                if not model_name:
                    continue
                entries.append({
                    "rank": len(entries) + 1,
                    "model": model_name,
                    "org": str(e.get("org") or "").strip() or "—",
                    "score": str(e.get("score") or "").strip() or "—",
                    "note": str(e.get("note") or "").strip(),
                    "tag": str(e.get("tag") or "").strip(),
                })
            if len(entries) < 3:
                # 模型输出不完整，整体保留该场景原有榜单
                entries = [dict(x) for x in bs.get("entries", [])]
            base_tags = {x["model"]: x.get("tag") for x in bs.get("entries", []) if x.get("tag")}
            for e in entries:
                if not e["tag"] and e["model"] in base_tags:
                    e["tag"] = base_tags[e["model"]]
            if entries and not entries[0]["tag"]:
                entries[0]["tag"] = "场景首选"
            old_sig = [(x["model"], x["score"]) for x in bs.get("entries", [])]
            new_sig = [(x["model"], x["score"]) for x in entries]
            source = bs["source"]
            if new_sig != old_sig:
                changed += 1
                if "AI 更新" not in source:
                    source = f"{source} · AI 更新 {today}"
            scenarios.append({**bs, "source": source, "pick": entries[0]["model"] if entries else bs.get("pick", ""),
                              "entries": entries})

        summary = obj.get("update_summary")
        if isinstance(summary, list):
            summary = [str(x).strip() for x in summary if str(x).strip()][:12]
        else:
            summary = []
        if not summary:
            summary = ([f"结合最新资讯调整了 {changed} 个场景。"] if changed
                       else ["结合最新资讯评估后，无实质改动，维持原排行。"])
        payload = {
            "updated_at": today,
            "scenarios": scenarios,
            "update_summary": summary,
            "global_uncertain": str(obj.get("global_uncertain") or "").strip(),
        }
        db.save_ai_ranking(board_id, json.dumps(payload, ensure_ascii=False))
        return payload
    except NoApiKeyError:
        raise
    except Exception as e:  # noqa: BLE001
        log.error("更新 AI 排行失败 %s: %s", board_id, e)
        return None


# ---------- 流式对话（SSE） ----------

CHAT_SYSTEM = """你是某板块的专属信息分析助手，服务于权威信息中心。

【内容硬性规则】
1. 依据“本板块参考材料”回答；若提供了“联网搜索结果”，可同时参考实时网页，补充板块之外的最新信息。
2. 不编造事实、数字、人名或链接。材料不足时明确说“现有材料不足以回答”。
3. 每个关键结论后标注来源：本板块材料用 [序号]，联网来源用 [W序号]；结尾统一给出“参考来源”列表（序号→标题→链接）。
4. 用中文、客观中立。
5. 政治类只做事实性陈述，禁止任何立场评价、立场分析或延伸解读。

【输出排版：简洁明了】
- 开头先用一句话直接给出结论，不寒暄、不复述问题。
- 正文用 2-4 条要点分点说明，每条 1-2 句、尽量简短，关键结论后紧跟 [序号]。
- 简单问题控制在 200 字以内；复杂问题最多 5 条要点，避免大段文字堆砌。
- 使用 Markdown：小标题用「### 」，要点用「- 」，需要顺序时用「1. 2. 3.」；仅对关键词加粗。
- 结尾单独一行写「### 参考来源」，按序号逐行列出：[标题](链接)。
- 不要输出表格、分隔线、代码块或表情符号。"""


def _build_context(board_id: str, question: str = "") -> str:
    """只取当前板块的材料，确保板块间信息不串味。

    参考材料按「与问题的相关度」排序选取（BM25），而非盲目取最新 N 条，
    使回答更聚焦、引用更准、送入 LLM 的 token 更少。
    """
    parts = []
    digest = db.latest_digest(board_id)
    if digest:
        parts.append("【本板块最新简报】\n" + digest["content"][:2500])
    articles = retrieval.retrieve(board_id, question, top_k=6)
    if not articles:
        articles = db.list_articles(board_id, limit=8, min_importance=0)
    if articles:
        lines = []
        for i, a in enumerate(articles, 1):
            summary = a.get("summary") or ""
            excerpt = (a.get("content") or "").strip()
            if not summary and excerpt:
                summary = excerpt[:250]
            lines.append(
                f"[{i}] {a['title']}\n"
                f"    信源：{a['source_name']}  时间：{a.get('published_at') or '-'}\n"
                f"    摘要：{summary}\n"
                f"    内容摘录：{excerpt[:250]}\n"
                f"    链接：{a['url']}"
            )
        parts.append("【本板块参考材料（按与问题相关度排序）】\n" + "\n\n".join(lines))
    return "\n\n".join(parts) if parts else "（本板块暂无已抓取材料，请先在资讯页触发刷新）"


def _build_web_context(results: list[dict]) -> str:
    """把联网搜索（含正文补全）结果组织为可引用的材料块，序号用 [W#]；附来源可信度。"""
    if not results:
        return ""
    lines = []
    for i, r in enumerate(results, 1):
        snippet = r.get("snippet") or ""
        excerpt = r.get("excerpt") or ""
        # 取更完整的一段：抓到的正文通常比摘要长、更准确；若抓到的是登录页/占位文本，则回退到摘要。
        body = (excerpt if len(excerpt) > len(snippet) else snippet)[:400]
        cred = r.get("credibility") or {}
        flag = ""
        if cred.get("level") == "低":
            flag = "　[来源可信度：低，谨慎采信，勿作为唯一依据]"
        elif cred.get("level") == "中":
            flag = "　[来源可信度：中]"
        lines.append(
            f"[W{i}] {r['title']}\n"
            f"    摘要：{body}\n"
            f"    来源可信度：{cred.get('score', '—')}/100（{cred.get('label', '未知')}）{flag}\n"
            f"    链接：{r['url']}"
        )
    return "【联网搜索结果（实时网页，用于补充板块之外的最新信息）】\n" + "\n\n".join(lines)


_CJK = re.compile(r"[\u4e00-\u9fff]")


def _has_cjk(text: str) -> bool:
    return bool(_CJK.search(text or ""))


async def _translate_to_en(text: str) -> str:
    """把中文查询翻译成英文关键词，供搜索引擎检索（英文结果质量更高）。
    失败返回空串，调用方回退到原查询。"""
    try:
        en = await _chat(
            [{"role": "system",
              "content": "把用户的中文问题翻译成适合英文搜索引擎检索的简洁关键词（2-6 个核心词，小写）。只输出关键词、用空格分隔；不要标题、不要介词（the/of/a）、不要解释、不要引号。"},
             {"role": "user", "content": text}],
            temperature=0.0, max_tokens=40, thinking="disabled",
        )
        return (en or "").strip().strip('"“”')
    except Exception as e:  # noqa: BLE001
        log.warning("查询翻译失败，回退原查询: %s", e)
        return ""


async def stream_chat(board_id: str, history: list[dict], question: str,
                      web_search: bool = False) -> AsyncIterator[str]:
    """SSE 流式输出。history 已由路由层按 board_id+session_id 取好。

    web_search=True 时，额外联网搜索并抓取正文，供 AI 补充板块之外的最新信息。
    """
    board = config.BOARD_MAP[board_id]
    context = _build_context(board_id, question)

    web_context = ""
    if web_search:
        try:
            query = question
            # 中文查询在 DuckDuckGo/Bing 上常被拆成单字（如「杨-米尔斯」只剩「杨」），
            # 返回姓氏/字典类无关结果；先翻译成英文再检索，英文结果质量高得多。
            if config.CHAT_QUERY_TRANSLATE and _has_cjk(question):
                en = await _translate_to_en(question)
                if en:
                    query = en
            results = await websearch.search_web(query)
            if not results and query != question:
                results = await websearch.search_web(question)
            web_context = _build_web_context(results)
        except Exception as e:  # noqa: BLE001
            log.warning("联网搜索失败，仅用板块材料回答: %s", e)

    extra = "\n注意：政治类问题只做客观事实陈述，禁止立场评价。" if board_id == "politics" else ""
    material = "本板块参考材料如下：\n" + context
    ack = "已了解，我将依据上述本板块材料回答。"
    if web_context:
        material += "\n\n" + web_context
        ack = "已了解，我将依据上述本板块材料与联网搜索结果回答。"

    messages: list[dict] = [
        {"role": "system", "content": CHAT_SYSTEM + "\n\n板块：" + board["name"] + extra},
        {"role": "user", "content": material},
        {"role": "assistant", "content": ack},
    ]
    # 只保留最近 12 轮，避免上下文膨胀
    for m in history[-12:]:
        messages.append({"role": m["role"], "content": m["content"]})
    messages.append({"role": "user", "content": question})

    payload = {
        "model": config.DEEPSEEK_MODEL,
        "messages": messages,
        "temperature": 0.3,
        "max_tokens": 1600,
        "stream": True,
        # 对话用非思考模式，响应更快、更省 token
        "thinking": {"type": "disabled"},
    }
    buffer = []
    async with httpx.AsyncClient(timeout=180) as client:
        async with client.stream("POST", _llm.url, headers=_llm.headers, json=payload) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    obj = json.loads(data)
                    delta = obj["choices"][0]["delta"].get("content", "")
                    if delta:
                        buffer.append(delta)
                        yield delta
                except (json.JSONDecodeError, KeyError, IndexError):
                    continue
    log.debug("对话输出 %d 字", sum(len(x) for x in buffer))
