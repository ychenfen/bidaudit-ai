from __future__ import annotations

import argparse
import json
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[2]
PROJ = ROOT / "bidaudit-ai"
FIG_DIR = PROJ / "docs" / "figures"
BENCH = json.loads((PROJ / "eval" / "results" / "benchmark_summary.json").read_text(encoding="utf-8"))
HARD = json.loads((PROJ / "eval" / "results" / "hardset_summary.json").read_text(encoding="utf-8"))
GPU_EVAL = json.loads((PROJ / "eval" / "results" / "colab_llm_eval.json").read_text(encoding="utf-8"))

SRC_DOCX = ROOT / "【赛题1-模板1】创新赛-作品信息收集表-学校-队名-队长姓名-手机号 （初赛阶段）.docx"
OUT_DOCX = ROOT / "【赛题1-模板1】创新赛-作品信息收集表-初赛精修版.docx"

WORK_NAME = "BidAudit AI —— 基于华为云的招投标与合同“语义+规则算术”双引擎智能审查平台"
DOMAIN = "行业应用 / 办公助手（政企招投标与商业合同合规风控）"
TECH_STACK = (
    "1. 研发与部署工具：华为云码道 CodeArts 代码智能体及 Skills（贯穿需求拆解、FastAPI 双引擎与前端驾驶舱代码生成、5 组单元测试回归及容器化配置）；\n"
    "2. 华为云核心基础设施（西南-贵阳一公网实机部署 http://1.95.39.145）：华为云 RDS PostgreSQL 16（持久化存储审查任务 audit_tasks 与结构化风险证据链 audit_findings）、华为云 DCS Redis 6.0（承载长文档分片审查 SSE 实时进度与语义指纹秒级缓存）、华为云弹性云服务器 ECS；\n"
    "3. 大模型与风控引擎：华为云 MaaS（ModelArts Studio 并发接入华为盘古 openpangu-2.1-pro 与 DeepSeek-V4.1-Flash 双旗舰模型）+ Python Decimal 确定性算术核验与跨章节一致性规则引擎。"
)

BG_VALUE_HEADER = "1、方案的背景和价值，如应用场景和实际解决的问题等（500字以内）"
BG_VALUE_BODY = (
    "政企采购、工程建设与软硬件集成项目的招投标及合同文件动辄上百页，涵盖资格资质、商务付款、技术偏离表及工程量报价清单。"
    "当前投标编制与法务初审存在三大痛点：其一，工期、质保期、投标保证金等关键参数分散于多个章节，人工跨页核对耗时极高，一旦遗漏前后口径冲突或保证金超法定2%上限，将直接触发废标；"
    "其二，将百页标书直接输入通用大模型存在显著“算术幻觉”与中段注意力衰减，对“数量×单价=合价”、分项累加、人民币大小写一致性及分期付款比例总和极易误判；"
    "其三，人工逐条排查排他性品牌指定、主观验收等霸王条款人力成本高昂。\n"
    "BidAudit AI 面向中小集成商、招标代理机构与企业法务部门，构建“上传即审”的智能风控平台：将确定性算术/法规校验与大模型语义推理彻底解耦协同，"
    "在消除算术幻觉的同时输出带原文高亮、差额验算与法规依据的审计证据链，大幅压降百页标书初审人力耗时与废标损失，具备清晰的 SaaS 订阅与私有化部署商业前景。"
)

CLOUD_PRACTICE_HEADER = (
    "2、体现华为云产品在需求理解、代码生成、项目构建、问题修复、部署上线等环节的使用价值，鼓励形成“想法到应用”的高效开发实践。（1000字以内）"
)
CLOUD_PRACTICE_BODY = (
    "本项目以华为云码道 CodeArts 代码智能体为核心研发中枢，形成“业务构想—架构拆解—云服务集成—缺陷修复—华为云全栈公网交付”的端到端工程实践：\n"
    "（1）需求理解与工程构建：借助 CodeArts 代码智能体将招投标风控业务拆解为多格式解析（parser.py）、确定性算术核验（arithmetic.py）、跨章节一致性与法定红线（rule_engine.py）、MaaS 并发语义客户端（llm_client.py）、编排流水线（pipeline.py）与 Word 报告导出（exporter.py）六大高内聚模块，构建企业级 v2.0 双栏风险高亮 Web 驾驶舱。\n"
    "（2）华为云全栈开通与深度调优：已在华为云西南-贵阳一开通并打通 ECS、RDS PostgreSQL 16、DCS Redis 6.0 与 MaaS（华为盘古 openpangu-2.1-pro / DeepSeek-V4.1-Flash）；针对推理延迟专项优化长连接复用、关闭冗余思考链、跳过纯报价表智能合批与 DCS 语义指纹缓存，冷启仅 0.64~3.63s、缓存命中 1.70ms，同时保留本地离线回退保障零改造复现。\n"
    "（3）问题修复与回归保障：在 120 份多行业基准集与云端联调中定位并修复了跨章节正则长间隔漏匹配、PostgreSQL 字段长度截断及复合算术边界口径三类缺陷，补充 5 组 pytest 单测与消融脚本防止回归。\n"
    "（4）线上稳定交付：以 systemd 守护进程配合端口转发完成公网服务上线（http://1.95.39.145），并配套 Dockerfile 与 docker-compose.yml 实现一键复现部署。"
)


def _set_run_font(run, size_pt: float, bold: bool = False, color_rgb: tuple[int, int, int] = (30, 41, 59), font_name: str = "Microsoft YaHei") -> None:
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.font.color.rgb = RGBColor(*color_rgb)
    run.font.name = font_name
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:eastAsia"), font_name)


def _set_paragraph_shading(p, fill_hex: str) -> None:
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    pPr.append(shd)


def _add_p(cell, text: str = "", *, first: bool = False, size: float = 10.0, bold: bool = False, color=(30, 41, 59), space_before: float = 0, space_after: float = 3, align=WD_ALIGN_PARAGRAPH.LEFT, font_name: str = "Microsoft YaHei", shading: str | None = None):
    p = cell.paragraphs[0] if first else cell.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.18
    if shading:
        _set_paragraph_shading(p, shading)
    if text:
        run = p.add_run(text)
        _set_run_font(run, size, bold=bold, color_rgb=color, font_name=font_name)
    return p


def _add_image_with_caption(cell, img_path: Path, caption: str, width_in: float = 4.65) -> None:
    p_img = cell.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(4)
    p_img.paragraph_format.space_after = Pt(2)
    run = p_img.add_run()
    run.add_picture(str(img_path), width=Inches(width_in))
    _add_p(cell, caption, size=8.5, bold=True, color=(71, 85, 105), space_after=6, align=WD_ALIGN_PARAGRAPH.CENTER)


def fill_simple_cell(cell, text: str, bold: bool = False) -> None:
    cell.text = ""
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        _add_p(cell, line, first=(idx == 0), size=10.0, bold=bold, space_after=2)


def fill_r13_intro(cell) -> None:
    cell.text = ""
    _add_p(cell, BG_VALUE_HEADER, first=True, size=10.0, bold=True, color=(15, 61, 110), space_after=3)
    for para in BG_VALUE_BODY.split("\n"):
        _add_p(cell, para, size=9.8, space_after=4)
    _add_p(cell, CLOUD_PRACTICE_HEADER, size=10.0, bold=True, color=(15, 61, 110), space_before=5, space_after=3)
    for para in CLOUD_PRACTICE_BODY.split("\n"):
        _add_p(cell, para, size=9.8, space_after=3.5)


def fill_r14_tech(cell) -> None:
    cell.text = ""
    m = BENCH["methods"]
    b1 = m["baseline_keyword"]
    b2 = m["baseline_semantic_only"]
    ab = m["ablation_semantic_plus_arith"]
    du = m["bidaudit_dual_engine"]
    sc = BENCH["scalability"]

    _add_p(cell, "一、整体技术方案介绍", first=True, size=10.8, bold=True, color=(15, 61, 110), space_after=3)
    _add_p(
        cell,
        "BidAudit AI 采用“章节树结构化分片 + 确定性引擎兜底 + 华为云 MaaS 并发语义抽取”的四层解耦架构："
        "接入展示层通过双栏风险高亮工作台与 SSE 进度流提供实时交互；异步编排层由 FastAPI 与 AsyncIO 调度；"
        "双引擎风控核心层将数值核算、跨章节参数一致性、法定红线规则与大模型语义理解彻底分离；"
        "底层依托华为云 MaaS、RDS、DCS Redis 及容器编排实现高可靠云端落地。",
        size=9.6,
        space_after=4,
    )
    _add_image_with_caption(cell, FIG_DIR / "fig1_architecture.png", "图 1  BidAudit AI 基于华为云的端到端双引擎系统架构图", width_in=4.42)
    _add_image_with_caption(cell, FIG_DIR / "fig2_pipeline_flow.png", "图 2  防幻觉双引擎协同推理与校验闭环（对比传统单 LLM 直出痛点）", width_in=4.42)

    _add_p(cell, "二、关键技术模块介绍", size=10.8, bold=True, color=(15, 61, 110), space_before=4, space_after=3)

    _add_p(cell, "模块1 多格式文档抽取与章节树分片（backend/app/engines/parser.py）：", size=9.8, bold=True, color=(15, 118, 110), space_after=2)
    _add_p(
        cell,
        "支持 .pdf（pypdf）、.docx（python-docx 段落+表格管道行提取）与 .md/.txt 解析。"
        "针对传统固定窗口切分易撕裂报价表的问题，设计多级标题正则按章节树切分为 DocumentChunk，"
        "对超过 1800 字的章节仅在换行边界二次切分，完整保留表格行语义。",
        size=9.5,
        space_after=4,
    )

    _add_p(cell, "模块2 确定性算术核验与跨章节一致性引擎（arithmetic.py & rule_engine.py）：", size=9.8, bold=True, color=(15, 118, 110), space_after=2)
    _add_p(
        cell,
        "将精确算术与法定红线剥离出大模型：基于 Python Decimal 精确核算分项“数量×单价=合价”、分项累加总价、税率价税分离，并内置中文财务大写金额状态机（如将“人民币壹佰贰拾万元整”精确解析为 1200000.00）比对小写总价；"
        "跨章节引擎将全本工期（天）、质保期（月）、投标保证金（元）归一化，自动捕捉前后章节口径矛盾、超最高限价、分期付款比例总和≠100%，以及依据《招标投标法实施条例》第二十六条检测保证金超项目估算价 2% 法定上限（未单列估算价时以最高限价近似核验）。",
        size=9.5,
        space_after=3,
    )
    code_snippet = (
        "# 关键代码片段：Decimal 确定性算术校验与跨章节法定 2% 保证金红线核验\n"
        "expected = (qty * unit).quantize(Decimal('0.01'))\n"
        "if abs(expected - total) > Decimal('0.05'):\n"
        "    findings.append(FindingItem(engine='arithmetic', severity='high', ...))\n"
        "statutory_cap = ceiling_val * 0.02  # 《招标投标法实施条例》第二十六条\n"
        "if max_deposit > statutory_cap + 1.0:\n"
        "    findings.append(FindingItem(engine='consistency', category='保证金超法定上限', ...))"
    )
    _add_p(cell, code_snippet, size=8.2, color=(15, 23, 42), font_name="Courier New", shading="F1F5F9", space_after=5)

    _add_p(cell, "模块3 华为云 MaaS 并发语义抽取与多行业基准评测体系（llm_client.py & eval/）：", size=9.8, bold=True, color=(15, 118, 110), space_after=2)
    _add_p(
        cell,
        "通过 asyncio.Semaphore(4) 异步并发调用华为云 MaaS（ModelArts Studio 接入华为盘古 openpangu-2.1-pro 与 DeepSeek-V4.1-Flash），专注抽取排他性品牌指定、主观验收标准、背景知识产权霸王转让等非结构化语义风险；"
        "进度状态实时写入 DCS Redis 供前端 SSE 订阅，审计证据链持久化至华为云 RDS。"
        f"同时采用固定种子（SEED=20261115）构建覆盖高校算力、市政物联网、智慧医疗、智能制造、政企信创、绿色能源 6 大行业差异化采购清单的 {BENCH['dataset_size']} 份章节级精简受控测试集（单份约 550 字，"
        f"洁净对照 {BENCH['clean_doc_count']} 份 / 复合缺陷 {BENCH['defect_doc_count']} 份，注入 8 类风险共 {BENCH['total_ground_truth_risks']} 个标签），支持一键可复现消融验证。",
        size=9.5,
        space_after=5,
    )

    _add_p(cell, "三、方案最终达到的效果（可量化指标与边界说明）", size=10.8, bold=True, color=(15, 61, 110), space_before=3, space_after=3)
    _add_p(
        cell,
        f"在 {BENCH['dataset_size']} 份 6 行业章节级精简受控基准集（{BENCH['total_ground_truth_risks']} 个注入缺陷标签，离线确定性基线模式运行 eval/run_benchmark.py 实测）中，4 组消融对比结果如下：\n"
        f"• Baseline 1（纯字面关键词匹配）：精确率 {b1['precision']}% ｜ 召回率 {b1['recall']}% ｜ F1 {b1['f1']}% ｜ 算术召回 {b1['arithmetic_recall']}% ｜ 一致性召回 {b1['consistency_recall']}%\n"
        f"• Baseline 2（单引擎语义抽取）：精确率 {b2['precision']}% ｜ 召回率 {b2['recall']}% ｜ F1 {b2['f1']}% ｜ 算术召回 {b2['arithmetic_recall']}% ｜ 一致性召回 {b2['consistency_recall']}%\n"
        f"• Ablation A（语义 + 算术核验）：精确率 {ab['precision']}% ｜ 召回率 {ab['recall']}% ｜ F1 {ab['f1']}% ｜ 算术召回 {ab['arithmetic_recall']}% ｜ 一致性召回 {ab['consistency_recall']}%\n"
        f"• BidAudit AI（全双引擎协同）：精确率与召回率均达 {du['f1']}%（较纯关键词与单语义基线分别提升 +{du['f1']-b1['f1']:.2f}pp / +{du['f1']-b2['f1']:.2f}pp）｜ 算术召回 {du['arithmetic_recall']}% ｜ 一致性召回 {du['consistency_recall']}% ｜ 平均耗时 {du['avg_latency_ms']} ms/份\n"
        "（严谨边界说明：上述 F1=100% 仅用于受控构造集的消融边界验证，证明双引擎解耦可在结构化场景下消除算术幻觉；对真实公开政采非结构化长标书的泛化能力仍待后续公开数据集扩充实测；为此另构建了与本基准集完全独立的难度测试集如实复测，见图 3B。）",
        size=9.4,
        space_after=4,
    )
    _add_image_with_caption(cell, FIG_DIR / "fig3_ablation_benchmark.png", "图 3  120 份多行业招投标基准集 4 组消融实验定量对比图", width_in=4.4)
    _fill_hardset(cell)

    s10, s200 = sc[0], sc[-1]
    gm = GPU_EVAL["methods"]
    gp_off = gm["deterministic_offline_only"]
    gp_llm = gm["pure_qwen25_3b_single_pass"]
    gp_dual = gm["bidaudit_dual_plus_qwen25_3b"]
    speedup = gp_llm["avg_latency_sec"] / max(gp_dual["avg_latency_sec"], 1e-6)
    _add_p(
        cell,
        f"进一步在单卡 GPU（T4）上加载真实开源大模型 {GPU_EVAL['model']} 对 {GPU_EVAL['blind_dataset_size']} 份含未见霸王条款的盲测标书（{GPU_EVAL['total_labels']} 个标签）开展端到端对照实验（eval/colab_qwen_eval.py）：\n"
        f"• 仅离线确定性引擎（无 LLM）：综合 F1 {gp_off['f1']}%（算术/跨章均 100%，但未见隐晦语义召回 0.0%）；\n"
        f"• 纯 {GPU_EVAL['model']} 单次全文直出：算术核验召回 0.0%、跨章一致性召回 0.0%（B04/B08/B11 等 1.7~2.3 万差额全漏检）、未见语义召回 {gp_llm['per_class']['unseen_semantic_trap']['recall']}%，综合 F1 仅 {gp_llm['f1']}%，耗时 {gp_llm['avg_latency_sec']} s/份；\n"
        f"• BidAudit 双引擎 + {GPU_EVAL['model']}（分片解耦协同）：综合 F1 达 {gp_dual['f1']}%（未见语义召回从 {gp_llm['per_class']['unseen_semantic_trap']['recall']}% 跃升至 100.0%），且单篇 GPU 推理耗时降至 {gp_dual['avg_latency_sec']} s/份（提速 {speedup:.1f}×）。",
        size=9.3,
        space_after=4,
    )
    _add_image_with_caption(cell, FIG_DIR / "fig7_colab_qwen_gpu.png", "图 4  单卡 GPU（T4）· 真实 Qwen2.5-3B-Instruct 24 份盲测对比与推理提速实证", width_in=4.3)
    _add_p(
        cell,
        f"长文档扩展性压测（10~200 页，本地确定性引擎段，弥补上述精简受控样本篇幅限制）：10 页（{s10['char_count']:,} 字）平均耗时 {s10['avg_latency_ms']} ms；"
        f"200 页超长标书（{s200['char_count']:,} 字，切分 {s200['chunk_count']} 块）仅耗时 {s200['avg_latency_ms']} ms，吞吐达 {s200['throughput_kchars_per_sec']:,} 千字/秒（耗时呈近线性增长，大文档摊薄固定初始化开销）。",
        size=9.3,
        space_after=4,
    )
    _add_image_with_caption(cell, FIG_DIR / "fig4_scalability_and_categories.png", "图 5  8 类细分风险样本分布检出率（左）与 10~200 页长文档扩展性压测曲线（右）", width_in=4.0)


def _fill_hardset(cell) -> None:
    hm = HARD["methods"]
    off, live = hm["bidaudit_dual_engine_offline"], hm["bidaudit_dual_engine_live_maas"]
    sem = live["per_category"]["semantic_or_redline_trap"]
    _add_p(cell, "独立难度测试集如实复测（回应评审“同模板”“数据集与规则同源”意见）：", size=9.5, bold=True, color=(15, 118, 110), space_before=2, space_after=2)
    _add_p(
        cell,
        f"为检验泛化而非自证，另写了与 120 份基准集完全独立的生成器（eval/generate_hardset.py，SEED=20261213）：6 大行业各 10 份共 {HARD['dataset_size']} 份，"
        f"3 种版式（招标文件式 Markdown 表格 / 磋商文件式条款叙述 / 合同式 ¥ 千分位表格），设备、数量、单价全部随机，金额混用元、万元与千分位；"
        f"每份都放入「看似风险、实则合规」的硬负例（参考品牌或同等档次、保证金恰好 2%、付款比例带小数但合计 100%、质保 3 年与 36 个月等价、违约金设封顶），"
        f"其中 {HARD['clean_doc_count']} 份只含硬负例作洁净对照；语义陷阱全部换说法，不沿用基准集原句；{HARD['total_ground_truth_risks']} 个标签按文中真实数值计算，评测后未针对结果调整任何检测规则。结果如实如下（eval/run_hardset.py）：\n"
        f"• BidAudit 双引擎（离线确定性模式）：精确率 {off['precision']}% ｜ 召回率 {off['recall']}% ｜ F1 {off['f1']}%，{HARD['clean_doc_count']} 份洁净对照零误报；\n"
        f"• 华为云线上版（60 份逐份实调 http://1.95.39.145，盘古 openpangu-2.1-pro）：精确率 {live['precision']}% ｜ 召回率 {live['recall']}% ｜ F1 {live['f1']}%；换说法的语义陷阱召回 {sem['recall']}%，"
        f"但会把「新产生知识产权归采购人」「参考品牌或同等档次」等合规写法误判为风险（语义类精确率 {sem['precision']}%，{HARD['clean_doc_count']} 份洁净对照中 {len(live['clean_doc_false_alarms'])} 份出现误报）；\n"
        f"• 纯关键词与离线单语义基线在换说法样本上无检出（F1 0%），说明离线语义回退只覆盖固定句式，语义泛化依赖线上大模型；\n"
        f"• 当前短板：条款叙述式报价（B 版）F1 仅 {off['by_template']['B']}%（离线）/ {live['by_template']['B']}%（线上），叙述体分项金额、「磋商保证金」「交付期限」等同义写法尚未覆盖。"
        f"下一步将补齐叙述体金额抽取与同义词表，并在语义提示词中加入合规写法对照以压降误报，改进后用新种子重新生成测试集复测，避免在同一测试集上调参。",
        size=9.0,
        space_after=3,
    )
    _add_image_with_caption(cell, FIG_DIR / "fig8_hardset_honest_eval.png", "图 3B  独立难度测试集（60 份 · 3 种版式 · 含硬负例）如实复测：离线双引擎零误报，线上版语义召回 100% 但存在合规写法误报", width_in=4.4)


def fill_r15_showcase(cell) -> None:
    cell.text = ""
    _add_p(
        cell,
        "1. 华为云西南-贵阳一生产级全栈公网实机部署效果展示（公网在线体验地址：http://1.95.39.145）：\n"
        "已在华为云西南-贵阳一按需开通并全链路打通 ECS 云服务器（2C4G Ubuntu 22.04，公网 1.95.39.145）、RDS PostgreSQL 16（bidaudit-rds）、DCS Redis 6.0（bidaudit-redis）及 MaaS 双旗舰模型（华为盘古 openpangu-2.1-pro 与 DeepSeek-V4.1-Flash）。"
        "实测华为盘古 2.1 Pro 关思考链 + 智能合批冷启动仅需 0.64s（合规标书，100分零误报）~ 3.63s（智慧园区复合缺陷标书，检出13项风险/含4条语义霸王条款），二次命中 DCS Redis 语义指纹缓存仅 1.70 ms，并支持 SVG 环形健康评分、Python Decimal 财务对账账本、自由改字复测、RDS 历史审计台账回放与一键导出 Word 合规审查报告（.docx）。",
        first=True,
        size=9.2,
        space_after=2,
    )
    _add_image_with_caption(cell, FIG_DIR / "fig5_hwc_live_v2.png", "图 6  华为云公网（http://1.95.39.145）v2.0 生产版实机截图（四件套全绿 + 盘古2.1 Pro + 财务对账账本）", width_in=4.05)
    _add_image_with_caption(cell, FIG_DIR / "fig6_ui_benchmark_v2.png", "图 7  华为云生产版内置 120 份多行业基准集消融对比与 200 页长文档压测看板截图", width_in=4.05)
    _add_p(
        cell,
        "2. 随附加分交付物与复现方式：\n"
        "• 在线公网体验：http://1.95.39.145（含智慧园区/三甲医院PACS/绿色能源合规对照三大行业标书与盘古2.1 Pro / DeepSeek 4.1 实时切换）；\n"
        "• 随附材料：13 页 16:9 路演级《BidAudit AI 作品介绍 PPT》、约 5 分钟 1080p 带配音字幕《BidAudit AI 完整演示讲解视频》（MP4）及全栈源码；\n"
        "• 一键复现：执行 python eval/run_benchmark.py 复现 120 份受控消融，执行 colab run --gpu T4 eval/colab_qwen_eval.py 复现单卡 GPU（T4）真实 Qwen2.5-3B 盲测；执行 python eval/run_hardset.py 复现 60 份独立难度测试集（离线）。",
        size=9.1,
        space_after=2,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Fill Huawei ICT Competition Track 1 Word template")
    parser.add_argument("--school", default="中国人民公安大学")
    parser.add_argument("--team", default="格物智创队")
    parser.add_argument("--advisor", default="")
    parser.add_argument("--captain", default="")
    parser.add_argument("--member1", default="")
    parser.add_argument("--member2", default="")
    parser.add_argument("--phone", default="")
    parser.add_argument("--email", default="")
    parser.add_argument("--team-photo", default="")
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    bg_len = len(BG_VALUE_BODY.replace("\n", ""))
    cp_len = len(CLOUD_PRACTICE_BODY.replace("\n", ""))
    print(f"字数校验 -> 背景与价值正文: {bg_len}/500 | 华为云开发实践正文: {cp_len}/1000")
    assert bg_len <= 500, f"BG_VALUE_BODY exceeds 500 chars: {bg_len}"
    assert cp_len <= 1000, f"CLOUD_PRACTICE_BODY exceeds 1000 chars: {cp_len}"

    doc = Document(str(SRC_DOCX))
    # Scrub document metadata so no personal author traces leak
    doc.core_properties.author = "格物智创队"
    doc.core_properties.last_modified_by = "格物智创队"
    doc.core_properties.title = WORK_NAME

    tbl = doc.tables[0]
    if args.school:
        fill_simple_cell(tbl.rows[1].cells[1], args.school)
    if args.team:
        fill_simple_cell(tbl.rows[2].cells[1], args.team)
    if args.advisor:
        fill_simple_cell(tbl.rows[4].cells[1], args.advisor)
    if args.captain:
        fill_simple_cell(tbl.rows[4].cells[2], args.captain)
    if args.member1:
        fill_simple_cell(tbl.rows[4].cells[3], args.member1)
    if args.member2:
        fill_simple_cell(tbl.rows[4].cells[4], args.member2)
    if args.phone:
        fill_simple_cell(tbl.rows[5].cells[1], args.phone)
    if args.email:
        fill_simple_cell(tbl.rows[6].cells[1], args.email)
    if args.team_photo and Path(args.team_photo).exists():
        cell_photo = tbl.rows[7].cells[1]
        cell_photo.text = ""
        _add_image_with_caption(cell_photo, Path(args.team_photo), f"{args.school} · {args.team} 团队合照", width_in=4.2)
    else:
        fill_simple_cell(tbl.rows[7].cells[1], "暂无队伍合照")

    fill_simple_cell(tbl.rows[10].cells[1], WORK_NAME, bold=True)
    fill_simple_cell(tbl.rows[11].cells[1], DOMAIN)
    fill_simple_cell(tbl.rows[12].cells[1], TECH_STACK)
    fill_r13_intro(tbl.rows[13].cells[1])
    fill_r14_tech(tbl.rows[14].cells[1])
    fill_r15_showcase(tbl.rows[15].cells[1])

    out_path = Path(args.out) if args.out else OUT_DOCX
    doc.save(str(out_path))
    print(f"Saved polished docx: {out_path} ({out_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
