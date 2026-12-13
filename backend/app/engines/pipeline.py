from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass

from ..cache import cache
from .arithmetic import FindingItem, extract_arithmetic_ledger, run_arithmetic_audit
from .llm_client import MaaSLLMClient
from .parser import DocumentChunk, split_into_sections
from .rule_engine import run_consistency_and_redline_audit


@dataclass(frozen=True)
class AuditResult:
    llm_mode_used: str
    total_chunks: int
    duration_ms: float
    findings: list[FindingItem]
    ledger: list[dict[str, str | float | bool]]
    health_score: int
    risk_grade: str
    summary: str


def _deduplicate_findings(items: list[FindingItem]) -> list[FindingItem]:
    seen: set[tuple[str, str, str]] = set()
    unique: list[FindingItem] = []
    for item in items:
        key = (item.engine, item.title, item.section)
        if key not in seen:
            seen.add(key)
            unique.append(item)
    severity_rank = {"high": 0, "medium": 1, "low": 2}
    unique.sort(key=lambda x: severity_rank.get(x.severity, 3))
    return unique


def compute_health_score(findings: list[FindingItem]) -> tuple[int, str]:
    high_cnt = sum(1 for f in findings if f.severity == "high")
    med_cnt = sum(1 for f in findings if f.severity == "medium")
    low_cnt = sum(1 for f in findings if f.severity == "low")
    score = max(8, 100 - high_cnt * 10 - med_cnt * 4 - low_cnt * 2)
    if high_cnt >= 2 or score < 55:
        grade = "阻断废标风险"
    elif high_cnt == 1 or med_cnt >= 2 or score < 85:
        grade = "建议澄清整改"
    else:
        grade = "合规审查通过"
    return score, grade


async def run_dual_engine_audit(
    task_id: str,
    text: str,
    llm_client: MaaSLLMClient | None = None,
) -> AuditResult:
    """Execute the dual-engine (MaaS semantic + deterministic rule/arithmetic) pipeline."""
    t0 = time.perf_counter()
    client = llm_client or MaaSLLMClient()

    def update_progress(stage: str, pct: int, message: str) -> None:
        cache.set_json(
            f"audit:progress:{task_id}",
            {
                "task_id": task_id,
                "stage": stage,
                "progress": pct,
                "message": message,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 1),
            },
            ttl_seconds=1800,
        )

    update_progress("parsing", 18, "正在按目录层级切分章节树并提取报价明细表...")
    chunks = split_into_sections(text)

    update_progress(
        "deterministic",
        45,
        f"已切分 {len(chunks)} 个章节，正在执行 Python Decimal 算术对账与跨章法定红线引擎...",
    )
    arithmetic_findings = run_arithmetic_audit(text)
    ledger = extract_arithmetic_ledger(text)
    consistency_findings = run_consistency_and_redline_audit(chunks, text)

    update_progress("semantic", 74, f"正在通过 {client.active_mode} 智能合批抽取隐含语义风险...")

    # Smart semantic batching: skip pure numeric pricing tables (already 100% verified by Decimal engine)
    # and coalesce small sections into 1 focused LLM call (cuts latency by ~4x on standard bids).
    semantic_batches: list[DocumentChunk] = []
    if client.active_mode == "offline_fallback":
        semantic_batches = chunks
    else:
        buf_titles: list[str] = []
        buf_parts: list[str] = []
        buf_len = 0
        for ch in chunks:
            non_table_lines = [ln for ln in ch.content.splitlines() if not ln.strip().startswith("|")]
            cleaned = "\n".join(non_table_lines).strip()
            if len(cleaned) < 25:
                continue
            if buf_parts and buf_len + len(cleaned) > 3600:
                semantic_batches.append(
                    DocumentChunk(index=len(semantic_batches), section=" / ".join(buf_titles), content="\n\n".join(buf_parts))
                )
                buf_titles, buf_parts, buf_len = [], [], 0
            buf_titles.append(ch.section)
            buf_parts.append(f"【{ch.section}】\n{cleaned}")
            buf_len += len(cleaned)
        if buf_parts:
            semantic_batches.append(
                DocumentChunk(index=len(semantic_batches), section=" / ".join(buf_titles), content="\n\n".join(buf_parts))
            )

    sem = asyncio.Semaphore(4)

    async def _bounded_analyze(chunk):
        async with sem:
            return await client.analyze_chunk(chunk)

    semantic_nested = await asyncio.gather(*[_bounded_analyze(c) for c in semantic_batches])
    semantic_findings = [item for sub in semantic_nested for item in sub]

    merged = _deduplicate_findings(arithmetic_findings + consistency_findings + semantic_findings)
    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    high_cnt = sum(1 for f in merged if f.severity == "high")
    med_cnt = sum(1 for f in merged if f.severity == "medium")
    score, grade = compute_health_score(merged)

    summary = (
        f"共切分 {len(chunks)} 个章节，双引擎耗时 {duration_ms} ms，合规健康分 {score}/100（{grade}），"
        f"检出 {len(merged)} 项风险（高危 {high_cnt} 项 / 中危 {med_cnt} 项），"
        f"其中算术核验 {len(arithmetic_findings)} 项、一致性与红线 {len(consistency_findings)} 项、语义抽取 {len(semantic_findings)} 项。"
    )
    update_progress("completed", 100, summary)

    return AuditResult(
        llm_mode_used=client.active_mode,
        total_chunks=len(chunks),
        duration_ms=duration_ms,
        findings=merged,
        ledger=ledger,
        health_score=score,
        risk_grade=grade,
        summary=summary,
    )
