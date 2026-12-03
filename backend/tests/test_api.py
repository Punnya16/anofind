import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.db.database import Base, get_db


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    import app.main as main_module
    import app.services.dataio as dataio_module
    monkeypatch.setattr(main_module, "DATA_DIR", tmp_path / "storage")
    monkeypatch.setattr(dataio_module, "DATA_DIR", tmp_path / "storage")
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_health_and_datasets_are_public_and_auth_routes_are_gone(client):
    assert client.get("/api/health").json()["status"] == "ok"
    assert client.get("/api/datasets").status_code == 200
    assert client.post("/api/auth/login", json={}).status_code == 404
    assert client.post("/api/auth/register", json={}).status_code == 404


def test_upload_analyze_history_reports_and_cleaning_without_auth(client):
    response = client.post(
        "/api/datasets/upload",
        files={"file": ("sample.csv", b"amount,email\n10,a@example.com\n-4,bad\n10,a@example.com\n", "text/csv")},
    )
    assert response.status_code == 201
    dataset_id = response.json()["id"]

    rule = client.post(f"/api/datasets/{dataset_id}/rules", json={"name": "Amount floor", "type": "min", "column": "amount", "config": {"value": 0}})
    assert rule.status_code == 201
    run = client.post(f"/api/datasets/{dataset_id}/analyze")
    assert run.status_code == 200 and run.json()["profile"]["row_count"] == 3
    history = client.get("/api/analysis")
    assert history.status_code == 200 and history.json()[0]["quality_score"] == run.json()["quality_score"]
    report = client.get(f"/api/reports/{run.json()['id']}.json")
    assert report.status_code == 200 and report.json()["analysis"]["id"] == run.json()["id"]
    assert client.get(f"/api/reports/{run.json()['id']}.pdf").status_code == 200

    preview = client.get(f"/api/cleaning/{dataset_id}/preview").json()
    assert preview["source_unchanged"] is True
    apply = client.post(f"/api/cleaning/{dataset_id}/apply", json={"actions": [{"operation": "remove_duplicate_rows", "column": "*"}]})
    assert apply.status_code == 200 and apply.json()["source_unchanged"] is True
    cleaned = client.get(apply.json()["download_url"])
    assert cleaned.status_code == 200 and cleaned.text.count("\n") == 3


def test_invalid_upload_demo_dataset_and_dashboard(client):
    bad = client.post("/api/datasets/upload", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert bad.status_code == 415
    created = client.post("/api/datasets/demo/clean")
    assert created.status_code == 201
    detail = client.get(f"/api/datasets/{created.json()['id']}")
    assert detail.status_code == 200 and detail.json()["is_demo"] is True
    assert client.get("/api/dashboard").json()["dataset_count"] == 1


def test_anomaly_methods_drift_and_ai_fallback(client):
    base = client.post("/api/datasets/demo/clean").json()
    shifted = client.post("/api/datasets/demo/shifted").json()
    for method in ("iqr", "zscore", "modified_zscore", "isolation_forest", "lof"):
        result = client.post(f"/api/datasets/{shifted['id']}/anomalies", json={"method": method, "neighbors": 10})
        assert result.status_code == 200 and result.json()["method"] == method
    comparison = client.post("/api/drift/compare", json={"reference_id": base["id"], "current_id": shifted["id"]})
    assert comparison.status_code == 200 and "columns" in comparison.json()
    explanation = client.post("/api/ai/explain", json={"dataset_name": "sample", "quality_score": 90})
    assert explanation.status_code == 200 and explanation.json()["available"] is False
