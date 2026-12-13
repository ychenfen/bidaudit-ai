from __future__ import annotations

import datetime as dt
import io
from typing import Sequence

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor


def _set_cell_bg(cell, hex_color: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def _style_run(run, size: float, bold: bool = False, color=(15, 23, 42)) -> None:
    run.font.size = Pt(size)
    run.bold = bold
    run.font.color.rgb = RGBColor(*color)
    run.font.name = "Microsoft YaHei"
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")


def build_audit_report_docx(
    *,
    task_id: str,
    filename: str,
    llm_mode_used: str,
    duration_ms: float,
    summary: str,
    findings: Sequence[dict],
) -> bytes:
    """Generate a structured, ready-to-deliver Word risk audit report (.docx) in memory."""
    doc = Document()

    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _style_run(title_p.add_run("BidAudit AI · 招投标与合同双引擎合规审查报告"), 18, bold=True, color=(15, 61, 110))

    meta_p = doc.add_paragraph()
    meta_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    now_str = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    _style_run(
        meta_p.add_run(f"任务编号：{task_id}  ｜  待审文档：{filename}  ｜  生成时间：{now_str}"),
        9.5,
        color=(100, 116, 139),
    )

    h1 = doc.add_paragraph()
    _style_run(h1.add_run("一、审查总览与风险统计"), 13, bold=True, color=(3, 105, 161))

    high_cnt = sum(1 for f in findings if f.get("severity") == "high")
    med_cnt = sum(1 for f in findings if f.get("severity") == "medium")
    sum_p = doc.add_paragraph()
    _style_run(
        sum_p.add_run(
            f"审查引擎模式：{llm_mode_used}；双引擎耗时：{duration_ms:.2f} ms；"
            f"累计检出风险 {len(findings)} 项（高危废标红线 {high_cnt} 项 / 中危提示 {med_cnt} 项）。\n{summary}"
        ),
        10,
    )

    h2 = doc.add_paragraph()
    _style_run(h2.add_run("二、逐条风险证据链与整改清单"), 13, bold=True, color=(3, 105, 161))

    table = doc.add_table(rows=1, cols=5)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    headers = ["等级", "来源引擎", "风险类别与标题", "定位与核验证据", "合规处置建议"]
    for idx, text in enumerate(headers):
        cell = table.rows[0].cells[idx]
        _set_cell_bg(cell, "0F172A")
        p = cell.paragraphs[0]
        _style_run(p.add_run(text), 9.5, bold=True, color=(255, 255, 255))

    engine_map = {"arithmetic": "算术核验", "consistency": "跨章一致性", "semantic": "语义抽取"}
    for item in findings:
        row = table.add_row().cells
        sev = item.get("severity", "medium")
        is_high = sev == "high"
        _set_cell_bg(row[0], "FEE2E2" if is_high else "FEF3C7")
        _style_run(
            row[0].paragraphs[0].add_run("高危废标" if is_high else "中危提示"),
            9,
            bold=True,
            color=(185, 28, 28) if is_high else (180, 83, 9),
        )
        _style_run(row[1].paragraphs[0].add_run(engine_map.get(item.get("engine", ""), item.get("engine", ""))), 9, bold=True)
        _style_run(row[2].paragraphs[0].add_run(f"[{item.get('category', '')}] {item.get('title', '')}"), 9, bold=True)
        _style_run(row[3].paragraphs[0].add_run(f"章节：{item.get('section', '')}\n{item.get('evidence', '')}"), 8.8)
        _style_run(row[4].paragraphs[0].add_run(str(item.get("suggestion", ""))), 8.8, color=(6, 95, 70))

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
