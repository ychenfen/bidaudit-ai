from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables."""

    maas_api_base: str = os.getenv("MAAS_API_BASE", "https://api.modelarts-maas.com/v1")
    maas_api_key: str = os.getenv("MAAS_API_KEY", "")
    maas_model: str = os.getenv("MAAS_MODEL", "DeepSeek-V3")
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./bidaudit.db")
    redis_url: str = os.getenv("REDIS_URL", "")
    llm_mode: str = os.getenv("LLM_MODE", "auto")

    @property
    def has_maas_credentials(self) -> bool:
        key = self.maas_api_key.strip()
        return bool(key) and key != "REDACTED_REPLACE_LOCALLY"


settings = Settings()
