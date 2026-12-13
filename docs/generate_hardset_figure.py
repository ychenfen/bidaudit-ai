"""图 8：独立难度测试集（60 份 / 3 种版式 / 含硬负例）如实评测结果。数据来自 eval/results/hardset_summary.json。"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = ROOT / "docs" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)
S = json.loads((ROOT / "eval" / "results" / "hardset_summary.json").read_text(encoding="utf-8"))

for fp in [
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
]:
    if Path(fp).exists():
        font_manager.fontManager.addfont(fp)
        plt.rcParams["font.sans-serif"] = [font_manager.FontProperties(fname=fp).get_name(), "Noto Sans CJK SC"]
        break
plt.rcParams["axes.unicode_minus"] = False

INK, MUTED = "#1e293b", "#64748b"
C_P, C_R, C_F = "#2563eb", "#0d9488", "#f59e0b"


def main() -> None:
    m = S["methods"]
    keys = ["baseline_keyword", "baseline_semantic_only", "ablation_semantic_plus_arith",
            "bidaudit_dual_engine_offline", "bidaudit_dual_engine_live_maas"]
    names = ["Baseline 1\n纯字面关键词", "Baseline 2\n单引擎语义(离线)", "Ablation A\n语义+算术",
             "BidAudit AI\n双引擎(离线)", "BidAudit AI\n华为云线上版\n(盘古2.1 Pro实调)"]
    keys = [k for k in keys if k in m]
    names = names[: len(keys)]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.8), dpi=300, gridspec_kw={"width_ratios": [1.7, 1.0]})
    x = np.arange(len(keys))
    w = 0.26
    for j, (field, col, lab) in enumerate([("precision", C_P, "精确率 P (%)"), ("recall", C_R, "召回率 R (%)"), ("f1", C_F, "F1 (%)")]):
        # 一条都没检出时精确率无定义（脚本按 100 记），图上画 0 并标「无检出」，避免误导
        empty = [m[k]["tp"] + m[k]["fp"] == 0 for k in keys]
        vals = [0.0 if (field == "precision" and e) else m[k][field] for k, e in zip(keys, empty)]
        bars = ax1.bar(x + (j - 1) * w, vals, w, color=col, label=lab)
        for b, v, e in zip(bars, vals, empty):
            txt = "无检出" if (field == "precision" and e) else (f"{v:.1f}" if v else "0")
            ax1.text(b.get_x() + b.get_width() / 2, v + 1.2, txt, ha="center", va="bottom", fontsize=7.2, color=INK)
    ax1.set_xticks(x)
    ax1.set_xticklabels(names, fontsize=8.6, color=INK)
    ax1.set_ylim(0, 112)
    ax1.set_ylabel("%", color=MUTED)
    ax1.legend(fontsize=8, loc="upper left", frameon=False, ncol=3)
    ax1.set_title(f"独立难度测试集 {S['dataset_size']} 份（3 种版式 · 含硬负例 · {S['total_ground_truth_risks']} 个标签）",
                  fontsize=10.5, color=INK, fontweight="bold")
    ax1.spines[["top", "right"]].set_visible(False)

    tpl_names = ["A 招标文件式\n(Markdown表格)", "B 磋商文件式\n(条款叙述)", "C 合同式\n(¥千分位表格)"]
    tx = np.arange(3)
    show = [("bidaudit_dual_engine_offline", "#0f766e", "双引擎(离线)"), ("bidaudit_dual_engine_live_maas", "#7c3aed", "华为云线上版(盘古)")]
    show = [s for s in show if s[0] in m]
    bw = 0.36
    for j, (k, col, lab) in enumerate(show):
        vals = [m[k]["by_template"][t] for t in ("A", "B", "C")]
        bars = ax2.bar(tx + (j - (len(show) - 1) / 2) * bw, vals, bw, color=col, label=lab)
        for b, v in zip(bars, vals):
            ax2.text(b.get_x() + b.get_width() / 2, v + 1.2, f"{v:.1f}", ha="center", va="bottom", fontsize=7.6, color=INK)
    ax2.set_xticks(tx)
    ax2.set_xticklabels(tpl_names, fontsize=8.6, color=INK)
    ax2.set_ylim(0, 112)
    ax2.set_title("分版式 F1：叙述式报价是当前短板", fontsize=10.5, color=INK, fontweight="bold")
    ax2.legend(fontsize=8, loc="upper right", frameon=False)
    ax2.spines[["top", "right"]].set_visible(False)

    fig.tight_layout()
    out = FIG_DIR / "fig8_hardset_honest_eval.png"
    fig.savefig(out, facecolor="white")
    print("saved", out)


if __name__ == "__main__":
    main()
