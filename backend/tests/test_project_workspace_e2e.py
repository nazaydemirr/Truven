from os import getenv
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app


pytestmark = pytest.mark.skipif(not getenv("DATABASE_URL"), reason="Requires container PostgreSQL")


def create_company(client, workspace_id, name):
    response = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": name})
    assert response.status_code == 201
    return response.json()


def create_project(client, workspace_id, company_id, name):
    response = client.post(f"/api/workspaces/{workspace_id}/companies/{company_id}/projects", json={"name": name})
    assert response.status_code == 201
    return response.json()


def import_sales(client, workspace_id, project_id, name, base):
    rows = b"\n".join(f"{day},{base + day}".encode() for day in range(1, 11))
    response = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project_id}",
        files={"file": (f"{name}.csv", b"day,sales\n" + rows + b"\n", "text/csv")},
    )
    assert response.status_code == 200
    return response.json()["dataset"]


def test_company_projects_keep_datasets_insights_exports_and_reviews_isolated():
    client = TestClient(app)
    workspace_id = str(uuid4())
    turkcell = create_company(client, workspace_id, "Turkcell")
    august = create_project(client, workspace_id, turkcell["id"], "Ağustos analizi")
    july = create_project(client, workspace_id, turkcell["id"], "Temmuz analizi")
    isbank = create_company(client, workspace_id, "İş Bankası")
    banking = create_project(client, workspace_id, isbank["id"], "Ağustos analizi")

    august_dataset = import_sales(client, workspace_id, august["id"], "august_sales", 100)
    july_dataset = import_sales(client, workspace_id, july["id"], "july_sales", 200)
    banking_dataset = import_sales(client, workspace_id, banking["id"], "banking_sales", 300)
    august_insight = client.post(
        f"/api/workspaces/{workspace_id}/projects/{august['id']}/datasets/{august_dataset['id']}/insights", json={}
    )
    august_export = client.post(
        f"/api/workspaces/{workspace_id}/projects/{august['id']}/exports/evidence-pdf",
        json={"name": "Ağustos kanıt raporu", "evidence": {"source": "august_sales", "scope": "Ağustos", "confidence": "HIGH", "limitations": "Nedensellik kanıtlamaz"}},
    )
    august_review = client.post(
        "/api/reviews",
        json={"workspace_id": workspace_id, "project_id": august["id"], "subject_ref": "august-version:sales", "detail": {"reason": "Ağustos için inceleme"}},
    )

    august_datasets = client.get(f"/api/workspaces/{workspace_id}/projects/{august['id']}/datasets")
    july_datasets = client.get(f"/api/workspaces/{workspace_id}/projects/{july['id']}/datasets")
    banking_datasets = client.get(f"/api/workspaces/{workspace_id}/projects/{banking['id']}/datasets")
    august_insights = client.get(f"/api/workspaces/{workspace_id}/projects/{august['id']}/insights")
    july_insights = client.get(f"/api/workspaces/{workspace_id}/projects/{july['id']}/insights")
    august_exports = client.get(f"/api/workspaces/{workspace_id}/projects/{august['id']}/exports")
    july_exports = client.get(f"/api/workspaces/{workspace_id}/projects/{july['id']}/exports")
    august_reviews = client.get(f"/api/workspaces/{workspace_id}/projects/{august['id']}/reviews")
    july_reviews = client.get(f"/api/workspaces/{workspace_id}/projects/{july['id']}/reviews")

    assert august_insight.status_code == 201
    assert august_export.status_code == 201
    assert august_review.status_code == 201
    assert [item["id"] for item in august_datasets.json()["items"]] == [august_dataset["id"]]
    assert [item["id"] for item in july_datasets.json()["items"]] == [july_dataset["id"]]
    assert [item["id"] for item in banking_datasets.json()["items"]] == [banking_dataset["id"]]
    assert [item["id"] for item in august_insights.json()["items"]] == [august_insight.json()["id"]]
    assert july_insights.json()["items"] == []
    assert [item["id"] for item in august_exports.json()["items"]] == [august_export.json()["id"]]
    assert july_exports.json()["items"] == []
    assert [item["id"] for item in august_reviews.json()["items"]] == [august_review.json()["id"]]
    assert july_reviews.json()["items"] == []
