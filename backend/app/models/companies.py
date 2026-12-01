from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

from sqlalchemy import text


@dataclass(frozen=True)
class Company:
    id: str
    workspace_id: str
    name: str


@dataclass(frozen=True)
class Project:
    id: str
    workspace_id: str
    company_id: str
    name: str
    objective: Optional[str]
    status: str = "ACTIVE"
    created_at: str = ""


class CompanyProjectRepository:
    def __init__(self):
        self._companies: dict[str, Company] = {}
        self._projects: dict[str, Project] = {}

    def create_company(self, workspace_id: str, name: str) -> Company:
        company = Company(f"cmp_{uuid4().hex[:12]}", workspace_id, name)
        self._companies[company.id] = company
        return company

    def list_companies(self, workspace_id: str) -> list[Company]:
        return [company for company in self._companies.values() if company.workspace_id == workspace_id]

    def create_project(self, workspace_id: str, company_id: str, name: str, objective: Optional[str]) -> Project:
        company = self._companies.get(company_id)
        if company is None or company.workspace_id != workspace_id:
            raise KeyError("Company not found")
        project = Project(f"prj_{uuid4().hex[:12]}", workspace_id, company_id, name, objective, created_at=datetime.now(timezone.utc).isoformat())
        self._projects[project.id] = project
        return project

    def list_projects(self, workspace_id: str, company_id: str) -> list[Project]:
        company = self._companies.get(company_id)
        if company is None or company.workspace_id != workspace_id:
            raise KeyError("Company not found")
        return [project for project in self._projects.values() if project.company_id == company_id]

    def get_project(self, workspace_id: str, project_id: str) -> Project:
        project = self._projects.get(project_id)
        if project is None or project.workspace_id != workspace_id:
            raise KeyError("Project not found")
        return project

    def update_project_status(self, workspace_id: str, project_id: str, status: str) -> Project:
        project = self.get_project(workspace_id, project_id)
        updated = replace(project, status=status)
        self._projects[project_id] = updated
        return updated

    def delete_project(self, workspace_id: str, project_id: str) -> Project:
        project = self.get_project(workspace_id, project_id)
        del self._projects[project.id]
        return project

    def delete_company(self, workspace_id: str, company_id: str) -> tuple[Company, list[Project]]:
        company = self._companies.get(company_id)
        if company is None or company.workspace_id != workspace_id:
            raise KeyError("Company not found")
        projects = self.list_projects(workspace_id, company_id)
        for project in projects:
            del self._projects[project.id]
        del self._companies[company.id]
        return company, projects

    def project_count(self, workspace_id: str, company_id: str) -> int:
        return len(self.list_projects(workspace_id, company_id))


class PostgresCompanyProjectRepository:
    def __init__(self, engine):
        self.engine = engine

    def create_company(self, workspace_id: str, name: str) -> Company:
        values = {"id": str(uuid4()), "workspace_id": workspace_id, "name": name}
        with self.engine.begin() as connection:
            row = connection.execute(
                text("INSERT INTO companies (id, workspace_id, name) VALUES (:id, :workspace_id, :name) RETURNING id, workspace_id, name"), values
            ).mappings().one()
        return Company(str(row["id"]), str(row["workspace_id"]), row["name"])

    def list_companies(self, workspace_id: str) -> list[Company]:
        with self.engine.connect() as connection:
            rows = connection.execute(text("SELECT id, workspace_id, name FROM companies WHERE workspace_id = :workspace_id ORDER BY created_at, name"), {"workspace_id": workspace_id}).mappings()
            return [Company(str(row["id"]), str(row["workspace_id"]), row["name"]) for row in rows]

    def create_project(self, workspace_id: str, company_id: str, name: str, objective: Optional[str]) -> Project:
        values = {"id": str(uuid4()), "workspace_id": workspace_id, "company_id": company_id, "name": name, "objective": objective}
        with self.engine.begin() as connection:
            row = connection.execute(
                text("INSERT INTO projects (id, workspace_id, company_id, name, objective) SELECT :id, :workspace_id, id, :name, :objective FROM companies WHERE id = :company_id AND workspace_id = :workspace_id RETURNING id, workspace_id, company_id, name, objective, status, created_at"), values
            ).mappings().one_or_none()
        if row is None:
            raise KeyError("Company not found")
        return Project(str(row["id"]), str(row["workspace_id"]), str(row["company_id"]), row["name"], row["objective"], row["status"], row["created_at"].isoformat())

    def list_projects(self, workspace_id: str, company_id: str) -> list[Project]:
        with self.engine.connect() as connection:
            company = connection.execute(text("SELECT 1 FROM companies WHERE id = :company_id AND workspace_id = :workspace_id"), {"company_id": company_id, "workspace_id": workspace_id}).scalar_one_or_none()
            if company is None:
                raise KeyError("Company not found")
            rows = connection.execute(text("SELECT id, workspace_id, company_id, name, objective, status, created_at FROM projects WHERE workspace_id = :workspace_id AND company_id = :company_id ORDER BY created_at DESC, name"), {"workspace_id": workspace_id, "company_id": company_id}).mappings()
            return [Project(str(row["id"]), str(row["workspace_id"]), str(row["company_id"]), row["name"], row["objective"], row["status"], row["created_at"].isoformat()) for row in rows]

    def get_project(self, workspace_id: str, project_id: str) -> Project:
        with self.engine.connect() as connection:
            row = connection.execute(
                text("SELECT id, workspace_id, company_id, name, objective, status, created_at FROM projects WHERE id = :project_id AND workspace_id = :workspace_id"),
                {"project_id": project_id, "workspace_id": workspace_id},
            ).mappings().one_or_none()
        if row is None:
            raise KeyError("Project not found")
        return Project(str(row["id"]), str(row["workspace_id"]), str(row["company_id"]), row["name"], row["objective"], row["status"], row["created_at"].isoformat())

    def update_project_status(self, workspace_id: str, project_id: str, status: str) -> Project:
        with self.engine.begin() as connection:
            row = connection.execute(text("UPDATE projects SET status = :status WHERE id = :project_id AND workspace_id = :workspace_id RETURNING id, workspace_id, company_id, name, objective, status, created_at"), {"status": status, "project_id": project_id, "workspace_id": workspace_id}).mappings().one_or_none()
        if row is None:
            raise KeyError("Project not found")
        return Project(str(row["id"]), str(row["workspace_id"]), str(row["company_id"]), row["name"], row["objective"], row["status"], row["created_at"].isoformat())

    def delete_project(self, workspace_id: str, project_id: str) -> Project:
        with self.engine.begin() as connection:
            row = connection.execute(
                text("DELETE FROM projects WHERE id = :project_id AND workspace_id = :workspace_id RETURNING id, workspace_id, company_id, name, objective, status, created_at"),
                {"project_id": project_id, "workspace_id": workspace_id},
            ).mappings().one_or_none()
        if row is None:
            raise KeyError("Project not found")
        return Project(str(row["id"]), str(row["workspace_id"]), str(row["company_id"]), row["name"], row["objective"], row["status"], row["created_at"].isoformat())

    def delete_company(self, workspace_id: str, company_id: str) -> tuple[Company, list[Project]]:
        with self.engine.begin() as connection:
            project_rows = connection.execute(
                text("SELECT id, workspace_id, company_id, name, objective, status, created_at FROM projects WHERE workspace_id = :workspace_id AND company_id = :company_id"),
                {"workspace_id": workspace_id, "company_id": company_id},
            ).mappings().all()
            row = connection.execute(
                text("DELETE FROM companies WHERE id = :company_id AND workspace_id = :workspace_id RETURNING id, workspace_id, name"),
                {"workspace_id": workspace_id, "company_id": company_id},
            ).mappings().one_or_none()
        if row is None:
            raise KeyError("Company not found")
        projects = [Project(str(project["id"]), str(project["workspace_id"]), str(project["company_id"]), project["name"], project["objective"], project["status"], project["created_at"].isoformat()) for project in project_rows]
        return Company(str(row["id"]), str(row["workspace_id"]), row["name"]), projects

    def project_count(self, workspace_id: str, company_id: str) -> int:
        with self.engine.connect() as connection:
            return connection.execute(text("SELECT count(*) FROM projects WHERE workspace_id = :workspace_id AND company_id = :company_id"), {"workspace_id": workspace_id, "company_id": company_id}).scalar_one()
