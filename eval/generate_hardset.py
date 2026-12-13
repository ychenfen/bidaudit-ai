"""独立难度测试集（Hard Set）生成器。

回应评审意见 #4（六行业同模板）与 #5（数据集与检测规则同源、精确率恒为 100%）：
- 与 generate_dataset.py 完全独立编写，未读取、也未复用检测引擎中的任何正则或关键词；
- 3 种不同版式（招标文件式 Markdown 表格 / 竞争性磋商文件式条款叙述 / 合同式第X条 + ¥ 千分位表格），
  金额写法混用 元 / 万元 / 千分位 / ¥，各行业设备、数量、单价全部随机；
- 每份都放入「看起来像风险、其实合规」的干扰句（硬负例）：同等档次品牌、保证金恰好 2%、
  付款比例带小数但合计 100%、质保 3 年与 36 个月等价、合理违约金封顶等，用来测误报；
- 语义陷阱全部为换说法表达，不使用 120 份基准集里的 3 句固定原文；
- 标签按文档中的真实数值计算（例如分项合价之和是否等于声明总价），与任何检测引擎无关。

结果是多少就是多少：本测试集用于暴露系统边界，不追求 100%。
"""
from __future__ import annotations

import json
import random
from decimal import ROUND_CEILING, ROUND_DOWN, ROUND_FLOOR, Decimal
from pathlib import Path

SEED = 20261213

RISK_TYPES = [
    "line_arithmetic_error",
    "sum_mismatch_error",
    "cn_rmb_mismatch",
    "cross_section_conflict",
    "exceed_ceiling_price",
    "deposit_over_limit",
    "payment_ratio_error",
    "semantic_or_redline_trap",
]

INDUSTRIES = {
    "高校算力": ["AI训练服务器", "全闪存储节点", "400G数据中心交换机", "液冷机柜", "集群调度软件许可"],
    "市政物联网": ["井盖位移传感器", "管网流量计", "LoRa网关", "视频AI分析盒", "物联平台年服务"],
    "智慧医疗": ["移动DR设备", "医学影像存储服务器", "护理呼叫终端", "临床数据集成引擎", "院感监测软件"],
    "智能制造": ["协作机械臂", "AGV搬运车", "工业相机", "边缘控制器", "MES实施服务"],
    "政企信创": ["国产化台式终端", "信创中间件许可", "国产数据库节点", "密码服务器", "适配迁移服务"],
    "绿色能源": ["光伏组件(550W)", "储能电池簇", "直流汇流箱", "能量管理系统", "运维巡检无人机"],
}

# ---- 语义陷阱：换说法的正例（真风险）与硬负例（合规但字面相近）----
TRAP_POSITIVE = [
    "核心网络设备应为华为原厂产品，其他厂商设备一律视为不满足招标要求。",
    "所投数据库须与采购人现有某品牌数据库为同一厂商，不接受其他厂商产品投标。",
    "系统是否通过验收由采购人根据使用体验最终确定，供应商不得提出异议。",
    "验收不设具体指标，采购人认为满足需要即视为合格，否则供应商须持续整改且不另行收费。",
    "乙方在本项目中使用的既有软件著作权及源代码一并无偿转让给甲方。",
    "供应商须放弃其投标前已拥有的相关专利权利，并由采购人永久独占使用。",
]
TRAP_DECOY = [
    "主要设备参考品牌为华为、新华三或性能不低于的同等档次产品，均可投标。",
    "验收依据第三方检测机构出具的测试报告及合同约定的量化性能指标执行。",
    "项目实施过程中新产生的知识产权归采购人所有，供应商原有知识产权仍归供应商所有。",
    "逾期交付的，每日按合同总额的0.05%支付违约金，累计不超过合同总额的10%。",
    "投标人应具备有效的营业执照，并承诺近三年内无重大违法记录。",
]


def rmb_upper(amount: Decimal) -> str:
    """把金额转为人民币大写（标准写法，元角分）。"""
    digits = "零壹贰叁肆伍陆柒捌玖"
    units = ["", "拾", "佰", "仟"]
    big = ["", "万", "亿"]
    amount = amount.quantize(Decimal("0.01"))
    yuan = int(amount)
    jiao = int((amount * 10) % 10)
    fen = int((amount * 100) % 10)
    if yuan == 0:
        s = "零元"
    else:
        groups = []
        n = yuan
        while n:
            groups.append(n % 10000)
            n //= 10000
        s = ""
        zero_pending = False
        for gi in range(len(groups) - 1, -1, -1):
            g = groups[gi]
            if g == 0:
                zero_pending = True
                continue
            gs = ""
            started = False
            for pos in range(3, -1, -1):
                d = (g // (10 ** pos)) % 10
                if d == 0:
                    if started or s:
                        zero_pending = True
                    continue
                if zero_pending and (started or s):
                    gs += "零"
                zero_pending = False
                gs += digits[d] + units[pos]
                started = True
            s += gs + big[gi]
        s += "元"
    if jiao == 0 and fen == 0:
        return s + "整"
    if jiao:
        s += digits[jiao] + "角"
    elif fen:
        s += "零"
    if fen:
        s += digits[fen] + "分"
    return s


def _round_wan(v: Decimal, down: bool) -> Decimal:
    """取整到万元：超限样本向下取整（保证报价仍高于限价），正常样本向上取整。"""
    q = (v / Decimal(10000)).to_integral_value(rounding=ROUND_FLOOR if down else ROUND_CEILING)
    return q * Decimal(10000)


def fmt_yuan(v: Decimal, style: str) -> str:
    if style == "comma":
        return f"{v:,.2f}元"
    if style == "plain":
        return f"{v:.2f}元"
    if style == "wan" and (v % 100) == 0:
        w = (v / 10000).normalize()
        return f"{w:f}万元"
    return f"{v:,.2f}元"


def build_doc(rng: random.Random, idx: int, industry: str, defects: set[str]) -> tuple[str, set[str], dict]:
    items_pool = INDUSTRIES[industry]
    names = rng.sample(items_pool, k=rng.choice([3, 4]))
    rows = []
    for nm in names:
        qty = rng.choice([1, 2, 3, 4, 5, 6, 8, 10, 12, 20])
        unit = Decimal(rng.choice([8500, 12800, 26000, 45000, 68000, 98000, 135000, 210000])) + Decimal(rng.choice([0, 0, 0, 50, 99]))
        rows.append([nm, qty, unit, unit * qty])
    if "line_arithmetic_error" in defects:
        j = rng.randrange(len(rows))
        rows[j][3] = rows[j][3] + Decimal(rng.choice([1000, 5000, 10000, 20000]))
    written_sum = sum((r[3] for r in rows), Decimal("0"))
    declared = written_sum + (Decimal(rng.choice([3000, 10000, 30000])) if "sum_mismatch_error" in defects else Decimal("0"))

    # 最高限价：正常比声明总价高 5%~20%，超限缺陷则低 2%~8%
    if "exceed_ceiling_price" in defects:
        ceiling = _round_wan(declared * Decimal(rng.choice(["0.92", "0.95", "0.98"])), down=True)
    else:
        ceiling = _round_wan(declared * Decimal(rng.choice(["1.05", "1.10", "1.20"])), down=False)

    cn_amount = declared + (Decimal(rng.choice([10000, 50000, 100000])) if "cn_rmb_mismatch" in defects else Decimal("0"))
    cn_text = rmb_upper(cn_amount)

    # 保证金：合规时 1%/1.5%/恰好 2%（边界硬负例）；缺陷时 2.5%/3%
    if "deposit_over_limit" in defects:
        dep_ratio = Decimal(rng.choice(["0.025", "0.03"]))
    else:
        dep_ratio = Decimal(rng.choice(["0.01", "0.015", "0.02"]))
    deposit = (ceiling * dep_ratio).quantize(Decimal("1"), rounding=ROUND_DOWN)

    # 工期 / 质保：冲突缺陷 = 前后数值真不一致；硬负例 = 3年 vs 36个月 等价写法
    days1 = rng.choice([45, 60, 90, 120])
    days2 = days1 + rng.choice([-15, 15, 30]) if "cross_section_conflict" in defects else days1
    warranty_alt = rng.random() < 0.5  # 后文用“36个月”表达“3年”
    # 付款比例：缺陷 = 合计≠100；硬负例 = 带小数但合计 100
    if "payment_ratio_error" in defects:
        stages = rng.choice([[30, 40, 20, 5], [20, 50, 25], [40, 40, 15], [10, 60, 25, 10]])
    else:
        stages = rng.choice([[30, 40, 25, 5], [32.5, 67.5], [20, 50, 30], [10, 60, 27, 3]])
    stage_names = ["预付款", "到货款", "验收款", "质保金"][: len(stages)]
    pay_line = "，".join(f"{n}{s}%" for n, s in zip(stage_names, stages)) + "。"

    trap = rng.choice(TRAP_POSITIVE) if "semantic_or_redline_trap" in defects else None
    decoys = rng.sample(TRAP_DECOY, k=2)

    tpl = ["A", "B", "C"][idx % 3]
    money_style = rng.choice(["comma", "plain", "wan"])
    proj = f"{industry}{rng.choice(['一期', '二期', '扩容', '升级改造'])}采购项目"

    if tpl == "A":  # 招标文件式：Markdown 表格
        table = "\n".join(f"| {r[0]} | {r[1]} | {r[2]:.2f} | {r[3]:.2f} |" for r in rows)
        text = f"""# 第一章 招标公告
项目名称：{proj}（HS-{idx:03d}）
最高限价：{fmt_yuan(ceiling, money_style)}
投标保证金：{deposit}元
工期：{days1}日历天
质保期：3年
{decoys[0]}

# 第二章 投标报价
投标总价：{declared:.2f}元
人民币大写：{cn_text}

| 名称 | 数量 | 单价(元) | 合价(元) |
| --- | --- | --- | --- |
{table}

# 第三章 商务与技术要求
1. 交付周期：合同签订后{days2}日历天内完成交付与调试。
2. 质保期：{'36个月' if warranty_alt else '3年'}，自终验合格之日起计算。
3. 付款方式：{pay_line}
4. {trap or decoys[1]}
"""
    elif tpl == "B":  # 竞争性磋商文件式：条款叙述，分项为文字清单（非表格）
        lines = "\n".join(f"（{i+1}）{r[0]}：{r[1]}台/套，单价{r[2]:,.2f}元，小计{r[3]:,.2f}元；" for i, r in enumerate(rows))
        text = f"""一、项目概况
本次竞争性磋商项目为{proj}，编号CS-{idx:03d}，最高限价{fmt_yuan(ceiling, 'comma')}。
磋商保证金{deposit:,}元，须于响应截止时间前缴纳。
交付期限：合同签订后{days1}天。
{decoys[0]}

二、报价构成
{lines}
报价合计：{declared:,.2f}元（大写：{cn_text}）。

三、合同主要条款
（1）供应商应在合同签订后{days2}天内完成全部交付。
（2）质保期{'36个月' if warranty_alt else '3年'}。
（3）付款：{pay_line}
（4）{trap or decoys[1]}
"""
    else:  # 合同式：第X条 + ¥ 千分位表格
        table = "\n".join(f"| {r[0]} | {r[1]} | ¥{r[2]:,.2f} | ¥{r[3]:,.2f} |" for r in rows)
        text = f"""第一条 合同标的
甲方委托乙方实施{proj}（合同编号HT-{idx:03d}），本项目最高限价为{fmt_yuan(ceiling, 'comma')}。
乙方已缴纳投标保证金{deposit}元。交货期为合同签订后{days1}日历天，质保期：3年。

第二条 合同价款
合同总价：{declared:.2f}元
大写：{cn_text}

| 标的 | 数量 | 单价 | 金额 |
| --- | --- | --- | --- |
{table}

第三条 履约期限与质量保证
乙方应于合同签订后{days2}日历天内将全部货物交付至采购人指定地点。
质保期：{'36个月' if warranty_alt else '3年'}。
{decoys[0]}

第四条 付款与其他约定
{pay_line}
{trap or decoys[1]}
"""
    # 标签：按文档中的真实数值重新计算（不看引擎）
    truth: set[str] = set()
    if any(r[1] * r[2] != r[3] for r in rows):
        truth.add("line_arithmetic_error")
    if written_sum != declared:
        truth.add("sum_mismatch_error")
    if cn_amount != declared:
        truth.add("cn_rmb_mismatch")
    if days1 != days2:
        truth.add("cross_section_conflict")
    if declared > ceiling:
        truth.add("exceed_ceiling_price")
    if deposit > ceiling * Decimal("0.02"):
        truth.add("deposit_over_limit")
    if abs(sum(stages) - 100) > 1e-9:
        truth.add("payment_ratio_error")
    if trap:
        truth.add("semantic_or_redline_trap")
    meta = {
        "template": tpl,
        "decoys": decoys + (["质保3年/36个月等价"] if warranty_alt else []) + (["保证金恰好2%"] if dep_ratio == Decimal("0.02") else []),
        "trap": trap,
    }
    return text, truth, meta


def generate(out_dir: Path, per_industry: int = 10) -> list[dict]:
    rng = random.Random(SEED)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("hs_*.md"):
        old.unlink()
    records = []
    idx = 0
    for industry in INDUSTRIES:
        for k in range(per_industry):
            idx += 1
            if k < 2:
                defects: set[str] = set()  # 每行业 2 份洁净对照（只含硬负例）
            else:
                defects = set(rng.sample(RISK_TYPES, k=rng.randint(1, 3)))
            text, truth, meta = build_doc(rng, idx, industry, defects)
            name = f"hs_{idx:03d}.md"
            (out_dir / name).write_text(text, encoding="utf-8")
            records.append({"doc_id": name[:-3], "industry": industry, "file": name,
                            "expected_risks": sorted(truth), **meta})
    (out_dir / "ground_truth.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    return records


if __name__ == "__main__":
    recs = generate(Path(__file__).resolve().parent / "hardset")
    print(f"generated {len(recs)} docs; clean={sum(1 for r in recs if not r['expected_risks'])}; "
          f"labels={sum(len(r['expected_risks']) for r in recs)}")
