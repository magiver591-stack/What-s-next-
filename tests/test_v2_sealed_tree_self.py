import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from whats_next.v2.sealed import SealedStore, canonical, seal_hash
from whats_next.v2.tree import build_tree, check_consistency, leaf_paths

CONFLICT = {"question": "Will the standoff turn violent?", "category": "conflict",
            "stages": ["prolonged_tension", "provocation", "blockade"]}


def seal(client, **kw):
    r = client.post("/api/v2/sealed", json=dict(CONFLICT, **kw))
    assert r.status_code == 201, r.text
    return r.json()


def test_seal_hash_nonce_and_verify(client):
    a, b = seal(client), seal(client)
    assert len(a["hash"]) == 64 and len(a["nonce"]) == 64
    assert a["nonce"] != b["nonce"] and a["hash"] != b["hash"]   # identical predictions, different seals
    assert b["prev_hash"] == a["hash"]                           # hash chain
    v = client.get(f"/api/v2/sealed/{a['id']}/verify").json()
    assert v["valid"] and v["hash_matches"] and v["chain_intact"]
    assert client.get("/api/v2/sealed/chain").json()["valid"]
    # recompute independently from the public record
    rec = dict(a)
    assert seal_hash(rec) == a["hash"]


def test_append_only_api_and_db(client, tmp_path):
    a = seal(client)
    for m in ("put", "patch", "delete"):
        assert getattr(client, m)(f"/api/v2/sealed/{a['id']}").status_code == 405
    svc = client.app.state.v2
    with pytest.raises(sqlite3.IntegrityError):
        with svc.db.connect() as conn:
            conn.execute("UPDATE sealed_predictions SET title = 'edited' WHERE id = ?", (a["id"],))
    with pytest.raises(sqlite3.IntegrityError):
        with svc.db.connect() as conn:
            conn.execute("DELETE FROM sealed_predictions WHERE id = ?", (a["id"],))


def test_tamper_detected(client):
    a = seal(client)
    seal(client)
    svc = client.app.state.v2
    with svc.db.connect() as conn:  # an attacker with raw DB access removes the guard and edits
        conn.execute("DROP TRIGGER sealed_predictions_no_update")
        row = conn.execute("SELECT payload FROM sealed_predictions WHERE id = ?", (a["id"],)).fetchone()
        tampered = row["payload"].replace('"most_probable"', '"most_probable"', 1).replace("escalation", "stalemate", 1)
        conn.execute("UPDATE sealed_predictions SET payload = ? WHERE id = ?", (tampered, a["id"]))
    v = client.get(f"/api/v2/sealed/{a['id']}/verify").json()
    assert v["valid"] is False and v["hash_matches"] is False
    assert "TAMPERING" in v["verdict"]
    assert a["id"] in client.get("/api/v2/sealed/chain").json()["invalid_ids"]


def test_outcome_once_and_expiry(client):
    future = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    a = seal(client, expires_at=future)
    assert a["status"] == "open"
    assert client.post("/api/v2/sealed", json=dict(CONFLICT, expires_at="2000-01-01T00:00:00Z")).status_code == 422
    rec = client.app.state.v2.sealed.raw(a["id"])
    later = datetime.now(timezone.utc) + timedelta(days=4)
    assert SealedStore.status(rec, later) == "awaiting_verification"
    assert client.post(f"/api/v2/sealed/{a['id']}/outcome", json={"actual_key": "bogus"}).status_code == 422
    r = client.post(f"/api/v2/sealed/{a['id']}/outcome", json={"actual_key": "escalation", "overlooked": ["weather"]})
    assert r.status_code == 200 and r.json()["status"] == "resolved"
    an = r.json()["analysis"]
    assert "per_engine" in an and "relevant_historical_comparisons" in an and an["user_overlooked"] == ["weather"]
    assert client.post(f"/api/v2/sealed/{a['id']}/outcome", json={"actual_key": "stalemate"}).status_code == 409
    assert client.get(f"/api/v2/sealed/{a['id']}/verify").json()["outcome_hash_matches"] is True


def test_due_list(client):
    svc = client.app.state.v2
    assert client.get("/api/v2/sealed/due").json() == []
    seal(client)
    assert len(svc.sealed.list()) == 1


@pytest.mark.parametrize("category,stages", [
    ("conflict", ["prolonged_tension", "provocation"]),
    ("business", ["market_leadership", "disruptive_technology_emerges"]),
    ("business", []),
    ("interpersonal", ["close_bond"]),
])
def test_tree_probabilities_consistent(category, stages):
    t = build_tree(category, stages, depth=3, branching=3)
    assert check_consistency(t["root"]) == []
    assert abs(sum(leaf_paths(t["root"])) - 1.0) < 1e-3
    assert t["probability_kind"] == "experimental"


def test_tree_decision_nodes(client):
    r = client.post("/api/v2/tree", json={"category": "conflict", "stages": ["provocation"], "decision": "face_saving_exit", "depth": 2})
    t = r.json()
    kids = t["root"]["children"]
    assert all(k["kind"] == "decision" and k["probability"] is None for k in kids)
    assert check_consistency(t["root"]) == []
    # each decision subtree is itself a complete chance tree
    for k in kids:
        sub = dict(k, path_probability=1.0)
        assert abs(sum(leaf_paths(sub)) - 1.0) < 1e-3
    assert client.post("/api/v2/tree", json={"category": "conflict", "decision": "nope"}).status_code == 404


SELF = {"question": "Will I go to the gym tonight?",
        "options": [{"label": "go to the gym", "kind": "disciplined"}, {"label": "stay home and watch tv", "kind": "indulgent"}],
        "emotional_state": {"energy": 0.2, "stress": 0.8}}


def test_predict_yourself_blind(client):
    me = client.post("/api/characters", json={"name": "Me", "kind": "self", "habits": ["watch tv after work"],
                                              "behavior_profile": {"primary": "stabilizer"}}).json()
    r = client.post("/api/v2/self/predict", json=dict(SELF, character_id=me["id"], blind=True)).json()
    assert r["hidden"] is True and "prediction" not in r["payload"] and r["nonce"] is None
    assert r["payload"]["public"]["options"][0]["key"] == "option_1"
    got = client.get(f"/api/v2/sealed/{r['id']}").json()
    assert got["hidden"] is True and "prediction" not in got["payload"]
    assert client.get(f"/api/v2/sealed/{r['id']}/verify").json()["valid"] is True
    rec = client.post(f"/api/v2/sealed/{r['id']}/outcome", json={"actual_key": "option_2"}).json()
    assert rec["hidden"] is False
    pred = rec["payload"]["prediction"]
    assert pred["probability_kind"] == "experimental"
    assert pred["most_likely"] == "option_2"  # habit + low energy + high stress
    assert pred["explanations"]["option_2"]


def test_predict_yourself_not_blind_and_track_record(client):
    r = client.post("/api/v2/self/predict", json=dict(SELF, blind=False, emotional_state={})).json()
    assert r["hidden"] is False and "prediction" in r["payload"]
    # resolve a few times choosing the disciplined option -> track record shifts later predictions
    before = r["payload"]["prediction"]["distribution"]["option_1"]
    for _ in range(4):
        x = client.post("/api/v2/self/predict", json=dict(SELF, blind=False, emotional_state={})).json()
        client.post(f"/api/v2/sealed/{x['id']}/outcome", json={"actual_key": "option_1"})
    after = client.post("/api/v2/self/predict", json=dict(SELF, blind=False, emotional_state={})).json()
    assert after["payload"]["prediction"]["distribution"]["option_1"] > before
    assert any(f["factor"] == "track_record" for f in after["payload"]["prediction"]["explanations"]["option_1"])


def test_canonical_json_is_stable():
    assert canonical({"b": 1, "a": [1, 2]}) == '{"a":[1,2],"b":1}'
