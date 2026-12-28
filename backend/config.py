"""全局配置：板块定义、信源清单、DeepSeek 参数、路径。

信源以「权威、可核验」为筛选原则：优先通讯社、官方机构、顶级期刊与官方博客。
每条信源标注 type：
  - rss    : 标准 RSS/Atom，用 feedparser 解析
  - github : GitHub 官方 API（高星工具榜 / Trending 搜索）
  - api    : 需要特殊解析的 JSON API（如 HuggingFace Daily Papers）
所有信源只做客观事实抓取与摘要，不做立场性解读。
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# ---------- 路径 ----------
BASE_DIR = Path(__file__).resolve().parent.parent          # info-hub/
DATA_DIR = BASE_DIR / "data"
FRONTEND_DIR = BASE_DIR / "frontend"
DB_PATH = DATA_DIR / "hub.db"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# ---------- 环境变量 ----------
load_dotenv(BASE_DIR / ".env")

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "").strip()
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").strip()
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat").strip()
DEEPSEEK_REASONER_MODEL = os.getenv("DEEPSEEK_REASONER_MODEL", "deepseek-reasoner").strip()
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
FRED_API_KEY = os.getenv("FRED_API_KEY", "").strip()
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "").strip()
PORT = int(os.getenv("PORT", "18760"))

# 每日 token 硬预算（0=不限制）；超限后所有 LLM 调用停止，避免误烧钱
DAILY_TOKEN_BUDGET = int(os.getenv("DAILY_TOKEN_BUDGET", "0") or "0")
# 本地时区（用于「今日用量」按天结算）
APP_TIMEZONE = os.getenv("APP_TIMEZONE", "Asia/Shanghai").strip()

# ---------- 自动控制（成本相关） ----------
def _env_bool(name: str, default: bool = False) -> bool:
    v = os.getenv(name, "").strip().lower()
    if v == "":
        return default
    return v in ("1", "true", "yes", "on")

# 是否启用定时自动抓取。默认关闭：不打开软件时不联网、不产生任何开支。
AUTO_FETCH_ENABLED = _env_bool("AUTO_FETCH_ENABLED", False)
# 定时抓取到新文章后，是否自动调用 DeepSeek 做摘要/简报/小白解读（消耗 token）。
# 默认关闭：即使开启自动抓取，也只抓取入库不调 AI，零 token 开支。
AUTO_AI_PROCESS = _env_bool("AUTO_AI_PROCESS", False)
# 生成简报后是否对「核心要点」做事实核查（额外一次 LLM 调用；关闭可省 token）
FACT_CHECK_ENABLED = _env_bool("FACT_CHECK_ENABLED", True)
# 知识图谱：从文章摘要抽取实体/关系（Graph 关联官，零额外依赖、仅 LLM 抽取）
GRAPH_ENABLED = _env_bool("GRAPH_ENABLED", True)
# 深度分析后是否用批判官改稿一轮（额外一次 flash + 一次 pro，可关闭省 token）
CRITIC_ENABLED = _env_bool("CRITIC_ENABLED", True)
# 是否把深度研究/分析结论沉淀为长期记忆（额外一次 flash 压缩）
MEMORY_ENABLED = _env_bool("MEMORY_ENABLED", True)
# 联网搜索是否启用 ddgs（DuckDuckGo 等）；部分网络下会全引擎超时，默认只用 Bing RSS 回退
WEBSEARCH_DDGS_ENABLED = _env_bool("WEBSEARCH_DDGS_ENABLED", False)
# 对话联网搜索时，中文问题是否先翻译成英文关键词（额外一次 LLM 调用，较慢；Bing 支持中文，默认关）
CHAT_QUERY_TRANSLATE = _env_bool("CHAT_QUERY_TRANSLATE", False)
# 经济/股票数据分析（AKShare 权威数据源 + 确定性指标）；默认开，未安装 akshare 时接口返回提示
MARKET_DATA_ENABLED = _env_bool("MARKET_DATA_ENABLED", True)
# LLM 响应缓存：相同请求 24 小时内直接复用，省 token（仅对低温度确定性调用生效）
LLM_CACHE_ENABLED = _env_bool("LLM_CACHE_ENABLED", True)

# 抓取网络参数
HTTP_TIMEOUT = 20          # 单次请求超时（秒）
HTTP_RETRIES = 2           # 失败重试次数
MAX_ARTICLES_PER_SOURCE = 25   # 每个信源单次最多取多少条
MAX_CONTENT_CHARS = 6000   # 送入 LLM 的正文截断长度
ARTICLE_RETENTION_DAYS = 60   # 文章保留天数
SIMHASH_THRESHOLD = 3      # 汉明距离 <= 3 视为重复
TITLE_SIM_THRESHOLD = 0.86 # 标题相似度阈值（跨源同事件）
CONTENT_SIM_THRESHOLD = 0.68  # 语义向量（jieba 词频余弦）相似度阈值，识别标题不同但内容实质相同的跨源改写
AUTH_ENABLED = True        # 多维评分：importance = 相关性 × 权威因子（关闭则退回纯相关性）
# 阅读深度本地兜底：这些板块与「经济趋势/决策」直接相关，本地判定精读时加权
READ_DEPTH_DEEP_BOARDS = {"economy", "finance", "leading"}

# ---------- 板块定义 ----------
# interval: 自动刷新间隔（分钟）；0 表示仅手动刷新
BOARDS: list[dict] = [
    {"id": "politics",   "name": "政治",   "interval": 180,
     "desc": "权威媒体的客观事实性新闻，仅摘要不解读"},
    {"id": "economy",    "name": "经济",   "interval": 120,
     "desc": "宏观经济、市场与政策动向"},
    {"id": "finance",    "name": "金融投资", "interval": 120,
     "desc": "央行政策、资本市场、资产与投资动态"},
    {"id": "leading",    "name": "领先指标", "interval": 120,
     "desc": "经济趋势推断的核心信号：PMI、通胀、货币、领先指标等一手数据"},
    {"id": "livelihood", "name": "民生",   "interval": 360,
     "desc": "教育、医疗、就业、公共安全等民生议题"},
    {"id": "ecology",    "name": "生态",   "interval": 360,
     "desc": "气候、环境与可持续发展"},
    {"id": "energy",     "name": "能源与材料", "interval": 360,
     "desc": "能源技术、新材料与物质科学前沿"},
    {"id": "tech",       "name": "科技",   "interval": 120,
     "desc": "科技前沿与产业动态"},
    {"id": "retrieval",  "name": "信息检索技术", "interval": 180,
     "desc": "搜索、RAG、向量数据库与知识工程前沿"},
    {"id": "embodied",   "name": "具身智能", "interval": 120,
     "desc": "机器人、具身智能与物理世界交互前沿"},
    {"id": "brain",      "name": "脑科学", "interval": 360,
     "desc": "神经科学、大脑认知与脑机接口研究"},
    {"id": "biomed",     "name": "生物医药与长寿", "interval": 180,
     "desc": "医学、生物技术与抗衰老研究前沿"},
    {"id": "psychology", "name": "心理学", "interval": 360,
     "desc": "认知、情绪、行为与社会心理学前沿研究"},
    {"id": "bci",        "name": "脑机接口", "interval": 180,
     "desc": "脑机接口技术、临床试验与产业化进展"},
    {"id": "philosophy", "name": "哲学",   "interval": 720,
     "desc": "哲学前沿、伦理讨论与思想动态"},
    {"id": "arts",       "name": "综合艺术", "interval": 360,
     "desc": "音乐、电影、动画、动漫、摄影等艺术动态"},
    {"id": "culture",    "name": "文化",   "interval": 360,
     "desc": "全球文化、文化遗产、图书与人文动态"},
    {"id": "github",     "name": "GitHub工具", "interval": 180,
     "desc": "GitHub 高使用量 / 高增长开源工具"},
    {"id": "math",       "name": "数学突破", "interval": 720,
     "desc": "数学界重点突破与前沿论文"},
    {"id": "ai",         "name": "顶级AI动态", "interval": 60,
     "desc": "国外顶级 AI 实验室的发展动态与重大突破"},
    {"id": "papers",     "name": "AI论文", "interval": 360,
     "desc": "AI 领域高热度 / 新发布论文（arXiv 预印本 + HuggingFace 每日精选）"},
    {"id": "computer",   "name": "计算机", "interval": 120,
     "desc": "计算机科学、系统、编程语言与计算理论前沿"},
    {"id": "translation", "name": "语言翻译", "interval": 180,
     "desc": "自然语言、数学语言、计算机语言之间的关系与转换"},
    {"id": "biography",  "name": "人物播客", "interval": 360,
     "desc": "主流人物最新访谈 / 播客 / 视频（高播放，权威源）"},
]

BOARD_IDS = [b["id"] for b in BOARDS]
BOARD_MAP = {b["id"]: b for b in BOARDS}

# 启用「学科学习」功能的板块：以资讯中学科的专有名词为对象，通俗讲解并组织成学习脉络。
# 人物传记板块无资讯流（interval=0），无简报可依托，故排除。
KNOWLEDGE_BOARDS = set(BOARD_IDS) - {"biography"}

# 启用「AI 排行」功能的板块（按使用场景展示主流大模型排行）
RANKING_BOARDS = {"ai"}

# ---------- 人物播客：主流人物名单（中文名 + 英文名 + 双语搜索词） ----------
# 覆盖科技 / 金融 / AI / 加密 / 创业 / 思想等领域的巨头与领袖；可按需增删。
# 同一人物在不同国家有不同叫法，故中英文都搜，合并去重。
PERSONS: list[dict] = [
    # 科技公司巨头
    {"id": "elon_musk",    "name": "马斯克",     "name_en": "Elon Musk",    "query": "马斯克 访谈", "query_en": "Elon Musk interview", "category": "科技"},
    {"id": "jensen_huang", "name": "黄仁勋",     "name_en": "Jensen Huang", "query": "黄仁勋 访谈", "query_en": "Jensen Huang interview", "category": "科技"},
    {"id": "tim_cook",     "name": "库克",       "name_en": "Tim Cook",     "query": "苹果 库克 访谈", "query_en": "Tim Cook interview", "category": "科技"},
    {"id": "nadella",      "name": "纳德拉",     "name_en": "Satya Nadella", "query": "微软 纳德拉 访谈", "query_en": "Satya Nadella interview", "category": "科技"},
    {"id": "zuckerberg",   "name": "扎克伯格",   "name_en": "Mark Zuckerberg", "query": "扎克伯格 访谈", "query_en": "Mark Zuckerberg interview", "category": "科技"},
    {"id": "bezos",        "name": "贝佐斯",     "name_en": "Jeff Bezos",   "query": "贝佐斯 访谈", "query_en": "Jeff Bezos interview", "category": "科技"},
    {"id": "bill_gates",   "name": "比尔·盖茨",  "name_en": "Bill Gates",   "query": "比尔盖茨 访谈", "query_en": "Bill Gates interview", "category": "科技"},
    {"id": "pichai",       "name": "皮查伊",     "name_en": "Sundar Pichai", "query": "谷歌 皮查伊 访谈", "query_en": "Sundar Pichai interview", "category": "科技"},
    # 金融公司巨头
    {"id": "warren_buffett", "name": "巴菲特",   "name_en": "Warren Buffett", "query": "巴菲特 访谈", "query_en": "Warren Buffett interview", "category": "金融"},
    {"id": "ray_dalio",    "name": "达利欧",     "name_en": "Ray Dalio",    "query": "达利欧 访谈", "query_en": "Ray Dalio interview", "category": "金融"},
    {"id": "charlie_munger", "name": "查理·芒格", "name_en": "Charlie Munger", "query": "查理芒格 访谈", "query_en": "Charlie Munger interview", "category": "金融"},
    {"id": "schwarzman",   "name": "苏世民",     "name_en": "Stephen Schwarzman", "query": "苏世民 访谈", "query_en": "Stephen Schwarzman interview", "category": "金融"},
    {"id": "larry_fink",   "name": "拉里·芬克",  "name_en": "Larry Fink",   "query": "贝莱德 拉里芬克", "query_en": "Larry Fink interview", "category": "金融"},
    {"id": "jim_simons",   "name": "西蒙斯",     "name_en": "Jim Simons",   "query": "詹姆斯西蒙斯 访谈", "query_en": "Jim Simons interview", "category": "金融"},
    # AI 公司巨头 / 学术领袖
    {"id": "sam_altman",   "name": "奥特曼",     "name_en": "Sam Altman",   "query": "奥特曼 访谈", "query_en": "Sam Altman interview", "category": "AI"},
    {"id": "hassabis",     "name": "哈萨比斯",   "name_en": "Demis Hassabis", "query": "哈萨比斯 访谈", "query_en": "Demis Hassabis interview", "category": "AI"},
    {"id": "ilya",         "name": "苏茨克维",   "name_en": "Ilya Sutskever", "query": "伊利亚 苏茨克维", "query_en": "Ilya Sutskever interview", "category": "AI"},
    {"id": "dario_amodei", "name": "阿莫迪",     "name_en": "Dario Amodei", "query": "达里奥 阿莫迪", "query_en": "Dario Amodei interview", "category": "AI"},
    {"id": "fei_fei_li",   "name": "李飞飞",     "name_en": "Fei-Fei Li",   "query": "李飞飞 访谈", "query_en": "Fei-Fei Li interview", "category": "AI"},
    {"id": "yann_lecun",   "name": "杨立昆",     "name_en": "Yann LeCun",   "query": "杨立昆 访谈", "query_en": "Yann LeCun interview", "category": "AI"},
    # 加密 / 区块链
    {"id": "justin_sun",   "name": "孙宇晨",     "name_en": "Justin Sun",   "query": "孙宇晨 访谈", "query_en": "Justin Sun interview", "category": "加密"},
    # 创业 / 商业
    {"id": "lei_jun",      "name": "雷军",       "name_en": "Lei Jun",      "query": "雷军 访谈", "query_en": "Lei Jun interview", "category": "创业"},
    {"id": "jack_ma",      "name": "马云",       "name_en": "Jack Ma",      "query": "马云 演讲 访谈", "query_en": "Jack Ma interview", "category": "创业"},
    {"id": "zhang_yiming", "name": "张一鸣",     "name_en": "Zhang Yiming", "query": "张一鸣 访谈", "query_en": "Zhang Yiming interview", "category": "创业"},
    # 播客 / 思想领袖
    {"id": "naval",        "name": "Naval",      "name_en": "Naval Ravikant", "query": "Naval Ravikant", "query_en": "Naval Ravikant podcast", "category": "思想"},
    {"id": "lex_fridman",  "name": "Lex Fridman", "name_en": "Lex Fridman", "query": "Lex Fridman 访谈", "query_en": "Lex Fridman podcast", "category": "思想"},
]

# ---------- 信源清单 ----------
# 每条：{id, board, name, url, type, enabled}
# 说明：
#   politics 板块仅聚合通讯社/主流媒体的事实性报道，程序只做客观摘要，不做政治立场分析。
SOURCES: list[dict] = [
    # 政治（客观事实性新闻）
    {"id": "france24_world", "board": "politics", "name": "France 24 World", "type": "rss", "enabled": True,
     "url": "https://www.france24.com/en/rss"},
    {"id": "npr_world", "board": "politics", "name": "NPR World", "type": "rss", "enabled": True,
     "url": "https://feeds.npr.org/1004/rss.xml"},
    {"id": "npr_politics", "board": "politics", "name": "NPR Politics", "type": "rss", "enabled": True,
     "url": "https://feeds.npr.org/1014/rss.xml"},
    {"id": "propublica", "board": "politics", "name": "ProPublica（调查新闻）", "type": "rss", "enabled": True,
     "url": "https://www.propublica.org/feeds/propublica/main"},
    # 注：reutersagency.com 是路透社面向机构的 B2B 服务，并非路透电讯（路透已停公开 RSS）。
    # 名实不符，已停用；如需真电讯可后续接 RSSHub 的 Reuters 路由。
    {"id": "reuters_world", "board": "politics", "name": "Reuters News Agency（机构服务）", "type": "rss", "enabled": False,
     "url": "https://www.reutersagency.com/feed/?taxonomy=best-topics&post_type=best"},
    {"id": "ap_top", "board": "politics", "name": "AP News", "type": "rss", "enabled": False,
     "url": "https://rsshub.app/apnews/topics/apf-topnews"},
    {"id": "bbc_world", "board": "politics", "name": "BBC World", "type": "rss", "enabled": False,
     "url": "https://feeds.bbci.co.uk/news/world/rss.xml"},

    # 经济
    {"id": "reuters_business", "board": "economy", "name": "Reuters News Agency（机构服务）", "type": "rss", "enabled": False,
     "url": "https://www.reutersagency.com/feed/?taxonomy=best-sectors&post_type=best"},
    {"id": "ft", "board": "economy", "name": "Financial Times", "type": "rss", "enabled": True,
     "url": "https://www.ft.com/rss/home"},
    {"id": "cnbc", "board": "economy", "name": "CNBC", "type": "rss", "enabled": True,
     "url": "https://www.cnbc.com/id/10000664/device/rss/rss.html"},
    {"id": "imf", "board": "economy", "name": "IMF News", "type": "rss", "enabled": False,
     "url": "https://www.imf.org/en/News/RSS?language=eng"},

    # 具身智能（机器人 / 具身交互，官方与顶级科技媒体）
    {"id": "ieee_robotics", "board": "embodied", "name": "IEEE Spectrum Robotics", "type": "rss", "enabled": True,
     "url": "https://spectrum.ieee.org/feeds/topic/robotics.rss"},
    {"id": "robotics_automation", "board": "embodied", "name": "Robotics & Automation News", "type": "rss", "enabled": True,
     "url": "https://roboticsandautomationnews.com/feed/"},
    {"id": "tc_robotics", "board": "embodied", "name": "TechCrunch Robotics", "type": "rss", "enabled": True,
     "url": "https://techcrunch.com/tag/robotics/feed/"},

    # 脑科学（顶级期刊 / 权威科学机构）
    {"id": "nature_neuro", "board": "brain", "name": "Nature Neuroscience", "type": "rss", "enabled": True,
     "url": "https://www.nature.com/neuro.rss"},
    {"id": "nature_rev_neuro", "board": "brain", "name": "Nature Reviews Neuroscience", "type": "rss", "enabled": True,
     "url": "https://www.nature.com/nrn.rss"},
    {"id": "science_aaas", "board": "brain", "name": "Science (AAAS)", "type": "rss", "enabled": True,
     "url": "https://www.science.org/rss/news_current.xml"},

    # 心理学（顶级期刊 / 权威学会 / 心理科学新闻）
    {"id": "nature_human_behav", "board": "psychology", "name": "Nature Human Behaviour", "type": "rss", "enabled": True,
     "url": "https://www.nature.com/nathumbehav.rss"},
    {"id": "aps_observer", "board": "psychology", "name": "APS Observer", "type": "rss", "enabled": True,
     "url": "https://www.psychologicalscience.org/observer/rss"},
    {"id": "sciencedaily_psych", "board": "psychology", "name": "ScienceDaily Psychology", "type": "rss", "enabled": True,
     "url": "https://www.sciencedaily.com/rss/mind_brain/psychology.xml"},

    # 脑机接口（权威研究联盟 / BCI 头部公司 / 科技媒体）
    {"id": "braingate", "board": "bci", "name": "BrainGate", "type": "rss", "enabled": True,
     "url": "https://www.braingate.org/feed/"},
    {"id": "medicalxpress_bci", "board": "bci", "name": "Medical Xpress BCI", "type": "rss", "enabled": True,
     "url": "https://medicalxpress.com/rss-feed/tags/brain-computer+interface/"},
    {"id": "blackrock", "board": "bci", "name": "Blackrock Neurotech", "type": "rss", "enabled": True,
     "url": "https://blackrockneurotech.com/feed/"},
    {"id": "tc_bci", "board": "bci", "name": "TechCrunch BCI", "type": "rss", "enabled": True,
     "url": "https://techcrunch.com/tag/brain-computer-interface/feed/"},
    {"id": "ieee_biomed", "board": "bci", "name": "IEEE Spectrum Biomedical", "type": "rss", "enabled": True,
     "url": "https://spectrum.ieee.org/feeds/topic/biomedical.rss"},

    # 哲学（哲学新闻 / 思想类权威媒体）
    {"id": "daily_nous", "board": "philosophy", "name": "Daily Nous", "type": "rss", "enabled": True,
     "url": "https://dailynous.com/feed/"},
    {"id": "aeon", "board": "philosophy", "name": "Aeon", "type": "rss", "enabled": True,
     "url": "https://aeon.co/feed.rss"},
    {"id": "phil_mag", "board": "philosophy", "name": "The Philosophers' Magazine", "type": "rss", "enabled": True,
     "url": "https://philosophersmag.com/feed/"},

    # 综合艺术（音乐 / 电影 / 动画动漫 / 摄影 / 综合艺术）
    {"id": "billboard", "board": "arts", "name": "Billboard (音乐)", "type": "rss", "enabled": True,
     "url": "https://www.billboard.com/feed/"},
    {"id": "nme", "board": "arts", "name": "NME (音乐/流行)", "type": "rss", "enabled": True,
     "url": "https://www.nme.com/feed"},
    {"id": "variety", "board": "arts", "name": "Variety (电影)", "type": "rss", "enabled": True,
     "url": "https://variety.com/feed/"},
    {"id": "indiewire", "board": "arts", "name": "IndieWire (电影)", "type": "rss", "enabled": True,
     "url": "https://www.indiewire.com/feed/"},
    {"id": "cartoon_brew", "board": "arts", "name": "Cartoon Brew (动画/动漫)", "type": "rss", "enabled": True,
     "url": "https://www.cartoonbrew.com/feed"},
    {"id": "dpreview", "board": "arts", "name": "DPReview (摄影)", "type": "rss", "enabled": True,
     "url": "https://www.dpreview.com/feeds/news.xml"},
    {"id": "fstoppers", "board": "arts", "name": "Fstoppers (摄影)", "type": "rss", "enabled": True,
     "url": "https://fstoppers.com/feed"},
    {"id": "artforum", "board": "arts", "name": "Artforum (综合艺术)", "type": "rss", "enabled": True,
     "url": "https://www.artforum.com/feed/rss"},

    # 民生
    {"id": "bbc_health", "board": "livelihood", "name": "BBC Health", "type": "rss", "enabled": True,
     "url": "https://feeds.bbci.co.uk/news/health/rss.xml"},
    {"id": " who_intro", "board": "livelihood", "name": "WHO News", "type": "rss", "enabled": True,
     "url": "https://www.who.int/rss-feeds/news-english.xml"},
    {"id": "edweek", "board": "livelihood", "name": "Education Week", "type": "rss", "enabled": True,
     "url": "https://www.edweek.org/rss"},

    # 生态
    {"id": "phys_earth", "board": "ecology", "name": "Phys.org Earth News", "type": "rss", "enabled": True,
     "url": "https://phys.org/rss-feed/earth-news/"},
    {"id": "ens", "board": "ecology", "name": "ENS Environment", "type": "rss", "enabled": True,
     "url": "https://www.ens-newswire.com/feed"},
    {"id": "mongabay", "board": "ecology", "name": "Mongabay", "type": "rss", "enabled": True,
     "url": "https://news.mongabay.com/feed/"},
    {"id": "nasa_earth", "board": "ecology", "name": "NASA Earth Observatory", "type": "rss", "enabled": False,
     "url": "https://earthobservatory.nasa.gov/feeds/earthobservatory.rss"},
    {"id": "noaa", "board": "ecology", "name": "NOAA Climate", "type": "rss", "enabled": False,
     "url": "https://www.climate.gov/news/feed"},

    # 科技
    {"id": "techcrunch", "board": "tech", "name": "TechCrunch", "type": "rss", "enabled": True,
     "url": "https://techcrunch.com/feed/"},
    {"id": "theverge", "board": "tech", "name": "The Verge", "type": "rss", "enabled": True,
     "url": "https://www.theverge.com/rss/index.xml"},
    {"id": "wired", "board": "tech", "name": "Wired（连线）", "type": "rss", "enabled": True,
     "url": "https://www.wired.com/feed/rss"},
    {"id": "mit_tr", "board": "tech", "name": "MIT Tech Review", "type": "rss", "enabled": True,
     "url": "https://www.technologyreview.com/feed/"},
    {"id": "nature", "board": "tech", "name": "Nature", "type": "rss", "enabled": True,
     "url": "https://www.nature.com/nature.rss"},

    # GitHub（官方 API）
    {"id": "gh_top", "board": "github", "name": "GitHub 高星榜", "type": "github", "enabled": True,
     "url": "top"},
    {"id": "gh_trending", "board": "github", "name": "GitHub 近期高增长", "type": "github", "enabled": True,
     "url": "trending"},

    # 数学
    {"id": "arxiv_math", "board": "math", "name": "arXiv Math", "type": "rss", "enabled": True,
     "url": "https://export.arxiv.org/rss/math"},
    {"id": "quanta", "board": "math", "name": "Quanta Magazine", "type": "rss", "enabled": True,
     "url": "https://api.quantamagazine.org/feed/"},
    {"id": "ams", "board": "math", "name": "AMS News", "type": "rss", "enabled": True,
     "url": "https://www.ams.org/news/rss.xml"},

    # 顶级 AI 动态
    {"id": "openai", "board": "ai", "name": "OpenAI News", "type": "rss", "enabled": True,
     "url": "https://openai.com/news/rss.xml"},
    {"id": "deepmind", "board": "ai", "name": "Google DeepMind", "type": "rss", "enabled": True,
     "url": "https://deepmind.google/blog/rss.xml"},
    {"id": "anthropic", "board": "ai", "name": "Anthropic News", "type": "rss", "enabled": True,
     "url": "https://www.anthropic.com/rss.xml"},
    {"id": "hf_papers", "board": "ai", "name": "HuggingFace Daily Papers", "type": "api", "enabled": True,
     "url": "https://huggingface.co/api/daily_papers"},
    {"id": "arxiv_ai", "board": "ai", "name": "arXiv cs.AI", "type": "rss", "enabled": True,
     "url": "https://export.arxiv.org/rss/cs.AI"},

    # AI 论文（高热度 / 新发布，权威学术源）
    {"id": "hf_daily", "board": "papers", "name": "HuggingFace 每日精选", "type": "api", "enabled": True,
     "url": "https://huggingface.co/api/daily_papers"},
    {"id": "arxiv_csai_p", "board": "papers", "name": "arXiv cs.AI", "type": "arxiv", "enabled": True,
     "url": "cs.AI"},
    {"id": "arxiv_cslg_p", "board": "papers", "name": "arXiv cs.LG", "type": "arxiv", "enabled": True,
     "url": "cs.LG"},
    {"id": "arxiv_cscl_p", "board": "papers", "name": "arXiv cs.CL", "type": "arxiv", "enabled": True,
     "url": "cs.CL"},
    {"id": "arxiv_cscv_p", "board": "papers", "name": "arXiv cs.CV", "type": "arxiv", "enabled": True,
     "url": "cs.CV"},
    {"id": "arxiv_csne_p", "board": "papers", "name": "arXiv cs.NE", "type": "arxiv", "enabled": True,
     "url": "cs.NE"},

    # 金融投资（央行 / 权威财经媒体，客观事实性市场资讯）
    {"id": "fed", "board": "finance", "name": "Federal Reserve（美联储·货币政策）", "type": "rss", "enabled": True,
     "url": "https://www.federalreserve.gov/feeds/press_all.xml"},
    {"id": "cnbc_markets", "board": "finance", "name": "CNBC Markets", "type": "rss", "enabled": True,
     "url": "https://www.cnbc.com/id/20910258/device/rss/rss.html"},
    {"id": "marketwatch", "board": "finance", "name": "MarketWatch", "type": "rss", "enabled": True,
     "url": "https://feeds.content.dowjones.io/public/rss/mw_topstories"},

    # 信息检索技术（学术前沿 + 向量数据库官方博客）
    {"id": "arxiv_cscl", "board": "retrieval", "name": "arXiv cs.CL", "type": "rss", "enabled": True,
     "url": "https://export.arxiv.org/rss/cs.CL"},
    {"id": "weaviate", "board": "retrieval", "name": "Weaviate Blog", "type": "rss", "enabled": True,
     "url": "https://weaviate.io/blog/rss.xml"},
    {"id": "pinecone", "board": "retrieval", "name": "Pinecone Blog", "type": "rss", "enabled": True,
     "url": "https://www.pinecone.io/blog/rss.xml"},

    # 生物医药与长寿（顶级医学期刊）
    {"id": "nature_med", "board": "biomed", "name": "Nature Medicine", "type": "rss", "enabled": True,
     "url": "https://www.nature.com/nm.rss"},
    {"id": "lancet", "board": "biomed", "name": "The Lancet", "type": "rss", "enabled": True,
     "url": "https://www.thelancet.com/rssfeed/lancet_current.xml"},
    {"id": "nature_aging", "board": "biomed", "name": "Nature Aging", "type": "rss", "enabled": True,
     "url": "https://www.nature.com/nataging.rss"},

    # 能源与材料（顶级期刊 + IEEE）
    {"id": "nature_energy", "board": "energy", "name": "Nature Energy", "type": "rss", "enabled": True,
     "url": "https://www.nature.com/nenergy.rss"},
    {"id": "nature_materials", "board": "energy", "name": "Nature Materials", "type": "rss", "enabled": True,
     "url": "https://www.nature.com/nmat.rss"},
    {"id": "ieee_energy", "board": "energy", "name": "IEEE Spectrum Energy", "type": "rss", "enabled": True,
     "url": "https://spectrum.ieee.org/feeds/topic/energy.rss"},

    # 计算机（权威协会 / 顶级期刊 / 学术前沿）
    {"id": "ieee_computing", "board": "computer", "name": "IEEE Spectrum Computing", "type": "rss", "enabled": True,
     "url": "https://spectrum.ieee.org/feeds/topic/computing.rss"},
    {"id": "arxiv_csse", "board": "computer", "name": "arXiv cs.SE（软件工程）", "type": "rss", "enabled": True,
     "url": "https://rss.arxiv.org/rss/cs.SE"},
    {"id": "arxiv_cspl", "board": "computer", "name": "arXiv cs.PL（编程语言）", "type": "rss", "enabled": True,
     "url": "https://rss.arxiv.org/rss/cs.PL"},

    # 语言翻译（自然语言 / 形式语言 / 逻辑与数学语言，权威学术前沿）
    {"id": "arxiv_cscl_t", "board": "translation", "name": "arXiv cs.CL（自然语言/机器翻译）", "type": "rss", "enabled": True,
     "url": "https://rss.arxiv.org/rss/cs.CL"},
    {"id": "arxiv_csfl", "board": "translation", "name": "arXiv cs.FL（形式语言与自动机）", "type": "rss", "enabled": True,
     "url": "https://rss.arxiv.org/rss/cs.FL"},
    {"id": "arxiv_cslo", "board": "translation", "name": "arXiv cs.LO（逻辑与数学语言）", "type": "rss", "enabled": True,
     "url": "https://rss.arxiv.org/rss/cs.LO"},

    # 文化（权威公共广播 / 文学权威平台）
    {"id": "npr_culture", "board": "culture", "name": "NPR Arts & Culture", "type": "rss", "enabled": True,
     "url": "https://feeds.npr.org/1008/rss.xml"},
    {"id": "npr_books", "board": "culture", "name": "NPR Books（图书/文学）", "type": "rss", "enabled": True,
     "url": "https://feeds.npr.org/1032/rss.xml"},
    {"id": "lithub", "board": "culture", "name": "Literary Hub（文学文化）", "type": "rss", "enabled": True,
     "url": "https://lithub.com/feed/"},
    {"id": "the_atlantic", "board": "culture", "name": "The Atlantic（大西洋月刊）", "type": "rss", "enabled": True,
     "url": "https://www.theatlantic.com/feed/all/"},
    {"id": "harpers", "board": "culture", "name": "Harper's Magazine（哈珀斯）", "type": "rss", "enabled": True,
     "url": "https://harpers.org/feed/"},

    # NPR（美国公共广播）各主题频道 —— 为各板块补充权威公共广播信源
    {"id": "npr_business_economy", "board": "economy", "name": "NPR Business", "type": "rss", "enabled": True,
     "url": "https://feeds.npr.org/1006/rss.xml"},
    {"id": "npr_business_finance", "board": "finance", "name": "NPR Business", "type": "rss", "enabled": True,
     "url": "https://feeds.npr.org/1006/rss.xml"},
    {"id": "npr_health_livelihood", "board": "livelihood", "name": "NPR Health", "type": "rss", "enabled": True,
     "url": "https://feeds.npr.org/1128/rss.xml"},
    {"id": "npr_education", "board": "livelihood", "name": "NPR Education", "type": "rss", "enabled": True,
     "url": "https://feeds.npr.org/1013/rss.xml"},
    {"id": "npr_environment", "board": "ecology", "name": "NPR Environment", "type": "rss", "enabled": True,
     "url": "https://feeds.npr.org/1025/rss.xml"},
    {"id": "npr_climate", "board": "energy", "name": "NPR Climate", "type": "rss", "enabled": True,
     "url": "https://feeds.npr.org/1167/rss.xml"},
    {"id": "npr_technology_tech", "board": "tech", "name": "NPR Technology", "type": "rss", "enabled": True,
     "url": "https://feeds.npr.org/1019/rss.xml"},
    {"id": "npr_health_biomed", "board": "biomed", "name": "NPR Health", "type": "rss", "enabled": True,
     "url": "https://feeds.npr.org/1128/rss.xml"},
    {"id": "npr_mentalhealth", "board": "psychology", "name": "NPR Mental Health", "type": "rss", "enabled": True,
     "url": "https://feeds.npr.org/1029/rss.xml"},
    {"id": "npr_science_brain", "board": "brain", "name": "NPR Science", "type": "rss", "enabled": True,
     "url": "https://feeds.npr.org/1007/rss.xml"},
    {"id": "npr_music", "board": "arts", "name": "NPR Music（音乐）", "type": "rss", "enabled": True,
     "url": "https://feeds.npr.org/1039/rss.xml"},
    {"id": "npr_performing", "board": "arts", "name": "NPR Performing Arts（表演艺术）", "type": "rss", "enabled": True,
     "url": "https://feeds.npr.org/1046/rss.xml"},
    {"id": "npr_technology_ai", "board": "ai", "name": "NPR Technology", "type": "rss", "enabled": True,
     "url": "https://feeds.npr.org/1019/rss.xml"},
    {"id": "npr_technology_computer", "board": "computer", "name": "NPR Technology", "type": "rss", "enabled": True,
     "url": "https://feeds.npr.org/1019/rss.xml"},

    # 领先指标（经济趋势推断核心信源：PMI/CPI/PPI/GDP/领先指标 CLI/货币政策）
    {"id": "stats_zxfb", "board": "leading", "name": "国家统计局·最新发布（PMI/CPI/PPI/GDP）", "type": "rss", "enabled": True,
     "url": "https://www.stats.gov.cn/sj/zxfb/rss.xml"},
    {"id": "stats_sjjd", "board": "leading", "name": "国家统计局·数据解读", "type": "rss", "enabled": True,
     "url": "https://www.stats.gov.cn/sj/sjjd/rss.xml"},
    {"id": "oecd_news", "board": "leading", "name": "OECD Statistics News（领先指标 CLI）", "type": "rss", "enabled": True,
     "url": "https://api.oecd.org/webcms/search/rss?siteName=oecd&interfaceLanguage=en&hiddenFacets=oecd-search-config-pillars%3Anews&facets=oecd-languages%3Aen"},
    {"id": "fred_blog", "board": "leading", "name": "FRED Blog（圣路易斯联储·领先指标解读）", "type": "rss", "enabled": True,
     "url": "https://fredblog.stlouisfed.org/feed/"},
    {"id": "fed_press", "board": "leading", "name": "Federal Reserve（美联储·货币政策/利率）", "type": "rss", "enabled": True,
     "url": "https://www.federalreserve.gov/feeds/press_all.xml"},
]

# 修正占位 id（避免上面 who_intro 前导空格）
for _s in SOURCES:
    _s["id"] = _s["id"].strip()

# 仅保留有效 board 的信源
SOURCES = [s for s in SOURCES if s["board"] in BOARD_IDS]


def sources_for(board_id: str) -> list[dict]:
    """返回某板块启用的信源。"""
    sources = [dict(s) for s in SOURCES if s["board"] == board_id and s.get("enabled")]
    # 人物播客：按人物名单动态生成 Bilibili 搜索信源（中英双语）
    if board_id == "biography":
        for p in PERSONS:
            person_names = "|".join(n for n in (p.get("name", ""), p.get("name_en", "")) if n)
            sources.append({
                "id": f"bili_{p['id']}_zh", "board": "biography",
                "name": f"{p['name']} · 播客", "type": "bilibili",
                "enabled": True, "url": p["query"], "person": person_names,
            })
            if p.get("query_en"):
                sources.append({
                    "id": f"bili_{p['id']}_en", "board": "biography",
                    "name": f"{p['name_en']} · Podcast", "type": "bilibili",
                    "enabled": True, "url": p["query_en"], "person": person_names,
                })
    return sources
