from __future__ import annotations

import json
import time
from typing import Any

from .config import settings

try:
    import redis  # type: ignore
except ImportError:  # pragma: no cover
    redis = None


class CacheClient:
    """Huawei Cloud DCS Redis wrapper with in-memory TTL fallback for local dev."""

    def __init__(self, redis_url: str) -> None:
        self._memory: dict[str, tuple[float, str]] = {}
        self._redis = None
        if redis_url and redis is not None:
            try:
                client = redis.Redis.from_url(redis_url, decode_responses=True, socket_timeout=1.5)
                client.ping()
                self._redis = client
            except Exception:
                self._redis = None

    @property
    def backend_name(self) -> str:
        return "huawei_dcs_redis" if self._redis is not None else "local_memory_fallback"

    def set_json(self, key: str, value: Any, ttl_seconds: int = 3600) -> None:
        payload = json.dumps(value, ensure_ascii=False)
        if self._redis is not None:
            self._redis.setex(key, ttl_seconds, payload)
            return
        self._memory[key] = (time.time() + ttl_seconds, payload)

    def get_json(self, key: str) -> Any | None:
        if self._redis is not None:
            raw = self._redis.get(key)
            return json.loads(raw) if raw else None
        entry = self._memory.get(key)
        if not entry:
            return None
        expires_at, payload = entry
        if time.time() > expires_at:
            self._memory.pop(key, None)
            return None
        return json.loads(payload)


cache = CacheClient(settings.redis_url)
