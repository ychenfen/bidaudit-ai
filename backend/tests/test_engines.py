from __future__ import annotations

import asyncio
from decimal import Decimal
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.engines.arithmetic import parse_chinese_rmb, run_arithmetic_audit
from app.engines.exporter import build_audit_report_docx
from app.engines.parser import split_into_sections
from app.engines.pipeline import run_dual_engine_audit
from app.engines.rule_engine import run_consistency_and_redline_audit


def test_parse_chinese_rmb() -> None:
    assert parse_chinese_rmb("人民币壹佰贰拾万元整") == Decimal("1200000.00")
    assert parse_chinese_rmb("叁拾伍万肆仟贰佰元伍角") == Decimal("354200.50")


def test_arithmetic_engine_catches_line_and_cn_mismatch() -> None:
    doc = """
# 报价表
投标总价：1250000.00元
人民币大写：人民币壹佰贰拾万元整
| 服务器 | 2台 | 450000.00 | 900000.00 |
| 交换机 | 4台 | 50000.00 | 220000.00 |
报价合计：1250000.00元
"""
    findings = run_arithmetic_audit(doc)
    titles = [f.title for f in findings]
    assert any("交换机" in t for t in titles)
    assert any("累加" in t for t in titles)
    assert any("大写" in t for t in titles)


def test_consistency_engine_catches_conflicts_and_payment() -> None:
    doc = """
# 第一章 须知
最高限价：1000000.00元
投标保证金：35000元
工期：90日历天
投标总价：1050000.00元

# 第二章 技术要求
交货期：60日历天
付款方式：首付款30%，到货款40%，验收款20%。
"""
    chunks = split_into_sections(doc)
    findings = run_consistency_and_redline_audit(chunks, doc)
    categories = {f.category for f in findings}
    assert "前后条款冲突" in categories
    assert "废标红线触发" in categories
    assert "保证金超法定上限" in categories
    assert "付款比例异常" in categories


def test_dual_engine_pipeline_end_to_end() -> None:
    doc = """
# 第一章
工期：90日历天
# 第二章
工期：45日历天
验收标准：以甲方主观满意为准，乙方须无限期免费配合整改。
"""
    result = asyncio.run(run_dual_engine_audit("test-001", doc))
    assert result.total_chunks == 2
    assert len(result.findings) >= 2
    assert result.duration_ms >= 0


def test_export_audit_report_docx() -> None:
    raw = build_audit_report_docx(
        task_id="exp-001",
        filename="sample.docx",
        llm_mode_used="offline_fallback",
        duration_ms=0.9,
        summary="检出1项高危",
        findings=[
            {
                "engine": "arithmetic",
                "category": "算术核验异常",
                "severity": "high",
                "section": "报价表",
                "title": "合价偏差",
                "evidence": "4×50000≠220000",
                "suggestion": "修正为200000",
            }
        ],
    )
    assert raw[:2] == b"PK" and len(raw) > 5000


def test_deposit_boundary_at_and_over_cap() -> None:
    # 最高限价 1200000.00 元，2% 法定上限恰为 24000 元
    at_cap_doc = """
# 第一章 须知
最高限价：1200000.00元
投标保证金：24000元
"""
    chunks = split_into_sections(at_cap_doc)
    findings = run_consistency_and_redline_audit(chunks, at_cap_doc)
    categories = {f.category for f in findings}
    assert "保证金超法定上限" not in categories

    over_cap_doc = """
# 第一章 须知
最高限价：1200000.00元
投标保证金：24002元
"""
    chunks = split_into_sections(over_cap_doc)
    findings = run_consistency_and_redline_audit(chunks, over_cap_doc)
    categories = {f.category for f in findings}
    assert "保证金超法定上限" in categories
