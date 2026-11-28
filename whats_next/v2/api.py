"""V2 REST API (mounted under /api/v2 and /api/legal)."""

from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, HTTPException

from ..db import Database
from ..engines.accuracy import AccuracyLab
from ..engines.character import CharacterRepository
from ..schemas import Character, Horizon
from . import V2_ENGINE_VERSION, history
from .categories import CATEGORIES, OTHER, outcome_keys, public_meta
from .dashboard import calibration_lookup, dashboard
from .engines import behavioral_engine, historical_engine, sequential_engine
from .forecast import assemble, run_engines
from .learning import analyze, tune
from .legal import ConsentStore, documents
from .profiles import PROFILES
from .schemas import ConsentIn, ForecastIn, SealedOutcomeIn, SealForecastIn, SelfPredictIn, TreeIn, WeightsIn
from .sealed import SealedStore
from .selfpredict import option_keys, predict_self
from .tree import build_tree
from .weights import ALL_ENGINES, WeightRepository


class V2Service:
    def __init__(self, db: Database, characters: CharacterRepository):
        self.db = db
        self.characters = characters
        self.weights = WeightRepository(db)
        self.sealed = SealedStore(db)
        self.consents = ConsentStore(db)

    def _chars(self, ids: list[int]) -> list[Character]:
        out = []
        for cid in dict.fromkeys(ids):
            c = self.characters.get(cid)
            if not c:
                raise HTTPException(404, f"Character {cid} not found")
            out.append(c)
        return out

    def _cfg(self, version: str | None) -> dict:
        if version:
            row = self.weights.get(version)
            if not row:
                raise HTTPException(404, f"Unknown weights version {version}")
            return row
        return self.weights.active()

    def app_counts(self, category: str) -> dict[str, int]:
        c: Counter = Counter()
        for r in self.sealed.all_raw():
            if r["kind"] == "forecast" and r["category"] == category and r["outcome"]:
                c[r["outcome"]["actual_key"]] += 1
        return dict(c)

    def forecast(self, req: ForecastIn) -> dict:
        chars = self._chars(req.character_ids)
        for cid in req.profile_overrides:
            if cid not in req.character_ids:
                raise HTTPException(422, f"profile override for character {cid} who is not in character_ids")
        row = self._cfg(req.weights_version)
        cfg = row["config"]
        engines = run_engines(req, chars, cfg, self.app_counts(req.category))

        def recompute(nr: ForecastIn) -> dict:
            e = dict(engines)
            if nr.stages != req.stages:
                e["historical"] = historical_engine(nr.category, nr.stages, nr.question, cfg)
                e["sequential"] = sequential_engine(nr.category, nr.stages, cfg)
            if nr.profile_overrides != req.profile_overrides:
                e["behavioral"] = behavioral_engine(nr.category, nr.question, chars, nr.horizon, cfg, nr.profile_overrides)
            return assemble(nr, chars, row, e, with_changes=False)

        return assemble(req, chars, row, engines, calibration_lookup(self.sealed), True, recompute)


def build_router(db: Database, characters: CharacterRepository, lab: AccuracyLab) -> APIRouter:
    svc = V2Service(db, characters)
    r = APIRouter()

    @r.get("/api/v2/meta")
    def meta() -> dict:
        return {
            "engine_version": V2_ENGINE_VERSION,
            "weights_version": svc.weights.active()["version"],
            "categories": public_meta(),
            "profiles": PROFILES,
            "engines": ALL_ENGINES,
            "horizons": [h.value for h in Horizon],
            "history_dataset": {k: v for k, v in history.load_dataset().items() if k in ("dataset", "version", "status", "notes")}
                               | {"cases": len(history.cases())},
            "probability_kinds": {"measured": "Frequency observed in this app's own resolved outcomes (n shown).",
                                  "experimental": "Hand-set rule, small seed sample, or untested estimate. Not a validated frequency."},
        }

    # ---- History Loop -----------------------------------------------------
    @r.get("/api/v2/history/cases")
    def history_cases(category: str | None = None) -> dict:
        d = history.load_dataset()
        return {"status": d["status"], "notes": d["notes"], "cases": history.cases(category), "research_notes": d.get("research_notes", [])}

    @r.post("/api/v2/history/match")
    def history_match(req: ForecastIn) -> dict:
        return {"category": req.category, "stages": req.stages,
                "matches": history.match(req.category, req.stages, req.question),
                "min_similarity_used": history.MIN_SIMILARITY, "dataset_status": history.load_dataset()["status"]}

    # ---- Forecast ----------------------------------------------------------
    @r.post("/api/v2/forecast")
    def forecast(req: ForecastIn) -> dict:
        return svc.forecast(req)

    @r.post("/api/v2/tree")
    def tree(req: TreeIn) -> dict:
        try:
            return build_tree(req.category, req.stages, req.depth, req.branching, req.decision)
        except KeyError:
            raise HTTPException(404, f"Unknown decision variable {req.decision}")

    # ---- Sealed predictions ------------------------------------------------
    @r.post("/api/v2/sealed", status_code=201)
    def seal_forecast(req: SealForecastIn) -> dict:
        result = svc.forecast(req)
        result.pop("calibration_note", None)
        try:
            return svc.sealed.seal("forecast", req.category, req.title or req.question[:200], result,
                                   result["weights_version"], V2_ENGINE_VERSION, req.horizon.value, req.expires_at)
        except ValueError as e:
            raise HTTPException(422, str(e))

    @r.get("/api/v2/sealed")
    def list_sealed() -> list[dict]:
        return svc.sealed.list()

    @r.get("/api/v2/sealed/due")
    def due() -> list[dict]:
        return svc.sealed.due()

    @r.get("/api/v2/sealed/chain")
    def chain() -> dict:
        return svc.sealed.verify_chain()

    @r.get("/api/v2/sealed/{sealed_id}")
    def get_sealed(sealed_id: int) -> dict:
        s = svc.sealed.get(sealed_id)
        if not s:
            raise HTTPException(404, "Sealed prediction not found")
        return s

    @r.get("/api/v2/sealed/{sealed_id}/verify")
    def verify(sealed_id: int) -> dict:
        try:
            return svc.sealed.verify(sealed_id)
        except KeyError:
            raise HTTPException(404, "Sealed prediction not found")

    @r.put("/api/v2/sealed/{sealed_id}")
    @r.patch("/api/v2/sealed/{sealed_id}")
    @r.delete("/api/v2/sealed/{sealed_id}")
    def no_edits(sealed_id: int) -> None:
        raise HTTPException(405, "Sealed predictions are append-only: they cannot be edited or deleted.")

    @r.post("/api/v2/sealed/{sealed_id}/outcome")
    def record(sealed_id: int, body: SealedOutcomeIn) -> dict:
        rec = svc.sealed.raw(sealed_id)
        if rec is None:
            raise HTTPException(404, "Sealed prediction not found")
        if rec["kind"] == "forecast":
            valid = outcome_keys(rec["category"])
        else:
            valid = [o["key"] for o in rec["payload"]["public"]["options"]]
        try:
            res = svc.sealed.record_outcome(sealed_id, body.actual_key, valid, body.notes, body.overlooked)
        except FileExistsError:
            raise HTTPException(409, "Outcome already recorded (append-only)")
        except ValueError as e:
            raise HTTPException(422, str(e))
        res["analysis"] = analyze(svc.sealed, sealed_id)
        return res

    @r.get("/api/v2/sealed/{sealed_id}/analysis")
    def analysis(sealed_id: int) -> dict:
        try:
            return analyze(svc.sealed, sealed_id)
        except KeyError:
            raise HTTPException(404, "Sealed prediction not found")
        except ValueError as e:
            raise HTTPException(409, str(e))

    # ---- Predict Yourself --------------------------------------------------
    @r.post("/api/v2/self/predict", status_code=201)
    def self_predict(req: SelfPredictIn) -> dict:
        ch = None
        if req.character_id is not None:
            ch = characters.get(req.character_id)
            if not ch:
                raise HTTPException(404, "Character not found")
        past: Counter = Counter()
        for rec in svc.sealed.all_raw():
            if rec["kind"] != "self" or not rec["outcome"]:
                continue
            if rec["payload"]["public"].get("character_id") != req.character_id:
                continue
            chosen = next((o for o in rec["payload"]["public"]["options"] if o["key"] == rec["outcome"]["actual_key"]), None)
            if chosen and chosen.get("kind"):
                past[chosen["kind"]] += 1
        payload = predict_self(req, ch, past)
        try:
            return svc.sealed.seal("self", "self", req.question[:200], payload, "self-0.1", V2_ENGINE_VERSION,
                                   "next_week", req.expires_at, blind=req.blind) | {}
        except ValueError as e:
            raise HTTPException(422, str(e))

    # ---- Accuracy / calibration -------------------------------------------
    @r.get("/api/v2/accuracy")
    def accuracy() -> dict:
        return dashboard(svc.sealed, lab.stats())

    # ---- Weights & learning ------------------------------------------------
    @r.get("/api/v2/weights")
    def get_weights() -> dict:
        return {"active": svc.weights.active(), "history": svc.weights.history()}

    @r.post("/api/v2/weights", status_code=201)
    def add_weights(body: WeightsIn) -> dict:
        try:
            return svc.weights.add(body.config, "manual", "manual", svc.weights.active()["version"], {"note": body.note or ""})
        except ValueError as e:
            raise HTTPException(422, str(e))

    @r.post("/api/v2/learning/tune")
    def learning_tune() -> dict:
        return tune(svc.sealed, svc.weights)

    # ---- Legal consent -----------------------------------------------------
    @r.get("/api/legal")
    def legal_docs() -> list[dict]:
        return documents()

    @r.post("/api/legal/accept", status_code=201)
    def legal_accept(body: ConsentIn) -> dict:
        try:
            return svc.consents.accept(body.client_id, body.document, body.version)
        except KeyError:
            raise HTTPException(404, "Unknown document")
        except ValueError as e:
            raise HTTPException(409, str(e))

    @r.get("/api/legal/status/{client_id}")
    def legal_status(client_id: str) -> dict:
        return svc.consents.status(client_id)

    r.svc = svc  # type: ignore[attr-defined]
    return r


__all__ = ["build_router", "OTHER", "CATEGORIES", "option_keys"]
