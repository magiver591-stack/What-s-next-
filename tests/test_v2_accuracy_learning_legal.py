from pathlib import Path

from whats_next.v2.dashboard import calibration_bins
from whats_next.v2.learning import MIN_RESOLVED, tune
from whats_next.v2.weights import WeightRepository

ROOT = Path(__file__).resolve().parents[1]


def _seal_resolve(client, stages, actual, category="conflict"):
    r = client.post("/api/v2/sealed", json={"question": "Will it escalate?", "category": category, "stages": stages}).json()
    client.post(f"/api/v2/sealed/{r['id']}/outcome", json={"actual_key": actual})
    return r


def test_dashboard_totals_engines_calibration(client):
    _seal_resolve(client, ["prolonged_tension", "provocation", "ultimatum", "military_mobilization"], "escalation")
    _seal_resolve(client, ["prolonged_tension", "third_party_mediation", "mutual_concession"], "escalation")
    client.post("/api/v2/sealed", json={"question": "open one", "category": "conflict", "stages": ["provocation"]})
    d = client.get("/api/v2/accuracy").json()
    t = d["totals"]
    assert t["total_predictions"] == 3 and t["resolved"] == 2 and t["unresolved"] == 1
    assert t["correct"] + t["incorrect"] == 2
    assert 0 <= t["mean_brier"] <= 2
    assert set(d["by_engine"]) >= {"historical", "sequential", "combined", "statistical"}
    assert d["by_engine"]["behavioral"]["abstained"] == 2  # no characters -> abstained, not scored
    assert "conflict" in d["by_category"]
    bins = d["calibration"]["bins"]
    assert len(bins) == 10 and sum(b["n"] for b in bins) == d["calibration"]["pairs"]
    assert len(d["over_time"]) == 2 and d["sample_size_warning"] is True
    assert "phase1_accuracy_lab" in d


def test_calibration_bins_math():
    bins = calibration_bins([(0.72, 1), (0.75, 0), (0.71, 1), (0.05, 0)])
    b7 = bins[7]
    assert b7["n"] == 3 and abs(b7["observed_frequency"] - 2 / 3) < 1e-3 and abs(b7["mean_predicted"] - 0.7267) < 1e-3
    assert bins[0]["n"] == 1 and bins[0]["observed_frequency"] == 0


def test_tune_requires_data(client):
    r = client.post("/api/v2/learning/tune").json()
    assert r["status"] == "insufficient_data"
    assert client.get("/api/v2/weights").json()["active"]["version"] == "v2.0.0-default"


def test_tune_holdout_no_leakage_and_versioning(client):
    # Synthetic TEST outcomes (not historical evidence): the world always follows the historical engine.
    seqs = [["prolonged_tension", "provocation", "ultimatum", "military_mobilization"],
            ["prolonged_tension", "third_party_mediation", "mutual_concession"],
            ["armed_hostilities", "negotiations_drag_on", "ceasefire"],
            ["prolonged_tension", "territorial_demand", "concession_by_one_side"]]
    svc = client.app.state.v2
    n = 0
    while n < MIN_RESOLVED + 4:
        for s in seqs:
            f = client.post("/api/v2/forecast", json={"question": "Will it escalate?", "category": "conflict", "stages": s}).json()
            truth = f["engines"]["historical"]["top"]
            _seal_resolve(client, s, truth)
            n += 1
    res = client.post("/api/v2/learning/tune").json()
    m = res["metrics"]
    assert set(m["train_ids"]).isdisjoint(m["holdout_ids"])
    assert max(m["train_ids"]) < min(m["holdout_ids"])          # chronological: test set is strictly later
    assert len(m["holdout_ids"]) >= 1 and m["split"] == "chronological"
    hist = client.get("/api/v2/weights").json()["history"]
    assert hist[0]["version"] == "v2.0.0-default" and len(hist) == 2   # new version appended, default untouched
    assert hist[0]["config"]["engine_weights"]["historical"] == 1.0
    if res["status"] == "accepted":
        assert m["holdout_brier_candidate"] < m["holdout_brier_active"]
        assert client.get("/api/v2/weights").json()["active"]["version"] == res["version"]
    else:
        assert client.get("/api/v2/weights").json()["active"]["version"] == "v2.0.0-default"
    # second run never overwrites: another version is appended
    client.post("/api/v2/learning/tune")
    assert len(client.get("/api/v2/weights").json()["history"]) == 3


def test_manual_weights_versioned(client):
    r = client.post("/api/v2/weights", json={"config": {"engine_weights": {"statistical": 0}}, "note": "try"})
    assert r.status_code == 201 and r.json()["source"] == "manual"
    assert client.get("/api/v2/weights").json()["active"]["version"] == r.json()["version"]
    assert client.post("/api/v2/weights", json={"config": {"engine_weights": {"magic": 1}}}).status_code == 422
    f = client.post("/api/v2/forecast", json={"question": "abc", "category": "conflict", "stages": ["provocation", "blockade"],
                                              "weights_version": "v2.0.0-default"}).json()
    assert f["weights_version"] == "v2.0.0-default"


def test_legal_documents_verbatim_and_consent(client):
    docs = client.get("/api/legal").json()
    assert [d["id"] for d in docs] == ["disclaimer", "acceptable_use"]
    for d in docs:
        text = (ROOT / d["file"]).read_text(encoding="utf-8")
        assert d["full_text"] == text
        assert text.startswith(d["body"])
    assert docs[0]["title"] == "User Discretion Advised"
    assert docs[0]["checkbox_label"] == "I understand and agree to continue."
    assert docs[1]["checkbox_label"] == "I have read, understood, and agreed to this policy."
    cid = "client-abc123"
    assert client.get(f"/api/legal/status/{cid}").json()["all_accepted"] is False
    r = client.post("/api/legal/accept", json={"client_id": cid, "document": "disclaimer", "version": docs[0]["version"]})
    assert r.status_code == 201 and r.json()["accepted_at"] and r.json()["sha256"] == docs[0]["sha256"]
    st = client.get(f"/api/legal/status/{cid}").json()
    assert st["pending"] == ["acceptable_use"]
    client.post("/api/legal/accept", json={"client_id": cid, "document": "acceptable_use", "version": docs[1]["version"]})
    assert client.get(f"/api/legal/status/{cid}").json()["all_accepted"] is True
    assert client.post("/api/legal/accept", json={"client_id": cid, "document": "disclaimer", "version": "0.1"}).status_code == 409
    assert client.post("/api/legal/accept", json={"client_id": cid, "document": "tos", "version": "1"}).status_code == 404


def test_plain_page_has_consent_gate(client):
    page = client.get("/").text
    assert 'id="consent"' in page and "/api/legal" in page


def test_weight_repo_default_once(db):
    WeightRepository(db)
    WeightRepository(db)
    assert len(WeightRepository(db).history()) == 1
