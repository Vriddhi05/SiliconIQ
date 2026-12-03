import json
from fastapi.testclient import TestClient
from siliconiq.app import app

client = TestClient(app)


def test_readiness_and_asset_filtering():
    assert client.get("/api/readyz").json()["status"] == "ready"
    all_assets = client.get("/api/assets").json()
    filtered = client.get("/api/assets?search=GPU-0001").json()
    assert all_assets["total"] >= filtered["total"] == 1
    assert filtered["items"][0]["asset_id"] == "GPU-0001"


def test_invalid_asset_and_scenario_are_rejected():
    assert client.get("/api/assets/no-such-gpu").status_code == 404
    bad = client.post("/api/scenarios/run", json={"asset_id":"GPU-0001","workload_intensity":5})
    assert bad.status_code == 422


def test_passport_signature_detects_tampering(tmp_path, monkeypatch):
    from siliconiq import app as api
    monkeypatch.setattr(api, "KEY_PATH", tmp_path / "key.pem")
    passport = client.post("/api/passports", json={"asset_id":"GPU-0001"}).json()
    assert client.post("/api/passports/verify", json={"passport":passport}).json()["valid"] is True
    passport["evidence"]["model"] = "modified"
    assert client.post("/api/passports/verify", json={"passport":passport}).json()["valid"] is False


def test_scenario_persists_exportable_json(tmp_path, monkeypatch):
    from siliconiq import app as api
    monkeypatch.setattr(api, "DB_PATH", tmp_path / "data.db")
    api.initialize_db()
    result = client.post("/api/scenarios/run", json={"asset_id":"GPU-0001","workload_intensity":.6,"thermal_stress":.1,"memory_errors":0,"maintenance_months":2,"depreciation_rate":.18,"seed":7})
    assert result.status_code == 200
    assert json.loads(result.text)["seed"] == 7
    assert client.get("/api/audit").status_code == 200
