# ONEPIECE 智能体军团 · 使用手册

> 项目定位：从「信息聚合」升级为「多智能体分析军团」，支持麦肯锡式结构化分析、深度研究、事实核查、知识图谱关联、确定性计算与长期记忆。

## 1. 快速开始

```bash
# 双击 start.bat（Windows），或在项目根目录：
python -m uvicorn backend.main:app --host 127.0.0.1 --port 18760
```
浏览器打开 http://127.0.0.1:18760

## 2. 三种运行模式

| 模式 | 入口 | 说明 |
|---|---|---|
| 资讯刷新 | 板块页点「刷新本板块资讯」 | 抓取 → 摘要 → 简报 → 事实核查 → 小白解读 → 图谱抽取 |
| 深度研究 | 对话栏开「深度研究」 | Planner 拆子任务 → 并行研究 → 综合成文（带引用） |
| 结构化分析 | 对话栏开「结构化分析」 | 问题树(MECE) → 分支研究 → 多视角 → 假设检验 → 咨询报告 |

## 3. 12 个智能体角色

Planner(规划) · Researcher(研究) · FactChecker(事实核查) · Structure(问题树) · Hypothesis(假设检验) · Domain(行业研究) · Quant(确定性建模) · Graph(知识图谱) · Editor(主编) · Visualizer(图表) · Critic(批判改稿) · Memory(长期记忆)。

**混合路由**：推理/生成类（Planner/Structure/Domain/Editor/Reviser）用 `deepseek-v4-pro`；其余用 `deepseek-flash`。

## 4. API 接口（curl 示例）

### 深度研究
```bash
curl -N -X POST http://127.0.0.1:18760/api/tech/deep-research \
  -H 'Content-Type: application/json' \
  -d '{"question":"本季度 AI 芯片行业最重要的进展是什么？"}'
```

### 结构化分析
```bash
curl -N -X POST http://127.0.0.1:18760/api/economy/deep-analysis \
  -H 'Content-Type: application/json' \
  -d '{"question":"美联储降息对新兴市场的影响？"}'
```

### 知识图谱查询（跨板块实体关系）
```bash
# 查询某实体的邻居与关系
curl 'http://127.0.0.1:18760/api/tech/graph?entity=OpenAI&hops=1'
# 列出所有实体
curl 'http://127.0.0.1:18760/api/tech/graph'
```

### 确定性计算（LLM 只给公式，引擎算结果）
```bash
curl -X POST http://127.0.0.1:18760/api/finance/calc \
  -H 'Content-Type: application/json' \
  -d '{"task":"某市场 2026 年规模：用户 8000 万、客单价 120 元、渗透率 35%","data":""}'
```

### 图表（Markdown 表格 + Mermaid）
```bash
curl -X POST http://127.0.0.1:18760/api/finance/chart \
  -H 'Content-Type: application/json' \
  -d '{"data":"季度营收：Q1=100, Q2=120, Q3=140, Q4=160（亿元）"}'
```

### 简报（含事实核查）
```bash
curl http://127.0.0.1:18760/api/tech/digest
```

## 5. 配置项（.env）

| 变量 | 默认 | 说明 |
|---|---|---|
| `DEEPSEEK_API_KEY` | 必填 | DeepSeek Key |
| `DEEPSEEK_MODEL` | deepseek-flash | 高频低值角色 |
| `DEEPSEEK_REASONER_MODEL` | deepseek-v4-pro | 推理/生成角色 |
| `DAILY_TOKEN_BUDGET` | 0 | 每日 token 硬预算（0=不限） |
| `AUTO_FETCH_ENABLED` / `AUTO_AI_PROCESS` | false | 定时抓取 / 自动 AI |
| `FACT_CHECK_ENABLED` | true | 简报事实核查 |
| `GRAPH_ENABLED` | true | 知识图谱抽取 |
| `CRITIC_ENABLED` | true | 批判改稿一轮 |
| `MEMORY_ENABLED` | true | 长期记忆 |

## 6. 数据与审计

SQLite 新增表：`agent_runs`（运行记录）、`agent_artifacts`（每角色输入/输出）、`token_usage`（每日用量）、`fact_checks`（核查结果）、`entities`/`relations`（知识图谱）、`memories`（长期记忆）。

## 7. 测试

```bash
python -m unittest discover -s tests -v
```

## 8. 成本参考

深度研究一次约 ¥0.07、刷新一个板块约 ¥0.09（deepseek-flash 档）；推理角色走 pro 后约 3.5–4×。中度使用约 ¥35–50/月，用 `DAILY_TOKEN_BUDGET` 兜底。
