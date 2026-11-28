"""FastAPI application: REST API + the single-page lab UI.

Run:  uvicorn whats_next.main:app --reload
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .config import ENGINE_VERSION, Settings, get_settings
from .db import Database
from .engines.accuracy import AccuracyLab
from .engines.actions import LIBRARY
from .engines.behavior import UNFORESEEN_KEY, predict_for_character
from .engines.character import CharacterRepository, unknown_fields
from .engines.scenario import build_context
from .llm import LLMProvider, get_provider
from .schemas import (
    RESOURCE_NAMES,
    TRAIT_NAMES,
    Character,
    CharacterIn,
    Constraint,
    Horizon,
    OutcomeIn,
    PredictionResponse,
    ScenarioIn,
)
from .seed import seed
from .v2 import V2_ENGINE_VERSION
from .v2.api import build_router

STATIC = Path(__file__).parent / "static"
FRONTEND_DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"


def create_app(settings: Settings | None = None, llm: LLMProvider | None = None) -> FastAPI:
    settings = settings or get_settings()
    db = Database(settings.db_path)
    if settings.seed_on_start:
        seed(db)
    characters = CharacterRepository(db)
    lab = AccuracyLab(db)
    provider = llm or get_provider(settings)

    app = FastAPI(title="What's Next", version=__version__, description="Predictive intelligence lab (Phase 1 engine + V2 MVP)")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "engine_version": ENGINE_VERSION, "v2_engine_version": V2_ENGINE_VERSION}

    @app.get("/api/meta")
    def meta() -> dict:
        return {
            "app_version": __version__,
            "engine_version": ENGINE_VERSION,
            "traits": TRAIT_NAMES,
            "resources": RESOURCE_NAMES,
            "horizons": [h.value for h in Horizon],
            "constraints": [c.value for c in Constraint],
            "actions": [{"key": a.key, "label": a.label} for a in LIBRARY],
            "llm": {"enabled": provider.enabled, "provider": provider.name},
        }

    # ---- Character Engine -------------------------------------------------
    @app.get("/api/characters", response_model=list[Character])
    def list_characters() -> list[Character]:
        return characters.list()

    @app.post("/api/characters", response_model=Character, status_code=201)
    def create_character(profile: CharacterIn) -> Character:
        return characters.create(profile)

    @app.get("/api/characters/{character_id}", response_model=Character)
    def get_character(character_id: int) -> Character:
        c = characters.get(character_id)
        if not c:
            raise HTTPException(404, "Character not found")
        return c

    @app.get("/api/characters/{character_id}/unknowns")
    def character_unknowns(character_id: int) -> dict:
        c = get_character(character_id)
        return {"character_id": c.id, "completeness": c.completeness, "unknown": unknown_fields(c)}

    @app.put("/api/characters/{character_id}", response_model=Character)
    def update_character(character_id: int, profile: CharacterIn) -> Character:
        c = characters.update(character_id, profile)
        if not c:
            raise HTTPException(404, "Character not found")
        return c

    @app.delete("/api/characters/{character_id}", status_code=204)
    def delete_character(character_id: int) -> None:
        if not characters.delete(character_id):
            raise HTTPException(404, "Character not found")

    # ---- Scenario + Prediction Engine --------------------------------------
    @app.post("/api/predict", response_model=PredictionResponse)
    def predict(scenario: ScenarioIn) -> PredictionResponse:
        involved: list[Character] = []
        for cid in dict.fromkeys(scenario.character_ids):
            c = characters.get(cid)
            if not c:
                raise HTTPException(404, f"Character {cid} not found")
            involved.append(c)
        ctx = build_context(scenario, involved)
        results = [predict_for_character(c, ctx) for c in involved]

        scenario_id = None
        if scenario.save:
            snapshots = {c.id: c.model_dump(mode="json") for c in involved}
            scenario_id, ids = lab.save(scenario, results, snapshots)
            for r in results:
                r.prediction_id = ids[r.character_id]

        commentary = None
        if provider.enabled and results:
            top = results[0]
            summary = "\n".join(f"{r.label}: {r.probability:.0%}" for r in top.ranked[:5])
            commentary = provider.commentary(scenario.description, summary)

        return PredictionResponse(
            engine_version=ENGINE_VERSION,
            scenario_id=scenario_id,
            predictions=results,
            llm_used=commentary is not None,
            llm_commentary=commentary,
        )

    # ---- Accuracy Lab -------------------------------------------------------
    @app.get("/api/predictions")
    def list_predictions() -> list[dict]:
        return lab.list()

    @app.get("/api/predictions/{prediction_id}")
    def get_prediction(prediction_id: int) -> dict:
        p = lab.get(prediction_id)
        if not p:
            raise HTTPException(404, "Prediction not found")
        return p

    @app.post("/api/predictions/{prediction_id}/outcome")
    def record_outcome(prediction_id: int, outcome: OutcomeIn) -> dict:
        try:
            result = lab.record_outcome(prediction_id, outcome)
        except KeyError:
            raise HTTPException(404, "Prediction not found")
        except FileExistsError:
            raise HTTPException(409, "Outcome already recorded for this prediction")
        except ValueError as e:
            raise HTTPException(422, str(e))
        if outcome.apply_to_profile and outcome.actual_key != UNFORESEEN_KEY and result["character_id"]:
            memory = lab.memory_for(prediction_id, outcome.actual_key)
            if memory:
                characters.append_outcome(result["character_id"], memory)
        return result

    @app.get("/api/accuracy")
    def accuracy() -> dict:
        return lab.stats()

    # ---- V2 ---------------------------------------------------------------
    router = build_router(db, characters, lab)
    app.include_router(router)
    app.state.v2 = router.svc  # type: ignore[attr-defined]

    # Built React app (npm run build in frontend/) is served at /app when present.
    if FRONTEND_DIST.is_dir():
        app.mount("/app", StaticFiles(directory=FRONTEND_DIST, html=True), name="app")

    return app


app = create_app()
