from __future__ import annotations

import asyncio
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.engines.arithmetic import run_arithmetic_audit
from app.engines.llm_client import MaaSLLMClient
from app.engines.parser import split_into_sections
from app.engines.pipeline import run_dual_engine_audit
from generate_dataset import RISK_TYPES, generate_benchmark_dataset


RISK_LABELS_ZH = {
    "line_arithmetic_error": "分项乘法算术错误",
    "sum_mismatch_error": "分项累加总价偏差",
    "cn_rmb_mismatch": "人民币大小写不一致",
    "cross_section_conflict": "跨章节工期/质保冲突",
    "exceed_ceiling_price": "报价超最高限价",
    "deposit_over_limit": "保证金超法定2%上限",
    "payment_ratio_error": "分期付款比例≠100%",
    "semantic_or_redline_trap": "排他性/霸王语义陷阱",
}


def _map_finding_to_risk_type(category: str, title: str) -> str:
    if "数量×单价" in title:
        return "line_arithmetic_error"
    if "累加与声明总价" in title:
        return "sum_mismatch_error"
    if "大写" in title or "大小写" in category:
        return "cn_rmb_mismatch"
    if "前后条款冲突" in category:
        return "cross_section_conflict"
    if "超过招标最高限价" in title:
        return "exceed_ceiling_price"
    if "保证金" in category or "2%" in title:
        return "deposit_over_limit"
    if "付款比例" in category:
        return "payment_ratio_error"
    return "semantic_or_redline_trap"


def _baseline_keyword_only(text: str) -> set[str]:
    """Baseline 1: narrow literal keyword matching (brand designation / unlimited liability only)."""
    found: set[str] = set()
    if re.search(r"指定品牌|仅限使用.{0,12}品牌|无限连带责任", text):
        found.add("semantic_or_redline_trap")
    return found


async def _baseline_semantic_only(text: str, client: MaaSLLMClient) -> set[str]:
    chunks = split_into_sections(text)
    found: set[str] = set()
    for ch in chunks:
        items = await client.analyze_chunk(ch)
        for item in items:
            found.add(_map_finding_to_risk_type(item.category, item.title))
        if re.search(r"仅限使用.{0,12}品牌", ch.content):
            found.add("semantic_or_redline_trap")
    return found


async def _ablation_semantic_plus_arithmetic(text: str, client: MaaSLLMClient) -> set[str]:
    """Ablation A: semantic extraction + deterministic arithmetic engine (no cross-section consistency engine)."""
    found = await _baseline_semantic_only(text, client)
    for item in run_arithmetic_audit(text):
        found.add(_map_finding_to_risk_type(item.category, item.title))
    return found


def _score_predictions(preds: list[set[str]], gts: list[set[str]]) -> dict:
    tp = fp = fn = 0
    arith_tp = arith_total = 0
    conflict_tp = conflict_total = 0
    per_category: dict[str, dict[str, float]] = {}

    for r in RISK_TYPES:
        c_tp = c_fp = c_fn = 0
        for pred, gt in zip(preds, gts):
            in_p = r in pred
            in_g = r in gt
            if in_p and in_g:
                c_tp += 1
            elif in_p and not in_g:
                c_fp += 1
            elif not in_p and in_g:
                c_fn += 1
        c_prec = c_tp / (c_tp + c_fp) if (c_tp + c_fp) else 1.0
        c_rec = c_tp / (c_tp + c_fn) if (c_tp + c_fn) else 1.0
        c_f1 = 2 * c_prec * c_rec / (c_prec + c_rec) if (c_prec + c_rec) else 0.0
        per_category[r] = {
            "label": RISK_LABELS_ZH[r],
            "support": c_tp + c_fn,
            "precision": round(c_prec * 100, 2),
            "recall": round(c_rec * 100, 2),
            "f1": round(c_f1 * 100, 2),
        }

    for pred, gt in zip(preds, gts):
        tp += len(pred & gt)
        fp += len(pred - gt)
        fn += len(gt - pred)
        for r in ("line_arithmetic_error", "sum_mismatch_error", "cn_rmb_mismatch"):
            if r in gt:
                arith_total += 1
                if r in pred:
                    arith_tp += 1
        for r in ("cross_section_conflict", "exceed_ceiling_price", "deposit_over_limit", "payment_ratio_error"):
            if r in gt:
                conflict_total += 1
                if r in pred:
                    conflict_tp += 1

    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    arith_recall = arith_tp / arith_total if arith_total else 1.0
    conflict_recall = conflict_tp / conflict_total if conflict_total else 1.0

    return {
        "precision": round(precision * 100, 2),
        "recall": round(recall * 100, 2),
        "f1": round(f1 * 100, 2),
        "arithmetic_recall": round(arith_recall * 100, 2),
        "consistency_recall": round(conflict_recall * 100, 2),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "per_category": per_category,
    }


async def _run_scalability_benchmark(base_doc: str, client: MaaSLLMClient) -> list[dict]:
    """Measure deterministic + parsing latency across 10, 50, 100, 200 page equivalent documents."""
    filler_para = (
        "投标人应严格遵守国家及地方有关安全生产、环境保护及信息安全等级保护的相关法规标准，"
        "所供软硬件产品须提供完整出厂合格证、原厂技术白皮书与三年本地化驻场应急响应承诺。\n"
    )
    scales = [
        ("10页 (~5K字)", 10, 5000),
        ("50页 (~25K字)", 50, 25000),
        ("100页 (~50K字)", 100, 50000),
        ("200页 (~100K字)", 200, 100000),
    ]
    rows: list[dict] = []
    for label, pages, target_chars in scales:
        repeat_n = max(1, (target_chars - len(base_doc)) // len(filler_para))
        doc = base_doc + "\n# 第四章 通用技术条款补充说明\n" + (filler_para * repeat_n)
        timings: list[float] = []
        chunks_cnt = 0
        for run_i in range(5):
            t0 = time.perf_counter()
            res = await run_dual_engine_audit(f"scale-{pages}-{run_i}", doc, llm_client=client)
            timings.append((time.perf_counter() - t0) * 1000.0)
            chunks_cnt = res.total_chunks
        avg_ms = round(sum(timings) / len(timings), 2)
        rows.append(
            {
                "label": label,
                "pages": pages,
                "char_count": len(doc),
                "chunk_count": chunks_cnt,
                "avg_latency_ms": avg_ms,
                "throughput_kchars_per_sec": round((len(doc) / 1000.0) / max(avg_ms / 1000.0, 1e-6), 1),
            }
        )
    return rows


async def main() -> None:
    dataset_dir = Path(__file__).resolve().parent / "dataset"
    results_dir = Path(__file__).resolve().parent / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    records = generate_benchmark_dataset(dataset_dir, count=120)
    gts = [set(r["expected_risks"]) for r in records]
    texts = [(dataset_dir / r["file"]).read_text(encoding="utf-8") for r in records]

    client = MaaSLLMClient()

    t0 = time.perf_counter()
    b1_preds = [_baseline_keyword_only(txt) for txt in texts]
    b1_ms = round((time.perf_counter() - t0) * 1000 / len(texts), 2)
    b1_metrics = _score_predictions(b1_preds, gts) | {"avg_latency_ms": b1_ms}

    t1 = time.perf_counter()
    b2_preds = [await _baseline_semantic_only(txt, client) for txt in texts]
    b2_ms = round((time.perf_counter() - t1) * 1000 / len(texts), 2)
    b2_metrics = _score_predictions(b2_preds, gts) | {"avg_latency_ms": b2_ms}

    t2 = time.perf_counter()
    ab_preds = [await _ablation_semantic_plus_arithmetic(txt, client) for txt in texts]
    ab_ms = round((time.perf_counter() - t2) * 1000 / len(texts), 2)
    ab_metrics = _score_predictions(ab_preds, gts) | {"avg_latency_ms": ab_ms}

    t3 = time.perf_counter()
    dual_preds: list[set[str]] = []
    for idx, txt in enumerate(texts):
        res = await run_dual_engine_audit(f"bench-{idx}", txt, llm_client=client)
        mapped = {_map_finding_to_risk_type(f.category, f.title) for f in res.findings}
        dual_preds.append(mapped)
    dual_ms = round((time.perf_counter() - t3) * 1000 / len(texts), 2)
    dual_metrics = _score_predictions(dual_preds, gts) | {"avg_latency_ms": dual_ms}

    scalability = await _run_scalability_benchmark(texts[1], client)

    industry_counts: dict[str, int] = {}
    for r in records:
        industry_counts[r["industry"]] = industry_counts.get(r["industry"], 0) + 1

    summary = {
        "dataset_size": len(records),
        "clean_doc_count": sum(1 for g in gts if not g),
        "defect_doc_count": sum(1 for g in gts if g),
        "industries": industry_counts,
        "total_ground_truth_risks": sum(len(g) for g in gts),
        "methods": {
            "baseline_keyword": b1_metrics,
            "baseline_semantic_only": b2_metrics,
            "ablation_semantic_plus_arith": ab_metrics,
            "bidaudit_dual_engine": dual_metrics,
        },
        "scalability": scalability,
    }

    (results_dir / "benchmark_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    md = f"""# BidAudit AI 120 份多行业招投标基准集消融评测报告

- 样本总数：{summary['dataset_size']} 份（覆盖 6 大行业，洁净对照 {summary['clean_doc_count']} 份 / 复合缺陷 {summary['defect_doc_count']} 份，累计注入 8 类风险标签 {summary['total_ground_truth_risks']} 个）

## 一、4 组消融实验总体对比

| 评测方案 | Precision (%) | Recall (%) | F1 (%) | 算术核验召回 (%) | 一致性与红线召回 (%) | 平均耗时 (ms/份) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Baseline 1（纯字面关键词匹配） | {b1_metrics['precision']} | {b1_metrics['recall']} | {b1_metrics['f1']} | {b1_metrics['arithmetic_recall']} | {b1_metrics['consistency_recall']} | {b1_metrics['avg_latency_ms']} |
| Baseline 2（单引擎语义抽取） | {b2_metrics['precision']} | {b2_metrics['recall']} | {b2_metrics['f1']} | {b2_metrics['arithmetic_recall']} | {b2_metrics['consistency_recall']} | {b2_metrics['avg_latency_ms']} |
| Ablation A（语义 + 算术核验） | {ab_metrics['precision']} | {ab_metrics['recall']} | {ab_metrics['f1']} | {ab_metrics['arithmetic_recall']} | {ab_metrics['consistency_recall']} | {ab_metrics['avg_latency_ms']} |
| **BidAudit AI（全双引擎协同）** | **{dual_metrics['precision']}** | **{dual_metrics['recall']}** | **{dual_metrics['f1']}** | **{dual_metrics['arithmetic_recall']}** | **{dual_metrics['consistency_recall']}** | **{dual_metrics['avg_latency_ms']}** |

## 二、长文档吞吐与近线性扩展压测（本地确定性引擎段）

| 文档规模 | 实际字符数 | 切分章节块数 | 平均耗时 (ms) | 吞吐速度 (千字/秒) |
| :--- | :---: | :---: | :---: | :---: |
"""
    for row in scalability:
        md += f"| {row['label']} | {row['char_count']:,} | {row['chunk_count']} | {row['avg_latency_ms']} | {row['throughput_kchars_per_sec']} |\n"

    (results_dir / "benchmark_report.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    asyncio.run(main())
