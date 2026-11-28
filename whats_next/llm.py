"""Optional, pluggable language-model interface. DISABLED by default.

Role (blueprint section 17): the LLM may help with interpretation, candidate
suggestions, and wording of explanations. It NEVER sets scores or ranks:
the structured engine does that. If the LLM is off or fails, What's Next
works exactly the same.

Configuration (environment only, never committed):
  WHATSNEXT_LLM_ENABLED=true
  WHATSNEXT_LLM_API_KEY=...            # read from env only
  WHATSNEXT_LLM_BASE_URL=https://api.openai.com/v1   # any OpenAI-compatible API
  WHATSNEXT_LLM_MODEL=gpt-4o-mini
"""

from __future__ import annotations

from typing import Protocol

from .config import Settings, get_settings


class LLMProvider(Protocol):
    name: str

    @property
    def enabled(self) -> bool: ...

    def commentary(self, scenario_text: str, summary: str) -> str | None: ...


class NullProvider:
    name = "none"

    @property
    def enabled(self) -> bool:
        return False

    def commentary(self, scenario_text: str, summary: str) -> str | None:
        return None


class OpenAICompatibleProvider:
    name = "openai-compatible"

    def __init__(self, api_key: str, base_url: str, model: str, timeout: float = 20.0):
        self._api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    @property
    def enabled(self) -> bool:
        return bool(self._api_key)

    def commentary(self, scenario_text: str, summary: str) -> str | None:
        import httpx  # imported lazily: only needed when the LLM is on

        prompt = (
            "You are the narration layer of a behavioral prediction engine. The ranking below was "
            "computed by a structured rule engine; do not change the order or the numbers. In 3 short "
            "sentences, explain the top prediction in plain language and name one piece of missing "
            "information that would most change it.\n\n"
            f"Scenario: {scenario_text}\n\nEngine output:\n{summary}"
        )
        try:
            resp = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={"model": self.model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.3},
                timeout=self.timeout,
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"].strip()
        except Exception:  # never let the narration layer break a prediction
            return None


def get_provider(settings: Settings | None = None) -> LLMProvider:
    settings = settings or get_settings()
    if settings.llm_enabled and settings.llm_api_key:
        return OpenAICompatibleProvider(settings.llm_api_key, settings.llm_base_url, settings.llm_model)
    return NullProvider()
