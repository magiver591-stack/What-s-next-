from fastapi.testclient import TestClient

from whats_next.llm import NullProvider, OpenAICompatibleProvider, get_provider
from whats_next.main import create_app
from tests.conftest import make_settings


def test_disabled_by_default(monkeypatch):
    monkeypatch.delenv("WHATSNEXT_LLM_ENABLED", raising=False)
    monkeypatch.delenv("WHATSNEXT_LLM_API_KEY", raising=False)
    assert isinstance(get_provider(), NullProvider)


def test_enabled_needs_key(monkeypatch):
    monkeypatch.setenv("WHATSNEXT_LLM_ENABLED", "true")
    monkeypatch.delenv("WHATSNEXT_LLM_API_KEY", raising=False)
    assert isinstance(get_provider(), NullProvider)
    monkeypatch.setenv("WHATSNEXT_LLM_API_KEY", "test-key-not-real")
    assert isinstance(get_provider(), OpenAICompatibleProvider)


class FakeLLM:
    name = "fake"
    enabled = True

    def commentary(self, scenario_text, summary):
        return "narration only"


def test_llm_never_changes_ranking(tmp_path):
    body = {"description": "A sudden chance to quit and travel", "character_ids": [1], "horizon": "next_week"}
    plain = TestClient(create_app(make_settings(str(tmp_path / "a.db")))).post("/api/predict", json=body).json()
    with_llm = TestClient(create_app(make_settings(str(tmp_path / "b.db")), llm=FakeLLM())).post("/api/predict", json=body).json()
    assert with_llm["llm_used"] and with_llm["llm_commentary"] == "narration only"
    assert [r["key"] for r in plain["predictions"][0]["ranked"]] == [r["key"] for r in with_llm["predictions"][0]["ranked"]]
    assert plain["predictions"][0]["ranked"][0]["probability"] == with_llm["predictions"][0]["ranked"][0]["probability"]
