# ONEPIECE 智能体军团 · 设计文档（定稿 v1）

> 目标：把现有「单 Agent 大 prompt」升级为「多智能体军团」，实现麦肯锡式**结构化、可溯源、可执行**的分析能力。
> 三条铁律：① 轻量自研骨架，只引入 LightRAG 一个第三方库；② 默认不花钱（按需触发 + 硬预算）；③ 逐句引用、无依据弃权、数字确定性计算。

---

## 1. 总体架构

```
                        ┌─────────────────────────────┐
                        │         Orchestrator        │
                        │   (DAG / 状态机 + Budget)    │
                        └──────────────┬──────────────┘
        ┌───────────────┬──────────────┼──────────────┬───────────────┐
        ▼               ▼              ▼              ▼               ▼
   Planner 指挥官   Researcher 采集   Structure 分析师  FactChecker 核查  ... (12 角色)
        └───────────────┴──────────────┴──────────────┴───────────────┘
                        │  中间产物 JSON 逐级传递
                        ▼
        ┌─────────────────────────────────────────────┐
        │   共享状态：SQLite(agent_runs / artifacts)   │
        │   知识关联：LightRAG(本地 NetworkX+NanoVDB)   │
        │   工具层：retrieval / websearch / 计算 / 图谱 │
        └─────────────────────────────────────────────┘
```

- **每个 Agent = system prompt + 输入 JSON + 输出 JSON schema + 可选工具**，无状态、可独立测试。
- **Orchestrator** 负责：按 SOP 串联/并联 Agent、传递产物、记账、限循环、SSE 上报。
- **三种运行模式**：
  1. **Pipeline 流水线**（刷新/简报）：`Researcher → FactChecker → Editor → Explainer → Pedagogue`。
  2. **Router 路由**（对话）：先分类意图，派给单个或少数 Agent。
  3. **Plan-Execute-Synthesize**（深度研究）：`Planner 拆子任务 → 并行 Executor → Editor 综合`。

---

## 2. 军团角色总览

| # | 角色 | 关键职责 | 模型 | 输出 |
|---|---|---|---|---|
| 1 | Planner 指挥官 | 拆问题为子任务、定方法、分配 | deepseek-reasoner | 任务图 |
| 2 | Researcher 采集官 | 多源检索、抓正文、去重 | deepseek-flash | 材料清单 |
| 3 | FactChecker 核查官 | 逐句找依据、无依据弃权 | deepseek-flash | 核查批注 |
| 4 | Structure 分析师 | 问题树 / MECE / 假设树 | deepseek-reasoner | 分析框架 |
| 5 | Hypothesis 检验官 | 假设→证据→证实/证伪 | deepseek-flash | 检验结论 |
| 6 | Domain 行业研究员 | 多视角、专家式追问深挖 | deepseek-reasoner | 分视角笔记 |
| 7 | Quant 建模官 | 测算/财务/宏观（**确定性计算**） | deepseek-flash + 代码工具 | 测算表 |
| 8 | Graph 关联官 | 实体/关系抽取、跨源串联 | LightRAG(本地) | 关系图谱 |
| 9 | Editor 主编 | 结论先行、以上统下、成文 | deepseek-reasoner | 报告正文 |
| 10 | Visualizer 图表官 | 生成图表/表格/PPT | deepseek-flash + 图表工具 | 图表 |
| 11 | Critic 批判官 | 挑错、逼改稿（限 2 轮） | deepseek-flash | 修改意见 |
| 12 | Memory 记忆官 | 主题跟踪、偏好、复用结论 | 向量检索(本地) | 记忆命中 |

> 模型策略：reasoner 只用于「生成类/综合类」；tools、JSON、流式一律用 flash。DeepSeek 的 `reasoner` 对 tools/JSON 支持有限。

---

## 3. 各角色详规（prompt + SOP + I/O）

> 下列 prompt 为 v1 初稿，落地时按真实效果迭代。所有 Agent 共享一条**全局约束**：只依据给定材料作答，不编造；每条结论标注来源；材料不足明确写「材料不足」；政治类只做事实陈述。

### 3.1 Planner 指挥官
- **输入**：`{question, board_id, available_agents, budget_remaining}`
- **输出 JSON**：
```json
{"subtasks":[{"id":"t1","question":"...","agents":["researcher","factchecker"],"depends_on":[]}],
 "method":"issue_tree|comparison|causal|ranking",
 "final_synthesis":"editor"}
```
- **SOP**：① 判断问题类型；② 拆成 2–4 个互斥且穷尽（MECE）的子问题；③ 标注依赖与并行；④ 估算 token 预算。
- **System Prompt**：`你是研究指挥官。把复杂问题拆成互斥且穷尽的子问题（MECE），为每个子问题指定执行智能体并标注依赖。输出 JSON，不要多余文字。`

### 3.2 Researcher 采集官
- **输入**：`{query, board_id, sources?, max_results}`
- **输出 JSON**：`{"materials":[{"id":"m1","title":"...","url":"...","snippet":"...","published_at":"..."}]}`
- **工具**：`web_search`、`fetch_text`、`retrieve_board`（BM25）、`graph_query`（LightRAG）
- **SOP**：① 中文问题先译英文再搜（已有）；② 并行多后端检索；③ 抓正文补全；④ 去重入库。
- **System Prompt**：`你是采集官。围绕给定问题检索网页与本板块材料，返回去重后的材料清单，每项含标题、链接、摘要、时间。只返回真实抓到的内容。`

### 3.3 FactChecker 核查官（关键新增）
- **输入**：`{claims:[{id:"c1","text":"...","refs":["m1"]}], materials:[...]}`
- **输出 JSON**：
```json
{"checks":[{"claim_id":"c1","verdict":"supported|partial|unsupported|conflict",
            "evidence":"...","ref":"m1","note":"..."}]}
```
- **SOP**：① 逐条声明找材料依据；② 多源冲突单独标 `conflict`；③ 无依据标 `unsupported`，**禁止脑补**；④ 数字类声明交给 Quant 复核。
- **System Prompt**：`你是严格的事实核查员。对每条声明，只能在给定材料中找依据：找到→supported；部分→partial；找不到→unsupported；多源矛盾→conflict。宁可标 unsupported，绝不编造证据。输出 JSON。`

### 3.4 Structure 分析师
- **输入**：`{question, materials_summary}`
- **输出 JSON**：`{"issue_tree":[...], "hypotheses":["..."], "mice_validated":true}`
- **SOP**：① 用问题树把主题拆到 2–3 层；② 每层做 MECE 校验；③ 产出 2–4 个可检验假设。
- **System Prompt**：`你是结构化分析师。用问题树把主题分解（每层 MECE），并提出 2–4 个可检验假设。这是咨询式分析的骨架，结论先行、以上统下。输出 JSON。`

### 3.5 Hypothesis 检验官
- **输入**：`{hypotheses:[...], materials:[...]}`
- **输出 JSON**：`{"tests":[{"hypothesis":"...","verdict":"supported|rejected|insufficient","evidence":"...","confidence":0.8}]}`
- **SOP**：① 对每个假设找支持/反对证据；② 证据不足标 `insufficient`；③ 给置信度（0–1），并说明依据。
- **System Prompt**：`你是假设检验官。对每个假设，用材料检验是支持、推翻还是证据不足，给出置信度与依据。不编造证据。输出 JSON。`

### 3.6 Domain 行业研究员
- **输入**：`{topic, perspectives:["技术","商业","监管","风险"]}`
- **输出 JSON**：`{"notes":[{"perspective":"技术","key_points":[...],"open_questions":[...]}]}`
- **SOP**：① 从多个视角分别深挖；② 模拟「写手↔专家」追问，直到无新信息；③ 记录每个视角的未决问题。
- **System Prompt**：`你是行业研究员。从多个视角（技术/商业/监管/风险等）深挖主题，每个视角列关键点与未决问题；像专家一样追问「还有什么是常见认知忽略的」。输出 JSON。`

### 3.7 Quant 建模官（确定性计算）
- **输入**：`{task:"market_size|dcf|ratio|macro", data:[...]}`
- **输出 JSON**：`{"formula":"...", "inputs":{...}, "result":123.4, "unit":"亿元", "assumptions":[...]}`
- **工具**：`run_python`（沙箱执行，pandas/numpy）
- **SOP**：① LLM 只「选方法 + 给公式 + 列假设」；② **所有算术交给 `run_python` 工具执行**；③ 结果必须带单位与假设；④ 数据不足标 `insufficient`，**禁止 LLM 心算/编数**。
- **System Prompt**：`你是量化建模官。你可以选择方法、写公式、列出假设，但所有数值计算必须调用 run_python 工具完成，绝不自己心算或凭空给数字。输出 JSON。`

### 3.8 Graph 关联官（LightRAG 本地）
- **输入**：`{documents:[...]}`（持久化到 LightRAG 本地存储）
- **输出**：`{entities:[...], relations:[...], communities:[...]}`
- **SOP**：① 增量抽取实体/关系；② 支持 `graph_query` 做多跳关联；③ 不联网、不调 LLM（抽取用 DeepSeek，检索本地）。
- **说明**：此角色由 LightRAG 承担，不写 prompt，只写集成适配层。

### 3.9 Editor 主编
- **输入**：`{framework, facts:[{text,ref}], checks, quant, notes}`
- **输出**：Markdown 报告（结论先行 → 要点 → 数据 → 风险 → 执行建议 → 参考来源）
- **SOP**：① 结论先行（金字塔原理）；② 只引用已通过核查的事实；③ 每条关键结论带 `[序号]`；④ 明确区分「事实/判断/建议」；⑤ 结尾给可执行建议 + 风险。
- **System Prompt**：`你是主编。用金字塔原理写报告：第一句给结论，再用要点支撑。只能引用给定且已核查的事实，标注来源序号；判断和建议要明确标注，不得冒充事实。`

### 3.10 Visualizer 图表官
- **输入**：`{data:[...], type:"table|bar|line|mermaid"}`
- **输出**：`{"chart_type":"...", "spec":"...", "caption":"..."}`
- **SOP**：① 按数据选图表类型；② 生成图表规格（Mermaid / 表格 / 前端图表 JSON）；③ 附标题与数据来源。
- **System Prompt**：`你是图表官。根据数据选择合适图表类型并生成规格（Mermaid 或结构化 JSON），每张图配标题与来源。不编造数据。`

### 3.11 Critic 批判官
- **输入**：`{draft, original_question}`
- **输出 JSON**：`{"problems":[{"location":"...","severity":"high|low","suggestion":"..."}],"score":7}`
- **SOP**：① 挑逻辑漏洞、未支撑结论、数据错误；② 只提可执行修改意见；③ 不重写全文。
- **System Prompt**：`你是批判官。找报告的漏洞：未支撑的结论、逻辑跳跃、数据错误、遗漏关键风险。每条问题给出位置与可执行修改建议。输出 JSON。`

### 3.12 Memory 记忆官
- **输入**：`{user_id, question, context}`
- **输出 JSON**：`{"relevant_memories":[{"topic":"...","summary":"...","ts":"..."}]}`
- **SOP**：① 本地向量检索历史结论/偏好；② 命中则注入 Editor 上下文；③ 会话后异步沉淀主题摘要。
- **说明**：本地轻量向量库实现，不联网、不调额外模型（可选 Ollama embedding 或 API embedding）。

---

## 4. 数据模型

### 4.1 SQLite 新增表
```sql
-- 一次「军团运行」：对应一次刷新/深度研究/对话
CREATE TABLE agent_runs (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  board_id   TEXT NOT NULL,
  task       TEXT NOT NULL,           -- refresh | deep_research | chat
  mode       TEXT NOT NULL,           -- pipeline | router | plan_execute
  status     TEXT NOT NULL,           -- running | done | failed | cancelled
  tokens_used INTEGER DEFAULT 0,
  created_at TEXT NOT NULL,
  finished_at TEXT
);

-- 每个 Agent 的中间产物（可审计、可回放）
CREATE TABLE agent_artifacts (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id     INTEGER NOT NULL REFERENCES agent_runs(id),
  agent      TEXT NOT NULL,           -- planner/researcher/factchecker/...
  seq        INTEGER NOT NULL,        -- 执行顺序
  input      TEXT NOT NULL,           -- JSON
  output     TEXT,                    -- JSON（失败为 NULL）
  status     TEXT NOT NULL,           -- running | ok | error
  tokens     INTEGER DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE INDEX idx_artifacts_run ON agent_artifacts(run_id, seq);
```

### 4.2 关键中间产物（统一信封）
所有 Agent 输出包一层信封，便于编排器校验：
```json
{
  "agent": "factchecker",
  "ok": true,
  "payload": { "...各角色自己的 JSON..." },
  "tokens": 1234,
  "elapsed_ms": 820
}
```

---

## 5. SSE 协议（`POST /api/{board}/deep-research`）

客户端以 `text/event-stream` 订阅；每个事件一行 `data: {json}`，结尾 `data: [DONE]`。

| event | payload | 含义 |
|---|---|---|
| `run.start` | `{run_id, mode, board_id}` | 运行开始 |
| `agent.start` | `{run_id, agent, seq}` | 某 Agent 开始 |
| `agent.delta` | `{run_id, agent, text}` | 流式正文增量（Editor 等） |
| `agent.result` | `{run_id, agent, ok, payload}` | 某 Agent 产出（含核查批注） |
| `agent.error` | `{run_id, agent, message}` | 某 Agent 失败（可降级） |
| `budget.warn` | `{run_id, used, limit}` | 逼近预算 |
| `run.complete` | `{run_id, status, report, artifacts}` | 结束，附最终报告 |

前端据此渲染「进度条 + 各 Agent 状态 + 核查批注 + 最终报告」。

---

## 6. 成本与安全

1. **硬预算**：复用 `.env` 的 `DAILY_TOKEN_BUDGET`，每次调用记账；超限即停并提示，前端显示当日用量。
2. **分层模型**：Router/核查/图表用 flash；结构/综合/主编用 reasoner；能用本地规则就不用 LLM。
3. **循环上限**：Critic-Refine ≤ 2 轮；Planner 子任务 ≤ 4；单 Agent 重试 ≤ 1 次。
4. **确定性计算**：Quant 的一切算术走 `run_python`，LLM 输出若含未经工具计算的结果，FactChecker 拦截。
5. **板块隔离**：所有工具调用带 `board_id`，Agent 只能读本板块材料。
6. **可回放**：`agent_runs` + `agent_artifacts` 完整记录输入/输出，可审计、可复现、可回溯。

---

## 7. 与现有代码的映射

| 现有（backend/） | 升级后 |
|---|---|
| `summarizer._chat` | 抽成 `agents/core.LLMClient`（统一记账/JSON/流式/工具） |
| `summarizer.score_article` | `Router(相关性门控) + Analyst(摘要打分)` |
| `summarizer.generate_digest` | `Editor 主编`（消费 FactChecker 批注） |
| `summarizer.generate_plain_explain` | `Explainer 小白解读` |
| `summarizer.generate_knowledge_points` | `Pedagogue 学科知识` |
| `summarizer.generate_ai_ranking` | `Ranker 排行` |
| `summarizer.stream_chat` | `Router + Memory + （可选）Plan-Execute-Synthesize` |
| `retrieval.py` / `websearch.py` | 变为 Agent 工具 `tools.py` |
| 无 | 新增 `agents/` 包、`rag/`(LightRAG)、`agent_runs/artifacts` 表 |

---

## 8. 实施顺序（S1–S6）

| 阶段 | 交付 | 依赖 |
|---|---|---|
| S1 | `agents/core`(LLMClient/Agent/Orchestrator/Budget) + FactChecker + `agent_runs/artifacts` 表 + 硬预算 | 无 |
| S2 | 深度研究：Plan-Execute-Synthesize + SSE 协议 + 「深度研究」前端 | S1 |
| S3 | Structure/Hypothesis/Domain 三角色 + 报告模板库（问题树/MECE/假设树） | S1 |
| S4 | 集成 LightRAG → Graph 关联官 + 跨板块实体关系 | S1 |
| S5 | Quant(确定性计算) + Visualizer 图表 + 财务/宏观数据源 | S1 |
| S6 | Memory 记忆官 + Critic 循环 + 个性化 | S1 |

---

## 9. 待确认项（请你在动工前拍板）

1. **S1 是否先做「深度研究」还是先做「刷新流水线增强」**？（我建议先刷新流水线增强，风险最低）
2. **Quant 的 Python 沙箱**：本机直接 `subprocess` 还是隔离容器？（16GB 本机建议 subprocess + 超时 + 白名单模块）
3. **Memory 的 embedding**：用 DeepSeek 无 embedding 接口，是接第三方 embedding API、还是本地 Ollama、还是暂缓到 S6？
4. **LightRAG 存储**：本地文件（默认，最简单）还是后续换 Neo4j？（建议先本地）
5. **报告输出格式**：Markdown / HTML / Word / PPT，先支持哪种？

---

*本文件为 v1 定稿，确认后按 S1–S6 统一动工；后续每次落地一个阶段，回填本文件的实施记录。*
