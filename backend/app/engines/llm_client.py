from __future__ import annotations

import hashlib
import json
import re
from typing import Any

import httpx

from ..cache import cache
from ..config import settings
from .arithmetic import FindingItem
from .parser import DocumentChunk


_SEMANTIC_FALLBACK_PATTERNS: list[tuple[str, str, re.Pattern[str], str]] = [
    (
        "隐含资质门槛风险",
        "medium",
        re.compile(r"(?:须具备.{0,24}(?:原厂授权|特定地区业绩|本地化服务机构)|近三年内.{0,18}类似项目不少于\d+个)"),
        "核查该资质要求是否满足供应链实际条件，如非核心技术必需且涉嫌区域/原厂壁垒，可在答疑期提出异议。",
    ),
    (
        "知识产权与保密模糊风险",
        "medium",
        re.compile(r"(?:全部知识产权无条件归甲方所有|包括但不限于背景知识产权|永久不可撤销转让)"),
        "建议区分“项目新产生知识产权”与“乙方原有背景知识产权”，防止核心底层代码权属受损。",
    ),
    (
        "单方验收标准主观风险",
        "medium",
        re.compile(r"(?:以甲方主观满意为准|验收标准由采购人另行口头通知|无限期免费配合整改)"),
        "要求将验收标准量化为可测试指标（SLA/测试报告），避免无限期拖延验收和回款。",
    ),
]

ALLOWED_MAAS_MODELS = {
    "openpangu-2.1-pro",
    "deepseek-v4.1-flash-1017",
    "glm-5.3",
    "openpangu-2.0-flash",
}

# Reusable keep-alive HTTP connection pool to eliminate repeated TLS handshakes
_SHARED_HTTP_CLIENT: httpx.AsyncClient | None = None


def _get_http_client() -> httpx.AsyncClient:
    global _SHARED_HTTP_CLIENT
    if _SHARED_HTTP_CLIENT is None or _SHARED_HTTP_CLIENT.is_closed:
        _SHARED_HTTP_CLIENT = httpx.AsyncClient(
            timeout=httpx.Timeout(30.0, connect=5.0),
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )
    return _SHARED_HTTP_CLIENT


def _model_extra_params(model: str) -> dict[str, Any]:
    """Disable hidden reasoning tokens where supported to achieve 3-4s latency & full JSON output."""
    if model in ("openpangu-2.1-pro", "openpangu-2.0-flash"):
        return {"chat_template_kwargs": {"thinking": False}, "max_tokens": 700}
    if model == "deepseek-v4.1-flash-1017":
        return {"thinking": {"type": "disabled"}, "max_tokens": 700}
    if model == "glm-5.3":
        # GLM-5.3 emits reasoning tokens before content; allocate headroom so content is never truncated
        return {"max_tokens": 2200}
    return {"max_tokens": 700}


class MaaSLLMClient:
    """Huawei Cloud ModelArts Studio (MaaS) fast async client with connection pooling & DCS Redis semantic cache."""

    def __init__(self, model_override: str | None = None) -> None:
        self.api_base = settings.maas_api_base.rstrip("/")
        self.api_key = settings.maas_api_key
        self._force_offline = (model_override == "offline")
        if model_override and model_override in ALLOWED_MAAS_MODELS:
            self.model = model_override
        else:
            self.model = settings.maas_model
        self.cache_hit = False

    @property
    def active_mode(self) -> str:
        if self._force_offline or settings.llm_mode == "offline":
            return "offline_fallback"
        if settings.has_maas_credentials:
            suffix = " (DCS缓存命中)" if self.cache_hit else ""
            return f"huawei_maas:{self.model}{suffix}"
        return "offline_fallback"

    async def analyze_chunk(self, chunk: DocumentChunk) -> list[FindingItem]:
        if not self._force_offline and settings.llm_mode != "offline" and settings.has_maas_credentials:
            cache_key = (
                f"audit:semcache:v2:{self.model}:"
                + hashlib.sha256(f"{chunk.section}\n{chunk.content}".encode("utf-8")).hexdigest()[:24]
            )
            cached = cache.get_json(cache_key)
            if isinstance(cached, list):
                self.cache_hit = True
                return [FindingItem(**item) for item in cached]
            try:
                items = await self._call_maas(chunk)
                cache.set_json(cache_key, [x.__dict__ for x in items], ttl_seconds=21600)
                return items
            except Exception:
                return self._fallback_analyze(chunk)
        return self._fallback_analyze(chunk)

    async def _call_maas(self, chunk: DocumentChunk) -> list[FindingItem]:
        prompt = (
            "你是资深招投标与合同风控审查专家。请审查以下招标/合同条款，仅提取确实存在的**非结构化语义风险**"
            "（如：特定地区/原厂授权排他性壁垒、甲方主观满意验收、无限期免费整改、背景知识产权无偿归甲方、无息无限期顺延付款、无限连带责任等）。\n"
            "注意：纯算术/金额/工期数字比对已由确定性引擎处理，请勿重复输出纯算术错误；若是完全公平合规的标准条款必须返回空数组 []。\n"
            '严格只输出合法 JSON 数组，每项含 category, severity("high"|"medium"|"low"), section, title, evidence, suggestion。\n\n'
            f"章节：{chunk.section}\n正文：\n{chunk.content}"
        )
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
            **_model_extra_params(self.model),
        }
        client = _get_http_client()
        resp = await client.post(f"{self.api_base}/chat/completions", headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
        raw_content = data["choices"][0]["message"].get("content") or ""
        items: list[dict[str, Any]] = []
        match = re.search(r"\[[\s\S]*\]", raw_content)
        if match:
            try:
                parsed = json.loads(match.group(0))
                if isinstance(parsed, list):
                    items = parsed
            except Exception:
                items = []
        if not items:
            for obj_m in re.finditer(r"\{[^{}]+\}", raw_content):
                try:
                    obj = json.loads(obj_m.group(0))
                    if isinstance(obj, dict) and obj.get("title"):
                        items.append(obj)
                except Exception:
                    continue

        findings: list[FindingItem] = []
        for item in items:
            if not isinstance(item, dict) or not item.get("title"):
                continue
            sev = str(item.get("severity", "medium")).lower()
            if sev not in ("high", "medium", "low"):
                sev = "medium"
            findings.append(
                FindingItem(
                    engine="semantic",
                    category=str(item.get("category", "MaaS 语义风控")),
                    severity=sev,
                    section=str(item.get("section") or chunk.section),
                    title=str(item.get("title", "语义风险项")),
                    evidence=str(item.get("evidence", "")),
                    suggestion=str(item.get("suggestion", "")),
                )
            )
        return findings

    def _fallback_analyze(self, chunk: DocumentChunk) -> list[FindingItem]:
        findings: list[FindingItem] = []
        for title, severity, pattern, suggestion in _SEMANTIC_FALLBACK_PATTERNS:
            m = pattern.search(chunk.content)
            if m:
                findings.append(
                    FindingItem(
                        engine="semantic",
                        category="语义条款风险",
                        severity=severity,
                        section=chunk.section,
                        title=title,
                        evidence=f"章节「{chunk.section}」原文：「{m.group(0)}」",
                        suggestion=suggestion,
                    )
                )
        return findings
