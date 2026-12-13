from __future__ import annotations

import re
from collections import defaultdict

from .arithmetic import FindingItem
from .parser import DocumentChunk


_PARAM_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    ("工期/交付周期", re.compile(r"(?:工期|交货期|交付周期|服务期限)[^0-9\n]{0,12}?(\d+)\s*(日历天|工作日|天|个月)"), "天"),
    ("质保期", re.compile(r"(?:质保期|免费维保期|保修期)[^0-9\n]{0,12}?(\d+)\s*(年|个月)"), "月"),
    ("投标保证金", re.compile(r"(?:投标保证金|保证金金额)[^0-9\n]{0,12}?[¥￥]?\s*([\d,]+(?:\.\d+)?)\s*(万元|元)"), "元"),
]

_CEILING_RE = re.compile(r"(?:项目估算价|估算价|最高限价|预算金额|控制价)[：:\s为]*[¥￥]?\s*([\d,]+(?:\.\d+)?)\s*(万元|元)")
_BID_PRICE_RE = re.compile(r"(?:报价合计|投标总价|含税总价)[：:\s]*[¥￥]?\s*([\d,]+(?:\.\d+)?)\s*(万元|元)?")
_PAYMENT_STAGE_RE = re.compile(r"(?:首付款|预付款|到货款|验收款|尾款|质保金|进度款)[^。\n]{0,20}?(\d+(?:\.\d+)?)%")

_REDLINE_RULES: list[tuple[str, str, re.Pattern[str], str]] = [
    (
        "排他性/倾向性条款",
        "high",
        re.compile(r"(?:指定品牌|仅限使用.{0,12}品牌|必须采用.{0,10}型号且不接受同等档次)"),
        "依据《政府采购法实施条例》第二十条，指定特定品牌或型号属于以不合理条件限制排斥潜在供应商，存在合规废标/投诉风险。",
    ),
    (
        "缺失签字盖章响应要求",
        "high",
        re.compile(r"(?:未按要求盖章|未加盖公章|法定代表人未签字|实质性负偏离)"),
        "检测到高危否决投标触发词，请逐一核对响应文件签章页与法人授权书是否齐全。",
    ),
    (
        "严苛违约金或无限责任条款",
        "medium",
        re.compile(r"(?:承担无限连带责任|每日按合同总额[的]?[1-9]\d*%支付违约金|单方无条件解除合同且不退还)"),
        "违约责任或赔偿上限显著高于行业惯例，建议在澄清/谈判阶段争取设置违约金封顶条款。",
    ),
]


def _normalize_value(raw_num: str, unit: str) -> float:
    val = float(raw_num.replace(",", ""))
    if unit == "万元":
        return val * 10000.0
    if unit == "年":
        return val * 12.0
    if unit == "个月":
        return val * 30.0 if "天" in unit else val
    return val


def run_consistency_and_redline_audit(chunks: list[DocumentChunk], full_text: str) -> list[FindingItem]:
    """Cross-section parameter consistency & statutory redline rule engine."""
    findings: list[FindingItem] = []

    # 1. Cross-section numerical parameter consistency
    collected: dict[str, list[tuple[str, float, str]]] = defaultdict(list)
    for chunk in chunks:
        for param_name, pattern, norm_unit in _PARAM_PATTERNS:
            for m in pattern.finditer(chunk.content):
                raw_num, unit = m.group(1), m.group(2)
                norm_val = _normalize_value(raw_num, unit)
                if param_name == "工期/交付周期" and unit == "个月":
                    norm_val = float(raw_num) * 30.0
                collected[param_name].append((chunk.section, norm_val, f"{raw_num}{unit}"))

    for param_name, occurrences in collected.items():
        distinct_vals = {round(v, 2) for _, v, _ in occurrences}
        if len(distinct_vals) > 1:
            detail = "；".join(f"「{sec}」写为 {raw}" for sec, _, raw in occurrences[:4])
            findings.append(
                FindingItem(
                    engine="consistency",
                    category="前后条款冲突",
                    severity="high",
                    section="跨章节一致性校验",
                    title=f"不同章节对「{param_name}」的约定不一致",
                    evidence=detail,
                    suggestion=f"统一全本关于「{param_name}」的数值口径，避免因响应偏离被判定为无效投标。",
                )
            )

    # 2. Bid price vs ceiling limit check & statutory 2% deposit cap check
    ceiling_m = _CEILING_RE.search(full_text)
    bid_m = _BID_PRICE_RE.search(full_text)
    if ceiling_m:
        ceiling_val = _normalize_value(ceiling_m.group(1), ceiling_m.group(2))
        if bid_m:
            bid_unit = bid_m.group(2) or "元"
            bid_val = _normalize_value(bid_m.group(1), bid_unit)
            if bid_val > ceiling_val:
                findings.append(
                    FindingItem(
                        engine="consistency",
                        category="废标红线触发",
                        severity="high",
                        section="报价与预算限价对比",
                        title="投标报价超过招标最高限价",
                        evidence=f"投标总价 {bid_val:,.2f} 元高于最高限价 {ceiling_val:,.2f} 元（超出 {bid_val - ceiling_val:,.2f} 元）。",
                        suggestion="超过最高限价将直接作废标处理，请核实报价口径或下调报价至限价以内。",
                    )
                )
        # Statutory 2% cap check (《中华人民共和国招标投标法实施条例》第二十六条：不得超过招标项目估算价的 2%)
        deposit_entries = collected.get("投标保证金", [])
        if deposit_entries:
            max_deposit = max(v for _, v, _ in deposit_entries)
            statutory_cap = ceiling_val * 0.02
            if max_deposit > statutory_cap + 1.0:
                findings.append(
                    FindingItem(
                        engine="consistency",
                        category="保证金超法定上限",
                        severity="high",
                        section="投标保证金合规审查",
                        title="投标保证金超过项目估算价 2% 法定上限",
                        evidence=f"要求投标保证金 {max_deposit:,.2f} 元，高于项目估算价（以最高限价 {ceiling_val:,.2f} 元近似核验）的 2% 法定上限（{statutory_cap:,.2f} 元）。",
                        suggestion="依据《中华人民共和国招标投标法实施条例》第二十六条，投标保证金不得超过招标项目估算价的 2%（未单列估算价时以最高限价近似核验），建议发函澄清或下调保证金。",
                    )
                )

    # 3. Payment milestone percentage sum check
    payment_chunks = [c for c in chunks if "付款" in c.section or "付款" in c.content or "支付" in c.content]
    for chunk in payment_chunks:
        pcts = [float(m.group(1)) for m in _PAYMENT_STAGE_RE.finditer(chunk.content)]
        if len(pcts) >= 2 and abs(sum(pcts) - 100.0) > 0.5:
            findings.append(
                FindingItem(
                    engine="consistency",
                    category="付款比例异常",
                    severity="high",
                    section=chunk.section,
                    title="分期付款比例总和不等于 100%",
                    evidence=f"检测到各阶段付款比例分别为 {pcts}，合计为 {sum(pcts):.1f}%（≠ 100%）。",
                    suggestion="核对各节点付款比例设置，确保累计支付比例严格等于 100%。",
                )
            )

    # 4. Statutory / commercial redline clauses
    for chunk in chunks:
        for title, severity, pattern, suggestion in _REDLINE_RULES:
            m = pattern.search(chunk.content)
            if m:
                findings.append(
                    FindingItem(
                        engine="consistency",
                        category="合规红线条款",
                        severity=severity,
                        section=chunk.section,
                        title=title,
                        evidence=f"命中原文片段：「{m.group(0)}」",
                        suggestion=suggestion,
                    )
                )

    return findings
