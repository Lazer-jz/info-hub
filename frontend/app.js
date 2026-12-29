const { createApp, ref, reactive, computed, onMounted, nextTick } = Vue;

// ---------- Lucide 图标（kebab-case 名称 → SVG 字符串）----------
// 借助 lucide UMD 暴露的 createElement + icons，直接生成内联 SVG。
const ICON_FALLBACK = '<span style="display:inline-block;width:1em;height:1em"></span>';
function icon(name, size = 16, cls = '') {
  try {
    const L = window.lucide;
    if (!L || !L.createElement) return ICON_FALLBACK;
    // UMD 导出对象顶层即 PascalCase 图标名，如 TrendingUp / CircleCheck
    const pascal = name.split('-').map(s => s.charAt(0).toUpperCase() + s.slice(1)).join('');
    const node = L[pascal] || L[name];
    if (!node) return ICON_FALLBACK;
    const el = L.createElement(node);
    el.setAttribute('width', size);
    el.setAttribute('height', size);
    el.setAttribute('stroke-width', '2');
    if (cls) el.setAttribute('class', cls);
    return el.outerHTML;
  } catch (e) {
    return ICON_FALLBACK;
  }
}

// 板块 → Lucide 图标名映射
const BOARD_ICONS = {
  politics: 'landmark',
  economy: 'trending-up',
  finance: 'chart-candlestick',
  leading: 'gauge',
  livelihood: 'house',
  ecology: 'sprout',
  energy: 'zap',
  tech: 'microscope',
  retrieval: 'search',
  embodied: 'accessibility',
  brain: 'brain',
  biomed: 'dna',
  psychology: 'heart-pulse',
  bci: 'brain-circuit',
  philosophy: 'book-open',
  arts: 'clapperboard',
  culture: 'library',
  github: 'github',
  math: 'sigma',
  ai: 'bot',
  papers: 'file-text',
  computer: 'cpu',
  translation: 'languages',
  biography: 'mic',
};

// AI 排行：把 10 个使用场景按用途分区，便于快速定位
const SCENARIO_GROUPS = [
  { title: '对话与知识', ids: ['general', 'intelligence', 'search'] },
  { title: '开发与执行', ids: ['coding', 'agent'] },
  { title: '图文与视频', ids: ['vision', 'imagegen', 'videogen'] },
  { title: '成本与开源', ids: ['cost', 'open'] },
  { title: '国内 AI', ids: ['domestic'] },
];
function boardIcon(id) {
  return BOARD_ICONS[id] || 'globe';
}

// ---------- AI 发展史时间轴 ----------
// 里程碑内容为可核验的权威史实（论文/官方发布/权威媒体报道），
// 交互设计参考 GitHub 高星时间线项目：
//   - NUKnightLab/TimelineJS（32k★，MIT）：纵向时间轴 + 年代分组 + 卡片展开的范式；
//   - visjs/vis-timeline（8k★，MIT）：按时间有序排布、点击节点查看详情的交互。
// 因本应用是 Vue3 CDN 单页、无构建步骤，故按上述范式实现轻量原生时间轴，而非引入 iframe 重的 TimelineJS。
const TIMELINE_ERAS = [
  { key: 'origin', name: '起源期', range: '1943 — 1956', color: '#5b8def' },
  { key: 'winter', name: '早期探索与寒冬', range: '1957 — 1974', color: '#7aa2f7' },
  { key: 'knowledge', name: '知识工程', range: '1980 — 1996', color: '#9d8cff' },
  { key: 'ml', name: '机器学习与深度学习革命', range: '1997 — 2012', color: '#b07cff' },
  { key: 'dl', name: '深度学习爆发', range: '2014 — 2017', color: '#c99aff' },
  { key: 'llm', name: '大模型与通用智能', range: '2018 — 至今', color: '#7c5cff' },
];

const AI_TIMELINE = [
  // ---------- 起源期 ----------
  {
    id: '1943-mcculloch-pitts', era: 'origin', year: '1943', icon: 'brain-circuit',
    title: 'M-P 神经元模型', sub: 'Warren McCulloch & Walter Pitts',
    summary: '用数学形式描述神经元，为神经网络与人工智能奠定第一块理论基石。',
    story: '神经生理学家 Warren McCulloch 与数学家 Walter Pitts 在《A Logical Calculus of the Ideas Immanent in Nervous Activity》中提出第一个神经元数学模型：把神经元的兴奋/抑制抽象成「输入加权求和后经阈值判定输出 0/1」。它证明：足够多的这种简单单元互联，理论上可以计算任意可计算的函数。这一思想成为现代神经网络（人工神经元、激活函数）的共同源头。',
    tags: ['神经网络', '计算神经科学'],
    refs: [{ name: 'A Logical Calculus of the Ideas Immanent in Nervous Activity (1943)', url: 'https://link.springer.com/article/10.1007/BF02478259' }],
  },
  {
    id: '1950-turing-test', era: 'origin', year: '1950', icon: 'message-square',
    title: '图灵测试', sub: 'Alan Turing',
    summary: '提出「机器能否思考」的判定标准，AI 哲学与目标的开端。',
    story: 'Alan Turing 在《Computing Machinery and Intelligence》开篇即问「机器能否思考？」，并提出「模仿游戏」——后人称为图灵测试：若人类在文字对话中无法可靠区分对方是人还是机器，即可认为机器表现出智能。这一思想把「智能」从玄学命题变成可操作、可检验的目标，至今仍是衡量通用人工智能的重要参照。',
    tags: ['通用智能', '哲学'],
    refs: [{ name: 'Computing Machinery and Intelligence (1950)', url: 'https://academic.oup.com/mind/article/LIX/236/433/986238' }],
  },
  {
    id: '1956-dartmouth', era: 'origin', year: '1956', icon: 'landmark',
    title: '达特茅斯会议', sub: 'AI 学科正式诞生',
    summary: '首次提出「人工智能」一词，标志 AI 作为独立学科的起点。',
    story: '1956 年夏，John McCarthy、Marvin Minsky、Claude Shannon、Nathaniel Rochester 等人在达特茅斯学院召集研讨会，在提案中首次使用「Artificial Intelligence（人工智能）」这一术语，并写下「让机器使用语言、形成抽象与概念、解决现在只有人才能解决的问题」的宏大目标。这次会议聚集了 AI 早期几乎所有关键人物，被公认为 AI 学科诞生的标志。',
    tags: ['学科史', '术语起源'],
    refs: [{ name: 'A Proposal for the Dartmouth Summer Research Project (1955)', url: 'http://jmc.stanford.edu/articles/dartmouth/dartmouth.pdf' }],
  },

  // ---------- 早期探索与寒冬 ----------
  {
    id: '1957-perceptron', era: 'winter', year: '1957', icon: 'network',
    title: '感知机 Perceptron', sub: 'Frank Rosenblatt',
    summary: '首个可学习的神经网络，也是「机器学习」最早的实践雏形。',
    story: '心理学家 Frank Rosenblatt 提出感知机：一个可调整权重的单层神经网络，能通过学习（迭代修正权重）把输入分类。它曾引发极大热情，甚至被报纸报道为「能行走、会思考的机器」。但单层感知机只能解决线性可分问题，这一局限随后被《Perceptrons》一书系统指出，间接导致 AI 进入寒冬。',
    tags: ['神经网络', '机器学习'],
    refs: [{ name: 'The Perceptron: A Probabilistic Model for Information Storage and Organization (1958)', url: 'https://psycnet.apa.org/record/1959-09865-001' }],
  },
  {
    id: '1966-eliza', era: 'winter', year: '1966', icon: 'bot',
    title: 'ELIZA 聊天机器人', sub: 'Joseph Weizenbaum',
    summary: '史上第一个聊天机器人，用「模式匹配」骗过人类，预示了人机对话的可能。',
    story: 'MIT 的 Joseph Weizenbaum 编写了 ELIZA——一个模拟心理治疗师的程序，靠关键词匹配和固定模板应答。令他意外的是，很多人真的把 ELIZA 当成理解自己的「人」，产生了「ELIZA 效应」。它证明「看似理解」并不等于「真正理解」，也揭示了人机对话中人类易被话术诱导的心理机制。',
    tags: ['对话系统', 'NLP'],
    refs: [{ name: 'ELIZA—A Computer Program For the Study of Natural Language Communication Between Man and Machine (1966)', url: 'https://dl.acm.org/doi/10.1145/365153.365168' }],
  },
  {
    id: '1969-perceptrons', era: 'winter', year: '1969', icon: 'book-open',
    title: '《Perceptrons》与第一次 AI 寒冬', sub: 'Marvin Minsky & Seymour Papert',
    summary: '系统指出单层感知机的局限，AI 研究经费与信心跌入低谷。',
    story: 'Minsky 与 Papert 在《Perceptrons》中严格证明：单层感知机无法解决异或（XOR）等非线性问题，且当时看不到多层网络的有效训练方法。这一结论被过度解读为「神经网络这条路走不通」，导致神经连接主义研究长期被冷落、经费大幅削减，AI 进入第一次「寒冬」。多年后反向传播算法才真正破解了多层训练难题。',
    tags: ['神经网络', 'AI 寒冬'],
    refs: [{ name: 'Perceptrons: An Introduction to Computational Geometry (1969)', url: 'https://mitpress.mit.edu/9780262631112/perceptrons/' }],
  },

  // ---------- 知识工程 ----------
  {
    id: '1986-backprop', era: 'knowledge', year: '1986', icon: 'route',
    title: '反向传播算法复兴', sub: 'Rumelhart, Hinton & Williams',
    summary: '给出多层神经网络的通用训练方法，神经网络研究重新复苏。',
    story: 'David Rumelhart、Geoffrey Hinton 与 Ronald Williams 在《Learning representations by back-propagating errors》中推广反向传播（BP）算法：用链式法则把输出误差逐层回传、更新权重，使多层神经网络可以真正被训练。BP 解决了《Perceptrons》指出的核心难题，直接促成 1980 年代末神经网络研究的复兴。',
    tags: ['神经网络', '反向传播'],
    refs: [{ name: 'Learning representations by back-propagating errors (1986)', url: 'https://www.nature.com/articles/323533a0' }],
  },

  // ---------- 机器学习与深度学习革命 ----------
  {
    id: '1997-deep-blue', era: 'ml', year: '1997', icon: 'cpu',
    title: '深蓝战胜卡斯帕罗夫', sub: 'IBM Deep Blue',
    summary: '机器首次在国际象棋正式比赛中战胜世界冠军。',
    story: '1997 年，IBM 的超级计算机「深蓝」以 3.5:2.5 击败国际象棋世界冠军加里·卡斯帕罗夫。深蓝主要靠专用硬件每秒评估约 2 亿个棋局（暴力搜索+人工评估函数），而非今天意义上的「学习」。这次胜利让公众第一次真切感受到「机器战胜人类」在特定领域成为现实，极大提升了 AI 的公众关注度。',
    tags: ['博弈', '搜索算法'],
    refs: [{ name: 'Deep Blue (IBM)', url: 'https://www.ibm.com/history/deep-blue' }],
  },
  {
    id: '2006-deep-learning', era: 'ml', year: '2006', icon: 'layers',
    title: '「深度学习」概念确立', sub: 'Geoffrey Hinton 等',
    summary: '逐层预训练方法让深层网络可训练，「深度学习」一词走向主流。',
    story: 'Geoffrey Hinton 与 Ruslan Salakhutdinov 在《Reducing the Dimensionality of Data with Neural Networks》中提出深度信念网络及「逐层贪心预训练」方法，证明深层网络可以高效训练。Hinton 首次将这种多层神经网络方法称为「深度学习」。它被视为深度学习复兴的重要标志，为 2012 年后的爆发打下基础。',
    tags: ['深度学习', '预训练'],
    refs: [{ name: 'Reducing the Dimensionality of Data with Neural Networks (2006)', url: 'https://www.science.org/doi/10.1126/science.1127647' }],
  },
  {
    id: '2011-watson', era: 'ml', year: '2011', icon: 'trophy',
    title: 'IBM Watson 夺冠《危险边缘》', sub: 'IBM Watson',
    summary: '机器在开放问答竞赛中击败人类冠军，展示自然语言问答能力。',
    story: '2011 年，IBM 的问答系统 Watson 在美国知识竞赛节目《Jeopardy!（危险边缘）》中击败两位人类冠军。Watson 需要理解富含双关与隐喻的自然语言问题，并在海量知识库中检索、打分、给出置信度最高的答案。它展示了「检索 + 推理 + 语言理解」组合的威力，也把认知计算带入商业视野。',
    tags: ['问答系统', 'NLP'],
    refs: [{ name: 'IBM Watson (Jeopardy!)', url: 'https://www.ibm.com/history/watson-jeopardy' }],
  },
  {
    id: '2012-alexnet', era: 'ml', year: '2012', icon: 'image',
    title: 'AlexNet 与深度学习革命', sub: 'Krizhevsky, Sutskever & Hinton',
    summary: 'GPU 训练的深度卷积网络横扫 ImageNet，深度学习进入爆发期。',
    story: '2012 年，Alex Krizhevsky、Ilya Sutskever 与 Geoffrey Hinton 的深度卷积神经网络 AlexNet 在 ImageNet 图像识别大赛中把错误率从约 26% 一举降到 15.3%，大幅领先传统方法。关键突破是「深度卷积 + GPU 并行训练 + ReLU/Dropout 等技术」。此后深度学习方法迅速席卷计算机视觉、语音、NLP 各领域，被称为「深度学习革命」的引爆点。',
    tags: ['计算机视觉', 'CNN', 'GPU'],
    refs: [{ name: 'ImageNet Classification with Deep Convolutional Neural Networks (2012)', url: 'https://proceedings.neurips.cc/paper/2012/hash/c399862d3b9d6b76c8436e924a68c45b-Abstract.html' }],
  },

  // ---------- 深度学习爆发 ----------
  {
    id: '2014-gan', era: 'dl', year: '2014', icon: 'sparkles',
    title: '生成对抗网络 GAN', sub: 'Ian Goodfellow 等',
    summary: '「生成器 vs 判别器」的对抗框架，让机器学会「创造」逼真内容。',
    story: 'Ian Goodfellow 等人提出生成对抗网络（GAN）：一个生成器负责造假、一个判别器负责辨真，二者互相博弈、共同进步。GAN 能生成以假乱真的图像、人脸、视频等，被 Yann LeCun 称为「机器学习近十年最有趣的想法」。它奠定了今天图像/视频生成技术（StyleGAN 等）的基础。',
    tags: ['生成模型', '对抗学习'],
    refs: [{ name: 'Generative Adversarial Nets (2014)', url: 'https://proceedings.neurips.cc/paper/2014/hash/5ca3e9b122f61f8f06494c97b1afccf3-Abstract.html' }],
  },
  {
    id: '2016-alphago', era: 'dl', year: '2016', icon: 'sigma',
    title: 'AlphaGo 击败李世石', sub: 'DeepMind',
    summary: '深度学习+强化学习攻克围棋，被视为 AI 里程碑。',
    story: '2016 年，Google DeepMind 的 AlphaGo 以 4:1 击败围棋世界冠军李世石。围棋的搜索空间远超国际象棋，无法靠暴力搜索穷举；AlphaGo 结合深度神经网络「策略网络 + 价值网络」与蒙特卡洛树搜索，学会「直觉式」判断。第 2 局的「第 37 手」被专家称为神来之笔。次年升级版 AlphaGo Zero 更是不依赖人类棋谱自学成才。',
    tags: ['强化学习', '围棋'],
    refs: [{ name: 'Mastering the game of Go with deep neural networks and tree search (Nature, 2016)', url: 'https://www.nature.com/articles/nature16961' }],
  },
  {
    id: '2017-transformer', era: 'dl', year: '2017', icon: 'workflow',
    title: 'Transformer 架构', sub: 'Vaswani 等（Google）',
    summary: '「注意力机制」取代循环结构，成为大模型时代的统一底座。',
    story: 'Google 团队在《Attention Is All You Need》中提出 Transformer，核心是「自注意力机制」：每个词都直接关注序列中所有其他词，并行计算、可捕捉长距离依赖，完全抛弃了 RNN 的顺序结构。此后几乎所有主流大模型（BERT、GPT、以及后来的多模态模型）都建立在 Transformer 之上，论文成为深度学习史上被引用最多的论文之一。',
    tags: ['注意力机制', 'NLP'],
    refs: [{ name: 'Attention Is All You Need (2017)', url: 'https://proceedings.neurips.cc/paper/2017/hash/3f5ee243547dee91fbd053c1c4a845aa-Abstract.html' }],
  },

  // ---------- 大模型与通用智能 ----------
  {
    id: '2018-gpt-bert', era: 'llm', year: '2018', icon: 'book-open',
    title: 'GPT 与 BERT', sub: 'OpenAI / Google',
    summary: '「预训练 + 微调」范式确立，语言模型进入规模化时代。',
    story: '2018 年，OpenAI 发布 GPT（生成式预训练 Transformer），Google 发布 BERT（双向编码器表示）。两者共同确立「在海量无标注文本上预训练，再针对下游任务微调」的范式：BERT 擅长理解、GPT 擅长生成。这一范式让语言模型从「为每个任务单独造模型」走向「一个底座通吃」，是大模型的直接前身。',
    tags: ['预训练', '语言模型'],
    refs: [
      { name: 'Improving Language Understanding by Generative Pre-Training (GPT, 2018)', url: 'https://cdn.openai.com/research-covers/language-unsupervised/language_understanding_paper.pdf' },
      { name: 'BERT: Pre-training of Deep Bidirectional Transformers (2018)', url: 'https://arxiv.org/abs/1810.04805' },
    ],
  },
  {
    id: '2020-gpt3', era: 'llm', year: '2020', icon: 'gauge',
    title: 'GPT-3 与少样本学习', sub: 'OpenAI',
    summary: '1750 亿参数，证明「规模即能力」与少样本/零样本学习。',
    story: 'OpenAI 发布拥有 1750 亿参数的 GPT-3，展示出「涌现能力」：无需针对任务微调，仅靠提示（few-shot prompting）就能完成翻译、写作、编程、问答等大量任务。论文《Language Models are Few-Shot Learners》提出「扩展定律（scaling law）」：模型越大、数据越多，能力越强。它把 AI 竞争从「算法创新」推入「算力与规模」时代。',
    tags: ['大模型', '涌现能力'],
    refs: [{ name: 'Language Models are Few-Shot Learners (GPT-3, 2020)', url: 'https://arxiv.org/abs/2005.14165' }],
  },
  {
    id: '2022-chatgpt', era: 'llm', year: '2022', icon: 'message-circle',
    title: 'ChatGPT 发布', sub: 'OpenAI',
    summary: '两个月用户破亿，生成式 AI 进入大众生活。',
    story: '2022 年 11 月 30 日，OpenAI 发布 ChatGPT——基于 GPT-3.5 并经过「人类反馈强化学习（RLHF）」对齐的对话式 AI。它能进行连贯的多轮对话、写代码、写文章，上线 5 天用户破百万、两个月破亿，成为史上增长最快的消费级应用之一，也引爆了全球范围的大模型竞赛与「生成式 AI」浪潮。',
    tags: ['对话 AI', 'RLHF'],
    refs: [{ name: 'Introducing ChatGPT (OpenAI, 2022)', url: 'https://openai.com/index/chatgpt/' }],
  },
  {
    id: '2023-gpt4', era: 'llm', year: '2023', icon: 'eye',
    title: 'GPT-4 与多模态', sub: 'OpenAI',
    summary: '走向多模态（文本+图像），推理与应试能力大幅跃升。',
    story: '2023 年 3 月，OpenAI 发布 GPT-4，首次把大模型的输入扩展到图像（多模态），并在美国律师资格、GRE 等多项考试中达到人类前 10% 水平。GPT-4 的发布标志大模型从「纯文本」走向「多模态」，也引发了对 AI 能力、安全与就业影响的广泛讨论，成为新一代应用（如编程助手、办公 AI）的底层引擎。',
    tags: ['多模态', 'GPT-4'],
    refs: [{ name: 'GPT-4 Technical Report (2023)', url: 'https://arxiv.org/abs/2303.08774' }],
  },
  {
    id: '2024-reasoning', era: 'llm', year: '2024', icon: 'brain',
    title: '推理模型 o1', sub: 'OpenAI',
    summary: '用「思考时间换答案质量」，大模型学会分步推理。',
    story: '2024 年 9 月，OpenAI 发布 o1 系列，引入「思维链强化学习」：模型在回答前先「思考」、生成内部推理步骤，用更多计算时间换取数学、编程、科学推理等复杂任务上的显著提升。o1 在数学奥林匹克、编程竞赛中达到接近顶尖人类选手的水平，标志大模型从「快速联想」向「深度推理」演进，掀起了推理模型（reasoning model）浪潮。',
    tags: ['推理模型', '思维链'],
    refs: [{ name: 'Learning to Reason with LLMs (OpenAI o1, 2024)', url: 'https://openai.com/index/learning-to-reason-with-llms/' }],
  },
  {
    id: '2025-agentic', era: 'llm', year: '2025', icon: 'rocket',
    title: '智能体与开源推理模型', sub: 'Agentic AI · DeepSeek R1 等',
    summary: 'AI 从「对话」走向「自主执行」，开源推理模型崛起。',
    story: '2025 年被称为「智能体（Agentic AI）元年」：大模型开始作为「智能体」自主规划、调用工具、执行多步任务（操作浏览器、写代码、处理工作流）。同时，DeepSeek 发布开源推理模型 R1，以远低于闭源模型的成本达到接近 o1 的推理水平，推动开源模型与「低成本高性能」路线崛起，也让「AI 能否自我迭代、是否逼近 AGI」成为核心议题。',
    tags: ['智能体', '开源', '推理'],
    refs: [{ name: 'DeepSeek-R1: Incentivizing Reasoning Capability in LLMs via Reinforcement Learning (2025)', url: 'https://arxiv.org/abs/2501.12948' }],
  },
];

// ---------- 金融投资发展史 ----------
const TL_FINANCE = {
  name: '金融投资发展史', sub: '从铸币到数字金融',
  eras: [
    { key: 'money', name: '货币与早期金融', range: '前600 — 1600', color: '#3ddc97' },
    { key: 'system', name: '现代金融体系', range: '1602 — 1900', color: '#5b8def' },
    { key: 'theory', name: '金融理论化', range: '1900 — 1970', color: '#7aa2f7' },
    { key: 'modern', name: '现代金融与危机', range: '1971 — 2008', color: '#9d8cff' },
    { key: 'digital', name: '数字金融时代', range: '2009 — 至今', color: '#b07cff' },
  ],
  milestones: [
    { id: 'f-600-lydia', era: 'money', year: '前600', icon: 'coins',
      title: '吕底亚铸币', sub: 'Lydia 王国',
      summary: '世界上最早的金属铸币，货币与交换经济的起点。',
      story: '约公元前 600 年，小亚细亚的吕底亚王国铸造了已知最早的金属货币——金银合金「琥珀金」币，并刻有面额。相比以物易物，标准化铸币让价值有了统一的度量与媒介，极大降低了交易成本，奠定了货币制度与金融活动的基础。',
      tags: ['货币', '交易'],
      refs: [{ name: 'Lydia — 最早铸币（大英博物馆）', url: 'https://www.britishmuseum.org/collection/term/x107777' }] },
    { id: 'f-1602-amsterdam', era: 'system', year: '1602', icon: 'landmark',
      title: '阿姆斯特丹证券交易所', sub: '荷兰东印度公司',
      summary: '世界上第一家证券交易所，股票与证券化由此诞生。',
      story: '1602 年荷兰东印度公司（VOC）成立，为分散远洋贸易风险首次向公众发行可转让股票，并在阿姆斯特丹形成世界上第一个持续交易的证券交易所。股票、债券、期货与「做空」等交易形式在此萌芽，现代证券市场的核心机制自此确立。',
      tags: ['股票', '交易所'],
      refs: [{ name: 'Amsterdam Stock Exchange — 最早证券交易所', url: 'https://en.wikipedia.org/wiki/Amsterdam_Stock_Exchange' }] },
    { id: 'f-1694-boe', era: 'system', year: '1694', icon: 'banknote',
      title: '英格兰银行成立', sub: '现代中央银行雏形',
      summary: '第一家现代中央银行，负责发钞与稳定金融。',
      story: '1694 年英格兰银行为筹措军费而成立，逐步承担起发行纸币、「银行的银行」与最后贷款人等职能，成为现代中央银行的制度范本。此后各国央行陆续建立，货币政策与金融稳定成为国家治理的核心工具。',
      tags: ['中央银行', '货币政策'],
      refs: [{ name: 'Bank of England — 历史（官网）', url: 'https://www.bankofengland.co.uk/about/history' }] },
    { id: 'f-1792-nyse', era: 'system', year: '1792', icon: 'trending-up',
      title: '纽交所与梧桐树协议', sub: '纽约证券交易所',
      summary: '现代证券交易制度确立，纽约成为全球金融中心。',
      story: '1792 年 24 名经纪人签署《梧桐树协议》，约定只在成员之间按固定佣金交易证券，后发展为纽约证券交易所（NYSE）。它以标准化、集中化的交易规则为全球证券市场树立了范式，也让纽约逐步取代阿姆斯特丹与伦敦成为全球金融中心。',
      tags: ['证券市场', '交易所'],
      refs: [{ name: 'New York Stock Exchange — 历史', url: 'https://en.wikipedia.org/wiki/New_York_Stock_Exchange' }] },
    { id: 'f-1900-bachelier', era: 'theory', year: '1900', icon: 'shuffle',
      title: 'Bachelier 随机游走', sub: '金融数学的起点',
      summary: '首次用随机过程描述股价，金融数学由此发端。',
      story: '法国数学家 Louis Bachelier 在博士论文《投机理论》中，用「布朗运动」（随机游走）刻画股价变化，并据此为期权定价。这一工作比爱因斯坦对布朗运动的物理描述早 5 年，被公认为金融数学与现代数理金融的开端。',
      tags: ['金融数学', '随机过程'],
      refs: [{ name: 'Louis Bachelier — Théorie de la spéculation (1900)', url: 'https://en.wikipedia.org/wiki/Louis_Bachelier' }] },
    { id: 'f-1952-mpt', era: 'theory', year: '1952', icon: 'scale',
      title: '现代投资组合理论', sub: 'Harry Markowitz',
      summary: '把「收益 vs 风险」量化，开创现代金融学。',
      story: 'Harry Markowitz 在《Portfolio Selection》中提出：投资不应只看单个资产的收益，而应通过分散化，在给定风险下最大化组合收益——即「不要把鸡蛋放在一个篮子里」。他首次用数学（均值-方差）量化收益与风险，成为现代金融学的奠基之作，并于 1990 年获诺贝尔经济学奖。',
      tags: ['投资组合', '风险'],
      refs: [{ name: 'Markowitz — Portfolio Selection (1952)', url: 'https://en.wikipedia.org/wiki/Harry_Markowitz' }] },
    { id: 'f-1973-bsm', era: 'theory', year: '1973', icon: 'sigma',
      title: 'Black-Scholes 期权定价', sub: 'Black & Scholes / Merton',
      summary: '给出期权定价的解析公式，衍生品市场爆发式增长。',
      story: 'Fischer Black、Myron Scholes 与 Robert Merton 提出 Black-Scholes 公式，用无套利原理与随机微积分推导出欧式期权的理论价格。它让复杂的衍生品有了可计算、可对冲的标准方法，直接推动了全球期权与衍生品市场的爆发，Scholes 与 Merton 因此获 1997 年诺贝尔奖。',
      tags: ['期权', '衍生品'],
      refs: [{ name: 'Black–Scholes model', url: 'https://en.wikipedia.org/wiki/Black%E2%80%93Scholes_model' }] },
    { id: 'f-2008-crisis', era: 'modern', year: '2008', icon: 'shield-alert',
      title: '全球金融危机', sub: '雷曼兄弟倒闭',
      summary: '次贷危机引爆全球金融海啸，催生全面金融监管改革。',
      story: '2008 年，由美国次贷（次级住房抵押贷款）泡沫破裂引发的金融危机全面爆发，9 月雷曼兄弟申请破产成为标志性事件，全球信贷市场冻结、经济陷入大衰退。危机暴露了金融创新过度、杠杆过高与监管缺失的问题，此后各国推动《多德-弗兰克法案》、巴塞尔 III 等系统性金融监管改革。',
      tags: ['金融危机', '监管'],
      refs: [{ name: 'Financial crisis of 2007–2008', url: 'https://en.wikipedia.org/wiki/Financial_crisis_of_2007%E2%80%932008' }] },
    { id: 'f-2009-bitcoin', era: 'digital', year: '2009', icon: 'bitcoin',
      title: '比特币与区块链', sub: '中本聪 (Satoshi Nakamoto)',
      summary: '去中心化数字货币诞生，开启数字金融新范式。',
      story: '2009 年，化名「中本聪」者发布了比特币白皮书并挖出创世区块。比特币用区块链（分布式账本 + 工作量证明共识）实现了不依赖任何中心机构的点对点电子现金，解决了「双重支付」难题。它开启了加密货币与数字资产时代，也让「去中心化信任」成为金融科技的核心议题。',
      tags: ['加密货币', '区块链'],
      refs: [{ name: 'Bitcoin: A Peer-to-Peer Electronic Cash System (2008)', url: 'https://bitcoin.org/bitcoin.pdf' }] },
    { id: 'f-2020-defi', era: 'digital', year: '2020', icon: 'repeat',
      title: 'DeFi 去中心化金融', sub: '智能合约金融',
      summary: '用智能合约重构借贷、交易等金融服务。',
      story: '2020 年前后，去中心化金融（DeFi）爆发：基于以太坊等公链的智能合约，用户无需银行或券商即可完成借贷、兑换、做市与衍生品交易。DeFi 号称「无许可、无需信任」地重构金融基础设施，但也带来智能合约漏洞、监管空白与高波动等风险，成为数字金融最激进的前沿实验。',
      tags: ['DeFi', '智能合约'],
      refs: [{ name: 'Decentralized finance', url: 'https://en.wikipedia.org/wiki/Decentralized_finance' }] },
  ],
};

// ---------- 心理学发展史 ----------
const TL_PSYCHOLOGY = {
  name: '心理学发展史', sub: '从哲学思辨到认知神经科学',
  eras: [
    { key: 'birth', name: '科学心理学奠基', range: '1879 — 1900', color: '#5b8def' },
    { key: 'behavior', name: '行为主义时代', range: '1900 — 1950', color: '#7aa2f7' },
    { key: 'cognitive', name: '认知革命', range: '1950 — 1980', color: '#9d8cff' },
    { key: 'modern', name: '当代心理学', range: '1990 — 至今', color: '#b07cff' },
  ],
  milestones: [
    { id: 'p-1879-wundt', era: 'birth', year: '1879', icon: 'flask-conical',
      title: '首个心理学实验室', sub: 'Wilhelm Wundt',
      summary: '心理学从哲学思辨转向实验科学，学科正式诞生。',
      story: '1879 年，德国学者 Wilhelm Wundt 在莱比锡大学建立了世界上第一个心理学实验室，用内省法系统地研究意识的基本元素。这一事件被普遍视为「科学心理学诞生」的标志：心理学从此不再只是哲学的一个分支，而成为一门用实验方法检验假设的独立科学。',
      tags: ['科学心理学', '实验'],
      refs: [{ name: 'Wilhelm Wundt', url: 'https://en.wikipedia.org/wiki/Wilhelm_Wundt' }] },
    { id: 'p-1890-james', era: 'birth', year: '1890', icon: 'book-open',
      title: '《心理学原理》', sub: 'William James',
      summary: '功能主义代表作，关注心理的「用途」与适应功能。',
      story: '美国心理学之父 William James 出版《心理学原理》，提出意识是连续流动的「意识流」，主张研究心理活动的功能——即它如何帮助有机体适应环境，而非只拆解其结构。这一「功能主义」视角奠定了美国实用主义心理学传统，影响深远。',
      tags: ['功能主义', '意识流'],
      refs: [{ name: 'The Principles of Psychology (1890)', url: 'https://en.wikipedia.org/wiki/The_Principles_of_Psychology' }] },
    { id: 'p-1900-freud', era: 'birth', year: '1900', icon: 'brain',
      title: '《梦的解析》', sub: 'Sigmund Freud',
      summary: '精神分析诞生，提出潜意识与人格结构。',
      story: 'Sigmund Freud 出版《梦的解析》，提出梦是「通往潜意识的捷径」，并逐步发展出本我/自我/超我的人格结构、防御机制与自由联想疗法。精神分析第一次把「潜意识」「童年经验」引入对人类行为的解释，深刻影响了心理学、精神病学乃至整个西方文化。',
      tags: ['精神分析', '潜意识'],
      refs: [{ name: 'The Interpretation of Dreams (1900)', url: 'https://en.wikipedia.org/wiki/The_Interpretation_of_Dreams' }] },
    { id: 'p-1913-behaviorism', era: 'behavior', year: '1913', icon: 'eye',
      title: '行为主义宣言', sub: 'John B. Watson',
      summary: '心理学只研究可观察行为，追求「可预测、可控制」。',
      story: 'John B. Watson 发表《Psychology as the Behaviorist Views It》，主张心理学应抛弃无法客观观察的「意识」「内省」，只研究可观测、可测量的行为，以「刺激-反应」为核心。行为主义使心理学走向严格的实验化与客观化，统治美国心理学近半个世纪。',
      tags: ['行为主义', '刺激反应'],
      refs: [{ name: 'Psychology as the Behaviorist Views It (1913)', url: 'https://en.wikipedia.org/wiki/Behaviorism' }] },
    { id: 'p-1927-pavlov', era: 'behavior', year: '1927', icon: 'activity',
      title: '经典条件反射', sub: 'Ivan Pavlov',
      summary: '「巴甫洛夫的狗」揭示学习的基本机制。',
      story: '俄国生理学家 Ivan Pavlov 在研究消化时发现：狗在铃声与食物反复配对后，仅凭铃声就会分泌唾液。这种「经典条件反射」揭示了刺激之间建立联结的学习规律，为理解情绪、恐惧与成瘾提供了实验模型，Pavlov 因此获 1904 年诺贝尔奖。',
      tags: ['条件反射', '学习'],
      refs: [{ name: 'Classical conditioning — Pavlov', url: 'https://en.wikipedia.org/wiki/Classical_conditioning' }] },
    { id: 'p-1938-skinner', era: 'behavior', year: '1938', icon: 'zap',
      title: '操作性条件反射', sub: 'B. F. Skinner',
      summary: '行为的后果塑造行为，为强化学习奠定心理学基础。',
      story: 'B. F. Skinner 在《The Behavior of Organisms》中提出「操作性条件反射」：行为之后若跟随强化（奖励）则频率增加，若跟随惩罚则减少。他的「斯金纳箱」实验系统化了强化与消退规律，这一思想后来直接启发了人工智能中的「强化学习」算法。',
      tags: ['强化', '行为塑造'],
      refs: [{ name: 'Operant conditioning — Skinner', url: 'https://en.wikipedia.org/wiki/Operant_conditioning' }] },
    { id: 'p-1956-cognitive', era: 'cognitive', year: '1956', icon: 'network',
      title: '认知革命', sub: 'Miller 等',
      summary: '「神奇数字 7±2」——把「心」重新请回心理学。',
      story: '1956 年 George Miller 发表《神奇数字 7±2》，揭示工作记忆容量的有限性，并主张用「信息加工」的视角理解心智；同年人工智能与认知科学的相关会议召开。认知革命批判行为主义「无视内部心理过程」的局限，把记忆、注意、语言等重新纳入研究，心理学从「研究行为」转向「研究心智」。',
      tags: ['认知革命', '信息加工'],
      refs: [{ name: 'The Magical Number Seven (1956)', url: 'https://en.wikipedia.org/wiki/The_Magical_Number_Seven,_Plus_or_Minus_Two' }] },
    { id: 'p-1967-neisser', era: 'cognitive', year: '1967', icon: 'brain-circuit',
      title: '《认知心理学》', sub: 'Ulric Neisser',
      summary: '「认知心理学」正式命名，确立学科框架。',
      story: 'Ulric Neisser 出版《认知心理学》，第一次系统地把这门学科命名为「认知心理学」，并整合了知觉、注意、记忆、思维等主题。此书成为认知心理学的「纲领性宣言」，标志认知取向取代行为主义成为主流，也为后来的认知神经科学铺平道路。',
      tags: ['认知心理学', '心智'],
      refs: [{ name: 'Cognitive Psychology (Neisser, 1967)', url: 'https://en.wikipedia.org/wiki/Ulric_Neisser' }] },
    { id: 'p-1971-prison', era: 'cognitive', year: '1971', icon: 'users',
      title: '斯坦福监狱实验', sub: 'Philip Zimbardo',
      summary: '情境的力量远超个体性格，社会心理学经典（亦有争议）。',
      story: 'Philip Zimbardo 招募志愿者随机扮演「狱警」与「囚犯」，原计划两周的实验因角色迅速走向虐待与崩溃而在 6 天后中止。它（尽管后来在方法论上备受争议）极大地影响了人们对「情境与角色如何塑造行为」的理解，成为社会心理学最著名的研究之一。',
      tags: ['社会心理学', '情境'],
      refs: [{ name: 'Stanford prison experiment', url: 'https://en.wikipedia.org/wiki/Stanford_prison_experiment' }] },
    { id: 'p-1998-positive', era: 'modern', year: '1998', icon: 'smile',
      title: '积极心理学', sub: 'Martin Seligman',
      summary: '从「治病」转向「研究幸福与优势」。',
      story: '1998 年，Martin Seligman 当选美国心理学会主席后发起「积极心理学」运动，主张心理学不应只研究心理疾病，也应研究幸福、优势、美德与有意义的生活。积极心理学推动了对幸福感、复原力、心流等主题的系统研究，并深刻影响了教育、职场与心理健康实践。',
      tags: ['积极心理学', '幸福'],
      refs: [{ name: 'Positive psychology', url: 'https://en.wikipedia.org/wiki/Positive_psychology' }] },
    { id: 'p-2002-kahneman', era: 'modern', year: '2002', icon: 'scale',
      title: '卡尼曼获诺奖', sub: 'Daniel Kahneman',
      summary: '前景理论与判断偏差，奠定行为经济学。',
      story: 'Daniel Kahneman 凭借与 Amos Tversky 共同提出的「前景理论」等关于判断与决策偏差的研究，获 2002 年诺贝尔经济学奖。他们系统揭示了人类决策中系统性的非理性（损失厌恶、框架效应、启发式偏差），把心理学引入经济学，催生了行为经济学这一新领域。',
      tags: ['行为经济学', '决策偏差'],
      refs: [{ name: 'Prospect theory — Kahneman & Tversky', url: 'https://en.wikipedia.org/wiki/Prospect_theory' }] },
  ],
};

// ---------- 哲学发展史 ----------
const TL_PHILOSOPHY = {
  name: '哲学发展史', sub: '从古希腊到当代',
  eras: [
    { key: 'greek', name: '古希腊哲学', range: '前5世纪 — 前4世纪', color: '#3ddc97' },
    { key: 'modern', name: '近代哲学', range: '17世纪 — 18世纪', color: '#5b8def' },
    { key: 'german', name: '德国观念论', range: '1781 — 1882', color: '#9d8cff' },
    { key: 'contemp', name: '现当代哲学', range: '1900 — 至今', color: '#b07cff' },
  ],
  milestones: [
    { id: 'ph-469-socrates', era: 'greek', year: '前469', icon: 'landmark',
      title: '苏格拉底', sub: '哲学的伦理转向',
      summary: '把哲学从「自然」拉回「人」，用追问催生智慧。',
      story: '苏格拉底把哲学的关注点从自然宇宙转向人的道德与生活，以「苏格拉底式反诘法」不断追问「什么是正义、什么是美德」。他「自知其无知」的谦逊与「未经审视的人生不值得过」的主张，奠定了西方哲学以理性审视人生的根本精神。',
      tags: ['伦理学', '辩证法'],
      refs: [{ name: 'Socrates', url: 'https://en.wikipedia.org/wiki/Socrates' }] },
    { id: 'ph-380-plato', era: 'greek', year: '前380', icon: 'book-open',
      title: '柏拉图《理想国》', sub: '理念论',
      summary: '提出「理念世界」与理想城邦，影响西方思想两千年。',
      story: '柏拉图在《理想国》中提出「理念论」：感官世界只是永恒「理念」的不完美摹本，并借「洞穴之喻」说明知识的上升过程。他还构想了由「哲学王」治理的理想城邦，系统讨论了正义、教育与灵魂。怀特海曾说「西方哲学史不过是柏拉图的一系列脚注」。',
      tags: ['理念论', '政治哲学'],
      refs: [{ name: 'Republic (Plato)', url: 'https://en.wikipedia.org/wiki/Republic_(Plato)' }] },
    { id: 'ph-350-aristotle', era: 'greek', year: '前350', icon: 'scale',
      title: '亚里士多德', sub: '逻辑学与形而上学的奠基',
      summary: '创立形式逻辑，搭建起百科全书式的知识体系。',
      story: '亚里士多德创立了形式逻辑（三段论），并系统论述了形而上学、伦理学、政治学、生物学等几乎所有当时的知识领域。他「吾爱吾师，吾更爱真理」的态度与经验主义倾向，为西方科学与哲学提供了基本概念框架与方法论，影响长达两千年。',
      tags: ['逻辑学', '形而上学'],
      refs: [{ name: 'Aristotle', url: 'https://en.wikipedia.org/wiki/Aristotle' }] },
    { id: 'ph-1641-descartes', era: 'modern', year: '1641', icon: 'lightbulb',
      title: '笛卡尔《第一哲学沉思》', sub: '近代哲学的开端',
      summary: '「我思故我在」——以理性重建知识的大厦。',
      story: 'René Descartes 在《第一哲学沉思集》中采用「普遍怀疑」的方法，最终找到不可怀疑的基点「我思故我在（Cogito, ergo sum）」，并以此确立心物二元论与理性主义传统。他标志着近代哲学从「权威与信仰」转向「以理性与主体为出发点」，被称为近代哲学之父。',
      tags: ['理性主义', '怀疑论'],
      refs: [{ name: 'Meditations on First Philosophy', url: 'https://en.wikipedia.org/wiki/Meditations_on_First_Philosophy' }] },
    { id: 'ph-1690-locke', era: 'modern', year: '1690', icon: 'feather',
      title: '洛克《人类理解论》', sub: '经验主义',
      summary: '「心灵如白纸」，知识来自经验。',
      story: 'John Locke 在《人类理解论》中提出「白板说（tabula rasa）」：人的心灵起初如一张白纸，一切知识都来自感觉与反思的经验。这一经验主义立场与笛卡尔的「天赋观念」针锋相对，深刻影响了后来的启蒙运动、认识论与政治哲学（如自然权利、社会契约）。',
      tags: ['经验主义', '认识论'],
      refs: [{ name: 'An Essay Concerning Human Understanding', url: 'https://en.wikipedia.org/wiki/An_Essay_Concerning_Human_Understanding' }] },
    { id: 'ph-1781-kant', era: 'german', year: '1781', icon: 'compass',
      title: '康德《纯粹理性批判》', sub: '「哥白尼式革命」',
      summary: '调和理性与经验，确立「人如何可能认识世界」。',
      story: 'Immanuel Kant 在《纯粹理性批判》中发动了哲学上的「哥白尼式革命」：不是认识去符合对象，而是对象（现象）要符合认识主体的先天形式（时间、空间、范畴）。他由此区分「现象」与「物自体」，既划定了理性的边界，又为科学知识的普遍有效性奠基，成为近代哲学的高峰。',
      tags: ['认识论', '先验'],
      refs: [{ name: 'Critique of Pure Reason', url: 'https://en.wikipedia.org/wiki/Critique_of_Pure_Reason' }] },
    { id: 'ph-1807-hegel', era: 'german', year: '1807', icon: 'workflow',
      title: '黑格尔《精神现象学》', sub: '辩证法',
      summary: '正-反-合：精神在矛盾中自我展开。',
      story: 'G. W. F. Hegel 在《精神现象学》中提出「辩证法」：思想与历史通过「正题—反题—合题」的矛盾运动不断扬弃、上升，最终趋向「绝对精神」。他把历史理解为理性的展开过程，其宏大体系深刻影响了马克思、存在主义及后世几乎所有社会理论。',
      tags: ['辩证法', '德国观念论'],
      refs: [{ name: 'The Phenomenology of Spirit', url: 'https://en.wikipedia.org/wiki/The_Phenomenology_of_Spirit' }] },
    { id: 'ph-1882-nietzsche', era: 'german', year: '1882', icon: 'zap',
      title: '尼采「上帝已死」', sub: '重估一切价值',
      summary: '宣告传统价值根基的瓦解，呼唤「超人」与自我创造。',
      story: 'Friedrich Nietzsche 在《快乐的科学》中借疯人之口喊出「上帝已死」，意指西方以基督教为核心的传统价值与形而上学根基已经崩塌。他提出「重估一切价值」「权力意志」与「超人」理想，主张人应直面虚无、自我创造价值，深刻影响了存在主义与后现代思想。',
      tags: ['虚无主义', '价值重估'],
      refs: [{ name: 'Friedrich Nietzsche', url: 'https://en.wikipedia.org/wiki/Friedrich_Nietzsche' }] },
    { id: 'ph-1900-husserl', era: 'contemp', year: '1900', icon: 'eye',
      title: '胡塞尔现象学', sub: '回到事情本身',
      summary: '悬置预设，直接描述意识经验，成为欧陆哲学主流方法。',
      story: 'Edmund Husserl 在《逻辑研究》中开创「现象学」：通过「悬置（epoché）」把关于外部世界的预设括起来，直接描述意识如何意向性地构成对象，主张「回到事情本身」。现象学成为 20 世纪欧陆哲学（海德格尔、萨特、梅洛-庞蒂等）的共同方法论起点。',
      tags: ['现象学', '意识'],
      refs: [{ name: 'Edmund Husserl — Phenomenology', url: 'https://en.wikipedia.org/wiki/Edmund_Husserl' }] },
    { id: 'ph-1921-wittgenstein', era: 'contemp', year: '1921', icon: 'quote',
      title: '维特根斯坦《逻辑哲学论》', sub: '分析哲学的奠基',
      summary: '「语言的界限即世界的界限」，哲学转向语言分析。',
      story: 'Ludwig Wittgenstein 在《逻辑哲学论》中提出「图像论」：命题是事实的逻辑图像，并断言「凡不可说的，必须保持沉默」。这一高度凝练的著作奠定了分析哲学「通过澄清语言来澄清思想」的基本进路；他后期的《哲学研究》又提出「语言游戏」，两次深刻改写了 20 世纪哲学的面貌。',
      tags: ['分析哲学', '语言'],
      refs: [{ name: 'Tractatus Logico-Philosophicus', url: 'https://en.wikipedia.org/wiki/Tractatus_Logico-Philosophicus' }] },
    { id: 'ph-1927-heidegger', era: 'contemp', year: '1927', icon: 'clock',
      title: '海德格尔《存在与时间》', sub: '存在主义',
      summary: '追问「存在」本身，人的存在是「在世之在」。',
      story: 'Martin Heidegger 在《存在与时间》中重提被遗忘的「存在」问题，分析「此在（Dasein）」如何在世界中操心、沉沦、走向死亡，提出「向死而生」。这一存在论分析为萨特等人的存在主义铺平了道路，是 20 世纪欧陆哲学最重要的著作之一。',
      tags: ['存在主义', '存在论'],
      refs: [{ name: 'Being and Time', url: 'https://en.wikipedia.org/wiki/Being_and_Time' }] },
    { id: 'ph-1971-rawls', era: 'contemp', year: '1971', icon: 'scale',
      title: '罗尔斯《正义论》', sub: '政治哲学的复兴',
      summary: '「无知之幕」与作为公平的正义。',
      story: 'John Rawls 在《正义论》中提出「原初状态」与「无知之幕」的思想实验：在不知道自身地位的情况下，理性人会选择两条正义原则——平等的自由与有利于最不利者的差别原则。此书使规范政治哲学在沉寂数十年后重新繁荣，成为当代政治哲学的基石。',
      tags: ['正义论', '政治哲学'],
      refs: [{ name: 'A Theory of Justice', url: 'https://en.wikipedia.org/wiki/A_Theory_of_Justice' }] },
  ],
};

// ---------- 数学发展史 ----------
const TL_MATH = {
  name: '数学发展史', sub: '从《几何原本》到现代数学',
  eras: [
    { key: 'ancient', name: '古代数学', range: '前6世纪 — 前3世纪', color: '#3ddc97' },
    { key: 'classical', name: '近代数学', range: '1637 — 1854', color: '#5b8def' },
    { key: 'modern', name: '现代数学', range: '1874 — 1900', color: '#7aa2f7' },
    { key: 'logic', name: '数理逻辑与基础', range: '1900 — 1936', color: '#9d8cff' },
    { key: 'contemp', name: '当代重大突破', range: '1950 — 至今', color: '#b07cff' },
  ],
  milestones: [
    { id: 'm-530-pythagoras', era: 'ancient', year: '前530', icon: 'triangle',
      title: '毕达哥拉斯定理', sub: '勾股定理',
      summary: '「数即万物」，几何与数的统一。',
      story: '毕达哥拉斯学派证明了「直角三角形两直角边平方和等于斜边平方」这一最著名的数学定理，并信奉「数是万物的本原」。该定理在测量、天文与后世无数数学分支中不可或缺，是人类最早的系统化数学证明之一，也揭示了无理数（如 √2）的存在。',
      tags: ['几何', '数论'],
      refs: [{ name: 'Pythagorean theorem', url: 'https://en.wikipedia.org/wiki/Pythagorean_theorem' }] },
    { id: 'm-300-euclid', era: 'ancient', year: '前300', icon: 'book-open',
      title: '欧几里得《几何原本》', sub: '公理化方法',
      summary: '从 5 条公设推出整个几何体系，公理化范式的源头。',
      story: '欧几里得在《几何原本》中，从少数自明的公设与公理出发，用严格演绎推出数百条几何命题，建立了人类历史上第一个完整的公理化体系。它统治几何学近两千年，其「公理—定义—定理—证明」的方法也成为此后所有数学乃至科学理论的范本。',
      tags: ['几何', '公理化'],
      refs: [{ name: 'Euclid\'s Elements', url: 'https://en.wikipedia.org/wiki/Euclid%27s_Elements' }] },
    { id: 'm-250-archimedes', era: 'ancient', year: '前250', icon: 'sigma',
      title: '阿基米德', sub: '穷竭法',
      summary: '用「穷竭法」逼近面积体积，微积分思想的先声。',
      story: '阿基米德用「穷竭法」——不断用内接与外切多边形逼近——精确计算了圆的面积、球体体积与圆周率范围，还提出浮力定律与杠杆原理。他的逼近与极限思想被认为是两千年后微积分发明的思想先声，被高斯、牛顿等人尊为古代最伟大的数学家之一。',
      tags: ['穷竭法', '极限'],
      refs: [{ name: 'Archimedes', url: 'https://en.wikipedia.org/wiki/Archimedes' }] },
    { id: 'm-1637-analytic', era: 'classical', year: '1637', icon: 'axis-3d',
      title: '笛卡尔解析几何', sub: '数与形的统一',
      summary: '用坐标系把几何问题转化为代数方程。',
      story: 'René Descartes 在《几何学》中引入坐标系，用代数方程描述几何曲线，实现了「数与形」的统一。解析几何使几何问题可以代数化地求解，为微积分的诞生提供了必要工具，也开启了近代数学「用代数方法研究几何」的新纪元。',
      tags: ['解析几何', '坐标'],
      refs: [{ name: 'Analytic geometry — Descartes', url: 'https://en.wikipedia.org/wiki/Analytic_geometry' }] },
    { id: 'm-1684-calculus', era: 'classical', year: '1684', icon: 'infinity',
      title: '微积分诞生', sub: 'Newton & Leibniz',
      summary: '用「无穷小」刻画变化与累积，近代科学的数学语言。',
      story: '17 世纪后期，牛顿与莱布尼茨各自独立发明了微积分——用微分刻画瞬时变化率、用积分刻画累积量，并揭示了二者互逆的「微积分基本定理」。微积分成为物理学与工程的通用语言，直接支撑了经典力学与整个近代科学体系，莱布尼茨的符号至今沿用。',
      tags: ['微积分', '分析'],
      refs: [{ name: 'Calculus — Newton & Leibniz', url: 'https://en.wikipedia.org/wiki/Calculus' }] },
    { id: 'm-1820-noneuclid', era: 'classical', year: '1820s', icon: 'compass',
      title: '非欧几何', sub: 'Gauss / Bolyai / Lobachevsky',
      summary: '平行公设的独立，打破两千年的几何唯一性。',
      story: '19 世纪初，高斯、鲍耶与罗巴切夫斯基各自发现：否定欧几里得「平行公设」也能得到自洽的「非欧几何」。这一发现打破了「欧氏几何是唯一真理」的千年信念，表明几何体系可以是多种多样的，为后来黎曼几何与广义相对论铺平了道路。',
      tags: ['非欧几何', '几何'],
      refs: [{ name: 'Non-Euclidean geometry', url: 'https://en.wikipedia.org/wiki/Non-Euclidean_geometry' }] },
    { id: 'm-1854-riemann', era: 'classical', year: '1854', icon: 'globe',
      title: '黎曼几何', sub: 'Bernhard Riemann',
      summary: '弯曲空间的一般理论，成为广义相对论的数学基础。',
      story: 'Bernhard Riemann 在就职演讲《论作为几何基础的假设》中提出「黎曼几何」——研究任意维弯曲空间的一般框架，用度量张量描述空间的曲率。半个多世纪后，爱因斯坦正是用黎曼几何的语言构建了广义相对论，把引力解释为时空的弯曲。',
      tags: ['微分几何', '曲率'],
      refs: [{ name: 'Riemannian geometry', url: 'https://en.wikipedia.org/wiki/Riemannian_geometry' }] },
    { id: 'm-1874-cantor', era: 'modern', year: '1874', icon: 'braces',
      title: '康托尔集合论', sub: '无穷的等级',
      summary: '严格刻画「无穷」，发现存在不同大小的无穷。',
      story: 'Georg Cantor 创立集合论，用「一一对应」严格比较无穷集合的大小，证明实数比自然数「更多」（不可数），并引入超限序数等概念，建立了「无穷的等级」。集合论虽因「罗素悖论」等引发基础危机，但最终成为整个现代数学的统一语言。',
      tags: ['集合论', '无穷'],
      refs: [{ name: 'Georg Cantor — Set theory', url: 'https://en.wikipedia.org/wiki/Georg_Cantor' }] },
    { id: 'm-1900-hilbert', era: 'logic', year: '1900', icon: 'list',
      title: '希尔伯特 23 问题', sub: '指引 20 世纪数学',
      summary: '一张问题清单，规划了 20 世纪数学的议程。',
      story: '1900 年，David Hilbert 在巴黎国际数学家大会上提出 23 个未解难题，涵盖数学基础、数论、代数、几何等领域。这些问题深刻塑造了 20 世纪数学的研究方向——哥德尔、科恩等人对其中基础问题的解答更彻底改变了数学哲学，至今仍有若干问题悬而未决。',
      tags: ['数学问题', '希尔伯特'],
      refs: [{ name: 'Hilbert\'s problems', url: 'https://en.wikipedia.org/wiki/Hilbert%27s_problems' }] },
    { id: 'm-1931-godel', era: 'logic', year: '1931', icon: 'shield-alert',
      title: '哥德尔不完备定理', sub: 'Kurt Gödel',
      summary: '任何足够强的形式系统都存在不可判定命题。',
      story: 'Kurt Gödel 证明：任何足以表达算术的一致形式系统，都必然存在「既不能证明也不能否证」的真命题（第一不完备定理），且系统无法证明自身的一致性（第二定理）。这一结果宣告了希尔伯特「把数学完全公理化、形式化」纲领的失败，深刻改变了数学与逻辑的基础观念。',
      tags: ['数理逻辑', '不完备'],
      refs: [{ name: 'Gödel\'s incompleteness theorems', url: 'https://en.wikipedia.org/wiki/G%C3%B6del%27s_incompleteness_theorems' }] },
    { id: 'm-1936-turing', era: 'logic', year: '1936', icon: 'cpu',
      title: '图灵机', sub: 'Alan Turing',
      summary: '用抽象机器定义「可计算」，计算机科学的理论奠基。',
      story: 'Alan Turing 在《论可计算数》中提出「图灵机」这一抽象计算模型，并用「停机问题」证明存在不可计算的函数。图灵机用最简单的形式精确刻画了「什么是可计算的」，成为计算机科学与可计算性理论的理论基石，也间接催生了现代计算机。',
      tags: ['可计算性', '图灵机'],
      refs: [{ name: 'Turing machine', url: 'https://en.wikipedia.org/wiki/Turing_machine' }] },
    { id: 'm-1994-fermat', era: 'contemp', year: '1994', icon: 'puzzle',
      title: '费马大定理得证', sub: 'Andrew Wiles',
      summary: '攻克 358 年未解的猜想。',
      story: '1637 年费马在书页边写下「n>2 时 xⁿ+yⁿ=zⁿ 无正整数解」，却称「页边太窄写不下证明」。这一猜想困惑了数学家 358 年，直到 1994 年 Andrew Wiles 综合数论、椭圆曲线与模形式等现代工具最终证明。1995 年论文正式发表，被誉为 20 世纪最伟大的数学成就之一。',
      tags: ['数论', '椭圆曲线'],
      refs: [{ name: 'Fermat\'s Last Theorem — Wiles', url: 'https://en.wikipedia.org/wiki/Fermat%27s_Last_Theorem' }] },
    { id: 'm-2003-poincare', era: 'contemp', year: '2003', icon: 'trophy',
      title: '庞加莱猜想得证', sub: 'Grigori Perelman',
      summary: '用「几何化」攻克百年难题，唯一被解决的千禧难题。',
      story: '1904 年庞加莱猜想：「每个单连通的三维闭流形都同胚于三维球面」。2002-2003 年，俄罗斯数学家 Grigori Perelman 用「里奇流」证明了更一般的瑟斯顿几何化猜想，从而解决了庞加莱猜想——它是克雷数学研究所七大千禧难题中首个（至今唯一）被解决的。Perelman 拒绝了菲尔兹奖与百万美元奖金。',
      tags: ['拓扑学', '千禧难题'],
      refs: [{ name: 'Poincaré conjecture', url: 'https://en.wikipedia.org/wiki/Poincar%C3%A9_conjecture' }] },
  ],
};

// ---------- 信息检索发展史 ----------
const TL_RETRIEVAL = {
  name: '信息检索发展史', sub: '从倒排索引到生成式检索',
  eras: [
    { key: 'early', name: '早期信息组织', range: '1945 — 1970', color: '#5b8def' },
    { key: 'classical', name: '经典检索模型', range: '1970 — 1990', color: '#7aa2f7' },
    { key: 'web', name: '网页搜索时代', range: '1990 — 2010', color: '#9d8cff' },
    { key: 'neural', name: '神经与语义检索', range: '2013 — 至今', color: '#b07cff' },
  ],
  milestones: [
    { id: 'r-1945-memex', era: 'early', year: '1945', icon: 'file-search',
      title: 'Memex 构想', sub: 'Vannevar Bush',
      summary: '《As We May Think》提出超文本与信息关联的愿景。',
      story: 'Vannevar Bush 在《As We May Think》中构想了一台名为「Memex」的个人信息机器，可用「联想索引」把文档按语义关联起来、随时检索。这一设想被普遍视为超文本、万维网与现代信息检索的思想源头，深刻影响了 Engelbart、Nelson 等人。',
      tags: ['超文本', '信息组织'],
      refs: [{ name: 'As We May Think (1945)', url: 'https://en.wikipedia.org/wiki/As_We_May_Think' }] },
    { id: 'r-1960-inverted', era: 'early', year: '1960s', icon: 'list-tree',
      title: '倒排索引与布尔检索', sub: '检索系统奠基',
      summary: '「词 → 文档列表」的倒排索引，让全文检索成为可能。',
      story: '20 世纪 60 年代起，倒排索引（从「词」快速定位到包含它的文档列表）与布尔逻辑检索（AND/OR/NOT）成为信息检索系统的标准技术。倒排索引至今仍是几乎所有搜索引擎与数据库全文检索的底层数据结构，奠定了「关键词匹配」式检索的基础。',
      tags: ['倒排索引', '布尔检索'],
      refs: [{ name: 'Inverted index', url: 'https://en.wikipedia.org/wiki/Inverted_index' }] },
    { id: 'r-1971-vsm', era: 'classical', year: '1971', icon: 'network',
      title: '向量空间模型', sub: 'Gerard Salton (SMART)',
      summary: '把文档与查询表示为向量，用余弦相似度排序。',
      story: 'Gerard Salton 在 SMART 系统中提出「向量空间模型」：把文档与查询都表示为高维词向量，用余弦相似度衡量相关性并排序。它让检索从「精确匹配」走向「相似度排序」，并支持词权重（TF-IDF），成为信息检索由「布尔」转向「排名」的标志。',
      tags: ['向量空间', 'TF-IDF'],
      refs: [{ name: 'Vector space model — Salton', url: 'https://en.wikipedia.org/wiki/Vector_space_model' }] },
    { id: 'r-1976-prob', era: 'classical', year: '1976', icon: 'sigma',
      title: '概率检索模型', sub: 'Robertson & Sparck Jones',
      summary: '用概率框架排序相关文档，BM25 的理论前身。',
      story: 'Stephen Robertson 与 Karen Spärck Jones 提出「概率排序原理」与二元独立模型，主张按文档与查询相关的概率对结果排序，并引入「词项频率」与「逆文档频率」的加权思想。这一概率框架后来发展出著名的 BM25 排序函数。',
      tags: ['概率模型', '相关性'],
      refs: [{ name: 'Probabilistic relevance model', url: 'https://en.wikipedia.org/wiki/Probabilistic_relevance_model' }] },
    { id: 'r-1994-bm25', era: 'classical', year: '1994', icon: 'gauge',
      title: 'BM25', sub: '经典排序函数',
      summary: '最强「词法」排序函数，统治检索数十年。',
      story: 'BM25 由 Robertson 等人于 1994 年提出，综合考虑词频、逆文档频率与文档长度归一化，是向量空间与概率模型的集大成者。它以简单、稳健、无需训练著称，几十年里一直是搜索引擎与开源检索库（如 Lucene/Elasticsearch 的默认相似度）的事实标准。',
      tags: ['排序函数', 'BM25'],
      refs: [{ name: 'Okapi BM25', url: 'https://en.wikipedia.org/wiki/Okapi_BM25' }] },
    { id: 'r-1998-pagerank', era: 'web', year: '1998', icon: 'search',
      title: 'Google PageRank', sub: 'Larry Page & Sergey Brin',
      summary: '用「链接」衡量网页重要性，网页搜索走向规模时代。',
      story: '1998 年，Larry Page 与 Sergey Brin 提出 PageRank：把网页间的超链接视为「投票」，用链接结构递归地计算每个网页的重要性，再结合内容相关性排序。PageRank 让 Google 在搜索结果质量上远超当时只靠关键词匹配的搜索引擎，奠定其霸主地位，也开启了「链接分析」这一检索新维度。',
      tags: ['链接分析', '网页搜索'],
      refs: [{ name: 'PageRank', url: 'https://en.wikipedia.org/wiki/PageRank' }] },
    { id: 'r-2013-word2vec', era: 'neural', year: '2013', icon: 'layers',
      title: 'word2vec', sub: 'Mikolov 等',
      summary: '词的分布式表示，让「语义相似」可以被计算。',
      story: 'Google 的 Tomas Mikolov 等人提出 word2vec，用浅层神经网络把词映射为稠密向量，使得语义相近的词在向量空间中彼此靠近（如「国王 - 男人 + 女人 ≈ 王后」）。词的分布式表示让机器第一次能「理解」语义相似性，成为神经检索与语义搜索的基础。',
      tags: ['词向量', '语义'],
      refs: [{ name: 'word2vec (2013)', url: 'https://arxiv.org/abs/1301.3781' }] },
    { id: 'r-2017-transformer', era: 'neural', year: '2017', icon: 'workflow',
      title: 'Transformer', sub: 'Vaswani 等',
      summary: '注意力机制取代循环结构，语义表征能力跃升。',
      story: 'Google 提出 Transformer，用「自注意力机制」并行捕捉序列中任意位置的依赖关系，抛弃了 RNN 的顺序结构。它生成的上下文相关表征远超传统词向量，为 BERT 等预训练模型铺平道路，成为现代语义检索与大模型共同的底层架构。',
      tags: ['注意力', '预训练'],
      refs: [{ name: 'Attention Is All You Need (2017)', url: 'https://arxiv.org/abs/1706.03762' }] },
    { id: 'r-2018-bert', era: 'neural', year: '2018', icon: 'brain-circuit',
      title: 'BERT', sub: 'Devlin 等 (Google)',
      summary: '双向预训练表征，让检索真正「读懂」语义。',
      story: 'Google 发布 BERT，通过「掩码语言模型」在大规模文本上双向预训练，得到深层的上下文语义表示。用 BERT 作为检索的编码器（或重排序器）后，系统能匹配「同义不同词」的查询与文档，语义检索质量大幅超越纯词法的 BM25。',
      tags: ['语义检索', '预训练'],
      refs: [{ name: 'BERT (2018)', url: 'https://arxiv.org/abs/1810.04805' }] },
    { id: 'r-2020-dpr', era: 'neural', year: '2020', icon: 'database',
      title: 'DPR 密集检索', sub: 'Facebook AI',
      summary: '「双塔」结构 + 向量索引，密集检索落地。',
      story: 'Facebook AI 提出 Dense Passage Retrieval（DPR）：用两个独立的编码器分别编码查询与文档段落，再以向量内积近似度检索，配合 FAISS 等向量索引。DPR 证明端到端训练的密集检索可在开放域问答中超过 BM25，标志着「向量检索 + 近似最近邻」成为主流范式，也带动了向量数据库的兴起。',
      tags: ['密集检索', '向量数据库'],
      refs: [{ name: 'Dense Passage Retrieval (2020)', url: 'https://arxiv.org/abs/2004.04906' }] },
    { id: 'r-2022-rag', era: 'neural', year: '2022', icon: 'bot',
      title: 'RAG 检索增强生成', sub: '大模型 + 检索',
      summary: '先检索真实资料，再让大模型生成，缓解「幻觉」。',
      story: '检索增强生成（RAG）把「信息检索」与「大语言模型生成」结合：先用检索系统找出相关文档，再把这些文档作为上下文交给大模型生成答案。RAG 让大模型能引用外部最新知识、显著降低凭空编造（幻觉），成为当下智能问答、企业知识库与 AI 助手的主流架构。',
      tags: ['RAG', '大模型'],
      refs: [{ name: 'Retrieval-Augmented Generation (2020)', url: 'https://arxiv.org/abs/2005.11401' }] },
  ],
};

// ---------- 脑科学发展史 ----------
const TL_BRAIN = {
  name: '脑科学发展史', sub: '从神经元学说到连接组',
  eras: [
    { key: 'neuron', name: '神经元学说', range: '1861 — 1906', color: '#5b8def' },
    { key: 'electro', name: '电生理与信号', range: '1924 — 1952', color: '#7aa2f7' },
    { key: 'cognitive', name: '认知与成像', range: '1973 — 1990', color: '#9d8cff' },
    { key: 'connectome', name: '连接组与脑计划', range: '2005 — 至今', color: '#b07cff' },
  ],
  milestones: [
    { id: 'b-1861-broca', era: 'neuron', year: '1861', icon: 'message-circle',
      title: 'Broca 语言区', sub: 'Paul Broca',
      summary: '首次定位脑功能，语言区与大脑左半球联系起来。',
      story: '法国医生 Paul Broca 通过一位只能说出「Tan」的患者，在其死后解剖发现左额叶病变，从而把语言产生功能定位到左脑额叶（今称「布洛卡区」）。这是脑功能定位的里程碑，开启了「特定脑区对应特定功能」的现代神经科学思路。',
      tags: ['功能定位', '语言'],
      refs: [{ name: 'Broca\'s area', url: 'https://en.wikipedia.org/wiki/Broca%27s_area' }] },
    { id: 'b-1906-neuron', era: 'neuron', year: '1906', icon: 'brain',
      title: '神经元学说', sub: 'Santiago Ramón y Cajal',
      summary: '证明神经元是独立的细胞单元，神经科学奠基。',
      story: '西班牙科学家 Santiago Ramón y Cajal 用高尔基染色法绘制了精美的神经组织图谱，证明神经系统由相互分离、以突触相连的独立神经元组成（「神经元学说」），而非连续的网状结构。他与高尔基同获 1906 年诺贝尔奖，Cajal 被称为「现代神经科学之父」。',
      tags: ['神经元', '突触'],
      refs: [{ name: 'Santiago Ramón y Cajal', url: 'https://en.wikipedia.org/wiki/Santiago_Ram%C3%B3n_y_Cajal' }] },
    { id: 'b-1924-eeg', era: 'electro', year: '1924', icon: 'activity',
      title: '脑电图 EEG', sub: 'Hans Berger',
      summary: '首次无创记录人脑电活动，脑活动可被实时测量。',
      story: '德国精神病学家 Hans Berger 首次在人头皮上记录到脑电波（EEG），并发现闭眼时出现的 α 波。脑电图第一次让研究者能够无创、实时地观察人脑的电活动，至今仍是诊断癫痫、研究睡眠与认知状态的基础工具。',
      tags: ['脑电图', '电生理'],
      refs: [{ name: 'Electroencephalography', url: 'https://en.wikipedia.org/wiki/Electroencephalography' }] },
    { id: 'b-1952-hh', era: 'electro', year: '1952', icon: 'zap',
      title: 'Hodgkin-Huxley 模型', sub: '动作电位的数学描述',
      summary: '用方程精确描述神经冲动，计算神经科学奠基。',
      story: 'Alan Hodgkin 与 Andrew Huxley 用鱿鱼巨轴突实验，建立了一组微分方程，精确描述动作电位（神经冲动）如何由钠、钾离子通道的开合产生和传播。这一工作首次把神经兴奋定量化，二人因此获 1963 年诺贝尔奖，也开启了「计算神经科学」。',
      tags: ['动作电位', '离子通道'],
      refs: [{ name: 'Hodgkin–Huxley model', url: 'https://en.wikipedia.org/wiki/Hodgkin%E2%80%93Huxley_model' }] },
    { id: 'b-1950-penfield', era: 'electro', year: '1950s', icon: 'scan-line',
      title: 'Penfield 皮层功能图', sub: 'Wilder Penfield',
      summary: '「体感/运动小人」——绘制大脑皮层功能地图。',
      story: '神经外科医生 Wilder Penfield 在清醒患者开颅手术中用电刺激大脑皮层，系统绘制了感觉与运动功能的定位图，并据此画出著名的「运动小人（homunculus）」。这一工作极大丰富了「脑功能分区」的知识，其分区图至今仍是神经科学教科书的经典。',
      tags: ['皮层定位', '体感'],
      refs: [{ name: 'Cortical homunculus', url: 'https://en.wikipedia.org/wiki/Cortical_homunculus' }] },
    { id: 'b-1973-ltp', era: 'cognitive', year: '1973', icon: 'network',
      title: '突触可塑性 LTP', sub: 'Bliss & Lømo',
      summary: '「记忆的细胞机制」——长时程增强被发现。',
      story: 'Terje Lømo 与 Tim Bliss 在海马体发现「长时程增强（LTP）」：高频刺激后突触传递效率会持久增强。LTP 因具有「活动依赖性」「持久性」「输入特异性」等记忆应有的特性，被广泛视为学习与记忆的细胞基础，成为研究记忆机制的核心范式。',
      tags: ['突触可塑性', '记忆'],
      refs: [{ name: 'Long-term potentiation', url: 'https://en.wikipedia.org/wiki/Long-term_potentiation' }] },
    { id: 'b-1990-fmri', era: 'cognitive', year: '1990s', icon: 'eye',
      title: 'fMRI 功能成像', sub: 'BOLD 信号',
      summary: '无创观察「活脑」活动，认知神经科学爆发。',
      story: '20 世纪 90 年代初，基于「血氧水平依赖（BOLD）」信号的功能磁共振成像（fMRI）问世：神经活动增强的区域血流量增加，可被磁共振捕捉。fMRI 让研究者能无创地「看见」健康人思考时哪些脑区被激活，直接催生了认知神经科学这一领域的繁荣。',
      tags: ['脑成像', '认知神经'],
      refs: [{ name: 'Functional magnetic resonance imaging', url: 'https://en.wikipedia.org/wiki/Functional_magnetic_resonance_imaging' }] },
    { id: 'b-1992-mirror', era: 'cognitive', year: '1990s', icon: 'sparkles',
      title: '镜像神经元', sub: 'Rizzolatti 等',
      summary: '「看到动作」与「执行动作」共用同一神经元。',
      story: '意大利神经科学家 Giacomo Rizzolatti 团队在猕猴脑中发现了「镜像神经元」：无论猴子自己做某个动作，还是看到别人做同样动作，该神经元都会被激活。镜像神经元被认为与理解他人意图、模仿学习乃至共情相关，是「社会脑」研究的热点（其在人脑中的作用仍有争议）。',
      tags: ['镜像神经元', '社会认知'],
      refs: [{ name: 'Mirror neuron', url: 'https://en.wikipedia.org/wiki/Mirror_neuron' }] },
    { id: 'b-2005-optogenetics', era: 'connectome', year: '2005', icon: 'lightbulb',
      title: '光遗传学', sub: 'Deisseroth / Boyden 等',
      summary: '用光精准操控特定神经元，神经调控革命。',
      story: 'Karl Deisseroth、Edward Boyden 等人于 2005 年实现「光遗传学」：把对光敏感的通道蛋白（channelrhodopsin）通过基因手段表达在特定神经元上，再用光照毫秒级地激活或抑制这些神经元。这一技术让研究者能精准「开关」特定神经回路，彻底改变了神经科学的因果研究方式。',
      tags: ['光遗传', '神经调控'],
      refs: [{ name: 'Optogenetics', url: 'https://en.wikipedia.org/wiki/Optogenetics' }] },
    { id: 'b-2013-braininit', era: 'connectome', year: '2013', icon: 'globe',
      title: '脑计划', sub: 'BRAIN Initiative / 人脑计划',
      summary: '国家级脑研究工程，目标绘制全脑活动图谱。',
      story: '2013 年，美国启动「BRAIN Initiative」、欧盟启动「Human Brain Project」，投入巨资系统研究大脑：绘制神经连接图谱、开发全脑活动记录技术、建立脑仿真与神经形态计算平台。这些大型脑计划标志着脑科学进入「大科学」时代，也推动了类脑智能与脑机接口的发展。',
      tags: ['脑计划', '大科学'],
      refs: [{ name: 'BRAIN Initiative', url: 'https://en.wikipedia.org/wiki/BRAIN_Initiative' }] },
    { id: 'b-2023-connectome', era: 'connectome', year: '2023', icon: 'workflow',
      title: '果蝇完整连接组', sub: 'FlyWire',
      summary: '首个成体动物全脑「神经元级」连接图谱。',
      story: '2023 年，FlyWire 联盟在《Nature》等期刊发布成年果蝇的完整脑连接组：约 14 万个神经元与数千万个突触连接的精细图谱，是迄今最完整的成体动物全脑「接线图」。它为理解「神经回路如何产生行为」提供了前所未有的大数据基础，被视为连接组学的重要里程碑。',
      tags: ['连接组', '果蝇'],
      refs: [{ name: 'Whole-brain connectome of the fruit fly (2023)', url: 'https://www.nature.com/articles/s41586-024-07558-y' }] },
  ],
};

// ---------- 生态学发展史 ----------
const TL_ECOLOGY = {
  name: '生态学发展史', sub: '从自然观察到全球变化',
  eras: [
    { key: 'birth', name: '生态学诞生', range: '1866 — 1935', color: '#3ddc97' },
    { key: 'ecosystem', name: '生态系统科学', range: '1935 — 1962', color: '#5b8def' },
    { key: 'theory', name: '理论与环保觉醒', range: '1962 — 1987', color: '#7aa2f7' },
    { key: 'global', name: '全球变化与保护', range: '1992 — 至今', color: '#9d8cff' },
  ],
  milestones: [
    { id: 'e-1866-haeckel', era: 'birth', year: '1866', icon: 'sprout',
      title: '「生态学」定名', sub: 'Ernst Haeckel',
      summary: '「研究生物与其环境关系的科学」正式命名。',
      story: '德国生物学家 Ernst Haeckel 在 1866 年创造「Ökologie（生态学）」一词，定义为「研究生物体与其周围环境（生物与非生物）之间关系的科学」。这一命名把分散的自然观察统一为一门学科，标志着生态学从博物学传统中独立出来。',
      tags: ['学科史', '术语'],
      refs: [{ name: 'Ernst Haeckel — 生态学定名', url: 'https://en.wikipedia.org/wiki/Ecology' }] },
    { id: 'e-1935-ecosystem', era: 'ecosystem', year: '1935', icon: 'network',
      title: '「生态系统」概念', sub: 'Arthur Tansley',
      summary: '生物群落 + 无机环境 = 一个整体系统。',
      story: '英国生态学家 Arthur Tansley 提出「生态系统（ecosystem）」概念：把生物群落与其所处的无机环境（气候、土壤、水）看作一个通过物质循环与能量流动相互作用的整体。这一系统观成为现代生态学的核心范式，生态学由此从「研究个体与种群」扩展到「研究整个系统」。',
      tags: ['生态系统', '系统观'],
      refs: [{ name: 'Ecosystem — Tansley (1935)', url: 'https://en.wikipedia.org/wiki/Ecosystem' }] },
    { id: 'e-1942-lindeman', era: 'ecosystem', year: '1942', icon: 'zap',
      title: '营养级能量流', sub: 'Raymond Lindeman',
      summary: '能量沿食物链逐级递减，定量化生态系统功能。',
      story: 'Raymond Lindeman 在《The Trophic-Dynamic Aspect of Ecology》中提出「十分之一定律」：能量沿「生产者→植食者→肉食者」的营养级传递时逐级递减（每级约保留 10%）。他首次用能量流动定量地描述生态系统功能，奠定了生态系统能量学与食物网分析的基础。',
      tags: ['能量流', '食物链'],
      refs: [{ name: 'Trophic dynamics — Lindeman (1942)', url: 'https://en.wikipedia.org/wiki/Trophic_level' }] },
    { id: 'e-1953-odum', era: 'ecosystem', year: '1953', icon: 'book-open',
      title: '《生态学基础》', sub: 'Eugene Odum',
      summary: '以「生态系统」为核心的经典教材，影响一代人。',
      story: 'Eugene Odum 出版《Fundamentals of Ecology》，第一次以「生态系统」为组织框架编写生态学教材，系统阐述能量流动、物质循环与生态演替。此书长期是全球生态学的标准教材，把 Tansley 的生态系统观推广为整个学科的统一范式。',
      tags: ['生态系统', '教材'],
      refs: [{ name: 'Fundamentals of Ecology — Odum', url: 'https://en.wikipedia.org/wiki/Eugene_Odum' }] },
    { id: 'e-1962-carson', era: 'theory', year: '1962', icon: 'leaf',
      title: '《寂静的春天》', sub: 'Rachel Carson',
      summary: '揭露农药危害，点燃现代环保运动。',
      story: '海洋生物学家 Rachel Carson 出版《寂静的春天》，用严谨的证据揭示 DDT 等农药通过食物链富集，毒害鸟类与生态系统、威胁人类健康。此书极大唤醒了公众的环保意识，直接推动了禁用 DDT 与设立环保机构，被公认为现代环境保护运动的开山之作。',
      tags: ['环境保护', '农药'],
      refs: [{ name: 'Silent Spring (1962)', url: 'https://en.wikipedia.org/wiki/Silent_Spring' }] },
    { id: 'e-1967-island', era: 'theory', year: '1967', icon: 'globe',
      title: '岛屿生物地理学理论', sub: 'MacArthur & Wilson',
      summary: '岛屿面积与距离决定物种数，奠定保护生物学基础。',
      story: 'Robert MacArthur 与 E. O. Wilson 在《岛屿生物地理学理论》中提出：岛屿上的物种数由「迁入率」与「灭绝率」的动态平衡决定——面积越大物种越多、离大陆越远物种越少。这一理论为理解栖息地破碎化、设计自然保护区提供了核心理论依据。',
      tags: ['岛屿生物地理', '保护'],
      refs: [{ name: 'The Theory of Island Biogeography', url: 'https://en.wikipedia.org/wiki/The_Theory_of_Island_Biogeography' }] },
    { id: 'e-1987-sustainable', era: 'theory', year: '1987', icon: 'recycle',
      title: '「可持续发展」', sub: '布伦特兰报告',
      summary: '「既满足当代、又不损害后代」成为全球共识。',
      story: '1987 年，世界环境与发展委员会发布《我们共同的未来》（布伦特兰报告），首次系统提出「可持续发展」定义：既满足当代人的需要，又不损害后代满足其需要的能力。这一概念把环境、经济与社会发展统一起来，成为此后全球环境治理的核心话语。',
      tags: ['可持续发展', '治理'],
      refs: [{ name: 'Our Common Future (1987)', url: 'https://en.wikipedia.org/wiki/Our_Common_Future' }] },
    { id: 'e-1992-rio', era: 'global', year: '1992', icon: 'shield-check',
      title: '里约地球峰会', sub: '生物多样性公约',
      summary: '签署《生物多样性公约》《气候变化框架公约》。',
      story: '1992 年在里约热内卢召开的联合国环境与发展大会（地球峰会）上，154 个国家签署《联合国气候变化框架公约》与《生物多样性公约》等文件，把「保护生物多样性、应对气候变化」上升为国际法义务。这是全球环境治理的制度化起点，开启了之后的历次气候谈判。',
      tags: ['国际公约', '生物多样性'],
      refs: [{ name: 'Earth Summit (1992)', url: 'https://en.wikipedia.org/wiki/Earth_Summit' }] },
    { id: 'e-2005-ma', era: 'global', year: '2005', icon: 'scale',
      title: '千年生态系统评估', sub: 'Millennium Ecosystem Assessment',
      summary: '首次全球评估：60% 生态系统服务在退化。',
      story: '2005 年发布的《千年生态系统评估》（MA）是迄今最系统的全球生态系统健康评估：1300 多名科学家评估后指出，全球约 60% 的生态系统服务正在退化或不可持续使用。它首次把「生态系统服务」（供给、调节、文化、支持）框架引入全球政策，深刻影响了环境决策。',
      tags: ['生态系统服务', '评估'],
      refs: [{ name: 'Millennium Ecosystem Assessment', url: 'https://en.wikipedia.org/wiki/Millennium_Ecosystem_Assessment' }] },
    { id: 'e-2015-paris', era: 'global', year: '2015', icon: 'thermometer',
      title: '巴黎协定', sub: '全球气候治理',
      summary: '把全球升温控制在 2°C（力争 1.5°C）内的共同目标。',
      story: '2015 年，196 个缔约方通过《巴黎协定》，确立了「把全球平均气温升幅控制在工业化前水平之上 2°C 以内、并努力限制在 1.5°C」的长期目标，并要求各国提交自主贡献（NDC）。这是首个覆盖全球、具有法律约束力的气候协议，标志着气候治理进入「碳中和」时代。',
      tags: ['气候变化', '碳中和'],
      refs: [{ name: 'Paris Agreement (2015)', url: 'https://en.wikipedia.org/wiki/Paris_Agreement' }] },
    { id: 'e-2019-ipbes', era: 'global', year: '2019', icon: 'alert-triangle',
      title: 'IPBES 全球评估', sub: '生物多样性锐减',
      summary: '约 100 万种物种面临灭绝风险，警示地球生态。',
      story: '2019 年，生物多样性与生态系统服务政府间科学政策平台（IPBES）发布全球评估报告，指出约 100 万种动植物正面临灭绝威胁（为人类史上最快），生态系统退化正危及全球可持续发展。这份迄今最权威的评估为「自然与人类命运共同体」提供了科学依据，推动了全球生物多样性保护行动。',
      tags: ['生物多样性', '灭绝'],
      refs: [{ name: 'IPBES Global Assessment (2019)', url: 'https://en.wikipedia.org/wiki/IPBES_Global_Assessment_Report_on_Biodiversity_and_Ecosystem_Services' }] },
  ],
};

// ---------- 政治发展史 ----------
const TL_POLITICS = {
  name: '政治发展史', sub: '从古典民主到当代国际秩序',
  eras: [
    { key: 'ancient', name: '古典政治文明', range: '前507 — 前27', color: '#3ddc97' },
    { key: 'constitution', name: '宪政与启蒙', range: '1215 — 1789', color: '#5b8def' },
    { key: 'modern', name: '现代政治', range: '1848 — 1945', color: '#9d8cff' },
    { key: 'global', name: '当代国际政治', range: '1948 — 至今', color: '#b07cff' },
  ],
  milestones: [
    { id: 'po-507-athens', era: 'ancient', year: '前507', icon: 'landmark',
      title: '雅典民主改革', sub: 'Cleisthenes',
      summary: '建立公民大会与抽签制度，民主制度的源头。',
      story: '公元前 507 年，克利斯提尼改革打破贵族垄断，建立了以公民大会、五百人议事会与陶片放逐法为核心的雅典民主制度。全体成年男性公民直接参与议事与立法，开创了「主权在民」的实践先河，被公认为西方民主制度的源头。',
      tags: ['民主', '城邦'],
      refs: [{ name: 'Athenian democracy', url: 'https://en.wikipedia.org/wiki/Athenian_democracy' }] },
    { id: 'po-1215-magna', era: 'constitution', year: '1215', icon: 'scroll',
      title: '《大宪章》', sub: 'King John',
      summary: '首次以法律限制王权，法治与宪政的萌芽。',
      story: '1215 年，英格兰贵族迫使约翰王签署《大宪章》，确立「王在法下」的原则：国王征税、司法须依法律与习惯，未经合法审判不得剥夺自由。它虽起初只保护贵族，却成为后来限制王权、保障权利的宪政象征，影响英美法系数百年。',
      tags: ['法治', '宪政'],
      refs: [{ name: 'Magna Carta (1215)', url: 'https://en.wikipedia.org/wiki/Magna_Carta' }] },
    { id: 'po-1689-bill', era: 'constitution', year: '1689', icon: 'gavel',
      title: '英国《权利法案》', sub: '光荣革命',
      summary: '确立议会主权与君主立宪制。',
      story: '1689 年「光荣革命」后通过的《权利法案》，明确限制王权、保障议会自由选举与言论自由，确立「议会至上」的君主立宪制。它标志着政治权力从君主向代议机构的转移，成为现代宪政与代议民主的重要范本。',
      tags: ['君主立宪', '议会'],
      refs: [{ name: 'Bill of Rights 1689', url: 'https://en.wikipedia.org/wiki/Bill_of_Rights_1689' }] },
    { id: 'po-1776-declaration', era: 'constitution', year: '1776', icon: 'flag',
      title: '美国《独立宣言》', sub: 'Thomas Jefferson',
      summary: '「人人生而平等」——天赋人权与主权在民。',
      story: '1776 年，北美十三殖民地通过《独立宣言》，宣称「人人生而平等，造物主赋予他们若干不可剥夺的权利，包括生命、自由与追求幸福」，并主张政府的正当权力来自被统治者的同意。它把启蒙思想写入政治纲领，成为现代民族独立与人权理念的标志性文献。',
      tags: ['人权', '独立'],
      refs: [{ name: 'United States Declaration of Independence', url: 'https://en.wikipedia.org/wiki/United_States_Declaration_of_Independence' }] },
    { id: 'po-1787-constitution', era: 'constitution', year: '1787', icon: 'scale',
      title: '美国宪法', sub: '三权分立',
      summary: '首部成文宪法，确立分权制衡与联邦制。',
      story: '1787 年美国制宪会议通过世界上第一部成文宪法，依据孟德斯鸠的分权思想，把权力分为立法、行政、司法三权并互相制衡，同时实行联邦制。这部宪法经多次修正沿用至今，为现代共和制与宪法政治提供了经典范式。',
      tags: ['三权分立', '宪法'],
      refs: [{ name: 'Constitution of the United States', url: 'https://en.wikipedia.org/wiki/Constitution_of_the_United_States' }] },
    { id: 'po-1789-france', era: 'constitution', year: '1789', icon: 'flag',
      title: '法国大革命《人权宣言》', sub: '自由·平等·博爱',
      summary: '废除封建特权，宣示自由、财产、反抗压迫的权利。',
      story: '1789 年法国大革命爆发，制宪议会通过《人权和公民权宣言》，宣告「人生而自由、权利平等」，主张主权在民、法律面前人人平等、私有财产神圣不可侵犯。它以「自由、平等、博爱」为旗帜，深刻动摇了欧洲封建秩序，成为现代人权与革命的象征。',
      tags: ['大革命', '人权宣言'],
      refs: [{ name: 'Declaration of the Rights of Man', url: 'https://en.wikipedia.org/wiki/Declaration_of_the_Rights_of_Man_and_of_the_Citizen' }] },
    { id: 'po-1848-manifesto', era: 'modern', year: '1848', icon: 'book-open',
      title: '《共产党宣言》', sub: 'Marx & Engels',
      summary: '马克思主义诞生，深刻改变 20 世纪政治格局。',
      story: '1848 年，马克思与恩格斯发表《共产党宣言》，宣告「至今一切社会的历史都是阶级斗争的历史」，号召「全世界无产者联合起来」。它系统阐述了历史唯物主义与无产阶级革命理论，成为国际共产主义运动的纲领，深刻塑造了 20 世纪的世界政治版图。',
      tags: ['马克思主义', '意识形态'],
      refs: [{ name: 'The Communist Manifesto (1848)', url: 'https://en.wikipedia.org/wiki/The_Communist_Manifesto' }] },
    { id: 'po-1945-un', era: 'modern', year: '1945', icon: 'globe',
      title: '联合国成立', sub: '集体安全机制',
      summary: '以国际组织维护和平与合作，战后国际秩序基石。',
      story: '1945 年二战结束后，51 国签署《联合国宪章》，成立联合国，以「维持国际和平与安全、促进人权与发展」为宗旨，设立安理会与大会。联合国成为战后国际秩序的核心，虽常受大国博弈掣肘，仍是全球集体安全与多边合作最重要的制度平台。',
      tags: ['国际组织', '集体安全'],
      refs: [{ name: 'United Nations (1945)', url: 'https://en.wikipedia.org/wiki/United_Nations' }] },
    { id: 'po-1948-udhr', era: 'global', year: '1948', icon: 'shield',
      title: '《世界人权宣言》', sub: '普遍人权标准',
      summary: '第一次确立普世的人权标准。',
      story: '1948 年联合国大会通过《世界人权宣言》，第一次以国际文件的形式宣示「人人生而自由，在尊严和权利上一律平等」，涵盖公民、政治、经济、社会与文化权利。它虽无强制约束力，却成为各国宪法与国际人权法的基础，被誉为人类良知的共同表达。',
      tags: ['人权', '国际法'],
      refs: [{ name: 'Universal Declaration of Human Rights', url: 'https://en.wikipedia.org/wiki/Universal_Declaration_of_Human_Rights' }] },
    { id: 'po-1991-soviet', era: 'global', year: '1991', icon: 'flag',
      title: '苏联解体', sub: '冷战终结',
      summary: '两极格局瓦解，世界进入「一超多强」时代。',
      story: '1991 年 12 月，苏联正式解体，分裂为 15 个独立国家，持续近半个世纪的冷战以苏联阵营的失败告终。这一事件结束了美苏两极对峙，深刻改变了东欧、中亚的地缘格局，世界政治进入「一超多强」与全球化加速的新时期。',
      tags: ['冷战', '地缘政治'],
      refs: [{ name: 'Dissolution of the Soviet Union', url: 'https://en.wikipedia.org/wiki/Dissolution_of_the_Soviet_Union' }] },
  ],
};

// ---------- 经济发展史 ----------
const TL_ECONOMY = {
  name: '经济发展史', sub: '从国富论到全球化',
  eras: [
    { key: 'classical', name: '古典经济学', range: '1776 — 1867', color: '#3ddc97' },
    { key: 'neoclassical', name: '新古典与宏观', range: '1890 — 1936', color: '#5b8def' },
    { key: 'bretton', name: '战后国际体系', range: '1944 — 1971', color: '#9d8cff' },
    { key: 'global', name: '全球化与当代', range: '1995 — 至今', color: '#b07cff' },
  ],
  milestones: [
    { id: 'ec-1776-smith', era: 'classical', year: '1776', icon: 'book-open',
      title: '《国富论》', sub: 'Adam Smith',
      summary: '现代经济学诞生，「看不见的手」与分工理论。',
      story: 'Adam Smith 出版《国富论》，系统论证了分工如何提高劳动生产率，并提出「看不见的手」：个人追求私利的行为会在市场中自动促进社会利益。它把经济学从道德哲学中独立出来，奠定了古典经济学与自由市场理论的基础，Smith 被尊为「经济学之父」。',
      tags: ['古典经济学', '自由市场'],
      refs: [{ name: 'The Wealth of Nations (1776)', url: 'https://en.wikipedia.org/wiki/The_Wealth_of_Nations' }] },
    { id: 'ec-1817-ricardo', era: 'classical', year: '1817', icon: 'repeat',
      title: '比较优势理论', sub: 'David Ricardo',
      summary: '解释国际贸易为何互利，自由贸易的理论基石。',
      story: 'David Ricardo 在《政治经济学及赋税原理》中提出「比较优势」：即使一国在所有商品上都比别国高效，仍应专业化生产并出口其相对效率最高的商品，通过贸易双方都能获益。这一理论至今仍是解释国际贸易与专业化的核心原理。',
      tags: ['国际贸易', '比较优势'],
      refs: [{ name: 'Comparative advantage — Ricardo', url: 'https://en.wikipedia.org/wiki/Comparative_advantage' }] },
    { id: 'ec-1867-marx', era: 'classical', year: '1867', icon: 'factory',
      title: '《资本论》', sub: 'Karl Marx',
      summary: '批判资本主义生产方式，提出剩余价值理论。',
      story: 'Karl Marx 出版《资本论》第一卷，用「劳动价值论」与「剩余价值」剖析资本如何通过占有工人的剩余劳动实现增殖，并预言资本主义的内在矛盾将导致危机。这部著作构建了系统的政治经济学批判，成为马克思主义与后世左翼经济思想的基石。',
      tags: ['政治经济学', '剩余价值'],
      refs: [{ name: 'Das Kapital (1867)', url: 'https://en.wikipedia.org/wiki/Das_Kapital' }] },
    { id: 'ec-1890-marshall', era: 'neoclassical', year: '1890', icon: 'line-chart',
      title: '《经济学原理》', sub: 'Alfred Marshall',
      summary: '用「供求均衡」统一古典理论，新古典经济学奠基。',
      story: 'Alfred Marshall 出版《经济学原理》，引入「供给-需求」曲线与「边际效用」，用「均衡价格」把生产成本论与边际效用论统一起来，并提出消费者剩余等概念。此书长期是西方经济学的标准教材，确立了新古典经济学的基本框架。',
      tags: ['新古典', '均衡'],
      refs: [{ name: 'Principles of Economics (Marshall)', url: 'https://en.wikipedia.org/wiki/Principles_of_Economics_(Marshall)' }] },
    { id: 'ec-1929-depression', era: 'neoclassical', year: '1929', icon: 'trending-down',
      title: '大萧条', sub: '1929 股市崩盘',
      summary: '资本主义史上最严重的经济危机。',
      story: '1929 年 10 月华尔街股市崩盘，引发持续数年的全球「大萧条」：银行倒闭、企业破产、失业率飙升至 25% 左右，全球贸易急剧萎缩。这场危机暴露了自由放任市场的局限，直接催生了凯恩斯主义与政府干预经济的思想转向。',
      tags: ['经济危机', '大萧条'],
      refs: [{ name: 'Great Depression', url: 'https://en.wikipedia.org/wiki/Great_Depression' }] },
    { id: 'ec-1936-keynes', era: 'neoclassical', year: '1936', icon: 'gauge',
      title: '凯恩斯《通论》', sub: 'John Maynard Keynes',
      summary: '主张政府干预调节总需求，宏观经济学诞生。',
      story: 'Keynes 出版《就业、利息和货币通论》，指出经济可能长期处于「有效需求不足」的失业均衡，主张政府通过财政与货币政策调节总需求、熨平周期。它开创了宏观经济学，并为战后各国「政府干预 + 福利国家」的政策提供了理论依据。',
      tags: ['宏观经济学', '政府干预'],
      refs: [{ name: 'The General Theory of Employment, Interest and Money', url: 'https://en.wikipedia.org/wiki/The_General_Theory_of_Employment,_Interest_and_Money' }] },
    { id: 'ec-1944-bretton', era: 'bretton', year: '1944', icon: 'landmark',
      title: '布雷顿森林体系', sub: '美元与金本位',
      summary: '建立以美元为中心的国际货币体系与 IMF、世行。',
      story: '1944 年，44 国在布雷顿森林会议上确立了战后国际货币体系：美元与黄金挂钩（35 美元/盎司），各国货币与美元挂钩，并成立国际货币基金组织（IMF）与世界银行。这一体系为战后国际贸易与重建提供了稳定框架，也确立了美元的霸权地位。',
      tags: ['国际货币', 'IMF'],
      refs: [{ name: 'Bretton Woods system', url: 'https://en.wikipedia.org/wiki/Bretton_Woods_system' }] },
    { id: 'ec-1971-nixon', era: 'bretton', year: '1971', icon: 'coins',
      title: '尼克松冲击', sub: '金本位终结',
      summary: '美元与黄金脱钩，进入浮动汇率时代。',
      story: '1971 年 8 月，美国总统尼克松宣布停止美元兑换黄金，标志布雷顿森林体系瓦解、金本位时代终结。此后主要货币进入浮动汇率制，货币供应不再受黄金约束，各国货币政策更加自主，也为后来的通胀与金融自由化埋下伏笔。',
      tags: ['汇率', '货币'],
      refs: [{ name: 'Nixon shock (1971)', url: 'https://en.wikipedia.org/wiki/Nixon_shock' }] },
    { id: 'ec-1995-wto', era: 'global', year: '1995', icon: 'globe',
      title: '世界贸易组织成立', sub: 'WTO',
      summary: '多边贸易规则化，推动全球化加速。',
      story: '1995 年世界贸易组织（WTO）成立，取代关贸总协定，为全球贸易提供了一套有约束力的多边规则与争端解决机制。WTO 大幅降低了关税与非关税壁垒，推动全球供应链形成，成为 20 世纪末全球化高潮的制度支柱。',
      tags: ['贸易', '全球化'],
      refs: [{ name: 'World Trade Organization', url: 'https://en.wikipedia.org/wiki/World_Trade_Organization' }] },
    { id: 'ec-2008-gfc', era: 'global', year: '2008', icon: 'shield-alert',
      title: '全球金融危机与大衰退', sub: '宏观视角',
      summary: '金融海啸引发大衰退，各国大规模量化宽松救市。',
      story: '2008 年金融危机从金融部门蔓延到实体经济，引发二战以来最严重的全球衰退。各国央行迅速把利率降至近零并实施「量化宽松」注入流动性，财政政策大规模刺激。危机深刻改变了宏观政策范式，也引发了关于金融监管与贫富分化的长期讨论。',
      tags: ['衰退', '量化宽松'],
      refs: [{ name: 'Great Recession', url: 'https://en.wikipedia.org/wiki/Great_Recession' }] },
  ],
};

// ---------- 民生与社会保障发展史 ----------
const TL_LIVELIHOOD = {
  name: '民生与社会保障发展史', sub: '从济贫法到可持续发展',
  eras: [
    { key: 'origin', name: '社会保障萌芽', range: '1601 — 1883', color: '#3ddc97' },
    { key: 'welfare', name: '福利国家', range: '1935 — 1948', color: '#5b8def' },
    { key: 'development', name: '发展与减贫', range: '1978 — 2000', color: '#9d8cff' },
    { key: 'sdg', name: '可持续发展与民生', range: '2015 — 至今', color: '#b07cff' },
  ],
  milestones: [
    { id: 'li-1601-poorlaw', era: 'origin', year: '1601', icon: 'house',
      title: '英国《济贫法》', sub: '社会保障萌芽',
      summary: '国家首次承担济贫责任。',
      story: '1601 年英国《伊丽莎白济贫法》规定由教区通过征税救济贫民、安置无业者，首次把「济贫」确立为国家的公共责任。它虽带有强制劳动色彩，却是近代社会保障制度的源头，影响了此后数百年的福利立法。',
      tags: ['济贫', '福利'],
      refs: [{ name: 'English Poor Laws', url: 'https://en.wikipedia.org/wiki/English_Poor_Laws' }] },
    { id: 'li-1883-bismarck', era: 'origin', year: '1883', icon: 'shield',
      title: '俾斯麦社会保险', sub: '现代社保制度诞生',
      summary: '首创疾病、工伤、养老保险，现代社保起点。',
      story: '1883 年起，德国宰相俾斯麦推动立法，先后建立疾病保险（1883）、工伤保险（1884）与养老保险（1889），采取「雇主 + 雇员 + 国家」三方缴费的模式。这是世界上第一个系统的社会保险体系，成为各国社会保障制度效仿的范本。',
      tags: ['社会保险', '养老保险'],
      refs: [{ name: 'Social security in Germany', url: 'https://en.wikipedia.org/wiki/Social_security_in_Germany' }] },
    { id: 'li-1935-socialsecurity', era: 'welfare', year: '1935', icon: 'heart-pulse',
      title: '美国《社会保障法》', sub: '罗斯福新政',
      summary: '建立联邦养老金与失业救济，社会保障里程碑。',
      story: '1935 年，罗斯福总统签署《社会保障法》，建立联邦层面的养老金、失业保险与对老年人、残疾人、儿童的救助制度。它是美国福利国家的奠基性立法，标志着社会保障从地方济贫走向国家制度化的重大转变。',
      tags: ['社会保障', '新政'],
      refs: [{ name: 'Social Security Act (1935)', url: 'https://en.wikipedia.org/wiki/Social_Security_Act' }] },
    { id: 'li-1942-beveridge', era: 'welfare', year: '1942', icon: 'file-text',
      title: '贝弗里奇报告', sub: '福利国家蓝图',
      summary: '提出「从摇篮到坟墓」的社会保障方案。',
      story: '1942 年，英国经济学家 William Beveridge 提交《社会保险及相关服务》报告，主张由国家建立覆盖全民、从生到死的社会保障体系，消灭「五大恶」：匮乏、疾病、无知、肮脏与懒惰。这一蓝图直接塑造了战后英国乃至整个西欧的福利国家模式。',
      tags: ['福利国家', '蓝图'],
      refs: [{ name: 'Beveridge Report (1942)', url: 'https://en.wikipedia.org/wiki/Beveridge_Report' }] },
    { id: 'li-1948-nhs', era: 'welfare', year: '1948', icon: 'stethoscope',
      title: '英国 NHS 成立', sub: '全民免费医疗',
      summary: '首个全民免费医疗体系，医疗成为基本权利。',
      story: '1948 年英国建立国民健康服务体系（NHS），实行「按需提供、免费使用」，经费来自税收。NHS 把医疗服务确立为公民的基本权利而非市场商品，成为福利国家的标志，其「全民覆盖」理念深刻影响了世界各国的医疗制度设计。',
      tags: ['全民医疗', 'NHS'],
      refs: [{ name: 'National Health Service', url: 'https://en.wikipedia.org/wiki/National_Health_Service' }] },
    { id: 'li-1948-udhr', era: 'welfare', year: '1948', icon: 'scale',
      title: '《世界人权宣言》', sub: '经济社会文化权利',
      summary: '把工作、教育、健康等写入普遍人权。',
      story: '1948 年《世界人权宣言》在第 22-27 条明确宣示了社会保障权、工作权、休息权、受教育权、健康权与「适当生活水准」的权利。它首次把「民生」从慈善或政策问题提升为普遍人权，成为各国社会政策与国际人权法的共同基础。',
      tags: ['人权', '社会权利'],
      refs: [{ name: 'Universal Declaration of Human Rights', url: 'https://en.wikipedia.org/wiki/Universal_Declaration_of_Human_Rights' }] },
    { id: 'li-1978-reform', era: 'development', year: '1978', icon: 'trending-up',
      title: '中国改革开放', sub: '大规模减贫',
      summary: '数亿人摆脱贫困，人类史上最大规模减贫。',
      story: '1978 年中国启动改革开放，逐步从计划经济转向市场经济，经济持续高速增长。据世界银行标准，此后数十年中国使数亿人摆脱绝对贫困，2021 年宣布实现现行标准下农村贫困人口全部脱贫，是迄今人类历史上最大规模的减贫成就。',
      tags: ['减贫', '改革'],
      refs: [{ name: 'Chinese economic reform', url: 'https://en.wikipedia.org/wiki/Chinese_economic_reform' }] },
    { id: 'li-2000-mdg', era: 'development', year: '2000', icon: 'globe',
      title: '联合国千年发展目标', sub: 'MDGs',
      summary: '全球减贫、教育、健康的量化目标。',
      story: '2000 年联合国千禧年峰会通过「千年发展目标（MDGs）」：在 2015 年前把极端贫困人口减半、普及初等教育、降低儿童死亡率等 8 项目标。它首次为全球发展设定了可量化、可追踪的目标，推动全球减贫取得显著进展。',
      tags: ['减贫', '发展目标'],
      refs: [{ name: 'Millennium Development Goals', url: 'https://en.wikipedia.org/wiki/Millennium_Development_Goals' }] },
    { id: 'li-2015-sdg', era: 'sdg', year: '2015', icon: 'heart-handshake',
      title: '可持续发展目标', sub: 'SDGs',
      summary: '17 项目标：消除贫困、健康、教育、体面工作。',
      story: '2015 年联合国通过《2030 年可持续发展议程》，提出 17 项可持续发展目标（SDGs），覆盖消除贫困与饥饿、健康、优质教育、体面工作、减少不平等、可持续城市等民生核心领域。SDGs 把经济、社会、环境目标融为一体，成为全球发展的共同路线图。',
      tags: ['SDGs', '可持续'],
      refs: [{ name: 'Sustainable Development Goals', url: 'https://en.wikipedia.org/wiki/Sustainable_Development_Goals' }] },
  ],
};

// ---------- 能源与材料发展史 ----------
const TL_ENERGY = {
  name: '能源与材料发展史', sub: '从蒸汽机到碳中和',
  eras: [
    { key: 'steam', name: '蒸汽与化石能源', range: '1769 — 1882', color: '#3ddc97' },
    { key: 'electric', name: '电力与核能', range: '1882 — 1973', color: '#5b8def' },
    { key: 'transition', name: '能源转型与新材料', range: '1973 — 至今', color: '#9d8cff' },
  ],
  milestones: [
    { id: 'en-1769-steam', era: 'steam', year: '1769', icon: 'flame',
      title: '瓦特改良蒸汽机', sub: 'James Watt',
      summary: '高效动力源，点燃第一次工业革命。',
      story: 'James Watt 对纽科门蒸汽机进行改良，加装分离式冷凝器，大幅提高了热效率，使蒸汽机得以作为通用动力驱动纺织、采矿、交通。它成为第一次工业革命的标志性动力，人类由此从依赖人力畜力转向化石能源驱动的机器时代。',
      tags: ['蒸汽机', '工业革命'],
      refs: [{ name: 'Watt steam engine', url: 'https://en.wikipedia.org/wiki/Watt_steam_engine' }] },
    { id: 'en-1859-oil', era: 'steam', year: '1859', icon: 'fuel',
      title: '德雷克油井', sub: '石油工业开端',
      summary: '第一口现代商业油井，石油时代开启。',
      story: '1859 年，Edwin Drake 在美国宾夕法尼亚钻出第一口现代商业油井，标志着石油工业的开端。石油因其高能量密度与易运输性迅速取代鲸油和煤油，成为交通、化工与军事的命脉，奠定了 20 世纪「石油时代」的基础。',
      tags: ['石油', '化石能源'],
      refs: [{ name: 'Edwin Drake — 第一口油井', url: 'https://en.wikipedia.org/wiki/Edwin_Drake' }] },
    { id: 'en-1882-edison', era: 'electric', year: '1882', icon: 'zap',
      title: '爱迪生电力系统', sub: '电力时代',
      summary: '首个商用发电站与配电网络，电气化开端。',
      story: '1882 年，Thomas Edison 在纽约建成珍珠街发电站，用直流电为周边用户供电，建立了「发电—输电—用电」的完整电力系统。电力自此成为一种可大规模生产、传输、分配的商品，开启了持续至今的电气化时代。',
      tags: ['电力', '电气化'],
      refs: [{ name: 'Pearl Street Station (1882)', url: 'https://en.wikipedia.org/wiki/Pearl_Street_Station' }] },
    { id: 'en-1954-nuclear', era: 'electric', year: '1954', icon: 'atom',
      title: '第一座核电站', sub: '奥布宁斯克',
      summary: '核裂变发电，开辟零碳基荷能源。',
      story: '1954 年，苏联奥布宁斯克核电站并网发电，成为世界上第一座接入电网的核电站。核能利用铀裂变释放的巨大能量发电，不排放二氧化碳，成为重要的基荷电源。此后核电在全球扩张，也伴随切尔诺贝利、福岛等事故引发持续的安全争议。',
      tags: ['核能', '基荷电源'],
      refs: [{ name: 'Obninsk Nuclear Power Plant', url: 'https://en.wikipedia.org/wiki/Obninsk_Nuclear_Power_Plant' }] },
    { id: 'en-1954-solar', era: 'electric', year: '1954', icon: 'sun',
      title: '实用太阳能电池', sub: '贝尔实验室',
      summary: '首个实用硅太阳能电池，光伏技术起点。',
      story: '1954 年，贝尔实验室研发出效率约 6% 的硅太阳能电池，首次让「光电转换」具有实用价值。光伏技术此后效率不断提升、成本大幅下降，成为可再生能源的主力，也是实现碳中和目标的关键技术。',
      tags: ['光伏', '太阳能'],
      refs: [{ name: 'Solar cell — Bell Labs (1954)', url: 'https://en.wikipedia.org/wiki/Solar_cell' }] },
    { id: 'en-1973-oilcrisis', era: 'transition', year: '1973', icon: 'alert-triangle',
      title: '石油危机', sub: '能源安全觉醒',
      summary: '石油禁运引发能源安全与替代能源浪潮。',
      story: '1973 年第四次中东战争引发石油禁运，油价暴涨，西方工业国经济遭受重创。这场危机让各国第一次深刻认识到「能源安全」的重要性，推动了节能、能源多元化和核能/可再生能源的研发，成为全球能源政策的重要转折点。',
      tags: ['能源安全', '石油危机'],
      refs: [{ name: '1973 oil crisis', url: 'https://en.wikipedia.org/wiki/1973_oil_crisis' }] },
    { id: 'en-1991-lithium', era: 'transition', year: '1991', icon: 'battery',
      title: '锂离子电池商用', sub: 'Sony',
      summary: '高能量密度电池，驱动便携电子与电动车。',
      story: '1991 年，索尼率先将锂离子电池商业化。锂离子电池凭借高能量密度、可充电与长寿命，彻底改变了便携电子设备，随后又成为电动汽车与储能系统的核心。其奠基者 John Goodenough、Stanley Whittingham 与吉野彰获 2019 年诺贝尔化学奖。',
      tags: ['锂电池', '储能'],
      refs: [{ name: 'Lithium-ion battery', url: 'https://en.wikipedia.org/wiki/Lithium-ion_battery' }] },
    { id: 'en-2004-graphene', era: 'transition', year: '2004', icon: 'layers',
      title: '石墨烯发现', sub: 'Geim & Novoselov',
      summary: '单原子层二维材料，开启材料科学新纪元。',
      story: '2004 年，Andre Geim 与 Konstantin Novoselov 用胶带从石墨上剥离出单原子层的石墨烯，并表征了其超强强度、优异导电导热等非凡性质。二人因此获 2010 年诺贝尔物理学奖。石墨烯开启了二维材料研究热潮，被誉为「神奇材料」。',
      tags: ['二维材料', '石墨烯'],
      refs: [{ name: 'Graphene', url: 'https://en.wikipedia.org/wiki/Graphene' }] },
    { id: 'en-2015-paris', era: 'transition', year: '2015', icon: 'leaf',
      title: '巴黎协定与碳中和', sub: '能源转型',
      summary: '全球承诺向低碳能源体系转型。',
      story: '2015 年《巴黎协定》确立「把升温控制在 2°C 内、力争 1.5°C」的目标，各国据此提出碳中和时间表。这标志着全球能源体系从「化石能源主导」向「可再生能源 + 电气化 + 储能」的系统性转型，风、光、氢、核与新材料成为转型焦点。',
      tags: ['碳中和', '能源转型'],
      refs: [{ name: 'Paris Agreement', url: 'https://en.wikipedia.org/wiki/Paris_Agreement' }] },
  ],
};

// ---------- 科技发展史 ----------
const TL_TECH = {
  name: '科技发展史', sub: '从印刷术到量子计算',
  eras: [
    { key: 'industrial', name: '工业与电气革命', range: '1455 — 1903', color: '#3ddc97' },
    { key: 'information', name: '信息与航天时代', range: '1947 — 1969', color: '#5b8def' },
    { key: 'internet', name: '互联网与移动', range: '1973 — 2007', color: '#9d8cff' },
    { key: 'frontier', name: '前沿科技', range: '2019 — 至今', color: '#b07cff' },
  ],
  milestones: [
    { id: 't-1455-printing', era: 'industrial', year: '1455', icon: 'book-open',
      title: '古腾堡活字印刷', sub: 'Johannes Gutenberg',
      summary: '活字印刷使知识大规模传播，欧洲思想启蒙的推手。',
      story: '约 1455 年，Johannes Gutenberg 用金属活字印刷出《古腾堡圣经》，实现了书籍的大规模、低成本复制。活字印刷打破了知识被少数人垄断的局面，直接推动了文艺复兴、宗教改革与科学革命的传播，被称为「改变了世界的发明」。',
      tags: ['印刷', '知识传播'],
      refs: [{ name: 'Printing press — Gutenberg', url: 'https://en.wikipedia.org/wiki/Printing_press' }] },
    { id: 't-1837-telegraph', era: 'industrial', year: '1837', icon: 'radio',
      title: '电报', sub: 'Samuel Morse',
      summary: '首次实现远距离即时通信。',
      story: '1837 年 Samuel Morse 发明电报并用摩尔斯电码传递信息，1844 年发出首条长途电报「上帝创造了何等奇迹」。电报首次让信息以光速跨越大陆，彻底改变了通讯、商业与战争，是「即时通信」时代的开端。',
      tags: ['通信', '电报'],
      refs: [{ name: 'Electrical telegraph', url: 'https://en.wikipedia.org/wiki/Electrical_telegraph' }] },
    { id: 't-1876-telephone', era: 'industrial', year: '1876', icon: 'phone',
      title: '电话', sub: 'Alexander Graham Bell',
      summary: '语音实时传输，通信进入声音时代。',
      story: '1876 年 Alexander Graham Bell 获得电话专利，首次实现了语音的电气化远距离传输。电话让「即时通话」成为可能，迅速普及并彻底改变了人际沟通方式，Bell 创立的贝尔实验室后来更成为一系列重大科技的摇篮。',
      tags: ['通信', '电话'],
      refs: [{ name: 'Telephone — Bell (1876)', url: 'https://en.wikipedia.org/wiki/Invention_of_the_telephone' }] },
    { id: 't-1903-airplane', era: 'industrial', year: '1903', icon: 'plane',
      title: '莱特兄弟飞机', sub: 'Wright brothers',
      summary: '首次受控、有动力、持续的载人飞行。',
      story: '1903 年 12 月 17 日，莱特兄弟驾驶「飞行者一号」完成首次受控、有动力、持续的载人飞行，飞行 12 秒、约 36 米。这一成功解决了飞机的升力、动力与操控三大难题，开启了人类的航空时代，也深刻改变了交通与战争形态。',
      tags: ['航空', '飞行'],
      refs: [{ name: 'Wright Flyer (1903)', url: 'https://en.wikipedia.org/wiki/Wright_Flyer' }] },
    { id: 't-1947-transistor', era: 'information', year: '1947', icon: 'cpu',
      title: '晶体管', sub: '贝尔实验室',
      summary: '固态电子器件，信息时代的基石。',
      story: '1947 年，贝尔实验室的 Bardeen、Brattain 与 Shockley 发明了点接触晶体管，用半导体替代笨重耗电的真空管进行放大与开关。晶体管体积小、可靠、低功耗，使集成电路与计算机成为可能，三人因此获 1956 年诺贝尔物理学奖，开启了微电子时代。',
      tags: ['半导体', '微电子'],
      refs: [{ name: 'Transistor (1947)', url: 'https://en.wikipedia.org/wiki/Transistor' }] },
    { id: 't-1957-sputnik', era: 'information', year: '1957', icon: 'satellite',
      title: '人造卫星「斯普特尼克」', sub: '苏联',
      summary: '人类第一颗人造卫星，航天时代开端。',
      story: '1957 年 10 月 4 日，苏联发射人类第一颗人造地球卫星「斯普特尼克 1 号」，它绕地运行并发出无线电信号。这一成就震惊世界，拉开了美苏太空竞赛的序幕，也开启了人类探索太空的新纪元。',
      tags: ['航天', '卫星'],
      refs: [{ name: 'Sputnik 1 (1957)', url: 'https://en.wikipedia.org/wiki/Sputnik_1' }] },
    { id: 't-1969-moon', era: 'information', year: '1969', icon: 'rocket',
      title: '阿波罗登月', sub: 'Apollo 11',
      summary: '人类首次登上月球，科技史上的巅峰时刻。',
      story: '1969 年 7 月 20 日，阿波罗 11 号登月舱着陆月球，Neil Armstrong 迈出「人类的一大步」。这一工程集成了火箭、导航、计算机与材料等大量尖端技术，是 20 世纪人类工程能力的巅峰，也极大推动了电子、材料等产业的进步。',
      tags: ['登月', '航天'],
      refs: [{ name: 'Apollo 11', url: 'https://en.wikipedia.org/wiki/Apollo_11' }] },
    { id: 't-1973-cellphone', era: 'internet', year: '1973', icon: 'smartphone',
      title: '手机', sub: 'Martin Cooper',
      summary: '第一通移动电话，通信走向个人化。',
      story: '1973 年，摩托罗拉工程师 Martin Cooper 用原型手机拨出第一通蜂窝移动电话。手机让通信从「固定地点」走向「随时随地」，经过几十年的小型化与智能化演进，最终成为人类最普及的个人设备，深刻重塑了生活方式。',
      tags: ['移动通信', '手机'],
      refs: [{ name: 'Mobile phone — Martin Cooper', url: 'https://en.wikipedia.org/wiki/Mobile_phone' }] },
    { id: 't-1990-www', era: 'internet', year: '1990', icon: 'globe',
      title: '万维网', sub: 'Tim Berners-Lee',
      summary: '用超链接连接全球信息，互联网走向大众。',
      story: '1990 年，Tim Berners-Lee 在 CERN 发明了万维网（WWW）：用 URL、HTTP 与 HTML 把超文本互联起来，并通过免费开放的标准让任何人可以发布与浏览信息。万维网让互联网从学术工具变成全民平台，彻底改变了信息传播与社会运行。',
      tags: ['互联网', '万维网'],
      refs: [{ name: 'World Wide Web', url: 'https://en.wikipedia.org/wiki/World_Wide_Web' }] },
    { id: 't-2007-iphone', era: 'internet', year: '2007', icon: 'smartphone',
      title: 'iPhone 发布', sub: 'Steve Jobs',
      summary: '触摸屏智能手机，开启移动互联网时代。',
      story: '2007 年，Steve Jobs 发布初代 iPhone，用多点触控大屏取代实体键盘，把手机、音乐播放器与互联网通信融为一体。iPhone 及其后的 App 生态定义了现代智能手机，开启了移动互联网与「随时在线」的时代。',
      tags: ['智能手机', '移动互联网'],
      refs: [{ name: 'iPhone (first generation)', url: 'https://en.wikipedia.org/wiki/IPhone_(1st_generation)' }] },
    { id: 't-2019-quantum', era: 'frontier', year: '2019', icon: 'atom',
      title: '量子优越性', sub: 'Google Sycamore',
      summary: '量子计算机在特定任务上超越经典超算。',
      story: '2019 年，Google 宣布其 53 量子比特的「Sycamore」处理器在特定随机采样任务上以约 200 秒完成经典超级计算机需一万年的计算，首次展示「量子优越性」。这标志着量子计算从理论走向工程验证，尽管其通用化与容错仍面临巨大挑战。',
      tags: ['量子计算', '前沿'],
      refs: [{ name: 'Quantum supremacy — Google (2019)', url: 'https://en.wikipedia.org/wiki/Quantum_supremacy' }] },
  ],
};

// ---------- 具身智能发展史 ----------
const TL_EMBODIED = {
  name: '具身智能发展史', sub: '从工业机器人到具身大模型',
  eras: [
    { key: 'industrial', name: '工业机器人', range: '1954 — 1966', color: '#3ddc97' },
    { key: 'autonomy', name: '自主移动机器人', range: '1966 — 2000', color: '#5b8def' },
    { key: 'humanoid', name: '人形机器人', range: '2000 — 2016', color: '#9d8cff' },
    { key: 'embodied-ai', name: '具身智能大模型', range: '2022 — 至今', color: '#b07cff' },
  ],
  milestones: [
    { id: 'eb-1954-unimate', era: 'industrial', year: '1954', icon: 'bot',
      title: '第一台工业机器人', sub: 'George Devol',
      summary: '可编程机械臂专利，机器人产业起点。',
      story: '1954 年，发明家 George Devol 申请了「可编程物品转移装置」专利，即后来的工业机器人 Unimate。它能按程序自动执行重复动作，开启了用机器替代人类从事危险、重复劳动的先河，Devol 因此被称为「工业机器人之父」。',
      tags: ['工业机器人', '自动化'],
      refs: [{ name: 'Unimate', url: 'https://en.wikipedia.org/wiki/Unimate' }] },
    { id: 'eb-1961-unimate-gm', era: 'industrial', year: '1961', icon: 'cog',
      title: 'Unimate 投产', sub: '通用汽车',
      summary: '首台工业机器人在生产线投入使用。',
      story: '1961 年，首台 Unimate 在通用汽车新泽西工厂投入使用，负责把压铸件从机器上取下并堆叠。这是机器人第一次进入实际生产线，证明了工业机器人的经济价值，此后工业机器人迅速在汽车、电子等制造业普及。',
      tags: ['生产线', '自动化'],
      refs: [{ name: 'Unimate at General Motors', url: 'https://en.wikipedia.org/wiki/Unimate' }] },
    { id: 'eb-1966-shakey', era: 'autonomy', year: '1966', icon: 'navigation',
      title: 'Shakey 机器人', sub: 'Stanford Research Institute',
      summary: '首个能感知、规划、行动的自主移动机器人。',
      story: '1966 年起，SRI 研制的 Shakey 机器人成为首个能「感知环境、自主规划、执行动作」的通用移动机器人。它集成了摄像头、距离传感器与人工智能规划算法，奠定了自主移动机器人与机器人学（robotics）的基础框架。',
      tags: ['自主移动', '规划'],
      refs: [{ name: 'Shakey the robot', url: 'https://en.wikipedia.org/wiki/Shakey_the_robot' }] },
    { id: 'eb-2000-asimo', era: 'humanoid', year: '2000', icon: 'bot',
      title: 'ASIMO', sub: '本田',
      summary: '可双足行走的人形机器人，人形机器人标志。',
      story: '2000 年本田推出人形机器人 ASIMO，能稳定双足行走、上下楼梯、识别手势与语音。ASIMO 展示了人形机器人走向「自然交互」的可能，成为一代人对机器人的集体记忆，也推动了人形机器人运动控制技术的发展。',
      tags: ['人形机器人', '双足'],
      refs: [{ name: 'ASIMO', url: 'https://en.wikipedia.org/wiki/ASIMO' }] },
    { id: 'eb-2013-atlas', era: 'humanoid', year: '2013', icon: 'bot',
      title: 'Atlas 人形机器人', sub: 'Boston Dynamics',
      summary: '动态运动能力里程碑：跑跳、后空翻。',
      story: '2013 年，Boston Dynamics 发布液压驱动的 Atlas 人形机器人，其后陆续展示跑步、跳跃、后空翻等高动态动作。Atlas 代表了人形机器人在平衡控制与全身动力学上的顶尖水平，也让「机器人大秀」成为公众关注的焦点。',
      tags: ['人形机器人', '动态控制'],
      refs: [{ name: 'Atlas (robot)', url: 'https://en.wikipedia.org/wiki/Atlas_(robot)' }] },
    { id: 'eb-2016-spot', era: 'humanoid', year: '2016', icon: 'bot',
      title: 'Spot 四足机器人', sub: 'Boston Dynamics',
      summary: '四足机器人走向商用巡检。',
      story: '2016 年 Boston Dynamics 发布四足机器人 Spot，能穿越复杂地形、爬楼梯、自主避障。Spot 于 2020 年正式商用，应用于工业巡检、测绘与安防，标志着高性能足式机器人从实验室走向实际部署。',
      tags: ['四足机器人', '巡检'],
      refs: [{ name: 'Spot (Boston Dynamics)', url: 'https://en.wikipedia.org/wiki/Boston_Dynamics' }] },
    { id: 'eb-2022-palme', era: 'embodied-ai', year: '2022', icon: 'brain-circuit',
      title: 'PaLM-E', sub: 'Google',
      summary: '把大语言模型接入机器人，具身智能里程碑。',
      story: '2022 年 Google 发布 PaLM-E，把大规模语言模型与机器人感知、动作结合，让机器人能用自然语言指令完成「把薯片放进抽屉」等多步任务。PaLM-E 证明了大模型可以成为机器人的「大脑」，标志着「具身智能」作为新兴方向正式兴起。',
      tags: ['具身智能', '大模型'],
      refs: [{ name: 'PaLM-E (2023)', url: 'https://arxiv.org/abs/2303.03378' }] },
    { id: 'eb-2023-rt2', era: 'embodied-ai', year: '2023', icon: 'workflow',
      title: 'RT-2', sub: 'Google DeepMind',
      summary: '视觉-语言-动作模型，机器人能「看懂并照做」。',
      story: '2023 年 Google DeepMind 发布 RT-2（Robotic Transformer 2），把视觉、语言与动作统一到一个模型里，机器人能理解从未见过的指令与物体并执行动作。RT-2 展示了「视觉-语言-动作（VLA）」模型的通用性，推动具身智能走向通用化。',
      tags: ['VLA 模型', '通用机器人'],
      refs: [{ name: 'RT-2 (2023)', url: 'https://arxiv.org/abs/2307.15818' }] },
    { id: 'eb-2023-humanoid-wave', era: 'embodied-ai', year: '2023', icon: 'rocket',
      title: '人形机器人热潮', sub: 'Optimus / Figure 等',
      summary: 'AI 大模型 + 人形机器人，通用具身智能竞赛。',
      story: '2023 年前后，特斯拉 Optimus、Figure 等一批人形机器人项目兴起，把大模型、灵巧手与人形本体结合，目标制造能进入工厂与家庭、执行通用任务的机器人。资本与技术双轮驱动下，「人形机器人 + 具身智能」成为继大模型之后最受关注的赛道之一。',
      tags: ['人形机器人', '具身智能'],
      refs: [{ name: 'Optimus (robot)', url: 'https://en.wikipedia.org/wiki/Optimus_(robot)' }] },
  ],
};

// ---------- 生物医药与长寿发展史 ----------
const TL_BIOMED = {
  name: '生物医药与长寿发展史', sub: '从解剖学到精准医学',
  eras: [
    { key: 'anatomy', name: '现代医学奠基', range: '1543 — 1628', color: '#3ddc97' },
    { key: 'germ', name: '微生物与遗传', range: '1796 — 1928', color: '#5b8def' },
    { key: 'molecular', name: '分子生物学', range: '1953 — 2003', color: '#9d8cff' },
    { key: 'precision', name: '精准医学与长寿', range: '2012 — 至今', color: '#b07cff' },
  ],
  milestones: [
    { id: 'bm-1543-vesalius', era: 'anatomy', year: '1543', icon: 'microscope',
      title: '《人体的构造》', sub: 'Andreas Vesalius',
      summary: '基于解剖实证，开创现代人体解剖学。',
      story: '1543 年，Andreas Vesalius 出版《人体的构造》，以亲自解剖的人体为依据，纠正了盖伦沿用千年的错误，首次系统、精确地描绘人体结构。这部著作奠定了现代解剖学的基础，也开启了「以观察和实证取代权威」的现代医学传统。',
      tags: ['解剖学', '现代医学'],
      refs: [{ name: 'De humani corporis fabrica (1543)', url: 'https://en.wikipedia.org/wiki/De_humani_corporis_fabrica' }] },
    { id: 'bm-1628-harvey', era: 'anatomy', year: '1628', icon: 'heart-pulse',
      title: '血液循环', sub: 'William Harvey',
      summary: '证明血液循环流动，生理学奠基。',
      story: '1628 年，William Harvey 在《心血运动论》中用定量实验证明血液由心脏泵出、经动脉流向全身、再经静脉回流，形成封闭循环，推翻了盖伦的「血液消耗论」。血液循环的发现奠定了现代生理学与心血管医学的基础。',
      tags: ['生理学', '心血管'],
      refs: [{ name: 'William Harvey — 血液循环', url: 'https://en.wikipedia.org/wiki/William_Harvey' }] },
    { id: 'bm-1796-vaccine', era: 'germ', year: '1796', icon: 'syringe',
      title: '牛痘疫苗', sub: 'Edward Jenner',
      summary: '首个疫苗，开启免疫学与主动预防。',
      story: '1796 年，Edward Jenner 用牛痘脓液接种一名男孩，成功使其对天花免疫，由此发明了世界上第一个疫苗。「Vaccination」一词即源自拉丁语「牛（vacca）」。疫苗接种使天花最终在 1980 年被全球根除，成为公共卫生最伟大的成就之一。',
      tags: ['疫苗', '免疫'],
      refs: [{ name: 'Edward Jenner — vaccination', url: 'https://en.wikipedia.org/wiki/Edward_Jenner' }] },
    { id: 'bm-1860-pasteur', era: 'germ', year: '1860s', icon: 'flask-conical',
      title: '巴斯德微生物学', sub: 'Louis Pasteur',
      summary: '证实细菌致病，创立灭菌与减毒疫苗。',
      story: 'Louis Pasteur 用实验证明微生物发酵与致病，推翻「自然发生说」，创立「细菌致病论」，并发明巴氏灭菌法，研制出狂犬病等减毒疫苗。他奠定了微生物学与免疫学的基础，使医学从「对症」走向「对因」的科学阶段。',
      tags: ['微生物学', '灭菌'],
      refs: [{ name: 'Louis Pasteur', url: 'https://en.wikipedia.org/wiki/Louis_Pasteur' }] },
    { id: 'bm-1865-mendel', era: 'germ', year: '1865', icon: 'dna',
      title: '孟德尔遗传定律', sub: 'Gregor Mendel',
      summary: '豌豆实验揭示遗传规律，遗传学奠基。',
      story: '1865 年，修道士 Gregor Mendel 通过豌豆杂交实验提出「遗传因子」（基因）的分离定律与自由组合定律，揭示性状遗传的统计规律。这一成果当时被忽视，1900 年被重新发现后成为现代遗传学与分子生物学的基石，Mendel 被尊为「遗传学之父」。',
      tags: ['遗传学', '基因'],
      refs: [{ name: 'Gregor Mendel', url: 'https://en.wikipedia.org/wiki/Gregor_Mendel' }] },
    { id: 'bm-1928-penicillin', era: 'germ', year: '1928', icon: 'pill',
      title: '青霉素发现', sub: 'Alexander Fleming',
      summary: '首个抗生素，开启感染治疗的黄金时代。',
      story: '1928 年，Alexander Fleming 偶然发现青霉菌能抑制葡萄球菌生长，从中鉴定出青霉素。经 Florey 与 Chain 等人提纯量产，青霉素在二战中挽救了无数生命，成为人类第一个抗生素，开启了对细菌感染的化学治疗时代，三人共获 1945 年诺贝尔奖。',
      tags: ['抗生素', '感染'],
      refs: [{ name: 'Penicillin', url: 'https://en.wikipedia.org/wiki/Penicillin' }] },
    { id: 'bm-1953-dna', era: 'molecular', year: '1953', icon: 'dna',
      title: 'DNA 双螺旋', sub: 'Watson & Crick',
      summary: '揭示遗传物质的结构，分子生物学革命。',
      story: '1953 年，James Watson 与 Francis Crick 依据 Rosalind Franklin 的 X 射线衍射数据，提出 DNA 的双螺旋结构模型，并揭示了「碱基互补配对」如何解释遗传信息的复制与传递。这一发现开启了分子生物学时代，二人（与 Wilkins）获 1962 年诺贝尔奖。',
      tags: ['DNA', '分子生物学'],
      refs: [{ name: 'DNA double helix (1953)', url: 'https://en.wikipedia.org/wiki/Nucleic_acid_double_helix' }] },
    { id: 'bm-1978-ivf', era: 'molecular', year: '1978', icon: 'baby',
      title: '试管婴儿诞生', sub: 'Louise Brown',
      summary: '首个「试管婴儿」，辅助生殖技术突破。',
      story: '1978 年 7 月，世界上第一个「试管婴儿」Louise Brown 在英国诞生，由 Edwards 与 Steptoe 用体外受精（IVF）技术培育。IVF 让无数不孕不育夫妇得以生育，Edwards 因此获 2010 年诺贝尔奖，也引发了关于生殖伦理的广泛讨论。',
      tags: ['辅助生殖', 'IVF'],
      refs: [{ name: 'In vitro fertilisation', url: 'https://en.wikipedia.org/wiki/In_vitro_fertilisation' }] },
    { id: 'bm-2003-genome', era: 'molecular', year: '2003', icon: 'dna',
      title: '人类基因组计划完成', sub: 'Human Genome Project',
      summary: '破译人类全部基因序列，基因组时代开启。',
      story: '2003 年，国际人类基因组计划宣布完成人类基因组测序，绘制出约 30 亿个碱基对的「生命天书」。这一历时 13 年、耗资巨大的工程为理解遗传与疾病奠定了数据基础，开启了基因组学与个体化医疗的新时代。',
      tags: ['基因组', '测序'],
      refs: [{ name: 'Human Genome Project', url: 'https://en.wikipedia.org/wiki/Human_Genome_Project' }] },
    { id: 'bm-2012-crispr', era: 'precision', year: '2012', icon: 'scissors',
      title: 'CRISPR-Cas9', sub: 'Doudna & Charpentier',
      summary: '精准、廉价的基因编辑，改写生命技术。',
      story: '2012 年，Jennifer Doudna 与 Emmanuelle Charpentier 把细菌的免疫机制 CRISPR-Cas9 改造成可编程的基因编辑工具，能精准剪切任意 DNA 序列。它极大降低了基因编辑的门槛，在医学、农业上应用前景巨大，二人因此获 2020 年诺贝尔化学奖，也引发了基因伦理的激烈讨论。',
      tags: ['基因编辑', 'CRISPR'],
      refs: [{ name: 'CRISPR gene editing', url: 'https://en.wikipedia.org/wiki/CRISPR_gene_editing' }] },
    { id: 'bm-2020-mrna', era: 'precision', year: '2020', icon: 'syringe',
      title: 'mRNA 疫苗', sub: 'BioNTech / Moderna',
      summary: 'mRNA 技术首次大规模应用，疫苗研发提速。',
      story: '2020 年新冠疫情期间，BioNTech/辉瑞与 Moderna 的 mRNA 疫苗以前所未有的速度研发并获批，成为首个大规模应用的 mRNA 药物。mRNA 技术「教细胞自己制造抗原」的思路不仅改变了疫苗学，也为癌症治疗等开辟了新路径，其奠基者 Katalin Karikó 与 Drew Weissman 获 2023 年诺贝尔奖。',
      tags: ['mRNA', '疫苗'],
      refs: [{ name: 'mRNA vaccine', url: 'https://en.wikipedia.org/wiki/MRNA_vaccine' }] },
    { id: 'bm-2020-longevity', era: 'precision', year: '2020s', icon: 'sparkles',
      title: '长寿与抗衰老科学', sub: '细胞重编程 / 衰老标志',
      summary: '衰老研究从「延缓」走向「干预」，长寿科学兴起。',
      story: '近年来，随着「衰老标志（hallmarks of aging）」框架的提出、山中因子细胞重编程、以及衰老细胞清除（senolytics）等进展，衰老逐渐被视为可干预的生物过程。一批长寿研究机构与公司兴起，探索延缓衰老、延长健康寿命（healthspan）的方法，长寿科学成为生物医药的前沿热点。',
      tags: ['长寿', '抗衰老'],
      refs: [{ name: 'Hallmarks of aging', url: 'https://en.wikipedia.org/wiki/Hallmarks_of_aging' }] },
  ],
};

// ---------- 脑机接口发展史 ----------
const TL_BCI = {
  name: '脑机接口发展史', sub: '从脑电记录到神经技术商业化',
  eras: [
    { key: 'signal', name: '脑信号记录', range: '1924 — 1973', color: '#5b8def' },
    { key: 'invasive', name: '侵入式 BCI', range: '1969 — 2006', color: '#7aa2f7' },
    { key: 'clinical', name: '临床突破', range: '2006 — 2019', color: '#9d8cff' },
    { key: 'neurotech', name: '神经技术商业化', range: '2019 — 至今', color: '#b07cff' },
  ],
  milestones: [
    { id: 'bc-1924-eeg', era: 'signal', year: '1924', icon: 'activity',
      title: '脑电图 EEG', sub: 'Hans Berger',
      summary: '首次无创记录脑电，脑信号可被测量。',
      story: '1924 年 Hans Berger 首次记录到人脑电波（EEG），并发现 α 波。脑电图第一次让人能无创、实时地观察大脑的电活动，是脑机接口「读取脑信号」的技术起点，至今仍是 BCI 与神经诊断的基础工具。',
      tags: ['脑电', '信号'],
      refs: [{ name: 'Electroencephalography', url: 'https://en.wikipedia.org/wiki/Electroencephalography' }] },
    { id: 'bc-1969-fetz', era: 'invasive', year: '1969', icon: 'brain',
      title: 'Fetz 猴脑控制实验', sub: 'Eberhard Fetz',
      summary: '首个脑机控制实验，猴子「用意念」控制仪表。',
      story: '1969 年，Eberhard Fetz 训练猴子通过调节单个神经元的放电活动来控制仪表指针，获得食物奖励。这是人类首次证明「脑信号可以直接控制外部设备」——即脑机接口的核心原理，被公认为 BCI 领域的开创性实验。',
      tags: ['脑机控制', '神经元'],
      refs: [{ name: 'Fetz (1969) — operant conditioning of cortical unit', url: 'https://pubmed.ncbi.nlm.nih.gov/4974954/' }] },
    { id: 'bc-1973-term', era: 'signal', year: '1973', icon: 'signal',
      title: '「脑机接口」定名', sub: 'Jacques Vidal',
      summary: '首次提出「脑机接口（BCI）」这一术语。',
      story: '1973 年，美国加州大学洛杉矶分校的 Jacques Vidal 首次提出「脑机接口（Brain-Computer Interface）」概念，并探讨了用脑电信号与计算机直接通信的可行性。这一命名统一了此前分散的研究方向，成为整个领域公认的学科名称。',
      tags: ['术语', '脑机接口'],
      refs: [{ name: 'Jacques Vidal — BCI (1973)', url: 'https://en.wikipedia.org/wiki/Brain%E2%80%93computer_interface' }] },
    { id: 'bc-1998-kennedy', era: 'invasive', year: '1998', icon: 'cpu',
      title: '首个侵入式 BCI 植入', sub: 'Philip Kennedy',
      summary: '把电极长期植入人脑，记录单个神经元。',
      story: '1998 年，Philip Kennedy 将一种「神经营养电极」植入闭锁综合征患者脑中，实现了人类首次长期记录皮层单个神经元信号。这一突破证明了侵入式脑机接口的可行性，为后来的皮层 BCI 与神经假体奠定了基础。',
      tags: ['侵入式', '电极'],
      refs: [{ name: 'Philip Kennedy — neurotrophic electrode', url: 'https://en.wikipedia.org/wiki/Brain%E2%80%93computer_interface' }] },
    { id: 'bc-2006-braingate', era: 'clinical', year: '2006', icon: 'mouse-pointer',
      title: 'BrainGate', sub: '瘫痪患者意念控制光标',
      summary: '瘫痪患者用意念移动光标，BCI 临床里程碑。',
      story: '2006 年，BrainGate 临床试验中，一名高位截瘫患者通过植入运动皮层的电极阵列，用意念控制电脑光标、打开邮件。这是侵入式 BCI 从动物实验走向人类临床的标志性成果，证明了「意念控制」对重度瘫痪患者的现实价值。',
      tags: ['临床 BCI', '瘫痪'],
      refs: [{ name: 'BrainGate', url: 'https://en.wikipedia.org/wiki/BrainGate' }] },
    { id: 'bc-2016-typing', era: 'clinical', year: '2016', icon: 'keyboard',
      title: '意念打字', sub: '瘫痪患者意念输入',
      summary: '瘫痪患者用意念以每分钟数词的速度打字。',
      story: '2016-2017 年，多个团队（如斯坦福 BrainGate 团队）让瘫痪患者通过「想象书写」或「想象移动光标」用意念打字，速度达到每分钟数词至数十字。这些成果把 BCI 从「移动光标」推进到「通信交流」，极大改善了闭锁患者的生存质量。',
      tags: ['意念打字', '通信'],
      refs: [{ name: 'Brain-computer typing (2017)', url: 'https://elifesciences.org/articles/18554' }] },
    { id: 'bc-2019-neuralink', era: 'neurotech', year: '2019', icon: 'zap',
      title: 'Neuralink 成立发布', sub: 'Elon Musk',
      summary: '高带宽、可量产植入式 BCI，引发行业热潮。',
      story: '2019 年，Elon Musk 的 Neuralink 公开其「缝纫机式」柔性电极植入技术与芯片设计，宣称要制造高带宽、可大规模植入的脑机接口。Neuralink 的资本与工程力量极大推动了 BCI 的商业化进程，也让这一领域进入公众视野。',
      tags: ['Neuralink', '商业化'],
      refs: [{ name: 'Neuralink', url: 'https://en.wikipedia.org/wiki/Neuralink' }] },
    { id: 'bc-2024-telepathy', era: 'neurotech', year: '2024', icon: 'brain-circuit',
      title: 'Neuralink 人体植入', sub: 'Telepathy',
      summary: '首位患者用意念下棋、操控电脑。',
      story: '2024 年，Neuralink 完成首例人类植入其「Telepathy」装置，瘫痪患者 Noland Arbaugh 展示了用意念移动光标、下棋。这标志着侵入式 BCI 从学术临床试验走向企业级产品化，也把安全性、长期稳定性与伦理问题推到台前。',
      tags: ['人体植入', '神经假体'],
      refs: [{ name: 'Neuralink — Telepathy (2024)', url: 'https://en.wikipedia.org/wiki/Neuralink' }] },
  ],
};

// ---------- 综合艺术发展史 ----------
const TL_ARTS = {
  name: '综合艺术发展史', sub: '从古典美学到 AI 生成艺术',
  eras: [
    { key: 'classical', name: '古典与文艺复兴', range: '前5世纪 — 16世纪', color: '#3ddc97' },
    { key: 'modern', name: '现代主义', range: '1874 — 1940s', color: '#5b8def' },
    { key: 'contemporary', name: '当代艺术', range: '1950s — 至今', color: '#b07cff' },
  ],
  milestones: [
    { id: 'a-0500-greek', era: 'classical', year: '前5世纪', icon: 'landmark',
      title: '古希腊雕塑与帕特农神庙', sub: '古典美学',
      summary: '确立和谐、比例、理想化的古典艺术标准。',
      story: '公元前 5 世纪，古希腊在「黄金时代」创造了帕特农神庙与《掷铁饼者》等杰作，追求「高贵的单纯与静穆的伟大」，以黄金比例与理想化人体表达理性与秩序之美。古希腊确立的美学标准深刻影响了此后两千年的西方艺术。',
      tags: ['古典艺术', '美学'],
      refs: [{ name: 'Classical Greek art', url: 'https://en.wikipedia.org/wiki/Ancient_Greek_art' }] },
    { id: 'a-1503-monalisa', era: 'classical', year: '1503', icon: 'image',
      title: '《蒙娜丽莎》', sub: 'Leonardo da Vinci',
      summary: '文艺复兴人文主义与「晕涂法」的巅峰。',
      story: 'Leonardo da Vinci 约 1503 年开始创作《蒙娜丽莎》，以「晕涂法（sfumato）」营造朦胧过渡与神秘微笑，把文艺复兴对「人」的关注与对自然的精确观察结合到极致。这幅画成为世界上知名度最高的艺术作品，也是文艺复兴人文精神的象征。',
      tags: ['文艺复兴', '达芬奇'],
      refs: [{ name: 'Mona Lisa', url: 'https://en.wikipedia.org/wiki/Mona_Lisa' }] },
    { id: 'a-1512-sistine', era: 'classical', year: '1512', icon: 'brush',
      title: '西斯廷教堂天顶画', sub: 'Michelangelo',
      summary: '《创世纪》——文艺复兴壁画巅峰。',
      story: '1508-1512 年，Michelangelo 独自在西斯廷教堂穹顶绘制《创世纪》，以《创造亚当》等九幅主题画与数百人物，把人体之美与神圣叙事推向极致。这部巨作代表了文艺复兴盛期艺术与技艺的顶峰，至今仍是西方艺术最伟大的杰作之一。',
      tags: ['壁画', '米开朗基罗'],
      refs: [{ name: 'Sistine Chapel ceiling', url: 'https://en.wikipedia.org/wiki/Sistine_Chapel_ceiling' }] },
    { id: 'a-1874-impressionism', era: 'modern', year: '1874', icon: 'palette',
      title: '印象派首展', sub: 'Monet 等',
      summary: '捕捉光影瞬间，现代艺术的开端。',
      story: '1874 年，莫奈、雷诺阿等一群被官方沙龙拒绝的画家举办独立展览，莫奈的《日出·印象》被批评者讥为「印象派」，却由此得名。印象派走出画室、捕捉光影与瞬间，打破了学院派的传统，被普遍视为现代艺术的开端。',
      tags: ['印象派', '光影'],
      refs: [{ name: 'Impressionism', url: 'https://en.wikipedia.org/wiki/Impressionism' }] },
    { id: 'a-1907-cubism', era: 'modern', year: '1907', icon: 'box',
      title: '《亚威农少女》', sub: 'Pablo Picasso',
      summary: '立体主义诞生，彻底打破单点透视。',
      story: '1907 年 Picasso 创作《亚威农少女》，把对象拆解为几何块面、同时呈现多个视角，标志着立体主义的诞生。立体主义彻底颠覆了文艺复兴以来的单点透视传统，重新定义了「如何观看与再现世界」，深刻影响了此后的抽象艺术。',
      tags: ['立体主义', '毕加索'],
      refs: [{ name: 'Les Demoiselles d\'Avignon', url: 'https://en.wikipedia.org/wiki/Les_Demoiselles_d%27Avignon' }] },
    { id: 'a-1917-duchamp', era: 'modern', year: '1917', icon: 'sparkles',
      title: '杜尚《泉》', sub: 'Marcel Duchamp',
      summary: '「现成品」颠覆艺术定义，观念艺术源头。',
      story: '1917 年，Marcel Duchamp 把一个签名的男用小便池《泉》作为「现成品」提交展览，主张「艺术家选择什么，什么就是艺术」。这一惊世之举把艺术的焦点从「技艺与美感」转向「观念与语境」，成为观念艺术与当代艺术最重要的源头。',
      tags: ['现成品', '观念艺术'],
      refs: [{ name: 'Fountain (Duchamp)', url: 'https://en.wikipedia.org/wiki/Fountain_(Duchamp)' }] },
    { id: 'a-1924-surrealism', era: 'modern', year: '1924', icon: 'eye',
      title: '超现实主义', sub: 'André Breton',
      summary: '释放潜意识，梦境与现实的融合。',
      story: '1924 年 André Breton 发表《超现实主义宣言》，主张超越理性、释放潜意识，达利、马格利特等以梦境般的奇异画面探索「超现实」。超现实主义把弗洛伊德的潜意识理论引入艺术，深刻影响了绘画、摄影、电影与文学。',
      tags: ['超现实主义', '潜意识'],
      refs: [{ name: 'Surrealism', url: 'https://en.wikipedia.org/wiki/Surrealism' }] },
    { id: 'a-1940-abstract', era: 'modern', year: '1940s', icon: 'droplets',
      title: '抽象表现主义', sub: 'Jackson Pollock',
      summary: '「行动绘画」，纽约成为世界艺术中心。',
      story: '20 世纪 40-50 年代，Jackson Pollock 以「滴画（drip painting）」在画布上泼洒颜料，强调创作过程本身即艺术，形成「行动绘画」；罗斯科、德库宁等同代艺术家共同推动抽象表现主义。它标志着世界艺术中心从巴黎转向纽约，也是美国第一个本土现代艺术运动。',
      tags: ['抽象表现主义', '行动绘画'],
      refs: [{ name: 'Abstract expressionism', url: 'https://en.wikipedia.org/wiki/Abstract_expressionism' }] },
    { id: 'a-1962-pop', era: 'contemporary', year: '1962', icon: 'image',
      title: '波普艺术', sub: 'Andy Warhol',
      summary: '把消费符号搬进艺术，模糊精英与大众界限。',
      story: '1962 年，Andy Warhol 展出《金宝汤罐头》等作品，用丝网印刷大量复制玛丽莲·梦露、可口可乐等消费与流行文化符号。波普艺术把商业图像引入艺术殿堂，质疑「高雅」与「低俗」的界限，深刻影响了当代视觉文化与消费社会的美学。',
      tags: ['波普艺术', '消费文化'],
      refs: [{ name: 'Pop art — Andy Warhol', url: 'https://en.wikipedia.org/wiki/Pop_art' }] },
    { id: 'a-2020-aiart', era: 'contemporary', year: '2020s', icon: 'bot',
      title: '数字与 AI 生成艺术', sub: 'Generative Art',
      summary: '算法与模型成为创作主体，艺术边界再被挑战。',
      story: '2020 年代，随着扩散模型等生成式 AI 的兴起，Midjourney、DALL·E 等工具让「用文字生成图像」成为日常，AI 生成作品在拍卖会上高价成交、也引发著作权与「何为作者」的激烈争论。生成艺术、NFT 与 AI 共创，正在再次改写「什么是艺术」的定义。',
      tags: ['AI 艺术', '生成艺术'],
      refs: [{ name: 'Generative art', url: 'https://en.wikipedia.org/wiki/Generative_art' }] },
  ],
};

// ---------- GitHub 与开源发展史 ----------
const TL_GITHUB = {
  name: 'GitHub 与开源发展史', sub: '从 Linux 到开源大模型',
  eras: [
    { key: 'opensource', name: '开源运动', range: '1991 — 2005', color: '#3ddc97' },
    { key: 'github', name: 'GitHub 时代', range: '2008 — 2014', color: '#5b8def' },
    { key: 'ecosystem', name: '生态与云原生', range: '2014 — 2018', color: '#9d8cff' },
    { key: 'ai', name: 'AI 与开源大模型', range: '2018 — 至今', color: '#b07cff' },
  ],
  milestones: [
    { id: 'g-1991-linux', era: 'opensource', year: '1991', icon: 'terminal',
      title: 'Linux 内核', sub: 'Linus Torvalds',
      summary: '协作式开源开发，免费操作系统内核。',
      story: '1991 年，芬兰学生 Linus Torvalds 在网络上发布了自己编写的操作系统内核 Linux，并以 GPL 协议开放源码，邀请全球开发者共同改进。Linux 依靠千万开发者的协作成长为服务器、安卓手机与超级计算机的基石，成为开源运动最具代表性的成功。',
      tags: ['Linux', '开源'],
      refs: [{ name: 'Linux kernel', url: 'https://en.wikipedia.org/wiki/Linux_kernel' }] },
    { id: 'g-1998-open', era: 'opensource', year: '1998', icon: 'book-open',
      title: '「开源」定名', sub: 'Open Source Initiative',
      summary: '「开源」一词诞生，自由软件走向主流。',
      story: '1998 年，为摆脱「自由软件」一词的商业顾虑，Eric Raymond、Bruce Perens 等人提出「开源（Open Source）」并成立开源促进会（OSI），制定了开源定义。这一改名与推广让开源理念被企业界广泛接受，催生了 Linux、Apache 等商业生态。',
      tags: ['开源', 'OSI'],
      refs: [{ name: 'Open Source Initiative', url: 'https://en.wikipedia.org/wiki/Open_Source_Initiative' }] },
    { id: 'g-2005-git', era: 'opensource', year: '2005', icon: 'git-branch',
      title: 'Git 诞生', sub: 'Linus Torvalds',
      summary: '分布式版本控制，协作开发的通用工具。',
      story: '2005 年，为管理 Linux 内核开发，Linus Torvalds 设计了分布式版本控制系统 Git。Git 让每个开发者都拥有完整代码库、支持高效分支与合并，彻底取代了集中式的 SVN，成为全球软件协作的事实标准。',
      tags: ['版本控制', 'Git'],
      refs: [{ name: 'Git', url: 'https://en.wikipedia.org/wiki/Git' }] },
    { id: 'g-2008-github', era: 'github', year: '2008', icon: 'github',
      title: 'GitHub 上线', sub: '协作与社交编程',
      summary: '把 Git 变成社交平台，全球最大的代码托管社区。',
      story: '2008 年，GitHub 上线，为 Git 仓库提供了易用的网页界面，并加入 Pull Request、Issues、Fork 等协作与社交功能。它让「开源协作」变得前所未有的简单，迅速成为全球最大的代码托管与协作平台，被称作「程序员的社交网络」。',
      tags: ['代码托管', '协作'],
      refs: [{ name: 'GitHub', url: 'https://en.wikipedia.org/wiki/GitHub' }] },
    { id: 'g-2010-npm', era: 'github', year: '2010', icon: 'package',
      title: 'npm 发布', sub: 'Node.js 包管理',
      summary: 'JavaScript 生态爆炸的催化剂。',
      story: '2010 年，npm（Node Package Manager）发布，为 JavaScript/Node.js 提供包管理与依赖分发。npm 让复用与共享代码变得极简，JavaScript 生态自此爆发式增长，如今 npm 拥有数百万个包，是全世界最大的软件包仓库。',
      tags: ['包管理', 'JavaScript'],
      refs: [{ name: 'npm', url: 'https://en.wikipedia.org/wiki/Npm' }] },
    { id: 'g-2014-docker', era: 'ecosystem', year: '2014', icon: 'container',
      title: 'Docker 开源', sub: '容器化',
      summary: '「一次构建、随处运行」，云原生时代基石。',
      story: '2014 年 Docker 开源，把「容器」技术带向大众：应用及其依赖被打包成轻量、可移植的镜像，可在任何环境一致运行。Docker 极大地简化了开发、测试与部署，催生了 Kubernetes 等编排工具，成为云原生与微服务架构的基石。',
      tags: ['容器', '云原生'],
      refs: [{ name: 'Docker (software)', url: 'https://en.wikipedia.org/wiki/Docker_(software)' }] },
    { id: 'g-2015-vue', era: 'ecosystem', year: '2015', icon: 'code',
      title: 'Vue.js 1.0', sub: 'Evan You',
      summary: '渐进式前端框架，最受欢迎的开源框架之一。',
      story: '2015 年，Evan You 发布 Vue.js 1.0——一个轻量、渐进式的 JavaScript 前端框架，兼顾易上手与灵活性。Vue 凭借中文社区与清晰文档迅速流行，GitHub 星标数长期位居前端框架前列，成为与 React、Angular 并列的主流选择。',
      tags: ['前端框架', 'Vue'],
      refs: [{ name: 'Vue.js', url: 'https://en.wikipedia.org/wiki/Vue.js' }] },
    { id: 'g-2018-microsoft', era: 'ecosystem', year: '2018', icon: 'git-merge',
      title: '微软收购 GitHub', sub: '75 亿美元',
      summary: '开源与商业巨头的和解，GitHub 加速发展。',
      story: '2018 年，微软以 75 亿美元收购 GitHub。此举曾令社区担忧，但微软承诺 GitHub 保持独立运营并持续加码开源，随后 GitHub 推出免费私有仓库、Actions、Codespaces 等，用户与生态反而加速扩张，被视为「大公司拥抱开源」的标志性事件。',
      tags: ['收购', '商业与开源'],
      refs: [{ name: 'GitHub — Microsoft acquisition', url: 'https://en.wikipedia.org/wiki/GitHub' }] },
    { id: 'g-2021-copilot', era: 'ai', year: '2021', icon: 'bot',
      title: 'GitHub Copilot', sub: 'AI 结对编程',
      summary: '首个大规模 AI 编程助手，改变开发方式。',
      story: '2021 年，GitHub 与 OpenAI 合作推出 Copilot——基于大模型的 AI 编程助手，能根据注释与上下文自动补全代码。Copilot 让「AI 结对编程」成为现实，极大提升了开发效率，也开启了 AI 辅助软件开发的新时代，并引发代码版权与依赖的讨论。',
      tags: ['AI 编程', 'Copilot'],
      refs: [{ name: 'GitHub Copilot', url: 'https://en.wikipedia.org/wiki/GitHub_Copilot' }] },
    { id: 'g-2023-llm', era: 'ai', year: '2023', icon: 'star',
      title: '开源大模型浪潮', sub: 'Llama / DeepSeek 等',
      summary: '开源大模型追赶闭源，开源 AI 生态爆发。',
      story: '2023 年起，Meta 的 Llama、Mistral、DeepSeek 等开源大模型相继发布，以公开权重的方式让全球开发者可自部署、微调。开源大模型大幅降低了 AI 的使用门槛与成本，DeepSeek-R1 等更以低成本达到接近闭源推理模型的水平，推动「开源 AI」成为与大厂闭源路线并行的关键力量。',
      tags: ['开源大模型', 'AI 生态'],
      refs: [{ name: 'DeepSeek-R1 (2025)', url: 'https://arxiv.org/abs/2501.12948' }] },
  ],
};

// 板块 → 历史数据（发展史：重要人物与重点事件的详细情况）。拥有数据的板块顶部会显示「历史」标签页。
const TIMELINES = {
  politics: TL_POLITICS,
  economy: TL_ECONOMY,
  finance: TL_FINANCE,
  livelihood: TL_LIVELIHOOD,
  ecology: TL_ECOLOGY,
  energy: TL_ENERGY,
  tech: TL_TECH,
  retrieval: TL_RETRIEVAL,
  embodied: TL_EMBODIED,
  brain: TL_BRAIN,
  biomed: TL_BIOMED,
  psychology: TL_PSYCHOLOGY,
  bci: TL_BCI,
  philosophy: TL_PHILOSOPHY,
  arts: TL_ARTS,
  github: TL_GITHUB,
  math: TL_MATH,
  ai: { name: 'AI 发展史时间轴', sub: '从神经元模型到大模型', eras: TIMELINE_ERAS, milestones: AI_TIMELINE },
};

// ---------- 人物传记 ----------
// 按「时代」×「身份」分类的权威人物传记，内容基于权威百科 / 官方机构 / 权威媒体，可核验。
const BIO_ERAS = [
  { key: 'ancient', name: '古代', range: '公元前 — 15世纪' },
  { key: 'early', name: '近代', range: '16世纪 — 19世纪' },
  { key: 'modern', name: '现代', range: '20世纪' },
  { key: 'contemporary', name: '当代', range: '21世纪' },
];
const BIO_CATEGORIES = [
  { key: 'leaders', name: '国家领导人', icon: 'landmark' },
  { key: 'scientists', name: '科学家', icon: 'flask-conical' },
  { key: 'entrepreneurs', name: '巨头公司领导人', icon: 'building-2' },
  { key: 'thinkers', name: '思想家与艺术家', icon: 'palette' },
];

const BIOGRAPHIES = [
  // ---------- 国家领导人 ----------
  { id: 'qinshihuang', name: '秦始皇', era: 'ancient', category: 'leaders', years: '前259 — 前210', country: '中国', title: '秦朝开国皇帝',
    summary: '结束战国分裂，建立中国历史上第一个统一的中央集权王朝。',
    story: '嬴政于公元前 221 年灭六国、统一中国，自称「始皇帝」，建立中央集权制：推行郡县制、统一文字（小篆）、货币与度量衡，修筑长城与驰道。他以严刑峻法与焚书坑儒巩固统治，死后葬于规模宏大的兵马俑陵墓，其创立的「大一统」制度框架深刻影响了此后两千多年的中国政治。',
    achievements: ['首次统一中国，开创帝制与郡县制', '统一文字、货币、度量衡', '修筑万里长城与兵马俑'],
    tags: ['统一', '中央集权'],
    refs: [{ name: 'Qin Shi Huang', url: 'https://en.wikipedia.org/wiki/Qin_Shi_Huang' }] },
  { id: 'alexander', name: '亚历山大大帝', era: 'ancient', category: 'leaders', years: '前356 — 前323', country: '马其顿', title: '马其顿国王 · 军事统帅',
    summary: '十年东征建立横跨欧亚非的帝国，传播希腊化文明。',
    story: 'Alexander 20 岁即位，率马其顿军队东征波斯、埃及直至印度河流域，十年间建立横跨欧、亚、非的庞大帝国，未尝败绩。他师从亚里士多德，每到一地建立希腊化城市（如亚历山大城），促进了希腊文明与东方文明的交融，史称「希腊化时代」。33 岁病逝后帝国旋即分裂。',
    achievements: ['建立横跨欧亚非的帝国', '传播希腊化文明', '军事史上不败的战神'],
    tags: ['军事', '希腊化'],
    refs: [{ name: 'Alexander the Great', url: 'https://en.wikipedia.org/wiki/Alexander_the_Great' }] },
  { id: 'caesar', name: '尤利乌斯·凯撒', era: 'ancient', category: 'leaders', years: '前100 — 前44', country: '罗马', title: '罗马统帅 · 独裁官',
    summary: '征服高卢、跨过卢比孔河，为罗马帝国奠基。',
    story: 'Gaius Julius Caesar 征服高卢全境，并远征不列颠，随后率军渡过卢比孔河、发动内战，击败庞培成为罗马的独裁者。他推行历法改革（儒略历）、扩大公民权、整顿财政，为从共和国向帝国过渡奠定基础。公元前 44 年，他在元老院被政敌刺杀，「凯撒」后来成为罗马皇帝的称号。',
    achievements: ['征服高卢，扩张罗马疆域', '推行儒略历与多项改革', '奠定罗马帝国制度基础'],
    tags: ['罗马', '军事'],
    refs: [{ name: 'Julius Caesar', url: 'https://en.wikipedia.org/wiki/Julius_Caesar' }] },
  { id: 'washington', name: '乔治·华盛顿', era: 'early', category: 'leaders', years: '1732 — 1799', country: '美国', title: '美国首任总统',
    summary: '领导美国独立战争，被誉为「美国国父」。',
    story: 'George Washington 作为大陆军总司令领导美国赢得独立战争，主持制宪会议，并于 1789 年当选美国首任总统。他确立了两任总统任期与和平交接权力的传统，主动拒绝第三次连任与君主称号，其「权力克制」的精神成为美国宪政的重要遗产，被尊为「美国国父」。',
    achievements: ['领导美国独立战争获胜', '主持制定美国宪法', '确立总统任期与权力和平交接传统'],
    tags: ['美国', '建国'],
    refs: [{ name: 'George Washington', url: 'https://en.wikipedia.org/wiki/George_Washington' }] },
  { id: 'napoleon', name: '拿破仑', era: 'early', category: 'leaders', years: '1769 — 1821', country: '法国', title: '法兰西第一帝国皇帝',
    summary: '横扫欧洲的军事天才，颁布《拿破仑法典》。',
    story: 'Napoleon Bonaparte 从炮兵军官崛起，通过一系列辉煌战役称雄欧洲，1804 年加冕为法兰西第一帝国皇帝。他颁布的《拿破仑法典》确立了「法律面前人人平等、私有财产不可侵犯」等原则，成为近代大陆法系的蓝本。1815 年滑铁卢战败后被流放，最终病逝于圣赫勒拿岛。',
    achievements: ['颁布《拿破仑法典》', '横扫欧洲的军事征服', '重塑近代欧洲政治版图'],
    tags: ['法国', '法典'],
    refs: [{ name: 'Napoleon', url: 'https://en.wikipedia.org/wiki/Napoleon' }] },
  { id: 'lincoln', name: '亚伯拉罕·林肯', era: 'early', category: 'leaders', years: '1809 — 1865', country: '美国', title: '美国第 16 任总统',
    summary: '领导北方赢得内战、废除奴隶制、维护联邦统一。',
    story: 'Abraham Lincoln 在南北战争期间领导联邦（北方）取得胜利，维护了美国的统一，并于 1863 年颁布《解放黑人奴隶宣言》，推动宪法第十三修正案废除奴隶制。他发表的葛底斯堡演说以「民有、民治、民享」定义了民主政府。1865 年战争结束后不久，他在剧院被刺杀。',
    achievements: ['维护联邦统一', '颁布《解放宣言》废除奴隶制', '发表葛底斯堡演说'],
    tags: ['美国', '废奴'],
    refs: [{ name: 'Abraham Lincoln', url: 'https://en.wikipedia.org/wiki/Abraham_Lincoln' }] },
  { id: 'churchill', name: '温斯顿·丘吉尔', era: 'modern', category: 'leaders', years: '1874 — 1965', country: '英国', title: '英国首相',
    summary: '二战期间领导英国顽强抵抗纳粹。',
    story: 'Winston Churchill 在 1940 年临危受命出任英国首相，面对纳粹德国的空袭，以「我们绝不投降」的演讲鼓舞全国坚持抵抗，联合美苏最终赢得二战。他既是政治家也是作家，著有《第二次世界大战回忆录》等，1953 年获诺贝尔文学奖，被公认为 20 世纪最伟大的政治领袖之一。',
    achievements: ['领导英国取得二战胜利', '奠定英美特殊关系', '获诺贝尔文学奖'],
    tags: ['二战', '英国'],
    refs: [{ name: 'Winston Churchill', url: 'https://en.wikipedia.org/wiki/Winston_Churchill' }] },
  { id: 'mandela', name: '纳尔逊·曼德拉', era: 'modern', category: 'leaders', years: '1918 — 2013', country: '南非', title: '南非首任黑人总统',
    summary: '领导废除种族隔离制度，象征和解与自由。',
    story: 'Nelson Mandela 长期领导反种族隔离斗争，为此入狱 27 年。1990 年获释后，他推动与白人政府的和平谈判，废除种族隔离制度，并于 1994 年当选南非首任黑人总统。他倡导「真相与和解」，避免内战与报复，与德克勒克共获 1993 年诺贝尔和平奖，成为全球自由与和解的象征。',
    achievements: ['废除南非种族隔离制度', '当选首任黑人总统', '获诺贝尔和平奖'],
    tags: ['反种族隔离', '和解'],
    refs: [{ name: 'Nelson Mandela', url: 'https://en.wikipedia.org/wiki/Nelson_Mandela' }] },

  // ---------- 科学家 ----------
  { id: 'archimedes', name: '阿基米德', era: 'ancient', category: 'scientists', years: '前287 — 前212', country: '古希腊', title: '数学家 · 物理学家',
    summary: '发现浮力定律与杠杆原理，微积分思想的先声。',
    story: 'Archimedes 是古代最伟大的科学家之一，发现「浮力定律」（阿基米德原理）与杠杆原理，留下「给我一个支点，我能撬起地球」的名言。他用「穷竭法」精确计算圆面积、球体体积与圆周率，其逼近与极限思想被视作两千年后微积分的先声。',
    achievements: ['发现浮力定律与杠杆原理', '用穷竭法计算面积体积', '奠定静力学基础'],
    tags: ['数学', '物理'],
    refs: [{ name: 'Archimedes', url: 'https://en.wikipedia.org/wiki/Archimedes' }] },
  { id: 'newton', name: '艾萨克·牛顿', era: 'early', category: 'scientists', years: '1643 — 1727', country: '英国', title: '物理学家 · 数学家',
    summary: '发现万有引力与运动定律，创立微积分。',
    story: 'Isaac Newton 在《自然哲学的数学原理》中提出万有引力定律与三大运动定律，统一了天上与地上的力学；他还（与莱布尼茨各自）创立微积分，并研究光色散、发明反射望远镜。他的体系统治物理学两百余年，被誉为科学革命的高峰，深刻奠定了近代科学的方法与范式。',
    achievements: ['提出万有引力与三大运动定律', '创立微积分', '奠定经典力学与光学基础'],
    tags: ['物理学', '微积分'],
    refs: [{ name: 'Isaac Newton', url: 'https://en.wikipedia.org/wiki/Isaac_Newton' }] },
  { id: 'darwin', name: '查尔斯·达尔文', era: 'early', category: 'scientists', years: '1809 — 1882', country: '英国', title: '博物学家',
    summary: '提出自然选择进化论，彻底改变对生命的理解。',
    story: 'Charles Darwin 随「贝格尔号」环球考察后，于 1859 年出版《物种起源》，提出「自然选择」为核心的进化论：物种通过变异与适者生存不断演化。这一理论彻底改变了人类对生命起源与自身位置的理解，成为现代生物学的基石，也深刻冲击了宗教与哲学观念。',
    achievements: ['提出自然选择进化论', '出版《物种起源》', '奠定现代生物学基础'],
    tags: ['进化论', '生物学'],
    refs: [{ name: 'Charles Darwin', url: 'https://en.wikipedia.org/wiki/Charles_Darwin' }] },
  { id: 'curie', name: '玛丽·居里', era: 'modern', category: 'scientists', years: '1867 — 1934', country: '波兰 / 法国', title: '物理学家 · 化学家',
    summary: '开创放射性研究，两获诺贝尔奖。',
    story: 'Marie Curie 与丈夫皮埃尔共同研究放射性，先后发现钋与镭两种元素，并提出「放射性」概念。她因放射性研究获 1903 年诺贝尔物理学奖，又因分离出镭获 1911 年诺贝尔化学奖，成为首位两获诺贝尔奖、且是唯一在两个科学领域获奖的人。她开创了放射治疗，为科学奉献一生。',
    achievements: ['发现钋与镭', '两获诺贝尔奖（物理、化学）', '开创放射医学应用'],
    tags: ['放射性', '诺贝尔奖'],
    refs: [{ name: 'Marie Curie', url: 'https://en.wikipedia.org/wiki/Marie_Curie' }] },
  { id: 'einstein', name: '阿尔伯特·爱因斯坦', era: 'modern', category: 'scientists', years: '1879 — 1955', country: '德国 / 美国', title: '理论物理学家',
    summary: '创立相对论，解释光电效应，20 世纪物理学象征。',
    story: 'Albert Einstein 于 1905 年（「奇迹年」）发表狭义相对论、光电效应等开创性论文，后提出广义相对论，把引力解释为时空的弯曲，并预言引力波、黑洞等。他因光电效应获 1921 年诺贝尔物理学奖。相对论彻底改写了时间、空间与引力的观念，E=mc² 成为最著名的公式。',
    achievements: ['创立狭义与广义相对论', '解释光电效应（诺贝尔奖）', '预言引力波与黑洞'],
    tags: ['相对论', '物理'],
    refs: [{ name: 'Albert Einstein', url: 'https://en.wikipedia.org/wiki/Albert_Einstein' }] },
  { id: 'turing', name: '艾伦·图灵', era: 'modern', category: 'scientists', years: '1912 — 1954', country: '英国', title: '数学家 · 计算机科学之父',
    summary: '提出图灵机与图灵测试，奠定计算机科学理论基础。',
    story: 'Alan Turing 提出「图灵机」这一抽象计算模型，精确定义了「可计算性」，并证明停机问题不可判定；他还提出「图灵测试」探讨机器智能。二战期间，他领导团队破译德军「恩尼格玛」密码机，为盟军胜利作出重大贡献。他因性取向遭受迫害，英年早逝，后被追授道歉并成为 50 英镑纸币人物。',
    achievements: ['提出图灵机与可计算性理论', '提出图灵测试', '破译恩尼格玛密码'],
    tags: ['计算机', '密码学'],
    refs: [{ name: 'Alan Turing', url: 'https://en.wikipedia.org/wiki/Alan_Turing' }] },
  { id: 'hawking', name: '史蒂芬·霍金', era: 'contemporary', category: 'scientists', years: '1942 — 2018', country: '英国', title: '理论物理学家 · 宇宙学家',
    summary: '提出霍金辐射，让宇宙学走进大众。',
    story: 'Stephen Hawking 在身患渐冻症、全身瘫痪的情况下坚持研究，提出「霍金辐射」：黑洞并非只进不出，会因量子效应辐射粒子并最终蒸发。他与彭罗斯证明了广义相对论中的奇点定理，著有科普巨作《时间简史》，以通俗方式向亿万人解释宇宙，成为当代最著名的科学家之一。',
    achievements: ['提出黑洞「霍金辐射」', '证明奇点定理', '著有《时间简史》'],
    tags: ['黑洞', '宇宙学'],
    refs: [{ name: 'Stephen Hawking', url: 'https://en.wikipedia.org/wiki/Stephen_Hawking' }] },
  { id: 'tu-youyou', name: '屠呦呦', era: 'contemporary', category: 'scientists', years: '1930 — ', country: '中国', title: '药学家',
    summary: '发现青蒿素，首位获诺贝尔科学奖的中国本土科学家。',
    story: '屠呦呦受中医古籍启发，从黄花蒿中提取出抗疟疾有效成分「青蒿素」，挽救了全球数百万疟疾患者的生命。2015 年，她因青蒿素的发现获诺贝尔生理学或医学奖，成为首位获得诺贝尔科学奖项的中国本土科学家，也是首位获此奖的中国女性。',
    achievements: ['发现抗疟药物青蒿素', '获诺贝尔生理学或医学奖', '拯救全球数百万生命'],
    tags: ['医学', '青蒿素'],
    refs: [{ name: 'Tu Youyou', url: 'https://en.wikipedia.org/wiki/Tu_Youyou' }] },
  { id: 'yuan-longping', name: '袁隆平', era: 'contemporary', category: 'scientists', years: '1930 — 2021', country: '中国', title: '农学家 · 杂交水稻之父',
    summary: '培育杂交水稻，为世界粮食安全作出巨大贡献。',
    story: '袁隆平毕生致力于杂交水稻研究，成功培育出高产杂交水稻，使水稻单产大幅提高，被尊为「杂交水稻之父」。他的成果不仅保障了中国的粮食安全，也在数十个国家推广种植，为解决全球饥饿问题作出重要贡献，先后获国家最高科学技术奖等多项荣誉。',
    achievements: ['培育高产杂交水稻', '保障中国粮食安全', '向全球推广杂交水稻'],
    tags: ['农业', '粮食安全'],
    refs: [{ name: 'Yuan Longping', url: 'https://en.wikipedia.org/wiki/Yuan_Longping' }] },

  // ---------- 巨头公司领导人 ----------
  { id: 'rockefeller', name: '约翰·洛克菲勒', era: 'early', category: 'entrepreneurs', years: '1839 — 1937', country: '美国', title: '标准石油创始人',
    summary: '建立石油托拉斯，开创现代慈善事业。',
    story: 'John D. Rockefeller 创立标准石油公司，通过规模化与垂直整合一度垄断美国炼油业，成为世界首富。他的垄断做法促成美国第一部反托拉斯法的出台，公司最终被拆解。晚年他捐出大量财富，创立洛克菲勒基金会等，开创了现代大规模慈善的传统。',
    achievements: ['建立标准石油托拉斯', '成为世界首富', '开创现代慈善事业'],
    tags: ['石油', '慈善'],
    refs: [{ name: 'John D. Rockefeller', url: 'https://en.wikipedia.org/wiki/John_D._Rockefeller' }] },
  { id: 'edison', name: '托马斯·爱迪生', era: 'early', category: 'entrepreneurs', years: '1847 — 1931', country: '美国', title: '发明家 · 通用电气创始人',
    summary: '发明电灯与留声机，创办通用电气。',
    story: 'Thomas Edison 一生拥有上千项专利，发明了实用白炽灯、留声机、电影摄影机等，并建立首个商用发电与配电系统。他创立的爱迪生通用电气公司后来合并为通用电气（GE），成为工业巨头的代表。他以「发明必须实用」和实验室产业化模式，深刻改变了现代生活与创新方式。',
    achievements: ['发明实用白炽灯与留声机', '建立首个商用电力系统', '创办通用电气'],
    tags: ['发明', '电气'],
    refs: [{ name: 'Thomas Edison', url: 'https://en.wikipedia.org/wiki/Thomas_Edison' }] },
  { id: 'ford', name: '亨利·福特', era: 'modern', category: 'entrepreneurs', years: '1863 — 1947', country: '美国', title: '福特汽车创始人',
    summary: '用流水线大规模生产汽车，让汽车走进千家万户。',
    story: 'Henry Ford 创办福特汽车公司，推出平价耐用的 T 型车，并率先采用流水线大规模生产，把汽车从富人奢侈品变成大众商品，彻底改变了交通与制造业。他推行的「5 美元日薪」也提高了工人待遇，被视作大众消费时代的奠基人之一。',
    achievements: ['推出 T 型车并流水线生产', '实现汽车大众化', '革新现代制造业'],
    tags: ['汽车', '流水线'],
    refs: [{ name: 'Henry Ford', url: 'https://en.wikipedia.org/wiki/Henry_Ford' }] },
  { id: 'jobs', name: '史蒂夫·乔布斯', era: 'modern', category: 'entrepreneurs', years: '1955 — 2011', country: '美国', title: '苹果公司联合创始人',
    summary: '用 Mac、iPhone 重新定义个人电脑与智能手机。',
    story: 'Steve Jobs 与沃兹尼亚克共同创立苹果公司，推出 Macintosh 把图形界面带给大众；被逐出后创立 NeXT 与皮克斯，1997 年回归拯救濒临破产的苹果。他随后主导了 iPod、iPhone、iPad 等一系列划时代产品，把设计与体验做到极致，重新定义了个人电脑、音乐、手机与移动互联网。',
    achievements: ['推出 Macintosh 图形界面电脑', '推出 iPhone 重新定义手机', '打造苹果与皮克斯'],
    tags: ['苹果', '创新'],
    refs: [{ name: 'Steve Jobs', url: 'https://en.wikipedia.org/wiki/Steve_Jobs' }] },
  { id: 'gates', name: '比尔·盖茨', era: 'contemporary', category: 'entrepreneurs', years: '1955 — ', country: '美国', title: '微软联合创始人',
    summary: '让个人电脑普及千家万户，后投身慈善。',
    story: 'Bill Gates 与保罗·艾伦共同创立微软，开发 MS-DOS 与 Windows 操作系统，让个人电脑走进千家万户，曾长期位居世界首富。2008 年他退出日常管理，与妻子梅琳达创办比尔及梅琳达·盖茨基金会，专注全球健康、教育与发展，成为全球最大的私人慈善机构之一。',
    achievements: ['创立微软并推广 Windows', '推动个人电脑普及', '创办盖茨基金会'],
    tags: ['微软', '慈善'],
    refs: [{ name: 'Bill Gates', url: 'https://en.wikipedia.org/wiki/Bill_Gates' }] },
  { id: 'bezos', name: '杰夫·贝索斯', era: 'contemporary', category: 'entrepreneurs', years: '1964 — ', country: '美国', title: '亚马逊创始人',
    summary: '开创电子商务与云计算时代。',
    story: 'Jeff Bezos 于 1994 年创办网上书店亚马逊，逐步发展为「什么都卖的」全球最大电商平台；他力主发展的 AWS（亚马逊云）开创了云计算产业，成为亚马逊最赚钱的业务。他还创办太空公司蓝色起源。贝索斯以「客户至上」与长期主义，深刻重塑了零售与互联网基础设施。',
    achievements: ['创办全球最大电商亚马逊', '开创云计算 AWS', '创办蓝色起源'],
    tags: ['电商', '云计算'],
    refs: [{ name: 'Jeff Bezos', url: 'https://en.wikipedia.org/wiki/Jeff_Bezos' }] },
  { id: 'musk', name: '埃隆·马斯克', era: 'contemporary', category: 'entrepreneurs', years: '1971 — ', country: '美国', title: '特斯拉 / SpaceX CEO',
    summary: '推动电动车普及与可回收火箭，布局脑机接口。',
    story: 'Elon Musk 创办/领导 SpaceX、特斯拉等公司：SpaceX 实现火箭可回收与商业载人航天，大幅降低发射成本；特斯拉推动电动汽车走向主流。他还创立 Neuralink 研究脑机接口、星链布局卫星互联网。他以激进目标与工程能力，成为当代最具影响力的科技企业家之一。',
    achievements: ['实现火箭可回收（SpaceX）', '推动电动汽车普及（特斯拉）', '布局星链与 Neuralink'],
    tags: ['电动车', '航天'],
    refs: [{ name: 'Elon Musk', url: 'https://en.wikipedia.org/wiki/Elon_Musk' }] },
  { id: 'jensen-huang', name: '黄仁勋', era: 'contemporary', category: 'entrepreneurs', years: '1963 — ', country: '美国', title: '英伟达创始人兼 CEO',
    summary: '开创 GPU 时代，成为 AI 算力的核心供应商。',
    story: 'Jensen Huang（黄仁勋）1993 年联合创立英伟达（NVIDIA），发明图形处理器 GPU，让游戏与图形计算发生革命。随着深度学习崛起，GPU 凭借并行计算能力成为训练大模型的核心硬件，英伟达由此成为 AI 时代的「算力军火商」，市值一度登顶全球，黄仁勋也成为 AI 浪潮的标志性人物。',
    achievements: ['发明 GPU', '推动英伟达成为 AI 算力核心', '引领加速计算时代'],
    tags: ['GPU', 'AI 算力'],
    refs: [{ name: 'Jensen Huang', url: 'https://en.wikipedia.org/wiki/Jensen_Huang' }] },
  { id: 'buffett', name: '沃伦·巴菲特', era: 'contemporary', category: 'entrepreneurs', years: '1930 — ', country: '美国', title: '伯克希尔·哈撒韦董事长兼 CEO',
    summary: '价值投资大师，被誉为「奥马哈先知」。',
    story: 'Warren Buffett 师从价值投资奠基人格雷厄姆，1956 年创办投资合伙基金，1965 年入主纺织公司伯克希尔·哈撒韦，通过长期持有可口可乐、苹果等优秀企业，把它打造成市值数千亿美元的巨型投资帝国。他坚持「以合理价格买入优秀公司并长期持有」的价值投资理念，几十年间稳定跑赢市场，多次位居全球首富，并承诺捐出绝大部分财富。',
    achievements: ['把伯克希尔打造成投资帝国', '长期跑赢市场的价值投资', '承诺捐出绝大部分财富'],
    tags: ['价值投资', '伯克希尔'],
    refs: [{ name: 'Warren Buffett', url: 'https://en.wikipedia.org/wiki/Warren_Buffett' }] },
  { id: 'munger', name: '查理·芒格', era: 'contemporary', category: 'entrepreneurs', years: '1924 — 2023', country: '美国', title: '伯克希尔·哈撒韦副董事长',
    summary: '巴菲特的「黄金搭档」，多元思维模型的倡导者。',
    story: 'Charlie Munger 律师出身，1978 年起担任伯克希尔·哈撒韦副董事长，成为巴菲特数十年形影不离的搭档。他倡导「多元思维模型」——用心理学、数学、物理等多学科知识做决策，强调理性、耐心与「反过来想」的逆向思维。正是他推动巴菲特从「捡便宜烟蒂」转向「以合理价格买入伟大公司」，深刻塑造了伯克希尔的投资哲学。',
    achievements: ['与巴菲特共同塑造伯克希尔', '提出多元思维模型', '推动价值投资理念传播'],
    tags: ['价值投资', '多元思维模型'],
    refs: [{ name: 'Charlie Munger', url: 'https://en.wikipedia.org/wiki/Charlie_Munger' }] },
  { id: 'dalio', name: '雷·达利欧', era: 'contemporary', category: 'entrepreneurs', years: '1949 — ', country: '美国', title: '桥水基金创始人',
    summary: '创立全球最大对冲基金桥水，提出债务周期与「原则」。',
    story: 'Ray Dalio 于 1975 年创办桥水（Bridgewater），把它发展为全球规模最大的对冲基金。他提出「全天候」资产配置策略，并系统研究「债务周期」解释宏观经济的兴衰；其著作《原则》阐述了他「极度求真、极度透明」的决策文化，被商界广泛传阅。他以对宏观经济与市场机制的体系化思考著称。',
    achievements: ['创立全球最大对冲基金桥水', '提出全天候策略与债务周期理论', '著《原则》'],
    tags: ['对冲基金', '宏观投资'],
    refs: [{ name: 'Ray Dalio', url: 'https://en.wikipedia.org/wiki/Ray_Dalio' }] },
  { id: 'schwarzman', name: '苏世民', era: 'contemporary', category: 'entrepreneurs', years: '1947 — ', country: '美国', title: '黑石集团联合创始人兼 CEO',
    summary: '联合创立全球最大另类资产管理公司黑石。',
    story: 'Stephen A. Schwarzman（苏世民）1985 年与彼得·彼得森联合创立黑石集团（Blackstone），把它打造成全球最大的另类资产管理公司，管理资产规模超万亿美元。他主导了众多经典并购交易，被誉为「私募之王」，著有《苏世民：我的经验与教训》。他积极投身教育慈善，在清华大学创办「苏世民书院」培养全球领袖。',
    achievements: ['联合创立全球最大另类资管公司黑石', '主导多起经典并购', '创办清华苏世民书院'],
    tags: ['私募股权', '黑石'],
    refs: [{ name: 'Stephen A. Schwarzman', url: 'https://en.wikipedia.org/wiki/Stephen_A._Schwarzman' }] },
  { id: 'dimon', name: '杰米·戴蒙', era: 'contemporary', category: 'entrepreneurs', years: '1956 — ', country: '美国', title: '摩根大通董事长兼 CEO',
    summary: '带领摩根大通穿越金融危机，成为华尔街标志性银行家。',
    story: 'Jamie Dimon 2005 年起执掌摩根大通，把它打造为美国资产规模最大的银行。2008 年金融危机中，他带领摩根大通稳健穿越风暴，并先后收购贝尔斯登与华盛顿互惠银行，成为危机中的「中流砥柱」。他长期被视为华尔街最有影响力的银行家，多次就经济与监管政策公开发声，其年度致股东信广受关注。',
    achievements: ['带领摩根大通成为美国最大银行', '金融危机中稳健应对并收购同行', '成为华尔街标志性银行家'],
    tags: ['银行', '摩根大通'],
    refs: [{ name: 'Jamie Dimon', url: 'https://en.wikipedia.org/wiki/Jamie_Dimon' }] },

  // ---------- 思想家与艺术家 ----------
  { id: 'confucius', name: '孔子', era: 'ancient', category: 'thinkers', years: '前551 — 前479', country: '中国', title: '思想家 · 教育家',
    summary: '创立儒家学派，奠定东亚两千年思想与伦理传统。',
    story: '孔子名丘，是春秋时期的思想家与教育家，主张「仁」「礼」与「有教无类」，周游列国讲学，弟子三千。他的言行被辑录为《论语》，创立的儒家思想成为中国传统文化的核心，深刻影响了中国乃至东亚两千多年的政治、伦理与社会秩序，被誉为「至圣先师」。',
    achievements: ['创立儒家学派', '倡导「仁」与「礼」', '主张有教无类、兴办私学'],
    tags: ['儒家', '思想'],
    refs: [{ name: 'Confucius', url: 'https://en.wikipedia.org/wiki/Confucius' }] },
  { id: 'socrates', name: '苏格拉底', era: 'ancient', category: 'thinkers', years: '前469 — 前399', country: '古希腊', title: '哲学家',
    summary: '用追问催生智慧，奠定西方哲学的伦理转向。',
    story: 'Socrates 以「苏格拉底式反诘法」不断追问「什么是正义、什么是美德」，把哲学从自然研究转向对人与道德的审视。他「自知其无知」、主张「未经审视的人生不值得过」，最终以「腐蚀青年」之罪被判饮鸩而死。他本人不立文字，其思想经弟子柏拉图与色诺芬传世，被尊为西方哲学奠基人之一。',
    achievements: ['创立苏格拉底式辩证法', '推动哲学转向伦理学', '影响柏拉图与西方哲学'],
    tags: ['哲学', '伦理'],
    refs: [{ name: 'Socrates', url: 'https://en.wikipedia.org/wiki/Socrates' }] },
  { id: 'davinci', name: '列奥纳多·达·芬奇', era: 'early', category: 'thinkers', years: '1452 — 1519', country: '意大利', title: '艺术家 · 科学家',
    summary: '文艺复兴的「全才」，画出《蒙娜丽莎》与《最后的晚餐》。',
    story: 'Leonardo da Vinci 是文艺复兴时期的百科全书式天才，既是画家又是解剖学家、工程师与发明家。他创作了《蒙娜丽莎》《最后的晚餐》等传世名作，留下大量手稿涉及飞行器、人体解剖、机械等超前构想。他把艺术与科学融为一体，被誉为「文艺复兴最完美的代表」。',
    achievements: ['创作《蒙娜丽莎》与《最后的晚餐》', '研究解剖学与飞行器', '留下大量科学手稿'],
    tags: ['文艺复兴', '全才'],
    refs: [{ name: 'Leonardo da Vinci', url: 'https://en.wikipedia.org/wiki/Leonardo_da_Vinci' }] },
  { id: 'shakespeare', name: '威廉·莎士比亚', era: 'early', category: 'thinkers', years: '1564 — 1616', country: '英国', title: '剧作家 · 诗人',
    summary: '英语文学巨匠，创作《哈姆雷特》等不朽戏剧。',
    story: 'William Shakespeare 是英语世界最伟大的剧作家，创作了《哈姆雷特》《罗密欧与朱丽叶》《麦克白》《李尔王》等 30 余部戏剧与大量十四行诗。他塑造的人物与「生存还是毁灭」等台词深入人心，极大丰富了英语表达，其作品被翻译成几乎所有语言，至今仍在全球舞台上演。',
    achievements: ['创作四大悲剧等传世戏剧', '丰富英语语言', '影响世界文学与戏剧'],
    tags: ['文学', '戏剧'],
    refs: [{ name: 'William Shakespeare', url: 'https://en.wikipedia.org/wiki/William_Shakespeare' }] },
  { id: 'marx', name: '卡尔·马克思', era: 'early', category: 'thinkers', years: '1818 — 1883', country: '德国', title: '思想家 · 哲学家',
    summary: '创立马克思主义，深刻影响 20 世纪世界历史。',
    story: 'Karl Marx 与恩格斯共同创立马克思主义：在《资本论》中剖析资本主义生产方式与剩余价值，在《共产党宣言》中号召「全世界无产者联合起来」。他的历史唯物主义与阶级斗争理论深刻影响了此后的社会主义运动与世界政治格局，成为 19 世纪以来最具影响力的思想家之一。',
    achievements: ['著《资本论》与《共产党宣言》', '创立历史唯物主义', '影响世界社会主义运动'],
    tags: ['马克思主义', '政治经济学'],
    refs: [{ name: 'Karl Marx', url: 'https://en.wikipedia.org/wiki/Karl_Marx' }] },
  { id: 'mlk', name: '马丁·路德·金', era: 'modern', category: 'thinkers', years: '1929 — 1968', country: '美国', title: '民权运动领袖',
    summary: '以非暴力抗争争取种族平等，发表《我有一个梦想》。',
    story: 'Martin Luther King Jr. 以「非暴力抵抗」为原则领导美国民权运动，组织蒙哥马利公车抵制、华盛顿大游行等，1963 年发表《我有一个梦想》演说。他的斗争推动了 1964 年《民权法案》与 1965 年《投票权法案》的通过，1964 年获诺贝尔和平奖，1968 年遇刺身亡。',
    achievements: ['领导美国非暴力民权运动', '发表《我有一个梦想》', '获诺贝尔和平奖'],
    tags: ['民权', '非暴力'],
    refs: [{ name: 'Martin Luther King Jr.', url: 'https://en.wikipedia.org/wiki/Martin_Luther_King_Jr.' }] },
  { id: 'picasso', name: '巴勃罗·毕加索', era: 'modern', category: 'thinkers', years: '1881 — 1973', country: '西班牙', title: '画家 · 雕塑家',
    summary: '立体主义开创者，20 世纪最具影响力的艺术家。',
    story: 'Pablo Picasso 一生风格多变，与布拉克共同开创「立体主义」，1907 年的《亚威农少女》颠覆了单点透视传统；他创作的《格尔尼卡》以强烈画面谴责战争，成为反战艺术的象征。他高产而多产，横跨绘画、雕塑、陶艺等领域，深刻改变了现代艺术的面貌。',
    achievements: ['开创立体主义', '创作反战名作《格尔尼卡》', '作品横跨绘画雕塑等门类'],
    tags: ['立体主义', '现代艺术'],
    refs: [{ name: 'Pablo Picasso', url: 'https://en.wikipedia.org/wiki/Pablo_Picasso' }] },
];

// ---------- 首页：世界之树 ----------
// 树的层级自下而上（从初始到发展）：自然起源 → 人类社会 → 认知思想 → 创造表达 → 科技未来。
// 每层若干节点，节点即世界的具体组成部分（对应各信息板块）。
const TREE_W = 1000, TREE_H = 760, TREE_TRUNK_X = 560;
// 层级强调色：自下而上从「自然绿」渐变为「未来紫」
const LEVEL_COLORS = ['#3ddc97', '#5b8def', '#7aa2f7', '#9d8cff', '#b07cff', '#c99aff'];
const KEY_INDICATORS = {
  economy: ['GDP', 'CPI', '通胀', 'PMI', '利率', '就业', '贸易'],
  finance: ['利率', '汇率', '股市', '央行', '美联储', '债市', '黄金'],
  leading: ['PMI', 'CPI', 'PPI', 'GDP', '领先指标', '货币', '就业'],
};

const ANALYSIS_FRAMEWORKS = [
  { id: 'issue_tree', name: '问题树 / MECE' },
  { id: 'five_forces', name: '波特五力' },
  { id: 'swot', name: 'SWOT' },
  { id: 'pestel', name: 'PESTEL' },
  { id: 'dupont', name: '杜邦分析' },
  { id: 'first_principles', name: '第一性原理' },
  { id: 'dalio_debt', name: '达利欧·债务周期' },
  { id: 'compounding', name: '复利思维' },
  { id: 'circle_competence', name: '能力圈' },
  { id: 'opportunity_cost', name: '机会成本' },
  { id: 'survivorship', name: '幸存者偏差' },
  { id: 'feedback_loop', name: '反馈回路' },
  { id: 'second_order', name: '二阶效应' },
  { id: 'bayesian', name: '贝叶斯思维' },
  { id: 'antifragile', name: '反脆弱' },
];

const WORLD_TREE_LEVELS = [
  { key: 'nature', name: '自然与物质', desc: '物质·能源·生态', y: 700,
    nodes: [{ id: 'ecology', x: 560 }, { id: 'energy', x: 745 }] },
  { key: 'society', name: '社会与治理', desc: '秩序·生产·财富·民生·指标', y: 565,
    nodes: [{ id: 'politics', x: 315 }, { id: 'economy', x: 440 }, { id: 'finance', x: 555 }, { id: 'leading', x: 675 }, { id: 'livelihood', x: 795 }] },
  { key: 'life', name: '生命与健康', desc: '身体·大脑·心理·神经', y: 435,
    nodes: [{ id: 'biomed', x: 335 }, { id: 'brain', x: 485 }, { id: 'psychology', x: 635 }, { id: 'bci', x: 785 }] },
  { key: 'mind_arts', name: '思想与艺术', desc: '哲学·审美·文化·语言', y: 315,
    nodes: [{ id: 'philosophy', x: 360 }, { id: 'arts', x: 525 }, { id: 'culture', x: 690 }, { id: 'translation', x: 850 }] },
  { key: 'tools', name: '知识与工具', desc: '数学·计算机·代码·搜索·传记', y: 200,
    nodes: [{ id: 'math', x: 340 }, { id: 'computer', x: 455 }, { id: 'github', x: 560 }, { id: 'retrieval', x: 680 }, { id: 'biography', x: 810 }] },
  { key: 'future', name: '科技与智能', desc: '硬科技·具身·AI', y: 95,
    nodes: [
      { id: 'tech', x: 400 }, { id: 'embodied', x: 560 }, { id: 'ai', x: 720 },
    ] },
];

// 首个问题 → 会话标题简写（与后端 _short_title 保持一致）
function shortTitle(text, limit = 20) {
  const s = String(text || '').replace(/\s+/g, ' ').trim();
  return s.length > limit ? s.slice(0, limit).trimEnd() + '…' : s;
}

createApp({
  setup() {
    const boards = ref([]);
    const current = ref('ai');
    const home = ref(false);
    const status = ref({ api_key_configured: false });
    const tab = ref('digest');

    const articles = ref([]);
    const digest = ref(null);
    const plainExplain = ref(null);
    const busyExplain = ref(false);
    const knowledge = ref(null);
    const busyKnowledge = ref(false);
    const openNoun = ref('');
    const ranking = ref(null);
    const activeScenario = ref('');
    const busyRanking = ref(false);
    const rankingMsg = ref('');
    const activeMilestone = ref('');
    const bioEra = ref('all');
    const bioCategory = ref('all');
    const activeBio = ref('');
    const keyword = ref('');
    const minImportance = ref(0);
    const sortOrder = ref('time');
    const depthFilter = ref('all');   // 'all' | 'deep' | 'skim' 阅读深度筛选
    const busy = ref(false);
    const busyAll = ref(false);
    const refreshRunning = ref(false);
    const msg = ref('');
    const moreOpen = ref(false);
    const digestMode = ref('expert');   // 'expert' | 'plain'
    const expandedArticles = ref({});   // id -> bool
    const globalQuery = ref('');
    const globalResults = ref([]);
    const globalBusy = ref(false);
    const globalSearched = ref(false);
    const githubRank = ref('top');       // 'top' | 'trending'
    const githubLang = ref('all');
    const bioSearch = ref('');
    const politicsTimeline = ref(false);
    const marketIndicators = ref([]);
    const stockCode = ref('');
    const stockData = ref(null);
    const marketBusy = ref(false);
    const marketMsg = ref('');
    const framework = ref(null);
    const busyFramework = ref(false);
    const frameworkMsg = ref('');
    const compareA = ref('ai');
    const compareB = ref('computer');
    const compareData = ref(null);
    const compareBusy = ref(false);
    const feynmanText = ref('');
    const feynmanResult = ref('');
    const feynmanBusy = ref(false);
    const mentalModels = ref([]);
    const allFrameworks = ref([]);
    const learningLog = ref([]);
    const dueReviews = ref([]);
    const quizCard = ref(null);
    const quizRevealed = ref(false);
    const subscriptions = ref([]);
    const subTopic = ref('');
    const subNewItems = ref([]);
    const subCheckedTopic = ref('');
    const trendData = ref(null);
    const quoteBusy = ref(false);
    const quoteResult = ref('');
    const quoteFor = ref('');
    const lightMode = ref(false);
    const podcastSearch = ref('');
    const podcastResults = ref([]);
    const podcastSearchBusy = ref(false);
    const transferResult = ref('');
    const transferBusy = ref(false);
    const compareInsight = ref('');

    const sessions = ref([]);
    const activeSession = ref('');
    const messages = ref([]);
    const question = ref('');
      const streaming = ref(false);
      const streamText = ref('');
      const webSearch = ref(false);
      const chatMode = ref('chat');     // 'chat' | 'research' | 'analysis'
      const analysisFramework = ref('issue_tree');
      const toolOpen = ref(false);
      const toolMode = ref('graph');
      const toolInput = ref('');
      const toolData = ref('');
      const toolResult = ref('');
      const toolBusy = ref(false);
      const msgBox = ref(null);
    const pendingDelete = ref(null);
    const deletingSession = ref(false);
    const sessionMsg = ref('');

    // ---------- 全局笔记本（跨板块，自动保存） ----------
    const notes = ref([]);
    const noteOpen = ref(false);
    const activeNoteId = ref(null);
    const noteContent = ref('');
    const noteDirty = ref(false);
    const noteSaveState = ref('');   // '' | 'saving' | 'saved' | 错误信息文本
    const noteEditor = ref(null);
    const contentArea = ref(null);
    let noteSaveTimer = null;
    let noteSplit = null;

    // ---------- 板块搜索要求（用户自定义） ----------
    const searchReq = ref('');
    const searchReqOpen = ref(false);
    const searchReqDraft = ref('');
    const savingSearchReq = ref(false);
    const searchReqMsg = ref('');

    const currentBoard = computed(() =>
      boards.value.find(b => b.id === current.value) || { id: current.value, name: '…', icon: '🌐', desc: '' }
    );
    // 世界之树：把 14 个板块按「从初始到发展」组织成层级树（自下而上）
    const worldTree = computed(() => {
      const nameMap = Object.fromEntries(boards.value.map(b => [b.id, b]));
      const levels = WORLD_TREE_LEVELS.map((lv, li) => ({
        key: lv.key, name: lv.name, desc: lv.desc, y: lv.y, level: li,
        nodes: lv.nodes.map((n, ni) => ({
          id: n.id, x: n.x, y: lv.y, level: li,
          name: nameMap[n.id] ? nameMap[n.id].name : n.id,
          desc: nameMap[n.id] ? nameMap[n.id].desc : '',
          icon: boardIcon(n.id),
          delay: li * 0.22 + ni * 0.06,
        })),
      }));
      const allNodes = levels.flatMap(lv => lv.nodes);
      return {
        levels,
        allNodes,
        sideNodes: allNodes.filter(n => n.x !== TREE_TRUNK_X),
        axisNodes: allNodes.filter(n => n.x === TREE_TRUNK_X),
      };
    });
    // 侧栏分组：按世界树的分类，把板块归组展示
    const boardGroups = computed(() => {
      const nameMap = Object.fromEntries(boards.value.map(b => [b.id, b]));
      return WORLD_TREE_LEVELS
        .map(lv => ({
          name: lv.name,
          boards: lv.nodes.map(n => nameMap[n.id]).filter(Boolean),
        }))
        .filter(g => g.boards.length);
    });
    const knowledgeEnabled = computed(() =>
      (status.value.knowledge_boards || []).includes(current.value)
    );
    const rankingEnabled = computed(() =>
      (status.value.ranking_boards || []).includes(current.value)
    );
    const timelineData = computed(() => TIMELINES[current.value] || null);
    const timelineEnabled = computed(() => !!timelineData.value);
    const timelineGroups = computed(() => {
      const t = timelineData.value;
      if (!t) return [];
      return t.eras.map(era => ({
        ...era,
        milestones: t.milestones.filter(m => m.era === era.key),
      })).filter(g => g.milestones.length);
    });
    const biographyEnabled = computed(() => current.value === 'biography');
    const bioEraOptions = computed(() => [{ key: 'all', name: '全部时代' }, ...BIO_ERAS]);
    const bioCategoryOptions = computed(() => [{ key: 'all', name: '全部身份' }, ...BIO_CATEGORIES]);
    const filteredBios = computed(() => {
      const q = (bioSearch.value || '').trim().toLowerCase();
      return BIOGRAPHIES.filter(b => {
        if (bioEra.value !== 'all' && b.era !== bioEra.value) return false;
        if (bioCategory.value !== 'all' && b.category !== bioCategory.value) return false;
        if (q) {
          const hay = [b.name, b.country, b.title, b.summary, (b.tags || []).join(' ')].join(' ').toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      });
    });
    const activeBioData = computed(() => BIOGRAPHIES.find(b => b.id === activeBio.value) || null);
    const relatedBios = computed(() => {
      const p = activeBioData.value;
      if (!p) return [];
      return BIOGRAPHIES.filter(b => b.id !== p.id &&
        (b.category === p.category || b.era === p.era || b.country === p.country)).slice(0, 8);
    });

    // B1 关键指标卡
    const indicators = computed(() => KEY_INDICATORS[current.value] || []);

    // C2 GitHub 双榜 + 语言过滤
    const githubLangs = computed(() => {
      const s = new Set();
      for (const a of articles.value) {
        const m = (a.content || '').match(/语言：([^\n]+)/);
        if (m && m[1] && m[1].trim() !== '-') s.add(m[1].trim());
      }
      return [...s].sort();
    });
    const displayedArticles = computed(() => {
      let list = articles.value;
      if (current.value === 'github') {
        list = list.filter(a => {
          const isTop = (a.source_name || '').includes('高星榜');
          const isTrending = (a.source_name || '').includes('高增长');
          if (githubRank.value === 'top' && !isTop) return false;
          if (githubRank.value === 'trending' && !isTrending) return false;
          if (githubLang.value !== 'all') {
            const m = (a.content || '').match(/语言：([^\n]+)/);
            if (!m || m[1].trim() !== githubLang.value) return false;
          }
          return true;
        });
      }
      if (depthFilter.value !== 'all') {
        list = list.filter(a => (a.read_depth || 'skim') === depthFilter.value);
      }
      return list;
    });

    // C3 事件时间线（politics 按日期分组）
    const politicsTimelineGroups = computed(() => {
      const byDay = {};
      const sorted = [...articles.value].sort((x, y) =>
        (y.published_at || '').localeCompare(x.published_at || ''));
      for (const a of sorted) {
        const d = (a.published_at || a.created_at || '').slice(0, 10);
        (byDay[d] = byDay[d] || []).push(a);
      }
      return Object.entries(byDay).map(([date, items]) => ({ date, items }));
    });
    const marketEnabled = computed(() => ['economy', 'finance', 'leading'].includes(current.value));
    const activeScenarioData = computed(() => {
      const list = (ranking.value && ranking.value.scenarios) || [];
      return list.find(s => s.id === activeScenario.value) || list[0] || null;
    });
    const scenarioGroups = computed(() => {
      const list = (ranking.value && ranking.value.scenarios) || [];
      const map = new Map(list.map(s => [s.id, s]));
      const used = new Set();
      const groups = [];
      for (const g of SCENARIO_GROUPS) {
        const items = g.ids.map(id => map.get(id)).filter(Boolean);
        items.forEach(s => used.add(s.id));
        if (items.length) groups.push({ title: g.title, items });
      }
      const rest = list.filter(s => !used.has(s.id));
      if (rest.length) groups.push({ title: '其他', items: rest });
      return groups;
    });
    const scenarioOrder = computed(() => scenarioGroups.value.flatMap(g => g.items.map(s => s.id)));
    const activeSessionTitle = computed(() => {
      const s = sessions.value.find(x => x.id === activeSession.value);
      return s ? s.title : '新对话';
    });

    async function api(path, opts = {}) {
      const r = await fetch(path, opts);
      if (!r.ok) {
        let detail = r.statusText;
        try { detail = (await r.json()).detail || detail; } catch (_) {}
        throw new Error(detail);
      }
      return r.json();
    }

    async function loadBoards() {
      boards.value = await api('/api/boards');
      status.value = await api('/api/status');
    }

    // ---------- 首页（世界之树） ----------
    function goHome() {
      home.value = true;
    }
    function branchPath(n) {
      const mx = (TREE_TRUNK_X + n.x) / 2;
      return `M ${TREE_TRUNK_X} ${n.y} Q ${mx} ${n.y - 26} ${n.x} ${n.y}`;
    }
    function nodeStyle(n) {
      return {
        left: (n.x / TREE_W * 100) + '%',
        top: (n.y / TREE_H * 100) + '%',
        animationDelay: n.delay + 's',
        '--nc': LEVEL_COLORS[n.level] || '#5b8def',
      };
    }
    function levelStyle(lv) {
      return {
        top: (lv.y / TREE_H * 100) + '%',
        animationDelay: (lv.level * 0.22) + 's',
      };
    }

    async function selectBoard(id) {
      home.value = false;
      current.value = id;
      tab.value = 'digest';
      keyword.value = '';
      minImportance.value = 0;
      rankingMsg.value = '';
      activeMilestone.value = '';
      bioEra.value = 'all';
      bioCategory.value = 'all';
      activeBio.value = '';
      openNoun.value = '';
      searchReqOpen.value = false;
      searchReqMsg.value = '';
      digestMode.value = 'expert';
      moreOpen.value = false;
      feynmanText.value = '';
      feynmanResult.value = '';
      transferResult.value = '';
      stockData.value = null;
      marketMsg.value = '';
      frameworkMsg.value = '';
      compareData.value = null;
      depthFilter.value = 'all';
      if (id !== 'papers' && id !== 'biography' && sortOrder.value === 'heat') sortOrder.value = 'time';
      await Promise.all([loadDigest(), loadArticles(), loadPlainExplain(), loadKnowledge(), loadRanking(), loadSessions(), loadSearchReq()]);
    }

    async function loadSearchReq() {
      searchReq.value = (await api(`/api/${current.value}/search-req`)).requirement || '';
    }
    function toggleSearchReq() {
      searchReqOpen.value = !searchReqOpen.value;
      if (searchReqOpen.value) {
        searchReqDraft.value = searchReq.value;
        searchReqMsg.value = '';
      }
    }
    function cancelSearchReq() {
      searchReqOpen.value = false;
      searchReqMsg.value = '';
    }
    async function saveSearchReq() {
      if (savingSearchReq.value) return;
      savingSearchReq.value = true;
      searchReqMsg.value = '';
      try {
        await api(`/api/${current.value}/search-req`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ requirement: searchReqDraft.value }),
        });
        searchReq.value = searchReqDraft.value.trim();
        searchReqOpen.value = false;
        searchReqMsg.value = '已保存，下次刷新资讯时生效';
      } catch (e) {
        searchReqMsg.value = '保存失败：' + e.message;
      } finally {
        savingSearchReq.value = false;
      }
    }

    async function loadDigest() {
      digest.value = await api(`/api/${current.value}/digest`);
    }

    async function loadPlainExplain() {
      plainExplain.value = await api(`/api/${current.value}/plain-explain`);
    }

    async function genExplain() {
      busyExplain.value = true;
      try {
        const r = await api(`/api/${current.value}/plain-explain`, { method: 'POST' });
        plainExplain.value = { content: r.content, stale: false, created_at: '刚刚' };
      } catch (e) {
        msg.value = '⚠️ 解读生成失败：' + e.message;
      } finally {
        busyExplain.value = false;
      }
    }

    async function loadKnowledge() {
      if (!knowledgeEnabled.value) { knowledge.value = null; return; }
      knowledge.value = await api(`/api/${current.value}/knowledge-points`);
    }

    async function genKnowledge() {
      busyKnowledge.value = true;
      try {
        const r = await api(`/api/${current.value}/knowledge-points`, { method: 'POST' });
        knowledge.value = { ...r, supported: true, created_at: '刚刚', stale: false };
        openNoun.value = '';
      } catch (e) {
        msg.value = '⚠️ 学科学习生成失败：' + e.message;
      } finally {
        busyKnowledge.value = false;
      }
    }

    function toggleNoun(key) {
      openNoun.value = (openNoun.value === key) ? '' : key;
    }

    async function loadRanking() {
      if (!rankingEnabled.value) { ranking.value = null; return; }
      const r = await api(`/api/${current.value}/ai-ranking`);
      ranking.value = r;
      const list = (r && r.scenarios) || [];
      if (list.length && !list.some(s => s.id === activeScenario.value)) {
        let saved = '';
        try { saved = localStorage.getItem(`infohub.ranking.${current.value}.scenario`) || ''; } catch (_) {}
        activeScenario.value = list.some(s => s.id === saved) ? saved : list[0].id;
      }
    }

    function selectScenario(id) {
      activeScenario.value = id;
      try { localStorage.setItem(`infohub.ranking.${current.value}.scenario`, id); } catch (_) {}
    }

    function moveScenario(step) {
      const ids = scenarioOrder.value;
      if (!ids.length) return;
      const idx = ids.indexOf(activeScenario.value);
      const nextId = ids[(idx + step + ids.length) % ids.length];
      selectScenario(nextId);
      nextTick(() => {
        const el = document.querySelector(`.rk-scene[data-id="${nextId}"]`);
        if (el) el.focus();
      });
    }

    async function updateRanking() {
      if (busyRanking.value) return;
      busyRanking.value = true;
      rankingMsg.value = '正在结合最新 AI 资讯重新评估排行，请稍候（约 30-90 秒，本次会产生少量 token 费用）…';
      try {
        const r = await api(`/api/${current.value}/ai-ranking`, { method: 'POST' });
        ranking.value = r;
        const notes = (r.update_summary || []).filter(Boolean);
        rankingMsg.value = `✅ 排行已更新（${r.updated_at || '今日'}）` +
          (notes.length ? `：${notes[0]}${notes.length > 1 ? ` 等 ${notes.length} 条说明，详见底部「榜单说明与数据来源」。` : ''}` : '');
        if (r.scenarios && r.scenarios.length && !r.scenarios.some(s => s.id === activeScenario.value)) {
          activeScenario.value = r.scenarios[0].id;
        }
      } catch (e) {
        rankingMsg.value = '❌ 更新失败：' + e.message;
      } finally {
        busyRanking.value = false;
      }
    }

    function selectMilestone(id) {
      activeMilestone.value = activeMilestone.value === id ? '' : id;
    }

    function selectBio(id) {
      activeBio.value = activeBio.value === id ? '' : id;
    }
    function bioCat(key) {
      return BIO_CATEGORIES.find(c => c.key === key) || { key, name: key, icon: 'user' };
    }
    function bioEraName(key) {
      const e = BIO_ERAS.find(e => e.key === key);
      return e ? e.name : key;
    }

    async function loadArticles() {
      const q = encodeURIComponent(keyword.value.trim());
      articles.value = await api(
        `/api/${current.value}/articles?limit=80&min_importance=${minImportance.value}&keyword=${q}&order=${sortOrder.value}`
      );
    }

    async function refreshBoard() {
      busy.value = true;
      msg.value = '正在抓取并分析，请稍候（首次可能需 1-2 分钟）…';
      try {
        const r = await api(`/api/${current.value}/refresh`, { method: 'POST' });
        msg.value = `✅ 完成：新增 ${r.new ?? 0} 条，去重 ${r.duplicates ?? 0} 条，摘要 ${r.summarized ?? 0} 条${r.warning ? ' · ' + r.warning : ''}`;
        await loadBoards();
        await Promise.all([loadDigest(), loadArticles(), loadPlainExplain(), loadKnowledge(), loadRanking()]);
      } catch (e) {
        msg.value = '❌ 刷新失败：' + e.message;
      } finally {
        busy.value = false;
      }
    }

    async function refreshAll() {
      msg.value = '已提交后台刷新…';
      try {
        const r = await api('/api/refresh-all', { method: 'POST' });
        msg.value = r.started
          ? '后台刷新中，完成后自动更新（期间可正常使用）…'
          : (r.message || '刷新已在后台进行中');
        if (r.started) pollRefresh();
      } catch (e) {
        msg.value = '❌ 刷新失败：' + e.message;
      }
    }

    async function pollRefresh() {
      refreshRunning.value = true;
      for (let i = 0; i < 360; i++) {  // 每 5 秒轮询，最多 30 分钟
        await new Promise(res => setTimeout(res, 5000));
        let s = null;
        try { s = await api('/api/refresh-status'); } catch (_) { /* 忽略单次轮询失败 */ }
        if (s && !s.running) {
          msg.value = `✅ 全部板块刷新完成，共新增 ${s.total_new || 0} 条。`;
          refreshRunning.value = false;
          try {
            await loadBoards();
            await Promise.all([loadDigest(), loadArticles(), loadPlainExplain(), loadKnowledge(), loadRanking(), loadSessions()]);
          } catch (_) { /* 数据加载失败不影响状态复位 */ }
          return;
        }
      }
      refreshRunning.value = false;
    }

    // ---------- 会话（每个板块独立） ----------
    async function loadSessions() {
      sessions.value = await api(`/api/${current.value}/sessions`);
      if (!sessions.value.find(s => s.id === activeSession.value)) {
        activeSession.value = sessions.value.length ? sessions.value[0].id : '';
      }
      messages.value = [];
      if (activeSession.value) await loadMessages();
    }

    async function loadMessages() {
      messages.value = await api(`/api/${current.value}/sessions/${activeSession.value}/messages`);
      scrollBottom();
    }

    async function newSession() {
      sessionMsg.value = '';
      const s = await api(`/api/${current.value}/sessions`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: '新对话 ' + new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }) }),
      });
      await loadSessions();
      activeSession.value = s.session_id;
      messages.value = [];
      question.value = '';
    }

    async function openSession(id) {
      activeSession.value = id;
      sessionMsg.value = '';
      await loadMessages();
    }

    function askDeleteSession(session) {
      sessionMsg.value = '';
      pendingDelete.value = session;
    }

    function cancelDeleteSession() {
      if (deletingSession.value) return;
      pendingDelete.value = null;
    }

    async function confirmDeleteSession() {
      const s = pendingDelete.value;
      if (!s || deletingSession.value) return;
      deletingSession.value = true;
      try {
        await api(`/api/${current.value}/sessions/${s.id}`, { method: 'DELETE' });
        pendingDelete.value = null;
        await loadSessions();
      } catch (e) {
        pendingDelete.value = null;
        sessionMsg.value = '删除失败：' + e.message;
      } finally {
        deletingSession.value = false;
      }
    }

    function scrollBottom() {
      nextTick(() => { if (msgBox.value) msgBox.value.scrollTop = msgBox.value.scrollHeight; });
    }

    async function sendDeepResearch(q) {
      streaming.value = true;
      streamText.value = '🧭 规划问题…';
      scrollBottom();
      try {
        const resp = await fetch(`/api/${current.value}/deep-research`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ question: q, session_id: activeSession.value }),
        });
        if (!resp.ok) throw new Error(resp.statusText);
        const reader = resp.body.getReader();
        const decoder = new TextDecoder('utf-8');
        const stage = { planner: '🧭 拆分问题…', researcher: '🔍 并行研究…', editor: '✍️ 综合成文…' };
        let buf = '';
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buf += decoder.decode(value, { stream: true });
          let idx;
          while ((idx = buf.indexOf('\n\n')) >= 0) {
            const chunk = buf.slice(0, idx);
            buf = buf.slice(idx + 2);
            for (const line of chunk.split('\n')) {
              if (!line.startsWith('data:')) continue;
              const data = line.slice(5).trim();
              if (data === '[DONE]') continue;
              let ev = null;
              try { ev = JSON.parse(data); } catch (_) { continue; }
              if (!ev || !ev.event) continue;
              const a = ev.agent;
              const p = ev.payload || {};
              if (ev.event === 'agent.start') {
                streamText.value = stage[a] || ('⚙️ ' + (a || '') + '…');
              } else if (ev.event === 'agent.result') {
                if (a === 'planner') streamText.value = `🧭 已拆分 ${p.subtasks || 0} 个子问题，开始并行研究…`;
                else if (a === 'researcher') streamText.value = '🔍 研究完成，正在综合成文…';
                else if (a === 'editor' && p.report) streamText.value = p.report;
              } else if (ev.event === 'run.complete') {
                if (ev.report) streamText.value = ev.report;
              } else if (ev.event === 'agent.error') {
                streamText.value = '⚠️ ' + (ev.message || '深度研究失败');
              } else if (ev.event === 'budget.warn') {
                streamText.value = '⚠️ ' + (ev.message || '已超出预算');
              }
              scrollBottom();
            }
          }
        }
        messages.value.push({ role: 'assistant', content: streamText.value || '（无输出）' });
      } catch (e) {
        messages.value.push({ role: 'assistant', content: '⚠️ 深度研究失败：' + e.message });
      } finally {
        streaming.value = false;
        streamText.value = '';
        scrollBottom();
        try { sessions.value = await api(`/api/${current.value}/sessions`); } catch (_) {}
      }
    }

    async function sendDeepAnalysis(q) {
      streaming.value = true;
      streamText.value = '🌳 搭建问题树…';
      scrollBottom();
      try {
        const resp = await fetch(`/api/${current.value}/deep-analysis`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ question: q, session_id: activeSession.value, framework: analysisFramework.value }),
        });
        if (!resp.ok) throw new Error(resp.statusText);
        const reader = resp.body.getReader();
        const decoder = new TextDecoder('utf-8');
        const stage = { structure: '🌳 搭建问题树…', researcher: '🔍 分支研究…', domain: '🎭 多视角洞察…', hypothesis: '🧪 检验假设…', editor: '✍️ 综合成文…' };
        let buf = '';
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buf += decoder.decode(value, { stream: true });
          let idx;
          while ((idx = buf.indexOf('\n\n')) >= 0) {
            const chunk = buf.slice(0, idx);
            buf = buf.slice(idx + 2);
            for (const line of chunk.split('\n')) {
              if (!line.startsWith('data:')) continue;
              const data = line.slice(5).trim();
              if (data === '[DONE]') continue;
              let ev = null;
              try { ev = JSON.parse(data); } catch (_) { continue; }
              if (!ev || !ev.event) continue;
              const a = ev.agent;
              const p = ev.payload || {};
              if (ev.event === 'agent.start') {
                streamText.value = stage[a] || ('⚙️ ' + (a || '') + '…');
              } else if (ev.event === 'agent.result') {
                if (a === 'editor' && p.report) streamText.value = p.report;
                else streamText.value = '✅ ' + (a || '') + ' 完成';
              } else if (ev.event === 'run.complete') {
                if (ev.report) streamText.value = ev.report;
              } else if (ev.event === 'agent.error') {
                streamText.value = '⚠️ ' + (ev.message || '结构化分析失败');
              } else if (ev.event === 'budget.warn') {
                streamText.value = '⚠️ ' + (ev.message || '已超出预算');
              }
              scrollBottom();
            }
          }
        }
        messages.value.push({ role: 'assistant', content: streamText.value || '（无输出）' });
      } catch (e) {
        messages.value.push({ role: 'assistant', content: '⚠️ 结构化分析失败：' + e.message });
      } finally {
        streaming.value = false;
        streamText.value = '';
        scrollBottom();
        try { sessions.value = await api(`/api/${current.value}/sessions`); } catch (_) {}
      }
    }

    async function sendMetaAnalysis(q) {
      streaming.value = true;
      streamText.value = '🧭 选择分析框架…';
      scrollBottom();
      try {
        const resp = await fetch(`/api/${current.value}/meta-analysis`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ question: q, session_id: activeSession.value }),
        });
        if (!resp.ok) throw new Error(resp.statusText);
        const reader = resp.body.getReader();
        const decoder = new TextDecoder('utf-8');
        const stage = { router: '🧭 选择分析框架…', framework_analysis: '🧩 多框架并行分析…', synthesizer: '🧠 首席分析师合成…' };
        let buf = '';
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buf += decoder.decode(value, { stream: true });
          let idx;
          while ((idx = buf.indexOf('\n\n')) >= 0) {
            const chunk = buf.slice(0, idx);
            buf = buf.slice(idx + 2);
            for (const line of chunk.split('\n')) {
              if (!line.startsWith('data:')) continue;
              const data = line.slice(5).trim();
              if (data === '[DONE]') continue;
              let ev = null;
              try { ev = JSON.parse(data); } catch (_) { continue; }
              if (!ev || !ev.event) continue;
              const a = ev.agent;
              const p = ev.payload || {};
              if (ev.event === 'agent.start') {
                streamText.value = stage[a] || ('⚙️ ' + (a || '') + '…');
              } else if (ev.event === 'agent.result') {
                if (a === 'router' && p.names) {
                  streamText.value = '🧭 已选框架：' + (p.names || []).join('、') + '，开始并行分析…';
                } else if (a === 'synthesizer' && p.report) {
                  streamText.value = p.report;
                } else {
                  streamText.value = '✅ ' + (a || '') + ' 完成';
                }
              } else if (ev.event === 'run.complete') {
                if (ev.report) streamText.value = ev.report;
              } else if (ev.event === 'agent.error') {
                streamText.value = '⚠️ ' + (ev.message || '全能分析失败');
              } else if (ev.event === 'budget.warn') {
                streamText.value = '⚠️ ' + (ev.message || '已超出预算');
              }
              scrollBottom();
            }
          }
        }
        messages.value.push({ role: 'assistant', content: streamText.value || '（无输出）' });
      } catch (e) {
        messages.value.push({ role: 'assistant', content: '⚠️ 全能分析失败：' + e.message });
      } finally {
        streaming.value = false;
        streamText.value = '';
        scrollBottom();
        try { sessions.value = await api(`/api/${current.value}/sessions`); } catch (_) {}
      }
    }

    async function runTool() {
      if (toolBusy.value) return;
      toolBusy.value = true;
      toolResult.value = '运行中…';
      try {
        let r;
        if (toolMode.value === 'graph') {
          const q = encodeURIComponent(toolInput.value.trim());
          r = await api(`/api/${current.value}/graph?entity=${q}&hops=1`);
        } else if (toolMode.value === 'calc') {
          r = await api(`/api/${current.value}/calc`, {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ task: toolInput.value.trim(), data: toolData.value }),
          });
        } else {
          r = await api(`/api/${current.value}/chart`, {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ data: toolData.value || toolInput.value }),
          });
        }
        toolResult.value = JSON.stringify(r, null, 2);
      } catch (e) {
        toolResult.value = '⚠️ ' + e.message;
      } finally {
        toolBusy.value = false;
      }
    }

    function toggleArticle(id) {
      expandedArticles.value[id] = !expandedArticles.value[id];
    }

    async function runGlobalSearch() {
      const q = globalQuery.value.trim();
      if (!q || globalBusy.value) return;
      globalBusy.value = true;
      globalSearched.value = true;
      try {
        const r = await api(`/api/search?q=${encodeURIComponent(q)}`);
        globalResults.value = r.results || [];
      } catch (e) {
        globalResults.value = [];
        msg.value = '搜索失败：' + e.message;
      } finally {
        globalBusy.value = false;
      }
    }

    function openGlobalSearch() {
      home.value = false;
      tab.value = 'search';
      runGlobalSearch();
    }

    function setIndicator(kw) {
      keyword.value = kw;
      loadArticles();
    }

    async function loadMarket() {
      marketBusy.value = true;
      marketMsg.value = '';
      try {
        const r = await api(`/api/${current.value}/market/indicators`);
        marketIndicators.value = r.indicators || [];
      } catch (e) {
        marketMsg.value = '加载失败：' + e.message;
      } finally {
        marketBusy.value = false;
      }
    }

    async function analyzeStock() {
      const code = stockCode.value.trim();
      if (!code || marketBusy.value) return;
      marketBusy.value = true;
      marketMsg.value = '';
      stockData.value = null;
      try {
        stockData.value = await api(`/api/${current.value}/market/stock?code=${encodeURIComponent(code)}`);
      } catch (e) {
        marketMsg.value = '分析失败：' + e.message;
      } finally {
        marketBusy.value = false;
      }
    }

    function openMarket() {
      tab.value = 'market';
      moreOpen.value = false;
      loadMarket();
      loadTrend();
    }

    function linePoints(values, w = 200, h = 60) {
      const xs = (values || []).filter(v => v !== null && v !== undefined && !isNaN(v));
      if (xs.length < 2) return '';
      const min = Math.min(...xs), max = Math.max(...xs);
      const range = (max - min) || 1;
      return xs.map((v, i) => {
        const x = (i / (xs.length - 1)) * w;
        const y = h - ((v - min) / range) * (h - 4) - 2;
        return x.toFixed(1) + ',' + y.toFixed(1);
      }).join(' ');
    }

    async function loadFramework() {
      framework.value = null;
      frameworkMsg.value = '';
      try {
        framework.value = await api(`/api/${current.value}/domain-framework`);
      } catch (e) {
        frameworkMsg.value = '加载失败：' + e.message;
      }
    }

    async function genFramework() {
      if (busyFramework.value) return;
      busyFramework.value = true;
      frameworkMsg.value = '';
      try {
        framework.value = await api(`/api/${current.value}/domain-framework`, { method: 'POST' });
      } catch (e) {
        frameworkMsg.value = '生成失败：' + e.message;
      } finally {
        busyFramework.value = false;
      }
    }

    function openFramework() {
      tab.value = 'framework';
      moreOpen.value = false;
      loadFramework();
      loadKnowledge();
    }

    function lookupTerm(term) {
      globalQuery.value = term;
      openGlobalSearch();
    }

    async function loadCompare() {
      compareBusy.value = true;
      compareData.value = null;
      compareInsight.value = '';
      try {
        const r = await api('/api/compare', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ board_a: compareA.value, board_b: compareB.value }),
        });
        compareData.value = { a: r.framework_a, b: r.framework_b };
        compareInsight.value = r.insight || '';
      } catch (e) {
        compareData.value = null;
        compareInsight.value = '⚠️ ' + e.message;
      } finally {
        compareBusy.value = false;
      }
    }

    function openCompare() {
      tab.value = 'compare';
      moreOpen.value = false;
      loadCompare();
    }

    function exportMd(kind) {
      window.open(`/api/${current.value}/export/${kind}`, '_blank');
    }

    async function loadSubscriptions() {
      try { subscriptions.value = (await api('/api/subscriptions')).subscriptions || []; } catch (_) {}
    }

    async function addSubscription() {
      const t = subTopic.value.trim();
      if (!t) return;
      try {
        await api('/api/subscriptions', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ topic: t }),
        });
        subTopic.value = '';
        await loadSubscriptions();
      } catch (e) { msg.value = '订阅失败：' + e.message; }
    }

    async function removeSubscription(id) {
      try {
        await api(`/api/subscriptions/${id}`, { method: 'DELETE' });
        await loadSubscriptions();
      } catch (e) { msg.value = '删除失败：' + e.message; }
    }

    async function checkSubscription(id) {
      try {
        const r = await api(`/api/subscriptions/${id}/check`, { method: 'POST' });
        subNewItems.value = r.new || [];
        subCheckedTopic.value = r.topic || '';
        await loadSubscriptions();
      } catch (e) { msg.value = '检查失败：' + e.message; }
    }

    function openSubs() {
      tab.value = 'subs';
      moreOpen.value = false;
      loadSubscriptions();
    }

    async function loadTrend() {
      try {
        const r = await api(`/api/${current.value}/trend?days=30`);
        trendData.value = r.points || [];
      } catch (_) { trendData.value = null; }
    }

    async function extractQuotes(article) {
      if (quoteBusy.value) return;
      quoteBusy.value = true;
      quoteResult.value = '';
      quoteFor.value = article.title || '';
      try {
        const text = (article.summary || article.content || '').slice(0, 3000);
        const r = await api('/api/quotes', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }),
        });
        quoteResult.value = r.quotes || '';
      } catch (e) {
        quoteResult.value = '⚠️ ' + e.message;
      } finally {
        quoteBusy.value = false;
      }
    }

    function toggleTheme() {
      lightMode.value = !lightMode.value;
      document.documentElement.classList.toggle('light', lightMode.value);
    }

    async function searchPodcast() {
      const q = podcastSearch.value.trim();
      if (!q || podcastSearchBusy.value) return;
      podcastSearchBusy.value = true;
      try {
        const r = await api('/api/podcast-search?q=' + encodeURIComponent(q));
        podcastResults.value = r.results || [];
      } catch (e) {
        podcastResults.value = [];
        msg.value = '搜索失败：' + e.message;
      } finally {
        podcastSearchBusy.value = false;
      }
    }

    function resetCompare() {
      compareData.value = null;
      compareInsight.value = '';
    }

    async function checkFeynman() {
      const t = feynmanText.value.trim();
      if (!t || feynmanBusy.value) return;
      feynmanBusy.value = true;
      feynmanResult.value = '';
      try {
        const r = await api(`/api/${current.value}/feynman-check`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: t }),
        });
        feynmanResult.value = r.feedback || '';
      } catch (e) {
        feynmanResult.value = '检查失败：' + e.message;
      } finally {
        feynmanBusy.value = false;
      }
    }

    async function markLearned() {
      try {
        const q = '「' + currentBoard.value.name + '」的底层逻辑是什么？';
        const a = (framework.value && framework.value.底层逻辑) ? framework.value.底层逻辑 : '';
        await api(`/api/${current.value}/learned`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ topic: currentBoard.value.name, question: q, answer: a }),
        });
        msg.value = '✅ 已标记「' + currentBoard.value.name + '」为已学，明天起可抽背复习。';
      } catch (e) {
        msg.value = '标记失败：' + e.message;
      }
    }

    async function saveFrameworkNote() {
      if (!framework.value || !framework.value.底层逻辑) return;
      const lines = [
        '# ' + currentBoard.value.name + ' · 领域认知（我的笔记）',
        '定位：' + (framework.value.一句话定位 || ''),
        '底层逻辑：' + (framework.value.底层逻辑 || ''),
        '当前阶段：' + (framework.value.当前阶段 || ''),
      ];
      try {
        await api('/api/notes', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ content: lines.join('\n') }),
        });
        await loadNotes();
        noteOpen.value = true;
        msg.value = '已加入笔记本';
      } catch (e) {
        msg.value = '保存失败：' + e.message;
      }
    }

    async function loadMentalModels() {
      try { mentalModels.value = (await api('/api/mental-models')).models || []; } catch (_) {}
      try { allFrameworks.value = (await api('/api/frameworks')).frameworks || []; } catch (_) {}
    }

    async function loadLearningLog() {
      try {
        const r = await api('/api/learning-log');
        learningLog.value = r.log || [];
        dueReviews.value = r.due || [];
        quizRevealed.value = false;
        quizCard.value = dueReviews.value.length ? dueReviews.value[0] : null;
      } catch (_) {}
    }

    async function quizGrade(grade) {
      if (!quizCard.value) return;
      const qmap = { again: 2, hard: 3, good: 4, easy: 5 };
      try {
        await api(`/api/learning-log/${quizCard.value.id}/review`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ quality: qmap[grade] || 4 }),
        });
        await loadLearningLog();
      } catch (e) {
        msg.value = '评分失败：' + e.message;
      }
    }

    async function runTransfer() {
      if (transferBusy.value) return;
      transferBusy.value = true;
      transferResult.value = '';
      try {
        const r = await api('/api/transfer', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ board_a: compareA.value, board_b: compareB.value }),
        });
        transferResult.value = r.insight || '';
      } catch (e) {
        transferResult.value = '迁移失败：' + e.message;
      } finally {
        transferBusy.value = false;
      }
    }

    function openModels() {
      tab.value = 'models';
      moreOpen.value = false;
      loadMentalModels();
    }

    function openReview() {
      tab.value = 'review';
      moreOpen.value = false;
      loadLearningLog();
    }

    async function send() {
      const q = question.value.trim();
      if (!q || streaming.value) return;
      if (chatMode.value !== 'chat') {
        if (!activeSession.value) {
          try { await newSession(); } catch (e) { sessionMsg.value = '创建对话失败：' + e.message; return; }
        }
        messages.value.push({ role: 'user', content: q });
        question.value = '';
        if (chatMode.value === 'analysis') await sendDeepAnalysis(q);
        else if (chatMode.value === 'meta') await sendMetaAnalysis(q);
        else await sendDeepResearch(q);
        return;
      }
      if (!activeSession.value) {
        try {
          await newSession();
        } catch (e) {
          sessionMsg.value = '创建对话失败：' + e.message;
          return;
        }
      }
      messages.value.push({ role: 'user', content: q });
      question.value = '';
      const curSess = sessions.value.find(x => x.id === activeSession.value);
      if (messages.value.length === 1 && curSess && (!curSess.title || curSess.title.startsWith('新对话'))) {
        curSess.title = shortTitle(q);
      }
      streaming.value = true;
      streamText.value = webSearch.value ? '🔍 正在联网搜索，请稍候…' : '';
      scrollBottom();

      try {
        const resp = await fetch(`/api/${current.value}/sessions/${activeSession.value}/chat`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ session_id: activeSession.value, question: q, web_search: webSearch.value }),
        });
        if (!resp.ok) throw new Error(resp.statusText);
        const reader = resp.body.getReader();
        const decoder = new TextDecoder('utf-8');
        let buf = '';
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buf += decoder.decode(value, { stream: true });
          let idx;
          while ((idx = buf.indexOf('\n\n')) >= 0) {
            const chunk = buf.slice(0, idx);
            buf = buf.slice(idx + 2);
            for (const line of chunk.split('\n')) {
              if (!line.startsWith('data:')) continue;
              const data = line.slice(5).trim();
              if (data === '[DONE]') continue;
              let piece = data;
              try {
                const parsed = JSON.parse(data);
                if (typeof parsed === 'string') piece = parsed;
              } catch (_) {}
              if (streamText.value === '🔍 正在联网搜索，请稍候…') streamText.value = '';
              streamText.value += piece;
              scrollBottom();
            }
          }
        }
        messages.value.push({ role: 'assistant', content: streamText.value || '（无输出）' });
      } catch (e) {
        messages.value.push({ role: 'assistant', content: '⚠️ 请求失败：' + e.message });
      } finally {
        streaming.value = false;
        streamText.value = '';
        scrollBottom();
        // 与后端同步会话标题（首个问题已改为问题简写）
        try {
          sessions.value = await api(`/api/${current.value}/sessions`);
        } catch (_) {}
      }
    }

    // ---------- 全局笔记本（跨板块，自动保存） ----------
    function noteTitle(n) {
      const c = (n && n.content || '').trim();
      if (!c) return '空笔记';
      const first = c.split('\n')[0].trim();
      return first.length > 20 ? first.slice(0, 20) + '…' : first;
    }
    function fmtNoteTime(s) {
      if (!s) return '';
      const d = new Date(s);
      if (isNaN(d.getTime())) return String(s).slice(0, 16);
      const p = x => String(x).padStart(2, '0');
      return `${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
    }
    function noteSaveLabel() {
      if (noteSaveState.value === 'saving') return '自动保存中…';
      if (noteSaveState.value === 'saved') return '已保存';
      return noteSaveState.value;
    }
    function noteSaveClass() {
      if (noteSaveState.value === 'saving') return 'saving';
      if (noteSaveState.value === 'saved') return 'saved';
      if (noteSaveState.value) return 'error';
      return '';
    }
    async function loadNotes() {
      notes.value = await api('/api/notes');
    }
    function toggleNotes() {
      if (noteOpen.value) {
        if (noteDirty.value) saveNow();
        destroyNoteSplit();
        noteOpen.value = false;
      } else {
        noteOpen.value = true;
        loadNotes();
        initNoteSplit();
        refreshNoteEditor();
      }
    }
    async function newNote() {
      const n = await api('/api/notes', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content: '' }),
      });
      notes.value.unshift(n);
      activeNoteId.value = n.id;
      noteContent.value = '';
      noteDirty.value = false;
      noteSaveState.value = '';
      refreshNoteEditor(true);
    }
    async function openNote(id) {
      if (id === activeNoteId.value) return;
      await saveNow();
      const n = notes.value.find(x => x.id === id);
      activeNoteId.value = id;
      noteContent.value = n ? n.content : '';
      noteDirty.value = false;
      noteSaveState.value = '';
      refreshNoteEditor(false);
    }
    function onNoteInput() {
      if (!activeNoteId.value) return;
      noteDirty.value = true;
      noteSaveState.value = 'saving';
      clearTimeout(noteSaveTimer);
      noteSaveTimer = setTimeout(() => saveNow(), 700);
    }
    async function saveNow() {
      clearTimeout(noteSaveTimer);
      noteSaveTimer = null;
      if (!activeNoteId.value || !noteDirty.value) return;
      const id = activeNoteId.value;
      const content = noteContent.value;
      noteDirty.value = false;
      noteSaveState.value = 'saving';
      try {
        await api(`/api/notes/${id}`, {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ content }),
        });
        noteSaveState.value = 'saved';
        const n = notes.value.find(x => x.id === id);
        if (n) {
          n.content = content;
          n.updated_at = new Date().toISOString();
          notes.value = [n, ...notes.value.filter(x => x.id !== id)];
        }
      } catch (e) {
        noteDirty.value = true;
        noteSaveState.value = '保存失败：' + e.message;
      }
    }
    async function deleteNote(id) {
      try {
        await api(`/api/notes/${id}`, { method: 'DELETE' });
        notes.value = notes.value.filter(x => x.id !== id);
        if (activeNoteId.value === id) {
          activeNoteId.value = null;
          noteContent.value = '';
          noteDirty.value = false;
          noteSaveState.value = '';
        }
      } catch (e) {
        noteSaveState.value = '删除失败：' + e.message;
      }
    }
    function refreshNoteEditor(focus = false) {
      nextTick(() => {
        const ta = noteEditor.value;
        if (!ta) return;
        if (window.autosize) {
          if (ta.getAttribute('data-autosized')) autosize.update(ta);
          else { autosize(ta); ta.setAttribute('data-autosized', '1'); }
        }
        if (focus) ta.focus();
      });
    }
    function initNoteSplit() {
      destroyNoteSplit();
      if (!window.Split || !contentArea.value) return;
      nextTick(() => {
        if (!contentArea.value || !noteOpen.value) return;
        const mainEl = contentArea.value.querySelector('main.main');
        const panelEl = contentArea.value.querySelector('.note-panel');
        if (!mainEl || !panelEl) return;
        noteSplit = Split([mainEl, panelEl], {
          sizes: [68, 32],
          minSize: [300, 240],
          gutterSize: 6,
          direction: 'horizontal',
          cursor: 'col-resize',
          elementStyle: (dimension, size, gutterSize) => ({ 'flex-basis': `calc(${size}% - ${gutterSize}px)`, 'flex-grow': '0', 'flex-shrink': '0' }),
          gutterStyle: (dimension, gutterSize) => ({ 'flex-basis': `${gutterSize}px` }),
        });
      });
    }
    function destroyNoteSplit() {
      if (noteSplit) {
        try { noteSplit.destroy(); } catch (_) {}
        noteSplit = null;
      }
    }

    // ---------- 极简 Markdown 渲染 ----------
    function esc(s) {
      return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }
    function renderMarkdown(src) {
      if (!src) return '';
      const lines = esc(src).split('\n');
      let html = '', list = '';
      const closeList = () => { if (list) { html += `</${list}>`; list = ''; } };
      for (const raw of lines) {
        const line = raw.replace(/\s+$/, '');
        const h = line.match(/^(#{1,4})\s+(.*)$/);
        if (h) {
          closeList();
          const lvl = h[1].length === 1 ? 2 : 3;
          html += `<h${lvl}>${h[2]}</h${lvl}>`;
        } else if (/^\s*[-*]\s+/.test(line)) {
          if (list !== 'ul') { closeList(); html += '<ul>'; list = 'ul'; }
          html += `<li>${line.replace(/^\s*[-*]\s+/, '')}</li>`;
        } else if (/^\s*\d+\.\s+/.test(line)) {
          if (list !== 'ol') { closeList(); html += '<ol>'; list = 'ol'; }
          html += `<li>${line.replace(/^\s*\d+\.\s+/, '')}</li>`;
        } else {
          closeList();
          if (line.trim()) html += `<p>${line}</p>`;
        }
      }
      closeList();
      // 先保护 Markdown 链接，避免被裸链接规则二次处理
      const links = [];
      html = html.replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, (_, text, url) => {
        links.push(`<a href="${url}" target="_blank" rel="noopener">${text}</a>`);
        return `\u0000${links.length - 1}\u0000`;
      });
      // 裸链接
      html = html.replace(/(https?:\/\/[^\s<"'）)，。；;]+)/g,
        '<a href="$1" target="_blank" rel="noopener">$1</a>');
      html = html.replace(/\u0000(\d+)\u0000/g, (_, i) => links[Number(i)]);
      // 行内代码与加粗
      html = html.replace(/`([^`]+)`/g, '<code>$1</code>');
      html = html.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
      // 来源序号 [1] 渲染为轻量标注
      html = html.replace(/\[(\d{1,2})\]/g, '<span class="cite">[$1]</span>');
      return html;
    }

    onMounted(async () => {
      await loadBoards();
      // 预加载默认板块数据（切过去时秒开），然后默认停留在「世界之树」首页
      await selectBoard(current.value);
      home.value = true;
    });

    return {
      boards, current, home, status, tab, currentBoard, knowledgeEnabled, rankingEnabled, timelineEnabled, timelineData, timelineGroups, biographyEnabled, bioEraOptions, bioCategoryOptions, filteredBios, activeBioData,
      worldTree, boardGroups, goHome, branchPath, nodeStyle, levelStyle,
      articles, digest, plainExplain, busyExplain, knowledge, busyKnowledge, openNoun, ranking, activeScenario, activeScenarioData, scenarioGroups, busyRanking, rankingMsg, activeMilestone, bioEra, bioCategory, activeBio,
      keyword, minImportance, sortOrder, depthFilter, busy, busyAll, refreshRunning, msg,
      sessions, activeSession, activeSessionTitle, messages, question, streaming, streamText, webSearch, chatMode, analysisFramework, msgBox,
      toolOpen, toolMode, toolInput, toolData, toolResult, toolBusy, runTool,
      moreOpen, digestMode, expandedArticles, toggleArticle, globalQuery, globalResults, globalBusy, globalSearched, runGlobalSearch, openGlobalSearch,
      indicators, setIndicator, githubRank, githubLang, githubLangs, displayedArticles, bioSearch, relatedBios, politicsTimeline, politicsTimelineGroups,
      marketEnabled, marketIndicators, stockCode, stockData, marketBusy, marketMsg, loadMarket, analyzeStock, openMarket,
      linePoints,
      framework, busyFramework, frameworkMsg, loadFramework, genFramework, openFramework,
      compareA, compareB, compareData, compareBusy, loadCompare, openCompare, resetCompare, lookupTerm, exportMd,      feynmanText, feynmanResult, feynmanBusy, checkFeynman, markLearned, saveFrameworkNote,
      mentalModels, allFrameworks, loadMentalModels, openModels,
      learningLog, dueReviews, quizCard, quizRevealed, quizGrade, loadLearningLog, openReview,
      subscriptions, subTopic, subNewItems, subCheckedTopic, loadSubscriptions, addSubscription, removeSubscription, checkSubscription, openSubs,
      trendData, loadTrend, quoteBusy, quoteResult, quoteFor, extractQuotes, lightMode, toggleTheme,
      podcastSearch, podcastResults, podcastSearchBusy, searchPodcast,
      transferResult, transferBusy, runTransfer, compareInsight,
      pendingDelete, deletingSession, sessionMsg,
      notes, noteOpen, activeNoteId, noteContent, noteSaveState, noteEditor, contentArea,
      toggleNotes, newNote, openNote, onNoteInput, deleteNote, noteTitle, fmtNoteTime, noteSaveLabel, noteSaveClass,
      searchReq, searchReqOpen, searchReqDraft, savingSearchReq, searchReqMsg,
      toggleSearchReq, cancelSearchReq, saveSearchReq,
      selectBoard, loadArticles, refreshBoard, refreshAll, genExplain, loadKnowledge, genKnowledge, toggleNoun, selectScenario, moveScenario, updateRanking, selectMilestone, selectBio, bioCat, bioEraName,
      newSession, openSession, askDeleteSession, cancelDeleteSession, confirmDeleteSession, send, renderMarkdown,
      icon, boardIcon, ANALYSIS_FRAMEWORKS,
    };
  },
}).mount('#app');
