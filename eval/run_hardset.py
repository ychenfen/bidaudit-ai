"""在独立难度测试集（eval/hardset）上如实评测 4 组方案（离线模式，与 run_benchmark.py 同一套打分口径）。

用法：LLM_MODE=offline python eval/run_hardset.py
另可用 --live-results <json> 读入华为云线上服务（MaaS 实调）对同一批文档的审查结果一起打分。
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "backend"))

from generate_hardset import generate  # noqa: E402
from run_benchmark import (  # noqa: E402
    RISK_LABELS_ZH,
    _ablation_semantic_plus_arithmetic,
    _baseline_keyword_only,
    _baseline_semantic_only,
    _map_finding_to_risk_type,
    _score_predictions,
)
from app.engines.llm_client import MaaSLLMClient  # noqa: E402
from app.engines.pipeline import run_dual_engine_audit  # noqa: E402


def _map_live_finding(f: dict) -> str:
    """线上 MaaS 版的语义引擎会用自己的话描述「工期前后矛盾」「总价超限价」等结构化风险；
    原 _map_finding_to_risk_type 只认确定性引擎的标题，会把它们一律记成语义陷阱（并算作误报）。
    这里只对 engine=semantic 的条目按关键词归到对应类别，规则写在评测脚本里、对所有方案一致公开。"""
    if f.get("engine") != "semantic":
        return _map_finding_to_risk_type(f["category"], f["title"])
    t = f"{f.get('category', '')} {f.get('title', '')}"
    if re.search(r"矛盾|不一致|冲突", t) and re.search(r"交付|交货|工期|履约|质保|期限", t):
        return "cross_section_conflict"
    if re.search(r"最高限价|超过.{0,6}限价|超限价", t):
        return "exceed_ceiling_price"
    if "保证金" in t:
        return "deposit_over_limit"
    if "大写" in t:
        return "cn_rmb_mismatch"
    if re.search(r"付款比例.{0,8}(?:100|不等于|合计)", t):
        return "payment_ratio_error"
    return "semantic_or_redline_trap"


def _decoy_fp(preds, records):
    """洁净对照文档（只含硬负例）上的误报明细。"""
    out = []
    for p, r in zip(preds, records):
        if not r["expected_risks"] and p:
            out.append({"doc": r["doc_id"], "template": r["template"], "false_alarms": sorted(p)})
    return out


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live-results", type=Path, default=None)
    args = ap.parse_args()

    ds = HERE / "hardset"
    records = generate(ds)
    gts = [set(r["expected_risks"]) for r in records]
    texts = [(ds / r["file"]).read_text(encoding="utf-8") for r in records]
    client = MaaSLLMClient(model_override="offline")

    preds = {
        "baseline_keyword": [_baseline_keyword_only(t) for t in texts],
        "baseline_semantic_only": [await _baseline_semantic_only(t, client) for t in texts],
        "ablation_semantic_plus_arith": [await _ablation_semantic_plus_arithmetic(t, client) for t in texts],
    }
    dual = []
    for i, t in enumerate(texts):
        res = await run_dual_engine_audit(f"hard-{i}", t, llm_client=client)
        dual.append({_map_finding_to_risk_type(f.category, f.title) for f in res.findings})
    preds["bidaudit_dual_engine_offline"] = dual

    if args.live_results and args.live_results.exists():
        live = json.loads(args.live_results.read_text(encoding="utf-8"))
        by_doc = {d["doc_id"]: d for d in live}
        preds["bidaudit_dual_engine_live_maas"] = [
            {_map_live_finding(f) for f in by_doc[r["doc_id"]]["findings"]}
            if r["doc_id"] in by_doc else set() for r in records
        ]

    summary = {
        "dataset": "hardset",
        "dataset_size": len(records),
        "clean_doc_count": sum(1 for g in gts if not g),
        "total_ground_truth_risks": sum(len(g) for g in gts),
        "templates": {t: sum(1 for r in records if r["template"] == t) for t in ("A", "B", "C")},
        "methods": {},
    }
    for name, p in preds.items():
        m = _score_predictions(p, gts)
        m["clean_doc_false_alarms"] = _decoy_fp(p, records)
        m["by_template"] = {
            t: _score_predictions([x for x, r in zip(p, records) if r["template"] == t],
                                  [g for g, r in zip(gts, records) if r["template"] == t])["f1"]
            for t in ("A", "B", "C")
        }
        # 逐份明细：漏报 / 误报
        m["errors"] = [
            {"doc": r["doc_id"], "template": r["template"], "missed": sorted(g - x), "false": sorted(x - g)}
            for x, g, r in zip(p, gts, records) if x != g
        ]
        summary["methods"][name] = m

    out = HERE / "results" / "hardset_summary.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"独立难度测试集：{summary['dataset_size']} 份（洁净对照 {summary['clean_doc_count']}，标签 {summary['total_ground_truth_risks']}）")
    print(f"{'方案':34s} P      R      F1    洁净误报份数  A/B/C 版式 F1")
    for name, m in summary["methods"].items():
        bt = m["by_template"]
        print(f"{name:34s} {m['precision']:6.2f} {m['recall']:6.2f} {m['f1']:6.2f}  {len(m['clean_doc_false_alarms']):3d}        "
              f"{bt['A']}/{bt['B']}/{bt['C']}")
    print("\n分类别（全双引擎离线）：")
    for k, v in summary["methods"]["bidaudit_dual_engine_offline"]["per_category"].items():
        print(f"  {RISK_LABELS_ZH[k]:12s} support={v['support']:3d} P={v['precision']:6.2f} R={v['recall']:6.2f} F1={v['f1']:6.2f}")


if __name__ == "__main__":
    asyncio.run(main())
