# ONEPIECE 🧭

> 一个自托管的多板块 **AI 信息聚合与个人助理中心**：自动抓取权威信源，用大模型做摘要、打分、简报、小白解读与学科梳理，让优质信息自己「找上门」。每个板块配有独立隔离的 AI 对话，支持联网搜索与来源可信度评分。

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Vue 3](https://img.shields.io/badge/Vue-3-4FC08D?logo=vue.js&logoColor=white)](https://vuejs.org/)
[![DeepSeek](https://img.shields.io/badge/LLM-DeepSeek-4D6BFE)](https://platform.deepseek.com/)

**它是什么**：把「刷不完的信息流」变成「一份自动整理好的每日简报 + 一个能提问的 AI 助理」。程序在后台抓取 23 个板块的权威信源，先本地去重、粗筛，再交给大模型摘要和打分，最终生成简报、小白解读与学科知识脉络。你只负责点一下「刷新」，其余交给它。

## 板块
政治 · 经济 · 金融投资 · 领先指标 · 民生 · 生态 · 能源与材料 · 科技 · 信息检索技术 · 具身智能 · 脑科学 · 生物医药与长寿 · 心理学 · 脑机接口 · 哲学 · 文化 · 综合艺术（音乐/电影/动画/动漫/摄影）· GitHub 高使用量工具 · 数学重点突破 · 顶级 AI 动态 · 计算机 · 语言翻译（自然/数学/计算机语言）· 人物传记

## 功能特性
- **权威可靠**：只聚合通讯社/官方机构/顶级期刊/官方博客；AI 仅依据已抓取材料作答，每条结论标注来源，材料不足时明确说明，不编造。
- **🫶 小白解读**：每个板块把简报的「重点分析」翻译成常人能懂的例子，按「先说人话 → 打个比方 → 跟你有什么关系」结构呈现；简报更新会提示解读过期。
- **🎓 学科学习**：从资讯里涉及的学科专有名词出发，生成通俗解释与「由点到面」的学习路径。
- **💬 板块隔离 AI 对话**：每个板块独立会话，回答只依据本板块材料并标注来源；支持联网搜索补充最新信息。
- **🛡 来源可信度评分**：按「信源类型（同行评审 / 官方机构 / 通讯社 / 主流媒体 / 学术机构 / 预印本 / 官方信源 / 新闻稿 / 平台）+ 时效 + 可访问性」做确定性评分（零 token），简报附置信度；预印本、官方/企业博客、新闻稿会明确标注类型并提示谨慎采信。
- **📊 AI 排行**：「顶级 AI 动态」板块内置按使用场景划分的主流大模型排行（含国内 AI），点「更新排行」可结合最新资讯重新评估。
- **🌳 世界树首页**：把全部板块组织成一棵「从自然起源到科技智能」的动态世界树。
- **📝 全局笔记本**：浏览任意板块时随手记笔记，自动保存，可与资讯分栏对照。
- **👤 人物传记**：按「时代 × 身份」分类的影响世界的历史人物与当代名人。
- **⚙️ 自定义搜索要求**：每个板块可自主修改搜索要求，AI 据此判断相关性并本地粗筛（省 token）。
- **两级去重**：SimHash 指纹 + 标题相似度，零本地模型，内存友好（适配 16GB 机器）。
- **中文检索**：SQLite FTS5 trigram 分词，解决中文子串搜索。
- **自动定时**：APScheduler 按板块频率后台抓取，凌晨清理旧数据。
- **流式对话**：DeepSeek SSE 逐字输出。

## 复用的 GitHub 开源项目做法
| 项目 | 复用点 |
|------|--------|
| `frankzch/ai-news-brief` | 两级去重思路、LLM 四合一评分、按板块分类提示词、DeepSeek 默认、GitHub 抓取 |
| `adbar/trafilatura` | 网页正文提取（Apache-2.0） |
| `fxsjy/jieba` | 中文分词：搜索要求关键词提取、对话选材分词（MIT） |
| `dorianbrown/rank_bm25` | BM25 相关度排序，对话时按问题选最相关材料 |
| `maxbachmann/RapidFuzz` | C++ 极速模糊匹配，AI 打分前本地粗筛明显无关文章（省 token） |
| `deedy5/duckduckgo_search` | 联网搜索（ddgs），不可达时回退 Bing RSS |
| SQLite WAL + FTS5 trigram | 并发读写与中文全文检索 |

> 语义去重所需的本地向量模型会占用本机紧张的内存，因此改用字符级 SimHash + 标题相似度，功能等价但更省资源。

## 技术栈
- **后端**：FastAPI + Uvicorn（异步），APScheduler 定时任务
- **前端**：Vue 3（CDN 单页应用）+ Lucide 图标
- **数据**：SQLite（WAL 模式 + FTS5 trigram 中文检索）
- **大模型**：DeepSeek Chat Completions API（OpenAI 兼容，SSE 流式）
- **检索/去重**：BM25 + jieba 分词、SimHash、RapidFuzz 模糊匹配
- **联网搜索**：DuckDuckGo（ddgs）+ trafilatura 正文提取，Bing RSS 回退

## 快速开始

### 1. 配置
```bash
cd info-hub
cp .env.example .env      # Windows 用 copy .env.example .env
```
编辑 `.env`，填入 `DEEPSEEK_API_KEY`（必填，https://platform.deepseek.com 申请）。
可选：填 `GITHUB_TOKEN` 提升 GitHub API 限额。

### 2. 安装依赖
```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux / macOS:
source .venv/bin/activate

pip install -r requirements.txt
```

### 3. 启动
```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 18760
```
浏览器打开 http://127.0.0.1:18760

### 4. 使用
1. 左侧选板块 → 点「刷新本板块资讯」抓取并生成简报（首次约 1-2 分钟）。
2. 切到「AI 对话」→ 新建对话 → 针对该板块提问，回答仅依据本板块材料并标注来源。

## 费用与定时（默认不用不花钱）
- **默认状态**：`AUTO_FETCH_ENABLED=false`、`AUTO_AI_PROCESS=false`。程序运行时**不会**定时联网、不会调用 DeepSeek，你不用它时**零开支**。
- **只有你主动点**「刷新本板块资讯」「生成/重新解读」或发 AI 对话时，才会调用 DeepSeek、产生 token 费用。
- 想自动更新资讯但**不花钱**：设 `AUTO_FETCH_ENABLED=true`、`AUTO_AI_PROCESS=false`，定时只抓取入库，不调 AI。
- 想全自动（抓取+自动出简报，会产生费用）：两项都设为 `true`。
- 左侧状态栏会实时显示当前是否开启定时抓取与自动 AI，避免误判。

## 目录结构
```
info-hub/
├─ backend/
│  ├─ config.py          板块/信源/模型配置
│  ├─ db.py              SQLite 数据层（WAL+FTS5，board_id 隔离）
│  ├─ dedup.py           SimHash + 标题相似度去重
│  ├─ ai_ranking.py      AI 场景排行数据（按使用场景，标注来源与日期）
│  ├─ summarizer.py      DeepSeek 摘要/简报/流式对话
│  ├─ scheduler.py       APScheduler 定时任务
│  ├─ main.py            FastAPI 路由
│  └─ fetchers/          RSS/GitHub/API 抓取器
├─ frontend/             Vue3 单页应用
├─ data/hub.db           运行时数据库
├─ requirements.txt
├─ .env.example
└─ README.md
```

## 主要 API
- `GET /api/boards` 板块列表与统计
- `GET /api/{board}/articles` 资讯列表（支持关键词/重要性过滤）
- `GET /api/{board}/digest` 最新简报
- `GET /api/{board}/plain-explain` 获取小白解读（含 stale 过期标记）
- `POST /api/{board}/plain-explain` 基于最新简报（重新）生成小白解读
- `GET /api/{board}/ai-ranking` 按使用场景划分的 AI 排行（仅 `ai` 板块启用）
- `POST /api/{board}/ai-ranking` 结合最新资讯用 DeepSeek 更新排行（手动触发，按次消耗 token）
- `POST /api/{board}/refresh` 刷新单板块
- `POST /api/refresh-all` 刷新全部
- `GET/POST /api/{board}/sessions` 会话管理（隔离）
- `POST /api/{board}/sessions/{id}/chat` SSE 流式对话

## 说明
- 政治板块仅做客观事实摘要，不做立场分析；AI 提示词已内置该约束。
- 数据抓取遵守各信源 robots 与使用条款；AI 生成内容仅供参考，请核对原文链接。
- 未配置 API Key 时仍可抓取资讯，但摘要与对话会提示配置密钥。

## License
本项目采用 [MIT License](./LICENSE) 开源。
