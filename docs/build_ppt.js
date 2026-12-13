const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
let applyTheme = null;
try {
  if (process.env.PPTX_APPLY_THEME) {
    applyTheme = require(process.env.PPTX_APPLY_THEME).applyTheme;
  }
} catch (_) {}

const ROOT = path.resolve(__dirname, "../..");
const PROJ = path.resolve(__dirname, "..");
const FIG_DIR = path.join(PROJ, "docs", "figures");
const BENCH = JSON.parse(
  fs.readFileSync(path.join(PROJ, "eval", "results", "benchmark_summary.json"), "utf-8")
);
const OUT_PPTX = path.join(ROOT, "【赛题1-加分项】BidAudit_AI_作品介绍PPT.pptx");

const THEME = {
  name: "BidAudit Huawei Cloud",
  headFontFace: "Arial",
  bodyFontFace: "Arial",
  colors: {
    dk1: "0F172A",
    lt1: "FFFFFF",
    dk2: "1E293B",
    lt2: "F1F5F9",
    accent1: "0369A1",
    accent2: "0F766E",
    accent3: "DC2626",
    accent4: "D97706",
    accent5: "4338CA",
    accent6: "64748B",
    hlink: "0284C7",
    folHlink: "4338CA",
  },
};

function addHeader(slide, C, sectionLabel, titleText, pageNum) {
  slide.addText(sectionLabel, {
    x: 0.6,
    y: 0.25,
    w: 9.0,
    h: 0.28,
    fontSize: 11,
    bold: true,
    color: C.accent1,
    isTextBox: true,
    margin: 0,
  });
  slide.addText(titleText, {
    x: 0.6,
    y: 0.52,
    w: 11.8,
    h: 0.52,
    fontSize: 26,
    bold: true,
    color: C.text1,
    isTextBox: true,
    margin: 0,
  });
  slide.addText(`BidAudit AI · 第十一届华为ICT大赛中国创新赛（赛题1）`, {
    x: 0.6,
    y: 7.05,
    w: 9.0,
    h: 0.28,
    fontSize: 10,
    color: C.accent6,
    isTextBox: true,
    margin: 0,
  });
  slide.addText(`${pageNum} / 13`, {
    x: 11.6,
    y: 7.05,
    w: 1.1,
    h: 0.28,
    fontSize: 10,
    bold: true,
    color: C.accent6,
    align: "right",
    isTextBox: true,
    margin: 0,
  });
}

function addCard(slide, opts) {
  const { x, y, w, h, fill, borderColor, radius = 0.08 } = opts;
  slide.addShape("roundRect", {
    x,
    y,
    w,
    h,
    rectRadius: radius,
    fill: { color: fill },
    line: borderColor ? { color: borderColor, width: 1 } : { type: "none" },
  });
}

async function buildDeck() {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5 in
  pres.title = "BidAudit AI — 招投标与合同双引擎风控审查平台";
  pres.subject = "第十一届华为ICT大赛中国创新赛赛题1";
  pres.author = "BidAudit AI Team";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };

  const C = pres.SchemeColor;
  const m = BENCH.methods;
  const b1 = m.baseline_keyword;
  const b2 = m.baseline_semantic_only;
  const ab = m.ablation_semantic_plus_arith;
  const du = m.bidaudit_dual_engine;

  // ==================== SLIDE 1: COVER (DARK) ====================
  {
    const s = pres.addSlide();
    s.background = { color: "0F172A" };
    // Subtle translucent decorative circles in top-right (non-stripe visual motif)
    s.addShape("ellipse", {
      x: 9.6,
      y: -1.2,
      w: 5.0,
      h: 5.0,
      fill: { color: "0369A1", transparency: 78 },
      line: { type: "none" },
    });
    s.addShape("ellipse", {
      x: 10.6,
      y: 2.2,
      w: 3.4,
      h: 3.4,
      fill: { color: "0F766E", transparency: 80 },
      line: { type: "none" },
    });

    // Track pill
    s.addShape("roundRect", {
      x: 0.8,
      y: 0.9,
      w: 5.8,
      h: 0.44,
      rectRadius: 0.2,
      fill: { color: "0369A1", transparency: 30 },
      line: { color: "38BDF8", width: 1 },
    });
    s.addText("第十一届华为ICT大赛中国创新赛 · 赛题1（AI创新应用）", {
      x: 0.95,
      y: 0.96,
      w: 5.5,
      h: 0.32,
      fontSize: 13,
      bold: true,
      color: "E0F2FE",
      isTextBox: true,
      margin: 0,
    });

    s.addText("BidAudit AI", {
      x: 0.8,
      y: 1.65,
      w: 10.5,
      h: 0.95,
      fontSize: 54,
      bold: true,
      color: "FFFFFF",
      isTextBox: true,
      margin: 0,
    });
    s.addText("基于华为云的招投标与合同“语义+规则算术”双引擎智能审查平台", {
      x: 0.8,
      y: 2.7,
      w: 11.2,
      h: 0.65,
      fontSize: 22,
      bold: true,
      color: "BAE6FD",
      isTextBox: true,
      margin: 0,
    });
    s.addText("华为云码道 CodeArts 驱动  ｜  ModelArts Studio (MaaS)  ｜  RDS  ｜  DCS Redis", {
      x: 0.8,
      y: 3.42,
      w: 11.0,
      h: 0.4,
      fontSize: 14,
      color: "94A3B8",
      isTextBox: true,
      margin: 0,
    });

    // 3 hero KPI callouts on dark cover
    const heroStats = [
      ["120 份 + 24 份盲测", "6 大行业精简受控基准集 +\n单卡 GPU (T4) 真实盲测"],
      ["F1: 37.2% → 100%", "双引擎解耦消除算术幻觉\n未见语义召回 61.5% → 100%"],
      ["提速 7.3× / 4.9ms", "单卡 GPU 1.97s → 0.27s/份\n200页确定性扫描仅 4.90ms"],
    ];
    heroStats.forEach(([num, desc], i) => {
      const cx = 0.8 + i * 3.95;
      addCard(s, { x: cx, y: 4.35, w: 3.65, h: 1.65, fill: "1E293B", borderColor: "334155", radius: 0.1 });
      s.addText(num, {
        x: cx + 0.22,
        y: 4.55,
        w: 3.2,
        h: 0.55,
        fontSize: 24,
        bold: true,
        color: i === 1 ? "34D399" : "38BDF8",
        isTextBox: true,
        margin: 0,
      });
      s.addText(desc, {
        x: cx + 0.22,
        y: 5.15,
        w: 3.2,
        h: 0.68,
        fontSize: 12.5,
        color: "CBD5E1",
        isTextBox: true,
        margin: 0,
      });
    });

    s.addText(`参赛学校：中国人民公安大学（国家安全学院）    ｜    队伍名称：格物智创队    ｜    指导老师：${process.env.BIDAUDIT_ADVISOR || "（见作品信息收集表）"}`, {
      x: 0.8,
      y: 6.65,
      w: 11.7,
      h: 0.38,
      fontSize: 13,
      color: "94A3B8",
      isTextBox: true,
      margin: 0,
    });
    s.addNotes("开场介绍项目名称、赛道定位与三大核心量化亮点。");
  }

  // ==================== SLIDE 2: PAIN POINTS & VALUE ====================
  {
    const s = pres.addSlide();
    s.background = { color: "FFFFFF" };
    addHeader(s, C, "01 · 项目背景与商业价值", "直击百页标书废标红线与大模型算术幻觉痛点", 2);

    const pains = [
      [
        "痛点 1：跨章节口径冲突直接引发废标",
        "工期、质保期、投标保证金分散于“投标人须知”“报价函”“技术规范”多个章节；人工跨页核对耗时 2~3 小时，一旦遗漏前后不一致或保证金超 2% 法定上限即面临废标。",
        "DC2626",
      ],
      [
        "痛点 2：通用 LLM 存在严重算术幻觉与漏检",
        "直接把百页标书投入通用大模型，模型对“数量×单价=合价”、分项累加总价、人民币大写金额及分期付款比例总和极易误算，且中段注意力衰减导致漏检率高。",
        "D97706",
      ],
      [
        "痛点 3：排他性壁垒与霸王条款难以及时排雷",
        "隐蔽的品牌指定、主观验收标准、背景知识产权无条件转让条款埋藏在冗长正文中，中小集成商缺乏专职法务团队逐句审查，履约与回款风险巨大。",
        "0369A1",
      ],
    ];

    pains.forEach(([h, body, col], i) => {
      const py = 1.32 + i * 1.82;
      addCard(s, { x: 0.6, y: py, w: 7.45, h: 1.6, fill: "F8FAFC", borderColor: "CBD5E1" });
      s.addShape("ellipse", { x: 0.82, y: py + 0.25, w: 0.42, h: 0.42, fill: { color: col }, line: { type: "none" } });
      s.addText(`${i + 1}`, {
        x: 0.82,
        y: py + 0.29,
        w: 0.42,
        h: 0.34,
        fontSize: 15,
        bold: true,
        color: "FFFFFF",
        align: "center",
        isTextBox: true,
        margin: 0,
      });
      s.addText(h, {
        x: 1.4,
        y: py + 0.22,
        w: 6.45,
        h: 0.36,
        fontSize: 16,
        bold: true,
        color: C.text1,
        isTextBox: true,
        margin: 0,
      });
      s.addText(body, {
        x: 1.4,
        y: py + 0.64,
        w: 6.45,
        h: 0.85,
        fontSize: 13,
        color: "334155",
        isTextBox: true,
        margin: 0,
      });
    });

    // Right column: Commercial Value box
    addCard(s, { x: 8.35, y: 1.32, w: 4.38, h: 5.24, fill: "0F172A", borderColor: "1E293B", radius: 0.1 });
    s.addText("商业价值与落地模式", {
      x: 8.65,
      y: 1.58,
      w: 3.8,
      h: 0.42,
      fontSize: 19,
      bold: true,
      color: "38BDF8",
      isTextBox: true,
      margin: 0,
    });
    const biz = [
      ["目标客群", "中小软硬件集成商、招标代理机构、工程造价与政企法务部"],
      ["效率跃迁", "百页标书初审从 2~3 小时人工交叉核对压降至分钟级预审"],
      ["变现路径", "SaaS 按次/包年订阅 + 政企私有化容器镜像交付（依托华为云部署）"],
      ["合规护城河", "内置《招投标法实施条例》确定性红线，输出可追溯证据链报告"],
    ];
    biz.forEach(([k, v], idx) => {
      const by = 2.22 + idx * 1.05;
      s.addText(k, {
        x: 8.65,
        y: by,
        w: 3.8,
        h: 0.3,
        fontSize: 13.5,
        bold: true,
        color: "34D399",
        isTextBox: true,
        margin: 0,
      });
      s.addText(v, {
        x: 8.65,
        y: by + 0.32,
        w: 3.8,
        h: 0.62,
        fontSize: 12.5,
        color: "E2E8F0",
        isTextBox: true,
        margin: 0,
      });
    });
    s.addNotes("阐明政企招投标真实废标痛点、LLM算术幻觉短板以及清晰的SaaS+私有化商业化路径。");
  }

  // ==================== SLIDE 3: INNOVATION & DUAL-ENGINE LOOP ====================
  {
    const s = pres.addSlide();
    s.background = { color: "FFFFFF" };
    addHeader(s, C, "02 · 方案创新性（初赛核心权重 60%）", "防幻觉双引擎解耦架构：确定性校验 × 华为云 MaaS 语义推理", 3);

    s.addImage({
      path: path.join(FIG_DIR, "fig2_pipeline_flow.png"),
      x: 0.6,
      y: 1.18,
      w: 12.13,
      h: 5.38,
      sizing: { type: "contain", w: 12.13, h: 5.38 },
    });

    s.addText("核心差异化：绝不做“通用聊天框套壳”，将 LLM 不擅长的精确算术与跨页数值比对彻底剥离，由 Python Decimal 确定性兜底。", {
      x: 0.6,
      y: 6.62,
      w: 12.13,
      h: 0.35,
      fontSize: 12.5,
      bold: true,
      color: C.accent2,
      align: "center",
      isTextBox: true,
      margin: 0,
    });
    s.addNotes("通过对比图突出单一大模型直出与BidAudit双引擎协同的本质区别。");
  }

  // ==================== SLIDE 4: ARCHITECTURE ====================
  {
    const s = pres.addSlide();
    s.background = { color: "FFFFFF" };
    addHeader(s, C, "03 · 系统总体架构", "深度融合华为云 CodeArts + MaaS + RDS + DCS Redis 四层架构", 4);

    s.addImage({
      path: path.join(FIG_DIR, "fig1_architecture.png"),
      x: 0.6,
      y: 1.12,
      w: 12.13,
      h: 5.75,
      sizing: { type: "contain", w: 12.13, h: 5.75 },
    });
    s.addNotes("展示四层架构设计与右侧华为云码道CodeArts全生命周期研发赋能闭环。");
  }

  // ==================== SLIDE 5: CODEARTS PRACTICE ====================
  {
    const s = pres.addSlide();
    s.background = { color: "FFFFFF" };
    addHeader(s, C, "04 · 华为云“想法 → 应用”高效研发实践", "华为云码道 CodeArts 代码智能体贯穿全生命周期开发闭环", 5);

    const stages = [
      [
        "阶段 1",
        "需求拆解与骨架生成",
        "基于赛题业务诉求，智能体梳理 8 类废标风控维度，快速生成 FastAPI 异步路由、SQLAlchemy ORM 数据表（audit_tasks / audit_findings）及模块化目录结构。",
        "0369A1",
      ],
      [
        "阶段 2",
        "云服务快速开通集成",
        "借助 Skills 规范配置环境变量与连接池，无缝关联华为云 RDS、DCS Redis 与 ModelArts Studio（MaaS）；同时内置本地 SQLite/内存回退，实现离线与云端零改造切换。",
        "0F766E",
      ],
      [
        "阶段 3",
        "缺陷定位与回归保障",
        "在 120 份基准评测中辅助定位跨章节正则长间隔文本漏匹配与复合标注边界缺陷，一键补齐 5 组 pytest 单元测试，确保每次迭代回归全绿。",
        "4338CA",
      ],
      [
        "阶段 4",
        "容器编排与敏捷上线",
        "生成标准化 Dockerfile 与多服务 docker-compose.yml（Postgres + Redis + API），一键拉起完整环境并支持快速部署至华为云 ECS/容器集群。",
        "D97706",
      ],
    ];

    stages.forEach(([tag, title, desc, col], i) => {
      const sx = 0.6 + i * 3.08;
      addCard(s, { x: sx, y: 1.45, w: 2.9, h: 4.15, fill: "F8FAFC", borderColor: "CBD5E1", radius: 0.1 });
      s.addShape("roundRect", {
        x: sx + 0.2,
        y: 1.68,
        w: 1.0,
        h: 0.34,
        rectRadius: 0.15,
        fill: { color: col },
        line: { type: "none" },
      });
      s.addText(tag, {
        x: sx + 0.2,
        y: 1.72,
        w: 1.0,
        h: 0.26,
        fontSize: 12,
        bold: true,
        color: "FFFFFF",
        align: "center",
        isTextBox: true,
        margin: 0,
      });
      s.addText(title, {
        x: sx + 0.2,
        y: 2.18,
        w: 2.5,
        h: 0.45,
        fontSize: 16,
        bold: true,
        color: C.text1,
        isTextBox: true,
        margin: 0,
      });
      s.addText(desc, {
        x: sx + 0.2,
        y: 2.75,
        w: 2.5,
        h: 2.65,
        fontSize: 12.5,
        color: "334155",
        isTextBox: true,
        margin: 0,
      });
    });

    addCard(s, { x: 0.6, y: 5.85, w: 12.13, h: 0.95, fill: "ECFEFF", borderColor: "67E8F9", radius: 0.08 });
    s.addText("工程交付成果：前后端全栈代码 + 5 组核心单测（全绿）+ 120 份多行业评测集 + 华为云生产四件套部署，全流程遵循 MIT 开源规范。", {
      x: 0.85,
      y: 6.07,
      w: 11.6,
      h: 0.52,
      fontSize: 14,
      bold: true,
      color: "0E7490",
      isTextBox: true,
      margin: 0,
    });
    s.addNotes("呼应赛题1作品介绍第二部分要求，具体说明华为云码道CodeArts在五个研发环节的实际产出。");
  }

  // ==================== SLIDE 6: KEY MODULES & CODE ====================
  {
    const s = pres.addSlide();
    s.background = { color: "FFFFFF" };
    addHeader(s, C, "05 · 核心技术模块与关键代码解读", "三大高内聚引擎协同：章节树分片 × Decimal 算术 × 并发语义", 6);

    const mods = [
      [
        "模块 1 · 章节树解析器",
        "parser.py",
        "• 兼容 PDF / DOCX / MD 多格式输入\n• 完整提取表格管道行防止断行\n• 多级章节正则树切分，超 1800 字按换行边界二次切分",
      ],
      [
        "模块 2 · 算术与一致性引擎",
        "arithmetic.py & rule_engine.py",
        "• Python Decimal 校验单价×数量、累加总价与税率\n• 中文大写金额状态机精确解析比对\n• 跨章节工期/质保/2%保证金红线与付款比例≠100%检测",
      ],
      [
        "模块 3 · MaaS 并发流水线",
        "llm_client.py & pipeline.py",
        "• asyncio.Semaphore(4) 控并发调用 ModelArts Studio\n• 结构化 JSON 抽取排他性品牌/主观验收/知产漏洞\n• 进度写 DCS Redis (SSE)，证据链落库 RDS",
      ],
    ];

    mods.forEach(([title, file, desc], i) => {
      const mx = 0.6 + i * 4.11;
      addCard(s, { x: mx, y: 1.25, w: 3.9, h: 2.85, fill: "F8FAFC", borderColor: "CBD5E1", radius: 0.08 });
      s.addText(title, { x: mx + 0.2, y: 1.4, w: 3.5, h: 0.36, fontSize: 15.5, bold: true, color: C.accent1, isTextBox: true, margin: 0 });
      s.addText(file, { x: mx + 0.2, y: 1.76, w: 3.5, h: 0.26, fontSize: 11.5, bold: true, color: C.accent2, isTextBox: true, margin: 0 });
      s.addText(desc, { x: mx + 0.2, y: 2.1, w: 3.5, h: 1.85, fontSize: 12.5, color: "334155", isTextBox: true, margin: 0 });
    });

    // Code block box
    addCard(s, { x: 0.6, y: 4.32, w: 12.13, h: 2.5, fill: "0F172A", borderColor: "334155", radius: 0.08 });
    s.addText("关键实现片段：Decimal 确定性算术校验 & 《招投标法实施条例》第二十六条 2% 保证金红线", {
      x: 0.85,
      y: 4.46,
      w: 11.6,
      h: 0.3,
      fontSize: 12,
      bold: true,
      color: "38BDF8",
      isTextBox: true,
      margin: 0,
    });
    const codeText = [
      "expected = (qty * unit).quantize(Decimal('0.01'))                               # 避免浮点精度漂移",
      "if abs(expected - total) > Decimal('0.05'):                                     # 确定性捕捉分项乘积偏差",
      "    findings.append(FindingItem(engine='arithmetic', severity='high', ...))",
      "parsed_cn = parse_chinese_rmb(cn_str)                                           # 中文财务大写状态机解析",
      "statutory_cap = ceiling_val * 0.02                                              # 估算价2%法定上限(限价近似)",
      "if max_deposit > statutory_cap + 1.0:                                           # 触发废标合规红线",
      "    findings.append(FindingItem(engine='consistency', category='保证金超法定上限', ...))",
    ].join("\n");
    s.addText(codeText, {
      x: 0.85,
      y: 4.82,
      w: 11.6,
      h: 1.85,
      fontSize: 11.5,
      fontFace: "Courier New",
      color: "E2E8F0",
      isTextBox: true,
      margin: 0,
    });
    s.addNotes("展示三大模块职责边界以及最具代表性的确定性算术与法定红线代码实现。");
  }

  // ==================== SLIDE 7: DATASET & RISK TAXONOMY ====================
  {
    const s = pres.addSlide();
    s.background = { color: "FFFFFF" };
    addHeader(s, C, "06 · 数据集构建与 8 类风控体系", "120 份 6 大行业可复现基准数据集与精确 Ground Truth 标注", 7);

    // Left: Dataset composition table
    s.addText("基准数据集构成（SEED = 20261115 一键复现）", {
      x: 0.6,
      y: 1.25,
      w: 5.5,
      h: 0.35,
      fontSize: 15,
      bold: true,
      color: C.text1,
      isTextBox: true,
      margin: 0,
    });
    const indRows = [
      [
        { text: "行业场景", options: { bold: true, color: "FFFFFF", fill: { color: "0369A1" } } },
        { text: "样本数", options: { bold: true, color: "FFFFFF", fill: { color: "0369A1" }, align: "center" } },
        { text: "典型招标标的", options: { bold: true, color: "FFFFFF", fill: { color: "0369A1" } } },
      ],
      ["高校算力", "20 份", "智慧校园昇腾算力中心扩容"],
      ["市政物联网", "20 份", "市政管网 AIoT 监测平台"],
      ["智慧医疗", "20 份", "三甲医院 PACS 与 AI 辅诊升级"],
      ["智能制造", "20 份", "车间 MES 与视觉质检改造"],
      ["政企信创", "20 份", "两地三中心灾备与信创数据库迁移"],
      ["绿色能源", "20 份", "园区微电网光储充一体化监控"],
      [
        { text: "合计", options: { bold: true, fill: { color: "E0F2FE" } } },
        { text: "120 份", options: { bold: true, fill: { color: "E0F2FE" }, align: "center" } },
        { text: "24 份洁净对照 + 96 份复合缺陷（329 标签）", options: { bold: true, fill: { color: "E0F2FE" } } },
      ],
    ];
    s.addTable(indRows, {
      x: 0.6,
      y: 1.72,
      w: 5.95,
      colW: [1.3, 0.95, 3.7],
      fontSize: 11.5,
      border: { pt: 0.5, color: "CBD5E1" },
      margin: [5, 7, 5, 7],
      rowH: 0.54,
    });

    // Right: 8 risk types grid (2x4)
    s.addText("8 大招投标与合同精细化风控类别", {
      x: 6.85,
      y: 1.25,
      w: 5.8,
      h: 0.35,
      fontSize: 15,
      bold: true,
      color: C.text1,
      isTextBox: true,
      margin: 0,
    });
    const perCat = Object.values(du.per_category);
    perCat.forEach((cat, idx) => {
      const col = idx % 2;
      const row = Math.floor(idx / 2);
      const rx = 6.85 + col * 3.0;
      const ry = 1.72 + row * 1.22;
      addCard(s, { x: rx, y: ry, w: 2.84, h: 1.06, fill: "F8FAFC", borderColor: "CBD5E1", radius: 0.08 });
      s.addText(cat.label, {
        x: rx + 0.14,
        y: ry + 0.14,
        w: 2.56,
        h: 0.36,
        fontSize: 13,
        bold: true,
        color: C.text1,
        isTextBox: true,
        margin: 0,
      });
      s.addText(`注入样本：${cat.support} 个`, {
        x: rx + 0.14,
        y: ry + 0.54,
        w: 1.45,
        h: 0.3,
        fontSize: 11.5,
        color: "64748B",
        isTextBox: true,
        margin: 0,
      });
      s.addText(`F1 ${cat.f1}%`, {
        x: rx + 1.65,
        y: ry + 0.52,
        w: 1.05,
        h: 0.32,
        fontSize: 12.5,
        bold: true,
        color: "059669",
        align: "right",
        isTextBox: true,
        margin: 0,
      });
    });
    s.addNotes("说明数据集设计涵盖6大垂直行业、包含20%洁净对照组防止模型盲目报警，并可完全复现。");
  }

  // ==================== SLIDE 8: ABLATION BENCHMARK (NATIVE CHART) ====================
  {
    const s = pres.addSlide();
    s.background = { color: "FFFFFF" };
    addHeader(s, C, "07 · 定量消融实验（一）", "4 组受控消融：综合 F1 从 7.04% / 23.12% 跃升至 100%", 8);

    const chartData = [
      {
        name: "综合 F1 (%)",
        labels: ["Baseline 1\n纯字面关键词", "Baseline 2\n单语义抽取", "Ablation A\n语义+算术", "BidAudit AI\n全双引擎"],
        values: [b1.f1, b2.f1, ab.f1, du.f1],
      },
      {
        name: "算术核验召回 (%)",
        labels: ["Baseline 1\n纯字面关键词", "Baseline 2\n单语义抽取", "Ablation A\n语义+算术", "BidAudit AI\n全双引擎"],
        values: [b1.arithmetic_recall, b2.arithmetic_recall, ab.arithmetic_recall, du.arithmetic_recall],
      },
      {
        name: "一致性红线召回 (%)",
        labels: ["Baseline 1\n纯字面关键词", "Baseline 2\n单语义抽取", "Ablation A\n语义+算术", "BidAudit AI\n全双引擎"],
        values: [b1.consistency_recall, b2.consistency_recall, ab.consistency_recall, du.consistency_recall],
      },
    ];

    s.addChart(pres.ChartType.bar, chartData, {
      x: 0.6,
      y: 1.25,
      w: 8.15,
      h: 5.45,
      barDir: "col",
      barGrouping: "clustered",
      chartColors: ["0369A1", "D97706", "DC2626"],
      showTitle: true,
      title: "120 份多行业基准集消融对比 (%)",
      titleFontSize: 13,
      titleFontFace: "+mn-lt",
      showLegend: true,
      legendPos: "b",
      legendFontSize: 11,
      legendFontFace: "+mn-lt",
      showValue: true,
      dataLabelPosition: "outEnd",
      dataLabelFontSize: 9.5,
      dataLabelFontFace: "+mn-lt",
      dataLabelColor: "0F172A",
      valAxisMinVal: 0,
      valAxisMaxVal: 120,
      valAxisMajorUnit: 20,
      valAxisLabelFontSize: 10,
      valAxisLabelFontFace: "+mn-lt",
      valAxisLabelColor: "64748B",
      catAxisLabelFontSize: 10.5,
      catAxisLabelFontFace: "+mn-lt",
      catAxisLabelColor: "1E293B",
      valGridLine: { color: "E2E8F0", size: 0.5 },
      catGridLine: { style: "none" },
    });

    // Right commentary callouts
    const insights = [
      ["+76.88 pp", "综合 F1 跃升幅度", "相比单引擎语义抽取基线 (23.12%)，引入确定性算术与跨章引擎后 F1 跃升至 100.0%。", "0369A1"],
      ["+51.55 pp", "算术核验单模块增益", "Ablation A 仅加 Decimal 算术引擎即把 F1 从 23.12% 拉升至 74.67%，证明消除算术幻觉价值巨大。", "D97706"],
      ["0 误报", "24 份洁净对照零误报", "全部 4 组方案 Precision 均为 100%，BidAudit AI 在洁净标书对照组中未产生任何误报警。", "0F766E"],
    ];
    insights.forEach(([big, sub, body, col], i) => {
      const iy = 1.32 + i * 1.8;
      addCard(s, { x: 9.0, y: iy, w: 3.73, h: 1.62, fill: "F8FAFC", borderColor: "CBD5E1", radius: 0.08 });
      s.addText(big, { x: 9.2, y: iy + 0.14, w: 2.0, h: 0.48, fontSize: 24, bold: true, color: col, isTextBox: true, margin: 0 });
      s.addText(sub, { x: 9.2, y: iy + 0.62, w: 3.35, h: 0.28, fontSize: 13, bold: true, color: C.text1, isTextBox: true, margin: 0 });
      s.addText(body, { x: 9.2, y: iy + 0.92, w: 3.35, h: 0.62, fontSize: 11.2, color: "475569", isTextBox: true, margin: 0 });
    });
    s.addNotes("原生可编辑柱状图展示4组消融实验的阶梯式性能跃升。");
  }

  // ==================== SLIDE 9: COLAB TESLA T4 REAL LLM BENCHMARK ====================
  {
    const s = pres.addSlide();
    s.background = { color: "FFFFFF" };
    addHeader(s, C, "08 · 真实开源大模型 GPU 盲测实证", "单卡 GPU (T4) · Qwen2.5-3B 实测：双引擎零幻觉且提速 7.3×", 9);

    s.addImage({
      path: path.join(FIG_DIR, "fig7_colab_qwen_gpu.png"),
      x: 0.6,
      y: 1.15,
      w: 12.13,
      h: 4.55,
      sizing: { type: "contain", w: 12.13, h: 4.55 },
    });

    addCard(s, { x: 0.6, y: 5.82, w: 12.13, h: 1.08, fill: "F0FDF4", borderColor: "86EFAC", radius: 0.08 });
    s.addText(
      "关键发现（24 份含未见霸王条款盲测集，可由 eval/colab_qwen_eval.py 复现）：\n" +
      "1）纯 Qwen2.5-3B 全文直出在 10 份算术偏差（如 B04/B08/B11 差额 1.7~2.3 万）和 12 份跨章冲突中召回均为 0%，综合 F1 仅 37.21%；\n" +
      "2）经 BidAudit 双引擎解耦后，大模型专注审查单条权责条款，未见语义召回从 61.54% 跃升至 100.0%，单篇 GPU 推理耗时从 1.97s 降至 0.27s（提速 7.3×）。",
      {
        x: 0.82,
        y: 5.92,
        w: 11.7,
        h: 0.88,
        fontSize: 11.2,
        color: "065F46",
        isTextBox: true,
        margin: 0,
      }
    );
    s.addNotes("展示在Tesla T4 GPU上真实运行Qwen2.5-3B-Instruct的盲测结果，用真实实验打消评委对离线基线的质疑。");
  }

  // ==================== SLIDE 10: SCALABILITY & BOUNDARY ====================
  {
    const s = pres.addSlide();
    s.background = { color: "FFFFFF" };
    addHeader(s, C, "09 · 长文档压测与细分风险检出", "8 类受控风险全覆盖检出 & 10~200 页长文档近线性压测", 10);

    s.addImage({
      path: path.join(FIG_DIR, "fig4_scalability_and_categories.png"),
      x: 0.6,
      y: 1.18,
      w: 12.13,
      h: 4.8,
      sizing: { type: "contain", w: 12.13, h: 4.8 },
    });

    addCard(s, { x: 0.6, y: 6.08, w: 12.13, h: 0.85, fill: "FFFBEB", borderColor: "FDE68A", radius: 0.08 });
    s.addText("严谨边界声明：120 份基准集为 6 大行业章节级精简受控样本（单份约 550 字），用于消融验证双引擎解耦边界，真实公开政采非结构化长标书泛化能力仍待公开数据集扩充验证；200 页压测呈近线性（4.90 ms，大文档摊薄固定开销）；单卡 GPU (T4) 真实盲测（0.27 s/份）与华为云公网（http://1.95.39.145）盘古 2.1 Pro / DeepSeek 4.1 均已实跑通过。", {
      x: 0.82,
      y: 6.18,
      w: 11.7,
      h: 0.66,
      fontSize: 11.5,
      color: "92400E",
      isTextBox: true,
      margin: 0,
    });
    s.addNotes("展示8类风险检出率与200页长文档线性扩展压测，同时主动声明实验边界体现科研严谨性。");
  }

  // ==================== SLIDE 11: LIVE UI SHOWCASE 1 ====================
  {
    const s = pres.addSlide();
    s.background = { color: "FFFFFF" };
    addHeader(s, C, "10 · 系统实机运行展示（一）", "企业级标书原件风险高亮定位、证据链筛选与一键 Word 导出", 11);

    s.addImage({
      path: path.join(FIG_DIR, "fig5_hwc_live_v2.png"),
      x: 0.6,
      y: 1.15,
      w: 8.65,
      h: 5.65,
      sizing: { type: "contain", w: 8.65, h: 5.65 },
    });

    addCard(s, { x: 9.45, y: 1.25, w: 3.28, h: 5.45, fill: "F8FAFC", borderColor: "CBD5E1", radius: 0.08 });
    s.addText("华为云线上实机成果", { x: 9.68, y: 1.48, w: 2.85, h: 0.36, fontSize: 16, bold: true, color: C.accent1, isTextBox: true, margin: 0 });
    const demoPoints = [
      "• 在线公网：http://1.95.39.145（西南-贵阳一 ECS + RDS PG16 + DCS Redis + MaaS 全绿）",
      "• 盘古 2.1 Pro 极速：冷启 0.64s~3.63s，DCS 缓存命中 1.70 ms",
      "• 财务账本：Python Decimal 精准逐行核算，锁定 4×5万≠22万、累加差额 3 万与大小写矛盾",
      "• 三行业+改字复测：智慧园区 / 三甲医院 PACS / 绿能合规对照（100分0误报），支持在线改字重审",
      "• 交互交付：SVG 环形健康分 + RDS 历史审计台账回放 + 一键导出 Word 审查报告 (.docx)",
    ];
    s.addText(demoPoints.join("\n\n"), {
      x: 9.68,
      y: 1.98,
      w: 2.85,
      h: 4.5,
      fontSize: 11.8,
      color: "334155",
      isTextBox: true,
      margin: 0,
    });
    s.addNotes("展示真实运行的Web工作台界面截图与复合缺陷样本检出的全部11项证据链。");
  }

  // ==================== SLIDE 12: LIVE UI SHOWCASE 2 ====================
  {
    const s = pres.addSlide();
    s.background = { color: "FFFFFF" };
    addHeader(s, C, "11 · 系统实机运行展示（二）", "内置 120 份多行业消融评测与长文档吞吐压测可视化看板", 12);

    s.addImage({
      path: path.join(FIG_DIR, "fig6_ui_benchmark_v2.png"),
      x: 0.6,
      y: 1.18,
      w: 12.13,
      h: 4.88,
      sizing: { type: "contain", w: 12.13, h: 4.88 },
    });

    addCard(s, { x: 0.6, y: 6.18, w: 12.13, h: 0.68, fill: "0F172A", borderColor: "334155", radius: 0.08 });
    s.addText("本地一键复现：LLM_MODE=offline python eval/run_benchmark.py && uvicorn app.main:app --app-dir backend --port 8000", {
      x: 0.75,
      y: 6.35,
      w: 11.83,
      h: 0.34,
      fontSize: 10.5,
      fontFace: "Courier New",
      color: "38BDF8",
      align: "center",
      isTextBox: true,
      margin: 0,
    });
    s.addNotes("展示看板实机截图，并附上清晰可复现命令契合赛题实操复现要求。");
  }

  // ==================== SLIDE 13: ROADMAP & CLOSING (DARK) ====================
  {
    const s = pres.addSlide();
    s.background = { color: "0F172A" };
    s.addShape("ellipse", {
      x: -1.2,
      y: 4.5,
      w: 4.6,
      h: 4.6,
      fill: { color: "0369A1", transparency: 80 },
      line: { type: "none" },
    });

    s.addText("12 · 云端演进路线与落地规划", {
      x: 0.8,
      y: 0.55,
      w: 6.0,
      h: 0.32,
      fontSize: 13,
      bold: true,
      color: "38BDF8",
      isTextBox: true,
      margin: 0,
    });
    s.addText("已实现华为云全栈公网生产上线，迈向行业级商用落地", {
      x: 0.8,
      y: 0.92,
      w: 11.5,
      h: 0.58,
      fontSize: 28,
      bold: true,
      color: "FFFFFF",
      isTextBox: true,
      margin: 0,
    });

    const phases = [
      ["Phase 1 · 初赛全栈上线（已完成）", "双引擎 + 华为云全栈公网实跑", "已完成 FastAPI 双引擎、120 份受控基准 + 单卡 GPU (T4) 真实盲测，并在华为云西南-贵阳一上线 ECS + RDS PG16 + DCS Redis + 盘古 2.1 Pro / DeepSeek 4.1（http://1.95.39.145）及演示视频。", "34D399"],
      ["Phase 2 · 复赛能力跃升", "扫描件 OCR 与容器弹性伸缩", "接入华为云文字识别 OCR 恢复扫描版 PDF 与印章签字核验，引入 CCE 弹性伸缩支持招投标高峰并发，完善多团队协同审阅与 Word 批注回写。", "38BDF8"],
      ["Phase 3 · 决赛与商业试点", "公开政采盲测与 SaaS 试用", "构建公开政采真实招标 PDF 盲测基准，上线企业自定义废标规则库，面向中小系统集成商、招标代理机构与企业法务部门开放 SaaS 试用与私有化部署。", "FBBF24"],
    ];
    phases.forEach(([p, t, d, col], i) => {
      const px = 0.8 + i * 4.02;
      addCard(s, { x: px, y: 1.85, w: 3.75, h: 2.85, fill: "1E293B", borderColor: "334155", radius: 0.1 });
      s.addText(p, { x: px + 0.22, y: 2.08, w: 3.3, h: 0.32, fontSize: 13, bold: true, color: col, isTextBox: true, margin: 0 });
      s.addText(t, { x: px + 0.22, y: 2.48, w: 3.3, h: 0.42, fontSize: 17, bold: true, color: "FFFFFF", isTextBox: true, margin: 0 });
      s.addText(d, { x: px + 0.22, y: 3.02, w: 3.3, h: 1.48, fontSize: 12.5, color: "CBD5E1", isTextBox: true, margin: 0 });
    });

    s.addText("感谢各位评委审阅  ·  中国人民公安大学 · 格物智创队", {
      x: 0.8,
      y: 5.55,
      w: 11.7,
      h: 0.65,
      fontSize: 30,
      bold: true,
      color: "FFFFFF",
      align: "center",
      isTextBox: true,
      margin: 0,
    });
    s.addText("用确定性守护每一分报价，用华为云 AI 重塑招投标合规风控", {
      x: 0.8,
      y: 6.25,
      w: 11.7,
      h: 0.4,
      fontSize: 15,
      color: "94A3B8",
      align: "center",
      isTextBox: true,
      margin: 0,
    });
    s.addNotes("总结三阶段演进路线并致谢评委。");
  }

  await pres.writeFile({ fileName: OUT_PPTX });
  if (applyTheme) {
    await applyTheme(OUT_PPTX, THEME);
  }
  console.log("Generated & themed PPTX:", OUT_PPTX, fs.statSync(OUT_PPTX).size, "bytes");
}

buildDeck().catch((err) => {
  console.error(err);
  process.exit(1);
});
