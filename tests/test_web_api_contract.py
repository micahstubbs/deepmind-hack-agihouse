from fastapi.testclient import TestClient

from cellforge.web import app


client = TestClient(app)


def test_health_endpoint_returns_ok():
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert response.json()["service"] == "labspine"


def test_demo_endpoint_runs_silent_drop():
    response = client.post("/api/demo", json={"scenario": "silent_drop"})

    assert response.status_code == 200
    data = response.json()
    assert data["scenario"] == "silent_drop"
    assert data["samples"]
    assert any(sample["sample_id"] == "S003" for sample in data["samples"])
    assert "protocol" in data["artifacts"]
    assert "report_markdown" in data["artifacts"]


def test_demo_endpoint_rejects_unknown_scenario():
    response = client.post("/api/demo", json={"scenario": "bogus"})

    assert response.status_code == 400
    assert response.json()["error"] == "unsupported scenario"
