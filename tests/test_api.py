def test_health_meta_and_ui(client):
    assert client.get("/api/health").json()["status"] == "ok"
    meta = client.get("/api/meta").json()
    assert "next_minute" in meta["horizons"] and "long_term" in meta["horizons"]
    assert meta["llm"]["enabled"] is False
    page = client.get("/")
    assert page.status_code == 200 and "What's Next" in page.text


def test_seeded_characters(client):
    names = [c["name"] for c in client.get("/api/characters").json()]
    assert names == ["Nova Reyes", "Theo Marsh", "Ash"]


def test_character_crud_api(client):
    r = client.post("/api/characters", json={"name": "Kai", "traits": {"sociability": 0.9}})
    assert r.status_code == 201
    c = r.json()
    assert c["traits"]["sociability"] == 0.9 and c["traits"]["impulsiveness"] is None
    unk = client.get(f"/api/characters/{c['id']}/unknowns").json()
    assert "trait:impulsiveness" in unk["unknown"]
    r = client.put(f"/api/characters/{c['id']}", json={"name": "Kai 2"})
    assert r.json()["name"] == "Kai 2"
    assert client.delete(f"/api/characters/{c['id']}").status_code == 204
    assert client.get(f"/api/characters/{c['id']}").status_code == 404
    assert client.post("/api/characters", json={"name": "Bad", "traits": {"impulsiveness": 2}}).status_code == 422


def test_predict_save_outcome_learn_flow(client):
    body = {
        "description": "Her manager publicly insults her and says she can't handle the contract",
        "character_ids": [1, 2],
        "horizon": "next_10_minutes",
        "environment": {"setting": "office", "public": True, "stressors": ["deadline"]},
        "save": True,
    }
    r = client.post("/api/predict", json=body)
    assert r.status_code == 200
    data = r.json()
    assert data["engine_version"] and data["scenario_id"]
    assert len(data["predictions"]) == 2
    p = data["predictions"][0]
    assert p["prediction_id"] and p["ranked"][0]["explanation"]

    pid = p["prediction_id"]
    actual = p["ranked"][1]["key"]
    r = client.post(f"/api/predictions/{pid}/outcome", json={"actual_key": actual, "apply_to_profile": True})
    assert r.status_code == 200 and r.json()["outcome"]["top1_hit"] is False
    assert client.post(f"/api/predictions/{pid}/outcome", json={"actual_key": actual}).status_code == 409

    nova = client.get("/api/characters/1").json()
    assert nova["outcome_history"][0]["action_key"] == actual

    stats = client.get("/api/accuracy").json()
    assert stats["resolved"] == 1 and stats["saved_predictions"] == 2
    assert len(client.get("/api/predictions").json()) == 2


def test_predict_unsaved_and_errors(client):
    r = client.post("/api/predict", json={"description": "A quiet Sunday with nothing planned", "character_ids": [3]})
    assert r.status_code == 200 and r.json()["predictions"][0]["prediction_id"] is None
    assert client.post("/api/predict", json={"description": "x happens", "character_ids": [99]}).status_code == 404
    assert client.post("/api/predict", json={"description": "x happens", "character_ids": []}).status_code == 422
    assert client.post("/api/predict", json={"description": "x happens", "character_ids": [1], "horizon": "next_century"}).status_code == 422
    assert client.post("/api/predictions/999/outcome", json={"actual_key": "unforeseen"}).status_code == 404
