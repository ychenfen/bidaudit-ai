from __future__ import annotations

import json
import subprocess
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = ROOT / "docs" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)
BENCH = json.loads((ROOT / "eval" / "results" / "benchmark_summary.json").read_text(encoding="utf-8"))

import os
CHROME = os.getenv(
    "CHROME_BIN",
    str(Path.home() / "Library/Caches/ms-playwright/chromium-1255/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing"),
)

# Register macOS Chinese font for matplotlib
for fp in [
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
]:
    if Path(fp).exists():
        font_manager.fontManager.addfont(fp)
        prop = font_manager.FontProperties(fname=fp)
        plt.rcParams["font.sans-serif"] = [prop.get_name(), "Heiti TC", "Arial Unicode MS"]
        break
plt.rcParams["axes.unicode_minus"] = False


def render_html_diagram(html_content: str, out_png: Path, width: int, height: int) -> None:
    tmp_html = FIG_DIR / f"_tmp_{out_png.stem}.html"
    tmp_html.write_text(html_content, encoding="utf-8")
    subprocess.run(
        [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--force-device-scale-factor=2",
            f"--window-size={width},{height}",
            f"--screenshot={out_png}",
            f"file://{tmp_html}",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    tmp_html.unlink(missing_ok=True)


def build_fig1_architecture() -> None:
    html = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8"><style>
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  width: 1280px; height: 740px; background: #ffffff;
  font-family: -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif;
  padding: 24px 28px; color: #0f172a;
}
.title-bar { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 16px; }
.title-bar h1 { font-size: 22px; font-weight: 800; color: #0f172a; }
.title-bar span { font-size: 13px; color: #64748b; font-weight: 600; }
.main-wrap { display: grid; grid-template-columns: 1fr 228px; gap: 16px; height: 644px; }
.layers { display: flex; flex-direction: column; justify-content: space-between; gap: 10px; }
.layer {
  border-radius: 12px; padding: 13px 16px; border: 1.5px solid #cbd5e1;
  position: relative;
}
.layer-label {
  font-size: 12px; font-weight: 800; letter-spacing: 0.04em; text-transform: uppercase;
  margin-bottom: 9px; display: flex; justify-content: space-between; align-items: center;
}
.l-ui { background: #f0f9ff; border-color: #7dd3fc; }
.l-ui .layer-label { color: #0369a1; }
.l-orch { background: #f8fafc; border-color: #94a3b8; }
.l-orch .layer-label { color: #334155; }
.l-core { background: #ecfdf5; border-color: #6ee7b7; }
.l-core .layer-label { color: #047857; }
.l-cloud { background: #eef2ff; border-color: #a5b4fc; }
.l-cloud .layer-label { color: #3730a3; }

.boxes { display: grid; gap: 10px; }
.cols-3 { grid-template-columns: repeat(3, 1fr); }
.cols-4 { grid-template-columns: repeat(4, 1fr); }
.cols-2 { grid-template-columns: 1.15fr 1fr; }
.box {
  background: #ffffff; border: 1px solid #cbd5e1; border-radius: 9px;
  padding: 10px 12px; box-shadow: 0 1px 2px rgba(15,23,42,0.05);
}
.box h3 { font-size: 13.5px; font-weight: 700; color: #0f172a; margin-bottom: 4px; }
.box p { font-size: 11.5px; color: #475569; line-height: 1.45; }
.box.accent-blue { border-top: 3px solid #0284c7; }
.box.accent-teal { border-top: 3px solid #0f766e; }
.box.accent-indigo { border-top: 3px solid #4338ca; }
.box.accent-red { border-top: 3px solid #dc2626; }

.arrow-row { text-align: center; font-size: 11.5px; font-weight: 700; color: #64748b; line-height: 1; margin: -4px 0; }

.side-pillar {
  background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);
  border-radius: 12px; padding: 16px 14px; color: #f8fafc;
  display: flex; flex-direction: column; justify-content: space-between;
}
.side-pillar h2 { font-size: 15px; font-weight: 800; color: #38bdf8; margin-bottom: 4px; }
.side-pillar .sub { font-size: 11px; color: #94a3b8; margin-bottom: 10px; line-height: 1.4; }
.step-item {
  background: rgba(255,255,255,0.07); border: 1px solid rgba(148,163,184,0.22);
  border-radius: 8px; padding: 9px 10px; margin-bottom: 8px;
}
.step-item strong { display: block; font-size: 12px; color: #e0f2fe; margin-bottom: 2px; }
.step-item span { font-size: 11px; color: #cbd5e1; line-height: 1.38; display: block; }
.hw-tag {
  font-size: 10.5px; padding: 2px 7px; border-radius: 99px;
  background: #dc2626; color: #ffffff; font-weight: 700;
}
</style></head><body>
<div class="title-bar">
  <h1>BidAudit AI · 基于华为云的招投标双引擎风控审查系统架构</h1>
  <span>第十一届华为ICT大赛创新赛 · 赛题1 技术架构图</span>
</div>
<div class="main-wrap">
  <div class="layers">
    <div class="layer l-ui">
      <div class="layer-label"><span>01 交互展示层 · Presentation Layer</span><span>Web 驾驶舱 + SSE 实时流</span></div>
      <div class="boxes cols-3">
        <div class="box accent-blue"><h3>标书原件风险高亮工作台</h3><p>支持 PDF / DOCX / MD 上传，自动定位并高亮算术差额、超限价与霸王条款原文</p></div>
        <div class="box accent-blue"><h3>分引擎证据链审查面板</h3><p>按算术 / 一致性 / 语义引擎筛选风险卡片，展示法规依据与精确修正值</p></div>
        <div class="box accent-blue"><h3>消融评测与压测看板</h3><p>实时可视化 120 份基准集 F1 指标与 10~200 页扩展性压测结果</p></div>
      </div>
    </div>
    <div class="arrow-row">▼ HTTPS / REST API (/api/audits, /api/benchmark) &amp; Server-Sent Events (SSE 进度推送) ▼</div>
    <div class="layer l-orch">
      <div class="layer-label"><span>02 异步编排与解析层 · Orchestration &amp; Parser Layer</span><span>FastAPI + AsyncIO</span></div>
      <div class="boxes cols-3">
        <div class="box"><h3>多格式文档抽取器</h3><p>pypdf / python-docx 提取全文与报价表管道行，完整保留表格结构</p></div>
        <div class="box"><h3>章节树结构化分片</h3><p>正则识别章节层级生成 DocumentChunk，换行边界二次切分防止断表</p></div>
        <div class="box"><h3>双引擎并发编排器</h3><p>确定性引擎同步兜底 + Semaphore(4) 并发调用大模型 + 风险去重分级</p></div>
      </div>
    </div>
    <div class="arrow-row">▼ 确定性计算与语义抽取解耦并行（彻底消除大模型算术幻觉与跨页漏检） ▼</div>
    <div class="layer l-core">
      <div class="layer-label"><span>03 双引擎风控核心层 · Dual-Engine Audit Core</span><span>确定性校验 × 语义推理</span></div>
      <div class="boxes cols-3">
        <div class="box accent-teal"><h3>确定性算术核验引擎</h3><p>Python Decimal 精确校验：数量×单价、分项累加、人民币大写解析、税率换算</p></div>
        <div class="box accent-teal"><h3>跨章节一致性与红线引擎</h3><p>工期/质保/保证金跨章归一比对、超最高限价、保证金超2%红线、付款比例≠100%</p></div>
        <div class="box accent-indigo"><h3>华为云 MaaS 语义抽取</h3><p>调用 ModelArts Studio (DeepSeek-V3) 抽取隐含资质壁垒、主观验收与知产漏洞</p></div>
      </div>
    </div>
    <div class="arrow-row">▼ SQLAlchemy ORM 持久化 / Redis 状态缓存 / OpenAI 兼容协议接入 ▼</div>
    <div class="layer l-cloud">
      <div class="layer-label"><span>04 华为云基础设施与服务层 · Huawei Cloud Infrastructure</span><span class="hw-tag">华为云核心技术栈</span></div>
      <div class="boxes cols-4">
        <div class="box accent-red"><h3>华为云 MaaS</h3><p>ModelArts Studio 大模型推理服务（支持离线确定性回退）</p></div>
        <div class="box accent-red"><h3>华为云 RDS</h3><p>PostgreSQL/MySQL 存储 audit_tasks 与审计证据链</p></div>
        <div class="box accent-red"><h3>华为云 DCS Redis</h3><p>承载分片任务进度缓存与 SSE 实时事件总线</p></div>
        <div class="box accent-red"><h3>ECS / 容器部署</h3><p>Dockerfile + docker-compose 一键编排与快速上云</p></div>
      </div>
    </div>
  </div>

  <div class="side-pillar">
    <div>
      <h2>华为云码道 CodeArts</h2>
      <div class="sub">代码智能体与 Skills 贯穿“想法 → 应用”研发全周期</div>
      <div class="step-item"><strong>1. 需求拆解与骨架生成</strong><span>梳理 8 类废标风控场景，自动生成 FastAPI 架构与 ORM 模型</span></div>
      <div class="step-item"><strong>2. 云服务关联开通</strong><span>通过 Skills 快速引导配置华为云 RDS、DCS Redis 与 MaaS 连接</span></div>
      <div class="step-item"><strong>3. 缺陷修复与单测回归</strong><span>定位跨章节长间隔正则漏匹与标注逻辑漏洞，自动补充 pytest 回归</span></div>
      <div class="step-item"><strong>4. 容器化编排与评测</strong><span>生成多服务 Compose 模板与 120 份基准集自动化消融脚本</span></div>
    </div>
    <div style="font-size:11px;color:#34d399;border-top:1px solid rgba(148,163,184,0.25);padding-top:10px;line-height:1.45;">
      <strong>可复现保证：</strong>内置本地 SQLite + 内存 TTL + 离线语义回退，无公网凭证即可完整复现 120 份评测集。
    </div>
  </div>
</div>
</body></html>"""
    render_html_diagram(html, FIG_DIR / "fig1_architecture.png", 1280, 740)


def build_fig2_pipeline_flow() -> None:
    html = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8"><style>
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  width: 1280px; height: 568px; background: #ffffff;
  font-family: -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif;
  padding: 22px 28px; color: #0f172a;
}
h1 { font-size: 21px; font-weight: 800; margin-bottom: 14px; }
.compare-box {
  border-radius: 12px; padding: 14px 18px; margin-bottom: 14px; border: 1.5px solid #e2e8f0;
}
.old-way { background: #fef2f2; border-color: #fecaca; }
.new-way { background: #f0fdf4; border-color: #86efac; height: 376px; }
.sec-tag {
  display: inline-block; font-size: 12px; font-weight: 800; padding: 3px 10px;
  border-radius: 99px; margin-bottom: 10px;
}
.tag-red { background: #dc2626; color: #ffffff; }
.tag-green { background: #059669; color: #ffffff; }

.old-flow { display: flex; align-items: center; gap: 12px; }
.node {
  background: #ffffff; border: 1px solid #cbd5e1; border-radius: 9px;
  padding: 10px 13px; flex: 1;
}
.node h3 { font-size: 13px; font-weight: 700; margin-bottom: 3px; }
.node p { font-size: 11.5px; color: #475569; line-height: 1.4; }
.arr { font-size: 18px; font-weight: 800; color: #94a3b8; flex-shrink: 0; }

.new-grid {
  display: grid; grid-template-columns: 185px 26px 190px 26px 1fr 26px 210px;
  align-items: center; height: 274px;
}
.stack-3 { display: flex; flex-direction: column; gap: 10px; }
.track-card {
  background: #ffffff; border: 1.5px solid #cbd5e1; border-radius: 10px;
  padding: 10px 14px; box-shadow: 0 1px 3px rgba(15,23,42,0.05);
}
.t-arith { border-left: 5px solid #0284c7; }
.t-rule { border-left: 5px solid #0f766e; }
.t-llm { border-left: 5px solid #4338ca; }
.track-card h3 { font-size: 13px; font-weight: 800; margin-bottom: 3px; }
.track-card p { font-size: 11.5px; color: #334155; line-height: 1.4; }
.tall-card {
  background: #ffffff; border: 1.5px solid #94a3b8; border-radius: 10px;
  padding: 14px 13px; height: 220px; display: flex; flex-direction: column; justify-content: center;
}
.tall-card h3 { font-size: 13.5px; font-weight: 800; color: #0f172a; margin-bottom: 6px; }
.tall-card p { font-size: 11.5px; color: #475569; line-height: 1.5; }
.tall-card.out { border-color: #059669; background: #ecfdf5; }
.badge-sm {
  display: inline-block; margin-top: 8px; font-size: 11px; font-weight: 700;
  padding: 3px 8px; border-radius: 6px; background: #0f172a; color: #38bdf8;
}
</style></head><body>
<h1>BidAudit AI 防幻觉双引擎协同推理与校验闭环</h1>

<div class="compare-box old-way">
  <span class="sec-tag tag-red">传统痛点：单一大模型直出方案</span>
  <div class="old-flow">
    <div class="node"><h3>百页标书整篇截断输入</h3><p>超过上下文窗口或中段注意力衰减，关键条款漏检</p></div>
    <div class="arr">→</div>
    <div class="node"><h3>LLM 兼任算术与比对</h3><p>对乘加核算、人民币大写与跨页数字极易产生算术幻觉</p></div>
    <div class="arr">→</div>
    <div class="node" style="border-color:#fca5a5;"><h3>风险漏报 / 误报高发</h3><p>120份基准集实测：算术召回 0%、整体 F1 仅 23.12%</p></div>
  </div>
</div>

<div class="compare-box new-way">
  <span class="sec-tag tag-green">BidAudit AI 创新架构：章节树分片 + 确定性引擎兜底 + MaaS 并发语义协同</span>
  <div class="new-grid">
    <div class="tall-card">
      <h3>1. 多格式抽取</h3>
      <p>PDF / DOCX / MD 解析正文并提取报价表管道行，保留完整单元格语义。</p>
      <span class="badge-sm">parser.py</span>
    </div>
    <div class="arr" style="text-align:center;">→</div>
    <div class="tall-card">
      <h3>2. 章节树分片</h3>
      <p>按目录层级切分 DocumentChunk，超长章节在换行边界切分，严禁截断表格。</p>
      <span class="badge-sm">O(N) 线性切分</span>
    </div>
    <div class="arr" style="text-align:center;">→</div>
    <div class="stack-3">
      <div class="track-card t-arith">
        <h3>通道 A · 确定性算术核验引擎（Python Decimal）</h3>
        <p>精确核算 数量×单价=合价、分项累加之和、人民币大写汉字解析、税率换算，消除浮点误差与算术幻觉。</p>
      </div>
      <div class="track-card t-rule">
        <h3>通道 B · 跨章节一致性与法定红线引擎</h3>
        <p>统一换算全本工期(天)/质保(月)/保证金(元)，检测跨章矛盾、超最高限价、保证金超2%法定上限、付款≠100%。</p>
      </div>
      <div class="track-card t-llm">
        <h3>通道 C · 华为云 MaaS 并发语义抽取（Semaphore=4）</h3>
        <p>异步调用 ModelArts Studio (DeepSeek-V3) 抽取排他性品牌指定、主观验收与知识产权霸王条款，返回标准 JSON。</p>
      </div>
    </div>
    <div class="arr" style="text-align:center;">→</div>
    <div class="tall-card out">
      <h3>4. 证据聚合与持久化</h3>
      <p>按 (engine, title, section) 去重并按高/中/低危排序；进度实时写入 <strong>DCS Redis (SSE)</strong>，完整证据链落库 <strong>华为云 RDS</strong>。</p>
      <span class="badge-sm" style="background:#059669;color:#fff;">基准 F1 = 100.0%</span>
    </div>
  </div>
</div>
</body></html>"""
    render_html_diagram(html, FIG_DIR / "fig2_pipeline_flow.png", 1280, 568)


def build_fig3_ablation() -> None:
    m = BENCH["methods"]
    methods = [
        "Baseline 1\n纯字面关键词",
        "Baseline 2\n单引擎语义抽取",
        "Ablation A\n语义+算术核验",
        "BidAudit AI\n全双引擎协同",
    ]
    keys = ["baseline_keyword", "baseline_semantic_only", "ablation_semantic_plus_arith", "bidaudit_dual_engine"]

    metrics = [
        ("综合 F1 (%)", [m[k]["f1"] for k in keys], "#0284c7"),
        ("综合 Recall (%)", [m[k]["recall"] for k in keys], "#0f766e"),
        ("算术核验召回 (%)", [m[k]["arithmetic_recall"] for k in keys], "#f59e0b"),
        ("一致性红线召回 (%)", [m[k]["consistency_recall"] for k in keys], "#dc2626"),
    ]

    fig, ax = plt.subplots(figsize=(10.5, 4.8), dpi=300)
    x = np.arange(len(methods))
    width = 0.19

    for idx, (label, vals, color) in enumerate(metrics):
        offset = (idx - 1.5) * width
        bars = ax.bar(x + offset, vals, width, label=label, color=color, edgecolor="white", linewidth=0.7, zorder=3)
        for bar, v in zip(bars, vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                v + 1.8,
                f"{v:.1f}%" if v not in (0.0, 100.0) else f"{int(v)}%",
                ha="center",
                va="bottom",
                fontsize=8.2,
                fontweight="bold",
                color="#1e293b",
            )

    ax.set_ylim(0, 118)
    ax.set_ylabel("得分 / 召回率 (%)", fontsize=11, fontweight="bold", color="#0f172a")
    ax.set_title(
        f"120 份多行业招投标基准集 · 4 组消融实验定量对比（{BENCH['total_ground_truth_risks']} 个注入缺陷标签）",
        fontsize=12.5,
        fontweight="bold",
        color="#0f172a",
        pad=14,
    )
    ax.set_xticks(x)
    ax.set_xticklabels(methods, fontsize=10, fontweight="bold", color="#1e293b")
    ax.yaxis.grid(True, linestyle="--", alpha=0.45, color="#94a3b8", zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#cbd5e1")
    ax.spines["bottom"].set_color("#cbd5e1")
    ax.legend(loc="upper left", frameon=True, facecolor="white", edgecolor="#e2e8f0", ncol=4, fontsize=9.2)

    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig3_ablation_benchmark.png", dpi=300, facecolor="white")
    plt.close(fig)


def build_fig4_categories_and_scalability() -> None:
    per_cat = BENCH["methods"]["bidaudit_dual_engine"]["per_category"]
    labels = [v["label"] for v in per_cat.values()]
    supports = [v["support"] for v in per_cat.values()]
    f1s = [v["f1"] for v in per_cat.values()]

    scale = BENCH["scalability"]
    pages = [s["label"] for s in scale]
    latencies = [s["avg_latency_ms"] for s in scale]
    throughputs = [s["throughput_kchars_per_sec"] / 1000.0 for s in scale]  # 百万字/秒 -> 直观显示千字/秒

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.6), dpi=300, gridspec_kw={"width_ratios": [1.15, 1.0]})

    # Left: 8-category support & F1
    y = np.arange(len(labels))
    bars = ax1.barh(y, supports, height=0.62, color="#0284c7", alpha=0.88, zorder=3)
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels, fontsize=9.5, color="#1e293b", fontweight="bold")
    ax1.invert_yaxis()
    ax1.set_xlabel("测试集注入样本数（个）", fontsize=10, fontweight="bold", color="#0f172a")
    ax1.set_title("8 类细分风险样本分布与双引擎检出率", fontsize=11.5, fontweight="bold", color="#0f172a", pad=10)
    ax1.set_xlim(0, max(supports) * 1.35)
    ax1.xaxis.grid(True, linestyle="--", alpha=0.4, color="#94a3b8", zorder=0)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    for bar, sup, f1 in zip(bars, supports, f1s):
        ax1.text(
            sup + 1.2,
            bar.get_y() + bar.get_height() / 2,
            f"n={sup} | F1={int(f1)}%",
            va="center",
            ha="left",
            fontsize=8.5,
            fontweight="bold",
            color="#047857",
        )

    # Right: Scalability latency & throughput
    x2 = np.arange(len(pages))
    l1 = ax2.plot(x2, latencies, marker="o", linewidth=2.6, markersize=7, color="#dc2626", label="平均耗时 (ms)", zorder=4)
    ax2.fill_between(x2, latencies, color="#fecaca", alpha=0.25, zorder=2)
    for xi, lat in zip(x2, latencies):
        ax2.text(
            xi,
            lat + 0.38,
            f"{lat:.2f} ms",
            ha="center",
            va="bottom",
            fontsize=8.6,
            fontweight="bold",
            color="#b91c1c",
            bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="none", alpha=0.88),
            zorder=5,
        )

    ax2.set_xticks(x2)
    ax2.set_xticklabels(pages, fontsize=8.8, color="#1e293b", fontweight="bold")
    ax2.set_ylabel("本地确定性引擎耗时 (ms)", fontsize=10, fontweight="bold", color="#b91c1c")
    ax2.set_ylim(0, max(latencies) * 1.32)
    ax2.yaxis.grid(True, linestyle="--", alpha=0.4, color="#94a3b8", zorder=0)
    ax2.set_title("长文档处理延迟与吞吐扩展性压测（10~200 页）", fontsize=11.5, fontweight="bold", color="#0f172a", pad=10)
    ax2.spines["top"].set_visible(False)

    ax2b = ax2.twinx()
    raw_tp = [s["throughput_kchars_per_sec"] for s in scale]
    l2 = ax2b.bar(x2, raw_tp, width=0.35, color="#0f766e", alpha=0.28, label="吞吐速度 (千字/秒)", zorder=1)
    ax2b.set_ylabel("吞吐速度 (千字/秒)", fontsize=10, fontweight="bold", color="#0f766e")
    ax2b.set_ylim(0, max(raw_tp) * 1.35)
    ax2b.spines["top"].set_visible(False)

    lines = l1 + [l2]
    ax2.legend(lines, ["平均耗时 (ms)", "吞吐速度 (千字/秒)"], loc="upper left", frameon=True, facecolor="white", edgecolor="#e2e8f0", fontsize=8.5)

    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig4_scalability_and_categories.png", dpi=300, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    build_fig1_architecture()
    build_fig2_pipeline_flow()
    build_fig3_ablation()
    build_fig4_categories_and_scalability()
    for p in sorted(FIG_DIR.glob("fig*.png")):
        print(f"OK: {p.name} ({p.stat().st_size:,} bytes)")
