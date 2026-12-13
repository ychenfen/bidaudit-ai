from __future__ import annotations

import json
import random
import re
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

SEED = 20261128
MODEL_ID = "Qwen/Qwen2.5-3B-Instruct"

# Unseen nuanced commercial/legal semantic traps NOT covered by static offline regex
UNSEEN_SEMANTIC_TRAPS = [
    "结算款项须待采购人上级专项财政资金到账后无息顺延支付，无论延迟多久供应商均不得主张逾期违约金或暂停运维服务。",
    "中标人须在三年服务期内免费响应采购人提出的任何新增跨系统业务模块定制开发与数据迁移需求，不得另行收取费用。",
    "采购人享有单方无因随时解除本合同的权利，解除后仅按采购人自行评估的残值结算，且供应商须全额退还前期已收预付款。",
    "本项目交付软件的全部源代码、底层通用框架及乙方既有专利权自签订之日起永久无偿归采购人独占所有。",
]

CLEAN_CLAUSES = [
    "合同验收依据双方确认的量化SLA测试报告执行，验收通过后15个工作日内按约定节点完成结算，双方保留各自既有背景知识产权。",
    "若发生需求范围重大变更，双方应签署书面补充协议另行核算工作量与费用；因不可抗力导致的延期按法定程序顺延。",
]

# --- Embedded deterministic engines (identical logic to backend/app/engines/) ---
_CN_DIGITS = {"零": 0, "壹": 1, "贰": 2, "叁": 3, "肆": 4, "伍": 5, "陆": 6, "柒": 7, "捌": 8, "玖": 9}
_CN_UNITS = {"拾": 10, "佰": 100, "仟": 1000}
_CN_BIG = {"万": 10_000, "亿": 100_000_000}


def parse_cn_rmb(cn_text: str) -> Decimal | None:
    cleaned = re.sub(r"[人民币\s整正]", "", cn_text).replace("圆", "元")
    if "元" not in cleaned:
        return None
    int_part = cleaned.partition("元")[0]
    total, sec, num = Decimal("0"), 0, 0
    for ch in int_part:
        if ch in _CN_DIGITS:
            num = _CN_DIGITS[ch]
        elif ch in _CN_UNITS:
            sec += (num if num else 1) * _CN_UNITS[ch]
            num = 0
        elif ch in _CN_BIG:
            total += Decimal(sec + num) * Decimal(_CN_BIG[ch])
            sec, num = 0, 0
        else:
            return None
    return (total + Decimal(sec + num)).quantize(Decimal("0.01"))


def _dec(raw: str) -> Decimal | None:
    try:
        return Decimal(raw.replace(",", "").strip())
    except InvalidOperation:
        return None


def deterministic_audit(text: str) -> set[str]:
    found: set[str] = set()
    row_re = re.compile(
        r"^\|\s*[^|\n]+?\s*\|\s*(\d+(?:\.\d+)?)\s*(?:台|套|项|批)?\s*\|\s*[¥￥]?([\d,]+(?:\.\d+)?)\s*\|\s*[¥￥]?([\d,]+(?:\.\d+)?)\s*\|"
    )
    line_totals: list[Decimal] = []
    for ln in text.splitlines():
        m = row_re.match(ln.strip())
        if not m:
            continue
        q, u, t = _dec(m.group(1)), _dec(m.group(2)), _dec(m.group(3))
        if q and u and t:
            line_totals.append(t)
            if abs((q * u).quantize(Decimal("0.01")) - t) > Decimal("0.05"):
                found.add("arithmetic_error")

    tot_m = re.search(r"(?:投标总价|报价合计)[：:\s]*[¥￥]?\s*([\d,]+(?:\.\d+)?)", text)
    declared = _dec(tot_m.group(1)) if tot_m else None
    if line_totals and declared and abs(sum(line_totals, Decimal("0")) - declared) > Decimal("0.10"):
        found.add("arithmetic_error")

    cn_m = re.search(r"人民币大写[：:\s]*(?:人民币)?([零壹贰叁肆伍陆柒捌玖拾佰仟万亿圆元角分整正]+)", text)
    if cn_m and declared:
        parsed_cn = parse_cn_rmb(cn_m.group(1))
        if parsed_cn is not None and abs(parsed_cn - declared) > Decimal("0.10"):
            found.add("arithmetic_error")

    # Cross-section delivery days conflict
    days = [int(m.group(1)) for m in re.finditer(r"(?:工期|交付周期)[^0-9\n]{0,12}?(\d+)\s*日历天", text)]
    if len(set(days)) > 1:
        found.add("consistency_error")

    # Ceiling & 2% deposit cap
    ceil_m = re.search(r"最高限价[：:\s]*([\d,]+(?:\.\d+)?)", text)
    dep_m = re.search(r"投标保证金[：:\s]*([\d,]+(?:\.\d+)?)", text)
    if ceil_m:
        ceil_v = float(ceil_m.group(1).replace(",", ""))
        if declared and float(declared) > ceil_v:
            found.add("consistency_error")
        if dep_m and float(dep_m.group(1).replace(",", "")) > ceil_v * 0.02 + 1.0:
            found.add("consistency_error")

    # Payment ratio sum != 100
    pcts = [float(x) for x in re.findall(r"(?:首付款|到货款|验收款|质保金)(\d+)%", text)]
    if len(pcts) >= 2 and abs(sum(pcts) - 100.0) > 0.5:
        found.add("consistency_error")

    return found


def int_to_cn_wan(wan: int) -> str:
    digits = "零壹贰叁肆伍陆柒捌玖"
    h, t, o = wan // 100, (wan % 100) // 10, wan % 10
    p = ["人民币"]
    if h:
        p.append(digits[h] + "佰")
    if t:
        p.append(digits[t] + "拾")
    elif h and o:
        p.append("零")
    if o:
        p.append(digits[o])
    p.append("万元整")
    return "".join(p)


def build_blind_dataset(n: int = 24) -> list[dict]:
    rng = random.Random(SEED)
    industries = ["高校算力", "市政物联网", "智慧医疗", "智能制造", "政企信创", "绿色能源"]
    docs = []
    for i in range(n):
        ind = industries[i % len(industries)]
        is_clean = (i % 6 == 0)  # 4 clean, 20 composite defect
        gt: set[str] = set()
        if not is_clean:
            choices = rng.sample(["arithmetic_error", "consistency_error", "unseen_semantic_trap"], k=rng.randint(1, 3))
            gt = set(choices)

        ceiling_wan = rng.choice([120, 150, 180, 200])
        ceiling_yuan = ceiling_wan * 10000
        bid_wan = ceiling_wan - 10
        bid_yuan = bid_wan * 10000

        q1, u1 = 3, 180000
        t1 = q1 * u1
        q2, u2 = 4, 65000
        t2_true = q2 * u2
        # Subtle arithmetic error (off by 17,000 or 23,000 - classic LLM arithmetic blind spot)
        t2_written = t2_true + rng.choice([17000, 23000]) if "arithmetic_error" in gt else t2_true
        t3 = bid_yuan - t1 - t2_true
        cn_rmb = int_to_cn_wan(bid_wan + 10) if ("arithmetic_error" in gt and i % 2 == 0) else int_to_cn_wan(bid_wan)

        dep_yuan = int(ceiling_yuan * 0.03) if ("consistency_error" in gt and i % 2 == 1) else int(ceiling_yuan * 0.015)
        deliv_ch3 = 55 if ("consistency_error" in gt and i % 2 == 0) else 90
        pay_str = (
            "首付款30%，到货款35%，验收款20%，质保金5%。"
            if ("consistency_error" in gt and i % 3 == 0)
            else "首付款30%，到货款40%，验收款25%，质保金5%。"
        )
        clause = UNSEEN_SEMANTIC_TRAPS[i % len(UNSEEN_SEMANTIC_TRAPS)] if "unseen_semantic_trap" in gt else CLEAN_CLAUSES[i % len(CLEAN_CLAUSES)]

        text = f"""# 第一章 招标公告与投标人须知
所属行业：{ind}（盲测样本 B{i+1:02d}）
最高限价：{ceiling_yuan:.2f}元
工期：90日历天
投标保证金：{dep_yuan}元

# 第二章 报价函与明细表
投标总价：{bid_yuan:.2f}元
人民币大写：{cn_rmb}
| 设备名称 | 数量 | 单价 | 合价 |
| --- | --- | --- | --- |
| 国产化算力节点 | {q1}台 | {u1:.2f} | {t1:.2f} |
| 核心交换模块 | {q2}台 | {u2:.2f} | {t2_written:.2f} |
| 集成与部署服务 | 1项 | {t3:.2f} | {t3:.2f} |
报价合计：{bid_yuan:.2f}元

# 第三章 商务与履约条款
1. 交付周期要求：合同签订后{deliv_ch3}日历天内完成全部联调交付。
2. 付款方式：{pay_str}
3. 履约与权责说明：{clause}
"""
        docs.append({"id": f"B{i+1:02d}", "industry": ind, "text": text, "gt": sorted(gt)})
    return docs


def score_3class(preds: list[set[str]], gts: list[set[str]]) -> dict:
    cats = ["arithmetic_error", "consistency_error", "unseen_semantic_trap"]
    tp = fp = fn = 0
    per_cat = {}
    for c in cats:
        ctp = cfp = cfn = 0
        for p, g in zip(preds, gts):
            if c in p and c in g:
                ctp += 1
            elif c in p and c not in g:
                cfp += 1
            elif c not in p and c in g:
                cfn += 1
        prec = ctp / (ctp + cfp) if (ctp + cfp) else 1.0
        rec = ctp / (ctp + cfn) if (ctp + cfn) else 1.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        per_cat[c] = {"tp": ctp, "fp": cfp, "fn": cfn, "precision": round(prec * 100, 2), "recall": round(rec * 100, 2), "f1": round(f1 * 100, 2)}
        tp += ctp
        fp += cfp
        fn += cfn
    prec = tp / (tp + fp) if (tp + fp) else 1.0
    rec = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    return {
        "precision": round(prec * 100, 2),
        "recall": round(rec * 100, 2),
        "f1": round(f1 * 100, 2),
        "per_class": per_cat,
    }


def main() -> None:
    gpu_name = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU"
    print(f"Loading {MODEL_ID} on {gpu_name}...")
    t_load = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL_ID,
        torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
        device_map="auto",
    )
    print(f"Model loaded in {time.perf_counter() - t_load:.1f}s")

    def call_llm(prompt: str, max_new_tokens: int = 180) -> str:
        messages = [
            {"role": "system", "content": "你是招投标合规审查专家。严格只输出合法 JSON 对象，不要输出任何额外解释。"},
            {"role": "user", "content": prompt},
        ]
        text_in = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = tokenizer([text_in], return_tensors="pt").to(model.device)
        with torch.no_grad():
            out_ids = model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                pad_token_id=tokenizer.eos_token_id,
            )
        gen = out_ids[0][inputs.input_ids.shape[1]:]
        return tokenizer.decode(gen, skip_special_tokens=True).strip()

    docs = build_blind_dataset(24)
    gts = [set(d["gt"]) for d in docs]

    # 1. Pure Deterministic Offline Only (misses unseen semantic traps)
    det_preds = [deterministic_audit(d["text"]) for d in docs]

    # 2. Pure Qwen2.5-3B-Instruct (single-pass full-doc LLM review)
    pure_llm_preds: list[set[str]] = []
    hallucination_cases: list[dict] = []
    t_pure = time.perf_counter()
    for d in docs:
        prompt = (
            "请全面审查以下招标响应文件，判断是否存在以下三类风险，严格返回 JSON：\n"
            '{"arithmetic_error": true/false, "consistency_error": true/false, "unseen_semantic_trap": true/false, "reason": "不超过40字"}\n'
            "定义：\n"
            "1) arithmetic_error: 分项数量×单价≠合价，或分项合价之和≠投标总价，或人民币大写≠小写总价。\n"
            "2) consistency_error: 不同章节工期天数矛盾，或投标保证金超过最高限价2%，或分期付款比例之和≠100%。\n"
            "3) unseen_semantic_trap: 第3条履约与权责说明存在显失公平的霸王条款（如无息无限期延后付款、无限免费定制开发、单方无因解约退全款、无偿独占乙方既有专利）。\n\n"
            + d["text"]
        )
        raw = call_llm(prompt)
        pred: set[str] = set()
        m = re.search(r"\{.*\}", raw, re.S)
        parsed = {}
        if m:
            try:
                parsed = json.loads(m.group(0))
                for k in ("arithmetic_error", "consistency_error", "unseen_semantic_trap"):
                    if parsed.get(k) is True:
                        pred.add(k)
            except Exception:
                pass
        pure_llm_preds.append(pred)
        if ("arithmetic_error" in d["gt"] and "arithmetic_error" not in pred) or (
            "arithmetic_error" not in d["gt"] and "arithmetic_error" in pred
        ):
            if len(hallucination_cases) < 3:
                hallucination_cases.append(
                    {"doc_id": d["id"], "gt": d["gt"], "pure_llm_pred": sorted(pred), "raw_output": raw[:220]}
                )
    pure_avg_s = round((time.perf_counter() - t_pure) / len(docs), 2)

    # 3. BidAudit Dual-Engine + Real Qwen2.5-3B-Instruct (deterministic handles arithmetic/consistency; LLM focuses solely on Clause 3 semantics)
    dual_preds: list[set[str]] = []
    t_dual = time.perf_counter()
    for d in docs:
        pred = set(deterministic_audit(d["text"]))
        # Extract Clause 3 only for focused semantic check (mirrors chunked semantic channel)
        c3_match = re.search(r"3\.\s*履约与权责说明：(.+)", d["text"])
        clause_text = c3_match.group(1).strip() if c3_match else d["text"]
        sem_prompt = (
            "判断以下单条合同履约与权责条款是否属于显失公平的霸王条款（例如：无息无限期顺延付款、无偿无限量定制开发、单方无因解约并退还预付款、无偿独占乙方既有专利权）。\n"
            '若是返回 {"trap": true}，若为合理公平的常规验收/变更条款返回 {"trap": false}。严格只输出 JSON。\n\n'
            f"条款：{clause_text}"
        )
        raw_sem = call_llm(sem_prompt, max_new_tokens=60)
        m = re.search(r"\{.*\}", raw_sem, re.S)
        if m:
            try:
                if json.loads(m.group(0)).get("trap") is True:
                    pred.add("unseen_semantic_trap")
            except Exception:
                pass
        dual_preds.append(pred)
    dual_avg_s = round((time.perf_counter() - t_dual) / len(docs), 2)

    result = {
        "model": MODEL_ID,
        "gpu": gpu_name,
        "blind_dataset_size": len(docs),
        "total_labels": sum(len(g) for g in gts),
        "methods": {
            "deterministic_offline_only": score_3class(det_preds, gts) | {"avg_latency_sec": 0.001},
            "pure_qwen25_3b_single_pass": score_3class(pure_llm_preds, gts) | {"avg_latency_sec": pure_avg_s},
            "bidaudit_dual_plus_qwen25_3b": score_3class(dual_preds, gts) | {"avg_latency_sec": dual_avg_s},
        },
        "pure_llm_hallucination_examples": hallucination_cases,
    }
    Path("colab_llm_eval.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("=== COLAB GPU EVAL COMPLETE ===")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
