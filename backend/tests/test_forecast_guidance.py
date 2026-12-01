from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.services.forecast_guidance import forecast_guidance


def test_forecast_guidance_explains_missing_time_series_fields_without_reading_values():
    profile = {"fields": [
        {"name": "bolge", "observed_type": "text", "pii_risk": False},
        {"name": "gelir", "observed_type": "metric", "pii_risk": False},
    ]}
    guidance = forecast_guidance(profile)

    assert guidance["missing"] == ["DATE"]
    assert "tarih alanı" in guidance["message"]
    assert any("tarih veya dönem" in step for step in guidance["next_steps"])
    assert any("kırılımlar" in step for step in guidance["next_steps"])


def test_forecast_endpoint_returns_project_scoped_plain_guidance_when_time_series_is_missing():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Uygunluk Testi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("regional.csv", b"bolge,gelir\nAnkara,100\nIzmir,120\nBursa,90\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis/agentic").json()

    response = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/forecast")
    foreign = client.get(f"/api/workspaces/{workspace_id}/projects/{uuid4()}/analysis/{analysis['job_id']}/forecast")

    assert response.status_code == 200
    assert response.json()["state"] == "NOT_AVAILABLE"
    assert response.json()["guidance"]["missing"] == ["DATE"]
    assert response.json()["guidance"]["next_steps"]
    assert foreign.status_code == 404
