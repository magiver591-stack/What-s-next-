import os
import tempfile

# Keep the module-level app away from any real database during tests.
os.environ.setdefault("WHATSNEXT_DB", os.path.join(tempfile.mkdtemp(), "import.db"))
os.environ["WHATSNEXT_LLM_ENABLED"] = "false"

import pytest
from fastapi.testclient import TestClient

from whats_next.config import Settings
from whats_next.db import Database
from whats_next.main import create_app
from whats_next.schemas import Character, CharacterIn, Resources, Traits
from whats_next.seed import SAMPLES


def make_settings(path: str, seed: bool = True) -> Settings:
    return Settings(db_path=path, seed_on_start=seed, llm_enabled=False, llm_api_key=None,
                    llm_base_url="http://localhost", llm_model="none")


@pytest.fixture
def db(tmp_path):
    return Database(str(tmp_path / "test.db"))


@pytest.fixture
def client(tmp_path):
    app = create_app(make_settings(str(tmp_path / "api.db")))
    return TestClient(app)


def as_character(profile: CharacterIn, cid: int = 1) -> Character:
    return Character(**profile.model_dump(), id=cid, created_at="t", updated_at="t")


@pytest.fixture
def nova() -> Character:
    return as_character(SAMPLES[0], 1)


@pytest.fixture
def theo() -> Character:
    return as_character(SAMPLES[1], 2)


@pytest.fixture
def blank() -> Character:
    return as_character(CharacterIn(name="Blank"), 9)


@pytest.fixture
def make_character():
    def _make(cid=5, **traits):
        res = traits.pop("resources", {})
        extra = traits.pop("extra", {})
        return as_character(CharacterIn(name=f"C{cid}", traits=Traits(**traits), resources=Resources(**res), **extra), cid)
    return _make
