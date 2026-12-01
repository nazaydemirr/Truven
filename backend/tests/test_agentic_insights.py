import pytest
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.services.agentic_insights import build_agentic_insight_draft
from app.services.forecast_insights import build_forecast_insight_draft


def verified_run(tool_name="group_mean.v1"):
    return {
        "tool_name": tool_name,
        "result": {"groups": {"Ankara": 120.0, "Izmir": 180.0}} if tool_name == "group_mean.v1" else {"direction": "UP", "change": 60.0},
        "arguments": {"fields": ["bolge", "gelir"] if tool_name == "group_mean.v1" else ["tarih", "gelir"], "filters": {}, "verifier": {"state": "VERIFIED", "scope_row_count": 15, "causality": "NOT_INFERRED", "pii_checked": True}},
    }


def test_agentic_insight_draft_uses_verified_tool_evidence_in_plain_language():
    draft = build_agentic_insight_draft("dataset_1", "job_1", [verified_run()])

    assert draft["status"] == "VERIFIED"
    assert draft["plain_language"]["what_we_saw"].startswith("gelir alanında")
    assert draft["plain_language"]["next_step"]
    assert draft["evidence"]["trace"]["analysis_job_id"] == "job_1"
    assert draft["evidence"]["summary"]["sample"] == 15
    assert "neden-sonuç" in " ".join(draft["evidence"]["limitations"])


def test_agentic_insight_draft_refuses_an_unverified_tool_result():
    unsafe = verified_run()
    unsafe["arguments"]["verifier"]["pii_checked"] = False
    with pytest.raises(ValueError, match="Doğrulanmış"):
        build_agentic_insight_draft("dataset_1", "job_1", [unsafe])


def test_agentic_insight_draft_explains_repeated_text_issue_without_claiming_causality():
    verifier = {"state": "VERIFIED", "scope_row_count": 3, "causality": "NOT_INFERRED", "pii_checked": True}
    draft = build_agentic_insight_draft("dataset_1", "job_1", [{
        "tool_name": "qualitative.review.v1",
        "arguments": {"fields": ["yorum"], "filters": {}, "verifier": verifier},
        "result": {"analyzed_text_count": 3, "usable_text_count": 3, "masked_record_count": 1, "themes": [{"term": "teslimat gecikmesi", "count": 2, "share": 66.67}]},
    }])

    assert "teslimat gecikmesi" in draft["plain_language"]["what_we_saw"]
    assert "neden-sonuç" in draft["plain_language"]["why_it_matters"]
    assert draft["evidence"]["summary"]["text_count"] == 3


def test_agentic_insight_draft_refuses_a_repeated_but_non_actionable_word():
    verifier = {"state": "VERIFIED", "scope_row_count": 3, "causality": "NOT_INFERRED", "pii_checked": True}
    with pytest.raises(ValueError, match="yeterli ve açık"):
        build_agentic_insight_draft("dataset_1", "job_1", [{
            "tool_name": "qualitative.review.v1",
            "arguments": {"fields": ["yorum"], "filters": {}, "verifier": verifier},
            "result": {"analyzed_text_count": 3, "usable_text_count": 3, "themes": [{"term": "agustos", "count": 3, "share": 100}]},
        }])


def test_agentic_insight_draft_carries_source_scope_without_claiming_a_cross_source_link():
    scope = {"included": [{"dataset_id": "yorumlar", "name": "Müşteri yorumları"}], "excluded": [{"dataset_id": "satis", "name": "Satışlar", "reason": "Bağlantı doğrulanmadı."}], "relationship_status": "NOT_EVALUATED"}
    run = verified_run()
    run["arguments"]["source_scope"] = scope

    draft = build_agentic_insight_draft("dataset_1", "job_1", [run])

    assert draft["evidence"]["source_scope"] == scope
    assert draft["evidence"]["trace"]["source_scope"]["relationship_status"] == "NOT_EVALUATED"


def test_forecast_insight_draft_is_cautious_and_keeps_forecast_evidence_separate():
    verifier = {"state": "VERIFIED", "scope_row_count": 12, "causality": "NOT_INFERRED", "pii_checked": True}
    draft = build_forecast_insight_draft("dataset_1", "job_1", [
        {"tool_name": "forecast.eligibility.v1", "arguments": {"verifier": verifier}, "result": {"eligible": True}},
        {"tool_name": "forecast.moving_average.v1", "arguments": {"fields": ["tarih", "gelir"], "filters": {}, "verifier": verifier}, "result": {"prediction": 120, "lower_bound": 100, "upper_bound": 140, "next_period": "2026-10-01T00:00:00", "period_count": 12, "validation_mape": 8.2, "method": "Son 3 dönemin hareketli ortalaması"}},
    ])

    assert draft["status"] == "VERIFIED"
    assert draft["evidence"]["trace"]["insight_kind"] == "FORECAST"
    assert "kesin sonuç değildir" in " ".join(draft["evidence"]["limitations"])
    assert draft["plain_language"]["next_step"]


def test_agentic_insight_draft_endpoint_uses_only_the_selected_project_job():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post("/api/workspaces/{0}/companies".format(workspace_id), json={"name": "Kanıt Testi"}).json()
    project = client.post("/api/workspaces/{0}/companies/{1}/projects".format(workspace_id, company["id"]), json={"name": "Eylul"}).json()
    dataset = client.post(
        "/api/imports?workspace_id={0}&project_id={1}".format(workspace_id, project["id"]),
        files={"file": ("sales.csv", b"tarih,gelir,bolge\n01.09.2026,100,Ankara\n02.09.2026,140,Ankara\n03.09.2026,180,Izmir\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post("/api/workspaces/{0}/projects/{1}/datasets/{2}/analysis/agentic".format(workspace_id, project["id"], dataset["id"])).json()

    response = client.post("/api/workspaces/{0}/projects/{1}/analysis/{2}/insight-draft".format(workspace_id, project["id"], analysis["job_id"]))
    foreign = client.post("/api/workspaces/{0}/projects/{1}/analysis/{2}/insight-draft".format(workspace_id, uuid4(), analysis["job_id"]))

    assert response.status_code == 200
    assert response.json()["status"] == "VERIFIED"
    assert response.json()["plain_language"]["what_we_saw"]
    assert response.json()["evidence"]["trace"]["dataset_version"] == dataset["id"]
    assert foreign.status_code == 404


def test_agentic_insight_publish_saves_the_exact_verified_draft_once_per_job():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post("/api/workspaces/{0}/companies".format(workspace_id), json={"name": "Yayın Testi"}).json()
    project = client.post("/api/workspaces/{0}/companies/{1}/projects".format(workspace_id, company["id"]), json={"name": "Eylul"}).json()
    dataset = client.post(
        "/api/imports?workspace_id={0}&project_id={1}".format(workspace_id, project["id"]),
        files={"file": ("sales.csv", b"tarih,gelir,bolge\n01.09.2026,100,Ankara\n02.09.2026,140,Ankara\n03.09.2026,180,Izmir\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post("/api/workspaces/{0}/projects/{1}/datasets/{2}/analysis/agentic".format(workspace_id, project["id"], dataset["id"])).json()

    first = client.post("/api/workspaces/{0}/projects/{1}/analysis/{2}/insights".format(workspace_id, project["id"], analysis["job_id"]))
    second = client.post("/api/workspaces/{0}/projects/{1}/analysis/{2}/insights".format(workspace_id, project["id"], analysis["job_id"]))
    listed = client.get("/api/workspaces/{0}/projects/{1}/insights".format(workspace_id, project["id"])).json()

    assert first.status_code == 201
    assert first.json()["result"]["plain_language"]["next_step"]
    assert first.json()["reused"] is False
    assert second.json()["id"] == first.json()["id"]
    assert second.json()["reused"] is True
    assert [item["id"] for item in listed["items"]].count(first.json()["id"]) == 1


def test_forecast_insight_publish_is_scoped_and_does_not_replace_the_primary_insight():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Tahmin Yayın"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    rows = "tarih,gelir\n" + "\n".join(f"2026-09-{day:02d},{100 + day}" for day in range(1, 13)) + "\n"
    dataset = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("forecast.csv", rows.encode(), "text/csv")}).json()["dataset"]
    analysis = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis/agentic").json()

    primary = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/insights")
    first = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/forecast-insight")
    second = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/forecast-insight")
    foreign = client.post(f"/api/workspaces/{workspace_id}/projects/{uuid4()}/analysis/{analysis['job_id']}/forecast-insight")

    assert primary.status_code == 201
    assert first.status_code == 201
    assert first.json()["result"]["evidence"]["trace"]["insight_kind"] == "FORECAST"
    assert second.json()["id"] == first.json()["id"] and second.json()["reused"] is True
    assert foreign.status_code == 404
