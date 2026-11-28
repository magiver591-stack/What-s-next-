from whats_next.v2.categories import OTHER
from whats_next.v2.engines import combine, statistical_engine, uniform
from whats_next.v2.weights import DEFAULT_CONFIG

BIZ = {"question": "Will the camera maker survive the shift to phones?", "category": "business",
       "stages": ["market_leadership", "disruptive_technology_emerges", "core_business_protected"], "character_ids": [1, 2]}


def test_three_outcomes_explained_and_labeled(client):
    d = client.post("/api/v2/forecast", json=BIZ).json()
    p = d["prediction"]
    assert set(p) == {"most_probable", "alternative", "unexpected_but_plausible"}
    keys = {p[r]["key"] for r in p}
    assert len(keys) == 3
    assert p["most_probable"]["probability"] >= p["alternative"]["probability"] >= p["unexpected_but_plausible"]["probability"]
    for r in p.values():
        assert r["explanation"] and r["probability_kind"] in {"measured", "experimental"}
    assert abs(sum(d["distribution"].values()) - 1) < 1e-4 and OTHER in d["distribution"]
    for e in ("historical", "sequential", "behavioral", "statistical", "combined"):
        eng = d["engines"][e]
        assert eng["probability_kind"] in {"measured", "experimental"}
        assert abs(sum(eng["distribution"].values()) - 1) < 1e-4
    # seed-only base rates must NOT be called measured
    assert d["engines"]["statistical"]["probability_kind"] == "experimental"
    assert d["weights_version"] == "v2.0.0-default"
    assert d["engines"]["historical"]["details"]["matches"][0]["sources"]


def test_contradicting_cases_surface(client):
    d = client.post("/api/v2/forecast", json=BIZ).json()
    hist = d["engines"]["historical"]["details"]
    assert hist["contradicting_cases"], "similar sequences with different outcomes must be shown"


def test_engines_abstain_without_evidence(client):
    d = client.post("/api/v2/forecast", json={"question": "Will my friend and I make up?", "category": "interpersonal"}).json()
    for e in ("historical", "sequential", "behavioral", "statistical"):
        assert d["engines"][e]["abstained"], e
        assert d["engines"][e]["reason"]
    assert d["confidence"]["level"] == "low"
    probs = [v for k, v in d["distribution"].items() if k != OTHER]
    assert max(probs) - min(probs) < 1e-6  # no evidence -> no invented precision


def test_unknown_detector_and_recalc(client):
    a = client.post("/api/v2/forecast", json=BIZ).json()
    missing = {m["key"] for m in a["unknown_variables"]["missing"]}
    assert {"cash_runway", "adapting_to_shift"} <= missing
    for m in a["unknown_variables"]["missing"]:
        assert m["question"] and m["why"] and m["basis"] == "not assumed"
    body = dict(BIZ, known_variables={"cash_runway": "under_6_months", "adapting_to_shift": "no"})
    b = client.post("/api/v2/forecast", json=body).json()
    assert b["unknown_variables"]["confidence_reduction"] < a["unknown_variables"]["confidence_reduction"]
    assert b["distribution"]["declines_or_fails"] > a["distribution"]["declines_or_fails"]
    assert {k["key"] for k in b["unknown_variables"]["known_facts"]} == {"cash_runway", "adapting_to_shift"}


def test_unknown_profile_flagged(client):
    d = client.post("/api/v2/forecast", json={"question": "Will they argue?", "category": "interpersonal",
                                              "stages": ["close_bond", "misunderstanding"], "character_ids": [3]}).json()
    assert any(m["type"] == "behavioral_profile" for m in d["unknown_variables"]["missing"])


def test_what_would_change(client):
    d = client.post("/api/v2/forecast", json=BIZ).json()
    ch = d["what_would_change"]
    assert 1 <= len(ch) <= 3
    for c in ch:
        assert c["change_type"] in {"real_world", "new_evidence", "user_action"}
        assert c["recalculated"]["most_probable"] and c["recalculated"]["probability_kind"] == "experimental"
        assert abs(sum(c["recalculated"]["distribution"].values()) - 1) < 1e-4
    # recalculation matches a direct forecast with the same change
    first = next((c for c in ch if "variable" in c["change"]), None)
    if first:
        kv = {first["change"]["variable"]: first["change"]["answer"]}
        direct = client.post("/api/v2/forecast", json=dict(BIZ, known_variables=kv)).json()
        assert direct["distribution"] == first["recalculated"]["distribution"]


def test_combine_is_pure_and_respects_weights():
    eng = {
        "a": {"abstained": False, "distribution": {"x": 0.9, "y": 0.05, OTHER: 0.05}},
        "b": {"abstained": False, "distribution": {"x": 0.05, "y": 0.9, OTHER: 0.05}},
    }
    # fake category with outcomes x,y via monkey: use real category by mapping
    from whats_next.v2 import categories
    categories.CATEGORIES["_t"] = {"outcomes": {"x": {}, "y": {}}, "variables": [], "stages": []}
    try:
        cfg = dict(DEFAULT_CONFIG, engine_weights={"a": 1.0, "b": 0.0})
        d1 = combine(eng, cfg, "_t")
        assert d1["x"] > 0.8
        cfg2 = dict(DEFAULT_CONFIG, engine_weights={"a": 0.0, "b": 1.0})
        assert combine(eng, cfg2, "_t")["y"] > 0.8
        assert combine(eng, cfg, "_t") == d1
        assert abs(sum(d1.values()) - 1) < 1e-6
    finally:
        del categories.CATEGORIES["_t"]


def test_statistical_measured_only_with_enough_app_data():
    s = statistical_engine("conflict", DEFAULT_CONFIG, {"escalation": 20, "stalemate": 15})
    assert s["probability_kind"] == "measured"
    s2 = statistical_engine("conflict", DEFAULT_CONFIG, {"escalation": 3})
    assert s2["probability_kind"] == "experimental"
    assert abs(sum(uniform("conflict", 0.05).values()) - 1) < 1e-6


def test_forecast_validation(client):
    assert client.post("/api/v2/forecast", json={"question": "x?", "category": "nope"}).status_code == 422
    assert client.post("/api/v2/forecast", json={"question": "abc", "character_ids": [999]}).status_code == 404
    assert client.post("/api/v2/forecast", json={"question": "abc", "profile_overrides": {"1": {"primary": "driver"}}}).status_code == 422


def test_meta_and_history_endpoints(client):
    m = client.get("/api/v2/meta").json()
    assert set(m["profiles"]) == {"driver", "influencer", "stabilizer", "analyzer", "unknown"}
    assert "SEED" in m["history_dataset"]["status"]
    h = client.get("/api/v2/history/cases?category=conflict").json()
    assert h["cases"] and all(c["category"] == "conflict" for c in h["cases"])
    chars = client.get("/api/characters").json()
    assert chars[0]["behavior_profile"]["primary"] == "driver"
    r = client.post("/api/characters", json={"name": "Pat", "behavior_profile": {"primary": "stabilizer", "secondary": "analyzer"}})
    assert r.status_code == 201 and r.json()["behavior_profile"]["secondary"] == "analyzer"
