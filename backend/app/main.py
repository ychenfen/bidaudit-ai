from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import desc
from sqlalchemy.orm import Session

from .cache import cache
from .config import settings
from .db import AuditFinding, AuditTask, SessionLocal, get_db, init_db
from .engines.arithmetic import extract_arithmetic_ledger
from .engines.exporter import build_audit_report_docx
from .engines.llm_client import ALLOWED_MAAS_MODELS, MaaSLLMClient
from .engines.parser import extract_text_from_bytes
from .engines.pipeline import compute_health_score, run_dual_engine_audit

app = FastAPI(title="BidAudit AI · 华为云双引擎招投标风控审查平台", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"
BENCHMARK_JSON = PROJECT_ROOT / "eval" / "results" / "benchmark_summary.json"
GPU_BENCHMARK_JSON = PROJECT_ROOT / "eval" / "results" / "colab_llm_eval.json"

SAMPLE_BID_TEXT = """# 第一章 招标公告与投标人须知
项目名称：某市智慧园区昇腾算力中心弱电智能化采购项目
最高限价：1200000.00元
工期：90日历天
质保期：2年
投标保证金：35000元

# 第二章 报价函及开标一览表
投标总价：1250000.00元
人民币大写：人民币壹佰贰拾万元整
不含税金额：1106194.69元，税率：13%，含税金额：1250000.00元

## 2.1 分项报价明细表
| 设备名称 | 数量 | 单价 | 合价 |
| --- | --- | --- | --- |
| 华为昇腾推理服务器 | 2台 | 450000.00 | 900000.00 |
| 核心万兆交换机 | 4台 | 50000.00 | 220000.00 |
| 机柜及综合布线 | 1批 | 100000.00 | 100000.00 |
报价合计：1250000.00元

# 第三章 技术规范与商务条款
1. 本项目核心网络设备仅限使用某进口品牌且不接受同等档次替代。
2. 交货期要求：合同签订后60日历天内完成全部交付与联调。
3. 质保期：验收合格后提供3年免费原厂质保。
4. 付款方式：首付款30%，到货款40%，验收款20%，质保金5%。
5. 验收标准：以甲方主观满意为准，乙方须无限期免费配合整改。
6. 知识产权：本项目实施过程中产生的所有成果，包括但不限于背景知识产权，均无条件归甲方所有。
"""

HOSPITAL_PACS_TEXT = """# 第一章 招标公告与资格条件
项目名称：某三甲医院全院影像 PACS 与 AI 辅助诊断升级项目
最高限价：1800000.00元
工期：120日历天
质保期：3年
投标保证金：50000元

# 第二章 商务报价函
投标总价：1760000.00元
人民币大写：人民币壹佰柒拾陆万元整
不含税金额：1550000.00元，税率：13%，含税金额：1760000.00元

## 2.1 分项设备与服务报价表
| 设备名称 | 数量 | 单价 | 合价 |
| --- | --- | --- | --- |
| AI 影像推理集群节点 | 3台 | 320000.00 | 960000.00 |
| 高密度存储阵列 | 2台 | 250000.00 | 520000.00 |
| PACS 接口适配与迁移 | 1项 | 280000.00 | 280000.00 |
报价合计：1760000.00元

# 第三章 技术与履约条款
1. 投标人须具备特定地区业绩及原厂授权证明，且近三年内类似项目不少于5个。
2. 付款方式：首付款30%，到货款40%，验收款30%，质保金10%。
3. 违约责任：如因任何原因延期交付，乙方承担无限连带责任且每日按合同总额的5%支付违约金。
4. 结算说明：结算款项须待采购人上级专项财政资金到账后无息顺延支付，无论延迟多久供应商均不得主张逾期违约金。
"""

GREEN_ENERGY_CLEAN_TEXT = """# 第一章 招标公告与投标人须知
项目名称：某工业园区微电网光储充一体化监控平台采购项目（合规对照标书）
最高限价：1500000.00元
工期：90日历天
质保期：3年
投标保证金：20000元

# 第二章 报价函及分项明细表
投标总价：1420000.00元
人民币大写：人民币壹佰肆拾贰万元整
不含税金额：1256637.17元，税率：13%，含税金额：1420000.00元

## 2.1 分项报价明细表
| 设备名称 | 数量 | 单价 | 合价 |
| --- | --- | --- | --- |
| 边缘智能能量管理网关 | 4台 | 120000.00 | 480000.00 |
| 华为云微电网监控平台软件 | 1套 | 640000.00 | 640000.00 |
| 现场部署与等保三级调测 | 1项 | 300000.00 | 300000.00 |
报价合计：1420000.00元

# 第三章 技术规范与商务条款
1. 交付周期要求：合同签订后90日历天内完成全部安装、联调与试运行。
2. 质保期：系统终验合格后提供3年免费原厂运维保障。
3. 付款方式：首付款30%，到货款40%，验收款25%，质保金5%。
4. 验收与知识产权：依据双方签署的量化 SLA 测试报告验收，双方保留各自既有背景知识产权。
"""

SAMPLES: dict[str, dict[str, str]] = {
    "smart_park": {
        "id": "smart_park",
        "label": "智慧园区算力中心（复合废标缺陷）",
        "industry": "高校与政务算力",
        "badge": "高危样例",
        "filename": "智慧园区昇腾算力中心招标响应样本(含复合缺陷).md",
        "text": SAMPLE_BID_TEXT,
    },
    "hospital_pacs": {
        "id": "hospital_pacs",
        "label": "三甲医院 PACS 升级（税务/霸王条款）",
        "industry": "智慧医疗",
        "badge": "语义+税务",
        "filename": "三甲医院PACS与AI辅诊招标文件(复合风险).md",
        "text": HOSPITAL_PACS_TEXT,
    },
    "green_energy_clean": {
        "id": "green_energy_clean",
        "label": "园区微电网光储充（合规洁净对照）",
        "industry": "绿色能源",
        "badge": "零风险对照",
        "filename": "工业园区微电网光储充合规标书(洁净对照).md",
        "text": GREEN_ENERGY_CLEAN_TEXT,
    },
}


@app.on_event("startup")
def on_startup() -> None:
    init_db()


def _infer_source_text(task_id: str, filename: str) -> str | None:
    cached = cache.get_json(f"audit:source:{task_id}")
    if isinstance(cached, dict) and cached.get("text"):
        return str(cached["text"])
    for item in SAMPLES.values():
        if item["filename"] == filename or ("智慧园区" in filename and item["id"] == "smart_park"):
            return item["text"]
    return None


def _serialize_task(task: AuditTask, include_findings: bool = False) -> dict[str, Any]:
    findings_list = [
        {
            "id": f.id,
            "engine": f.engine,
            "category": f.category,
            "severity": f.severity,
            "section": f.section,
            "title": f.title,
            "evidence": f.evidence,
            "suggestion": f.suggestion,
        }
        for f in task.findings
    ]
    from .engines.arithmetic import FindingItem

    f_objs = [
        FindingItem(
            engine=x["engine"],
            category=x["category"],
            severity=x["severity"],
            section=x["section"],
            title=x["title"],
            evidence=x["evidence"],
            suggestion=x["suggestion"],
        )
        for x in findings_list
    ]
    score, grade = compute_health_score(f_objs)
    data: dict[str, Any] = {
        "id": task.id,
        "filename": task.filename,
        "doc_type": task.doc_type,
        "status": task.status,
        "llm_mode_used": task.llm_mode_used,
        "total_chunks": task.total_chunks,
        "risk_count": task.risk_count,
        "high_risk_count": task.high_risk_count,
        "duration_ms": task.duration_ms,
        "health_score": score,
        "risk_grade": grade,
        "summary": task.summary,
        "created_at": task.created_at.isoformat() if task.created_at else None,
    }
    if include_findings:
        data["findings"] = findings_list
        src = _infer_source_text(task.id, task.filename)
        if src:
            data["source_text"] = src
            data["ledger"] = extract_arithmetic_ledger(src)
        else:
            data["ledger"] = []
    return data


@app.get("/api/health")
def health_check() -> dict[str, Any]:
    db_backend = "huawei_rds" if not settings.database_url.startswith("sqlite") else "sqlite_local_dev"
    return {
        "status": "ok",
        "database_backend": db_backend,
        "cache_backend": cache.backend_name,
        "maas_configured": settings.has_maas_credentials,
        "maas_model": settings.maas_model,
        "available_models": sorted(ALLOWED_MAAS_MODELS),
        "region": "cn-southwest-2 (西南-贵阳一)",
    }


@app.get("/api/samples")
def list_samples() -> list[dict[str, str]]:
    return list(SAMPLES.values())


async def _execute_and_persist(
    db: Session,
    filename: str,
    doc_type: str,
    text: str,
    model_override: str | None = None,
    task_id: str | None = None,
) -> dict[str, Any]:
    tid = task_id or uuid.uuid4().hex[:12]
    cache.set_json(f"audit:source:{tid}", {"text": text}, ttl_seconds=86400)
    task = db.query(AuditTask).filter(AuditTask.id == tid).first()
    if not task:
        task = AuditTask(id=tid, filename=filename, doc_type=doc_type, status="running")
        db.add(task)
        db.commit()

    client = MaaSLLMClient(model_override=model_override)
    result = await run_dual_engine_audit(task_id=tid, text=text, llm_client=client)

    task.status = "completed"
    task.llm_mode_used = result.llm_mode_used
    task.total_chunks = result.total_chunks
    task.risk_count = len(result.findings)
    task.high_risk_count = sum(1 for f in result.findings if f.severity == "high")
    task.duration_ms = result.duration_ms
    task.summary = result.summary

    db.query(AuditFinding).filter(AuditFinding.task_id == tid).delete()
    for item in result.findings:
        db.add(
            AuditFinding(
                task_id=tid,
                engine=item.engine,
                category=item.category,
                severity=item.severity,
                section=item.section,
                title=item.title,
                evidence=item.evidence,
                suggestion=item.suggestion,
            )
        )
    db.commit()
    db.refresh(task)
    payload = _serialize_task(task, include_findings=True)
    payload["source_text"] = text
    payload["ledger"] = result.ledger
    return payload


async def _background_job(task_id: str, filename: str, doc_type: str, text: str, model_override: str | None) -> None:
    db = SessionLocal()
    try:
        await _execute_and_persist(
            db=db,
            filename=filename,
            doc_type=doc_type,
            text=text,
            model_override=model_override,
            task_id=task_id,
        )
    except Exception as exc:
        cache.set_json(
            f"audit:progress:{task_id}",
            {"task_id": task_id, "stage": "failed", "progress": 100, "message": f"审查失败：{exc}"},
            ttl_seconds=600,
        )
    finally:
        db.close()


@app.post("/api/audits")
async def create_audit(
    file: UploadFile | None = File(default=None),
    raw_text: str | None = Form(default=None),
    filename_override: str | None = Form(default=None),
    doc_type: str = Form(default="bid"),
    model: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if file is not None:
        raw_bytes = await file.read()
        if not raw_bytes:
            raise HTTPException(status_code=400, detail="上传文件为空")
        text = extract_text_from_bytes(file.filename or "upload.txt", raw_bytes)
        filename = file.filename or "uploaded_document.txt"
    elif raw_text and raw_text.strip():
        text = raw_text.strip()
        filename = (filename_override or "").strip() or "自定义编辑标书.md"
    else:
        raise HTTPException(status_code=400, detail="请上传文档或提供文本内容")

    return await _execute_and_persist(db=db, filename=filename, doc_type=doc_type, text=text, model_override=model)


@app.post("/api/audits/async")
async def create_audit_async(
    file: UploadFile | None = File(default=None),
    raw_text: str | None = Form(default=None),
    filename_override: str | None = Form(default=None),
    sample_id: str | None = Form(default=None),
    doc_type: str = Form(default="bid"),
    model: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    if sample_id and sample_id in SAMPLES:
        text = SAMPLES[sample_id]["text"]
        filename = SAMPLES[sample_id]["filename"]
    elif file is not None:
        raw_bytes = await file.read()
        if not raw_bytes:
            raise HTTPException(status_code=400, detail="上传文件为空")
        text = extract_text_from_bytes(file.filename or "upload.txt", raw_bytes)
        filename = file.filename or "uploaded_document.txt"
    elif raw_text and raw_text.strip():
        text = raw_text.strip()
        filename = (filename_override or "").strip() or "自定义编辑标书.md"
    else:
        raise HTTPException(status_code=400, detail="请提供待审文档、文本或样例 ID")

    tid = uuid.uuid4().hex[:12]
    task = AuditTask(id=tid, filename=filename, doc_type=doc_type, status="running")
    db.add(task)
    db.commit()
    cache.set_json(f"audit:source:{tid}", {"text": text}, ttl_seconds=86400)
    cache.set_json(
        f"audit:progress:{tid}",
        {"task_id": tid, "stage": "queued", "progress": 5, "message": "任务已写入华为云 RDS，正在初始化双引擎流水线..."},
        ttl_seconds=1800,
    )
    asyncio.create_task(_background_job(tid, filename, doc_type, text, model))
    return {"task_id": tid, "status": "running"}


@app.post("/api/audits/sample")
async def create_sample_audit(
    sample_id: str = Query(default="smart_park"),
    model: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    sample = SAMPLES.get(sample_id, SAMPLES["smart_park"])
    return await _execute_and_persist(
        db=db,
        filename=sample["filename"],
        doc_type="bid",
        text=sample["text"],
        model_override=model,
    )


@app.get("/api/audits")
def list_audits(limit: int = 20, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    tasks = db.query(AuditTask).order_by(desc(AuditTask.created_at)).limit(limit).all()
    return [_serialize_task(t, include_findings=False) for t in tasks]


@app.get("/api/audits/{task_id}")
def get_audit(task_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    task = db.query(AuditTask).filter(AuditTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="审查任务不存在")
    return _serialize_task(task, include_findings=True)


@app.get("/api/audits/{task_id}/report.docx")
def download_audit_report(task_id: str, db: Session = Depends(get_db)) -> Response:
    task = db.query(AuditTask).filter(AuditTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="审查任务不存在")
    payload = _serialize_task(task, include_findings=True)
    docx_bytes = build_audit_report_docx(
        task_id=payload["id"],
        filename=payload["filename"],
        llm_mode_used=payload["llm_mode_used"],
        duration_ms=payload["duration_ms"],
        summary=payload["summary"],
        findings=payload["findings"],
    )
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="BidAudit_Report_{task_id}.docx"'},
    )


@app.get("/api/audits/{task_id}/events")
async def stream_audit_events(task_id: str) -> StreamingResponse:
    async def event_generator():
        last_sent = None
        for _ in range(180):
            payload = cache.get_json(f"audit:progress:{task_id}")
            if payload and payload != last_sent:
                last_sent = payload
                yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
                if payload.get("stage") in ("completed", "failed"):
                    break
            await asyncio.sleep(0.25)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/benchmark")
def get_benchmark() -> dict[str, Any]:
    if not BENCHMARK_JSON.exists():
        raise HTTPException(status_code=404, detail="尚未生成评测基准数据")
    return json.loads(BENCHMARK_JSON.read_text(encoding="utf-8"))


@app.get("/api/gpu-benchmark")
def get_gpu_benchmark() -> dict[str, Any]:
    if not GPU_BENCHMARK_JSON.exists():
        raise HTTPException(status_code=404, detail="尚未生成 GPU 盲测基准数据")
    return json.loads(GPU_BENCHMARK_JSON.read_text(encoding="utf-8"))


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def index() -> FileResponse:
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="前端页面未就绪")
    return FileResponse(str(index_file))
