"""FastAPI 入口：板块/资讯/简报/会话/对话 API + 前端静态托管。

会话强隔离：所有涉及会话与消息的路由都先校验 session 属于该 board_id。
"""
from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import ai_ranking, config, db, scheduler, summarizer
from .fetchers import sources as source_fetchers
from .agents import research, analysis, graph, quant, learning, meta
from .agents.core import BudgetExceeded, NoApiKeyError
from .analysis import market

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    scheduler.start()
    log.info("信息中心已就绪，访问 http://127.0.0.1:%d", config.PORT)
    yield
    scheduler.shutdown()


app = FastAPI(title="ONEPIECE", version="1.0", lifespan=lifespan)


# ---------------- 请求模型 ----------------

class ChatIn(BaseModel):
    session_id: str
    question: str
    web_search: bool = False


class SessionIn(BaseModel):
    title: str = "新对话"


class SessionRename(BaseModel):
    title: str


class NoteIn(BaseModel):
    content: str = ""


class SearchReqIn(BaseModel):
    requirement: str = ""


class DeepResearchIn(BaseModel):
    question: str
    session_id: str | None = None
    framework: str = "issue_tree"


class CalcIn(BaseModel):
    task: str
    data: str = ""


class ChartIn(BaseModel):
    data: str


class FeynmanIn(BaseModel):
    text: str


class LearnedIn(BaseModel):
    topic: str = ""


class TransferIn(BaseModel):
    board_a: str
    board_b: str


# ---------------- 通用 ----------------

def _check_board(board_id: str) -> None:
    if board_id not in config.BOARD_MAP:
        raise HTTPException(404, "未知板块")


def _sse(text: Any) -> str:
    """SSE 事件：JSON 编码保留空格与换行，避免 SSE 行协议截断排版。"""
    return f"data: {json.dumps(text, ensure_ascii=False)}\n\n"


@app.get("/api/status")
async def api_status() -> dict[str, Any]:
    return {
        "api_key_configured": bool(config.DEEPSEEK_API_KEY),
        "scheduler_running": scheduler.is_running(),
        "model": config.DEEPSEEK_MODEL,
        "reasoner_model": config.DEEPSEEK_REASONER_MODEL,
        "boards": len(config.BOARDS),
        "auto_fetch": config.AUTO_FETCH_ENABLED,
        "auto_ai": config.AUTO_AI_PROCESS,
        "knowledge_boards": sorted(config.KNOWLEDGE_BOARDS),
        "ranking_boards": sorted(config.RANKING_BOARDS),
    }


@app.get("/api/boards")
async def api_boards() -> list[dict[str, Any]]:
    stats = db.board_stats()
    out = []
    for b in config.BOARDS:
        s = stats.get(b["id"], {})
        out.append({**b, "articles": s.get("articles", 0), "digests": s.get("digests", 0),
                    "latest": s.get("latest"),
                    "sources": [src["name"] for src in config.sources_for(b["id"])]})
    return out


# ---------------- 资讯与简报 ----------------

@app.get("/api/{board_id}/articles")
async def api_articles(
    board_id: str,
    limit: int = Query(60, ge=1, le=200),
    min_importance: float = Query(0, ge=0, le=10),
    keyword: str = Query(""),
    order: str = Query("time"),
) -> list[dict]:
    _check_board(board_id)
    return db.list_articles(board_id, limit=limit, min_importance=min_importance, keyword=keyword, order=order)


@app.get("/api/{board_id}/digest")
async def api_digest(board_id: str) -> dict[str, Any]:
    _check_board(board_id)
    digest = db.latest_digest(board_id)
    if not digest:
        return {"content": None, "message": "暂无简报，请先刷新资讯"}
    # 附带简报置信度（来源可信度 × 材料充分性，本地计算，零 token）
    conf = db.latest_digest_confidence(board_id)
    digest["confidence"] = conf or None
    # 附带事实核查结果（若与当前简报版本一致）
    fc = db.latest_fact_check(board_id)
    digest["factcheck"] = fc["content"] if fc and fc.get("digest_id") == digest["id"] else None
    return digest


@app.get("/api/{board_id}/plain-explain")
async def api_plain_explain(board_id: str) -> dict[str, Any]:
    """取该板块的小白解读；stale=True 表示简报已更新、解读可能过期。"""
    _check_board(board_id)
    item = db.latest_plain_explain(board_id)
    if not item:
        return {"content": None, "message": "暂无小白解读，请点击生成"}
    item["stale"] = (item.get("digest_id") != item.get("current_digest_id"))
    return item


@app.post("/api/{board_id}/plain-explain")
async def api_generate_plain_explain(board_id: str) -> dict[str, Any]:
    """基于最新简报（重新）生成小白解读。"""
    _check_board(board_id)
    content = await summarizer.generate_plain_explain(board_id)
    if not content:
        raise HTTPException(400, "生成失败：该板块暂无简报或 DeepSeek 调用失败")
    return {"content": content, "ok": True}


@app.get("/api/{board_id}/knowledge-points")
async def api_knowledge_points(board_id: str) -> dict[str, Any]:
    """取该板块学科学习脉络；stale=True 表示简报已更新、脉络可能过期。"""
    _check_board(board_id)
    if board_id not in config.KNOWLEDGE_BOARDS:
        return {"supported": False, "topics": [], "message": "该板块未启用学科学习功能"}
    item = db.latest_knowledge_points(board_id)
    if not item:
        return {"supported": True, "topics": [], "message": "暂无学科学习内容，请点击生成"}
    try:
        obj = json.loads(item["content"])
    except (json.JSONDecodeError, TypeError):
        obj = {"topics": [], "全局不确定项": "学科学习数据解析失败"}
    obj["supported"] = True
    obj["created_at"] = item["created_at"]
    obj["stale"] = (item.get("digest_id") != item.get("current_digest_id"))
    return obj


@app.post("/api/{board_id}/knowledge-points")
async def api_generate_knowledge_points(board_id: str) -> dict[str, Any]:
    """基于当天简报与资讯，把学科的专有名词组织成通俗学习脉络。"""
    _check_board(board_id)
    if board_id not in config.KNOWLEDGE_BOARDS:
        raise HTTPException(400, "该板块未启用学科学习功能")
    obj = await summarizer.generate_knowledge_points(board_id)
    if not obj:
        raise HTTPException(400, "生成失败：该板块暂无简报或 DeepSeek 调用失败")
    return {"ok": True, **obj}


@app.get("/api/{board_id}/domain-framework")
async def api_domain_framework(board_id: str) -> dict[str, Any]:
    """取该板块的领域认知框架；stale=True 表示简报已更新、框架可能过期。"""
    _check_board(board_id)
    item = db.latest_domain_framework(board_id)
    if not item:
        return {"content": None, "message": "暂无领域认知框架，请点击生成"}
    try:
        obj = json.loads(item["content"])
    except (json.JSONDecodeError, TypeError):
        obj = {"底层逻辑": "领域认知数据解析失败"}
    obj["created_at"] = item["created_at"]
    obj["stale"] = (item.get("digest_id") != item.get("current_digest_id"))
    return obj


@app.post("/api/{board_id}/domain-framework")
async def api_generate_domain_framework(board_id: str) -> dict[str, Any]:
    """基于最新简报与资讯，生成领域认知框架。"""
    _check_board(board_id)
    obj = await summarizer.generate_domain_framework(board_id)
    if not obj:
        raise HTTPException(400, "生成失败：该板块暂无材料或 DeepSeek 调用失败")
    return {"ok": True, **obj}


# ---------------- 学习加速器（思维模型 / 费曼检查 / 学习记录 / 领域迁移） ----------------

@app.get("/api/frameworks")
async def api_frameworks():
    from .agents.frameworks import ALL_FRAMEWORKS_META
    return {"frameworks": ALL_FRAMEWORKS_META}


@app.get("/api/mental-models")
async def api_mental_models():
    from .agents.frameworks import MENTAL_MODELS
    return {"models": MENTAL_MODELS}


@app.post("/api/{board_id}/feynman-check")
async def api_feynman_check(board_id: str, body: FeynmanIn):
    _check_board(board_id)
    text = (body.text or "").strip()
    if not text:
        raise HTTPException(400, "请先写下你的理解")
    item = db.latest_domain_framework(board_id)
    if not item:
        raise HTTPException(400, "该板块暂无领域认知框架，请先到学习中心生成")
    feedback = await learning.feynman_check(item.get("content") or "{}", text)
    return {"feedback": feedback}


@app.post("/api/{board_id}/learned")
async def api_learned(board_id: str, body: LearnedIn):
    _check_board(board_id)
    topic = (body.topic or "").strip()
    if not topic:
        raise HTTPException(400, "主题不能为空")
    lid = db.log_learning(board_id, topic)
    return {"ok": True, "id": lid}


@app.get("/api/learning-log")
async def api_learning_log():
    return {"log": db.list_learning_log(), "due": db.due_reviews()}


@app.post("/api/transfer")
async def api_transfer(body: TransferIn):
    a = (body.board_a or "").strip()
    b = (body.board_b or "").strip()
    if a not in config.BOARD_MAP or b not in config.BOARD_MAP:
        raise HTTPException(400, "请选择两个有效板块")
    fa = db.latest_domain_framework(a)
    fb = db.latest_domain_framework(b)
    fa_obj = json.loads(fa["content"]) if fa else None
    fb_obj = json.loads(fb["content"]) if fb else None
    insight = await learning.transfer_insight(a, b, fa_obj, fb_obj)
    return {"insight": insight}


async def _ensure_framework(board_id: str) -> dict | None:
    """取领域认知框架；缺失则自动生成（供领域对比用）。"""
    item = db.latest_domain_framework(board_id)
    if item and item.get("content"):
        try:
            return json.loads(item["content"])
        except (json.JSONDecodeError, TypeError):
            pass
    return await summarizer.generate_domain_framework(board_id)


@app.post("/api/compare")
async def api_compare(body: TransferIn):
    """智能领域对比：自动生成缺失框架 + 综合对比洞察。"""
    a = (body.board_a or "").strip()
    b = (body.board_b or "").strip()
    if a not in config.BOARD_MAP or b not in config.BOARD_MAP:
        raise HTTPException(400, "请选择两个有效板块")
    fa_obj = await _ensure_framework(a)
    fb_obj = await _ensure_framework(b)
    insight = await learning.compare_insight(a, b, fa_obj, fb_obj)
    return {"insight": insight, "framework_a": fa_obj, "framework_b": fb_obj}


def _ranking_response(board_id: str) -> dict[str, Any]:
    """组装排行响应：优先返回 AI 更新后入库的版本，否则返回内置快照。"""
    seed = ai_ranking.get_ranking()
    stored = db.latest_ai_ranking(board_id)
    data = ai_ranking.merge_ranking(seed, stored["content"] if stored else None)
    if stored:
        data["created_at"] = stored.get("created_at")
    return {"supported": True, **data}


@app.get("/api/{board_id}/ai-ranking")
async def api_ai_ranking(board_id: str) -> dict[str, Any]:
    """按使用场景划分的主流 AI 排行（仅白名单板块可用）。"""
    _check_board(board_id)
    if board_id not in config.RANKING_BOARDS:
        return {"supported": False, "scenarios": [], "message": "该板块未启用 AI 排行功能"}
    return _ranking_response(board_id)


@app.post("/api/{board_id}/ai-ranking")
async def api_update_ai_ranking(board_id: str) -> dict[str, Any]:
    """结合最新资讯，用 DeepSeek 重新评估排行并入库（手动触发，按次消耗 token）。"""
    _check_board(board_id)
    if board_id not in config.RANKING_BOARDS:
        raise HTTPException(400, "该板块未启用 AI 排行功能")
    try:
        obj = await summarizer.generate_ai_ranking(board_id)
    except summarizer.NoApiKeyError as e:
        raise HTTPException(400, str(e))
    if not obj:
        raise HTTPException(400, "更新失败：DeepSeek 调用失败或输出格式不合法，请稍后重试")
    return {"ok": True, **_ranking_response(board_id)}


@app.post("/api/{board_id}/refresh")
async def api_refresh(board_id: str) -> dict[str, Any]:
    _check_board(board_id)
    result = await scheduler.refresh_and_summarize(board_id)
    return result


@app.post("/api/refresh-all")
async def api_refresh_all() -> list[dict[str, Any]]:
    async def one(bid: str) -> dict:
        return await scheduler.refresh_and_summarize(bid)
    returns = await asyncio.gather(*(one(b["id"]) for b in config.BOARDS))
    return list(returns)


# ---------------- 深度研究（多智能体 Plan-Execute-Synthesize） ----------------

def _prep_session(board_id: str, sid: str | None, question: str) -> str | None:
    """深度研究/分析的可选会话落库：校验归属、写用户消息、首个问题改标题。"""
    sid = (sid or "").strip() or None
    if sid and not db.get_session(board_id, sid):
        raise HTTPException(404, "会话不存在")
    if sid:
        if not db.list_messages(board_id, sid):
            sess = db.get_session(board_id, sid)
            title = _short_title(question)
            if sess and title and (not sess.get("title") or str(sess["title"]).startswith("新对话")):
                db.rename_session(board_id, sid, title)
        db.add_message(board_id, sid, "user", question)
    return sid


@app.post("/api/{board_id}/deep-research")
async def api_deep_research(board_id: str, body: DeepResearchIn) -> StreamingResponse:
    _check_board(board_id)
    question = (body.question or "").strip()
    if not question:
        raise HTTPException(400, "问题不能为空")
    sid = _prep_session(board_id, body.session_id, question)
    run_id = db.create_agent_run(board_id, "deep_research", "plan_execute")

    async def gen():
        status = "done"
        report = ""
        try:
            async for ev in research.deep_research(board_id, question, run_id=run_id):
                if ev.get("event") == "agent.result" and ev.get("agent") == "editor":
                    report = (ev.get("payload") or {}).get("report") or report
                if ev.get("event") == "run.complete" and ev.get("report"):
                    report = ev.get("report")
                yield _sse(ev)
        except NoApiKeyError as e:
            status = "failed"
            report = report or f"⚠️ {e}"
            yield _sse({"event": "agent.error", "message": f"⚠️ {e}"})
        except BudgetExceeded as e:
            status = "failed"
            report = report or str(e)
            yield _sse({"event": "budget.warn", "message": str(e)})
        except Exception as e:  # noqa: BLE001
            status = "failed"
            report = report or f"⚠️ 生成失败：{e}"
            yield _sse({"event": "agent.error", "message": f"⚠️ 生成失败：{e}"})
        finally:
            try:
                db.finish_agent_run(run_id, status, 0)
            except Exception:  # noqa: BLE001
                pass
            if sid and report:
                try:
                    db.add_message(board_id, sid, "assistant", report)
                except Exception:  # noqa: BLE001
                    pass
        yield "data: [DONE]\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")


# ---------------- 结构化分析（麦肯锡式：问题树/MECE/假设检验） ----------------

@app.post("/api/{board_id}/deep-analysis")
async def api_deep_analysis(board_id: str, body: DeepResearchIn) -> StreamingResponse:
    _check_board(board_id)
    question = (body.question or "").strip()
    if not question:
        raise HTTPException(400, "问题不能为空")
    sid = _prep_session(board_id, body.session_id, question)
    run_id = db.create_agent_run(board_id, "deep_analysis", "analysis")

    async def gen():
        status = "done"
        report = ""
        try:
            async for ev in analysis.deep_analysis(board_id, question, framework_id=body.framework, run_id=run_id):
                if ev.get("event") == "agent.result" and ev.get("agent") == "editor":
                    report = (ev.get("payload") or {}).get("report") or report
                if ev.get("event") == "run.complete" and ev.get("report"):
                    report = ev.get("report")
                yield _sse(ev)
        except NoApiKeyError as e:
            status = "failed"
            report = report or f"⚠️ {e}"
            yield _sse({"event": "agent.error", "message": f"⚠️ {e}"})
        except BudgetExceeded as e:
            status = "failed"
            report = report or str(e)
            yield _sse({"event": "budget.warn", "message": str(e)})
        except Exception as e:  # noqa: BLE001
            status = "failed"
            report = report or f"⚠️ 生成失败：{e}"
            yield _sse({"event": "agent.error", "message": f"⚠️ 生成失败：{e}"})
        finally:
            try:
                db.finish_agent_run(run_id, status, 0)
            except Exception:  # noqa: BLE001
                pass
            if sid and report:
                try:
                    db.add_message(board_id, sid, "assistant", report)
                except Exception:  # noqa: BLE001
                    pass
        yield "data: [DONE]\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")


# ---------------- 全能分析（框架路由 + 多框架并行 + 冲突消解合成） ----------------

@app.post("/api/{board_id}/meta-analysis")
async def api_meta_analysis(board_id: str, body: DeepResearchIn) -> StreamingResponse:
    _check_board(board_id)
    question = (body.question or "").strip()
    if not question:
        raise HTTPException(400, "问题不能为空")
    sid = _prep_session(board_id, body.session_id, question)
    run_id = db.create_agent_run(board_id, "meta_analysis", "analysis")

    async def gen():
        status = "done"
        report = ""
        try:
            async for ev in meta.meta_analysis(board_id, question, run_id=run_id):
                if ev.get("event") == "run.complete" and ev.get("report"):
                    report = ev.get("report")
                yield _sse(ev)
        except NoApiKeyError as e:
            status = "failed"
            report = report or f"⚠️ {e}"
            yield _sse({"event": "agent.error", "message": f"⚠️ {e}"})
        except BudgetExceeded as e:
            status = "failed"
            report = report or str(e)
            yield _sse({"event": "budget.warn", "message": str(e)})
        except Exception as e:  # noqa: BLE001
            status = "failed"
            report = report or f"⚠️ 生成失败：{e}"
            yield _sse({"event": "agent.error", "message": f"⚠️ 生成失败：{e}"})
        finally:
            try:
                db.finish_agent_run(run_id, status, 0)
            except Exception:  # noqa: BLE001
                pass
            if sid and report:
                try:
                    db.add_message(board_id, sid, "assistant", report)
                except Exception:  # noqa: BLE001
                    pass
        yield "data: [DONE]\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")


# ---------------- 经济/股票数据分析（权威数据源 + 确定性指标） ----------------

@app.get("/api/{board_id}/market/indicators")
async def api_market_indicators(board_id: str):
    _check_board(board_id)
    return {"indicators": [market.fetch_macro(k["key"]) for k in market.list_indicators()]}


@app.get("/api/{board_id}/market/stock")
async def api_market_stock(board_id: str, code: str = Query("")):
    _check_board(board_id)
    return market.fetch_stock(code)


# ---------------- 全局搜索（跨板块） ----------------

@app.get("/api/search")
async def api_search(q: str = Query(""), limit: int = Query(50, ge=1, le=200)):
    kw = (q or "").strip()
    if not kw:
        return {"query": kw, "results": []}
    results = db.search_articles(kw, limit=limit)
    for a in results:
        a["board_name"] = config.BOARD_MAP.get(a.get("board_id"), {}).get("name", a.get("board_id"))
    return {"query": kw, "results": results}


# ---------------- 知识图谱（Graph 关联官） ----------------

@app.get("/api/{board_id}/graph")
async def api_graph(board_id: str, entity: str = Query(""), hops: int = Query(1, ge=1, le=3)):
    _check_board(board_id)
    entity = (entity or "").strip()
    if not entity:
        return {"entities": db.list_entity_names()[:200], "relations": []}
    return graph.query_entity(entity, max_hops=hops)


# ---------------- 确定性计算与图表（Quant / Visualizer） ----------------

@app.post("/api/{board_id}/calc")
async def api_calc(board_id: str, body: CalcIn):
    _check_board(board_id)
    if not (body.task or "").strip():
        raise HTTPException(400, "任务不能为空")
    return await quant.quant_calc(body.task.strip(), body.data or "")


@app.post("/api/{board_id}/chart")
async def api_chart(board_id: str, body: ChartIn):
    _check_board(board_id)
    if not (body.data or "").strip():
        raise HTTPException(400, "数据不能为空")
    return await quant.visualize(body.data)


# ---------------- 会话（强隔离） ----------------

@app.get("/api/{board_id}/sessions")
async def api_sessions(board_id: str) -> list[dict]:
    _check_board(board_id)
    return db.list_sessions(board_id)


@app.post("/api/{board_id}/sessions")
async def api_create_session(board_id: str, body: SessionIn) -> dict:
    _check_board(board_id)
    sid = db.create_session(board_id, body.title or "新对话")
    return {"session_id": sid, "title": body.title}


@app.patch("/api/{board_id}/sessions/{session_id}")
async def api_rename_session(board_id: str, session_id: str, body: SessionRename) -> dict:
    _check_board(board_id)
    if not db.get_session(board_id, session_id):
        raise HTTPException(404, "会话不存在")
    db.rename_session(board_id, session_id, body.title)
    return {"ok": True}


@app.delete("/api/{board_id}/sessions/{session_id}")
async def api_delete_session(board_id: str, session_id: str) -> dict:
    _check_board(board_id)
    if not db.get_session(board_id, session_id):
        raise HTTPException(404, "会话不存在")
    db.delete_session(board_id, session_id)
    return {"ok": True}


@app.get("/api/{board_id}/sessions/{session_id}/messages")
async def api_messages(board_id: str, session_id: str) -> list[dict]:
    _check_board(board_id)
    if not db.get_session(board_id, session_id):
        raise HTTPException(404, "会话不存在")
    return db.list_messages(board_id, session_id)


def _short_title(text: str, limit: int = 20) -> str:
    """把首个问题压缩为会话标题：合并空白，超长截断并加省略号。"""
    s = " ".join((text or "").split())
    if len(s) <= limit:
        return s
    return s[:limit].rstrip() + "…"


@app.post("/api/{board_id}/sessions/{session_id}/chat")
async def api_chat(board_id: str, session_id: str, body: ChatIn) -> StreamingResponse:
    _check_board(board_id)
    if body.session_id != session_id:
        raise HTTPException(400, "session_id 不一致")
    if not db.get_session(board_id, session_id):
        raise HTTPException(404, "会话不存在")
    question = (body.question or "").strip()
    if not question:
        raise HTTPException(400, "问题不能为空")

    history = db.list_messages(board_id, session_id)
    # 新对话的首个问题：把「新对话 HH:MM」同步为问题简写
    if not history:
        sess = db.get_session(board_id, session_id)
        title = _short_title(question)
        if sess and title and (not sess.get("title") or str(sess["title"]).startswith("新对话")):
            db.rename_session(board_id, session_id, title)
    db.add_message(board_id, session_id, "user", question)

    async def gen():
        parts: list[str] = []
        try:
            async for delta in summarizer.stream_chat(board_id, history, question, web_search=body.web_search):
                parts.append(delta)
                yield _sse(delta)
        except summarizer.NoApiKeyError as e:
            msg = f"⚠️ {e}"
            parts.append(msg)
            yield _sse(msg)
        except Exception as e:  # noqa: BLE001
            msg = f"⚠️ 生成失败：{e}"
            parts.append(msg)
            yield _sse(msg)
        answer = "".join(parts)
        db.add_message(board_id, session_id, "assistant", answer)
        yield "data: [DONE]\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")


# ---------------- 笔记本（全局，跨板块） ----------------

@app.get("/api/notes")
async def api_notes() -> list[dict]:
    return db.list_notes()


@app.post("/api/notes")
async def api_create_note(body: NoteIn) -> dict:
    note_id = db.create_note((body.content or "").strip())
    note = db.get_note(note_id)
    return {"ok": True, **note}


@app.patch("/api/notes/{note_id}")
async def api_update_note(note_id: int, body: NoteIn) -> dict:
    if not db.get_note(note_id):
        raise HTTPException(404, "笔记不存在")
    db.update_note(note_id, body.content or "")
    return {"ok": True}


@app.delete("/api/notes/{note_id}")
async def api_delete_note(note_id: int) -> dict:
    if not db.get_note(note_id):
        raise HTTPException(404, "笔记不存在")
    db.delete_note(note_id)
    return {"ok": True}


# ---------------- 板块搜索要求（用户自定义） ----------------

@app.get("/api/{board_id}/search-req")
async def api_get_search_req(board_id: str) -> dict:
    _check_board(board_id)
    return {"board_id": board_id, "requirement": db.get_search_req(board_id)}


@app.put("/api/{board_id}/search-req")
async def api_set_search_req(board_id: str, body: SearchReqIn) -> dict:
    _check_board(board_id)
    db.set_search_req(board_id, (body.requirement or "").strip())
    return {"ok": True}


# ---------------- 前端静态托管 ----------------


class NoCacheStaticFiles(StaticFiles):
    """静态文件强制不缓存：前端改动后浏览器无需强刷即拿到最新版。"""

    async def get_response(self, path: str, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        return response


@app.get("/")
async def index():
    return FileResponse(
        str(config.FRONTEND_DIR / "index.html"),
        headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
    )


app.mount("/static", NoCacheStaticFiles(directory=str(config.FRONTEND_DIR)), name="static")
