"""SQLite 数据层。

设计要点：
  1. WAL 模式：抓取器并发写、前端并发读互不阻塞。
  2. FTS5 trigram 分词：解决中文子串检索（unicode61 会把连续汉字当成一个 token）。
  3. 会话隔离：所有会话/消息查询都强制带 board_id，从数据层杜绝板块信息串味。
  4. 文章去重指纹：simhash 与 normalized_title 建索引。
"""
from __future__ import annotations

import json
import logging
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterable

from . import config

log = logging.getLogger("db")

_write_lock = threading.RLock()

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA busy_timeout=8000;

CREATE TABLE IF NOT EXISTS articles (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    board_id     TEXT NOT NULL,
    source_id    TEXT NOT NULL,
    source_name  TEXT NOT NULL,
    title        TEXT NOT NULL,
    url          TEXT NOT NULL,
    published_at TEXT,
    content      TEXT,
    summary      TEXT,
    importance   REAL DEFAULT 0,
    tags         TEXT DEFAULT '[]',
    simhash      TEXT,
    norm_title   TEXT,
    content_vector TEXT,
    read_depth    TEXT,
    heat          INTEGER DEFAULT 0,
    created_at   TEXT NOT NULL,
    UNIQUE(board_id, url)
);
CREATE INDEX IF NOT EXISTS idx_articles_board_time ON articles(board_id, published_at DESC);
CREATE INDEX IF NOT EXISTS idx_articles_board_sim ON articles(board_id, simhash);

CREATE TABLE IF NOT EXISTS digests (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    board_id    TEXT NOT NULL,
    period      TEXT NOT NULL,
    content     TEXT NOT NULL,
    article_cnt INTEGER DEFAULT 0,
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_digests_board_time ON digests(board_id, created_at DESC);

-- 小白解读：每个板块一条，关联到生成时的简报 id，简报更新后需重新生成
CREATE TABLE IF NOT EXISTS plain_explain (
    board_id   TEXT PRIMARY KEY,
    digest_id  INTEGER,
    content    TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- 知识点：每个板块一条（JSON），关联到生成时的简报 id，简报更新后需重新生成
CREATE TABLE IF NOT EXISTS knowledge_points (
    board_id   TEXT PRIMARY KEY,
    digest_id  INTEGER,
    content    TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- 领域认知框架：每个板块一条（JSON），关联到生成时的简报 id
CREATE TABLE IF NOT EXISTS domain_frameworks (
    board_id   TEXT PRIMARY KEY,
    digest_id  INTEGER,
    content    TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- AI 场景排行：AI 结合最新资讯更新后的排行（JSON）；无记录时使用内置快照
CREATE TABLE IF NOT EXISTS ai_ranking (
    board_id   TEXT PRIMARY KEY,
    content    TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id         TEXT PRIMARY KEY,
    board_id   TEXT NOT NULL,
    title      TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_board ON sessions(board_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    board_id   TEXT NOT NULL,
    role       TEXT NOT NULL,
    content    TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id);

CREATE TABLE IF NOT EXISTS notes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    content    TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS board_search_req (
    board_id    TEXT PRIMARY KEY,
    requirement TEXT NOT NULL DEFAULT '',
    updated_at  TEXT NOT NULL
);

-- 简报置信度：每个板块一条（JSON 明细），关联到生成时的简报 id
CREATE TABLE IF NOT EXISTS digest_confidence (
    board_id   TEXT PRIMARY KEY,
    digest_id  INTEGER,
    score      REAL,
    level      TEXT,
    detail     TEXT,
    created_at TEXT NOT NULL
);

-- 智能体军团：运行记录与中间产物（可审计、可回放）
CREATE TABLE IF NOT EXISTS agent_runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    board_id    TEXT NOT NULL,
    task        TEXT NOT NULL,
    mode        TEXT NOT NULL,
    status      TEXT NOT NULL,
    tokens_used INTEGER DEFAULT 0,
    created_at  TEXT NOT NULL,
    finished_at TEXT
);
CREATE TABLE IF NOT EXISTS agent_artifacts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id     INTEGER NOT NULL,
    agent      TEXT NOT NULL,
    seq        INTEGER NOT NULL,
    input      TEXT NOT NULL,
    output     TEXT,
    status     TEXT NOT NULL,
    tokens     INTEGER DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agent_artifacts_run ON agent_artifacts(run_id, seq);

-- 每日 token 用量（硬预算）
CREATE TABLE IF NOT EXISTS token_usage (
    day    TEXT PRIMARY KEY,
    tokens INTEGER NOT NULL DEFAULT 0
);

-- 简报事实核查结果（每个板块保留最新一份，关联到生成时的简报 id）
CREATE TABLE IF NOT EXISTS fact_checks (
    board_id   TEXT PRIMARY KEY,
    digest_id  INTEGER,
    content    TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- 知识图谱（跨板块实体与关系，Graph 关联官；实体名全局唯一）
CREATE TABLE IF NOT EXISTS entities (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL UNIQUE,
    type       TEXT,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS relations (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    head       TEXT NOT NULL,
    relation   TEXT NOT NULL,
    tail       TEXT NOT NULL,
    evidence   TEXT,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_relations_head ON relations(head);
CREATE INDEX IF NOT EXISTS idx_relations_tail ON relations(tail);

-- 长期记忆（主题跟踪 / 历史结论复用）
CREATE TABLE IF NOT EXISTS memories (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    board_id   TEXT NOT NULL,
    topic      TEXT NOT NULL,
    content    TEXT NOT NULL,
    tags       TEXT DEFAULT '[]',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_memories_board ON memories(board_id);

-- 学习记录（间隔重复，SM-2）：记录学过的领域/主题与下次复习时间
CREATE TABLE IF NOT EXISTS learning_log (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    board_id     TEXT NOT NULL,
    topic        TEXT NOT NULL,
    learned_at   TEXT NOT NULL,
    review_at    TEXT NOT NULL,
    review_count INTEGER DEFAULT 0,
    ef           REAL DEFAULT 2.5,
    interval_days INTEGER DEFAULT 1,
    repetitions  INTEGER DEFAULT 0,
    question     TEXT,
    answer       TEXT
);
CREATE INDEX IF NOT EXISTS idx_learning_review ON learning_log(review_at);

-- LLM 响应缓存（省 token）
CREATE TABLE IF NOT EXISTS llm_cache (
    cache_key  TEXT PRIMARY KEY,
    response   TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- 主题订阅（追踪新进展）
CREATE TABLE IF NOT EXISTS subscriptions (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    topic        TEXT NOT NULL UNIQUE,
    last_checked TEXT NOT NULL,
    created_at   TEXT NOT NULL
);

-- 信源健康状态
CREATE TABLE IF NOT EXISTS source_status (
    source_id    TEXT PRIMARY KEY,
    last_ok      TEXT,
    last_error   TEXT,
    fail_count   INTEGER DEFAULT 0
);
"""

# FTS5 虚拟表：优先 trigram（中文友好），失败则退回 unicode61
FTS_TRIGRAM = """
CREATE VIRTUAL TABLE IF NOT EXISTS articles_fts USING fts5(
    title, summary, content,
    content='articles', content_rowid='id', tokenize='trigram'
);
"""
FTS_UNICODE = """
CREATE VIRTUAL TABLE IF NOT EXISTS articles_fts USING fts5(
    title, summary, content,
    content='articles', content_rowid='id', tokenize='unicode61'
);
"""

TRIGGERS = """
CREATE TRIGGER IF NOT EXISTS articles_ai AFTER INSERT ON articles BEGIN
  INSERT INTO articles_fts(rowid, title, summary, content) VALUES (new.id, new.title, new.summary, new.content);
END;
CREATE TRIGGER IF NOT EXISTS articles_ad AFTER DELETE ON articles BEGIN
  INSERT INTO articles_fts(articles_fts, rowid, title, summary, content) VALUES('delete', old.id, old.title, old.summary, old.content);
END;
CREATE TRIGGER IF NOT EXISTS articles_au AFTER UPDATE ON articles BEGIN
  INSERT INTO articles_fts(articles_fts, rowid, title, summary, content) VALUES('delete', old.id, old.title, old.summary, old.content);
  INSERT INTO articles_fts(rowid, title, summary, content) VALUES (new.id, new.title, new.summary, new.content);
END;
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(config.DB_PATH), timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, decl: str) -> None:
    """幂等迁移：若列不存在则 ALTER TABLE 加列（旧库升级用）。"""
    cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")


def init_db() -> None:
    with _write_lock, connect() as conn:
        conn.executescript(SCHEMA)
        # 旧库迁移：语义向量去重新增列
        _ensure_column(conn, "articles", "content_vector", "TEXT")
        # 旧库迁移：阅读深度新增列
        _ensure_column(conn, "articles", "read_depth", "TEXT")
        # 旧库迁移：热度（引用数/点赞数）新增列
        _ensure_column(conn, "articles", "heat", "INTEGER DEFAULT 0")
        # 旧库迁移：学习记录 SM-2 字段（难度系数/间隔/重复次数/抽背问题与答案）
        for col, decl in (("ef", "REAL DEFAULT 2.5"), ("interval_days", "INTEGER DEFAULT 1"),
                          ("repetitions", "INTEGER DEFAULT 0"), ("question", "TEXT"),
                          ("answer", "TEXT")):
            _ensure_column(conn, "learning_log", col, decl)
        try:
            conn.execute(FTS_TRIGRAM)
        except sqlite3.OperationalError:
            conn.execute(FTS_UNICODE)
        conn.executescript(TRIGGERS)
        conn.commit()
    # 旧库升级后，已有文章缺语义向量，补齐后第三级去重才对旧数据生效（幂等，之后为空操作）
    try:
        filled = backfill_content_vectors()
        if filled:
            log.info("已回填 %d 条历史文章的语义向量", filled)
    except Exception as e:  # noqa: BLE001
        log.warning("回填语义向量失败（不影响启动）: %s", e)
    # 旧库升级后，已有文章缺阅读深度，按本地规则补齐（幂等，之后为空操作）
    try:
        filled = backfill_read_depth()
        if filled:
            log.info("已回填 %d 条历史文章的阅读深度", filled)
    except Exception as e:  # noqa: BLE001
        log.warning("回填阅读深度失败（不影响启动）: %s", e)


def backfill_content_vectors() -> int:
    """为缺失语义向量的历史文章补齐 content_vector（幂等：只处理空值行）。"""
    from . import dedup
    n = 0
    with _write_lock, connect() as conn:
        rows = conn.execute(
            "SELECT id, title, content FROM articles WHERE content_vector IS NULL OR content_vector=''"
        ).fetchall()
        for r in rows:
            vec = dedup.content_vector(
                (r["title"] or "") + " " + (r["content"] or "")[:1500]
            )
            conn.execute("UPDATE articles SET content_vector=? WHERE id=?", (vec, r["id"]))
            n += 1
        if rows:
            conn.commit()
    return n


def backfill_read_depth() -> int:
    """为缺失阅读深度的历史文章按本地规则补齐 read_depth（幂等：只处理空值行，零 token）。"""
    from . import read_depth
    n = 0
    with _write_lock, connect() as conn:
        rows = conn.execute(
            "SELECT id, board_id, title, content, summary, importance "
            "FROM articles WHERE read_depth IS NULL OR read_depth=''"
        ).fetchall()
        for r in rows:
            d = read_depth.infer_read_depth(
                r["board_id"],
                {"title": r["title"], "content": r["content"],
                 "summary": r["summary"], "importance": r["importance"]},
            )
            conn.execute("UPDATE articles SET read_depth=? WHERE id=?", (d, r["id"]))
            n += 1
        if rows:
            conn.commit()
    return n


@contextmanager
def read_conn():
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


# ---------------- 文章 ----------------

def insert_article(article: dict[str, Any]) -> bool:
    """插入文章；URL 在同一板块内唯一。返回是否真正插入。"""
    with _write_lock, connect() as conn:
        try:
            conn.execute(
                """INSERT INTO articles
                   (board_id, source_id, source_name, title, url, published_at, content,
                    summary, importance, tags, simhash, norm_title, content_vector, read_depth, heat, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    article["board_id"], article["source_id"], article["source_name"],
                    article["title"], article["url"], article.get("published_at"),
                    article.get("content", ""), article.get("summary", ""),
                    float(article.get("importance", 0)), json.dumps(article.get("tags", []), ensure_ascii=False),
                    article.get("simhash", ""), article.get("norm_title", ""),
                    article.get("content_vector", ""), article.get("read_depth", ""),
                    int(article.get("heat", 0)), _now(),
                ),
            )
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False


def update_article_summary(article_id: int, summary: str, importance: float, tags: list[str],
                           depth: str = "skim") -> None:
    with _write_lock, connect() as conn:
        conn.execute(
            "UPDATE articles SET summary=?, importance=?, tags=?, read_depth=? WHERE id=?",
            (summary, importance, json.dumps(tags, ensure_ascii=False), depth, article_id),
        )
        conn.commit()


def get_candidates_for_sim(board_id: str, days: int = 7) -> list[dict]:
    """取近 N 天该板块文章的指纹，用于去重比对。"""
    with read_conn() as conn:
        rows = conn.execute(
            """SELECT id, simhash, norm_title, content_vector, published_at, created_at
               FROM articles
               WHERE board_id=? AND (created_at >= date('now', ?))""",
            (board_id, f"-{days} days"),
        ).fetchall()
    return [dict(r) for r in rows]


def _attach_authority(article: dict) -> dict:
    """为文章附加来源权威信息，供前端展示「权威/可靠/一般/可疑」徽章（零 token）。"""
    try:
        from . import source_credibility
        r = source_credibility.score_source(
            article.get("url", ""), article.get("source_name", ""), article.get("published_at")
        )
        article["authority"] = {"level": r["level"], "label": r["label"], "score": r["score"]}
    except Exception:  # noqa: BLE001
        article["authority"] = {"level": "中", "label": "一般", "score": 38}
    return article


def _fts_usable(keyword: str) -> bool:
    """FTS5 trigram 分词只对 >=3 字符的短语产出 token，更短的查询必然命中 0 条。"""
    return len((keyword or "").strip()) >= 3


def list_articles(board_id: str, limit: int = 60, min_importance: float = 0,
                  keyword: str = "", order: str = "time") -> list[dict]:
    """按板块列出文章；keyword 走 FTS5，短词 / 未命中 / 语法异常时回退 LIKE。所有查询带 board_id。

    order: "time" 按发布时间倒序（默认）；"importance" 按综合质量分倒序；"heat" 按热度（引用/点赞）倒序。
    """
    if order == "importance":
        order_sql = "a.importance DESC, a.published_at DESC, a.id DESC"
    elif order == "heat":
        order_sql = "a.heat DESC, a.published_at DESC, a.id DESC"
    else:
        order_sql = "a.published_at DESC, a.id DESC"
    kw = keyword.strip()
    with read_conn() as conn:
        if kw:
            rows: list[sqlite3.Row] = []
            if _fts_usable(kw):
                try:
                    rows = conn.execute(
                        f"""SELECT a.* FROM articles a
                           JOIN articles_fts f ON f.rowid = a.id
                           WHERE a.board_id=? AND articles_fts MATCH ? AND a.importance>=?
                           ORDER BY {order_sql} LIMIT ?""",
                        (board_id, _fts_query(kw), min_importance, limit),
                    ).fetchall()
                except sqlite3.OperationalError:
                    rows = []
            if not rows:
                # FTS 未命中（短词 / 无 token / 异常）→ LIKE 兜底，保证中文 1-2 字等短词可搜
                like = f"%{kw}%"
                rows = conn.execute(
                    f"""SELECT * FROM articles
                       WHERE board_id=? AND importance>=? AND (title LIKE ? OR summary LIKE ?)
                       ORDER BY {order_sql.replace('a.', '')} LIMIT ?""",
                    (board_id, min_importance, like, like, limit),
                ).fetchall()
        else:
            rows = conn.execute(
                f"""SELECT * FROM articles
                   WHERE board_id=? AND importance>=?
                   ORDER BY {order_sql.replace('a.', '')} LIMIT ?""",
                (board_id, min_importance, limit),
            ).fetchall()
    return [_attach_authority(_decode_article(dict(r))) for r in rows]


def search_articles(keyword: str, limit: int = 50) -> list[dict]:
    """跨板块混合检索：FTS/LIKE 召回 + BM25（词法）+ 向量余弦（语义）加权融合排序。

    参考标准 IR 混合检索（BM25 + dense 融合）：词法保证精确命中，向量补充语义相近
    （如「AI 取代人」也能召回「大模型对就业的影响」）。
    """
    from . import dedup
    kw = (keyword or "").strip()
    if not kw:
        return []
    # 1) 广召回：FTS 命中 → LIKE 兜底 → 近期文章兜底
    with read_conn() as conn:
        candidates: list[dict] = []
        if len(kw) >= 3:
            try:
                rows = conn.execute(
                    """SELECT a.* FROM articles a JOIN articles_fts f ON f.rowid = a.id
                       WHERE articles_fts MATCH ? ORDER BY a.importance DESC LIMIT 200""",
                    (_fts_query(kw),),
                ).fetchall()
                candidates = [dict(r) for r in rows]
            except sqlite3.OperationalError:
                candidates = []
        if len(candidates) < 30:
            like = f"%{kw}%"
            rows = conn.execute(
                """SELECT * FROM articles WHERE title LIKE ? OR summary LIKE ? OR content LIKE ?
                   ORDER BY importance DESC LIMIT 200""",
                (like, like, like),
            ).fetchall()
            seen = {c["id"] for c in candidates}
            candidates += [dict(r) for r in rows if r["id"] not in seen]
        if len(candidates) < 20:
            rows = conn.execute(
                "SELECT * FROM articles ORDER BY published_at DESC LIMIT 300"
            ).fetchall()
            seen = {c["id"] for c in candidates}
            candidates += [dict(r) for r in rows if r["id"] not in seen]
    if not candidates:
        return []
    # 2) BM25 词法评分
    q_tokens = dedup._semantic_tokens(kw)
    docs = [
        dedup._semantic_tokens(
            (c.get("title") or "") + " " + (c.get("summary") or "") + " " + (c.get("content") or "")[:500]
        )
        for c in candidates
    ]
    try:
        from rank_bm25 import BM25Okapi
        bm25_scores = BM25Okapi(docs).get_scores(q_tokens)
    except Exception:  # noqa: BLE001
        bm25_scores = [0.0] * len(candidates)
    # 3) 向量余弦（L2 归一化 TF 向量）
    q_vec = dedup.content_vector(kw)
    cos_scores = [dedup.content_similarity(q_vec, c.get("content_vector") or "") for c in candidates]

    def _norm(scores):
        m = max(scores) if scores else 0.0
        return [s / m if m > 0 else 0.0 for s in scores]

    bm25_n, cos_n = _norm(bm25_scores), _norm(cos_scores)
    scored = []
    for c, b, v in zip(candidates, bm25_n, cos_n):
        c["score"] = round(0.6 * b + 0.4 * v, 3)
        scored.append(c)
    scored.sort(key=lambda x: x["score"], reverse=True)
    return [_attach_authority(_decode_article(s)) for s in scored[:limit]]


def _fts_query(keyword: str) -> str:
    """把用户输入包成字面短语，避免 MATCH 语法报错。"""
    kw = keyword.strip().replace('"', '""')
    return f'"{kw}"'


def _decode_article(a: dict) -> dict:
    try:
        a["tags"] = json.loads(a.get("tags") or "[]")
    except (json.JSONDecodeError, TypeError):
        a["tags"] = []
    return a


def purge_old(days: int = None) -> int:
    days = days or config.ARTICLE_RETENTION_DAYS
    with _write_lock, connect() as conn:
        cur = conn.execute("DELETE FROM articles WHERE created_at < date('now', ?)", (f"-{days} days",))
        conn.commit()
        return cur.rowcount


# ---------------- 简报 ----------------

def insert_digest(board_id: str, period: str, content: str, article_cnt: int) -> int:
    with _write_lock, connect() as conn:
        cur = conn.execute(
            "INSERT INTO digests(board_id, period, content, article_cnt, created_at) VALUES (?,?,?,?,?)",
            (board_id, period, content, article_cnt, _now()),
        )
        conn.commit()
        return cur.lastrowid


def latest_digest(board_id: str) -> dict | None:
    with read_conn() as conn:
        row = conn.execute(
            "SELECT * FROM digests WHERE board_id=? ORDER BY id DESC LIMIT 1", (board_id,)
        ).fetchone()
    return dict(row) if row else None


# ---------------- 小白解读 ----------------

def save_plain_explain(board_id: str, digest_id: int | None, content: str) -> None:
    """覆盖式保存某板块的小白解读（每板块只保留最新一条）。"""
    with _write_lock, connect() as conn:
        conn.execute(
            """INSERT INTO plain_explain(board_id, digest_id, content, created_at)
               VALUES (?,?,?,?)
               ON CONFLICT(board_id) DO UPDATE SET
                 digest_id=excluded.digest_id, content=excluded.content, created_at=excluded.created_at""",
            (board_id, digest_id, content, _now()),
        )
        conn.commit()


def latest_plain_explain(board_id: str) -> dict | None:
    """取小白解读，并附带当前最新简报 id，供前端判断是否过期。"""
    with read_conn() as conn:
        row = conn.execute(
            """SELECT p.*,
                      (SELECT id FROM digests WHERE board_id=p.board_id ORDER BY id DESC LIMIT 1) AS current_digest_id
               FROM plain_explain p WHERE p.board_id=?""",
            (board_id,),
        ).fetchone()
    return dict(row) if row else None


# ---------------- 知识点 ----------------

def save_knowledge_points(board_id: str, digest_id: int | None, content: str) -> None:
    """覆盖式保存某板块的知识点 JSON（每板块只保留最新一条）。"""
    with _write_lock, connect() as conn:
        conn.execute(
            """INSERT INTO knowledge_points(board_id, digest_id, content, created_at)
               VALUES (?,?,?,?)
               ON CONFLICT(board_id) DO UPDATE SET
                 digest_id=excluded.digest_id, content=excluded.content, created_at=excluded.created_at""",
            (board_id, digest_id, content, _now()),
        )
        conn.commit()


def latest_knowledge_points(board_id: str) -> dict | None:
    """取知识点，并附带当前最新简报 id，供前端判断是否过期。"""
    with read_conn() as conn:
        row = conn.execute(
            """SELECT k.*,
                      (SELECT id FROM digests WHERE board_id=k.board_id ORDER BY id DESC LIMIT 1) AS current_digest_id
               FROM knowledge_points k WHERE k.board_id=?""",
            (board_id,),
        ).fetchone()
    return dict(row) if row else None


def save_domain_framework(board_id: str, digest_id: int | None, content: str) -> None:
    """覆盖式保存某板块的领域认知框架（每板块只保留最新一条）。"""
    with _write_lock, connect() as conn:
        conn.execute(
            """INSERT INTO domain_frameworks(board_id, digest_id, content, created_at)
               VALUES (?,?,?,?)
               ON CONFLICT(board_id) DO UPDATE SET
                 digest_id=excluded.digest_id, content=excluded.content, created_at=excluded.created_at""",
            (board_id, digest_id, content, _now()),
        )
        conn.commit()


def latest_domain_framework(board_id: str) -> dict | None:
    """取领域认知框架，并附带当前最新简报 id，供前端判断是否过期。"""
    with read_conn() as conn:
        row = conn.execute(
            """SELECT f.*,
                      (SELECT id FROM digests WHERE board_id=f.board_id ORDER BY id DESC LIMIT 1) AS current_digest_id
               FROM domain_frameworks f WHERE f.board_id=?""",
            (board_id,),
        ).fetchone()
    return dict(row) if row else None


# ---------------- AI 场景排行 ----------------

def save_ai_ranking(board_id: str, content: str) -> str:
    """覆盖式保存某板块经 AI 更新的排行 JSON（每板块只保留最新一条）。"""
    ts = _now()
    with _write_lock, connect() as conn:
        conn.execute(
            """INSERT INTO ai_ranking(board_id, content, created_at)
               VALUES (?,?,?)
               ON CONFLICT(board_id) DO UPDATE SET
                 content=excluded.content, created_at=excluded.created_at""",
            (board_id, content, ts),
        )
        conn.commit()
    return ts


def latest_ai_ranking(board_id: str) -> dict | None:
    with read_conn() as conn:
        row = conn.execute("SELECT * FROM ai_ranking WHERE board_id=?", (board_id,)).fetchone()
    return dict(row) if row else None


# ---------------- 简报置信度 ----------------

def save_digest_confidence(board_id: str, digest_id: int | None, score: float,
                           level: str, detail: dict) -> str:
    """覆盖式保存某板块简报的置信度（每板块只保留最新一条）。"""
    ts = _now()
    with _write_lock, connect() as conn:
        conn.execute(
            """INSERT INTO digest_confidence(board_id, digest_id, score, level, detail, created_at)
               VALUES (?,?,?,?,?,?)
               ON CONFLICT(board_id) DO UPDATE SET
                 digest_id=excluded.digest_id, score=excluded.score,
                 level=excluded.level, detail=excluded.detail, created_at=excluded.created_at""",
            (board_id, digest_id, score, level, json.dumps(detail, ensure_ascii=False), ts),
        )
        conn.commit()
    return ts


def latest_digest_confidence(board_id: str) -> dict | None:
    """取简报置信度，并附带当前最新简报 id，供前端判断是否过期。"""
    with read_conn() as conn:
        row = conn.execute(
            """SELECT c.*,
                      (SELECT id FROM digests WHERE board_id=c.board_id ORDER BY id DESC LIMIT 1) AS current_digest_id
               FROM digest_confidence c WHERE c.board_id=?""",
            (board_id,),
        ).fetchone()
    if not row:
        return None
    d = dict(row)
    try:
        d["detail"] = json.loads(d.get("detail") or "{}")
    except (json.JSONDecodeError, TypeError):
        d["detail"] = {}
    return d


# ---------------- 会话（强隔离） ----------------

def create_session(board_id: str, title: str = "新对话") -> str:
    sid = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S") + "-" + sid_suffix()
    with _write_lock, connect() as conn:
        conn.execute(
            "INSERT INTO sessions(id, board_id, title, created_at, updated_at) VALUES (?,?,?,?,?)",
            (sid, board_id, title, _now(), _now()),
        )
        conn.commit()
    return sid


def sid_suffix() -> str:
    import secrets
    return secrets.token_hex(3)


def list_sessions(board_id: str) -> list[dict]:
    with read_conn() as conn:
        rows = conn.execute(
            "SELECT s.*, (SELECT count(*) FROM messages m WHERE m.session_id=s.id) AS msg_count "
            "FROM sessions s WHERE s.board_id=? ORDER BY s.updated_at DESC",
            (board_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_session(board_id: str, session_id: str) -> dict | None:
    """取会话——必须同时匹配 board_id，防止跨板块访问。"""
    with read_conn() as conn:
        row = conn.execute(
            "SELECT * FROM sessions WHERE id=? AND board_id=?", (session_id, board_id)
        ).fetchone()
    return dict(row) if row else None


def rename_session(board_id: str, session_id: str, title: str) -> None:
    with _write_lock, connect() as conn:
        conn.execute(
            "UPDATE sessions SET title=?, updated_at=? WHERE id=? AND board_id=?",
            (title, _now(), session_id, board_id),
        )
        conn.commit()


def delete_session(board_id: str, session_id: str) -> None:
    with _write_lock, connect() as conn:
        conn.execute("DELETE FROM messages WHERE session_id=? AND board_id=?", (session_id, board_id))
        conn.execute("DELETE FROM sessions WHERE id=? AND board_id=?", (session_id, board_id))
        conn.commit()


def add_message(board_id: str, session_id: str, role: str, content: str) -> None:
    with _write_lock, connect() as conn:
        conn.execute(
            "INSERT INTO messages(session_id, board_id, role, content, created_at) VALUES (?,?,?,?,?)",
            (session_id, board_id, role, content, _now()),
        )
        conn.execute("UPDATE sessions SET updated_at=? WHERE id=? AND board_id=?", (_now(), session_id, board_id))
        conn.commit()


def list_messages(board_id: str, session_id: str, limit: int = 60) -> list[dict]:
    """列消息——同时校验 board_id。"""
    with read_conn() as conn:
        rows = conn.execute(
            "SELECT role, content, created_at FROM messages WHERE session_id=? AND board_id=? ORDER BY id ASC LIMIT ?",
            (session_id, board_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------- 笔记本（全局，跨板块） ----------------

def create_note(content: str = "") -> int:
    with _write_lock, connect() as conn:
        cur = conn.execute(
            "INSERT INTO notes(content, created_at, updated_at) VALUES (?,?,?)",
            (content, _now(), _now()),
        )
        conn.commit()
        return cur.lastrowid


def list_notes() -> list[dict]:
    with read_conn() as conn:
        rows = conn.execute("SELECT * FROM notes ORDER BY updated_at DESC, id DESC").fetchall()
    return [dict(r) for r in rows]


def get_note(note_id: int) -> dict | None:
    with read_conn() as conn:
        row = conn.execute("SELECT * FROM notes WHERE id=?", (note_id,)).fetchone()
    return dict(row) if row else None


def update_note(note_id: int, content: str) -> None:
    with _write_lock, connect() as conn:
        conn.execute(
            "UPDATE notes SET content=?, updated_at=? WHERE id=?",
            (content, _now(), note_id),
        )
        conn.commit()


def delete_note(note_id: int) -> None:
    with _write_lock, connect() as conn:
        conn.execute("DELETE FROM notes WHERE id=?", (note_id,))
        conn.commit()


# ---------------- 板块搜索要求（用户自定义） ----------------

def get_search_req(board_id: str) -> str:
    with read_conn() as conn:
        row = conn.execute("SELECT requirement FROM board_search_req WHERE board_id=?", (board_id,)).fetchone()
    return (row["requirement"] if row else "").strip()


def set_search_req(board_id: str, requirement: str) -> None:
    with _write_lock, connect() as conn:
        conn.execute(
            """INSERT INTO board_search_req(board_id, requirement, updated_at)
               VALUES (?,?,?)
               ON CONFLICT(board_id) DO UPDATE SET
                 requirement=excluded.requirement, updated_at=excluded.updated_at""",
            (board_id, requirement, _now()),
        )
        conn.commit()


# ---------------- 智能体军团与预算 ----------------

def _today_key() -> str:
    from zoneinfo import ZoneInfo
    return datetime.now(ZoneInfo(config.APP_TIMEZONE)).strftime("%Y-%m-%d")


def add_token_usage(n: int) -> int:
    """累加今日 token 用量，返回今日总量。"""
    day = _today_key()
    with _write_lock, connect() as conn:
        conn.execute(
            "INSERT INTO token_usage(day, tokens) VALUES (?, ?) "
            "ON CONFLICT(day) DO UPDATE SET tokens = tokens + excluded.tokens",
            (day, n),
        )
        conn.commit()
        row = conn.execute("SELECT tokens FROM token_usage WHERE day=?", (day,)).fetchone()
    return int(row["tokens"]) if row else 0


def tokens_used_today() -> int:
    day = _today_key()
    with read_conn() as conn:
        row = conn.execute("SELECT tokens FROM token_usage WHERE day=?", (day,)).fetchone()
    return int(row["tokens"]) if row else 0


def create_agent_run(board_id: str, task: str, mode: str) -> int:
    with _write_lock, connect() as conn:
        cur = conn.execute(
            "INSERT INTO agent_runs(board_id, task, mode, status, created_at) VALUES (?,?,?,?,?)",
            (board_id, task, mode, "running", _now()),
        )
        conn.commit()
        return cur.lastrowid


def finish_agent_run(run_id: int, status: str, tokens_used: int) -> None:
    with _write_lock, connect() as conn:
        conn.execute(
            "UPDATE agent_runs SET status=?, tokens_used=?, finished_at=? WHERE id=?",
            (status, tokens_used, _now(), run_id),
        )
        conn.commit()


def add_agent_artifact(run_id: int, agent: str, seq: int, input: str, output: str | None,
                       status: str, tokens: int = 0) -> int:
    with _write_lock, connect() as conn:
        cur = conn.execute(
            "INSERT INTO agent_artifacts(run_id, agent, seq, input, output, status, tokens, created_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (run_id, agent, seq, input, output, status, tokens, _now()),
        )
        conn.commit()
        return cur.lastrowid


def save_fact_check(board_id: str, digest_id: int | None, content: str) -> None:
    with _write_lock, connect() as conn:
        conn.execute(
            "INSERT INTO fact_checks(board_id, digest_id, content, created_at) VALUES (?,?,?,?) "
            "ON CONFLICT(board_id) DO UPDATE SET digest_id=excluded.digest_id, "
            "content=excluded.content, created_at=excluded.created_at",
            (board_id, digest_id, content, _now()),
        )
        conn.commit()


def latest_fact_check(board_id: str) -> dict | None:
    with read_conn() as conn:
        row = conn.execute("SELECT * FROM fact_checks WHERE board_id=?", (board_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    try:
        d["content"] = json.loads(d.get("content") or "{}")
    except (json.JSONDecodeError, TypeError):
        d["content"] = {}
    return d


# ---------------- 知识图谱（实体/关系，跨板块） ----------------

def upsert_entities(entities: list[dict]) -> int:
    """实体全局唯一（按 name 去重），返回 upsert 数量。"""
    n = 0
    with _write_lock, connect() as conn:
        for e in entities:
            name = (e.get("name") or "").strip()
            if not name:
                continue
            typ = (e.get("type") or "").strip() or None
            conn.execute(
                "INSERT INTO entities(name, type, updated_at) VALUES (?,?,?) "
                "ON CONFLICT(name) DO UPDATE SET type=excluded.type, updated_at=excluded.updated_at",
                (name, typ, _now()),
            )
            n += 1
        conn.commit()
    return n


def add_relations(relations: list[dict], evidence: str = "") -> int:
    """插入关系（完全相同的三元组去重），返回新增数量。"""
    n = 0
    with _write_lock, connect() as conn:
        for r in relations:
            head = (r.get("head") or "").strip()
            tail = (r.get("tail") or "").strip()
            rel = (r.get("relation") or "").strip()
            if not head or not tail or not rel:
                continue
            dup = conn.execute(
                "SELECT 1 FROM relations WHERE head=? AND relation=? AND tail=? LIMIT 1",
                (head, rel, tail),
            ).fetchone()
            if dup:
                continue
            conn.execute(
                "INSERT INTO relations(head, relation, tail, evidence, updated_at) VALUES (?,?,?,?,?)",
                (head, rel, tail, evidence, _now()),
            )
            n += 1
        conn.commit()
    return n


def list_entity_names() -> list[str]:
    with read_conn() as conn:
        rows = conn.execute("SELECT name FROM entities ORDER BY name").fetchall()
    return [r["name"] for r in rows]


def relations_for_entities(names: list[str]) -> list[dict]:
    """返回与给定实体（head 或 tail）相关的所有关系。"""
    names = list(dict.fromkeys(n for n in names if n))
    if not names:
        return []
    ph = ",".join("?" * len(names))
    with read_conn() as conn:
        rows = conn.execute(
            f"SELECT head, relation, tail, evidence FROM relations WHERE head IN ({ph}) OR tail IN ({ph})",
            (*names, *names),
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------- 长期记忆 ----------------

def save_memory(board_id: str, topic: str, content: str, tags: list[str] | None = None) -> int:
    with _write_lock, connect() as conn:
        cur = conn.execute(
            "INSERT INTO memories(board_id, topic, content, tags, created_at) VALUES (?,?,?,?,?)",
            (board_id, topic, content, json.dumps(tags or [], ensure_ascii=False), _now()),
        )
        conn.commit()
        return cur.lastrowid


def list_memories(board_id: str | None = None, limit: int = 200) -> list[dict]:
    with read_conn() as conn:
        if board_id:
            rows = conn.execute(
                "SELECT * FROM memories WHERE board_id=? ORDER BY id DESC LIMIT ?", (board_id, limit)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM memories ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


# ---------------- 学习记录（间隔重复，SM-2） ----------------

def log_learning(board_id: str, topic: str, review_at: str | None = None,
                 question: str = "", answer: str = "") -> int:
    """记录一次学习；review_at 默认次日（间隔重复起点）。"""
    from datetime import timedelta
    from zoneinfo import ZoneInfo
    if review_at is None:
        review_at = (datetime.now(ZoneInfo(config.APP_TIMEZONE)) + timedelta(days=1)).strftime("%Y-%m-%d")
    with _write_lock, connect() as conn:
        cur = conn.execute(
            """INSERT INTO learning_log(board_id, topic, learned_at, review_at, review_count, question, answer)
               VALUES (?,?,?,?,0,?,?)""",
            (board_id, topic, _now(), review_at, question, answer),
        )
        conn.commit()
        return cur.lastrowid


def review_learning(log_id: int, quality: int) -> dict:
    """按 SM-2 更新复习计划。返回更新后的记录。"""
    from .analysis.spaced import sm2_update
    from datetime import timedelta
    from zoneinfo import ZoneInfo
    with _write_lock, connect() as conn:
        row = conn.execute("SELECT * FROM learning_log WHERE id=?", (log_id,)).fetchone()
        if not row:
            return {}
        ef, nxt, reps = sm2_update(
            float(row["ef"] or 2.5), int(row["interval_days"] or 1),
            int(row["repetitions"] or 0), int(quality)
        )
        new_at = (datetime.now(ZoneInfo(config.APP_TIMEZONE)) + timedelta(days=nxt)).strftime("%Y-%m-%d")
        conn.execute(
            """UPDATE learning_log SET review_at=?, review_count=review_count+1,
               ef=?, interval_days=?, repetitions=? WHERE id=?""",
            (new_at, ef, nxt, reps, log_id),
        )
        conn.commit()
        out = conn.execute("SELECT * FROM learning_log WHERE id=?", (log_id,)).fetchone()
        return dict(out) if out else {}


def list_learning_log(limit: int = 100) -> list[dict]:
    with read_conn() as conn:
        rows = conn.execute("SELECT * FROM learning_log ORDER BY review_at ASC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def due_reviews() -> list[dict]:
    """返回 review_at <= 今天 的待复习记录（间隔重复提醒）。"""
    today = _today_key()
    with read_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM learning_log WHERE review_at <= ? ORDER BY review_at ASC", (today,)
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------- LLM 响应缓存 ----------------

def get_llm_cache(cache_key: str, max_age_hours: int = 24) -> str | None:
    with read_conn() as conn:
        row = conn.execute(
            "SELECT response FROM llm_cache WHERE cache_key=? AND created_at >= datetime('now', ?)",
            (cache_key, f"-{max_age_hours} hours"),
        ).fetchone()
    return row["response"] if row else None


def set_llm_cache(cache_key: str, response: str) -> None:
    with _write_lock, connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO llm_cache(cache_key, response, created_at) VALUES (?,?,?)",
            (cache_key, response, _now()),
        )
        conn.commit()


# ---------------- 主题订阅 ----------------

def add_subscription(topic: str) -> int:
    with _write_lock, connect() as conn:
        cur = conn.execute(
            "INSERT INTO subscriptions(topic, last_checked, created_at) VALUES (?,?,?) "
            "ON CONFLICT(topic) DO UPDATE SET topic=excluded.topic",
            (topic, _now(), _now()),
        )
        conn.commit()
        row = conn.execute("SELECT id FROM subscriptions WHERE topic=?", (topic,)).fetchone()
        return row["id"] if row else 0


def list_subscriptions() -> list[dict]:
    with read_conn() as conn:
        rows = conn.execute("SELECT * FROM subscriptions ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def touch_subscription(sub_id: int) -> None:
    with _write_lock, connect() as conn:
        conn.execute("UPDATE subscriptions SET last_checked=? WHERE id=?", (_now(), sub_id))
        conn.commit()


def remove_subscription(sub_id: int) -> None:
    with _write_lock, connect() as conn:
        conn.execute("DELETE FROM subscriptions WHERE id=?", (sub_id,))
        conn.commit()


# ---------------- 信源健康 ----------------

def record_source_status(source_id: str, ok: bool, error: str = "") -> None:
    with _write_lock, connect() as conn:
        row = conn.execute("SELECT * FROM source_status WHERE source_id=?", (source_id,)).fetchone()
        if ok:
            conn.execute(
                """INSERT INTO source_status(source_id, last_ok, last_error, fail_count) VALUES (?,?,NULL,0)
                   ON CONFLICT(source_id) DO UPDATE SET last_ok=excluded.last_ok, last_error=NULL, fail_count=0""",
                (source_id, _now()),
            )
        else:
            fc = (row["fail_count"] if row else 0) + 1
            conn.execute(
                """INSERT INTO source_status(source_id, last_ok, last_error, fail_count) VALUES (?,?,?,?)
                   ON CONFLICT(source_id) DO UPDATE SET last_error=excluded.last_error, fail_count=excluded.fail_count""",
                (source_id, (row["last_ok"] if row else None), (error or "")[:200], fc),
            )
        conn.commit()


def list_source_status() -> list[dict]:
    with read_conn() as conn:
        rows = conn.execute("SELECT * FROM source_status ORDER BY fail_count DESC, source_id").fetchall()
    return [dict(r) for r in rows]


# ---------------- 统计 ----------------

def board_trend(board_id: str, days: int = 30) -> list[dict]:
    """板块热度时间趋势：每日文章数 + 总热度（确定性统计，零 token）。"""
    with read_conn() as conn:
        rows = conn.execute(
            """SELECT substr(published_at, 1, 10) AS day, COUNT(*) AS cnt, COALESCE(SUM(heat), 0) AS heat
               FROM articles
               WHERE board_id=? AND published_at IS NOT NULL
                 AND substr(published_at, 1, 10) >= date('now', ?)
               GROUP BY substr(published_at, 1, 10) ORDER BY day ASC""",
            (board_id, f"-{days} days"),
        ).fetchall()
    return [dict(r) for r in rows]


def board_stats() -> dict[str, dict]:
    with read_conn() as conn:
        rows = conn.execute(
            """SELECT board_id,
                      count(*) AS articles,
                      max(published_at) AS latest
               FROM articles GROUP BY board_id"""
        ).fetchall()
        dig = conn.execute("SELECT board_id, count(*) AS digests FROM digests GROUP BY board_id").fetchall()
    stats = {r["board_id"]: {"articles": r["articles"], "latest": r["latest"], "digests": 0} for r in rows}
    for r in dig:
        stats.setdefault(r["board_id"], {"articles": 0, "latest": None, "digests": 0})["digests"] = r["digests"]
    return stats
