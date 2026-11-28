"""Runtime configuration. Everything comes from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass

ENGINE_VERSION = "0.1.0-rules"


def _flag(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    db_path: str
    seed_on_start: bool
    llm_enabled: bool
    llm_api_key: str | None
    llm_base_url: str
    llm_model: str


def get_settings() -> Settings:
    return Settings(
        db_path=os.getenv("WHATSNEXT_DB", "whats_next.db"),
        seed_on_start=_flag("WHATSNEXT_SEED", True),
        llm_enabled=_flag("WHATSNEXT_LLM_ENABLED", False),
        llm_api_key=os.getenv("WHATSNEXT_LLM_API_KEY") or None,
        llm_base_url=os.getenv("WHATSNEXT_LLM_BASE_URL", "https://api.openai.com/v1"),
        llm_model=os.getenv("WHATSNEXT_LLM_MODEL", "gpt-4o-mini"),
    )
