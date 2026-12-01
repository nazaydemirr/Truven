from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app import main
from app.models.companies import CompanyProjectRepository


@pytest.fixture
def creation(monkeypatch):
    repository = CompanyProjectRepository()
    company = repository.create_company("workspace", "Mevcut şirket")
    repository.create_company = Mock(wraps=repository.create_company)
    repository.create_project = Mock(wraps=repository.create_project)
    ensure_workspace = Mock()
    monkeypatch.setattr(main, "company_project_repository", lambda: repository)
    monkeypatch.setattr(main, "ensure_company_workspace", ensure_workspace)
    with TestClient(main.app) as client:
        yield client, repository, company.id, ensure_workspace


@pytest.mark.parametrize("kind", ["company", "project"])
@pytest.mark.parametrize("name", ["", "   ", "\t\r\n", "\u00a0\u2003", "A" * 201, "  " + "A" * 201 + "  "],
                         ids=["empty", "spaces", "linebreaks", "unicode-space", "over-limit", "padded-over-limit"])
def test_invalid_names_are_rejected_before_workspace_or_record_creation(creation, kind, name):
    client, repository, company_id, ensure_workspace = creation
    path = "/api/workspaces/workspace/companies"
    if kind == "project":
        path += f"/{company_id}/projects"

    response = client.post(path, json={"name": name})

    assert response.status_code == 422
    assert any(error["loc"] == ["body", "name"] for error in response.json()["detail"])
    ensure_workspace.assert_not_called()
    repository.create_company.assert_not_called()
    repository.create_project.assert_not_called()
    assert len(repository.list_companies("workspace")) == 1
    assert repository.list_projects("workspace", company_id) == []


@pytest.mark.parametrize("kind", ["company", "project"])
@pytest.mark.parametrize("name,expected", [
    (" \tİç Anadolu — Ekim 2026\u00a0", "İç Anadolu — Ekim 2026"),
    ("  " + "İ" * 200 + "  ", "İ" * 200),
    ("  Satış  ve Operasyon  ", "Satış  ve Operasyon"),
], ids=["turkish-name", "maximum-length", "internal-spacing"])
def test_valid_names_are_trimmed_with_internal_spacing_and_other_fields_preserved(creation, kind, name, expected):
    client, repository, company_id, ensure_workspace = creation
    path = "/api/workspaces/workspace/companies"
    if kind == "project":
        path += f"/{company_id}/projects"

    response = client.post(path, json={"name": name, "objective": "  Projenin amacı  "})

    assert response.status_code == 201
    assert response.json()["name"] == expected
    if kind == "company":
        repository.create_company.assert_called_once_with("workspace", expected)
        ensure_workspace.assert_called_once_with("workspace")
        assert repository.list_companies("workspace")[-1].name == expected
    else:
        repository.create_project.assert_called_once_with("workspace", company_id, expected, "  Projenin amacı  ")
        ensure_workspace.assert_not_called()
        assert repository.get_project("workspace", response.json()["id"]).name == expected
        assert response.json()["objective"] == "  Projenin amacı  "
