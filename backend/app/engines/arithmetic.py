from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


@dataclass(frozen=True)
class FindingItem:
    engine: str
    category: str
    severity: str
    section: str
    title: str
    evidence: str
    suggestion: str


_CN_DIGITS = {
    "零": 0, "壹": 1, "贰": 2, "叁": 3, "肆": 4,
    "伍": 5, "陆": 6, "柒": 7, "捌": 8, "玖": 9,
}
_CN_UNITS = {"拾": 10, "佰": 100, "仟": 1000}
_CN_BIG_UNITS = {"万": 10_000, "亿": 100_000_000}


def parse_chinese_rmb(cn_text: str) -> Decimal | None:
    """Convert formal Chinese RMB uppercase text (e.g. 壹佰贰拾万伍仟元整) to Decimal."""
    cleaned = re.sub(r"[人民币\s整正]", "", cn_text)
    if not cleaned or "元" not in cleaned and "圆" not in cleaned:
        return None
    cleaned = cleaned.replace("圆", "元")
    integer_part, _, frac_part = cleaned.partition("元")

    total = Decimal("0")
    section = 0
    num = 0
    for ch in integer_part:
        if ch in _CN_DIGITS:
            num = _CN_DIGITS[ch]
        elif ch in _CN_UNITS:
            section += (num if num else 1) * _CN_UNITS[ch]
            num = 0
        elif ch in _CN_BIG_UNITS:
            section += num
            total += Decimal(section) * Decimal(_CN_BIG_UNITS[ch])
            section = 0
            num = 0
        else:
            return None
    total += Decimal(section + num)

    if frac_part:
        jiao_match = re.search(r"([零壹贰叁肆伍陆柒捌玖])角", frac_part)
        fen_match = re.search(r"([零壹贰叁肆伍陆柒捌玖])分", frac_part)
        if jiao_match:
            total += Decimal(_CN_DIGITS[jiao_match.group(1)]) * Decimal("0.1")
        if fen_match:
            total += Decimal(_CN_DIGITS[fen_match.group(1)]) * Decimal("0.01")
    return total.quantize(Decimal("0.01"))


def _to_decimal(raw: str) -> Decimal | None:
    cleaned = raw.replace(",", "").replace("，", "").strip()
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


_TABLE_ROW_RE = re.compile(
    r"^\|\s*(?P<name>[^|\n]+?)\s*\|\s*(?P<qty>\d+(?:\.\d+)?)\s*(?:台|套|个|项|批|件|米|m2|㎡)?\s*\|\s*[¥￥]?(?P<unit>[\d,]+(?:\.\d+)?)\s*\|\s*[¥￥]?(?P<total>[\d,]+(?:\.\d+)?)\s*\|"
)
_DECLARED_TOTAL_RE = re.compile(
    r"(?:报价合计|投标总价|含税总价|总金额|合同总价)[：:\s]*[¥￥]?\s*([\d,]+(?:\.\d+)?)\s*元?"
)
_CN_RMB_RE = re.compile(
    r"(?:大写|人民币大写)[：:\s]*(?:人民币)?([零壹贰叁肆伍陆柒捌玖拾佰仟万亿圆元角分整正]+)"
)
_TAX_LINE_RE = re.compile(
    r"不含税(?:金额|总价)[：:\s]*[¥￥]?([\d,]+(?:\.\d+)?).*?税率[：:\s]*(\d+(?:\.\d+)?)%.*?含税(?:金额|总价)[：:\s]*[¥￥]?([\d,]+(?:\.\d+)?)"
)


def run_arithmetic_audit(text: str) -> list[FindingItem]:
    """Deterministic arithmetic and currency consistency verification engine."""
    findings: list[FindingItem] = []
    line_totals: list[Decimal] = []

    for line in text.splitlines():
        m = _TABLE_ROW_RE.match(line.strip())
        if not m:
            continue
        name = m.group("name").strip()
        qty = _to_decimal(m.group("qty"))
        unit = _to_decimal(m.group("unit"))
        total = _to_decimal(m.group("total"))
        if qty is None or unit is None or total is None:
            continue
        expected = (qty * unit).quantize(Decimal("0.01"))
        line_totals.append(total)
        if abs(expected - total) > Decimal("0.05"):
            findings.append(
                FindingItem(
                    engine="arithmetic",
                    category="算术核验异常",
                    severity="high",
                    section="报价明细表",
                    title=f"分项「{name}」数量×单价与合价不一致",
                    evidence=f"数量 {qty} × 单价 {unit} = {expected}，但表中填写合价为 {total}（差额 {total - expected}）。",
                    suggestion=f"核对「{name}」分项合价，建议修正为 {expected} 元，否则评标委员会将按算术错误修正或作废标处理。",
                )
            )

    declared_matches = [_to_decimal(m.group(1)) for m in _DECLARED_TOTAL_RE.finditer(text)]
    declared_totals = [d for d in declared_matches if d is not None]

    if line_totals and declared_totals:
        summed = sum(line_totals, Decimal("0.00"))
        declared = declared_totals[0]
        if abs(summed - declared) > Decimal("0.10"):
            findings.append(
                FindingItem(
                    engine="arithmetic",
                    category="算术核验异常",
                    severity="high",
                    section="报价汇总表",
                    title="分项合价累加与声明总价不一致",
                    evidence=f"各分项合价累加为 {summed} 元，但文档声明总价为 {declared} 元（差额 {declared - summed} 元）。",
                    suggestion=f"重新核对分项汇总公式，确保分项之和等于声明总价 {summed} 元。",
                )
            )

    if len(declared_totals) >= 2:
        base = declared_totals[0]
        for other in declared_totals[1:]:
            if abs(base - other) > Decimal("0.10"):
                findings.append(
                    FindingItem(
                        engine="arithmetic",
                        category="金额一致性冲突",
                        severity="high",
                        section="全文报价引用",
                        title="不同章节声明的投标总价不一致",
                        evidence=f"前文声明总价为 {base} 元，后文出现另一总价 {other} 元。",
                        suggestion="统一开标一览表、报价函与分项汇总表中的总价金额。",
                    )
                )
                break

    for m in _CN_RMB_RE.finditer(text):
        cn_str = m.group(1)
        parsed_cn = parse_chinese_rmb(cn_str)
        if parsed_cn is not None and declared_totals:
            ref = declared_totals[0]
            if abs(parsed_cn - ref) > Decimal("0.10"):
                findings.append(
                    FindingItem(
                        engine="arithmetic",
                        category="大小写金额不一致",
                        severity="high",
                        section="报价函/大写金额",
                        title="人民币大写金额与小写数字金额不一致",
                        evidence=f"大写「{cn_str}」解析为 {parsed_cn} 元，与小写总价 {ref} 元不符。",
                        suggestion="依据《招投标法实施条例》，大小写不一致通常以大写为准或引发废标风险，请立即修正。",
                    )
                )

    for m in _TAX_LINE_RE.finditer(text):
        net = _to_decimal(m.group(1))
        rate = _to_decimal(m.group(2))
        gross = _to_decimal(m.group(3))
        if net is not None and rate is not None and gross is not None:
            expected_gross = (net * (Decimal("1") + rate / Decimal("100"))).quantize(Decimal("0.01"))
            if abs(expected_gross - gross) > Decimal("1.00"):
                findings.append(
                    FindingItem(
                        engine="arithmetic",
                        category="税率计算异常",
                        severity="medium",
                        section="税务与报价条款",
                        title="不含税金额按声明税率换算与含税金额不符",
                        evidence=f"不含税 {net} × (1 + {rate}%) = {expected_gross}，文档填写含税金额为 {gross}。",
                        suggestion="核实增值税税率与价税分离计算口径。",
                    )
                )

    return findings


def extract_arithmetic_ledger(text: str) -> list[dict[str, str | float | bool]]:
    """Build a structured financial verification ledger for UI display."""
    rows: list[dict[str, str | float | bool]] = []
    line_totals: list[Decimal] = []

    for line in text.splitlines():
        m = _TABLE_ROW_RE.match(line.strip())
        if not m:
            continue
        name = m.group("name").strip()
        qty = _to_decimal(m.group("qty"))
        unit = _to_decimal(m.group("unit"))
        total = _to_decimal(m.group("total"))
        if qty is None or unit is None or total is None:
            continue
        expected = (qty * unit).quantize(Decimal("0.01"))
        diff = (total - expected).quantize(Decimal("0.01"))
        line_totals.append(total)
        rows.append(
            {
                "item": name,
                "formula": f"{qty} × {unit:,.2f}",
                "expected": float(expected),
                "written": float(total),
                "diff": float(diff),
                "ok": abs(diff) <= Decimal("0.05"),
            }
        )

    declared_matches = [_to_decimal(m.group(1)) for m in _DECLARED_TOTAL_RE.finditer(text)]
    declared_totals = [d for d in declared_matches if d is not None]
    if line_totals and declared_totals:
        summed = sum(line_totals, Decimal("0.00"))
        declared = declared_totals[0]
        diff = (declared - summed).quantize(Decimal("0.01"))
        rows.append(
            {
                "item": "【汇总校验】各分项合价累加 vs 声明总价",
                "formula": f"SUM({len(line_totals)}项)",
                "expected": float(summed),
                "written": float(declared),
                "diff": float(diff),
                "ok": abs(diff) <= Decimal("0.10"),
            }
        )

    for m in _CN_RMB_RE.finditer(text):
        cn_str = m.group(1)
        parsed_cn = parse_chinese_rmb(cn_str)
        if parsed_cn is not None and declared_totals:
            ref = declared_totals[0]
            diff = (ref - parsed_cn).quantize(Decimal("0.01"))
            rows.append(
                {
                    "item": f"【大小写校验】{cn_str}",
                    "formula": "大写解析 vs 小写总价",
                    "expected": float(parsed_cn),
                    "written": float(ref),
                    "diff": float(diff),
                    "ok": abs(diff) <= Decimal("0.10"),
                }
            )
            break

    return rows
