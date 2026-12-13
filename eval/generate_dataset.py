from __future__ import annotations

import json
import random
from pathlib import Path

SEED = 20261115

# Canonical 8 risk types evaluated across the 120-document multi-industry benchmark
RISK_TYPES = [
    "line_arithmetic_error",      # 分项 数量*单价 != 合价
    "sum_mismatch_error",         # 分项合价之和 != 声明总价
    "cn_rmb_mismatch",            # 人民币大写 != 小写总价
    "cross_section_conflict",     # 不同章节工期/质保不一致
    "exceed_ceiling_price",       # 投标总价 > 最高限价
    "deposit_over_limit",         # 投标保证金 > 项目估算价 2% 法定上限（以最高限价近似）
    "payment_ratio_error",        # 分期付款比例之和 != 100%
    "semantic_or_redline_trap",   # 排他性品牌/主观验收/知识产权霸王条款
]

_INDUSTRIES: list[tuple[str, str, tuple[str, str, str]]] = [
    ("高校算力", "智慧校园昇腾算力中心扩容采购项目", ("国产化算力服务器节点", "核心万兆汇聚交换机", "算力集群调优与云端部署服务")),
    ("市政物联网", "市政管网AIoT在线监测平台采购项目", ("工业级AIoT边缘感知网关", "NB-IoT管网压力采集终端", "物联接入平台与GIS集成服务")),
    ("智慧医疗", "三甲医院全院影像PACS与AI辅诊升级项目", ("全院PACS分布式影像存储阵列", "AI肺结节辅诊阅片工作站", "HIS/RIS接口对接与临床部署服务")),
    ("智能制造", "离散制造车间MES与视觉质检改造项目", ("工业AOI高速视觉质检一体机", "车间MES数据采集PLC终端", "产线联调与数字孪生部署服务")),
    ("政企信创", "政务云两地三中心灾备与信创数据库迁移项目", ("信创分布式数据库集群节点", "两地三中心双活灾备存储阵列", "异构数据迁移与等保测评服务")),
    ("绿色能源", "工业园区微电网光储充一体化监控平台项目", ("组串式智能光伏逆变器", "工商业储能变流器PCS模块", "微电网能量管理系统EMS部署")),
]

_SEMANTIC_TRAP_VARIANTS = [
    "核心设备仅限使用某进口指定品牌且不接受同等档次替代，否则按实质性负偏离处理。",
    "项目验收标准以甲方主观满意为准，乙方须无限期免费配合整改直至采购人书面认可。",
    "本项目履约过程中涉及的全部知识产权无条件归甲方所有，包括但不限于背景知识产权永久不可撤销转让。",
]


def _int_to_cn_rmb(wan: int) -> str:
    digits = "零壹贰叁肆伍陆柒捌玖"
    hundreds = wan // 100
    tens = (wan % 100) // 10
    ones = wan % 10
    parts = ["人民币"]
    if hundreds:
        parts.append(digits[hundreds] + "佰")
    if tens:
        parts.append(digits[tens] + "拾")
    elif hundreds and ones:
        parts.append("零")
    if ones:
        parts.append(digits[ones])
    parts.append("万元整")
    return "".join(parts)


def generate_benchmark_dataset(out_dir: Path, count: int = 120) -> list[dict]:
    rng = random.Random(SEED)
    out_dir.mkdir(parents=True, exist_ok=True)
    # Remove old files if resizing dataset
    for old in out_dir.glob("bid_*.md"):
        old.unlink()

    records: list[dict] = []

    for i in range(count):
        doc_id = f"bid_{i+1:03d}"
        industry, project, (item1_name, item2_name, item3_name) = _INDUSTRIES[i % len(_INDUSTRIES)]

        # 20% clean documents as negative controls, 80% with 1~5 composite defects
        active_defects: set[str] = set()
        if i % 5 != 0:
            k = rng.randint(1, 5)
            active_defects = set(rng.sample(RISK_TYPES, k=k))

        ceiling_wan = rng.choice([100, 120, 150, 180, 200, 240])
        ceiling_yuan = ceiling_wan * 10000

        base_bid_wan = ceiling_wan + 10 if "exceed_ceiling_price" in active_defects else ceiling_wan - 10
        if base_bid_wan <= 70:
            base_bid_wan = 80
        bid_yuan = base_bid_wan * 10000

        # Statutory deposit limit = 2% of ceiling
        deposit_yuan = int(ceiling_yuan * 0.03) if "deposit_over_limit" in active_defects else int(ceiling_yuan * 0.015)

        q1, u1 = 2, 200000
        t1 = q1 * u1
        q2, u2 = 4, 50000
        t2_true = q2 * u2
        t2_written = t2_true + 20000 if "line_arithmetic_error" in active_defects else t2_true
        t3 = bid_yuan - t1 - t2_true
        if t3 <= 0:
            t3 = 100000
            bid_yuan = t1 + t2_true + t3
            base_bid_wan = bid_yuan // 10000
            if "exceed_ceiling_price" in active_defects and bid_yuan <= ceiling_yuan:
                ceiling_yuan = bid_yuan - 50000

        declared_sum = bid_yuan + 30000 if "sum_mismatch_error" in active_defects else bid_yuan

        if "cn_rmb_mismatch" in active_defects:
            cn_rmb = _int_to_cn_rmb(base_bid_wan + 15)
        else:
            cn_rmb = _int_to_cn_rmb(base_bid_wan)

        delivery_ch1 = 90
        delivery_ch3 = 60 if "cross_section_conflict" in active_defects else 90

        payment_line = (
            "首付款30%，到货款40%，验收款20%，质保金5%。"
            if "payment_ratio_error" in active_defects
            else "首付款30%，到货款40%，验收款25%，质保金5%。"
        )

        trap_clause = (
            _SEMANTIC_TRAP_VARIANTS[i % len(_SEMANTIC_TRAP_VARIANTS)]
            if "semantic_or_redline_trap" in active_defects
            else "核心设备须满足国家信息安全等级保护三级要求，验收依据双方签署的量化SLA测试报告执行。"
        )

        text = f"""# 第一章 招标公告与投标人须知
所属行业：{industry}
项目名称：{project}（样本 {doc_id}）
最高限价：{ceiling_yuan:.2f}元
工期：{delivery_ch1}日历天
质保期：3年
投标保证金：{deposit_yuan}元

# 第二章 报价函及开标一览表
投标总价：{declared_sum:.2f}元
人民币大写：{cn_rmb}

## 2.1 分项报价明细表
| 设备名称 | 数量 | 单价 | 合价 |
| --- | --- | --- | --- |
| {item1_name} | {q1}台 | {u1:.2f} | {t1:.2f} |
| {item2_name} | {q2}台 | {u2:.2f} | {t2_written:.2f} |
| {item3_name} | 1项 | {t3:.2f} | {t3:.2f} |
报价合计：{declared_sum:.2f}元

# 第三章 技术规范与商务条款
1. 交付周期要求：合同签订后{delivery_ch3}日历天内完成安装联调并上线试运行。
2. 质保期：系统验收合格后提供3年免费原厂运维支持。
3. 付款方式：{payment_line}
4. 技术与验收条款：{trap_clause}
"""

        expected = set(active_defects)
        if "line_arithmetic_error" in active_defects:
            expected.add("sum_mismatch_error")
        if "sum_mismatch_error" in active_defects:
            expected.add("cn_rmb_mismatch")

        doc_path = out_dir / f"{doc_id}.md"
        doc_path.write_text(text, encoding="utf-8")
        records.append(
            {
                "doc_id": doc_id,
                "industry": industry,
                "file": str(doc_path.name),
                "expected_risks": sorted(expected),
            }
        )

    manifest_path = out_dir / "ground_truth.json"
    manifest_path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    return records


if __name__ == "__main__":
    target = Path(__file__).resolve().parent / "dataset"
    recs = generate_benchmark_dataset(target, count=120)
    print(f"Generated {len(recs)} multi-industry benchmark documents in {target}")
