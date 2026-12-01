from __future__ import annotations

import json
import hashlib
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from typing import Annotated, Optional

from fastapi import BackgroundTasks, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, StringConstraints

from app.config import load_settings
from app.core.errors import ErrorCode, TruvenError, recovery_action
from app.core.workflows import Job, JobState
from app.services.data_engine import Dataset, assess_quality, clean_dataset, parse_csv, public_dataset, serialize_csv
from app.services.source_inventory import source_inventory_item
from app.services.data_understanding import DataUnderstandingService
from app.services.source_context import confirmed_source_context
from app.services.analysis_planning import AnalysisPlanningService
from app.services.master_dataset_plan import MasterDatasetPlanningService, materialize_master_dataset
from app.services.cleaning_plan import build_cleaning_plan
from app.services.cleaning_execution import execute_cleaning_plan
from app.services.table_reconstruction import preview_reconstructed_table, preview_reconstructed_tables, table_reconstruction_candidate
from app.services.derived_table import approved_table_name, serialize_approved_table
from app.parsers.source_adapter import parse_structured_sources
from app.parsers.pdf_parser import extract_pdf_text
from app.parsers.image_parser import extract_image_text
from app.services.connections import discover_connection
from app.services.insights import build_insight
from app.services.universal_insights import build_universal_insights
from app.services.insight_quality import is_decision_ready_insight
from app.services.agentic_insights import build_agentic_insight_draft
from app.services.forecast_insights import build_forecast_insight_draft
from app.services.forecast_guidance import forecast_guidance
from app.services.chart_planning import build_chart_plan
from app.services.chart_requests import request_chart_view
from app.services.manager_reports import build_manager_report_draft, build_combined_manager_report_draft
from app.services.suggested_questions import suggest_questions
from app.services.filter_planning import build_filter_preview
from app.services.filter_planning import apply_filter_plan
from app.services.imports import ImportRecord, create_import_record
from app.services.storage import build_object_storage
from app.security.auth import AuthenticationError, BearerTokenAuthenticator
from app.security.authorization import AuthorizationError, WorkspaceAccessPolicy
from app.models.workflow import WorkflowRepository
from app.models.workflow import PostgresWorkflowRepository
from app.models.identity import PostgresWorkspaceRepository
from app.models.datasets import PostgresDatasetRepository
from app.models.transformations import PostgresTransformationRepository
from app.models.imports import PostgresImportRepository
from app.models.companies import CompanyProjectRepository, PostgresCompanyProjectRepository
from app.models.exports import ExportRepository, PostgresExportRepository
from app.models.analysis import ConnectionRepository, PostgresConnectionRepository, ProjectInsight, ProjectInsightRepository, PostgresProjectInsightRepository
from app.models.analysis import ToolRunRepository, PostgresToolRunRepository, PostgresAnalysisJobProjectRepository
from app.models.ai_explanations import AIExplanationRepository, PostgresAIExplanationRepository
from app.analysis.tools import execute_and_record
from app.analysis.agentic_execution import execute_agentic_and_record
from app.ai.nvidia import NvidiaLLMProvider
from app.services.ai_explanations import InsightExplanationService
from app.analysis.query_builder import run_analysis_query
from app.services.exports import export_source_clean_csv, export_source_clean_xlsx, render_evidence_pdf, render_manager_report_pdf
from app.services.export_artifacts import persist_clean_version_export, persist_export_artifact
from app.services.project_export_package import build_project_export_package
from app.services.source_clean_output import build_source_clean_output
from app.db import create_database_engine, database_is_ready
from app.services.reviews import PostgresReviewService, ReviewService
from app.services.import_dispatch import PersistentImportWorkflow
from app.services.quality_query import QualityQueryService
from app.services.job_control import JobRetryBudgetExhausted, JobRetryUnavailable, is_durable_import_retry, prepare_failed_job_retry, retry_durable_import
from app.services.job_inputs import JobInputError, job_input_ref, load_job_input, save_job_input
from app.worker.redis_queue import RedisJobQueue


LOGGER = logging.getLogger("truven.api.imports")
SETTINGS = load_settings()
app = FastAPI(title="Truven API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=SETTINGS.cors_origins, allow_methods=["*"], allow_headers=["*"], expose_headers=["X-Correlation-ID"])

DATASETS: dict[str, Dataset] = {}
JOBS: dict[str, Job] = {}
LOCAL_WORKSPACE_ID = "00000000-0000-0000-0000-000000000001"
# This token is deliberately accepted only for the single browser-local
# workspace in development.  Production still requires the configured
# identity provider and a real workspace membership.
LOCAL_DEVELOPMENT_REVIEW_TOKEN = "truven-local-review-token"
# The durable review/audit tables store actor identifiers as UUIDs.  Keep the
# browser-local development identity compatible with that schema so approving
# a queued item works exactly as it does for a real authenticated user.
LOCAL_DEVELOPMENT_REVIEW_USER_ID = "00000000-0000-0000-0000-000000000002"
app.state.authenticator = BearerTokenAuthenticator(SETTINGS.auth_token_subjects)
app.state.workspace_policy = WorkspaceAccessPolicy({})
OBJECT_STORAGE = build_object_storage(SETTINGS)
REVIEW_WORKFLOWS = WorkflowRepository()
REVIEWS = ReviewService(REVIEW_WORKFLOWS)
COMPANY_PROJECTS = CompanyProjectRepository()
EXPORTS = ExportRepository()
CONNECTIONS = ConnectionRepository()
PROJECT_INSIGHTS = ProjectInsightRepository()
ANALYSIS_TOOL_RUNS = ToolRunRepository()
AI_EXPLANATIONS = AIExplanationRepository()
ANALYSIS_PROJECTS: dict[str, str] = {}
ASK_AI_PII_PATTERN = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+|\+?[0-9][0-9\s()\-]{6,}")


def build_persistent_import_dependencies():
    if not (SETTINGS.database_url and SETTINGS.redis_url):
        return None, None, None, None
    engine = create_database_engine(SETTINGS.database_url)
    imports = PostgresImportRepository(engine)
    workflows = PostgresWorkflowRepository(engine)
    queue = RedisJobQueue(SETTINGS.redis_url)
    return PersistentImportWorkflow(
        PostgresWorkspaceRepository(engine),
        workflows,
        queue,
        PostgresDatasetRepository(engine),
        imports,
    ), imports, PostgresReviewService(engine, workflows), queue


(
    PERSISTENT_IMPORT_WORKFLOW,
    PERSISTENT_IMPORT_REPOSITORY,
    PERSISTENT_REVIEW_SERVICE,
    PERSISTENT_JOB_QUEUE,
) = build_persistent_import_dependencies()
PERSISTENT_COMPANY_PROJECTS = PostgresCompanyProjectRepository(create_database_engine(SETTINGS.database_url)) if SETTINGS.database_url else None


class ConnectionRequest(BaseModel):
    left_dataset_id: str
    right_dataset_id: str
    project_id: Optional[str] = None


class InsightRequest(BaseModel):
    metric: Optional[str] = None


class AskAIRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    insight_ids: list[str] = Field(min_length=1, max_length=1)


class AnalysisRequest(BaseModel):
    filters: dict[str, str] = Field(default_factory=dict)
    filter_plan: list[dict] = Field(default_factory=list)
    connection_id: Optional[str] = None


class ProjectAnalysisRequest(BaseModel):
    dataset_ids: Optional[list[str]] = Field(default=None, min_length=1, max_length=100)


class NaturalLanguageFilterRequest(BaseModel):
    request: str = Field(min_length=3, max_length=500)


class ChartViewRequest(BaseModel):
    request: str = Field(min_length=3, max_length=500)


class ReviewCreateRequest(BaseModel):
    workspace_id: str
    subject_ref: str
    project_id: Optional[str] = None
    detail: dict = Field(default_factory=dict)


class ReviewDecisionRequest(BaseModel):
    decision: str
    payload: dict = Field(default_factory=dict)


CompanyProjectName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class CompanyCreateRequest(BaseModel):
    name: CompanyProjectName


class ProjectCreateRequest(BaseModel):
    name: CompanyProjectName
    objective: Optional[str] = Field(default=None, max_length=2000)


class ProjectStatusRequest(BaseModel):
    status: str = Field(pattern="^(ACTIVE|ARCHIVED)$")


class EvidenceExportRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    evidence: dict


EVIDENCE_PDF_FIELD_LIMITS = {"source": 500, "scope": 4000, "confidence": 200, "limitations": 4000}


def normalized_evidence_pdf_input(name: str, evidence: dict) -> tuple[str, dict[str, str]]:
    normalized_name = name.strip()
    if not normalized_name:
        raise ValueError("Kanıt raporu adı boş olamaz.")
    if not isinstance(evidence, dict) or set(evidence) != set(EVIDENCE_PDF_FIELD_LIMITS):
        raise ValueError("Kanıt raporu yalnız kaynak, kapsam, güven ve sınırlılık alanlarını içermelidir.")
    normalized: dict[str, str] = {}
    for field, limit in EVIDENCE_PDF_FIELD_LIMITS.items():
        value = evidence[field]
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Kanıt raporu alanları boş olmayan metin olmalıdır.")
        value = value.strip()
        if len(value) > limit:
            raise ValueError("Kanıt raporu {0} alanı en fazla {1} karakter olabilir.".format(field, limit))
        normalized[field] = value
    return normalized_name, normalized


class ManagerReportPdfRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class CombinedManagerReportRequest(BaseModel):
    insight_ids: list[str] = Field(min_length=1, max_length=5)


class CombinedManagerReportPdfRequest(CombinedManagerReportRequest):
    name: str = Field(min_length=1, max_length=200)


class DatasetExportRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)


def normalized_project_export_package_name(name: str) -> str:
    normalized = name.strip()
    if not normalized:
        raise ValueError("Proje paketi adı boş olamaz.")
    return normalized


def normalized_clean_version_export_input(dataset_version_id: str, export_type: str, name: str) -> tuple[str, str, str]:
    if not isinstance(dataset_version_id, str) or not dataset_version_id:
        raise ValueError("Temiz veri sürümü kimliği geçersiz.")
    normalized_type = export_type.upper()
    if normalized_type not in {"CSV", "XLSX"}:
        raise ValueError("Yalnızca CSV veya XLSX çıktısı oluşturulabilir.")
    normalized_name = name.strip()
    if not normalized_name:
        raise ValueError("Temiz veri çıktısı adı boş olamaz.")
    return dataset_version_id, normalized_type, normalized_name


def normalized_source_clean_output_export_input(dataset_id: str, export_type: str, name: str) -> tuple[str, str, str]:
    if not isinstance(dataset_id, str) or not dataset_id:
        raise ValueError("Kaynak veri seti kimliği geçersiz.")
    normalized_type = export_type.upper()
    if normalized_type not in {"CSV", "XLSX"}:
        raise ValueError("Yalnızca CSV veya XLSX çıktısı oluşturulabilir.")
    normalized_name = name.strip()
    if not normalized_name:
        raise ValueError("Kaynak temiz çıktısı adı boş olamaz.")
    return dataset_id, normalized_type, normalized_name


def normalized_source_group_output_export_input(source_type: str, export_type: str, name: str) -> tuple[str, str, str]:
    normalized_source_type = source_type.upper()
    if normalized_source_type not in {"IMAGE", "TABLE", "DOCUMENT"}:
        raise ValueError("Kaynak türü IMAGE, TABLE veya DOCUMENT olmalıdır.")
    normalized_export_type = export_type.upper()
    if normalized_export_type not in {"CSV", "XLSX"}:
        raise ValueError("Yalnızca CSV veya XLSX çıktısı oluşturulabilir.")
    normalized_name = name.strip()
    if not normalized_name:
        raise ValueError("Kaynak grubu çıktısı adı boş olamaz.")
    return normalized_source_type, normalized_export_type, normalized_name


class MasterDatasetPlanReviewRequest(BaseModel):
    plan: dict


class CleaningPlanReviewRequest(BaseModel):
    plan: Optional[dict] = None


def company_project_repository():
    return PERSISTENT_COMPANY_PROJECTS or COMPANY_PROJECTS


def connection_repository():
    return PostgresConnectionRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else CONNECTIONS


def project_insight_repository():
    return PostgresProjectInsightRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else PROJECT_INSIGHTS


def ai_explanation_repository():
    return PostgresAIExplanationRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else AI_EXPLANATIONS


def insight_explanation_service():
    provider = NvidiaLLMProvider(SETTINGS.llm) if SETTINGS.llm.enabled else None
    return InsightExplanationService(ai_explanation_repository(), provider, SETTINGS.llm.provider, SETTINGS.llm.model)


def data_understanding_service():
    return DataUnderstandingService(NvidiaLLMProvider(SETTINGS.llm) if SETTINGS.llm.enabled else None)


def analysis_planning_service():
    return AnalysisPlanningService(NvidiaLLMProvider(SETTINGS.llm) if SETTINGS.llm.enabled else None)


def suggested_question_service():
    return NvidiaLLMProvider(SETTINGS.llm) if SETTINGS.llm.enabled else None


def chart_request_service():
    return NvidiaLLMProvider(SETTINGS.llm) if SETTINGS.llm.enabled else None


def manager_report_service():
    return NvidiaLLMProvider(SETTINGS.llm) if SETTINGS.llm.enabled else None


def master_dataset_planning_service():
    return MasterDatasetPlanningService(NvidiaLLMProvider(SETTINGS.llm) if SETTINGS.llm.enabled else None)


def transformation_repository():
    if PERSISTENT_COMPANY_PROJECTS is None:
        return None
    return PostgresTransformationRepository(PERSISTENT_COMPANY_PROJECTS.engine)


def persist_project_clean_version(
    workspace_id: str,
    project_id: str,
    dataset_id: str,
    plan: dict,
    *,
    idempotency_key: Optional[str] = None,
    storage_ref: Optional[str] = None,
) -> dict:
    """Create one immutable clean version, retaining both source and history."""
    datasets = getattr(PERSISTENT_IMPORT_WORKFLOW, "_datasets", None)
    if datasets is None:
        raise RuntimeError("Persistent clean dataset storage is unavailable")
    raw_version = datasets.get_raw_version_for_project(workspace_id, project_id, dataset_id)
    effective_idempotency_key = idempotency_key or "{0}:cleaning.v2".format(raw_version.id)
    existing = datasets.find_clean_version(dataset_id, effective_idempotency_key)
    if existing is not None:
        return {"id": existing.id, "dataset_id": dataset_id, "row_count": existing.row_count, "reused": True}
    dataset = load_project_dataset(workspace_id, project_id, dataset_id)
    prepared = execute_cleaning_plan(dataset, plan)
    effective_storage_ref = storage_ref or "clean/{0}/{1}/approved-cleaning.csv".format(workspace_id, dataset_id)
    OBJECT_STORAGE.put(effective_storage_ref, prepared["content"])
    version = datasets.create_clean_version(dataset_id, raw_version.id, effective_storage_ref, len(prepared["rows"]), "cleaning.v1", idempotency_key=effective_idempotency_key)
    repository = transformation_repository()
    if repository is not None:
        repository.record(version.id, "cleaning.v1", prepared["history"])
    return {"id": version.id, "dataset_id": dataset_id, "row_count": version.row_count, "reused": False, "history": prepared["history"]}


def clean_version_payload(result: dict) -> dict:
    return {"clean_version_id": result["id"], "dataset_id": result["dataset_id"], "row_count": result["row_count"], "reused": result["reused"], "history": result.get("history")}


def export_record_payload(record) -> dict:
    return {"id": record.id, "name": record.name, "export_type": record.export_type, "state": record.state, "created_at": record.created_at, "storage_ref": record.storage_ref}


def link_background_job_to_project(job_id: str, project_id: str) -> None:
    if PERSISTENT_COMPANY_PROJECTS:
        PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).link(job_id, project_id)
    else:
        ANALYSIS_PROJECTS[job_id] = project_id


def project_dataset_records(workspace_id: str, project_id: str):
    persistent_datasets = getattr(PERSISTENT_IMPORT_WORKFLOW, "_datasets", None)
    if persistent_datasets is not None:
        return persistent_datasets.list_for_project(workspace_id, project_id)
    return [item for item in DATASETS.values() if item.workspace_id == workspace_id and getattr(item, "project_id", None) == project_id]


def project_analysis_dataset_ids(workspace_id: str, project_id: str, requested_ids: Optional[list[str]]) -> list[str]:
    available_ids = [record.id for record in project_dataset_records(workspace_id, project_id)]
    if requested_ids is None:
        return available_ids
    if any(not dataset_id or dataset_id != dataset_id.strip() for dataset_id in requested_ids):
        raise HTTPException(422, "Seçilen kaynak kimlikleri geçerli değil.")
    if len(set(requested_ids)) != len(requested_ids):
        raise HTTPException(422, "Aynı kaynak birden fazla seçilemez.")
    available = set(available_ids)
    if any(dataset_id not in available for dataset_id in requested_ids):
        raise HTTPException(422, "Seçilen kaynaklardan biri bu projede bulunamadı.")
    return list(requested_ids)


def agentic_source_scope(workspace_id: str, project_id: str, active_dataset_id: str) -> dict:
    """Record exactly which project source was used for one evidence run.

    The current source-level agents must not imply that separate project files
    were joined or interpreted together.  This scope is persisted with the
    analysis run and later rendered with the insight draft.
    """
    included, excluded, related_sources = [], [], []
    active = load_project_dataset(workspace_id, project_id, active_dataset_id)
    for record in project_dataset_records(workspace_id, project_id):
        if record.id == active_dataset_id:
            included.append({"dataset_id": record.id, "name": record.name})
        else:
            try:
                related = load_project_dataset(workspace_id, project_id, record.id)
                context = confirmed_source_context(active, related)
            except (KeyError, StopIteration):
                context = []
            if context:
                related_sources.append({"dataset_id": record.id, "name": record.name, "context": context})
                reason = "Bu kaynak doğrudan bu hesapta kullanılmadı; ancak ortak zaman veya kategori bağlamı doğrulandı."
            else:
                reason = "Bu kaynak ayrı tutuldu; bu bulguya ilişkin doğrulanmış bağlantı henüz kurulmadı."
            excluded.append({"dataset_id": record.id, "name": record.name, "reason": reason})
    return {"included": included, "excluded": excluded, "related_sources": related_sources, "relationship_status": "CONTEXT_CONFIRMED" if related_sources else "NOT_EVALUATED"}


def project_export_records(workspace_id: str, project_id: str):
    return export_repository().list_for_project(workspace_id, project_id)


def export_repository():
    if PERSISTENT_COMPANY_PROJECTS:
        return PostgresExportRepository(PERSISTENT_COMPANY_PROJECTS.engine)
    if not hasattr(PostgresExportRepository, "list_for_project"):
        return PostgresExportRepository(None)
    return EXPORTS


def project_pending_reviews(workspace_id: str, project_id: str):
    if PERSISTENT_REVIEW_SERVICE is not None:
        return PERSISTENT_REVIEW_SERVICE.list_pending_for_project(workspace_id, project_id)
    return [item for item in REVIEWS._items.values() if item.workspace_id == workspace_id and item.project_id == project_id and item.state == "PENDING"]


def project_workflow_jobs(workspace_id: str, project_id: str):
    if PERSISTENT_COMPANY_PROJECTS is not None:
        return PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine).list_for_project(workspace_id, project_id)
    jobs = []
    seen = set()
    project_dataset_ids = {dataset.id for dataset in DATASETS.values() if dataset.workspace_id == workspace_id and getattr(dataset, "project_id", None) == project_id}
    for job in JOBS.values():
        if job.workspace_id == workspace_id and any(version_id in project_dataset_ids for version_id in job.dataset_version_ids):
            jobs.append(job)
            seen.add(job.job_id)
    for job in REVIEW_WORKFLOWS.list_all():
        if job.workspace_id != workspace_id or job.id in seen:
            continue
        if ANALYSIS_PROJECTS.get(job.id) == project_id or any(version_id in project_dataset_ids for version_id in job.dataset_version_ids):
            jobs.append(job)
            seen.add(job.id)
    return jobs


def project_workflow_job(workspace_id: str, project_id: str, job_id: str):
    if PERSISTENT_COMPANY_PROJECTS is not None:
        try:
            return PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine).get_for_project(workspace_id, project_id, job_id)
        except KeyError:
            return None
    return next(
        (job for job in project_workflow_jobs(workspace_id, project_id) if getattr(job, "id", getattr(job, "job_id", "")) == job_id),
        None,
    )


def latest_completed_project_agentic_analysis_job(workspace_id: str, project_id: str):
    jobs = completed_project_agentic_analysis_jobs(workspace_id, project_id, limit=1)
    return jobs[0] if jobs else None


def completed_project_agentic_analysis_jobs(workspace_id: str, project_id: str, limit: int = 8):
    if PERSISTENT_COMPANY_PROJECTS is not None:
        return PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine).list_linked_for_project_step(
            workspace_id,
            project_id,
            "project-analysis-complete",
            JobState.COMPLETED.value,
            limit=limit,
        )
    candidates = [
        job
        for job in REVIEW_WORKFLOWS.list_all()
        if job.workspace_id == workspace_id
        and ANALYSIS_PROJECTS.get(job.id) == project_id
        and job.current_step == "project-analysis-complete"
        and (job.state.value if isinstance(job.state, JobState) else job.state) == JobState.COMPLETED.value
    ]
    return sorted(candidates, key=lambda job: (job.created_at or "", job.id), reverse=True)[:limit]


def project_active_workflow_jobs(workspace_id: str, project_id: str):
    if PERSISTENT_COMPANY_PROJECTS is not None:
        return PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine).list_active_for_project(workspace_id, project_id)
    return [
        job
        for job in project_workflow_jobs(workspace_id, project_id)
        if (job.state.value if isinstance(job.state, JobState) else job.state) in {JobState.QUEUED.value, JobState.RUNNING.value}
    ]


def project_open_workflow_jobs(workspace_id: str, project_id: str):
    if PERSISTENT_COMPANY_PROJECTS is not None:
        return PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine).list_open_for_project(workspace_id, project_id)
    open_states = {
        JobState.QUEUED.value,
        JobState.RUNNING.value,
        JobState.WAITING_FOR_REVIEW.value,
        JobState.PAUSED.value,
    }
    return [
        job
        for job in project_workflow_jobs(workspace_id, project_id)
        if (job.state.value if isinstance(job.state, JobState) else job.state) in open_states
    ]


def compact_project_name(name: str) -> str:
    compact_name = " ".join(name.split()) or "Adsız proje"
    if len(compact_name) > 64:
        return compact_name[:61].rstrip() + "..."
    return compact_name


def company_deletion_conflict_detail(projects) -> str:
    names = []
    for project in projects[:3]:
        names.append(f'"{compact_project_name(project.name)}"')
    remaining = len(projects) - len(names)
    listed = ", ".join(names)
    if remaining > 0:
        listed = f"{listed} ve {remaining} proje daha"
    return f"Açık işi olan projeler: {listed}. Silmeden önce bu işleri iptal edin veya tamamlayın."


PROJECT_JOB_STATE_PRIORITY = {
    JobState.RUNNING.value: 0,
    JobState.QUEUED.value: 1,
    JobState.WAITING_FOR_REVIEW.value: 2,
    JobState.PAUSED.value: 3,
    JobState.FAILED.value: 4,
}


def order_project_job_payloads(items: list[dict]) -> list[dict]:
    recent_first = sorted(items, key=lambda item: item.get("created_at") or "", reverse=True)
    return sorted(recent_first, key=lambda item: PROJECT_JOB_STATE_PRIORITY.get(item.get("state"), 5))


def ai_explanation_job_input(job, project_id: str) -> Optional[str]:
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="ai-explanation",
        )
    except JobInputError:
        return None
    if set(envelope.payload) != {"insight_id"}:
        return None
    insight_id = envelope.payload["insight_id"]
    if not isinstance(insight_id, str) or not insight_id or insight_id not in job.dataset_version_ids:
        return None
    insight, _ = resolve_project_insight_for_ai(job.workspace_id, project_id, insight_id)
    if insight is None:
        return None
    return insight_id


def ai_explanation_retry_input(job, project_id: str) -> Optional[str]:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or not str(getattr(job, "current_step", "")).startswith("ai-explanation"):
        return None
    return ai_explanation_job_input(job, project_id)


def ask_ai_job_input(job, project_id: str) -> Optional[AskAIRequest]:
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="ask-ai",
        )
    except JobInputError:
        return None
    if set(envelope.payload) != {"insight_id", "question"}:
        return None
    insight_id = envelope.payload["insight_id"]
    question = envelope.payload["question"]
    if not isinstance(insight_id, str) or not insight_id or insight_id not in job.dataset_version_ids:
        return None
    if not isinstance(question, str) or question != question.strip() or not question or len(question) > 1000:
        return None
    if ASK_AI_PII_PATTERN.search(question):
        return None
    request = AskAIRequest(question=question, insight_ids=[insight_id])
    try:
        insight, _, canonical_question = resolve_ask_ai_context(job.workspace_id, project_id, request)
    except HTTPException:
        return None
    if insight.id != insight_id or canonical_question != question:
        return None
    return request


def ask_ai_retry_input(job, project_id: str) -> Optional[AskAIRequest]:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or not str(getattr(job, "current_step", "")).startswith("ask-ai"):
        return None
    return ask_ai_job_input(job, project_id)


def manager_report_draft_job_input(job, project_id: str) -> Optional[list[str]]:
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="manager-report-draft",
        )
    except JobInputError:
        return None
    if set(envelope.payload) != {"insight_ids"}:
        return None
    insight_ids = envelope.payload["insight_ids"]
    if not isinstance(insight_ids, list) or not 1 <= len(insight_ids) <= 5:
        return None
    if any(not isinstance(insight_id, str) or not insight_id for insight_id in insight_ids):
        return None
    if len(set(insight_ids)) != len(insight_ids) or insight_ids != list(job.dataset_version_ids):
        return None
    try:
        combined_manager_report_inputs(job.workspace_id, project_id, insight_ids)
    except HTTPException:
        return None
    return list(insight_ids)


def manager_report_draft_retry_input(job, project_id: str) -> Optional[list[str]]:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or not str(getattr(job, "current_step", "")).startswith("manager-report-draft"):
        return None
    return manager_report_draft_job_input(job, project_id)


def combined_manager_report_pdf_job_input(job, project_id: str) -> Optional[tuple[list[str], str]]:
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="combined-manager-report-pdf",
        )
    except JobInputError:
        return None
    if set(envelope.payload) != {"insight_ids", "name"}:
        return None
    insight_ids = envelope.payload["insight_ids"]
    name = envelope.payload["name"]
    if not isinstance(insight_ids, list) or not 1 <= len(insight_ids) <= 5:
        return None
    if any(not isinstance(insight_id, str) or not insight_id for insight_id in insight_ids):
        return None
    if len(set(insight_ids)) != len(insight_ids) or insight_ids != list(job.dataset_version_ids):
        return None
    if not isinstance(name, str) or name != name.strip() or not name or len(name) > 200:
        return None
    try:
        combined_manager_report_inputs(job.workspace_id, project_id, insight_ids)
    except HTTPException:
        return None
    return list(insight_ids), name


def combined_manager_report_pdf_retry_input(job, project_id: str) -> Optional[tuple[list[str], str]]:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or getattr(job, "current_step", "") not in {"combined-manager-report-planning", "combined-manager-report-rendering"}:
        return None
    return combined_manager_report_pdf_job_input(job, project_id)


def manager_report_pdf_job_input(job, project_id: str) -> Optional[tuple[str, str]]:
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="manager-report-pdf",
        )
    except JobInputError:
        return None
    if set(envelope.payload) != {"insight_id", "name"}:
        return None
    insight_id = envelope.payload["insight_id"]
    name = envelope.payload["name"]
    if not isinstance(insight_id, str) or not insight_id or list(job.dataset_version_ids) != [insight_id]:
        return None
    if not isinstance(name, str) or name != name.strip() or not name or len(name) > 200:
        return None
    try:
        manager_report_input_for_insight(job.workspace_id, project_id, insight_id)
    except HTTPException:
        return None
    return insight_id, name


def manager_report_pdf_retry_input(job, project_id: str) -> Optional[tuple[str, str]]:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or getattr(job, "current_step", "") not in {"manager-report-planning", "manager-report-rendering"}:
        return None
    return manager_report_pdf_job_input(job, project_id)


def evidence_pdf_job_input(job, project_id: str) -> Optional[tuple[str, dict[str, str]]]:
    if list(job.dataset_version_ids):
        return None
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="evidence-pdf",
        )
    except JobInputError:
        return None
    if set(envelope.payload) != {"name", "evidence"}:
        return None
    try:
        name, evidence = normalized_evidence_pdf_input(envelope.payload["name"], envelope.payload["evidence"])
    except (AttributeError, TypeError, ValueError):
        return None
    if name != envelope.payload["name"] or evidence != envelope.payload["evidence"]:
        return None
    try:
        company_project_repository().get_project(job.workspace_id, project_id)
    except KeyError:
        return None
    return name, evidence


def evidence_pdf_retry_input(job, project_id: str) -> Optional[tuple[str, dict[str, str]]]:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or getattr(job, "current_step", "") not in {"evidence-pdf-planning", "evidence-pdf-rendering"}:
        return None
    return evidence_pdf_job_input(job, project_id)


def project_export_package_job_input(job, project_id: str) -> Optional[str]:
    if list(job.dataset_version_ids):
        return None
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="project-export-package",
        )
    except JobInputError:
        return None
    if set(envelope.payload) != {"name"}:
        return None
    try:
        name = normalized_project_export_package_name(envelope.payload["name"])
    except (AttributeError, TypeError, ValueError):
        return None
    if name != envelope.payload["name"] or len(name) > 200:
        return None
    try:
        company_project_repository().get_project(job.workspace_id, project_id)
    except KeyError:
        return None
    return name


def project_export_package_retry_input(job, project_id: str) -> Optional[str]:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or getattr(job, "current_step", "") not in {"export-package-planning", "export-package-building"}:
        return None
    return project_export_package_job_input(job, project_id)


def clean_version_export_job_input(job, project_id: str) -> Optional[tuple[str, str, str]]:
    if not str(getattr(job, "current_step", "")).startswith("clean-export-"):
        return None
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="clean-version-export",
        )
    except JobInputError:
        return None
    if set(envelope.payload) != {"dataset_version_id", "export_type", "name"}:
        return None
    try:
        dataset_version_id, export_type, name = normalized_clean_version_export_input(
            envelope.payload["dataset_version_id"],
            envelope.payload["export_type"],
            envelope.payload["name"],
        )
    except (AttributeError, TypeError, ValueError):
        return None
    if [dataset_version_id] != list(job.dataset_version_ids):
        return None
    if export_type != envelope.payload["export_type"] or name != envelope.payload["name"] or len(name) > 200:
        return None
    datasets = getattr(PERSISTENT_IMPORT_WORKFLOW, "_datasets", None)
    if datasets is None:
        return None
    try:
        clean_version = datasets.get_version_for_project(job.workspace_id, project_id, dataset_version_id)
    except (KeyError, StopIteration):
        return None
    if not clean_version.parent_version_id or clean_version.operation_id != "cleaning.v1":
        return None
    return dataset_version_id, export_type, name


def clean_version_export_retry_input(job, project_id: str) -> Optional[tuple[str, str, str]]:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or getattr(job, "current_step", "") not in {"clean-export-planning", "clean-export-rendering"}:
        return None
    return clean_version_export_job_input(job, project_id)


def source_clean_output_export_job_input(job, project_id: str) -> Optional[tuple[str, str, str]]:
    if not str(getattr(job, "current_step", "")).startswith("source-output-export-"):
        return None
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="source-clean-output-export",
        )
    except JobInputError:
        return None
    if set(envelope.payload) != {"dataset_id", "export_type", "name"}:
        return None
    try:
        dataset_id, export_type, name = normalized_source_clean_output_export_input(
            envelope.payload["dataset_id"],
            envelope.payload["export_type"],
            envelope.payload["name"],
        )
    except (AttributeError, TypeError, ValueError):
        return None
    if [dataset_id] != list(job.dataset_version_ids):
        return None
    if export_type != envelope.payload["export_type"] or name != envelope.payload["name"] or len(name) > 200:
        return None
    try:
        dataset = load_project_dataset(job.workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration):
        return None
    if tuple(dataset.columns) not in {("image", "text", "confidence"), ("page", "text")}:
        return None
    return dataset_id, export_type, name


def source_clean_output_export_retry_input(job, project_id: str) -> Optional[tuple[str, str, str]]:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or getattr(job, "current_step", "") not in {"source-output-export-planning", "source-output-export-rendering"}:
        return None
    return source_clean_output_export_job_input(job, project_id)


def source_group_output_export_job_input(job, project_id: str) -> Optional[tuple[str, str, str]]:
    if not str(getattr(job, "current_step", "")).startswith("source-group-export-") or list(job.dataset_version_ids):
        return None
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="source-group-output-export",
        )
    except JobInputError:
        return None
    if set(envelope.payload) != {"source_type", "export_type", "name"}:
        return None
    try:
        source_type, export_type, name = normalized_source_group_output_export_input(
            envelope.payload["source_type"],
            envelope.payload["export_type"],
            envelope.payload["name"],
        )
    except (AttributeError, TypeError, ValueError):
        return None
    if source_type != envelope.payload["source_type"] or export_type != envelope.payload["export_type"] or name != envelope.payload["name"] or len(name) > 200:
        return None
    try:
        company_project_repository().get_project(job.workspace_id, project_id)
    except KeyError:
        return None
    return source_type, export_type, name


def source_group_output_export_retry_input(job, project_id: str) -> Optional[tuple[str, str, str]]:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or getattr(job, "current_step", "") not in {"source-group-export-planning", "source-group-export-rendering"}:
        return None
    return source_group_output_export_job_input(job, project_id)


def data_understanding_job_input(job, project_id: str) -> Optional[str]:
    if not str(getattr(job, "current_step", "")).startswith("data-understanding-"):
        return None
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="data-understanding",
        )
    except JobInputError:
        return None
    if set(envelope.payload) != {"dataset_id"}:
        return None
    dataset_id = envelope.payload["dataset_id"]
    if not isinstance(dataset_id, str) or not dataset_id or list(job.dataset_version_ids) != [dataset_id]:
        return None
    return dataset_id


def data_understanding_retry_input(job, project_id: str) -> Optional[str]:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or getattr(job, "current_step", "") not in {"data-understanding-planning", "data-understanding-fields"}:
        return None
    return data_understanding_job_input(job, project_id)


def analysis_plan_job_input(job, project_id: str) -> Optional[str]:
    if not str(getattr(job, "current_step", "")).startswith("analysis-plan-"):
        return None
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="analysis-plan",
        )
    except JobInputError:
        return None
    if set(envelope.payload) != {"dataset_id"}:
        return None
    dataset_id = envelope.payload["dataset_id"]
    if not isinstance(dataset_id, str) or not dataset_id or list(job.dataset_version_ids) != [dataset_id]:
        return None
    return dataset_id


def analysis_plan_retry_input(job, project_id: str) -> Optional[str]:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or getattr(job, "current_step", "") not in {"analysis-plan-planning", "analysis-plan-profile"}:
        return None
    return analysis_plan_job_input(job, project_id)


def normalized_filter_preview_request(request_text: object) -> str:
    if not isinstance(request_text, str):
        raise ValueError("Filtre isteği metin olmalıdır.")
    normalized = request_text.strip()
    if not 3 <= len(normalized) <= 500:
        raise ValueError("Filtre isteği 3 ile 500 karakter arasında olmalıdır.")
    return normalized


def normalized_chart_request_text(request_text: object) -> str:
    if not isinstance(request_text, str):
        raise ValueError("Görsel isteği metin olmalıdır.")
    normalized = request_text.strip()
    if not 3 <= len(normalized) <= 500:
        raise ValueError("Görsel isteği 3 ile 500 karakter arasında olmalıdır.")
    return normalized


def filter_preview_job_input(job, project_id: str) -> Optional[tuple[str, str]]:
    if not str(getattr(job, "current_step", "")).startswith("filter-preview-"):
        return None
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="filter-preview",
        )
    except JobInputError:
        return None
    if set(envelope.payload) != {"dataset_id", "request_text"}:
        return None
    dataset_id = envelope.payload["dataset_id"]
    try:
        request_text = normalized_filter_preview_request(envelope.payload["request_text"])
    except ValueError:
        return None
    if not isinstance(dataset_id, str) or not dataset_id or list(job.dataset_version_ids) != [dataset_id]:
        return None
    if request_text != envelope.payload["request_text"]:
        return None
    return dataset_id, request_text


def filter_preview_retry_input(job, project_id: str) -> Optional[tuple[str, str]]:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or getattr(job, "current_step", "") not in {"filter-preview-planning", "filter-preview-matching"}:
        return None
    return filter_preview_job_input(job, project_id)


def master_dataset_plan_job_input(job, project_id: str) -> bool:
    if getattr(job, "current_step", "") not in {"master-dataset-planning", "master-dataset-plan-review", "master-dataset-plan-complete"}:
        return False
    if list(job.dataset_version_ids):
        return False
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="master-dataset-plan",
        )
    except JobInputError:
        return False
    return envelope.payload == {}


def master_dataset_plan_retry_input(job, project_id: str) -> bool:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or getattr(job, "current_step", "") not in {"master-dataset-planning", "master-dataset-plan-review"}:
        return False
    return master_dataset_plan_job_input(job, project_id)


def cleaning_plan_job_input(job, project_id: str) -> Optional[str]:
    if getattr(job, "current_step", "") not in {"cleaning-plan-planning", "cleaning-plan-fields", "cleaning-plan-complete"}:
        return None
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="cleaning-plan",
        )
    except JobInputError:
        return None
    if set(envelope.payload) != {"dataset_id"}:
        return None
    dataset_id = envelope.payload["dataset_id"]
    if not isinstance(dataset_id, str) or not dataset_id or list(job.dataset_version_ids) != [dataset_id]:
        return None
    return dataset_id


def cleaning_plan_retry_input(job, project_id: str) -> Optional[str]:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or getattr(job, "current_step", "") not in {"cleaning-plan-planning", "cleaning-plan-fields"}:
        return None
    return cleaning_plan_job_input(job, project_id)


def low_risk_cleaning_job_input(job, project_id: str) -> Optional[str]:
    if getattr(job, "current_step", "") not in {"cleaning-planning", "cleaning-apply", "cleaning-version", "cleaning-complete"}:
        return None
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="cleaning-apply",
        )
    except JobInputError:
        return None
    if set(envelope.payload) != {"dataset_id"}:
        return None
    dataset_id = envelope.payload["dataset_id"]
    if not isinstance(dataset_id, str) or not dataset_id or list(job.dataset_version_ids) != [dataset_id]:
        return None
    return dataset_id


def low_risk_cleaning_retry_input(job, project_id: str) -> Optional[str]:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or getattr(job, "current_step", "") not in {"cleaning-planning", "cleaning-apply", "cleaning-version"}:
        return None
    return low_risk_cleaning_job_input(job, project_id)


def normalized_agentic_analysis_payload(workspace_id: str, project_id: str, dataset: Dataset, request: AnalysisRequest) -> dict:
    filters = dict(request.filters)
    if len(filters) > 50:
        raise ValueError("En fazla 50 doğrudan filtre kullanılabilir.")
    if set(filters) - set(dataset.columns):
        raise ValueError("Filtre alanı seçili veri setinde bulunamadı.")
    if any(not isinstance(field, str) or not field or not isinstance(value, str) or len(value) > 500 for field, value in filters.items()):
        raise ValueError("Filtre alanları ve değerleri geçersiz.")

    filter_plan = []
    for item in request.filter_plan:
        if not isinstance(item, dict) or not {"field", "operator", "value"}.issubset(item) or set(item) - {"field", "operator", "value", "label"}:
            raise ValueError("Filtre planı alanları geçersiz.")
        normalized_item = {"field": item["field"], "operator": item["operator"], "value": item["value"]}
        if "label" in item:
            normalized_item["label"] = item["label"]
        if any(not isinstance(normalized_item[field], str) or not normalized_item[field] or len(normalized_item[field]) > 500 for field in normalized_item):
            raise ValueError("Filtre planı değerleri geçersiz.")
        filter_plan.append(normalized_item)
    if filters and filter_plan:
        raise ValueError("Tek analizde yalnız bir filtre biçimi kullanılabilir.")
    if filter_plan:
        apply_filter_plan(dataset, filter_plan)

    connection_id = request.connection_id.strip() if isinstance(request.connection_id, str) else None
    connection_id = connection_id or None
    if connection_id is not None and len(connection_id) > 200:
        raise ValueError("Bağlantı kimliği geçersiz.")
    if connection_id is not None and filter_plan:
        raise ValueError("Bağlantılı analizde doğrulanmış filtre planı kullanılamaz.")
    if connection_id is not None:
        analysis_join_context(workspace_id, project_id, dataset.id, connection_id)
    return {
        "dataset_id": dataset.id,
        "filters": filters,
        "filter_plan": filter_plan,
        "connection_id": connection_id,
    }


def single_agentic_analysis_job_input(job, project_id: str) -> Optional[tuple[str, AnalysisRequest]]:
    if getattr(job, "current_step", "") not in {"analysis-query", "analysis-planning", "analysis-tools", "analysis-evidence", "analysis-complete"}:
        return None
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="single-agentic-analysis",
        )
    except JobInputError:
        return None
    if set(envelope.payload) != {"dataset_id", "filters", "filter_plan", "connection_id"}:
        return None
    dataset_id = envelope.payload["dataset_id"]
    if not isinstance(dataset_id, str) or not dataset_id or list(job.dataset_version_ids) != [dataset_id]:
        return None
    try:
        dataset = load_project_dataset(job.workspace_id, project_id, dataset_id)
        request = AnalysisRequest(
            filters=envelope.payload["filters"],
            filter_plan=envelope.payload["filter_plan"],
            connection_id=envelope.payload["connection_id"],
        )
        normalized = normalized_agentic_analysis_payload(job.workspace_id, project_id, dataset, request)
    except (HTTPException, KeyError, StopIteration, TypeError, ValueError):
        return None
    if normalized != envelope.payload:
        return None
    return dataset_id, request


def single_agentic_analysis_retry_input(job, project_id: str) -> Optional[tuple[str, AnalysisRequest]]:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or getattr(job, "current_step", "") not in {"analysis-query", "analysis-planning", "analysis-tools", "analysis-evidence"}:
        return None
    return single_agentic_analysis_job_input(job, project_id)


def stored_job_input_exists(workspace_id: str, job_id: str) -> bool:
    try:
        OBJECT_STORAGE.get(job_input_ref(workspace_id, job_id))
        return True
    except Exception:
        return False


def project_agentic_analysis_job_input(job, project_id: str) -> bool:
    if getattr(job, "current_step", "") not in {"project-analysis-planning", "project-analysis-sources", "project-analysis-evidence", "project-analysis-complete"}:
        return False
    dataset_ids = list(job.dataset_version_ids)
    if any(not isinstance(dataset_id, str) or not dataset_id for dataset_id in dataset_ids) or len(set(dataset_ids)) != len(dataset_ids):
        return False
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="project-agentic-analysis",
        )
    except JobInputError:
        return False
    return envelope.payload == {} or envelope.payload == {"dataset_ids": dataset_ids}


def project_agentic_analysis_retry_input(job, project_id: str) -> bool:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or getattr(job, "current_step", "") not in {"project-analysis-planning", "project-analysis-sources", "project-analysis-evidence"}:
        return False
    return project_agentic_analysis_job_input(job, project_id)


def suggested_questions_job_input(job, project_id: str) -> Optional[str]:
    if getattr(job, "current_step", "") not in {"suggested-questions-planning", "suggested-questions-generating", "suggested-questions-complete"}:
        return None
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="suggested-questions",
        )
    except JobInputError:
        return None
    if set(envelope.payload) != {"analysis_job_id"}:
        return None
    analysis_job_id = envelope.payload["analysis_job_id"]
    if not isinstance(analysis_job_id, str) or not analysis_job_id or list(job.dataset_version_ids) != [analysis_job_id]:
        return None
    try:
        agentic_runs_for_job(job.workspace_id, project_id, analysis_job_id)
    except Exception:
        return None
    return analysis_job_id


def suggested_questions_retry_input(job, project_id: str) -> Optional[str]:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or getattr(job, "current_step", "") not in {"suggested-questions-planning", "suggested-questions-generating"}:
        return None
    return suggested_questions_job_input(job, project_id)


def chart_request_job_input(job, project_id: str) -> Optional[tuple[str, str]]:
    if getattr(job, "current_step", "") not in {"chart-request-planning", "chart-request-rendering", "chart-request-complete"}:
        return None
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="chart-request",
        )
    except JobInputError:
        return None
    if set(envelope.payload) != {"analysis_job_id", "request_text"}:
        return None
    analysis_job_id = envelope.payload["analysis_job_id"]
    try:
        request_text = normalized_chart_request_text(envelope.payload["request_text"])
    except ValueError:
        return None
    if not isinstance(analysis_job_id, str) or not analysis_job_id or list(job.dataset_version_ids) != [analysis_job_id]:
        return None
    if request_text != envelope.payload["request_text"]:
        return None
    try:
        agentic_runs_for_job(job.workspace_id, project_id, analysis_job_id)
    except Exception:
        return None
    return analysis_job_id, request_text


def chart_request_retry_input(job, project_id: str) -> Optional[tuple[str, str]]:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or getattr(job, "current_step", "") not in {"chart-request-planning", "chart-request-rendering"}:
        return None
    return chart_request_job_input(job, project_id)


def project_import_job_input(job, project_id: str) -> Optional[ImportRecord]:
    if getattr(job, "current_step", "") not in {"import-uploaded", "import-validating", "import-processing", "import-complete"}:
        return None
    if list(job.dataset_version_ids):
        return None
    try:
        envelope = load_job_input(
            OBJECT_STORAGE,
            workspace_id=job.workspace_id,
            project_id=project_id,
            job_id=job.id,
            expected_job_type="project-import",
        )
    except JobInputError:
        return None
    required = {"id", "workspace_id", "filename", "sha256", "byte_size", "storage_ref", "created_at"}
    if set(envelope.payload) != required:
        return None
    payload = envelope.payload
    if payload["workspace_id"] != job.workspace_id:
        return None
    if not isinstance(payload["id"], str) or not payload["id"] or "/" in payload["id"] or "\\" in payload["id"]:
        return None
    if not isinstance(payload["filename"], str) or not payload["filename"] or Path(payload["filename"]).name != payload["filename"]:
        return None
    if not isinstance(payload["sha256"], str) or re.fullmatch(r"[0-9a-f]{64}", payload["sha256"]) is None:
        return None
    if type(payload["byte_size"]) is not int or payload["byte_size"] < 0:
        return None
    expected_ref = "raw/{0}/{1}/{2}".format(job.workspace_id, payload["id"], payload["filename"])
    if payload["storage_ref"] != expected_ref:
        return None
    if not isinstance(payload["created_at"], str) or not payload["created_at"]:
        return None
    try:
        datetime.fromisoformat(payload["created_at"])
        return ImportRecord(**payload)
    except (TypeError, ValueError):
        return None


def project_import_retry_input(job, project_id: str) -> Optional[tuple[ImportRecord, bytes]]:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value or getattr(job, "current_step", "") not in {"import-uploaded", "import-validating", "import-processing"}:
        return None
    record = project_import_job_input(job, project_id)
    if record is None:
        return None
    try:
        content = OBJECT_STORAGE.get(record.storage_ref)
    except Exception:
        return None
    if len(content) != record.byte_size or hashlib.sha256(content).hexdigest() != record.sha256:
        return None
    return record, content


@dataclass(frozen=True)
class ProjectJobRetryPlan:
    kind: str
    payload: object


PROJECT_JOB_RETRY_RESOLVERS = (
    ("project-import", project_import_retry_input),
    ("ai-explanation", ai_explanation_retry_input),
    ("ask-ai", ask_ai_retry_input),
    ("manager-report-draft", manager_report_draft_retry_input),
    ("combined-manager-report-pdf", combined_manager_report_pdf_retry_input),
    ("manager-report-pdf", manager_report_pdf_retry_input),
    ("evidence-pdf", evidence_pdf_retry_input),
    ("project-export-package", project_export_package_retry_input),
    ("clean-version-export", clean_version_export_retry_input),
    ("source-clean-output-export", source_clean_output_export_retry_input),
    ("source-group-output-export", source_group_output_export_retry_input),
    ("data-understanding", data_understanding_retry_input),
    ("analysis-plan", analysis_plan_retry_input),
    ("filter-preview", filter_preview_retry_input),
    ("master-dataset-plan", master_dataset_plan_retry_input),
    ("cleaning-plan", cleaning_plan_retry_input),
    ("cleaning-apply", low_risk_cleaning_retry_input),
    ("single-agentic-analysis", single_agentic_analysis_retry_input),
    ("project-agentic-analysis", project_agentic_analysis_retry_input),
    ("suggested-questions", suggested_questions_retry_input),
    ("chart-request", chart_request_retry_input),
)

PROJECT_JOB_RETRY_RUNNER_NAMES = {
    "project-import": "run_import_background",
    "ai-explanation": "run_ai_explanation_background",
    "ask-ai": "run_ask_ai_background",
    "manager-report-draft": "run_combined_manager_report_draft_background",
    "combined-manager-report-pdf": "run_combined_manager_report_pdf_background",
    "manager-report-pdf": "run_manager_report_pdf_background",
    "evidence-pdf": "run_evidence_pdf_export_background",
    "project-export-package": "run_project_export_package_background",
    "clean-version-export": "run_clean_version_export_background",
    "source-clean-output-export": "run_source_clean_output_export_background",
    "source-group-output-export": "run_project_source_group_output_export_background",
    "data-understanding": "run_data_understanding_background",
    "analysis-plan": "run_project_analysis_plan_background",
    "filter-preview": "run_project_filter_preview_background",
    "master-dataset-plan": "run_master_dataset_plan_background",
    "cleaning-plan": "run_project_cleaning_plan_background",
    "cleaning-apply": "run_low_risk_cleaning_plan_background",
    "single-agentic-analysis": "run_project_agentic_analysis_background",
    "project-agentic-analysis": "run_all_project_agentic_analysis_background",
    "suggested-questions": "run_agentic_suggested_questions_background",
    "chart-request": "run_agentic_chart_request_background",
}


def project_job_retry_plan(job, project_id: str) -> Optional[ProjectJobRetryPlan]:
    for kind, resolver in PROJECT_JOB_RETRY_RESOLVERS:
        payload = resolver(job, project_id)
        if payload is not None and payload is not False:
            return ProjectJobRetryPlan(kind, payload)
    return None


def project_job_retry_task(plan: ProjectJobRetryPlan, workspace_id: str, project_id: str, workflows, queued) -> tuple[object, tuple]:
    payload = plan.payload
    common = (workspace_id, project_id)
    if plan.kind == "project-import":
        record, content = payload
        args = (*common, record.filename, content, record, workflows, queued)
    elif plan.kind in {"ai-explanation", "ask-ai", "manager-report-draft", "project-export-package", "data-understanding", "analysis-plan", "cleaning-plan", "cleaning-apply", "suggested-questions"}:
        args = (*common, payload, workflows, queued)
    elif plan.kind in {"combined-manager-report-pdf", "manager-report-pdf", "evidence-pdf", "filter-preview", "chart-request"}:
        first, second = payload
        args = (*common, first, second, workflows, queued)
    elif plan.kind in {"clean-version-export", "source-clean-output-export", "source-group-output-export"}:
        first, second, third = payload
        args = (*common, first, second, third, workflows, queued)
    elif plan.kind == "master-dataset-plan":
        args = (*common, workflows, queued)
    elif plan.kind == "single-agentic-analysis":
        dataset_id, request = payload
        project = company_project_repository().get_project(workspace_id, project_id)
        dataset = load_project_dataset(workspace_id, project_id, dataset_id)
        repository = PostgresToolRunRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_TOOL_RUNS
        args = (*common, project, dataset, request, workflows, repository, queued)
    elif plan.kind == "project-agentic-analysis":
        project = company_project_repository().get_project(workspace_id, project_id)
        args = (*common, project, workflows, queued)
    else:
        raise ValueError("Unsupported project job retry plan: {0}".format(plan.kind))
    return globals()[PROJECT_JOB_RETRY_RUNNER_NAMES[plan.kind]], args


def workflow_job_payload(job, project_id: Optional[str] = None) -> dict:
    job_id = getattr(job, "id", getattr(job, "job_id", ""))
    state = job.state.value if isinstance(job.state, JobState) else job.state
    return {
        "id": job_id,
        "state": state,
        "current_step": getattr(job, "current_step", "import"),
        "dataset_version_ids": list(getattr(job, "dataset_version_ids", [])),
        "has_checkpoint": bool(getattr(job, "checkpoint_ref", None)),
        "failure_code": getattr(job, "failure_code", None),
        "created_at": getattr(job, "created_at", None),
        "parent_job_id": getattr(job, "parent_job_id", None),
        "job_group_id": getattr(job, "job_group_id", None),
        "retryable": bool(
            (PERSISTENT_IMPORT_WORKFLOW is not None and is_durable_import_retry(job))
            or (project_id is not None and project_job_retry_plan(job, project_id) is not None)
        ),
    }


def review_service():
    return PERSISTENT_REVIEW_SERVICE or REVIEWS


def review_workflow_repository():
    return PERSISTENT_REVIEW_SERVICE._workflows if PERSISTENT_REVIEW_SERVICE is not None else REVIEW_WORKFLOWS


def authenticated_workspace_user(workspace_id: str, authorization: str):
    try:
        user = app.state.authenticator.authenticate(authorization)
    except AuthenticationError as exc:
        if (
            SETTINGS.environment == "development"
            and workspace_id == LOCAL_WORKSPACE_ID
            and authorization == "Bearer {0}".format(LOCAL_DEVELOPMENT_REVIEW_TOKEN)
        ):
            # Localhost has no sign-in screen yet.  Keep the convenience
            # strictly bounded instead of disabling authorization globally.
            # The durable audit trail has foreign keys to users, so the local
            # identity must be persisted before it can approve a review.
            if PERSISTENT_COMPANY_PROJECTS is not None:
                repository = PostgresWorkspaceRepository(PERSISTENT_COMPANY_PROJECTS.engine)
                repository.ensure_workspace(workspace_id, "Local workspace")
                repository.ensure_user(LOCAL_DEVELOPMENT_REVIEW_USER_ID, "local-development-user")
                repository.add_member(workspace_id, LOCAL_DEVELOPMENT_REVIEW_USER_ID, "owner")
            return type("LocalDevelopmentUser", (), {"id": LOCAL_DEVELOPMENT_REVIEW_USER_ID})()
        raise HTTPException(401, "Authentication required") from exc
    if PERSISTENT_COMPANY_PROJECTS is not None:
        if PostgresWorkspaceRepository(PERSISTENT_COMPANY_PROJECTS.engine).member_role(workspace_id, user.id) is None:
            raise HTTPException(403, "Workspace access denied")
    else:
        try:
            app.state.workspace_policy.require_member(workspace_id, user.id)
        except AuthorizationError as exc:
            raise HTTPException(403, "Workspace access denied") from exc
    return user


def ensure_company_workspace(workspace_id: str) -> None:
    if PERSISTENT_COMPANY_PROJECTS is not None:
        PostgresWorkspaceRepository(PERSISTENT_COMPANY_PROJECTS.engine).ensure_workspace(workspace_id, "Local workspace")


def project_payload(project):
    return {"id": project.id, "name": project.name, "objective": project.objective, "status": project.status, "created_at": project.created_at}


def project_summary_payload(project):
    datasets = project_dataset_records(project.workspace_id, project.id)
    insights = project_insight_repository().list_for_project(project.workspace_id, project.id)
    exports = project_export_records(project.workspace_id, project.id)
    reviews = project_pending_reviews(project.workspace_id, project.id)
    activity = [(project.created_at, "PROJECT_CREATED")] + [(item.created_at, "INSIGHT_VERIFIED") for item in insights] + [(item.created_at, "REPORT_CREATED") for item in exports] + [(item.created_at, "DATASET_IMPORTED") for item in datasets]
    if project.status == "ARCHIVED":
        workspace_status = "ARSIVLENDI"
    elif reviews:
        workspace_status = "INCELEME_GEREKLI"
    elif not datasets:
        workspace_status = "VERI_BEKLIYOR"
    elif not insights:
        workspace_status = "ANALIZE_HAZIR"
    else:
        workspace_status = "GUNCEL"
    last_activity_at, last_activity_type = max(activity)
    return dict(project_payload(project), dataset_count=len(datasets), insight_count=len(insights), report_count=len(exports), review_count=len(reviews), last_activity_at=last_activity_at, last_activity_type=last_activity_type, workspace_status=workspace_status)


@app.middleware("http")
async def correlation_id(request: Request, call_next):
    request.state.correlation_id = request.headers.get("X-Correlation-ID") or f"req_{uuid4().hex}"
    response = await call_next(request)
    response.headers["X-Correlation-ID"] = request.state.correlation_id
    return response


@app.exception_handler(TruvenError)
async def truven_error_handler(request: Request, exc: TruvenError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code.value, "message": exc.message, "action": recovery_action(exc.code)}},
        headers={"X-Correlation-ID": getattr(request.state, "correlation_id", f"req_{uuid4().hex}")},
    )


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "truven-api"}


@app.get("/ready")
def ready():
    """Report whether the API can reach its durable dependencies."""
    if PERSISTENT_COMPANY_PROJECTS is not None:
        try:
            if not database_is_ready(PERSISTENT_COMPANY_PROJECTS.engine):
                raise RuntimeError("Database readiness check failed")
        except Exception:
            return JSONResponse(
                status_code=503,
                content={"status": "not_ready", "service": "truven-api"},
            )
    if PERSISTENT_JOB_QUEUE is not None:
        try:
            if not PERSISTENT_JOB_QUEUE.is_ready():
                raise RuntimeError("Queue readiness check failed")
        except Exception:
            return JSONResponse(
                status_code=503,
                content={"status": "not_ready", "service": "truven-api"},
            )
    try:
        if not OBJECT_STORAGE.is_ready():
            raise RuntimeError("Object storage readiness check failed")
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "service": "truven-api"},
        )
    return {"status": "ready", "service": "truven-api"}


@app.get("/api/workspaces/{workspace_id}/access")
def workspace_access(workspace_id: str, authorization: str = Header(default="")) -> dict:
    """Provider-neutral authorization probe used by later protected resource endpoints."""
    try:
        user = app.state.authenticator.authenticate(authorization)
    except AuthenticationError as exc:
        raise HTTPException(401, "Authentication required") from exc
    try:
        role = app.state.workspace_policy.require_member(workspace_id, user.id)
    except AuthorizationError as exc:
        raise HTTPException(403, "Workspace access denied") from exc
    return {"workspace_id": workspace_id, "user_id": user.id, "role": role}


@app.post("/api/workspaces/{workspace_id}/companies", status_code=201)
def create_company(workspace_id: str, request: CompanyCreateRequest) -> dict:
    ensure_company_workspace(workspace_id)
    company = company_project_repository().create_company(workspace_id, request.name.strip())
    return {"id": company.id, "name": company.name}


@app.get("/api/workspaces/{workspace_id}/companies")
def list_companies(workspace_id: str) -> dict:
    repository = company_project_repository()
    return {"items": [{"id": company.id, "name": company.name, "project_count": repository.project_count(workspace_id, company.id)} for company in repository.list_companies(workspace_id)]}


@app.post("/api/workspaces/{workspace_id}/companies/{company_id}/projects", status_code=201)
def create_project(workspace_id: str, company_id: str, request: ProjectCreateRequest) -> dict:
    try:
        project = company_project_repository().create_project(workspace_id, company_id, request.name.strip(), request.objective)
    except KeyError as exc:
        raise HTTPException(404, "Company not found") from exc
    return project_payload(project)


@app.get("/api/workspaces/{workspace_id}/companies/{company_id}/projects")
def list_projects(workspace_id: str, company_id: str) -> dict:
    try:
        projects = company_project_repository().list_projects(workspace_id, company_id)
    except KeyError as exc:
        raise HTTPException(404, "Company not found") from exc
    return {"items": [project_summary_payload(project) for project in projects]}


@app.patch("/api/workspaces/{workspace_id}/projects/{project_id}")
def update_project_status(workspace_id: str, project_id: str, request: ProjectStatusRequest) -> dict:
    try:
        project = company_project_repository().update_project_status(workspace_id, project_id, request.status)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    return project_summary_payload(project)


@app.delete("/api/workspaces/{workspace_id}/projects/{project_id}")
def delete_project(workspace_id: str, project_id: str) -> dict:
    repository = company_project_repository()
    try:
        repository.get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    if project_open_workflow_jobs(workspace_id, project_id):
        raise HTTPException(409, "Bu projede devam eden işler var. Silmeden önce işleri iptal edin veya tamamlanmasını bekleyin.")
    project = repository.delete_project(workspace_id, project_id)
    if PERSISTENT_COMPANY_PROJECTS is None:
        for dataset_id, dataset in list(DATASETS.items()):
            if dataset.workspace_id == workspace_id and getattr(dataset, "project_id", None) == project_id:
                DATASETS.pop(dataset_id, None)
        for job_id, scoped_project_id in list(ANALYSIS_PROJECTS.items()):
            if scoped_project_id == project_id:
                ANALYSIS_PROJECTS.pop(job_id, None)
    return {"id": project.id, "name": project.name, "company_id": project.company_id}


@app.delete("/api/workspaces/{workspace_id}/companies/{company_id}")
def delete_company(workspace_id: str, company_id: str) -> dict:
    repository = company_project_repository()
    try:
        projects = repository.list_projects(workspace_id, company_id)
    except KeyError as exc:
        raise HTTPException(404, "Company not found") from exc
    blocking_projects = [project for project in projects if project_open_workflow_jobs(workspace_id, project.id)]
    if blocking_projects:
        return JSONResponse(
            status_code=409,
            content={
                "detail": company_deletion_conflict_detail(blocking_projects),
                "code": "OPEN_PROJECT_JOBS",
                "blocking_project_count": len(blocking_projects),
                "blocking_projects": [
                    {"id": project.id, "name": compact_project_name(project.name)}
                    for project in blocking_projects[:20]
                ],
            },
        )
    company, projects = repository.delete_company(workspace_id, company_id)
    project_ids = {project.id for project in projects}
    if PERSISTENT_COMPANY_PROJECTS is None:
        for dataset_id, dataset in list(DATASETS.items()):
            if dataset.workspace_id == workspace_id and getattr(dataset, "project_id", None) in project_ids:
                DATASETS.pop(dataset_id, None)
        for job_id, scoped_project_id in list(ANALYSIS_PROJECTS.items()):
            if scoped_project_id in project_ids:
                ANALYSIS_PROJECTS.pop(job_id, None)
    return {"id": company.id, "name": company.name, "deleted_project_count": len(projects)}


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/datasets")
def list_project_datasets(workspace_id: str, project_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    if PERSISTENT_IMPORT_WORKFLOW is None:
        items = [dataset for dataset in DATASETS.values() if dataset.workspace_id == workspace_id and getattr(dataset, "project_id", None) == project_id]
        return {"items": [{"id": dataset.id, "name": dataset.name, "raw_version_id": None} for dataset in items]}
    repository = getattr(PERSISTENT_IMPORT_WORKFLOW, "_datasets", None) or PostgresDatasetRepository(create_database_engine(SETTINGS.database_url))
    workflows = getattr(PERSISTENT_IMPORT_WORKFLOW, "_workflows", None)
    items = []
    for dataset in repository.list_for_project(workspace_id, project_id):
        try:
            raw_version_id = repository.get_raw_version_for_project(workspace_id, project_id, dataset.id).id
        except (KeyError, StopIteration):
            raw_version_id = None
        job = workflows.latest_for_dataset_version(workspace_id, raw_version_id) if workflows is not None and raw_version_id else None
        items.append({
            "id": dataset.id,
            "name": dataset.name,
            "raw_version_id": raw_version_id,
            "import_state": job.state if job else None,
            "error_code": job.failure_code if job and job.state == JobState.FAILED.value else None,
        })
    return {"items": items}


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/source-inventory")
def list_project_source_inventory(workspace_id: str, project_id: str) -> dict:
    """List only safe source profiles belonging to the selected project."""
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    if PERSISTENT_IMPORT_WORKFLOW is None:
        datasets = [dataset for dataset in DATASETS.values() if dataset.workspace_id == workspace_id and getattr(dataset, "project_id", None) == project_id]
    else:
        repository = getattr(PERSISTENT_IMPORT_WORKFLOW, "_datasets", None) or PostgresDatasetRepository(create_database_engine(SETTINGS.database_url))
        datasets = []
        for persisted_dataset in repository.list_for_project(workspace_id, project_id):
            try:
                datasets.append(load_project_dataset(workspace_id, project_id, persisted_dataset.id))
            except (KeyError, StopIteration):
                continue
    return {"items": [source_inventory_item(dataset) for dataset in datasets]}


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/jobs")
def list_project_jobs(workspace_id: str, project_id: str) -> dict:
    """Expose resumable background work for the selected project."""
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    jobs = order_project_job_payloads([workflow_job_payload(job, project_id) for job in project_workflow_jobs(workspace_id, project_id)])
    active_jobs = project_active_workflow_jobs(workspace_id, project_id)
    queued_jobs = [job for job in active_jobs if (job.state.value if isinstance(job.state, JobState) else job.state) == JobState.QUEUED.value]
    queued_timestamps = [job.created_at for job in queued_jobs if job.created_at]
    return {
        "items": jobs[:12],
        "queue": {
            "queued_count": len(queued_jobs),
            "running_count": len(active_jobs) - len(queued_jobs),
            "oldest_queued_at": min(queued_timestamps) if queued_timestamps else None,
        },
    }


def discard_cancelled_job_message(job_id: str) -> None:
    if PERSISTENT_JOB_QUEUE is None:
        return
    try:
        PERSISTENT_JOB_QUEUE.discard(job_id)
    except Exception as error:
        LOGGER.warning(
            "workflow_cancel_queue_cleanup_failed",
            extra={"job_id": job_id, "error_type": type(error).__name__},
        )


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/jobs/{job_id}/cancel", status_code=202)
def cancel_project_job(workspace_id: str, project_id: str, job_id: str) -> dict:
    """Persist a project-scoped cancellation request and stop at a safe transition."""
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc

    matching = project_workflow_job(workspace_id, project_id, job_id)
    if matching is None:
        raise HTTPException(404, "Job not found in selected project")
    state = matching.state.value if isinstance(matching.state, JobState) else matching.state
    if state == JobState.COMPLETED.value:
        raise HTTPException(409, "Completed jobs cannot be cancelled")
    if state == JobState.CANCELLED.value:
        discard_cancelled_job_message(job_id)
        return {**workflow_job_payload(matching), "cancel_requested": True}

    if PERSISTENT_COMPANY_PROJECTS is not None:
        workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine)
        workflows.request_cancel(job_id)
        updated = workflows.get(job_id)
        if state != JobState.RUNNING.value:
            updated = workflows.transition(job_id, JobState.CANCELLED.value)
            discard_cancelled_job_message(job_id)
    elif job_id in JOBS:
        matching.cancel_requested = True
        if state != JobState.RUNNING.value:
            matching.transition_to(JobState.CANCELLED)
        updated = matching
    else:
        REVIEW_WORKFLOWS.request_cancel(job_id)
        updated = REVIEW_WORKFLOWS.get(job_id)
        if state != JobState.RUNNING.value:
            updated = REVIEW_WORKFLOWS.transition(job_id, JobState.CANCELLED.value)
    return {**workflow_job_payload(updated), "cancel_requested": True}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/jobs/{job_id}/retry", status_code=202)
def retry_project_job(workspace_id: str, project_id: str, job_id: str, background_tasks: BackgroundTasks) -> dict:
    """Requeue failed work only when its durable, scoped input is available."""
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    matching = project_workflow_job(workspace_id, project_id, job_id)
    if matching is None:
        raise HTTPException(404, "Job not found in selected project")
    if PERSISTENT_IMPORT_WORKFLOW is not None and is_durable_import_retry(matching):
        workflows = PERSISTENT_IMPORT_WORKFLOW._workflows
        queue = RedisJobQueue(SETTINGS.redis_url)
        try:
            queued, retry_count = retry_durable_import(matching, workflows, queue)
        except JobRetryBudgetExhausted as exc:
            raise HTTPException(409, str(exc)) from exc
        except JobRetryUnavailable as exc:
            raise HTTPException(409, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(503, "Retry queue is unavailable") from exc
        return {**workflow_job_payload(queued, project_id), "retry_count": retry_count}

    plan = project_job_retry_plan(matching, project_id)
    if plan is None:
        raise HTTPException(409, "This job cannot be retried safely")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        queued, retry_count = prepare_failed_job_retry(matching, workflows)
    except (JobRetryBudgetExhausted, JobRetryUnavailable) as exc:
        raise HTTPException(409, str(exc)) from exc
    persistent_worker_retry = (
        plan.kind in {"project-import", "ai-explanation", "ask-ai", "manager-report-draft", "combined-manager-report-pdf", "manager-report-pdf", "evidence-pdf", "project-export-package", "data-understanding", "analysis-plan", "cleaning-plan", "cleaning-apply", "filter-preview", "master-dataset-plan", "suggested-questions", "chart-request", "single-agentic-analysis", "project-agentic-analysis"}
        and PERSISTENT_IMPORT_WORKFLOW is not None
    ) or (plan.kind in {"clean-version-export", "source-clean-output-export", "source-group-output-export"} and PERSISTENT_COMPANY_PROJECTS is not None)
    if persistent_worker_retry:
        try:
            RedisJobQueue(SETTINGS.redis_url).enqueue(queued.id)
        except Exception as exc:
            workflows.decrement_retry(queued.id)
            workflows.fail(queued.id, ErrorCode.WORKFLOW_TIMEOUT.value)
            raise HTTPException(503, "Retry queue is unavailable") from exc
        return {**workflow_job_payload(queued, project_id), "retry_count": retry_count}
    runner, args = project_job_retry_task(plan, workspace_id, project_id, workflows, queued)
    background_tasks.add_task(runner, *args)
    return {**workflow_job_payload(queued, project_id), "retry_count": retry_count}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/table-candidate/review", status_code=201)
def submit_table_candidate_for_review(workspace_id: str, project_id: str, dataset_id: str, candidate_index: int = 1) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
        dataset = load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    is_image = tuple(dataset.columns) == ("image", "text", "confidence")
    is_document = tuple(dataset.columns) == ("page", "text")
    if not (is_image or is_document):
        raise HTTPException(409, "Only document or image sources can request table verification")
    confidence = None
    if is_image:
        values = [float(str(row.get("confidence", "0")).replace(",", ".")) for row in dataset.rows]
        confidence = sum(values) / len(values) if values else 0
    text = "\n".join(str(row.get("text", "")) for row in dataset.rows)
    previews = preview_reconstructed_tables(text, confidence)
    if not 1 <= candidate_index <= len(previews):
        raise HTTPException(409, "This source does not have a reviewable table candidate")
    selected = previews[candidate_index - 1]
    candidate = {"state": "REVIEW_REQUIRED", "reason": "Tablo yapısı olası ancak OCR güveni düşük." if confidence is not None and confidence < 85 else "Tablo yapısı olası; kaynakla karşılaştırarak kullanıcı doğrulaması gerekir.", "column_count": len(selected["columns"]), "row_count": selected["row_count"]}
    workflows = review_workflow_repository(); job = workflows.create_job(workspace_id, [dataset_id], current_step="table-candidate-review")
    workflows.transition(job.id, "RUNNING"); workflows.save_checkpoint(job.id, "checkpoint://table-candidate/{0}".format(dataset_id)); workflows.transition(job.id, "WAITING_FOR_REVIEW")
    preview = {"state": "REVIEW_REQUIRED", "columns": selected["columns"], "rows": selected["rows"]}
    item = review_service().create(workspace_id, job.id, "{0}:table-candidate".format(dataset_id), project_id, {"candidate": candidate, "preview": preview, "candidate_index": candidate_index, "candidate_count": len(previews), "source_name": dataset.name, "reason": "OCR/PDF tablo yapısı kullanıcı doğrulaması olmadan veri setine dönüştürülmez."})
    return {"id": item.id, "state": item.state}


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/table-candidate/preview")
def preview_table_candidate(workspace_id: str, project_id: str, dataset_id: str, candidate_index: int = 1) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
        dataset = load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    if tuple(dataset.columns) not in {("page", "text"), ("image", "text", "confidence")}:
        raise HTTPException(409, "Only document or image sources have a table candidate preview")
    previews = preview_reconstructed_tables("\n".join(str(row.get("text", "")) for row in dataset.rows))
    if not 1 <= candidate_index <= len(previews):
        raise HTTPException(404, "Table candidate not found")
    selected = previews[candidate_index - 1]
    return {"state": "REVIEW_REQUIRED", "columns": selected["columns"], "rows": selected["rows"], "candidate_index": candidate_index, "candidate_count": len(previews)}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/retry-import", status_code=202)
def retry_project_dataset_import(workspace_id: str, project_id: str, dataset_id: str) -> dict:
    if PERSISTENT_IMPORT_WORKFLOW is None:
        raise HTTPException(409, "Durable import workflow is not configured")
    try:
        company_project_repository().get_project(workspace_id, project_id)
        raw_version = PERSISTENT_IMPORT_WORKFLOW._datasets.get_raw_version_for_project(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    job = PERSISTENT_IMPORT_WORKFLOW.dispatch(workspace_id, raw_version.id, "retry:{0}:{1}".format(dataset_id, uuid4().hex))
    return {"job_id": job.id, "state": job.state, "dataset_id": dataset_id, "dataset_version_id": raw_version.id}


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/preview")
def preview_project_dataset(workspace_id: str, project_id: str, dataset_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    try:
        preview = load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    return {"dataset_id": dataset_id, "columns": preview.columns, "rows": preview.rows[:100], "row_count": len(preview.rows), "profile": public_dataset(preview)["profile"]}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/data-understanding")
def understand_project_dataset(workspace_id: str, project_id: str, dataset_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
        dataset = load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    return data_understanding_service().understand(dataset)


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/data-understanding/jobs", status_code=202)
def start_data_understanding_job(workspace_id: str, project_id: str, dataset_id: str, background_tasks: BackgroundTasks) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
        load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    if PERSISTENT_COMPANY_PROJECTS:
        job = workflows.create_job(workspace_id, [dataset_id], "data-understanding:{0}:{1}:{2}".format(project_id, dataset_id, uuid4().hex), current_step="data-understanding-planning")
    else:
        job = workflows.create_job(workspace_id, [dataset_id], current_step="data-understanding-planning")
    link_background_job_to_project(job.id, project_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="data-understanding",
            payload={"dataset_id": dataset_id},
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Data understanding input could not be stored") from exc
    dispatch_data_understanding_job(background_tasks, workspace_id, project_id, dataset_id, workflows, job)
    return workflow_job_payload(job, project_id)


def data_understanding_result_ref(workspace_id: str, job_id: str) -> str:
    return "analysis/{0}/{1}/data-understanding-result.json".format(workspace_id, job_id)


def save_data_understanding_result(workspace_id: str, job_id: str, result: dict) -> None:
    OBJECT_STORAGE.put(data_understanding_result_ref(workspace_id, job_id), json.dumps(result, separators=(",", ":")).encode("utf-8"))


def load_data_understanding_result(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        return json.loads(OBJECT_STORAGE.get(data_understanding_result_ref(workspace_id, job_id)))
    except Exception:
        return None


def run_data_understanding_background(workspace_id: str, project_id: str, dataset_id: str, workflows, job) -> None:
    try:
        execute_data_understanding_job(workspace_id, project_id, dataset_id, workflows, job)
    except HTTPException:
        return


def dispatch_data_understanding_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, dataset_id: str, workflows, job) -> None:
    if PERSISTENT_IMPORT_WORKFLOW is None:
        background_tasks.add_task(run_data_understanding_background, workspace_id, project_id, dataset_id, workflows, job)
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Data understanding queue is unavailable") from exc


def execute_data_understanding_job(workspace_id: str, project_id: str, dataset_id: str, workflows, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        result = perform_data_understanding_job(workspace_id, project_id, dataset_id, workflows, job)
    except (KeyError, StopIteration) as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(404, "Dataset not found in selected project") from exc
    except ValueError as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Data understanding could not be completed") from exc
    workflows.transition(job.id, "COMPLETED")
    return result


def perform_data_understanding_job(workspace_id: str, project_id: str, dataset_id: str, workflows, job) -> dict:
    workflows.update_step(job.id, "data-understanding-planning")
    dataset = load_project_dataset(workspace_id, project_id, dataset_id)
    workflows.update_step(job.id, "data-understanding-fields")
    result = data_understanding_service().understand(dataset)
    save_data_understanding_result(workspace_id, job.id, result)
    workflows.update_step(job.id, "data-understanding-complete")
    return result


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/data-understanding/jobs/{job_id}")
def get_data_understanding_job(workspace_id: str, project_id: str, dataset_id: str, job_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, "Data understanding job not found in selected project")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        job = workflows.get(job_id)
    except KeyError as exc:
        raise HTTPException(404, "Data understanding job not found in selected project") from exc
    scoped_dataset_id = data_understanding_job_input(job, project_id)
    if scoped_dataset_id != dataset_id:
        raise HTTPException(404, "Data understanding job not found for selected dataset")
    return {**workflow_job_payload(job, project_id), "result": load_data_understanding_result(workspace_id, job_id)}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/analysis-plan")
def create_project_analysis_plan(workspace_id: str, project_id: str, dataset_id: str) -> dict:
    """Recommend permitted analysis intents without reading raw values in the planner."""
    return build_project_analysis_plan(workspace_id, project_id, dataset_id)


def build_project_analysis_plan(workspace_id: str, project_id: str, dataset_id: str) -> dict:
    try:
        project = company_project_repository().get_project(workspace_id, project_id)
        dataset = load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    return analysis_planning_service().plan(dataset, project.objective or "")


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/analysis-plan/jobs", status_code=202)
def start_project_analysis_plan_job(workspace_id: str, project_id: str, dataset_id: str, background_tasks: BackgroundTasks) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
        load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    if PERSISTENT_COMPANY_PROJECTS:
        job = workflows.create_job(workspace_id, [dataset_id], "analysis-plan:{0}:{1}".format(dataset_id, uuid4().hex), current_step="analysis-plan-planning")
    else:
        job = workflows.create_job(workspace_id, [dataset_id], current_step="analysis-plan-planning")
    link_background_job_to_project(job.id, project_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="analysis-plan",
            payload={"dataset_id": dataset_id},
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Analysis plan input could not be stored") from exc
    dispatch_project_analysis_plan_job(background_tasks, workspace_id, project_id, dataset_id, workflows, job)
    return workflow_job_payload(job, project_id)


def analysis_plan_result_ref(workspace_id: str, job_id: str) -> str:
    return "analysis/{0}/{1}/analysis-plan-result.json".format(workspace_id, job_id)


def save_analysis_plan_result(workspace_id: str, job_id: str, result: dict) -> None:
    OBJECT_STORAGE.put(analysis_plan_result_ref(workspace_id, job_id), json.dumps(result, separators=(",", ":")).encode("utf-8"))


def load_analysis_plan_result(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        return json.loads(OBJECT_STORAGE.get(analysis_plan_result_ref(workspace_id, job_id)))
    except Exception:
        return None


def run_project_analysis_plan_background(workspace_id: str, project_id: str, dataset_id: str, workflows, job) -> None:
    try:
        execute_project_analysis_plan_job(workspace_id, project_id, dataset_id, workflows, job)
    except HTTPException:
        return


def dispatch_project_analysis_plan_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, dataset_id: str, workflows, job) -> None:
    if PERSISTENT_IMPORT_WORKFLOW is None:
        background_tasks.add_task(run_project_analysis_plan_background, workspace_id, project_id, dataset_id, workflows, job)
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Analysis plan queue is unavailable") from exc


def execute_project_analysis_plan_job(workspace_id: str, project_id: str, dataset_id: str, workflows, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        result = perform_project_analysis_plan_job(workspace_id, project_id, dataset_id, workflows, job)
    except (KeyError, StopIteration) as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(404, "Dataset not found in selected project") from exc
    except HTTPException as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise exc
    except ValueError as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Analysis plan could not be completed") from exc
    workflows.transition(job.id, "COMPLETED")
    return result


def perform_project_analysis_plan_job(workspace_id: str, project_id: str, dataset_id: str, workflows, job) -> dict:
    workflows.update_step(job.id, "analysis-plan-planning")
    project = company_project_repository().get_project(workspace_id, project_id)
    dataset = load_project_dataset(workspace_id, project_id, dataset_id)
    result = analysis_planning_service().plan(dataset, project.objective or "")
    workflows.update_step(job.id, "analysis-plan-profile")
    save_analysis_plan_result(workspace_id, job.id, result)
    workflows.update_step(job.id, "analysis-plan-complete")
    return result


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/analysis-plan/jobs/{job_id}")
def get_project_analysis_plan_job(workspace_id: str, project_id: str, dataset_id: str, job_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
        load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, "Analysis plan job not found in selected project")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        job = workflows.get(job_id)
    except KeyError as exc:
        raise HTTPException(404, "Analysis plan job not found in selected project") from exc
    scoped_dataset_id = analysis_plan_job_input(job, project_id)
    if scoped_dataset_id != dataset_id:
        raise HTTPException(404, "Analysis plan job not found for selected dataset")
    return {**workflow_job_payload(job, project_id), "result": load_analysis_plan_result(workspace_id, job_id)}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/filter-preview")
def preview_project_natural_language_filter(workspace_id: str, project_id: str, dataset_id: str, request: NaturalLanguageFilterRequest) -> dict:
    try:
        request_text = normalized_filter_preview_request(request.request)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return build_project_filter_preview(workspace_id, project_id, dataset_id, request_text)


def build_project_filter_preview(workspace_id: str, project_id: str, dataset_id: str, request_text: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
        dataset = load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    return build_filter_preview(dataset, request_text)


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/filter-preview/jobs", status_code=202)
def start_project_filter_preview_job(workspace_id: str, project_id: str, dataset_id: str, request: NaturalLanguageFilterRequest, background_tasks: BackgroundTasks) -> dict:
    try:
        request_text = normalized_filter_preview_request(request.request)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    try:
        company_project_repository().get_project(workspace_id, project_id)
        load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    if PERSISTENT_COMPANY_PROJECTS:
        job = workflows.create_job(workspace_id, [dataset_id], "filter-preview:{0}:{1}".format(dataset_id, uuid4().hex), current_step="filter-preview-planning")
    else:
        job = workflows.create_job(workspace_id, [dataset_id], current_step="filter-preview-planning")
    link_background_job_to_project(job.id, project_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="filter-preview",
            payload={"dataset_id": dataset_id, "request_text": request_text},
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Filter preview input could not be stored") from exc
    dispatch_project_filter_preview_job(background_tasks, workspace_id, project_id, dataset_id, request_text, workflows, job)
    return workflow_job_payload(job, project_id)


def filter_preview_result_ref(workspace_id: str, job_id: str) -> str:
    return "analysis/{0}/{1}/filter-preview-result.json".format(workspace_id, job_id)


def save_filter_preview_result(workspace_id: str, job_id: str, result: dict) -> None:
    OBJECT_STORAGE.put(filter_preview_result_ref(workspace_id, job_id), json.dumps(result, separators=(",", ":")).encode("utf-8"))


def load_filter_preview_result(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        return json.loads(OBJECT_STORAGE.get(filter_preview_result_ref(workspace_id, job_id)))
    except Exception:
        return None


def run_project_filter_preview_background(workspace_id: str, project_id: str, dataset_id: str, request_text: str, workflows, job) -> None:
    try:
        execute_project_filter_preview_job(workspace_id, project_id, dataset_id, request_text, workflows, job)
    except HTTPException:
        return


def dispatch_project_filter_preview_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, dataset_id: str, request_text: str, workflows, job) -> None:
    if PERSISTENT_IMPORT_WORKFLOW is None:
        background_tasks.add_task(run_project_filter_preview_background, workspace_id, project_id, dataset_id, request_text, workflows, job)
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Filter preview queue is unavailable") from exc


def execute_project_filter_preview_job(workspace_id: str, project_id: str, dataset_id: str, request_text: str, workflows, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        result = perform_project_filter_preview_job(workspace_id, project_id, dataset_id, request_text, workflows, job)
    except (KeyError, StopIteration) as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(404, "Dataset not found in selected project") from exc
    except HTTPException as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise exc
    except ValueError as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Filter preview could not be completed") from exc
    workflows.transition(job.id, "COMPLETED")
    return result


def perform_project_filter_preview_job(workspace_id: str, project_id: str, dataset_id: str, request_text: str, workflows, job) -> dict:
    workflows.update_step(job.id, "filter-preview-planning")
    company_project_repository().get_project(workspace_id, project_id)
    dataset = load_project_dataset(workspace_id, project_id, dataset_id)
    result = build_filter_preview(dataset, request_text)
    workflows.update_step(job.id, "filter-preview-matching")
    save_filter_preview_result(workspace_id, job.id, result)
    workflows.update_step(job.id, "filter-preview-complete")
    return result


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/filter-preview/jobs/{job_id}")
def get_project_filter_preview_job(workspace_id: str, project_id: str, dataset_id: str, job_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
        load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, "Filter preview job not found in selected project")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        job = workflows.get(job_id)
    except KeyError as exc:
        raise HTTPException(404, "Filter preview job not found in selected project") from exc
    scoped_input = filter_preview_job_input(job, project_id)
    if scoped_input is None or scoped_input[0] != dataset_id:
        raise HTTPException(404, "Filter preview job not found for selected dataset")
    return {**workflow_job_payload(job, project_id), "result": load_filter_preview_result(workspace_id, job_id)}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/master-dataset-plan")
def create_master_dataset_plan(workspace_id: str, project_id: str) -> dict:
    """Suggest, but never apply, a project-local master dataset plan."""
    return build_master_dataset_plan(workspace_id, project_id)


def build_master_dataset_plan(workspace_id: str, project_id: str) -> dict:
    try:
        project = company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    datasets = []
    for record in project_dataset_records(workspace_id, project_id):
        try:
            datasets.append(load_project_dataset(workspace_id, project_id, record.id))
        except (KeyError, StopIteration):
            continue
    return master_dataset_planning_service().plan(datasets, project.objective or "")


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/master-dataset-plan/jobs", status_code=202)
def start_master_dataset_plan_job(workspace_id: str, project_id: str, background_tasks: BackgroundTasks) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    if PERSISTENT_COMPANY_PROJECTS:
        job = workflows.create_job(workspace_id, [], "master-dataset-plan:{0}:{1}".format(project_id, uuid4().hex), current_step="master-dataset-planning")
    else:
        job = workflows.create_job(workspace_id, [], current_step="master-dataset-planning")
    link_background_job_to_project(job.id, project_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="master-dataset-plan",
            payload={},
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Master dataset plan input could not be stored") from exc
    dispatch_master_dataset_plan_job(background_tasks, workspace_id, project_id, workflows, job)
    return workflow_job_payload(job, project_id)


def master_dataset_plan_result_ref(workspace_id: str, job_id: str) -> str:
    return "analysis/{0}/{1}/master-dataset-plan-result.json".format(workspace_id, job_id)


def save_master_dataset_plan_result(workspace_id: str, job_id: str, result: dict) -> None:
    OBJECT_STORAGE.put(master_dataset_plan_result_ref(workspace_id, job_id), json.dumps(result, separators=(",", ":")).encode("utf-8"))


def load_master_dataset_plan_result(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        return json.loads(OBJECT_STORAGE.get(master_dataset_plan_result_ref(workspace_id, job_id)))
    except Exception:
        return None


def run_master_dataset_plan_background(workspace_id: str, project_id: str, workflows, job) -> None:
    try:
        execute_master_dataset_plan_job(workspace_id, project_id, workflows, job)
    except HTTPException:
        return


def dispatch_master_dataset_plan_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, workflows, job) -> None:
    if PERSISTENT_IMPORT_WORKFLOW is None:
        background_tasks.add_task(run_master_dataset_plan_background, workspace_id, project_id, workflows, job)
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Master dataset plan queue is unavailable") from exc


def execute_master_dataset_plan_job(workspace_id: str, project_id: str, workflows, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        result = perform_master_dataset_plan_job(workspace_id, project_id, workflows, job)
    except KeyError as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(404, "Project not found") from exc
    except HTTPException as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise exc
    except ValueError as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Master dataset plan could not be completed") from exc
    workflows.transition(job.id, "COMPLETED")
    return result


def perform_master_dataset_plan_job(workspace_id: str, project_id: str, workflows, job) -> dict:
    workflows.update_step(job.id, "master-dataset-planning")
    project = company_project_repository().get_project(workspace_id, project_id)
    datasets = []
    for record in project_dataset_records(workspace_id, project_id):
        try:
            datasets.append(load_project_dataset(workspace_id, project_id, record.id))
        except (KeyError, StopIteration):
            continue
    result = master_dataset_planning_service().plan(datasets, project.objective or "")
    workflows.update_step(job.id, "master-dataset-plan-review")
    save_master_dataset_plan_result(workspace_id, job.id, result)
    workflows.update_step(job.id, "master-dataset-plan-complete")
    return result


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/master-dataset-plan/jobs/{job_id}")
def get_master_dataset_plan_job(workspace_id: str, project_id: str, job_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, "Master dataset plan job not found in selected project")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        job = workflows.get(job_id)
    except KeyError as exc:
        raise HTTPException(404, "Master dataset plan job not found in selected project") from exc
    if not master_dataset_plan_job_input(job, project_id):
        raise HTTPException(404, "Master dataset plan job input is unavailable")
    return {**workflow_job_payload(job, project_id), "result": load_master_dataset_plan_result(workspace_id, job_id)}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/master-dataset-plan/review", status_code=201)
def submit_master_dataset_plan_for_review(workspace_id: str, project_id: str, request: MasterDatasetPlanReviewRequest) -> dict:
    """Store a user-selected plan for a separate authenticated approval step."""
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    datasets = []
    for record in project_dataset_records(workspace_id, project_id):
        try:
            datasets.append(load_project_dataset(workspace_id, project_id, record.id))
        except (KeyError, StopIteration):
            continue
    try:
        # This verifies the plan and all current join risks, but discards its
        # bytes until a reviewer explicitly approves the record below.
        prepared = materialize_master_dataset(request.plan, datasets)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    workflows = review_workflow_repository()
    job = workflows.create_job(workspace_id, [prepared["lineage"]["master_dataset_id"]], current_step="master-dataset-review")
    workflows.transition(job.id, "RUNNING")
    workflows.save_checkpoint(job.id, "checkpoint://master-dataset-plan/{0}".format(project_id))
    workflows.transition(job.id, "WAITING_FOR_REVIEW")
    item = review_service().create(workspace_id, job.id, "{0}:master-dataset-plan".format(project_id), project_id, {"plan": request.plan, "lineage": prepared["lineage"], "title": "Ana veri setini oluştur", "source_name": ", ".join(dataset.name for dataset in datasets), "impact": "Seçilen kaynaklar ayrı bir temiz ana veri setinde bir araya getirilir. Orijinal dosyalar değişmez.", "recommendation": "Planı ve eklenecek alanları kontrol edin; uygunsa onaylayın.", "reason": "Onaydan sonra yeni bir ana veri seti oluşturulur. Kaynak dosyalar değişmez."})
    return {"id": item.id, "state": item.state, "job_id": job.id}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/cleaning-plan")
def create_project_cleaning_plan(workspace_id: str, project_id: str, dataset_id: str) -> dict:
    return build_project_cleaning_plan(workspace_id, project_id, dataset_id)


def build_project_cleaning_plan(workspace_id: str, project_id: str, dataset_id: str) -> dict:
    try:
        project = company_project_repository().get_project(workspace_id, project_id)
        dataset = load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    return build_cleaning_plan(dataset, project.objective or "", data_understanding_service())


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/cleaning-plan/jobs", status_code=202)
def start_project_cleaning_plan_job(workspace_id: str, project_id: str, dataset_id: str, background_tasks: BackgroundTasks) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
        load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    if PERSISTENT_COMPANY_PROJECTS:
        job = workflows.create_job(workspace_id, [dataset_id], "cleaning-plan:{0}:{1}".format(dataset_id, uuid4().hex), current_step="cleaning-plan-planning")
    else:
        job = workflows.create_job(workspace_id, [dataset_id], current_step="cleaning-plan-planning")
    link_background_job_to_project(job.id, project_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="cleaning-plan",
            payload={"dataset_id": dataset_id},
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Cleaning plan input could not be stored") from exc
    dispatch_project_cleaning_plan_job(background_tasks, workspace_id, project_id, dataset_id, workflows, job)
    return workflow_job_payload(job, project_id)


def cleaning_plan_result_ref(workspace_id: str, job_id: str) -> str:
    return "analysis/{0}/{1}/cleaning-plan-result.json".format(workspace_id, job_id)


def save_cleaning_plan_result(workspace_id: str, job_id: str, result: dict) -> None:
    OBJECT_STORAGE.put(cleaning_plan_result_ref(workspace_id, job_id), json.dumps(result, separators=(",", ":")).encode("utf-8"))


def load_cleaning_plan_result(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        return json.loads(OBJECT_STORAGE.get(cleaning_plan_result_ref(workspace_id, job_id)))
    except Exception:
        return None


def run_project_cleaning_plan_background(workspace_id: str, project_id: str, dataset_id: str, workflows, job) -> None:
    try:
        execute_project_cleaning_plan_job(workspace_id, project_id, dataset_id, workflows, job)
    except HTTPException:
        return


def dispatch_project_cleaning_plan_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, dataset_id: str, workflows, job) -> None:
    if PERSISTENT_IMPORT_WORKFLOW is None:
        background_tasks.add_task(run_project_cleaning_plan_background, workspace_id, project_id, dataset_id, workflows, job)
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Cleaning plan queue is unavailable") from exc


def execute_project_cleaning_plan_job(workspace_id: str, project_id: str, dataset_id: str, workflows, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        result = perform_project_cleaning_plan_job(workspace_id, project_id, dataset_id, workflows, job)
    except (KeyError, StopIteration) as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(404, "Dataset not found in selected project") from exc
    except HTTPException as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise exc
    except ValueError as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Cleaning plan could not be completed") from exc
    workflows.transition(job.id, "COMPLETED")
    return result


def perform_project_cleaning_plan_job(workspace_id: str, project_id: str, dataset_id: str, workflows, job) -> dict:
    workflows.update_step(job.id, "cleaning-plan-planning")
    project = company_project_repository().get_project(workspace_id, project_id)
    dataset = load_project_dataset(workspace_id, project_id, dataset_id)
    result = build_cleaning_plan(dataset, project.objective or "", data_understanding_service())
    workflows.update_step(job.id, "cleaning-plan-fields")
    save_cleaning_plan_result(workspace_id, job.id, result)
    workflows.update_step(job.id, "cleaning-plan-complete")
    return result


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/cleaning-plan/jobs/{job_id}")
def get_project_cleaning_plan_job(workspace_id: str, project_id: str, dataset_id: str, job_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
        load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, "Cleaning plan job not found in selected project")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        job = workflows.get(job_id)
    except KeyError as exc:
        raise HTTPException(404, "Cleaning plan job not found in selected project") from exc
    scoped_dataset_id = cleaning_plan_job_input(job, project_id)
    if scoped_dataset_id != dataset_id:
        raise HTTPException(404, "Cleaning plan job not found for selected dataset")
    return {**workflow_job_payload(job, project_id), "result": load_cleaning_plan_result(workspace_id, job_id)}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/cleaning-plan/review", status_code=201)
def submit_cleaning_plan_for_review(workspace_id: str, project_id: str, dataset_id: str, request: Optional[CleaningPlanReviewRequest] = None) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
        load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    plan = request.plan if request and request.plan else build_project_cleaning_plan(workspace_id, project_id, dataset_id)
    pending = [step for step in plan["steps"] if step["approval_required"]]
    if not pending:
        raise HTTPException(409, "This plan has no approval-required steps")
    workflows = review_workflow_repository()
    job = workflows.create_job(workspace_id, [dataset_id], current_step="cleaning-plan-review")
    workflows.transition(job.id, "RUNNING")
    workflows.save_checkpoint(job.id, "checkpoint://cleaning-plan/{0}".format(dataset_id))
    workflows.transition(job.id, "WAITING_FOR_REVIEW")
    item = review_service().create(workspace_id, job.id, "{0}:cleaning-plan".format(dataset_id), project_id, {"plan": plan, "reason": "Bu temizleme önerileri kullanıcı onayı olmadan uygulanmaz."})
    return {"id": item.id, "state": item.state, "job_id": job.id}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/cleaning-plan/apply", status_code=201)
def apply_low_risk_cleaning_plan(workspace_id: str, project_id: str, dataset_id: str) -> dict:
    """Create a clean version only when the generated plan needs no review."""
    try:
        project = company_project_repository().get_project(workspace_id, project_id)
        load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    plan = build_cleaning_plan(load_project_dataset(workspace_id, project_id, dataset_id), project.objective or "", data_understanding_service())
    if plan["state"] != "READY":
        raise HTTPException(409, "Bu plan inceleme gerektiriyor; temiz sürüm oluşturmak için önce İnceleme kuyruğundan onay verin.")
    try:
        result = persist_project_clean_version(workspace_id, project_id, dataset_id, plan)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return clean_version_payload(result)


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/cleaning-plan/apply/jobs", status_code=202)
def start_low_risk_cleaning_plan_job(workspace_id: str, project_id: str, dataset_id: str, background_tasks: BackgroundTasks) -> dict:
    """Queue low-risk cleaning so large datasets do not block the request."""
    try:
        company_project_repository().get_project(workspace_id, project_id)
        load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    if PERSISTENT_COMPANY_PROJECTS:
        job = workflows.create_job(workspace_id, [dataset_id], "cleaning-apply:{0}:{1}".format(dataset_id, uuid4().hex), current_step="cleaning-planning")
    else:
        job = workflows.create_job(workspace_id, [dataset_id], current_step="cleaning-planning")
    link_background_job_to_project(job.id, project_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="cleaning-apply",
            payload={"dataset_id": dataset_id},
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Cleaning input could not be stored") from exc
    dispatch_low_risk_cleaning_plan_job(background_tasks, workspace_id, project_id, dataset_id, workflows, job)
    return workflow_job_payload(job, project_id)


def cleaning_result_ref(workspace_id: str, job_id: str) -> str:
    return "cleaning/{0}/{1}/result.json".format(workspace_id, job_id)


def save_cleaning_result(workspace_id: str, job_id: str, result: dict) -> None:
    OBJECT_STORAGE.put(cleaning_result_ref(workspace_id, job_id), json.dumps(result, separators=(",", ":")).encode("utf-8"))


def load_cleaning_result(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        return json.loads(OBJECT_STORAGE.get(cleaning_result_ref(workspace_id, job_id)))
    except Exception:
        return None


def run_low_risk_cleaning_plan_background(workspace_id: str, project_id: str, dataset_id: str, workflows, job) -> None:
    try:
        execute_low_risk_cleaning_plan_job(workspace_id, project_id, dataset_id, workflows, job)
    except HTTPException:
        return


def dispatch_low_risk_cleaning_plan_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, dataset_id: str, workflows, job) -> None:
    if PERSISTENT_IMPORT_WORKFLOW is None:
        background_tasks.add_task(run_low_risk_cleaning_plan_background, workspace_id, project_id, dataset_id, workflows, job)
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Cleaning queue is unavailable") from exc


def execute_low_risk_cleaning_plan_job(workspace_id: str, project_id: str, dataset_id: str, workflows, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        payload = perform_low_risk_cleaning_plan_job(workspace_id, project_id, dataset_id, workflows, job)
    except HTTPException:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise
    except TruvenError as exc:
        workflows.fail(job.id, exc.code.value)
        raise HTTPException(exc.status_code, exc.message) from exc
    except ValueError as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(422, str(exc)) from exc
    except RuntimeError as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, str(exc)) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Cleaning could not be completed") from exc
    workflows.transition(job.id, "COMPLETED")
    return payload


def perform_low_risk_cleaning_plan_job(workspace_id: str, project_id: str, dataset_id: str, workflows, job) -> dict:
    workflows.update_step(job.id, "cleaning-planning")
    project = company_project_repository().get_project(workspace_id, project_id)
    dataset = load_project_dataset(workspace_id, project_id, dataset_id)
    plan = build_cleaning_plan(dataset, project.objective or "", data_understanding_service())
    if plan["state"] != "READY":
        raise TruvenError(
            ErrorCode.TOOL_VALIDATION_ERROR,
            "Bu plan inceleme gerektiriyor; temiz sürüm oluşturmak için önce İnceleme kuyruğundan onay verin.",
            409,
        )
    workflows.update_step(job.id, "cleaning-apply")
    result = persist_project_clean_version(
        workspace_id,
        project_id,
        dataset_id,
        plan,
        idempotency_key="{0}:cleaning.v2".format(job.id),
        storage_ref="clean/{0}/{1}/jobs/{2}/approved-cleaning.csv".format(workspace_id, dataset_id, job.id),
    )
    workflows.update_step(job.id, "cleaning-version")
    payload = clean_version_payload(result)
    save_cleaning_result(workspace_id, job.id, payload)
    workflows.update_step(job.id, "cleaning-complete")
    return payload


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/cleaning-plan/apply/jobs/{job_id}")
def get_low_risk_cleaning_plan_job(workspace_id: str, project_id: str, dataset_id: str, job_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, "Cleaning job not found in selected project")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        job = workflows.get(job_id)
    except KeyError as exc:
        raise HTTPException(404, "Cleaning job not found in selected project") from exc
    scoped_dataset_id = low_risk_cleaning_job_input(job, project_id)
    if scoped_dataset_id != dataset_id:
        raise HTTPException(404, "Cleaning job not found for selected dataset")
    return {**workflow_job_payload(job, project_id), "result": load_cleaning_result(workspace_id, job_id)}


def load_project_dataset(workspace_id: str, project_id: str, dataset_id: str) -> Dataset:
    """Load a project-scoped dataset from memory or its durable raw source.

    The API process may restart after imports are persisted, so analysis and
    insight endpoints must not rely solely on the transient DATASETS cache.
    """
    cached = DATASETS.get(dataset_id)
    if cached is not None and cached.workspace_id == workspace_id and getattr(cached, "project_id", None) == project_id:
        return cached
    persistent_datasets = getattr(PERSISTENT_IMPORT_WORKFLOW, "_datasets", None)
    if persistent_datasets is None:
        raise KeyError(dataset_id)
    persisted_dataset = next(item for item in persistent_datasets.list_for_project(workspace_id, project_id) if item.id == dataset_id)
    raw_version = persistent_datasets.get_raw_version_for_project(workspace_id, project_id, dataset_id)
    raw_content = OBJECT_STORAGE.get(raw_version.storage_ref)
    storage_ref = raw_version.storage_ref.lower()
    if storage_ref.endswith(".pdf"):
        dataset = Dataset(dataset_id, persisted_dataset.name, workspace_id, ["page", "text"], extract_pdf_text(raw_content), "", "", [], [])
    elif storage_ref.endswith((".png", ".jpg", ".jpeg")):
        extracted = extract_image_text(raw_content)
        dataset = Dataset(dataset_id, persisted_dataset.name, workspace_id, ["image", "text", "confidence"], [{"image": "1", "text": extracted["text"], "confidence": str(extracted["confidence"])}], "", "", [], [])
    else:
        dataset = parse_csv(persisted_dataset.name, raw_content, workspace_id)
        assess_quality(dataset)
    dataset.id = dataset_id
    dataset.project_id = project_id
    DATASETS[dataset_id] = dataset
    return dataset


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/exports")
def list_project_exports(workspace_id: str, project_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    records = project_export_records(workspace_id, project_id)
    return {"items": [{"id": item.id, "name": item.name, "export_type": item.export_type, "state": item.state, "created_at": item.created_at, "storage_ref": item.storage_ref} for item in records]}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/exports/project-package", status_code=201)
def create_project_export_package(workspace_id: str, project_id: str, request: DatasetExportRequest) -> dict:
    """Create a ZIP from only the selected project's already-created outputs."""
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    try:
        name = normalized_project_export_package_name(request.name)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    exports = export_repository()
    try:
        content = build_project_export_package(exports.list_for_project(workspace_id, project_id), OBJECT_STORAGE)
    except (KeyError, ValueError) as exc:
        raise HTTPException(409, str(exc)) from exc
    record = persist_export_artifact(exports, OBJECT_STORAGE, workspace_id, project_id, name, "ZIP", content)
    return export_record_payload(record)


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/exports/project-package/jobs", status_code=202)
def start_project_export_package_job(workspace_id: str, project_id: str, request: DatasetExportRequest, background_tasks: BackgroundTasks) -> dict:
    """Queue ZIP package creation so packaging does not block the UI."""
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    try:
        name = normalized_project_export_package_name(request.name)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    if PERSISTENT_COMPANY_PROJECTS:
        job = workflows.create_job(workspace_id, [], "project-export-package:{0}:{1}".format(project_id, uuid4().hex), current_step="export-package-planning")
    else:
        job = workflows.create_job(workspace_id, [], current_step="export-package-planning")
    link_background_job_to_project(job.id, project_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="project-export-package",
            payload={"name": name},
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Project package input could not be stored") from exc
    dispatch_project_export_package_job(background_tasks, workspace_id, project_id, name, workflows, job)
    return workflow_job_payload(job, project_id)


def project_export_package_result_ref(workspace_id: str, job_id: str) -> str:
    return "exports/{0}/{1}/project-package-result.json".format(workspace_id, job_id)


def save_project_export_package_result(workspace_id: str, job_id: str, result: dict) -> None:
    OBJECT_STORAGE.put(project_export_package_result_ref(workspace_id, job_id), json.dumps(result, separators=(",", ":")).encode("utf-8"))


def load_project_export_package_result(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        return json.loads(OBJECT_STORAGE.get(project_export_package_result_ref(workspace_id, job_id)))
    except Exception:
        return None


def run_project_export_package_background(workspace_id: str, project_id: str, name: str, workflows, job) -> None:
    try:
        execute_project_export_package_job(workspace_id, project_id, name, workflows, job)
    except HTTPException:
        return


def dispatch_project_export_package_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, name: str, workflows, job) -> None:
    if PERSISTENT_IMPORT_WORKFLOW is None:
        background_tasks.add_task(run_project_export_package_background, workspace_id, project_id, name, workflows, job)
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Project package queue is unavailable") from exc


def execute_project_export_package_job(workspace_id: str, project_id: str, name: str, workflows, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        payload = perform_project_export_package_job(workspace_id, project_id, name, workflows, job)
    except TruvenError as exc:
        workflows.fail(job.id, exc.code.value)
        raise HTTPException(exc.status_code, exc.message) from exc
    except (KeyError, ValueError) as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Project package could not be completed") from exc
    workflows.transition(job.id, "COMPLETED")
    return payload


def perform_project_export_package_job(workspace_id: str, project_id: str, name: str, workflows, job) -> dict:
    workflows.update_step(job.id, "export-package-planning")
    payload = load_project_export_package_result(workspace_id, job.id)
    if payload is None:
        exports = export_repository()
        storage_ref = "exports/{0}/{1}/jobs/{2}/project-package.zip".format(workspace_id, project_id, job.id)
        existing = exports.find_for_storage_ref(workspace_id, project_id, storage_ref)
        workflows.update_step(job.id, "export-package-building")
        if existing is None:
            try:
                content = build_project_export_package(exports.list_for_project(workspace_id, project_id), OBJECT_STORAGE)
                record = persist_export_artifact(
                    exports,
                    OBJECT_STORAGE,
                    workspace_id,
                    project_id,
                    name,
                    "ZIP",
                    content,
                    storage_ref=storage_ref,
                )
            except (KeyError, ValueError) as exc:
                raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc), 409) from exc
        else:
            record = existing
        payload = export_record_payload(record)
        save_project_export_package_result(workspace_id, job.id, payload)
    else:
        workflows.update_step(job.id, "export-package-building")
    workflows.update_step(job.id, "export-package-complete")
    return payload


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/exports/project-package/jobs/{job_id}")
def get_project_export_package_job(workspace_id: str, project_id: str, job_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, "Export job not found in selected project")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        job = workflows.get(job_id)
    except KeyError as exc:
        raise HTTPException(404, "Export job not found in selected project") from exc
    return {**workflow_job_payload(job, project_id), "result": load_project_export_package_result(workspace_id, job_id)}


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/clean-versions")
def list_project_clean_versions(workspace_id: str, project_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    datasets = getattr(PERSISTENT_IMPORT_WORKFLOW, "_datasets", None)
    if datasets is None:
        raise HTTPException(503, "Persistent clean dataset versions are unavailable in this runtime")
    items = datasets.list_clean_versions_for_project(workspace_id, project_id)
    try:
        dataset_names = {item.id: item.name for item in datasets.list_for_project(workspace_id, project_id)}
    except AttributeError:
        dataset_names = {}
    return {"items": [{
        "id": item.id,
        "dataset_id": item.dataset_id,
        "dataset_name": dataset_names.get(item.dataset_id, "Veri seti"),
        "row_count": item.row_count,
        "created_at": item.created_at,
    } for item in items]}


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/cleaning-summary")
def get_project_dataset_cleaning_summary(workspace_id: str, project_id: str, dataset_id: str) -> dict:
    """Describe the immutable raw-to-clean projection for one project dataset."""
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    datasets = getattr(PERSISTENT_IMPORT_WORKFLOW, "_datasets", None)
    if datasets is None:
        raise HTTPException(503, "Persistent clean dataset versions are unavailable in this runtime")
    try:
        raw = datasets.get_raw_version_for_project(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    clean_versions = [item for item in datasets.list_clean_versions_for_project(workspace_id, project_id) if item.dataset_id == dataset_id]
    if not clean_versions:
        return {"state": "PENDING", "raw_version_id": raw.id, "raw_row_count": raw.row_count, "clean_version_id": None, "clean_row_count": None, "changes": [], "plan_steps": []}
    clean = clean_versions[0]
    metadata = {}
    if PERSISTENT_IMPORT_REPOSITORY is not None:
        try:
            metadata = PERSISTENT_IMPORT_REPOSITORY.parse_metadata_for_version(raw.id)
        except KeyError:
            metadata = {}
    transformation = transformation_repository().latest_for_version(clean.id) if transformation_repository() is not None else None
    history = transformation.parameters if transformation is not None else {}
    changes = history.get("changes", []) or metadata.get("cleaning", {}).get("changes", [])
    if not changes:
        removed = max(0, raw.row_count - clean.row_count)
        changes = [{"type": "duplicate_removed", "count": removed, "reason_code": "DUPLICATE_RECORD"}] if removed else []
    return {"state": "COMPLETED", "raw_version_id": raw.id, "raw_row_count": raw.row_count, "clean_version_id": clean.id, "clean_row_count": clean.row_count, "changes": changes, "plan_steps": history.get("plan_steps", [])}


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/source-clean-output")
def preview_source_clean_output(workspace_id: str, project_id: str, dataset_id: str) -> dict:
    """Preview the separate clean text output available for an image/PDF source."""
    try:
        project = company_project_repository().get_project(workspace_id, project_id)
        output = build_source_clean_output(load_project_dataset(workspace_id, project_id, dataset_id))
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    output_dataset = Dataset(dataset_id, output["name"], workspace_id, output["columns"], output["rows"], "", "", [], [])
    field_suggestions = data_understanding_service().understand(output_dataset, project.objective or "")
    return {
        "name": output["name"], "output_kind": output["output_kind"], "columns": output["columns"], "rows": output["rows"][:20], "row_count": len(output["rows"]), "history": output["history"],
        "field_suggestions": {"state": field_suggestions["state"], "fields": field_suggestions["fields"]},
    }


def build_project_source_group_output(workspace_id: str, project_id: str, source_type: str) -> dict:
    """Build one readable, traceable view for a source type without mutating inputs.

    This is a presentation/export grouping only.  It does not create a joined
    dataset and the source filename remains in every emitted row.
    """
    normalized_type = source_type.upper()
    if normalized_type not in {"IMAGE", "TABLE", "DOCUMENT"}:
        raise HTTPException(422, "Kaynak türü IMAGE, TABLE veya DOCUMENT olmalıdır.")
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    outputs, excluded, source_names = [], [], []
    for record in project_dataset_records(workspace_id, project_id):
        try:
            dataset = load_project_dataset(workspace_id, project_id, record.id)
        except (KeyError, StopIteration):
            excluded.append({"dataset_id": record.id, "name": record.name, "reason": "Kaynak okunamadı."})
            continue
        if source_inventory_item(dataset)["source_type"] != normalized_type:
            continue
        source_names.append(dataset.name)
        if normalized_type == "TABLE":
            columns = ["kaynak_dosyası", *dataset.columns]
            rows = [{"kaynak_dosyası": dataset.name, **{column: str(row.get(column, "")) for column in dataset.columns}} for row in dataset.rows]
            outputs.append({"columns": columns, "rows": rows})
            continue
        try:
            output = build_source_clean_output(dataset)
            outputs.append({"columns": output["columns"], "rows": output["rows"]})
        except ValueError as exc:
            excluded.append({"dataset_id": dataset.id, "name": dataset.name, "reason": str(exc)})
    if not outputs:
        return {"source_type": normalized_type, "source_count": len(source_names), "structured_source_count": 0, "columns": [], "rows": [], "row_count": 0, "excluded": excluded, "history": {"source_name": source_type.title(), "source_type": normalized_type, "output_kind_label": "Yapılandırılmış kaynak grubu", "clean_row_count": 0}}
    columns = list(dict.fromkeys(column for output in outputs for column in output["columns"]))
    rows = [{column: row.get(column, "") for column in columns} for output in outputs for row in output["rows"]]
    labels = {"IMAGE": "Görseller", "TABLE": "Tablolar", "DOCUMENT": "Belgeler"}
    return {"source_type": normalized_type, "source_count": len(source_names), "structured_source_count": len(outputs), "columns": columns, "rows": rows, "row_count": len(rows), "excluded": excluded, "history": {"source_name": f"{labels[normalized_type]} ({len(outputs)} kaynak)", "source_type": normalized_type, "output_kind_label": "Yapılandırılmış kaynak grubu", "clean_row_count": len(rows)}}


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/source-groups/{source_type}/structured-output")
def preview_project_source_group_output(workspace_id: str, project_id: str, source_type: str) -> dict:
    output = build_project_source_group_output(workspace_id, project_id, source_type)
    return {**output, "rows": output["rows"][:100]}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/source-groups/{source_type}/structured-output/exports/{export_type}", status_code=201)
def create_project_source_group_output_export(workspace_id: str, project_id: str, source_type: str, export_type: str, request: DatasetExportRequest) -> dict:
    try:
        normalized_source_type, normalized_type, name = normalized_source_group_output_export_input(source_type, export_type, request.name)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    output = build_project_source_group_output(workspace_id, project_id, normalized_source_type)
    if not output["rows"]:
        raise HTTPException(409, "Bu kaynak türünde dışa aktarılacak yapılandırılmış kayıt bulunamadı.")
    content = export_source_clean_csv(output["columns"], output["rows"]) if normalized_type == "CSV" else export_source_clean_xlsx(output["columns"], output["rows"], output["history"])
    exports = export_repository()
    record = persist_export_artifact(exports, OBJECT_STORAGE, workspace_id, project_id, name, normalized_type, content)
    return export_record_payload(record)


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/source-groups/{source_type}/structured-output/exports/{export_type}/jobs", status_code=202)
def start_project_source_group_output_export_job(workspace_id: str, project_id: str, source_type: str, export_type: str, request: DatasetExportRequest, background_tasks: BackgroundTasks) -> dict:
    try:
        normalized_source_type, normalized_export_type, name = normalized_source_group_output_export_input(source_type, export_type, request.name)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    if PERSISTENT_COMPANY_PROJECTS:
        job = workflows.create_job(workspace_id, [], "source-group-output-export:{0}:{1}:{2}".format(project_id, normalized_source_type, uuid4().hex), current_step="source-group-export-planning")
    else:
        job = workflows.create_job(workspace_id, [], current_step="source-group-export-planning")
    link_background_job_to_project(job.id, project_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="source-group-output-export",
            payload={"source_type": normalized_source_type, "export_type": normalized_export_type, "name": name},
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Source group output export input could not be stored") from exc
    dispatch_project_source_group_output_export_job(
        background_tasks, workspace_id, project_id, normalized_source_type, normalized_export_type, name, workflows, job
    )
    return workflow_job_payload(job, project_id)


def source_output_export_result_ref(workspace_id: str, job_id: str) -> str:
    return "exports/{0}/{1}/source-output-export-result.json".format(workspace_id, job_id)


def save_source_output_export_result(workspace_id: str, job_id: str, result: dict) -> None:
    OBJECT_STORAGE.put(source_output_export_result_ref(workspace_id, job_id), json.dumps(result, separators=(",", ":")).encode("utf-8"))


def load_source_output_export_result(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        return json.loads(OBJECT_STORAGE.get(source_output_export_result_ref(workspace_id, job_id)))
    except Exception:
        return None


def run_project_source_group_output_export_background(workspace_id: str, project_id: str, source_type: str, export_type: str, name: str, workflows, job) -> None:
    try:
        execute_project_source_group_output_export_job(workspace_id, project_id, source_type, export_type, name, workflows, job)
    except HTTPException:
        return


def dispatch_project_source_group_output_export_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, source_type: str, export_type: str, name: str, workflows, job) -> None:
    if PERSISTENT_COMPANY_PROJECTS is None:
        background_tasks.add_task(
            run_project_source_group_output_export_background,
            workspace_id,
            project_id,
            source_type,
            export_type,
            name,
            workflows,
            job,
        )
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Source group output export queue is unavailable") from exc


def execute_project_source_group_output_export_job(workspace_id: str, project_id: str, source_type: str, export_type: str, name: str, workflows, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        payload = perform_project_source_group_output_export_job(
            workspace_id, project_id, source_type, export_type, name, workflows, job
        )
    except TruvenError as exc:
        workflows.fail(job.id, exc.code.value)
        raise HTTPException(exc.status_code, exc.message) from exc
    except HTTPException as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise exc
    except ValueError as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Source group output export could not be completed") from exc
    workflows.transition(job.id, "COMPLETED")
    return payload


def perform_project_source_group_output_export_job(workspace_id: str, project_id: str, source_type: str, export_type: str, name: str, workflows, job) -> dict:
    workflows.update_step(job.id, "source-group-export-planning")
    payload = load_source_output_export_result(workspace_id, job.id)
    if payload is None:
        exports = export_repository()
        storage_ref = "exports/{0}/{1}/jobs/{2}/source-group-output.{3}".format(workspace_id, project_id, job.id, export_type.lower())
        existing = exports.find_for_storage_ref(workspace_id, project_id, storage_ref)
        workflows.update_step(job.id, "source-group-export-rendering")
        if existing is None:
            try:
                output = build_project_source_group_output(workspace_id, project_id, source_type)
            except HTTPException as exc:
                raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc.detail), exc.status_code) from exc
            if not output["rows"]:
                raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Bu kaynak türünde dışa aktarılacak yapılandırılmış kayıt bulunamadı.", 409)
            try:
                content = export_source_clean_csv(output["columns"], output["rows"]) if export_type == "CSV" else export_source_clean_xlsx(output["columns"], output["rows"], output["history"])
                record = persist_export_artifact(
                    exports,
                    OBJECT_STORAGE,
                    workspace_id,
                    project_id,
                    name,
                    export_type,
                    content,
                    storage_ref=storage_ref,
                )
            except ValueError as exc:
                raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc), 422) from exc
        else:
            record = existing
        payload = export_record_payload(record)
        save_source_output_export_result(workspace_id, job.id, payload)
    else:
        workflows.update_step(job.id, "source-group-export-rendering")
    workflows.update_step(job.id, "source-group-export-complete")
    return payload


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/source-clean-output/exports/{export_type}", status_code=201)
def create_source_clean_output_export(workspace_id: str, project_id: str, dataset_id: str, export_type: str, request: DatasetExportRequest) -> dict:
    """Persist a project-scoped CSV/XLSX artifact for extracted source text."""
    try:
        dataset_id, normalized_type, name = normalized_source_clean_output_export_input(dataset_id, export_type, request.name)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    try:
        company_project_repository().get_project(workspace_id, project_id)
        output = build_source_clean_output(load_project_dataset(workspace_id, project_id, dataset_id))
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    content = export_source_clean_csv(output["columns"], output["rows"]) if normalized_type == "CSV" else export_source_clean_xlsx(output["columns"], output["rows"], output["history"])
    exports = export_repository()
    record = persist_export_artifact(exports, OBJECT_STORAGE, workspace_id, project_id, name, normalized_type, content)
    return export_record_payload(record)


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/source-clean-output/exports/{export_type}/jobs", status_code=202)
def start_source_clean_output_export_job(workspace_id: str, project_id: str, dataset_id: str, export_type: str, request: DatasetExportRequest, background_tasks: BackgroundTasks) -> dict:
    try:
        dataset_id, normalized_type, name = normalized_source_clean_output_export_input(dataset_id, export_type, request.name)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    try:
        company_project_repository().get_project(workspace_id, project_id)
        dataset = load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    if tuple(dataset.columns) not in {("image", "text", "confidence"), ("page", "text")}:
        raise HTTPException(409, "Bu çıktı yalnız görsel veya belge kaynaklarından hazırlanabilir.")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    if PERSISTENT_COMPANY_PROJECTS:
        job = workflows.create_job(workspace_id, [dataset_id], "source-clean-output-export:{0}:{1}:{2}".format(project_id, dataset_id, uuid4().hex), current_step="source-output-export-planning")
    else:
        job = workflows.create_job(workspace_id, [dataset_id], current_step="source-output-export-planning")
    link_background_job_to_project(job.id, project_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="source-clean-output-export",
            payload={"dataset_id": dataset_id, "export_type": normalized_type, "name": name},
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Source clean output export input could not be stored") from exc
    dispatch_source_clean_output_export_job(
        background_tasks, workspace_id, project_id, dataset_id, normalized_type, name, workflows, job
    )
    return workflow_job_payload(job, project_id)


def run_source_clean_output_export_background(workspace_id: str, project_id: str, dataset_id: str, export_type: str, name: str, workflows, job) -> None:
    try:
        execute_source_clean_output_export_job(workspace_id, project_id, dataset_id, export_type, name, workflows, job)
    except HTTPException:
        return


def dispatch_source_clean_output_export_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, dataset_id: str, export_type: str, name: str, workflows, job) -> None:
    if PERSISTENT_COMPANY_PROJECTS is None:
        background_tasks.add_task(
            run_source_clean_output_export_background,
            workspace_id,
            project_id,
            dataset_id,
            export_type,
            name,
            workflows,
            job,
        )
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Source clean output export queue is unavailable") from exc


def execute_source_clean_output_export_job(workspace_id: str, project_id: str, dataset_id: str, export_type: str, name: str, workflows, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        payload = perform_source_clean_output_export_job(
            workspace_id, project_id, dataset_id, export_type, name, workflows, job
        )
    except TruvenError as exc:
        workflows.fail(job.id, exc.code.value)
        raise HTTPException(exc.status_code, exc.message) from exc
    except (KeyError, StopIteration) as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(404, "Dataset not found in selected project") from exc
    except ValueError as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Source clean output export could not be completed") from exc
    workflows.transition(job.id, "COMPLETED")
    return payload


def perform_source_clean_output_export_job(workspace_id: str, project_id: str, dataset_id: str, export_type: str, name: str, workflows, job) -> dict:
    workflows.update_step(job.id, "source-output-export-planning")
    payload = load_source_output_export_result(workspace_id, job.id)
    if payload is None:
        try:
            dataset = load_project_dataset(workspace_id, project_id, dataset_id)
        except (KeyError, StopIteration) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Dataset not found in selected project", 404) from exc
        if tuple(dataset.columns) not in {("image", "text", "confidence"), ("page", "text")}:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Bu çıktı yalnız görsel veya belge kaynaklarından hazırlanabilir.", 409)
        exports = export_repository()
        storage_ref = "exports/{0}/{1}/jobs/{2}/source-clean-output.{3}".format(workspace_id, project_id, job.id, export_type.lower())
        existing = exports.find_for_storage_ref(workspace_id, project_id, storage_ref)
        workflows.update_step(job.id, "source-output-export-rendering")
        if existing is None:
            try:
                output = build_source_clean_output(dataset)
                content = export_source_clean_csv(output["columns"], output["rows"]) if export_type == "CSV" else export_source_clean_xlsx(output["columns"], output["rows"], output["history"])
                record = persist_export_artifact(
                    exports,
                    OBJECT_STORAGE,
                    workspace_id,
                    project_id,
                    name,
                    export_type,
                    content,
                    storage_ref=storage_ref,
                )
            except ValueError as exc:
                raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc), 409) from exc
        else:
            record = existing
        payload = export_record_payload(record)
        save_source_output_export_result(workspace_id, job.id, payload)
    else:
        workflows.update_step(job.id, "source-output-export-rendering")
    workflows.update_step(job.id, "source-output-export-complete")
    return payload


def get_source_output_export_job_payload(
    workspace_id: str,
    project_id: str,
    job_id: str,
    not_found_detail: str,
    dataset_id: Optional[str] = None,
    export_type: Optional[str] = None,
    source_type: Optional[str] = None,
) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, not_found_detail)
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        job = workflows.get(job_id)
    except KeyError as exc:
        raise HTTPException(404, not_found_detail) from exc
    if dataset_id is not None and export_type is not None:
        job_input = source_clean_output_export_job_input(job, project_id)
        if job_input is None or job_input[0] != dataset_id or job_input[1] != export_type.upper():
            raise HTTPException(404, not_found_detail)
    if source_type is not None and export_type is not None:
        job_input = source_group_output_export_job_input(job, project_id)
        if job_input is None or job_input[0] != source_type.upper() or job_input[1] != export_type.upper():
            raise HTTPException(404, not_found_detail)
    return {**workflow_job_payload(job, project_id), "result": load_source_output_export_result(workspace_id, job_id)}


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/source-groups/{source_type}/structured-output/exports/{export_type}/jobs/{job_id}")
def get_project_source_group_output_export_job(workspace_id: str, project_id: str, source_type: str, export_type: str, job_id: str) -> dict:
    return get_source_output_export_job_payload(
        workspace_id,
        project_id,
        job_id,
        "Source group export job not found in selected project",
        source_type=source_type,
        export_type=export_type,
    )


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/source-clean-output/exports/{export_type}/jobs/{job_id}")
def get_source_clean_output_export_job(workspace_id: str, project_id: str, dataset_id: str, export_type: str, job_id: str) -> dict:
    return get_source_output_export_job_payload(
        workspace_id,
        project_id,
        job_id,
        "Source clean output export job not found in selected project",
        dataset_id=dataset_id,
        export_type=export_type,
    )


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/dataset-versions/{dataset_version_id}/exports/{export_type}", status_code=201)
def create_clean_version_export(workspace_id: str, project_id: str, dataset_version_id: str, export_type: str, request: DatasetExportRequest) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    try:
        dataset_version_id, normalized_type, name = normalized_clean_version_export_input(dataset_version_id, export_type, request.name)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    datasets = getattr(PERSISTENT_IMPORT_WORKFLOW, "_datasets", None)
    if datasets is None:
        raise HTTPException(503, "Persistent clean dataset versions are unavailable in this runtime")
    try:
        clean_version = datasets.get_version_for_project(workspace_id, project_id, dataset_version_id)
        exports = PostgresExportRepository(datasets.engine) if hasattr(datasets, "engine") else EXPORTS
        metadata, transformations, dataset_name = clean_export_context(datasets, workspace_id, project_id, clean_version)
        record = persist_clean_version_export(
            exports, OBJECT_STORAGE, workspace_id, project_id, name, normalized_type, clean_version,
            metadata=metadata, transformations=transformations, dataset_name=dataset_name,
        )
    except KeyError as exc:
        raise HTTPException(404, "Clean dataset version not found in selected project") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return export_record_payload(record)


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/dataset-versions/{dataset_version_id}/exports/{export_type}/jobs", status_code=202)
def start_clean_version_export_job(workspace_id: str, project_id: str, dataset_version_id: str, export_type: str, request: DatasetExportRequest, background_tasks: BackgroundTasks) -> dict:
    """Queue clean data CSV/XLSX export creation so large files do not block the UI."""
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    try:
        dataset_version_id, normalized_type, name = normalized_clean_version_export_input(dataset_version_id, export_type, request.name)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    datasets = getattr(PERSISTENT_IMPORT_WORKFLOW, "_datasets", None)
    if datasets is None:
        raise HTTPException(503, "Persistent clean dataset versions are unavailable in this runtime")
    try:
        clean_version = datasets.get_version_for_project(workspace_id, project_id, dataset_version_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Clean dataset version not found in selected project") from exc
    if not clean_version.parent_version_id or clean_version.operation_id != "cleaning.v1":
        raise HTTPException(422, "Yalnızca doğrulanmış clean dataset version export edilebilir.")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    if PERSISTENT_COMPANY_PROJECTS:
        job = workflows.create_job(workspace_id, [dataset_version_id], "clean-version-export:{0}:{1}:{2}".format(project_id, normalized_type, uuid4().hex), current_step="clean-export-planning")
    else:
        job = workflows.create_job(workspace_id, [dataset_version_id], current_step="clean-export-planning")
    link_background_job_to_project(job.id, project_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="clean-version-export",
            payload={"dataset_version_id": dataset_version_id, "export_type": normalized_type, "name": name},
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Clean version export input could not be stored") from exc
    dispatch_clean_version_export_job(
        background_tasks, workspace_id, project_id, dataset_version_id, normalized_type, name, workflows, job
    )
    return workflow_job_payload(job, project_id)


def clean_version_export_result_ref(workspace_id: str, job_id: str) -> str:
    return "exports/{0}/{1}/clean-version-export-result.json".format(workspace_id, job_id)


def save_clean_version_export_result(workspace_id: str, job_id: str, result: dict) -> None:
    OBJECT_STORAGE.put(clean_version_export_result_ref(workspace_id, job_id), json.dumps(result, separators=(",", ":")).encode("utf-8"))


def load_clean_version_export_result(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        return json.loads(OBJECT_STORAGE.get(clean_version_export_result_ref(workspace_id, job_id)))
    except Exception:
        return None


def run_clean_version_export_background(workspace_id: str, project_id: str, dataset_version_id: str, export_type: str, name: str, workflows, job) -> None:
    try:
        execute_clean_version_export_job(workspace_id, project_id, dataset_version_id, export_type, name, workflows, job)
    except HTTPException:
        return


def dispatch_clean_version_export_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, dataset_version_id: str, export_type: str, name: str, workflows, job) -> None:
    if PERSISTENT_COMPANY_PROJECTS is None:
        background_tasks.add_task(
            run_clean_version_export_background,
            workspace_id,
            project_id,
            dataset_version_id,
            export_type,
            name,
            workflows,
            job,
        )
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Clean version export queue is unavailable") from exc


def execute_clean_version_export_job(workspace_id: str, project_id: str, dataset_version_id: str, export_type: str, name: str, workflows, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        payload = perform_clean_version_export_job(
            workspace_id, project_id, dataset_version_id, export_type, name, workflows, job
        )
    except TruvenError as exc:
        workflows.fail(job.id, exc.code.value)
        raise HTTPException(exc.status_code, exc.message) from exc
    except HTTPException as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise exc
    except KeyError as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(404, "Clean dataset version not found in selected project") from exc
    except ValueError as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Clean version export could not be completed") from exc
    workflows.transition(job.id, "COMPLETED")
    return payload


def perform_clean_version_export_job(workspace_id: str, project_id: str, dataset_version_id: str, export_type: str, name: str, workflows, job) -> dict:
    workflows.update_step(job.id, "clean-export-planning")
    payload = load_clean_version_export_result(workspace_id, job.id)
    if payload is None:
        datasets = getattr(PERSISTENT_IMPORT_WORKFLOW, "_datasets", None)
        if datasets is None:
            raise RuntimeError("Persistent clean dataset versions are unavailable in this runtime")
        try:
            clean_version = datasets.get_version_for_project(workspace_id, project_id, dataset_version_id)
        except (KeyError, StopIteration) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Clean dataset version not found in selected project", 404) from exc
        if not clean_version.parent_version_id or clean_version.operation_id != "cleaning.v1":
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Yalnızca doğrulanmış clean dataset version export edilebilir.", 422)
        exports = PostgresExportRepository(datasets.engine) if hasattr(datasets, "engine") else EXPORTS
        storage_ref = "exports/{0}/{1}/jobs/{2}/clean-version.{3}".format(workspace_id, project_id, job.id, export_type.lower())
        existing = exports.find_for_storage_ref(workspace_id, project_id, storage_ref)
        workflows.update_step(job.id, "clean-export-rendering")
        if existing is None:
            metadata, transformations, dataset_name = clean_export_context(datasets, workspace_id, project_id, clean_version)
            try:
                record = persist_clean_version_export(
                    exports,
                    OBJECT_STORAGE,
                    workspace_id,
                    project_id,
                    name,
                    export_type,
                    clean_version,
                    metadata=metadata,
                    transformations=transformations,
                    dataset_name=dataset_name,
                    storage_ref=storage_ref,
                )
            except (KeyError, ValueError) as exc:
                raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc), 422) from exc
        else:
            record = existing
        payload = export_record_payload(record)
        save_clean_version_export_result(workspace_id, job.id, payload)
    else:
        workflows.update_step(job.id, "clean-export-rendering")
    workflows.update_step(job.id, "clean-export-complete")
    return payload


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/dataset-versions/{dataset_version_id}/exports/{export_type}/jobs/{job_id}")
def get_clean_version_export_job(workspace_id: str, project_id: str, dataset_version_id: str, export_type: str, job_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, "Clean export job not found in selected project")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        job = workflows.get(job_id)
    except KeyError as exc:
        raise HTTPException(404, "Clean export job not found in selected project") from exc
    job_input = clean_version_export_job_input(job, project_id)
    if job_input is None or job_input[0] != dataset_version_id or job_input[1] != export_type.upper():
        raise HTTPException(404, "Clean export job not found for selected dataset and format")
    return {**workflow_job_payload(job, project_id), "result": load_clean_version_export_result(workspace_id, job_id)}


def clean_export_context(datasets, workspace_id: str, project_id: str, clean_version) -> tuple[dict, dict, str]:
    """Load only selected-project lineage metadata for the Excel package."""
    metadata: dict = {}
    transformations: dict = {}
    dataset_name = ""
    try:
        source_dataset = next(item for item in datasets.list_for_project(workspace_id, project_id) if item.id == clean_version.dataset_id)
        dataset_name = source_dataset.name
    except (AttributeError, StopIteration):
        pass
    try:
        raw_version = datasets.get_raw_version_for_project(workspace_id, project_id, clean_version.dataset_id)
        if PERSISTENT_IMPORT_REPOSITORY is not None:
            metadata = PERSISTENT_IMPORT_REPOSITORY.parse_metadata_for_version(raw_version.id)
    except (AttributeError, KeyError, StopIteration):
        pass
    repository = transformation_repository()
    if repository is not None:
        transformation = repository.latest_for_version(clean_version.id)
        if transformation is not None:
            transformations = transformation.parameters
    return metadata, transformations, dataset_name


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/exports/evidence-pdf", status_code=201)
def create_evidence_pdf_export(workspace_id: str, project_id: str, request: EvidenceExportRequest) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    try:
        name, evidence = normalized_evidence_pdf_input(request.name, request.evidence)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    exports = export_repository()
    record = persist_export_artifact(exports, OBJECT_STORAGE, workspace_id, project_id, name, "PDF", render_evidence_pdf(evidence))
    return export_record_payload(record)


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/exports/evidence-pdf/jobs", status_code=202)
def start_evidence_pdf_export_job(workspace_id: str, project_id: str, request: EvidenceExportRequest, background_tasks: BackgroundTasks) -> dict:
    """Queue evidence PDF rendering so report creation does not block navigation."""
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    try:
        name, evidence = normalized_evidence_pdf_input(request.name, request.evidence)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    if PERSISTENT_COMPANY_PROJECTS:
        job = workflows.create_job(workspace_id, [], "evidence-pdf:{0}:{1}".format(project_id, uuid4().hex), current_step="evidence-pdf-planning")
    else:
        job = workflows.create_job(workspace_id, [], current_step="evidence-pdf-planning")
    link_background_job_to_project(job.id, project_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="evidence-pdf",
            payload={"name": name, "evidence": evidence},
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Evidence PDF input could not be stored") from exc
    dispatch_evidence_pdf_export_job(
        background_tasks, workspace_id, project_id, name, evidence, workflows, job
    )
    return workflow_job_payload(job, project_id)


def evidence_pdf_export_result_ref(workspace_id: str, job_id: str) -> str:
    return "exports/{0}/{1}/evidence-pdf-result.json".format(workspace_id, job_id)


def save_evidence_pdf_export_result(workspace_id: str, job_id: str, result: dict) -> None:
    OBJECT_STORAGE.put(evidence_pdf_export_result_ref(workspace_id, job_id), json.dumps(result, separators=(",", ":")).encode("utf-8"))


def load_evidence_pdf_export_result(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        return json.loads(OBJECT_STORAGE.get(evidence_pdf_export_result_ref(workspace_id, job_id)))
    except Exception:
        return None


def run_evidence_pdf_export_background(workspace_id: str, project_id: str, name: str, evidence: dict, workflows, job) -> None:
    try:
        execute_evidence_pdf_export_job(workspace_id, project_id, name, evidence, workflows, job)
    except HTTPException:
        return


def dispatch_evidence_pdf_export_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, name: str, evidence: dict, workflows, job) -> None:
    if PERSISTENT_IMPORT_WORKFLOW is None:
        background_tasks.add_task(
            run_evidence_pdf_export_background,
            workspace_id,
            project_id,
            name,
            evidence,
            workflows,
            job,
        )
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Evidence PDF queue is unavailable") from exc


def execute_evidence_pdf_export_job(workspace_id: str, project_id: str, name: str, evidence: dict, workflows, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        payload = perform_evidence_pdf_export_job(
            workspace_id, project_id, name, evidence, workflows, job
        )
    except TruvenError as exc:
        workflows.fail(job.id, exc.code.value)
        raise HTTPException(exc.status_code, exc.message) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Evidence PDF could not be completed") from exc
    workflows.transition(job.id, "COMPLETED")
    return payload


def perform_evidence_pdf_export_job(workspace_id: str, project_id: str, name: str, evidence: dict, workflows, job) -> dict:
    workflows.update_step(job.id, "evidence-pdf-planning")
    payload = load_evidence_pdf_export_result(workspace_id, job.id)
    if payload is None:
        storage_ref = "exports/{0}/{1}/jobs/{2}/evidence.pdf".format(workspace_id, project_id, job.id)
        existing = export_repository().find_for_storage_ref(workspace_id, project_id, storage_ref)
        workflows.update_step(job.id, "evidence-pdf-rendering")
        if existing is None:
            try:
                record = persist_export_artifact(
                    export_repository(),
                    OBJECT_STORAGE,
                    workspace_id,
                    project_id,
                    name,
                    "PDF",
                    render_evidence_pdf(evidence),
                    storage_ref=storage_ref,
                )
            except (KeyError, ValueError) as exc:
                raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc), 422) from exc
        else:
            record = existing
        payload = export_record_payload(record)
        save_evidence_pdf_export_result(workspace_id, job.id, payload)
    else:
        workflows.update_step(job.id, "evidence-pdf-rendering")
    workflows.update_step(job.id, "evidence-pdf-complete")
    return payload


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/exports/evidence-pdf/jobs/{job_id}")
def get_evidence_pdf_export_job(workspace_id: str, project_id: str, job_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, "Evidence PDF job not found in selected project")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        job = workflows.get(job_id)
    except KeyError as exc:
        raise HTTPException(404, "Evidence PDF job not found in selected project") from exc
    return {**workflow_job_payload(job, project_id), "result": load_evidence_pdf_export_result(workspace_id, job_id)}


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/exports/{export_id}/download")
def download_project_export(workspace_id: str, project_id: str, export_id: str) -> Response:
    try:
        record = export_repository().get_for_project(workspace_id, project_id, export_id)
        media_types = {"CSV": "text/csv; charset=utf-8", "XLSX": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "PDF": "application/pdf", "ZIP": "application/zip"}
        return Response(OBJECT_STORAGE.get(record.storage_ref), media_type=media_types[record.export_type], headers={"Content-Disposition": f'attachment; filename="{record.id}.{record.export_type.lower()}"'})
    except (KeyError, TypeError) as exc:
        raise HTTPException(404, "Export not found") from exc


@app.post("/api/reviews", status_code=201)
def create_review(request: ReviewCreateRequest) -> dict:
    if request.project_id:
        try:
            company_project_repository().get_project(request.workspace_id, request.project_id)
        except KeyError as exc:
            raise HTTPException(404, "Project not found") from exc
    workflows = review_workflow_repository()
    try:
        job = workflows.create_job(request.workspace_id, [request.subject_ref.split(":", 1)[0]], current_step="review")
    except TypeError as exc:
        if "current_step" not in str(exc):
            raise
        job = workflows.create_job(request.workspace_id, [request.subject_ref.split(":", 1)[0]])
    workflows.transition(job.id, "RUNNING")
    workflows.save_checkpoint(job.id, "checkpoint://review/{0}".format(request.subject_ref))
    workflows.transition(job.id, "WAITING_FOR_REVIEW")
    item = review_service().create(request.workspace_id, job.id, request.subject_ref, request.project_id, request.detail)
    return {"id": item.id, "state": item.state, "job_id": job.id}


@app.get("/api/workspaces/{workspace_id}/reviews")
def list_pending_reviews(workspace_id: str) -> dict:
    items = review_service().list_pending(workspace_id)
    return {"items": [{"id": item.id, "subject_ref": item.subject_ref, "state": item.state, "detail": item.detail or {}} for item in items]}


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/reviews")
def list_project_pending_reviews(workspace_id: str, project_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    items = review_service().list_pending_for_project(workspace_id, project_id)
    return {"items": [{"id": item.id, "subject_ref": item.subject_ref, "state": item.state, "detail": item.detail or {}} for item in items]}


@app.post("/api/reviews/{review_item_id}/decisions")
def decide_review(review_item_id: str, request: ReviewDecisionRequest, authorization: str = Header(default="")) -> dict:
    service = REVIEWS if review_item_id in REVIEWS._items else PERSISTENT_REVIEW_SERVICE
    if service is None:
        raise HTTPException(404, "Review item not found")
    try:
        item = service.get_item(review_item_id)
    except KeyError as exc:
        raise HTTPException(404, "Review item not found") from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    actor = authenticated_workspace_user(item.workspace_id, authorization)
    derived_dataset = None
    if request.decision == "APPROVE" and item.project_id and item.subject_ref.endswith(":table-candidate"):
        preview = item.detail.get("preview", {})
        artifact = serialize_approved_table(preview)
        datasets = getattr(PERSISTENT_IMPORT_WORKFLOW, "_datasets", None)
        if datasets is None:
            raise HTTPException(503, "Persistent derived dataset storage is unavailable")
        source_dataset_id = item.subject_ref.rsplit(":", 1)[0]
        source = next((record for record in datasets.list_for_project(item.workspace_id, item.project_id) if record.id == source_dataset_id), None)
        if source is None:
            raise HTTPException(404, "Source dataset not found in selected project")
        candidate_index = int(item.detail.get("candidate_index", 1))
        dataset = datasets.create_dataset(item.workspace_id, approved_table_name(source.name, candidate_index), item.project_id)
        storage_ref = "derived/{0}/{1}/approved-table.csv".format(item.workspace_id, dataset.id)
        OBJECT_STORAGE.put(storage_ref, artifact)
        version = datasets.create_raw_version(dataset.id, storage_ref, len(preview["rows"]))
        derived_dataset = {"id": dataset.id, "raw_version_id": version.id}
    if request.decision == "APPROVE" and item.project_id and item.subject_ref.endswith(":master-dataset-plan"):
        datasets = getattr(PERSISTENT_IMPORT_WORKFLOW, "_datasets", None)
        if datasets is None:
            raise HTTPException(503, "Persistent master dataset storage is unavailable")
        source_datasets = []
        for source in datasets.list_for_project(item.workspace_id, item.project_id):
            try:
                source_datasets.append(load_project_dataset(item.workspace_id, item.project_id, source.id))
            except (KeyError, StopIteration):
                continue
        try:
            prepared = materialize_master_dataset(item.detail.get("plan", {}), source_datasets)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        dataset = datasets.create_dataset(item.workspace_id, prepared["name"], item.project_id)
        storage_ref = "derived/{0}/{1}/master-dataset.csv".format(item.workspace_id, dataset.id)
        OBJECT_STORAGE.put(storage_ref, prepared["content"])
        version = datasets.create_raw_version(dataset.id, storage_ref, len(prepared["rows"]))
        derived_dataset = {"id": dataset.id, "raw_version_id": version.id, "lineage": prepared["lineage"]}
    if request.decision == "APPROVE" and item.project_id and item.subject_ref.endswith(":cleaning-plan"):
        dataset_id = item.subject_ref.rsplit(":", 1)[0]
        try:
            derived_dataset = {"clean_version": persist_project_clean_version(item.workspace_id, item.project_id, dataset_id, item.detail.get("plan", {}))}
        except (KeyError, StopIteration) as exc:
            raise HTTPException(404, "Dataset not found in selected project") from exc
        except (RuntimeError, ValueError) as exc:
            raise HTTPException(422, str(exc)) from exc
    if request.decision == "APPROVE":
        decision = service.approve(review_item_id, actor.id)
    elif request.decision == "REJECT":
        decision = service.reject(review_item_id, actor.id)
    elif request.decision == "EDIT":
        try:
            decision = service.edit(review_item_id, actor.id, request.payload)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    else:
        raise HTTPException(400, "Decision must be APPROVE, REJECT, or EDIT")
    if item.project_id and item.subject_ref.endswith(":connection"):
        candidate_id = item.subject_ref.rsplit(":", 1)[0]
        try:
            connection_repository().set_review_state(item.workspace_id, item.project_id, candidate_id, {"APPROVE": "APPROVED", "REJECT": "REJECTED", "EDIT": "EDITED"}[decision.decision])
        except KeyError:
            pass
    job_state = "RUNNING" if decision.decision in {"APPROVE", "EDIT"} else "WAITING_FOR_REVIEW"
    return {"id": decision.id, "decision": decision.decision, "actor_id": decision.actor_id, "job_state": job_state, "derived_dataset": derived_dataset}


@app.get("/api/dashboard")
def dashboard() -> dict:
    return {"datasets": [public_dataset(dataset) for dataset in DATASETS.values()], "jobs": [{"job_id": job.job_id, "state": job.state.value, "current_step": job.current_step} for job in JOBS.values()]}


def process_import_content(workspace_id: str, project_id: Optional[str], filename: str, content: bytes, import_record=None) -> dict:
    suffix = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if suffix == "xlsm":
        raise TruvenError(ErrorCode.MACRO_FILE_UNSUPPORTED, "Makro içeren Excel dosyaları MVP kapsamında desteklenmez.")
    import_record = import_record or create_import_record(filename, content, workspace_id, SETTINGS)
    if import_record.storage_ref:
        OBJECT_STORAGE.put(import_record.storage_ref, content)
    datasets = parse_structured_sources(filename, content, workspace_id)
    results = []
    for index, dataset in enumerate(datasets):
        dataset.project_id = project_id
        assess_quality(dataset)
        DATASETS[dataset.id] = dataset
        if PERSISTENT_IMPORT_WORKFLOW:
            derived_storage_ref = import_record.storage_ref if suffix in {"pdf", "png", "jpg", "jpeg"} else "derived/{0}/{1}/{2}.csv".format(workspace_id, import_record.id, index)
            if suffix not in {"pdf", "png", "jpg", "jpeg"}:
                OBJECT_STORAGE.put(derived_storage_ref, serialize_csv(dataset.columns, dataset.rows))
            job, persistent_dataset = PERSISTENT_IMPORT_WORKFLOW.record_and_dispatch(
                workspace_id, dataset.name, derived_storage_ref, len(dataset.rows), f"{import_record.id}:{index}", import_record, project_id
            )
            DATASETS.pop(dataset.id)
            dataset.id = persistent_dataset.id
            DATASETS[dataset.id] = dataset
            job_id, job_state, dataset_version_id = job.id, job.state, job.dataset_version_ids[0]
        else:
            job = Job.create(workspace_id, [dataset.id])
            job.transition_to(JobState.RUNNING)
            job.current_step = "quality_review"
            job.transition_to(JobState.WAITING_FOR_REVIEW if any(issue["action"] == "review" for issue in dataset.quality_issues) else JobState.COMPLETED)
            JOBS[job.job_id] = job
            job_id, job_state, dataset_version_id = job.job_id, job.state.value, dataset.id
        results.append({"dataset": public_dataset(dataset), "dataset_version_id": dataset_version_id, "job": {"job_id": job_id, "state": job_state}})
    first = results[0]
    return {
        **first,
        "datasets": [item["dataset"] for item in results],
        "submissions": results,
        "import": {
            "id": import_record.id,
            "sha256": import_record.sha256,
            "byte_size": import_record.byte_size,
            "storage_ref": import_record.storage_ref,
        },
    }


@app.post("/api/imports")
async def create_import(workspace_id: str = LOCAL_WORKSPACE_ID, project_id: Optional[str] = None, file: UploadFile = File(...)) -> dict:
    if project_id:
        try:
            company_project_repository().get_project(workspace_id, project_id)
        except KeyError as exc:
            raise HTTPException(404, "Project not found") from exc
    filename = file.filename or "upload.csv"
    content = await file.read()
    return process_import_content(workspace_id, project_id, filename, content)


def import_job_result_ref(workspace_id: str, job_id: str) -> str:
    return "imports/{0}/{1}/result.json".format(workspace_id, job_id)


def save_import_job_result(workspace_id: str, job_id: str, payload: dict) -> None:
    OBJECT_STORAGE.put(import_job_result_ref(workspace_id, job_id), json.dumps(payload, separators=(",", ":")).encode("utf-8"))


def load_import_job_result(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        return json.loads(OBJECT_STORAGE.get(import_job_result_ref(workspace_id, job_id)))
    except Exception:
        return None


def import_job_checkpoint_ref(workspace_id: str, job_id: str) -> str:
    return "imports/{0}/{1}/processing-checkpoint.json".format(workspace_id, job_id)


def save_import_job_checkpoint(workspace_id: str, job_id: str, payload: dict) -> None:
    OBJECT_STORAGE.put(import_job_checkpoint_ref(workspace_id, job_id), json.dumps(payload, separators=(",", ":")).encode("utf-8"))


def load_import_job_checkpoint(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        payload = json.loads(OBJECT_STORAGE.get(import_job_checkpoint_ref(workspace_id, job_id)))
    except Exception:
        return None
    if not isinstance(payload, dict) or set(payload) != {"result"}:
        return None
    result = payload["result"]
    if not isinstance(result, dict) or not isinstance(result.get("submissions"), list):
        return None
    return payload


def compact_import_result(payload: dict) -> dict:
    return {
        "submissions": [
            {
                "state": item["job"]["state"],
                "dataset_id": item["dataset"]["id"],
                "dataset_version_id": item["dataset_version_id"],
                "dataset_name": item["dataset"]["name"],
                "row_count": len(item["dataset"].get("rows", [])),
            }
            for item in payload["submissions"]
        ]
    }


def execute_import_background(workspace_id: str, project_id: str, filename: str, content: bytes, import_record, workflows, job) -> None:
    workflows.update_step(job.id, "import-validating")
    workflows.update_step(job.id, "import-processing")
    checkpoint = load_import_job_checkpoint(workspace_id, job.id)
    if checkpoint is None:
        result = process_import_content(workspace_id, project_id, filename, content, import_record)
        checkpoint = {"result": compact_import_result(result)}
        save_import_job_checkpoint(workspace_id, job.id, checkpoint)
    save_import_job_result(workspace_id, job.id, checkpoint)
    workflows.update_step(job.id, "import-complete")


def run_import_background(workspace_id: str, project_id: str, filename: str, content: bytes, import_record, workflows, job) -> None:
    workflows.transition(job.id, "RUNNING")
    try:
        execute_import_background(workspace_id, project_id, filename, content, import_record, workflows, job)
        workflows.transition(job.id, "COMPLETED")
    except TruvenError as exc:
        workflows.fail(job.id, exc.code.value)
        try:
            save_import_job_result(workspace_id, job.id, {"error": exc.message})
        except Exception as persistence_error:
            LOGGER.warning(
                "import_result_persistence_failed",
                extra={
                    "workspace_id": workspace_id,
                    "job_id": job.id,
                    "error_type": type(persistence_error).__name__,
                },
            )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        try:
            save_import_job_result(workspace_id, job.id, {"error": str(exc) or "İçe aktarma tamamlanamadı."})
        except Exception as persistence_error:
            LOGGER.warning(
                "import_result_persistence_failed",
                extra={
                    "workspace_id": workspace_id,
                    "job_id": job.id,
                    "error_type": type(persistence_error).__name__,
                },
            )


def dispatch_import_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, filename: str, content: bytes, import_record, workflows, job) -> None:
    if PERSISTENT_IMPORT_WORKFLOW is None:
        background_tasks.add_task(run_import_background, workspace_id, project_id, filename, content, import_record, workflows, job)
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Import queue is unavailable") from exc


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/imports/jobs", status_code=202)
async def start_import_job(workspace_id: str, project_id: str, background_tasks: BackgroundTasks, file: UploadFile = File(...)) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    filename = file.filename or "upload.csv"
    content = await file.read()
    import_record = create_import_record(filename, content, workspace_id, SETTINGS)
    OBJECT_STORAGE.put(import_record.storage_ref, content)
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    if PERSISTENT_COMPANY_PROJECTS:
        job = workflows.create_job(workspace_id, [], "import:{0}:{1}".format(import_record.id, uuid4().hex), current_step="import-uploaded")
    else:
        job = workflows.create_job(workspace_id, [], current_step="import-uploaded")
    link_background_job_to_project(job.id, project_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="project-import",
            payload=import_record.__dict__,
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Import input could not be stored") from exc
    dispatch_import_job(background_tasks, workspace_id, project_id, filename, content, import_record, workflows, job)
    return workflow_job_payload(job, project_id)


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/imports/jobs/{job_id}")
def get_import_job(workspace_id: str, project_id: str, job_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, "Import job not found in selected project")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        job = workflows.get(job_id)
    except KeyError as exc:
        raise HTTPException(404, "Import job not found in selected project") from exc
    if project_import_job_input(job, project_id) is None:
        raise HTTPException(404, "Import job not found in selected project")
    stored = load_import_job_result(workspace_id, job_id) or {}
    return {**workflow_job_payload(job, project_id), "result": stored.get("result"), "error": stored.get("error")}


@app.get("/api/dataset-versions/{dataset_version_id}/quality")
def get_persisted_quality(dataset_version_id: str) -> dict:
    if PERSISTENT_IMPORT_REPOSITORY is None:
        raise HTTPException(503, "Persistent quality records are unavailable in this runtime")
    try:
        return QualityQueryService(PERSISTENT_IMPORT_REPOSITORY).get(dataset_version_id)
    except KeyError as exc:
        raise HTTPException(404, "Dataset version profile not found") from exc


@app.get("/api/datasets/{dataset_id}")
def get_dataset(dataset_id: str) -> dict:
    if dataset_id not in DATASETS:
        raise HTTPException(404, "Dataset not found")
    return public_dataset(DATASETS[dataset_id])


@app.post("/api/datasets/{dataset_id}/clean")
def clean(dataset_id: str) -> dict:
    dataset = DATASETS.get(dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    return public_dataset(clean_dataset(dataset))


@app.post("/api/connections")
def create_connection(request: ConnectionRequest) -> dict:
    try:
        left = DATASETS[request.left_dataset_id]
        right = DATASETS[request.right_dataset_id]
        if request.project_id and (left.project_id != request.project_id or right.project_id != request.project_id):
            raise HTTPException(404, "Dataset not found in selected project")
        return discover_connection(
            {column: [row.get(column) for row in left.rows] for column in left.columns},
            {column: [row.get(column) for row in right.rows] for column in right.columns},
        )
    except KeyError:
        raise HTTPException(404, "Dataset not found")


def connection_payload(candidate) -> dict:
    return {
        "id": candidate.id,
        "left_dataset_id": candidate.left_dataset_id,
        "right_dataset_id": candidate.right_dataset_id,
        "result": candidate.result,
        "created_at": candidate.created_at,
    }


def create_connection_review(workspace_id: str, project_id: str, candidate, dataset_ids: list[str]) -> str:
    if PERSISTENT_REVIEW_SERVICE and PERSISTENT_COMPANY_PROJECTS:
        workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine)
        job = workflows.create_job(workspace_id, dataset_ids, f"{candidate.id}:connection", current_step="connection-review")
        reviews = PERSISTENT_REVIEW_SERVICE
    else:
        job = REVIEW_WORKFLOWS.create_job(workspace_id, dataset_ids, current_step="connection-review")
        workflows = REVIEW_WORKFLOWS
        reviews = REVIEWS
    workflows.transition(job.id, "RUNNING")
    workflows.save_checkpoint(job.id, f"checkpoint://connection/{candidate.id}")
    workflows.transition(job.id, "WAITING_FOR_REVIEW")
    return reviews.create(workspace_id, job.id, f"{candidate.id}:connection", project_id).id


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/connections", status_code=201)
def create_project_connection(workspace_id: str, project_id: str, request: ConnectionRequest) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
        left = load_project_dataset(workspace_id, project_id, request.left_dataset_id)
        right = load_project_dataset(workspace_id, project_id, request.right_dataset_id)
    except KeyError as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    if left.workspace_id != workspace_id or right.workspace_id != workspace_id or left.project_id != project_id or right.project_id != project_id:
        raise HTTPException(404, "Dataset not found in selected project")
    non_tabular = {("page", "text"), ("image", "text", "confidence")}
    if tuple(left.columns) in non_tabular or tuple(right.columns) in non_tabular:
        raise HTTPException(409, "Belge ve görsel kaynaklar tablo eşleştirmesine otomatik katılamaz; önce OCR/tablo doğrulaması ve inceleme gerekir")
    result = discover_connection(
        {column: [row.get(column) for row in left.rows] for column in left.columns},
        {column: [row.get(column) for row in right.rows] for column in right.columns},
    )
    candidate = connection_repository().create(workspace_id, project_id, left.id, right.id, result)
    payload = connection_payload(candidate)
    if result["status"] == "REVIEW_REQUIRED":
        payload["review_id"] = create_connection_review(workspace_id, project_id, candidate, [left.id, right.id])
    return payload


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/connections")
def list_project_connections(workspace_id: str, project_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    return {"items": [connection_payload(item) for item in connection_repository().list_for_project(workspace_id, project_id)]}


@app.get("/api/datasets/{dataset_id}/insight")
def get_insight(dataset_id: str, project_id: Optional[str] = None) -> dict:
    dataset = DATASETS.get(dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    if project_id and dataset.project_id != project_id:
        raise HTTPException(404, "Dataset not found in selected project")
    return build_insight(dataset)


def analysis_columns(dataset, filters: Optional[dict[str, str]] = None) -> dict:
    filters = filters or {}
    unknown_columns = set(filters) - set(dataset.columns)
    if unknown_columns:
        raise ValueError("Unknown filter columns: {0}".format(", ".join(sorted(unknown_columns))))
    rows = [row for row in dataset.rows if all(str(row.get(column)) == value for column, value in filters.items())]
    return analysis_columns_from_rows(dataset.columns, rows)


def analysis_columns_from_rows(column_names: list[str], rows: list[dict]) -> dict:
    columns = {}
    for column in column_names:
        values = [row.get(column) for row in rows]
        try:
            columns[column] = [float(value) for value in values]
        except (TypeError, ValueError):
            columns[column] = values
    return columns


def analysis_join_context(workspace_id: str, project_id: str, dataset_id: str, connection_id: Optional[str]) -> Optional[dict]:
    if not connection_id:
        return None
    candidate = next(
        (item for item in connection_repository().list_for_project(workspace_id, project_id) if item.id == connection_id),
        None,
    )
    if candidate is None or dataset_id not in (candidate.left_dataset_id, candidate.right_dataset_id):
        raise HTTPException(404, "Connection not found for selected project dataset")
    if candidate.result.get("status") != "AUTO_APPROVED" and candidate.result.get("review_state") != "APPROVED":
        raise HTTPException(422, "Connection must be approved before analysis")
    return {
        "connection_id": candidate.id,
        "left_dataset_id": candidate.left_dataset_id,
        "right_dataset_id": candidate.right_dataset_id,
        "left_key": candidate.result["key"],
        "right_key": candidate.result["right_key"],
    }


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/analysis", status_code=201)
def run_project_analysis(workspace_id: str, project_id: str, dataset_id: str, request: AnalysisRequest = AnalysisRequest()) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
        dataset = load_project_dataset(workspace_id, project_id, dataset_id)
    except KeyError as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    if dataset.workspace_id != workspace_id or dataset.project_id != project_id:
        raise HTTPException(404, "Dataset not found in selected project")
    try:
        columns = analysis_columns(dataset, request.filters)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    audit_context = {"filters": request.filters}
    join_context = analysis_join_context(workspace_id, project_id, dataset_id, request.connection_id)
    if join_context:
        audit_context["join"] = join_context
    related_dataset = None
    if join_context:
        related_dataset_id = join_context["right_dataset_id"] if dataset_id == join_context["left_dataset_id"] else join_context["left_dataset_id"]
        related_dataset = load_project_dataset(workspace_id, project_id, related_dataset_id)
    query_rows, query_audit = run_analysis_query(dataset, related_dataset, request.filters, join_context)
    columns = analysis_columns_from_rows(list(query_rows[0]) if query_rows else dataset.columns, query_rows)
    audit_context["query"] = query_audit
    if PERSISTENT_COMPANY_PROJECTS:
        workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine)
        job = workflows.create_job(workspace_id, [dataset_id], f"analysis:{dataset_id}:{uuid4().hex}", current_step="analysis-query")
        repository = PostgresToolRunRepository(PERSISTENT_COMPANY_PROJECTS.engine)
        PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).link(job.id, project_id)
    else:
        job = REVIEW_WORKFLOWS.create_job(workspace_id, [dataset_id], current_step="analysis-query")
        workflows = REVIEW_WORKFLOWS
        repository = ANALYSIS_TOOL_RUNS
    workflows.transition(job.id, "RUNNING")
    workflows.update_step(job.id, "analysis-tools")
    records = execute_and_record(columns, workspace_id, job.id, OBJECT_STORAGE, repository, audit_context)
    workflows.update_step(job.id, "analysis-evidence")
    workflows.transition(job.id, "COMPLETED")
    workflows.update_step(job.id, "analysis-complete")
    job_id = job.id
    if not PERSISTENT_COMPANY_PROJECTS:
        ANALYSIS_PROJECTS[job_id] = project_id
    return {"job_id": job_id, "state": "COMPLETED", "tool_runs": [{"id": item.id, "tool_name": item.tool_name, "tool_version": item.tool_version, "arguments": item.arguments, "result_ref": item.result_ref} for item in records]}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/analysis/agentic", status_code=201)
def run_project_agentic_analysis(workspace_id: str, project_id: str, dataset_id: str, request: AnalysisRequest = AnalysisRequest()) -> dict:
    """Plan with AI, calculate with registered tools, then persist verified evidence."""
    try:
        project = company_project_repository().get_project(workspace_id, project_id)
        dataset = load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    if dataset.workspace_id != workspace_id or dataset.project_id != project_id:
        raise HTTPException(404, "Dataset not found in selected project")
    return execute_project_agentic_analysis(workspace_id, project_id, project, dataset, request)


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/analysis/agentic/jobs", status_code=202)
def start_project_agentic_analysis_job(workspace_id: str, project_id: str, dataset_id: str, background_tasks: BackgroundTasks, request: AnalysisRequest = AnalysisRequest()) -> dict:
    """Queue an agentic analysis job and return immediately for UI polling."""
    try:
        project = company_project_repository().get_project(workspace_id, project_id)
        dataset = load_project_dataset(workspace_id, project_id, dataset_id)
    except (KeyError, StopIteration) as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    if dataset.workspace_id != workspace_id or dataset.project_id != project_id:
        raise HTTPException(404, "Dataset not found in selected project")
    try:
        normalized_input = normalized_agentic_analysis_payload(workspace_id, project_id, dataset, request)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    normalized_request = AnalysisRequest(
        filters=normalized_input["filters"],
        filter_plan=normalized_input["filter_plan"],
        connection_id=normalized_input["connection_id"],
    )
    workflows, repository, job = create_project_agentic_analysis_job(workspace_id, project_id, dataset_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="single-agentic-analysis",
            payload=normalized_input,
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Analysis input could not be stored") from exc
    dispatch_project_agentic_analysis_job(
        background_tasks, workspace_id, project_id, project, dataset, normalized_request, workflows, repository, job
    )
    return workflow_job_payload(job, project_id)


def create_project_agentic_analysis_job(workspace_id: str, project_id: str, dataset_id: str, parent_job_id: Optional[str] = None, job_group_id: Optional[str] = None):
    if PERSISTENT_COMPANY_PROJECTS:
        workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine)
        job = workflows.create_job(workspace_id, [dataset_id], "agentic-analysis:{0}:{1}".format(dataset_id, uuid4().hex), current_step="analysis-planning", parent_job_id=parent_job_id, job_group_id=job_group_id)
        repository = PostgresToolRunRepository(PERSISTENT_COMPANY_PROJECTS.engine)
        PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).link(job.id, project_id)
    else:
        job = REVIEW_WORKFLOWS.create_job(workspace_id, [dataset_id], current_step="analysis-planning", parent_job_id=parent_job_id, job_group_id=job_group_id)
        workflows, repository = REVIEW_WORKFLOWS, ANALYSIS_TOOL_RUNS
        ANALYSIS_PROJECTS[job.id] = project_id
    return workflows, repository, job


def execute_project_agentic_analysis(workspace_id: str, project_id: str, project, dataset: Dataset, request: AnalysisRequest, parent_job_id: Optional[str] = None, job_group_id: Optional[str] = None) -> dict:
    """Run one source through the agentic pipeline without widening its scope."""
    workflows, repository, job = create_project_agentic_analysis_job(workspace_id, project_id, dataset.id, parent_job_id=parent_job_id, job_group_id=job_group_id)
    return execute_project_agentic_analysis_job(workspace_id, project_id, project, dataset, request, workflows, repository, job)


def run_project_agentic_analysis_background(workspace_id: str, project_id: str, project, dataset: Dataset, request: AnalysisRequest, workflows, repository, job) -> None:
    try:
        execute_project_agentic_analysis_job(workspace_id, project_id, project, dataset, request, workflows, repository, job)
    except HTTPException:
        return


def dispatch_project_agentic_analysis_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, project, dataset: Dataset, request: AnalysisRequest, workflows, repository, job) -> None:
    if PERSISTENT_IMPORT_WORKFLOW is None:
        background_tasks.add_task(run_project_agentic_analysis_background, workspace_id, project_id, project, dataset, request, workflows, repository, job)
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Analysis queue is unavailable") from exc


def agentic_skipped_intents_ref(workspace_id: str, job_id: str) -> str:
    return "analysis/{0}/{1}/skipped-intents.json".format(workspace_id, job_id)


def save_agentic_skipped_intents(workspace_id: str, job_id: str, skipped: list[dict]) -> None:
    OBJECT_STORAGE.put(agentic_skipped_intents_ref(workspace_id, job_id), json.dumps(skipped, separators=(",", ":")).encode("utf-8"))


def load_agentic_skipped_intents(workspace_id: str, job_id: str) -> list[dict]:
    try:
        return json.loads(OBJECT_STORAGE.get(agentic_skipped_intents_ref(workspace_id, job_id)))
    except Exception:
        return []


def project_agentic_result_ref(workspace_id: str, job_id: str) -> str:
    return "analysis/{0}/{1}/project-result.json".format(workspace_id, job_id)


def save_project_agentic_result(workspace_id: str, job_id: str, result: dict) -> None:
    OBJECT_STORAGE.put(project_agentic_result_ref(workspace_id, job_id), json.dumps(result, separators=(",", ":")).encode("utf-8"))


def load_project_agentic_result(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        return json.loads(OBJECT_STORAGE.get(project_agentic_result_ref(workspace_id, job_id)))
    except Exception:
        return None


def execute_project_agentic_analysis_job(workspace_id: str, project_id: str, project, dataset: Dataset, request: AnalysisRequest, workflows, repository, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        result = perform_project_agentic_analysis_job(
            workspace_id, project_id, project, dataset, request, workflows, repository, job
        )
    except HTTPException:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise
    except ValueError as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(422, str(exc)) from exc
    except TruvenError as exc:
        workflows.fail(job.id, exc.code.value)
        raise HTTPException(exc.status_code, exc.message) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Analysis could not be completed") from exc
    workflows.transition(job.id, "COMPLETED")
    return result


def perform_project_agentic_analysis_job(workspace_id: str, project_id: str, project, dataset: Dataset, request: AnalysisRequest, workflows, repository, job) -> dict:
    dataset_id = dataset.id
    workflows.update_step(job.id, "analysis-query")
    try:
        if request.filter_plan:
            if request.filters:
                raise ValueError("Tek analizde yalnız bir filtre biçimi kullanılabilir.")
            query_rows = apply_filter_plan(dataset, request.filter_plan)
            query_audit = {"query_version": "filter-plan.v1", "row_count": len(query_rows), "filters": request.filter_plan, "join": None}
        else:
            join_context = analysis_join_context(workspace_id, project_id, dataset_id, request.connection_id)
            related_dataset = None
            if join_context:
                related_dataset_id = join_context["right_dataset_id"] if dataset_id == join_context["left_dataset_id"] else join_context["left_dataset_id"]
                related_dataset = load_project_dataset(workspace_id, project_id, related_dataset_id)
            query_rows, query_audit = run_analysis_query(dataset, related_dataset, request.filters, join_context)
        columns = analysis_columns_from_rows(list(query_rows[0]) if query_rows else dataset.columns, query_rows)
        workflows.update_step(job.id, "analysis-planning")
        plan = analysis_planning_service().plan(dataset, project.objective or "")
        allowed_fields = {field["name"] for field in plan["profile"]["fields"] if not field["pii_risk"]}
        workflows.update_step(job.id, "analysis-tools")
        records, skipped = execute_agentic_and_record(
            plan, columns, len(query_rows), allowed_fields, workspace_id, job.id, OBJECT_STORAGE, repository,
            {"dataset_id": dataset_id, "filters": request.filters, "filter_plan": request.filter_plan, "query": query_audit, "safe_profile": plan["profile"], "source_scope": agentic_source_scope(workspace_id, project_id, dataset_id)},
        )
        workflows.update_step(job.id, "analysis-evidence")
        save_agentic_skipped_intents(workspace_id, job.id, skipped)
    except HTTPException as exc:
        raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc.detail), exc.status_code) from exc
    workflows.update_step(job.id, "analysis-complete")
    return {
        "job_id": job.id,
        "state": "COMPLETED",
        "plan_state": plan["state"],
        "tool_runs": [{"id": item.id, "tool_name": item.tool_name, "tool_version": item.tool_version, "arguments": item.arguments, "result_ref": item.result_ref} for item in records],
        "skipped_intents": skipped,
    }


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/analysis/agentic", status_code=201)
def run_all_project_agentic_analysis(workspace_id: str, project_id: str, request: Optional[ProjectAnalysisRequest] = None) -> dict:
    """Analyze every eligible project source separately and report each outcome.

    A project-wide action is orchestration, not a hidden merge: each source
    receives its own job/evidence package and sources needing review remain
    explicitly excluded until the user validates them.
    """
    try:
        project = company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    dataset_ids = project_analysis_dataset_ids(workspace_id, project_id, request.dataset_ids if request else None)
    return execute_all_project_agentic_analysis(workspace_id, project_id, project, dataset_ids=dataset_ids)


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/analysis/agentic/jobs", status_code=202)
def start_all_project_agentic_analysis_job(workspace_id: str, project_id: str, background_tasks: BackgroundTasks, request: Optional[ProjectAnalysisRequest] = None) -> dict:
    """Queue project-wide analysis orchestration and return immediately."""
    try:
        project = company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    dataset_ids = project_analysis_dataset_ids(workspace_id, project_id, request.dataset_ids if request else None)
    if PERSISTENT_COMPANY_PROJECTS:
        workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine)
        job = workflows.create_job(workspace_id, dataset_ids, "project-agentic-analysis:{0}:{1}".format(project_id, uuid4().hex), current_step="project-analysis-planning")
        PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).link(job.id, project_id)
    else:
        workflows = REVIEW_WORKFLOWS
        job = workflows.create_job(workspace_id, dataset_ids, current_step="project-analysis-planning")
        ANALYSIS_PROJECTS[job.id] = project_id
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="project-agentic-analysis",
            payload={"dataset_ids": dataset_ids},
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Project analysis input could not be stored") from exc
    dispatch_all_project_agentic_analysis_job(background_tasks, workspace_id, project_id, project, workflows, job)
    return workflow_job_payload(job, project_id)


def run_all_project_agentic_analysis_background(workspace_id: str, project_id: str, project, workflows, job) -> None:
    try:
        execute_all_project_agentic_analysis_job(workspace_id, project_id, project, workflows, job)
    except HTTPException:
        return


def dispatch_all_project_agentic_analysis_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, project, workflows, job) -> None:
    if PERSISTENT_IMPORT_WORKFLOW is None:
        background_tasks.add_task(run_all_project_agentic_analysis_background, workspace_id, project_id, project, workflows, job)
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Project analysis queue is unavailable") from exc


def project_agentic_checkpoint_ref(workspace_id: str, job_id: str) -> str:
    return "analysis/{0}/{1}/project-checkpoint.json".format(workspace_id, job_id)


def save_project_agentic_checkpoint(workspace_id: str, job_id: str, result: dict) -> None:
    OBJECT_STORAGE.put(project_agentic_checkpoint_ref(workspace_id, job_id), json.dumps(result, separators=(",", ":")).encode("utf-8"))


def load_project_agentic_checkpoint(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        result = json.loads(OBJECT_STORAGE.get(project_agentic_checkpoint_ref(workspace_id, job_id)))
    except Exception:
        return None
    if not isinstance(result, dict) or result.get("state") not in {"COMPLETED", "NO_ELIGIBLE_SOURCES"}:
        return None
    if not isinstance(result.get("items"), list) or not isinstance(result.get("excluded"), list):
        return None
    return result


def execute_all_project_agentic_analysis_job(workspace_id: str, project_id: str, project, workflows, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        result = perform_all_project_agentic_analysis_job(workspace_id, project_id, project, workflows, job)
    except HTTPException:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise
    except ValueError as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(422, str(exc)) from exc
    except TruvenError as exc:
        workflows.fail(job.id, exc.code.value)
        raise HTTPException(exc.status_code, exc.message) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Project analysis could not be completed") from exc
    workflows.transition(job.id, "COMPLETED")
    return result


def perform_all_project_agentic_analysis_job(workspace_id: str, project_id: str, project, workflows, job) -> dict:
    workflows.update_step(job.id, "project-analysis-sources")
    try:
        result = load_project_agentic_checkpoint(workspace_id, job.id)
        if result is None:
            result = execute_all_project_agentic_analysis(
                workspace_id,
                project_id,
                project,
                parent_job_id=job.id,
                job_group_id=job.job_group_id or job.id,
                dataset_ids=list(job.dataset_version_ids),
            )
            save_project_agentic_checkpoint(workspace_id, job.id, result)
        workflows.update_step(job.id, "project-analysis-evidence")
        save_project_agentic_result(workspace_id, job.id, result)
    except HTTPException as exc:
        raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc.detail), exc.status_code) from exc
    workflows.update_step(job.id, "project-analysis-complete")
    return result


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/analysis/agentic/jobs/history")
def list_all_project_agentic_analysis_history(workspace_id: str, project_id: str) -> dict:
    """Return a bounded, newest-first history of completed project analyses."""
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    items = []
    for job in completed_project_agentic_analysis_jobs(workspace_id, project_id):
        items.append({
            **workflow_job_payload(job, project_id),
            "result": load_project_agentic_result(workspace_id, job.id),
        })
    return {"items": items}


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/analysis/agentic/jobs/latest")
def get_latest_all_project_agentic_analysis_job(workspace_id: str, project_id: str) -> dict:
    """Return the newest durable project analysis so a refreshed UI can reopen it."""
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    job = latest_completed_project_agentic_analysis_job(workspace_id, project_id)
    if job is None:
        return {"item": None}
    result = load_project_agentic_result(workspace_id, job.id)
    if result is None:
        raise HTTPException(503, "Latest project analysis result is unavailable")
    return {"item": {**workflow_job_payload(job, project_id), "result": result}}


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/analysis/agentic/jobs/{job_id}")
def get_all_project_agentic_analysis_job(workspace_id: str, project_id: str, job_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, "Analysis job not found in selected project")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        job = workflows.get(job_id)
    except KeyError as exc:
        raise HTTPException(404, "Analysis job not found in selected project") from exc
    if not project_agentic_analysis_job_input(job, project_id):
        raise HTTPException(404, "Project analysis job input is unavailable")
    result = load_project_agentic_result(workspace_id, job_id) or {"state": "NO_ELIGIBLE_SOURCES", "items": [], "excluded": []}
    return {**workflow_job_payload(job, project_id), "result": result}


def execute_all_project_agentic_analysis(workspace_id: str, project_id: str, project, parent_job_id: Optional[str] = None, job_group_id: Optional[str] = None, dataset_ids: Optional[list[str]] = None) -> dict:
    records = project_dataset_records(workspace_id, project_id)
    completed, excluded = [], []
    if dataset_ids is not None:
        by_id = {record.id: record for record in records}
        missing_ids = [dataset_id for dataset_id in dataset_ids if dataset_id not in by_id]
        records = [by_id[dataset_id] for dataset_id in dataset_ids if dataset_id in by_id]
        excluded.extend({"dataset_id": dataset_id, "name": dataset_id, "reason": "Kaynak artık seçili projede bulunamadığı için analize alınamadı."} for dataset_id in missing_ids)
    for record in records:
        try:
            dataset = load_project_dataset(workspace_id, project_id, record.id)
        except (KeyError, StopIteration):
            excluded.append({"dataset_id": record.id, "name": record.name, "reason": "Kaynak okunamadığı için analize alınamadı."})
            continue
        inventory = source_inventory_item(dataset)
        if inventory["analysis_participation"] != "ELIGIBLE":
            excluded.append({"dataset_id": dataset.id, "name": dataset.name, "reason": inventory["participation_reason"]})
            continue
        try:
            result = execute_project_agentic_analysis(workspace_id, project_id, project, dataset, AnalysisRequest(), parent_job_id=parent_job_id, job_group_id=job_group_id)
            insight_id = None
            try:
                _, draft = agentic_insight_draft_for_job(workspace_id, project_id, result["job_id"])
                trace = draft["evidence"]["trace"]
                trace["auto_generated_by"] = "all-source-analysis.v1"
                existing = next((item for item in project_insight_repository().list_for_project(workspace_id, project_id) if item.dataset_id == dataset.id and item.result.get("evidence", {}).get("trace", {}).get("auto_generated_by") == "all-source-analysis.v1"), None)
                insight_id = existing.id if existing else project_insight_repository().publish(workspace_id, project_id, dataset.id, draft).id
            except HTTPException:
                # A source can finish technical checks without having enough
                # evidence for a standalone insight. Its completed status is
                # still useful and should not make the project run fail.
                pass
            completed.append({"dataset_id": dataset.id, "name": dataset.name, "state": result["state"], "job_id": result["job_id"], "insight_id": insight_id, "tool_run_count": len(result["tool_runs"]), "skipped_intents": result["skipped_intents"]})
        except HTTPException as exc:
            excluded.append({"dataset_id": dataset.id, "name": dataset.name, "reason": str(exc.detail)})
    return {"state": "COMPLETED" if completed else "NO_ELIGIBLE_SOURCES", "items": completed, "excluded": excluded}


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/analysis/{job_id}")
def get_project_analysis(workspace_id: str, project_id: str, job_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, "Analysis job not found in selected project")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        job = workflows.get(job_id)
    except KeyError as exc:
        raise HTTPException(404, "Analysis job not found in selected project") from exc
    if stored_job_input_exists(workspace_id, job_id) and single_agentic_analysis_job_input(job, project_id) is None:
        raise HTTPException(404, "Analysis job input is unavailable")
    repository = PostgresToolRunRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_TOOL_RUNS
    items = repository.list_for_job(workspace_id, job_id)
    return {
        **workflow_job_payload(job, project_id),
        "items": [{"id": item.id, "tool_name": item.tool_name, "tool_version": item.tool_version, "arguments": item.arguments, "result_ref": item.result_ref, "result": json.loads(OBJECT_STORAGE.get(item.result_ref))} for item in items],
        "skipped_intents": load_agentic_skipped_intents(workspace_id, job_id),
    }


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/analysis/{job_id}/forecast")
def get_project_forecast(workspace_id: str, project_id: str, job_id: str) -> dict:
    """Return one selected project's bounded forecast, or clear guidance when unsuitable."""
    _, runs = agentic_runs_for_job(workspace_id, project_id, job_id)
    eligibility = next((item["result"] for item in runs if item["tool_name"] == "forecast.eligibility.v1"), None)
    forecast = next((item["result"] for item in runs if item["tool_name"] == "forecast.selection.v1"), None) or next((item["result"] for item in runs if item["tool_name"] == "forecast.moving_average.v1"), None)
    if not eligibility:
        profile = next((item.get("arguments", {}).get("safe_profile") for item in runs if item.get("arguments", {}).get("safe_profile")), None)
        guidance = forecast_guidance(profile) if isinstance(profile, dict) else {"missing": ["DATE", "METRIC"], "next_steps": ["Düzenli tarih ve sayısal ölçüm alanı ekleyin."], "message": "Bu analizde tahmin için tarih ve sayısal ölçüm alanı bulunmadı."}
        return {"state": "NOT_AVAILABLE", "message": guidance.get("message", "Bu analizde tahmin için tarih ve sayısal ölçüm alanı bulunmadı."), "guidance": guidance}
    if not eligibility.get("eligible"):
        return {"state": "NOT_READY", "message": eligibility.get("reason", "Bu veri henüz tahmine uygun değil."), "eligibility": eligibility}
    return {"state": "READY", "message": "Tahmin, yalnız bu projenin geçmiş dönemlerine göre hesaplandı.", "eligibility": eligibility, "forecast": forecast}


def agentic_runs_for_job(workspace_id: str, project_id: str, job_id: str) -> tuple[str, list[dict]]:
    """Load only one selected project's stored, verified analysis evidence."""
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, "Analysis job not found in selected project")
    repository = PostgresToolRunRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_TOOL_RUNS
    items = repository.list_for_job(workspace_id, job_id)
    if not items:
        raise HTTPException(404, "Analysis job not found in selected project")
    runs = [{"tool_name": item.tool_name, "arguments": item.arguments, "result": json.loads(OBJECT_STORAGE.get(item.result_ref))} for item in items]
    dataset_id = next((item.arguments.get("dataset_id") for item in items if item.arguments.get("dataset_id")), None)
    if not dataset_id:
        raise HTTPException(422, "Analiz kaynağı doğrulanamadı")
    return dataset_id, runs


def agentic_insight_draft_for_job(workspace_id: str, project_id: str, job_id: str) -> tuple[str, dict]:
    """Build an insight draft from only one project's verified tool evidence."""
    dataset_id, runs = agentic_runs_for_job(workspace_id, project_id, job_id)
    try:
        return dataset_id, build_agentic_insight_draft(dataset_id, job_id, runs)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def forecast_insight_draft_for_job(workspace_id: str, project_id: str, job_id: str) -> tuple[str, dict]:
    """Build a distinct forecast insight from verified selected-project evidence only."""
    dataset_id, runs = agentic_runs_for_job(workspace_id, project_id, job_id)
    try:
        return dataset_id, build_forecast_insight_draft(dataset_id, job_id, runs)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/analysis/{job_id}/insight-draft")
def create_agentic_insight_draft(workspace_id: str, project_id: str, job_id: str) -> dict:
    """Return a non-persistent insight draft from only verified tool evidence."""
    _, draft = agentic_insight_draft_for_job(workspace_id, project_id, job_id)
    return draft


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/analysis/{job_id}/forecast-insight-draft")
def create_forecast_insight_draft(workspace_id: str, project_id: str, job_id: str) -> dict:
    """Return the separate, non-persistent forecast insight draft for this project only."""
    _, draft = forecast_insight_draft_for_job(workspace_id, project_id, job_id)
    return draft


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/analysis/{job_id}/suggested-questions")
def create_agentic_suggested_questions(workspace_id: str, project_id: str, job_id: str) -> dict:
    return build_agentic_suggested_questions(workspace_id, project_id, job_id)


def build_agentic_suggested_questions(workspace_id: str, project_id: str, analysis_job_id: str) -> dict:
    """Build safe follow-up questions from one verified project analysis."""
    _, draft = agentic_insight_draft_for_job(workspace_id, project_id, analysis_job_id)
    return suggest_questions(draft, suggested_question_service())


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/analysis/{analysis_job_id}/suggested-questions/jobs", status_code=202)
def start_agentic_suggested_questions_job(workspace_id: str, project_id: str, analysis_job_id: str, background_tasks: BackgroundTasks) -> dict:
    """Queue follow-up question generation for one verified project analysis."""
    agentic_runs_for_job(workspace_id, project_id, analysis_job_id)
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    if PERSISTENT_COMPANY_PROJECTS:
        job = workflows.create_job(workspace_id, [analysis_job_id], "suggested-questions:{0}:{1}".format(analysis_job_id, uuid4().hex), current_step="suggested-questions-planning")
    else:
        job = workflows.create_job(workspace_id, [analysis_job_id], current_step="suggested-questions-planning")
    link_background_job_to_project(job.id, project_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="suggested-questions",
            payload={"analysis_job_id": analysis_job_id},
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Suggested questions input could not be stored") from exc
    dispatch_agentic_suggested_questions_job(background_tasks, workspace_id, project_id, analysis_job_id, workflows, job)
    return workflow_job_payload(job, project_id)


def suggested_questions_result_ref(workspace_id: str, job_id: str) -> str:
    return "analysis/{0}/{1}/suggested-questions-result.json".format(workspace_id, job_id)


def save_suggested_questions_result(workspace_id: str, job_id: str, result: dict) -> None:
    OBJECT_STORAGE.put(suggested_questions_result_ref(workspace_id, job_id), json.dumps(result, separators=(",", ":")).encode("utf-8"))


def load_suggested_questions_result(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        return json.loads(OBJECT_STORAGE.get(suggested_questions_result_ref(workspace_id, job_id)))
    except Exception:
        return None


def run_agentic_suggested_questions_background(workspace_id: str, project_id: str, analysis_job_id: str, workflows, job) -> None:
    try:
        execute_agentic_suggested_questions_job(workspace_id, project_id, analysis_job_id, workflows, job)
    except HTTPException:
        return


def dispatch_agentic_suggested_questions_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, analysis_job_id: str, workflows, job) -> None:
    if PERSISTENT_IMPORT_WORKFLOW is None:
        background_tasks.add_task(run_agentic_suggested_questions_background, workspace_id, project_id, analysis_job_id, workflows, job)
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Suggested questions queue is unavailable") from exc


def execute_agentic_suggested_questions_job(workspace_id: str, project_id: str, analysis_job_id: str, workflows, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        result = perform_agentic_suggested_questions_job(workspace_id, project_id, analysis_job_id, workflows, job)
    except HTTPException:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise
    except TruvenError as exc:
        workflows.fail(job.id, exc.code.value)
        raise HTTPException(exc.status_code, exc.message) from exc
    except ValueError as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Suggested questions result could not be stored") from exc
    workflows.transition(job.id, "COMPLETED")
    return result


def perform_agentic_suggested_questions_job(workspace_id: str, project_id: str, analysis_job_id: str, workflows, job) -> dict:
    workflows.update_step(job.id, "suggested-questions-planning")
    try:
        result = build_agentic_suggested_questions(workspace_id, project_id, analysis_job_id)
    except HTTPException as exc:
        raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc.detail), exc.status_code) from exc
    workflows.update_step(job.id, "suggested-questions-generating")
    save_suggested_questions_result(workspace_id, job.id, result)
    workflows.update_step(job.id, "suggested-questions-complete")
    return result


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/analysis/{analysis_job_id}/suggested-questions/jobs/{job_id}")
def get_agentic_suggested_questions_job(workspace_id: str, project_id: str, analysis_job_id: str, job_id: str) -> dict:
    agentic_runs_for_job(workspace_id, project_id, analysis_job_id)
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, "Suggested questions job not found in selected project")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        job = workflows.get(job_id)
    except KeyError as exc:
        raise HTTPException(404, "Suggested questions job not found in selected project") from exc
    if suggested_questions_job_input(job, project_id) != analysis_job_id:
        raise HTTPException(404, "Suggested questions job not found in selected project")
    return {**workflow_job_payload(job, project_id), "result": load_suggested_questions_result(workspace_id, job_id)}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/analysis/{job_id}/chart-plan")
def create_agentic_chart_plan(workspace_id: str, project_id: str, job_id: str) -> dict:
    """Return a chart/table presentation plan from only verified selected-project evidence."""
    _, runs = agentic_runs_for_job(workspace_id, project_id, job_id)
    try:
        return build_chart_plan(job_id, runs)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/analysis/{job_id}/chart-request")
def create_agentic_chart_request(workspace_id: str, project_id: str, job_id: str, request: ChartViewRequest) -> dict:
    """Interpret a visual request, then return only the existing selected-project chart plan."""
    return build_agentic_chart_request(workspace_id, project_id, job_id, request.request)


def build_agentic_chart_request(workspace_id: str, project_id: str, analysis_job_id: str, request_text: str) -> dict:
    dataset_id, runs = agentic_runs_for_job(workspace_id, project_id, analysis_job_id)
    try:
        return request_chart_view(
            request_text,
            build_chart_plan(analysis_job_id, runs),
            chart_request_service(),
            load_project_dataset(workspace_id, project_id, dataset_id),
            analysis_job_id,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/analysis/{analysis_job_id}/chart-request/jobs", status_code=202)
def start_agentic_chart_request_job(workspace_id: str, project_id: str, analysis_job_id: str, request: ChartViewRequest, background_tasks: BackgroundTasks) -> dict:
    """Queue chart request interpretation for one verified selected-project analysis."""
    try:
        request_text = normalized_chart_request_text(request.request)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    agentic_runs_for_job(workspace_id, project_id, analysis_job_id)
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    if PERSISTENT_COMPANY_PROJECTS:
        job = workflows.create_job(workspace_id, [analysis_job_id], "chart-request:{0}:{1}".format(analysis_job_id, uuid4().hex), current_step="chart-request-planning")
    else:
        job = workflows.create_job(workspace_id, [analysis_job_id], current_step="chart-request-planning")
    link_background_job_to_project(job.id, project_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="chart-request",
            payload={"analysis_job_id": analysis_job_id, "request_text": request_text},
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Chart request input could not be stored") from exc
    dispatch_agentic_chart_request_job(background_tasks, workspace_id, project_id, analysis_job_id, request_text, workflows, job)
    return workflow_job_payload(job, project_id)


def chart_request_result_ref(workspace_id: str, job_id: str) -> str:
    return "analysis/{0}/{1}/chart-request-result.json".format(workspace_id, job_id)


def save_chart_request_result(workspace_id: str, job_id: str, result: dict) -> None:
    OBJECT_STORAGE.put(chart_request_result_ref(workspace_id, job_id), json.dumps(result, separators=(",", ":")).encode("utf-8"))


def load_chart_request_result(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        return json.loads(OBJECT_STORAGE.get(chart_request_result_ref(workspace_id, job_id)))
    except Exception:
        return None


def run_agentic_chart_request_background(workspace_id: str, project_id: str, analysis_job_id: str, request_text: str, workflows, job) -> None:
    try:
        execute_agentic_chart_request_job(workspace_id, project_id, analysis_job_id, request_text, workflows, job)
    except HTTPException:
        return


def dispatch_agentic_chart_request_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, analysis_job_id: str, request_text: str, workflows, job) -> None:
    if PERSISTENT_IMPORT_WORKFLOW is None:
        background_tasks.add_task(run_agentic_chart_request_background, workspace_id, project_id, analysis_job_id, request_text, workflows, job)
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Chart request queue is unavailable") from exc


def execute_agentic_chart_request_job(workspace_id: str, project_id: str, analysis_job_id: str, request_text: str, workflows, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        result = perform_agentic_chart_request_job(workspace_id, project_id, analysis_job_id, request_text, workflows, job)
    except HTTPException:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise
    except TruvenError as exc:
        workflows.fail(job.id, exc.code.value)
        raise HTTPException(exc.status_code, exc.message) from exc
    except ValueError as exc:
        workflows.fail(job.id, ErrorCode.TOOL_VALIDATION_ERROR.value)
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Chart request result could not be stored") from exc
    workflows.transition(job.id, "COMPLETED")
    return result


def perform_agentic_chart_request_job(workspace_id: str, project_id: str, analysis_job_id: str, request_text: str, workflows, job) -> dict:
    workflows.update_step(job.id, "chart-request-planning")
    try:
        result = build_agentic_chart_request(workspace_id, project_id, analysis_job_id, request_text)
    except HTTPException as exc:
        raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc.detail), exc.status_code) from exc
    workflows.update_step(job.id, "chart-request-rendering")
    save_chart_request_result(workspace_id, job.id, result)
    workflows.update_step(job.id, "chart-request-complete")
    return result


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/analysis/{analysis_job_id}/chart-request/jobs/{job_id}")
def get_agentic_chart_request_job(workspace_id: str, project_id: str, analysis_job_id: str, job_id: str) -> dict:
    agentic_runs_for_job(workspace_id, project_id, analysis_job_id)
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, "Chart request job not found in selected project")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        job = workflows.get(job_id)
    except KeyError as exc:
        raise HTTPException(404, "Chart request job not found in selected project") from exc
    scoped_input = chart_request_job_input(job, project_id)
    if scoped_input is None or scoped_input[0] != analysis_job_id:
        raise HTTPException(404, "Chart request job not found in selected project")
    return {**workflow_job_payload(job, project_id), "result": load_chart_request_result(workspace_id, job_id)}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/analysis/{job_id}/insights", status_code=201)
def publish_agentic_insight(workspace_id: str, project_id: str, job_id: str) -> dict:
    """Publish the exact verified draft, once, into the selected project only."""
    dataset_id, draft = agentic_insight_draft_for_job(workspace_id, project_id, job_id)
    for item in project_insight_repository().list_for_project(workspace_id, project_id):
        trace = item.result.get("evidence", {}).get("trace", {})
        if trace.get("analysis_job_id") == job_id and trace.get("insight_kind") != "FORECAST":
            return {**project_insight_payload(item), "reused": True}
    return {**project_insight_payload(project_insight_repository().publish(workspace_id, project_id, dataset_id, draft)), "reused": False}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/analysis/{job_id}/forecast-insight", status_code=201)
def publish_forecast_insight(workspace_id: str, project_id: str, job_id: str) -> dict:
    """Publish the verified forecast separately, once, to this selected project."""
    dataset_id, draft = forecast_insight_draft_for_job(workspace_id, project_id, job_id)
    for item in project_insight_repository().list_for_project(workspace_id, project_id):
        trace = item.result.get("evidence", {}).get("trace", {})
        if trace.get("analysis_job_id") == job_id and trace.get("insight_kind") == "FORECAST":
            return {**project_insight_payload(item), "reused": True}
    return {**project_insight_payload(project_insight_repository().publish(workspace_id, project_id, dataset_id, draft)), "reused": False}


def project_insight_payload(insight) -> dict:
    return {
        "id": insight.id,
        "dataset_id": insight.dataset_id,
        "result": insight.result,
        "evidence": insight.result["evidence"],
        "created_at": insight.created_at,
    }


def ai_explanation_payload(explanation) -> dict:
    return {
        "id": explanation.id,
        "state": explanation.state,
        "content": explanation.content,
        "error_code": explanation.error_code,
        "created_at": explanation.requested_at,
        "completed_at": explanation.completed_at,
    }


def resolve_project_insight_for_ai(workspace_id: str, project_id: str, insight_id: str) -> tuple[Optional[ProjectInsight], bool]:
    """Resolve a durable insight or a verified, computed project-level finding.

    ``project-insight-*`` records are generated from the current project's
    structured source data for the workspace overview. They are not persisted
    in the insights table, so they need an ephemeral explanation path instead
    of being treated as a missing record.
    """
    persisted = next(
        (item for item in project_insight_repository().list_for_project(workspace_id, project_id) if item.id == insight_id),
        None,
    )
    if persisted is not None:
        return persisted, False
    if not insight_id.startswith("project-insight-"):
        return None, False
    overview = project_insight_workspace_overview(workspace_id, project_id)
    record = next(
        (item for item in overview["items"] if item["id"] == insight_id and item.get("source", {}).get("type") == "PROJECT_INSIGHT"),
        None,
    )
    if record is None:
        return None, False
    return ProjectInsight(
        id=record["id"],
        workspace_id=workspace_id,
        project_id=project_id,
        dataset_id=record["dataset_id"],
        result=record["result"],
        created_at=record["created_at"],
    ), True


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/insights", status_code=201)
def create_project_insight(workspace_id: str, project_id: str, dataset_id: str, request: InsightRequest) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
        dataset = load_project_dataset(workspace_id, project_id, dataset_id)
    except KeyError as exc:
        raise HTTPException(404, "Dataset not found in selected project") from exc
    if dataset.workspace_id != workspace_id or dataset.project_id != project_id:
        raise HTTPException(404, "Dataset not found in selected project")
    result = build_insight(dataset, request.metric)
    if result.get("status") != "VERIFIED":
        raise HTTPException(422, result.get("message", "Insight could not be verified"))
    return project_insight_payload(project_insight_repository().publish(workspace_id, project_id, dataset_id, result))


def insight_workspace_recommendation(result: dict) -> dict:
    """Return cautious next-step copy from the persisted evidence, never invented facts."""
    evidence = result.get("evidence", {})
    summary = evidence.get("summary", {}) if isinstance(evidence, dict) else {}
    limitations = evidence.get("limitations", []) if isinstance(evidence, dict) else []
    kind = summary.get("kind") if isinstance(summary, dict) else None
    if kind == "qualitative_distribution":
        field, value = summary.get("field", "alan"), summary.get("value", "öne çıkan değer")
        return {"title": "Sonraki doğrulama", "detail": f"“{value}” değerinin {field} alanında neden öne çıktığını ilgili kayıtlarla kontrol edin.", "limitations": limitations}
    if kind == "metric_breakdown":
        metric = summary.get("metric", "metrik")
        return {"title": "Sonraki doğrulama", "detail": f"{metric} ölçüsünü dönem ve uygun kırılımlarla karşılaştırarak değişimi doğrulayın.", "limitations": limitations}
    if kind == "profitability":
        return {"title": "Sonraki doğrulama", "detail": "Kârlılık sonucunu dönem ve segment kırılımlarında inceleyin; bu bulgu tek başına nedeni açıklamaz.", "limitations": limitations}
    if kind == "rate_risk":
        return {"title": "Sonraki doğrulama", "detail": "Bu oranı dönem ve segment kırılımında kontrol edin; neden için ek operasyon verisi gerekebilir.", "limitations": limitations}
    return {"title": "Sonraki doğrulama", "detail": "Bulguyu kaynak kapsamı ve hesap iziyle inceleyin; güvenli bir sonraki adım kanıtın sınırlarına göre belirlenir.", "limitations": limitations}


def insight_workspace_chart(summary: dict) -> dict | None:
    """Expose only evidence values that are already present in the stored package."""
    if not isinstance(summary, dict):
        return None
    if summary.get("kind") == "qualitative_distribution":
        sample, count = summary.get("sample"), summary.get("count")
        if isinstance(sample, (int, float)) and isinstance(count, (int, float)) and sample > 0:
            return {"kind": "SINGLE_SHARE", "label": str(summary.get("value", "Öne çıkan değer")), "value": count, "total": sample, "share": summary.get("share")}
    return None


def insight_workspace_group_key(result: dict) -> tuple[str, ...]:
    """Give identical project-level findings one stable, evidence-led key."""
    evidence = result.get("evidence", {}) if isinstance(result, dict) else {}
    summary = evidence.get("summary", {}) if isinstance(evidence, dict) else {}
    trace = evidence.get("trace", {}) if isinstance(evidence, dict) else {}
    kind = str(summary.get("kind", "unknown")) if isinstance(summary, dict) else "unknown"
    tool = str(trace.get("tool", "")) if isinstance(trace, dict) else ""
    title = str(result.get("title", "")).strip().casefold()
    narrative = str(result.get("summary", "")).strip().casefold()
    if kind == "agentic_tool_result" and tool == "qualitative.review.v1":
        term = re.search(r"[“\"]([^”\"]+)[”\"]", str(result.get("summary", "")))
        return (kind, tool, term.group(1).strip().casefold() if term else narrative)
    return (kind, tool, title, narrative)


def aggregate_insight_workspace_group(group: list[dict]) -> dict:
    """Merge equal findings for display without deleting the underlying evidence."""
    representative = max(group, key=lambda item: item["result"].get("confidence", {}).get("score", 0))
    if len(group) == 1:
        return representative
    merged = json.loads(json.dumps(representative))
    sources = [item["source"] for item in group]
    names = [source["name"] for source in sources]
    summaries = [item["evidence"].get("summary", {}) for item in group]
    sample = sum(summary.get("sample", summary.get("text_count", 0)) for summary in summaries if isinstance(summary, dict) and isinstance(summary.get("sample", summary.get("text_count", 0)), (int, float)))
    confidence_scores = [item["result"].get("confidence", {}).get("score", 0) for item in group]
    merged["source"] = {
        "name": f"{len(group)} kaynakta ortak bulgu",
        "type": sources[0]["type"] if len({source["type"] for source in sources}) == 1 else "MIXED",
        "kind": sources[0]["kind"] if len({source["kind"] for source in sources}) == 1 else "MIXED",
        "count": len(group),
        "names": names,
    }
    evidence = merged["evidence"]
    evidence["trace"] = {**evidence.get("trace", {}), "source_count": len(group), "source_names": names, "source_insight_ids": [item["id"] for item in group]}
    evidence_summary = evidence.get("summary", {})
    if isinstance(evidence_summary, dict):
        evidence_summary["source_count"] = len(group)
        evidence_summary["sample"] = sample or evidence_summary.get("sample")
    if evidence_summary.get("kind") == "agentic_tool_result" and evidence.get("trace", {}).get("tool") == "qualitative.review.v1":
        term = re.search(r"[“\"]([^”\"]+)[”\"]", merged["result"].get("summary", ""))
        term_copy = term.group(1) if term else "ortak ifade"
        occurrence_count = sum(summary.get("theme_count", 0) for summary in summaries if isinstance(summary, dict) and isinstance(summary.get("theme_count", 0), (int, float)))
        merged["result"]["title"] = f"“{term_copy}” ifadesi {len(group)} kaynakta tekrarlandı"
        merged["result"]["summary"] = f"“{term_copy}” ifadesi {len(group)} kaynakta toplam {sample} okunabilir metnin {occurrence_count} kaydında geçti. Bu, kaynaklar arasında görülen ortak bir ifadedir; tek başına konu veya memnuniyet göstergesi değildir."
    if sample and sample < 10:
        score = min(round(sum(confidence_scores) / len(confidence_scores)), 49)
        merged["result"]["confidence"] = {**merged["result"].get("confidence", {}), "score": score, "label": "İnceleme gerekli"}
        evidence.setdefault("limitations", []).append(f"Toplam örneklem {sample} kayıt olduğu için bu bulgu karar vermek için yeterli değildir; ilgili kaynak metinlerini kontrol edin.")
    return merged


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/insights/overview")
def project_insight_workspace_overview(workspace_id: str, project_id: str) -> dict:
    """Read the Insights workspace entirely from persisted project evidence.

    The endpoint deliberately leaves absent data absent: consumers receive no
    fabricated trend, topic, sentiment, date range or recommendation values.
    """
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    inventory = list_project_source_inventory(workspace_id, project_id)["items"]
    dataset_names = {item["id"]: item["name"] for item in list_project_datasets(workspace_id, project_id)["items"]}
    structured_record_count = 0
    structured_source_count = 0
    structured_rows = []
    for source_type in ("IMAGE", "TABLE", "DOCUMENT"):
        try:
            output = build_project_source_group_output(workspace_id, project_id, source_type)
        except HTTPException:
            continue
        structured_record_count += output["row_count"]
        structured_source_count += output["structured_source_count"]
        structured_rows.extend(output["rows"])
    raw_records = []
    for insight in project_insight_repository().list_for_project(workspace_id, project_id):
        if not is_decision_ready_insight(insight.result):
            continue
        result = insight.result
        evidence = result.get("evidence", {})
        summary = evidence.get("summary", {}) if isinstance(evidence, dict) else {}
        source = next((item for item in inventory if item["id"] == insight.dataset_id), None)
        raw_records.append({
            **project_insight_payload(insight),
            "source": {
                "name": dataset_names.get(insight.dataset_id, source["name"] if source else "Kaynak"),
                "type": source["source_type"] if source else None,
                "kind": source["source_kind"] if source else None,
            },
            "summary_kind": summary.get("kind") if isinstance(summary, dict) else None,
            "chart": insight_workspace_chart(summary),
            "recommendation": insight_workspace_recommendation(result),
        })
    feedback_records = []
    generated_at = max((record["created_at"] for record in raw_records if record["created_at"]), default=datetime.now(timezone.utc).isoformat())
    default_dataset_id = inventory[0]["id"] if inventory else ""
    for recommendation in build_universal_insights(structured_rows):
        evidence = recommendation["evidence"]
        source_names = evidence["trace"]["source_names"]
        feedback_records.append({
            "id": f"project-insight-{recommendation['key']}",
            "dataset_id": default_dataset_id,
            "result": {"status": "VERIFIED", "title": recommendation["title"], "summary": recommendation["summary"], "confidence": recommendation["confidence"], "evidence": evidence},
            "evidence": evidence,
            "created_at": generated_at,
            "source": {"name": f"{len(source_names)} kaynakta bulunan kayıtlar", "type": "PROJECT_INSIGHT", "kind": "STRUCTURED_DATA", "count": len(source_names), "names": source_names},
            "summary_kind": recommendation["evidence"]["summary"]["kind"],
            "chart": None,
            "recommendation": {
                "title": "Önerilen aksiyon",
                "detail": recommendation["action"],
                "measure": recommendation["success_measure"],
                "limitations": evidence["limitations"],
            },
        })
    # Project-level feedback recommendations replace source-by-source agentic
    # keyword findings in this workspace. The raw evidence remains persisted.
    if feedback_records:
        raw_records = [record for record in raw_records if record["evidence"].get("trace", {}).get("auto_generated_by") != "all-source-analysis.v1"]
    groups: dict[tuple[str, ...], list[dict]] = {}
    for record in raw_records:
        groups.setdefault(insight_workspace_group_key(record["result"]), []).append(record)
    records = [*feedback_records, *(aggregate_insight_workspace_group(group) for group in groups.values())]
    for record in records:
        record["result"]["evidence"] = record["evidence"]
        summary = record["evidence"].get("summary", {})
        record["chart"] = insight_workspace_chart(summary)
        # Feedback themes bring a concrete, evidence-scoped action with them.
        # Keep it instead of replacing it with the generic technical follow-up.
        record["recommendation"] = record.get("recommendation") or insight_workspace_recommendation(record["result"])
    return {
        "summary": {
            "source_count": len(inventory),
            "structured_source_count": structured_source_count,
            "structured_record_count": structured_record_count,
            "verified_insight_count": len(records),
        },
        "items": records,
    }


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/insights")
def list_project_insights(workspace_id: str, project_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    persisted = [project_insight_payload(item) for item in project_insight_repository().list_for_project(workspace_id, project_id) if is_decision_ready_insight(item.result)]
    computed = [
        {"id": item["id"], "dataset_id": item["dataset_id"], "result": item["result"], "evidence": item["evidence"], "created_at": item["created_at"]}
        for item in project_insight_workspace_overview(workspace_id, project_id)["items"]
        if item.get("source", {}).get("type") == "PROJECT_INSIGHT"
    ]
    return {"items": [*persisted, *computed]}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/insights/{insight_id}/manager-report-draft")
def create_manager_report_draft(workspace_id: str, project_id: str, insight_id: str) -> dict:
    """Prepare a non-persistent report draft from one selected project's verified insight."""
    return manager_report_draft_for_insight(workspace_id, project_id, insight_id)


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/manager-report-draft")
def create_combined_manager_report_draft(workspace_id: str, project_id: str, request: CombinedManagerReportRequest) -> dict:
    project_name, insights = combined_manager_report_inputs(workspace_id, project_id, request.insight_ids)
    try:
        return build_combined_manager_report_draft(project_name, insights)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def combined_manager_report_inputs(workspace_id: str, project_id: str, insight_ids: list[str]) -> tuple[str, list[dict]]:
    """Resolve and validate report evidence before a draft job is queued."""
    if len(set(insight_ids)) != len(insight_ids):
        raise HTTPException(422, "Aynı içgörü birden fazla seçilemez.")
    try:
        project = company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    available = {item.id: item.result for item in project_insight_repository().list_for_project(workspace_id, project_id) if is_decision_ready_insight(item.result)}
    for insight_id in insight_ids:
        if insight_id in available:
            continue
        computed, is_computed = resolve_project_insight_for_ai(workspace_id, project_id, insight_id)
        if computed is not None and is_computed:
            available[insight_id] = computed.result
    if any(insight_id not in available for insight_id in insight_ids):
        raise HTTPException(404, "Insight not found in selected project")
    return project.name, [available[insight_id] for insight_id in insight_ids]


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/manager-report-draft/jobs", status_code=202)
def start_combined_manager_report_draft_job(workspace_id: str, project_id: str, request: CombinedManagerReportRequest, background_tasks: BackgroundTasks) -> dict:
    """Queue a combined report preview after validating its selected evidence."""
    combined_manager_report_inputs(workspace_id, project_id, request.insight_ids)
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    if PERSISTENT_COMPANY_PROJECTS:
        job = workflows.create_job(workspace_id, request.insight_ids, "manager-report-draft:{0}:{1}".format(project_id, uuid4().hex), current_step="manager-report-draft-planning")
    else:
        job = workflows.create_job(workspace_id, request.insight_ids, current_step="manager-report-draft-planning")
    link_background_job_to_project(job.id, project_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="manager-report-draft",
            payload={"insight_ids": list(request.insight_ids)},
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Manager report draft input could not be stored") from exc
    dispatch_combined_manager_report_draft_job(
        background_tasks, workspace_id, project_id, request.insight_ids, workflows, job
    )
    return workflow_job_payload(job, project_id)


def manager_report_draft_result_ref(workspace_id: str, job_id: str) -> str:
    return "reports/{0}/{1}/manager-report-draft-result.json".format(workspace_id, job_id)


def save_manager_report_draft_result(workspace_id: str, job_id: str, result: dict) -> None:
    OBJECT_STORAGE.put(manager_report_draft_result_ref(workspace_id, job_id), json.dumps(result, separators=(",", ":")).encode("utf-8"))


def load_manager_report_draft_result(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        return json.loads(OBJECT_STORAGE.get(manager_report_draft_result_ref(workspace_id, job_id)))
    except Exception:
        return None


def run_combined_manager_report_draft_background(workspace_id: str, project_id: str, insight_ids: list[str], workflows, job) -> None:
    try:
        execute_combined_manager_report_draft_job(workspace_id, project_id, insight_ids, workflows, job)
    except HTTPException:
        return


def dispatch_combined_manager_report_draft_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, insight_ids: list[str], workflows, job) -> None:
    if PERSISTENT_IMPORT_WORKFLOW is None:
        background_tasks.add_task(
            run_combined_manager_report_draft_background,
            workspace_id,
            project_id,
            insight_ids,
            workflows,
            job,
        )
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Manager report draft queue is unavailable") from exc


def execute_combined_manager_report_draft_job(workspace_id: str, project_id: str, insight_ids: list[str], workflows, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        result = perform_combined_manager_report_draft_job(
            workspace_id, project_id, insight_ids, workflows, job
        )
    except TruvenError as exc:
        workflows.fail(job.id, exc.code.value)
        raise HTTPException(exc.status_code, exc.message) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Manager report draft could not be completed") from exc
    workflows.transition(job.id, "COMPLETED")
    return result


def perform_combined_manager_report_draft_job(workspace_id: str, project_id: str, insight_ids: list[str], workflows, job) -> dict:
    workflows.update_step(job.id, "manager-report-draft-planning")
    result = load_manager_report_draft_result(workspace_id, job.id)
    if result is None:
        try:
            project_name, insights = combined_manager_report_inputs(workspace_id, project_id, insight_ids)
            workflows.update_step(job.id, "manager-report-draft-writing")
            result = build_combined_manager_report_draft(project_name, insights)
        except HTTPException as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc.detail), exc.status_code) from exc
        except ValueError as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc), 422) from exc
        save_manager_report_draft_result(workspace_id, job.id, result)
    else:
        workflows.update_step(job.id, "manager-report-draft-writing")
    workflows.update_step(job.id, "manager-report-draft-complete")
    return result


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/manager-report-draft/jobs/{job_id}")
def get_combined_manager_report_draft_job(workspace_id: str, project_id: str, job_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, "Manager report draft job not found in selected project")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        job = workflows.get(job_id)
    except KeyError as exc:
        raise HTTPException(404, "Manager report draft job not found in selected project") from exc
    return {**workflow_job_payload(job, project_id), "result": load_manager_report_draft_result(workspace_id, job_id)}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/manager-report-pdf", status_code=201)
def create_combined_manager_report_pdf(workspace_id: str, project_id: str, request: CombinedManagerReportPdfRequest) -> dict:
    draft = create_combined_manager_report_draft(workspace_id, project_id, request)
    exports = export_repository()
    record = persist_export_artifact(exports, OBJECT_STORAGE, workspace_id, project_id, request.name, "PDF", render_manager_report_pdf(draft))
    return export_record_payload(record)


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/manager-report-pdf/jobs", status_code=202)
def start_combined_manager_report_pdf_job(workspace_id: str, project_id: str, request: CombinedManagerReportPdfRequest, background_tasks: BackgroundTasks) -> dict:
    """Queue combined manager report rendering so PDF creation does not block the UI."""
    combined_manager_report_inputs(workspace_id, project_id, request.insight_ids)
    name = request.name.strip()
    if not name:
        raise HTTPException(422, "Rapor adı boş olamaz.")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    if PERSISTENT_COMPANY_PROJECTS:
        job = workflows.create_job(workspace_id, request.insight_ids, "manager-report-pdf:{0}:{1}".format(project_id, uuid4().hex), current_step="combined-manager-report-planning")
    else:
        job = workflows.create_job(workspace_id, request.insight_ids, current_step="combined-manager-report-planning")
    link_background_job_to_project(job.id, project_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="combined-manager-report-pdf",
            payload={"insight_ids": list(request.insight_ids), "name": name},
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Manager report PDF input could not be stored") from exc
    dispatch_combined_manager_report_pdf_job(
        background_tasks, workspace_id, project_id, request.insight_ids, name, workflows, job
    )
    return workflow_job_payload(job, project_id)


def manager_report_input_for_insight(workspace_id: str, project_id: str, insight_id: str) -> tuple[str, dict]:
    """Resolve one report input without invoking the optional report model."""
    try:
        project = company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    insight, is_computed = resolve_project_insight_for_ai(workspace_id, project_id, insight_id)
    if insight is None or (not is_computed and not is_decision_ready_insight(insight.result)):
        raise HTTPException(404, "Insight not found in selected project")
    return project.name, insight.result


def manager_report_draft_for_insight(workspace_id: str, project_id: str, insight_id: str) -> dict:
    """Build one selected project's verified report draft for preview or export."""
    project_name, insight_result = manager_report_input_for_insight(workspace_id, project_id, insight_id)
    try:
        return build_manager_report_draft(project_name, insight_result, manager_report_service())
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/insights/{insight_id}/manager-report-pdf", status_code=201)
def create_manager_report_pdf(workspace_id: str, project_id: str, insight_id: str, request: ManagerReportPdfRequest) -> dict:
    """Persist a PDF built only from the selected project's verified report draft."""
    draft = manager_report_draft_for_insight(workspace_id, project_id, insight_id)
    exports = export_repository()
    record = persist_export_artifact(exports, OBJECT_STORAGE, workspace_id, project_id, request.name, "PDF", render_manager_report_pdf(draft))
    return export_record_payload(record)


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/insights/{insight_id}/manager-report-pdf/jobs", status_code=202)
def start_manager_report_pdf_job(workspace_id: str, project_id: str, insight_id: str, request: ManagerReportPdfRequest, background_tasks: BackgroundTasks) -> dict:
    """Queue single-insight manager report rendering for the selected project."""
    manager_report_input_for_insight(workspace_id, project_id, insight_id)
    name = request.name.strip()
    if not name:
        raise HTTPException(422, "Rapor adı boş olamaz.")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    if PERSISTENT_COMPANY_PROJECTS:
        job = workflows.create_job(workspace_id, [insight_id], "manager-report-pdf:{0}:{1}:{2}".format(project_id, insight_id, uuid4().hex), current_step="manager-report-planning")
    else:
        job = workflows.create_job(workspace_id, [insight_id], current_step="manager-report-planning")
    link_background_job_to_project(job.id, project_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="manager-report-pdf",
            payload={"insight_id": insight_id, "name": name},
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Manager report PDF input could not be stored") from exc
    dispatch_manager_report_pdf_job(
        background_tasks, workspace_id, project_id, insight_id, name, workflows, job
    )
    return workflow_job_payload(job, project_id)


def manager_report_pdf_result_ref(workspace_id: str, job_id: str) -> str:
    return "exports/{0}/{1}/manager-report-pdf-result.json".format(workspace_id, job_id)


def save_manager_report_pdf_result(workspace_id: str, job_id: str, result: dict) -> None:
    OBJECT_STORAGE.put(manager_report_pdf_result_ref(workspace_id, job_id), json.dumps(result, separators=(",", ":")).encode("utf-8"))


def load_manager_report_pdf_result(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        return json.loads(OBJECT_STORAGE.get(manager_report_pdf_result_ref(workspace_id, job_id)))
    except Exception:
        return None


def run_combined_manager_report_pdf_background(workspace_id: str, project_id: str, insight_ids: list[str], name: str, workflows, job) -> None:
    try:
        execute_combined_manager_report_pdf_job(workspace_id, project_id, insight_ids, name, workflows, job)
    except HTTPException:
        return


def dispatch_combined_manager_report_pdf_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, insight_ids: list[str], name: str, workflows, job) -> None:
    if PERSISTENT_IMPORT_WORKFLOW is None:
        background_tasks.add_task(
            run_combined_manager_report_pdf_background,
            workspace_id,
            project_id,
            insight_ids,
            name,
            workflows,
            job,
        )
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Manager report PDF queue is unavailable") from exc


def run_manager_report_pdf_background(workspace_id: str, project_id: str, insight_id: str, name: str, workflows, job) -> None:
    try:
        execute_manager_report_pdf_job(workspace_id, project_id, insight_id, name, workflows, job)
    except HTTPException:
        return


def dispatch_manager_report_pdf_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, insight_id: str, name: str, workflows, job) -> None:
    if PERSISTENT_IMPORT_WORKFLOW is None:
        background_tasks.add_task(
            run_manager_report_pdf_background,
            workspace_id,
            project_id,
            insight_id,
            name,
            workflows,
            job,
        )
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Manager report PDF queue is unavailable") from exc


def execute_combined_manager_report_pdf_job(workspace_id: str, project_id: str, insight_ids: list[str], name: str, workflows, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        payload = perform_combined_manager_report_pdf_job(
            workspace_id, project_id, insight_ids, name, workflows, job
        )
    except TruvenError as exc:
        workflows.fail(job.id, exc.code.value)
        raise HTTPException(exc.status_code, exc.message) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Manager report PDF could not be completed") from exc
    workflows.transition(job.id, "COMPLETED")
    return payload


def perform_combined_manager_report_pdf_job(workspace_id: str, project_id: str, insight_ids: list[str], name: str, workflows, job) -> dict:
    workflows.update_step(job.id, "combined-manager-report-planning")
    payload = load_manager_report_pdf_result(workspace_id, job.id)
    if payload is None:
        storage_ref = "exports/{0}/{1}/jobs/{2}/manager-report.pdf".format(workspace_id, project_id, job.id)
        existing = export_repository().find_for_storage_ref(workspace_id, project_id, storage_ref)
        workflows.update_step(job.id, "combined-manager-report-rendering")
        if existing is None:
            try:
                draft = create_combined_manager_report_draft(
                    workspace_id,
                    project_id,
                    CombinedManagerReportRequest(insight_ids=insight_ids),
                )
                record = persist_export_artifact(
                    export_repository(),
                    OBJECT_STORAGE,
                    workspace_id,
                    project_id,
                    name,
                    "PDF",
                    render_manager_report_pdf(draft),
                    storage_ref=storage_ref,
                )
            except HTTPException as exc:
                raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc.detail), exc.status_code) from exc
            except ValueError as exc:
                raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc), 422) from exc
        else:
            record = existing
        payload = export_record_payload(record)
        save_manager_report_pdf_result(workspace_id, job.id, payload)
    else:
        workflows.update_step(job.id, "combined-manager-report-rendering")
    workflows.update_step(job.id, "combined-manager-report-complete")
    return payload


def execute_manager_report_pdf_job(workspace_id: str, project_id: str, insight_id: str, name: str, workflows, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        payload = perform_manager_report_pdf_job(
            workspace_id, project_id, insight_id, name, workflows, job
        )
    except TruvenError as exc:
        workflows.fail(job.id, exc.code.value)
        raise HTTPException(exc.status_code, exc.message) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Manager report PDF could not be completed") from exc
    workflows.transition(job.id, "COMPLETED")
    return payload


def perform_manager_report_pdf_job(workspace_id: str, project_id: str, insight_id: str, name: str, workflows, job) -> dict:
    workflows.update_step(job.id, "manager-report-planning")
    payload = load_manager_report_pdf_result(workspace_id, job.id)
    if payload is None:
        storage_ref = "exports/{0}/{1}/jobs/{2}/manager-report.pdf".format(workspace_id, project_id, job.id)
        existing = export_repository().find_for_storage_ref(workspace_id, project_id, storage_ref)
        workflows.update_step(job.id, "manager-report-rendering")
        if existing is None:
            try:
                draft = manager_report_draft_for_insight(workspace_id, project_id, insight_id)
                record = persist_export_artifact(
                    export_repository(),
                    OBJECT_STORAGE,
                    workspace_id,
                    project_id,
                    name,
                    "PDF",
                    render_manager_report_pdf(draft),
                    storage_ref=storage_ref,
                )
            except HTTPException as exc:
                raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc.detail), exc.status_code) from exc
            except ValueError as exc:
                raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc), 422) from exc
        else:
            record = existing
        payload = export_record_payload(record)
        save_manager_report_pdf_result(workspace_id, job.id, payload)
    else:
        workflows.update_step(job.id, "manager-report-rendering")
    workflows.update_step(job.id, "manager-report-complete")
    return payload


def get_manager_report_pdf_job_payload(workspace_id: str, project_id: str, job_id: str, insight_id: Optional[str] = None) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, "Manager report job not found in selected project")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        job = workflows.get(job_id)
    except KeyError as exc:
        raise HTTPException(404, "Manager report job not found in selected project") from exc
    if insight_id is not None and list(job.dataset_version_ids) != [insight_id]:
        raise HTTPException(404, "Manager report job not found for selected insight")
    return {**workflow_job_payload(job, project_id), "result": load_manager_report_pdf_result(workspace_id, job_id)}


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/manager-report-pdf/jobs/{job_id}")
def get_combined_manager_report_pdf_job(workspace_id: str, project_id: str, job_id: str) -> dict:
    return get_manager_report_pdf_job_payload(workspace_id, project_id, job_id)


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/insights/{insight_id}/manager-report-pdf/jobs/{job_id}")
def get_manager_report_pdf_job(workspace_id: str, project_id: str, insight_id: str, job_id: str) -> dict:
    return get_manager_report_pdf_job_payload(workspace_id, project_id, job_id, insight_id)


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/insights/{insight_id}/ai-explanations")
def create_ai_explanation(workspace_id: str, project_id: str, insight_id: str) -> dict:
    return build_ai_explanation(workspace_id, project_id, insight_id)


def build_ai_explanation(workspace_id: str, project_id: str, insight_id: str) -> dict:
    """Build one evidence-bounded explanation inside the selected project."""
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    insight, is_computed_finding = resolve_project_insight_for_ai(workspace_id, project_id, insight_id)
    if insight is None:
        raise HTTPException(404, "Seçili içgörünün kanıtı bu projede bulunamadı. İçgörüleri yenileyip yeniden deneyin.")
    service = insight_explanation_service()
    explanation = service.explain_ephemeral(insight) if is_computed_finding else service.explain(insight)
    return ai_explanation_payload(explanation)


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/insights/{insight_id}/ai-explanations/jobs", status_code=202)
def start_ai_explanation_job(workspace_id: str, project_id: str, insight_id: str, background_tasks: BackgroundTasks) -> dict:
    """Queue evidence-bounded explanation generation without blocking the UI."""
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    insight, _ = resolve_project_insight_for_ai(workspace_id, project_id, insight_id)
    if insight is None:
        raise HTTPException(404, "Seçili içgörünün kanıtı bu projede bulunamadı. İçgörüleri yenileyip yeniden deneyin.")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    if PERSISTENT_COMPANY_PROJECTS:
        job = workflows.create_job(workspace_id, [insight_id], "ai-explanation:{0}:{1}".format(insight_id, uuid4().hex), current_step="ai-explanation-planning")
    else:
        job = workflows.create_job(workspace_id, [insight_id], current_step="ai-explanation-planning")
    link_background_job_to_project(job.id, project_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="ai-explanation",
            payload={"insight_id": insight_id},
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "AI explanation input could not be stored") from exc
    dispatch_ai_explanation_job(background_tasks, workspace_id, project_id, insight_id, workflows, job)
    return workflow_job_payload(job, project_id)


def ai_explanation_result_ref(workspace_id: str, job_id: str) -> str:
    return "ai-explanations/{0}/{1}/result.json".format(workspace_id, job_id)


def save_ai_explanation_result(workspace_id: str, job_id: str, result: dict) -> None:
    OBJECT_STORAGE.put(ai_explanation_result_ref(workspace_id, job_id), json.dumps(result, separators=(",", ":")).encode("utf-8"))


def load_ai_explanation_result(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        return json.loads(OBJECT_STORAGE.get(ai_explanation_result_ref(workspace_id, job_id)))
    except Exception:
        return None


def run_ai_explanation_background(workspace_id: str, project_id: str, insight_id: str, workflows, job) -> None:
    try:
        execute_ai_explanation_job(workspace_id, project_id, insight_id, workflows, job)
    except HTTPException:
        return


def dispatch_ai_explanation_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, insight_id: str, workflows, job) -> None:
    if PERSISTENT_IMPORT_WORKFLOW is None:
        background_tasks.add_task(run_ai_explanation_background, workspace_id, project_id, insight_id, workflows, job)
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "AI explanation queue is unavailable") from exc


def execute_ai_explanation_job(workspace_id: str, project_id: str, insight_id: str, workflows, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        result = perform_ai_explanation_job(workspace_id, project_id, insight_id, workflows, job)
    except TruvenError as exc:
        workflows.fail(job.id, exc.code.value)
        raise HTTPException(exc.status_code, exc.message) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "AI explanation could not be completed") from exc
    workflows.transition(job.id, "COMPLETED")
    return result


def perform_ai_explanation_job(workspace_id: str, project_id: str, insight_id: str, workflows, job) -> dict:
    workflows.update_step(job.id, "ai-explanation-planning")
    result = load_ai_explanation_result(workspace_id, job.id)
    if result is None:
        try:
            result = build_ai_explanation(workspace_id, project_id, insight_id)
        except HTTPException as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc.detail), exc.status_code) from exc
        except ValueError as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc), 422) from exc
        workflows.update_step(job.id, "ai-explanation-generating")
        save_ai_explanation_result(workspace_id, job.id, result)
    else:
        workflows.update_step(job.id, "ai-explanation-generating")
    workflows.update_step(job.id, "ai-explanation-complete")
    return result


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/insights/{insight_id}/ai-explanations/jobs/{job_id}")
def get_ai_explanation_job(workspace_id: str, project_id: str, insight_id: str, job_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, "AI explanation job not found in selected project")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        job = workflows.get(job_id)
    except KeyError as exc:
        raise HTTPException(404, "AI explanation job not found in selected project") from exc
    if insight_id not in job.dataset_version_ids:
        raise HTTPException(404, "AI explanation job not found for selected insight")
    return {**workflow_job_payload(job, project_id), "result": load_ai_explanation_result(workspace_id, job_id)}


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/insights/{insight_id}/ai-explanations")
def list_ai_explanations(workspace_id: str, project_id: str, insight_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    insight = next((item for item in project_insight_repository().list_for_project(workspace_id, project_id) if item.id == insight_id), None)
    if insight is None:
        raise HTTPException(404, "Insight not found in selected project")
    return {"items": [ai_explanation_payload(item) for item in ai_explanation_repository().list_for_insight(workspace_id, project_id, insight_id)]}


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/ask-ai")
def ask_ai(workspace_id: str, project_id: str, request: AskAIRequest) -> dict:
    return build_ask_ai_answer(workspace_id, project_id, request)


def resolve_ask_ai_context(workspace_id: str, project_id: str, request: AskAIRequest) -> tuple[ProjectInsight, bool, str]:
    """Validate project, evidence scope, and question before any model call."""
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    insight, is_computed_finding = resolve_project_insight_for_ai(workspace_id, project_id, request.insight_ids[0])
    if insight is None:
        raise HTTPException(404, "Seçili içgörünün kanıtı bu projede bulunamadı. İçgörüleri yenileyip yeniden deneyin.")
    question = request.question.strip()
    if not question:
        raise HTTPException(422, "Soru boş olamaz.")
    if ASK_AI_PII_PATTERN.search(question):
        raise HTTPException(422, "Soruda kişisel veri bulunamaz.")
    return insight, is_computed_finding, question


def build_ask_ai_answer(workspace_id: str, project_id: str, request: AskAIRequest) -> dict:
    insight, is_computed_finding, question = resolve_ask_ai_context(workspace_id, project_id, request)
    service = insight_explanation_service()
    answer = service.ask_ephemeral(insight, question) if is_computed_finding else service.ask(insight, question)
    return ai_explanation_payload(answer)


@app.post("/api/workspaces/{workspace_id}/projects/{project_id}/ask-ai/jobs", status_code=202)
def start_ask_ai_job(workspace_id: str, project_id: str, request: AskAIRequest, background_tasks: BackgroundTasks) -> dict:
    """Queue an evidence-bounded answer after validating the question synchronously."""
    insight, _, question = resolve_ask_ai_context(workspace_id, project_id, request)
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    if PERSISTENT_COMPANY_PROJECTS:
        job = workflows.create_job(workspace_id, [insight.id], "ask-ai:{0}:{1}".format(insight.id, uuid4().hex), current_step="ask-ai-planning")
    else:
        job = workflows.create_job(workspace_id, [insight.id], current_step="ask-ai-planning")
    link_background_job_to_project(job.id, project_id)
    try:
        save_job_input(
            OBJECT_STORAGE,
            workspace_id=workspace_id,
            project_id=project_id,
            job_id=job.id,
            job_type="ask-ai",
            payload={"insight_id": insight.id, "question": question},
        )
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Evidence question input could not be stored") from exc
    dispatch_ask_ai_job(
        background_tasks,
        workspace_id,
        project_id,
        AskAIRequest(question=question, insight_ids=[insight.id]),
        workflows,
        job,
    )
    return workflow_job_payload(job, project_id)


def ask_ai_result_ref(workspace_id: str, job_id: str) -> str:
    return "ask-ai/{0}/{1}/result.json".format(workspace_id, job_id)


def save_ask_ai_result(workspace_id: str, job_id: str, result: dict) -> None:
    OBJECT_STORAGE.put(ask_ai_result_ref(workspace_id, job_id), json.dumps(result, separators=(",", ":")).encode("utf-8"))


def load_ask_ai_result(workspace_id: str, job_id: str) -> Optional[dict]:
    try:
        return json.loads(OBJECT_STORAGE.get(ask_ai_result_ref(workspace_id, job_id)))
    except Exception:
        return None


def run_ask_ai_background(workspace_id: str, project_id: str, request: AskAIRequest, workflows, job) -> None:
    try:
        execute_ask_ai_job(workspace_id, project_id, request, workflows, job)
    except HTTPException:
        return


def dispatch_ask_ai_job(background_tasks: BackgroundTasks, workspace_id: str, project_id: str, request: AskAIRequest, workflows, job) -> None:
    if PERSISTENT_IMPORT_WORKFLOW is None:
        background_tasks.add_task(run_ask_ai_background, workspace_id, project_id, request, workflows, job)
        return
    try:
        RedisJobQueue(SETTINGS.redis_url).enqueue(job.id)
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Ask AI queue is unavailable") from exc


def execute_ask_ai_job(workspace_id: str, project_id: str, request: AskAIRequest, workflows, job) -> dict:
    workflows.transition(job.id, "RUNNING")
    try:
        result = perform_ask_ai_job(workspace_id, project_id, request, workflows, job)
    except TruvenError as exc:
        workflows.fail(job.id, exc.code.value)
        raise HTTPException(exc.status_code, exc.message) from exc
    except Exception as exc:
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise HTTPException(503, "Evidence question could not be answered") from exc
    workflows.transition(job.id, "COMPLETED")
    return result


def perform_ask_ai_job(workspace_id: str, project_id: str, request: AskAIRequest, workflows, job) -> dict:
    workflows.update_step(job.id, "ask-ai-planning")
    result = load_ask_ai_result(workspace_id, job.id)
    if result is None:
        try:
            result = build_ask_ai_answer(workspace_id, project_id, request)
        except HTTPException as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc.detail), exc.status_code) from exc
        except ValueError as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, str(exc), 422) from exc
        workflows.update_step(job.id, "ask-ai-answering")
        save_ask_ai_result(workspace_id, job.id, result)
    else:
        workflows.update_step(job.id, "ask-ai-answering")
    workflows.update_step(job.id, "ask-ai-complete")
    return result


@app.get("/api/workspaces/{workspace_id}/projects/{project_id}/ask-ai/jobs/{job_id}")
def get_ask_ai_job(workspace_id: str, project_id: str, job_id: str) -> dict:
    try:
        company_project_repository().get_project(workspace_id, project_id)
    except KeyError as exc:
        raise HTTPException(404, "Project not found") from exc
    belongs_to_project = PostgresAnalysisJobProjectRepository(PERSISTENT_COMPANY_PROJECTS.engine).belongs_to_project(job_id, project_id) if PERSISTENT_COMPANY_PROJECTS else ANALYSIS_PROJECTS.get(job_id) == project_id
    if not belongs_to_project:
        raise HTTPException(404, "Ask AI job not found in selected project")
    workflows = PostgresWorkflowRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else REVIEW_WORKFLOWS
    try:
        job = workflows.get(job_id)
    except KeyError as exc:
        raise HTTPException(404, "Ask AI job not found in selected project") from exc
    return {**workflow_job_payload(job, project_id), "result": load_ask_ai_result(workspace_id, job_id)}
