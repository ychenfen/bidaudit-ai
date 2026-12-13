from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = ROOT / "docs" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)
EVAL = json.loads((ROOT / "eval" / "results" / "colab_llm_eval.json").read_text(encoding="utf-8"))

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


def main() -> None:
    m = EVAL["methods"]
    names = [
        "仅离线确定性引擎\n(无 LLM)",
        "纯 Qwen2.5-3B\n单次全文直出",
        "BidAudit AI +\nQwen2.5-3B 双引擎",
    ]
    keys = ["deterministic_offline_only", "pure_qwen25_3b_single_pass", "bidaudit_dual_plus_qwen25_3b"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 4.7), dpi=300, gridspec_kw={"width_ratios": [1.55, 0.85]})

    x = np.arange(len(names))
    w = 0.2
    series = [
        ("综合 F1 (%)", [m[k]["f1"] for k in keys], "#0284c7"),
        ("算术核验召回 (%)", [m[k]["per_class"]["arithmetic_error"]["recall"] for k in keys], "#f59e0b"),
        ("跨章一致性召回 (%)", [m[k]["per_class"]["consistency_error"]["recall"] for k in keys], "#dc2626"),
        ("未见隐晦语义召回 (%)", [m[k]["per_class"]["unseen_semantic_trap"]["recall"] for k in keys], "#059669"),
    ]

    for idx, (lbl, vals, col) in enumerate(series):
        off = (idx - 1.5) * w
        bars = ax1.bar(x + off, vals, w, label=lbl, color=col, edgecolor="white", linewidth=0.7, zorder=3)
        for b, v in zip(bars, vals):
            txt = f"{int(v)}%" if v in (0.0, 100.0) else f"{v:.1f}%"
            ax1.text(
                b.get_x() + b.get_width() / 2,
                v + 2.0,
                txt,
                ha="center",
                va="bottom",
                fontsize=7.8,
                fontweight="bold",
                color="#0f172a",
            )

    ax1.set_ylim(0, 122)
    ax1.set_xticks(x)
    ax1.set_xticklabels(names, fontsize=9.5, fontweight="bold", color="#1e293b")
    ax1.set_ylabel("得分 / 召回率 (%)", fontsize=10, fontweight="bold", color="#0f172a")
    ax1.set_title(
        f"单卡 GPU（T4）· 真实 {EVAL['model']} 24 份盲测集对比",
        fontsize=11.5,
        fontweight="bold",
        color="#0f172a",
        pad=10,
    )
    ax1.yaxis.grid(True, linestyle="--", alpha=0.45, color="#94a3b8", zorder=0)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(loc="upper left", ncol=2, frameon=True, facecolor="white", edgecolor="#e2e8f0", fontsize=8.3)

    # Right: LLM GPU Inference Latency Comparison (1.97s vs 0.27s = 7.3x faster!)
    lat_labels = ["纯 Qwen2.5-3B\n全文直出", "BidAudit 双引擎 +\nQwen2.5-3B 解耦"]
    lat_vals = [m["pure_qwen25_3b_single_pass"]["avg_latency_sec"], m["bidaudit_dual_plus_qwen25_3b"]["avg_latency_sec"]]
    speedup = lat_vals[0] / max(lat_vals[1], 1e-6)

    bars2 = ax2.bar([0, 1], lat_vals, width=0.52, color=["#94a3b8", "#059669"], edgecolor="white", zorder=3)
    for b, v in zip(bars2, lat_vals):
        ax2.text(
            b.get_x() + b.get_width() / 2,
            v + 0.08,
            f"{v:.2f} s/份",
            ha="center",
            va="bottom",
            fontsize=10,
            fontweight="bold",
            color="#0f172a",
        )
    ax2.annotate(
        f"推理提速 {speedup:.1f}×\n未见语义召回\n61.5% → 100%",
        xy=(1, lat_vals[1] + 0.25),
        xytext=(0.55, 1.32),
        ha="center",
        fontsize=9,
        fontweight="bold",
        color="#047857",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#ecfdf5", edgecolor="#34d399", linewidth=1.2),
        arrowprops=dict(arrowstyle="->", color="#059669", lw=1.6),
    )
    ax2.set_ylim(0, max(lat_vals) * 1.28)
    ax2.set_xticks([0, 1])
    ax2.set_xticklabels(lat_labels, fontsize=9.2, fontweight="bold", color="#1e293b")
    ax2.set_ylabel("单篇平均 GPU 推理耗时 (秒)", fontsize=10, fontweight="bold", color="#0f172a")
    ax2.set_title("GPU 端到端推理延迟对比", fontsize=11.5, fontweight="bold", color="#0f172a", pad=10)
    ax2.yaxis.grid(True, linestyle="--", alpha=0.45, color="#94a3b8", zorder=0)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    plt.tight_layout()
    out = FIG_DIR / "fig7_colab_qwen_gpu.png"
    fig.savefig(out, dpi=300, facecolor="white")
    plt.close(fig)
    print(f"OK: {out.name} ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
