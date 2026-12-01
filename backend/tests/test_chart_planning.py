import pytest
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.services.chart_planning import build_chart_plan


def verified_group_run():
    return {
        "tool_name": "group_mean.v1",
        "result": {"groups": {"Ankara": 120.0, "İzmir": 180.0}},
        "arguments": {
            "fields": ["bölge", "gelir"],
            "verifier": {"state": "VERIFIED", "scope_row_count": 15, "causality": "NOT_INFERRED", "pii_checked": True},
        },
    }


def test_chart_plan_uses_only_verified_group_comparison_numbers():
    plan = build_chart_plan("job_1", [verified_group_run()])

    assert plan["state"] == "READY"
    assert plan["chart_type"] == "BAR"
    assert plan["data"] == [{"label": "Ankara", "value": 120.0}, {"label": "İzmir", "value": 180.0}]
    assert plan["table"]["columns"] == ["bölge", "gelir"]
    assert plan["evidence"]["analysis_job_id"] == "job_1"


def test_chart_plan_refuses_unverified_evidence():
    unsafe = verified_group_run()
    unsafe["arguments"]["verifier"]["pii_checked"] = False

    with pytest.raises(ValueError, match="Doğrulanmış"):
        build_chart_plan("job_1", [unsafe])


def test_chart_plan_uses_table_when_a_result_has_no_safe_chart_points():
    trend = verified_group_run()
    trend["tool_name"] = "trend.v1"
    trend["result"] = {"direction": "UP", "change": 60.0}
    trend["arguments"]["fields"] = ["tarih", "gelir"]

    plan = build_chart_plan("job_1", [trend])

    assert plan["state"] == "TABLE_ONLY"
    assert plan["chart_type"] is None
    assert plan["table"]["rows"] == [{"ölçüm": "Değişim", "değer": 60.0}]


def test_chart_plan_endpoint_is_limited_to_the_selected_project_analysis():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post("/api/workspaces/{0}/companies".format(workspace_id), json={"name": "Grafik Testi"}).json()
    project = client.post("/api/workspaces/{0}/companies/{1}/projects".format(workspace_id, company["id"]), json={"name": "Eylül"}).json()
    dataset = client.post(
        "/api/imports?workspace_id={0}&project_id={1}".format(workspace_id, project["id"]),
        files={"file": ("sales.csv", b"tarih,gelir,bolge\n01.09.2026,100,Ankara\n02.09.2026,140,Ankara\n03.09.2026,180,Izmir\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post("/api/workspaces/{0}/projects/{1}/datasets/{2}/analysis/agentic".format(workspace_id, project["id"], dataset["id"])).json()

    response = client.post("/api/workspaces/{0}/projects/{1}/analysis/{2}/chart-plan".format(workspace_id, project["id"], analysis["job_id"]))
    foreign = client.post("/api/workspaces/{0}/projects/{1}/analysis/{2}/chart-plan".format(workspace_id, uuid4(), analysis["job_id"]))

    assert response.status_code == 200
    assert response.json()["state"] in {"READY", "TABLE_ONLY"}
    assert response.json()["evidence"]["analysis_job_id"] == analysis["job_id"]
    assert foreign.status_code == 404
