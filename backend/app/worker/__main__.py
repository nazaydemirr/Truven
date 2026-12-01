"""Container entrypoint for the durable worker process."""
import logging
from os import getenv
from signal import SIGINT, SIGTERM, signal as register_signal
from threading import Event
from time import monotonic
from uuid import uuid4

from app.config import load_settings
from app.db import create_database_engine
from app.models.workflow import PostgresWorkflowRepository
from app.models.imports import PostgresImportRepository
from app.models.datasets import PostgresDatasetRepository
from app.models.analysis import PostgresAnalysisJobProjectRepository, PostgresToolRunRepository
from app.worker.redis_queue import RedisJobQueue
from app.worker.health import DEFAULT_HEALTH_PATH, mark_worker_heartbeat
from app.worker.runner import WorkerRunner
from app.worker.import_processing import ImportProcessingHandler, PROJECT_IMPORT_STEPS, ProjectImportProcessingHandler
from app.worker.job_processing import (
    ANALYSIS_PLAN_STEPS,
    AI_EXPLANATION_STEPS,
    ASK_AI_STEPS,
    CHART_REQUEST_STEPS,
    CLEAN_VERSION_EXPORT_STEPS,
    COMBINED_MANAGER_REPORT_PDF_STEPS,
    CLEANING_PLAN_STEPS,
    DATA_UNDERSTANDING_STEPS,
    EVIDENCE_PDF_STEPS,
    FILTER_PREVIEW_STEPS,
    LOW_RISK_CLEANING_STEPS,
    MANAGER_REPORT_DRAFT_STEPS,
    MANAGER_REPORT_PDF_STEPS,
    MASTER_DATASET_PLAN_STEPS,
    PROJECT_EXPORT_PACKAGE_STEPS,
    PROJECT_AGENTIC_ANALYSIS_STEPS,
    SINGLE_AGENTIC_ANALYSIS_STEPS,
    SOURCE_CLEAN_OUTPUT_EXPORT_STEPS,
    SOURCE_GROUP_OUTPUT_EXPORT_STEPS,
    SUGGESTED_QUESTIONS_STEPS,
    AIExplanationProcessingHandler,
    AnalysisPlanProcessingHandler,
    AskAIProcessingHandler,
    ChartRequestProcessingHandler,
    CleanVersionExportProcessingHandler,
    CleaningPlanProcessingHandler,
    CombinedManagerReportPdfProcessingHandler,
    DataUnderstandingProcessingHandler,
    DurableWorkerHandler,
    EvidencePdfProcessingHandler,
    FilterPreviewProcessingHandler,
    LowRiskCleaningProcessingHandler,
    ManagerReportDraftProcessingHandler,
    ManagerReportPdfProcessingHandler,
    MasterDatasetPlanProcessingHandler,
    ProjectExportPackageProcessingHandler,
    ProjectAgenticAnalysisProcessingHandler,
    SingleAgenticAnalysisProcessingHandler,
    SourceCleanOutputExportProcessingHandler,
    SourceGroupOutputExportProcessingHandler,
    SuggestedQuestionsProcessingHandler,
)
from app.services.storage import build_object_storage


LOGGER = logging.getLogger("truven.worker.recovery")


DURABLE_STEP_GROUPS = (
    ("project-import", PROJECT_IMPORT_STEPS),
    ("data-understanding", DATA_UNDERSTANDING_STEPS),
    ("analysis-plan", ANALYSIS_PLAN_STEPS),
    ("clean-version-export", CLEAN_VERSION_EXPORT_STEPS),
    ("cleaning-plan", CLEANING_PLAN_STEPS),
    ("cleaning-apply", LOW_RISK_CLEANING_STEPS),
    ("filter-preview", FILTER_PREVIEW_STEPS),
    ("master-dataset-plan", MASTER_DATASET_PLAN_STEPS),
    ("suggested-questions", SUGGESTED_QUESTIONS_STEPS),
    ("chart-request", CHART_REQUEST_STEPS),
    ("single-agentic-analysis", SINGLE_AGENTIC_ANALYSIS_STEPS),
    ("project-agentic-analysis", PROJECT_AGENTIC_ANALYSIS_STEPS),
    ("ai-explanation", AI_EXPLANATION_STEPS),
    ("ask-ai", ASK_AI_STEPS),
    ("manager-report-draft", MANAGER_REPORT_DRAFT_STEPS),
    ("combined-manager-report-pdf", COMBINED_MANAGER_REPORT_PDF_STEPS),
    ("manager-report-pdf", MANAGER_REPORT_PDF_STEPS),
    ("evidence-pdf", EVIDENCE_PDF_STEPS),
    ("project-export-package", PROJECT_EXPORT_PACKAGE_STEPS),
    ("source-clean-output-export", SOURCE_CLEAN_OUTPUT_EXPORT_STEPS),
    ("source-group-output-export", SOURCE_GROUP_OUTPUT_EXPORT_STEPS),
)


def registered_workflow_steps(step_groups=DURABLE_STEP_GROUPS) -> tuple[str, ...]:
    owners = {"import": "raw-import"}
    kinds = set()
    ordered_steps = ["import"]
    for kind, steps in step_groups:
        if not kind or kind in kinds:
            raise ValueError("Durable worker kind must be unique: {0}".format(kind))
        if not steps:
            raise ValueError("Durable worker kind has no workflow steps: {0}".format(kind))
        kinds.add(kind)
        for step in sorted(steps):
            if step in owners:
                raise ValueError(
                    "Durable workflow step {0} is owned by both {1} and {2}".format(step, owners[step], kind)
                )
            owners[step] = kind
            ordered_steps.append(step)
    return tuple(ordered_steps)


def build_durable_handler_map(durable_import, handlers_by_kind, step_groups=DURABLE_STEP_GROUPS):
    expected_kinds = {kind for kind, _steps in step_groups}
    provided_kinds = set(handlers_by_kind)
    missing = sorted(expected_kinds - provided_kinds)
    unknown = sorted(provided_kinds - expected_kinds)
    if missing or unknown:
        raise ValueError("Durable worker handlers do not match registry; missing={0}, unknown={1}".format(missing, unknown))
    registered_workflow_steps(step_groups)
    handlers_by_step = {"import": durable_import}
    for kind, steps in step_groups:
        for step in sorted(steps):
            handlers_by_step[step] = handlers_by_kind[kind]
    return handlers_by_step


WORKFLOW_STEPS = registered_workflow_steps()


def enqueue_recoverable_jobs(workflows, queue, heartbeat=None) -> bool:
    current_step = ""
    try:
        for current_step in WORKFLOW_STEPS:
            if heartbeat is not None:
                heartbeat()
            workflows.recover_stale_running(current_step=current_step)
            for job in workflows.list_queued(current_step=current_step):
                queue.enqueue(job.id)
                if heartbeat is not None:
                    heartbeat()
    except Exception as error:
        LOGGER.warning(
            "workflow_recovery_sweep_failed",
            extra={
                "current_step": current_step,
                "error_type": type(error).__name__,
            },
        )
        return False
    return True


def install_shutdown_handlers(stop_event: Event, register=register_signal) -> None:
    def request_shutdown(_signum, _frame) -> None:
        stop_event.set()

    register(SIGTERM, request_shutdown)
    register(SIGINT, request_shutdown)


def run_worker_loop(
    runner,
    queue,
    workflows,
    handler,
    lease_owner: str,
    lease_seconds: float,
    stop_event: Event,
    poll_seconds: float,
    recovery_interval: float,
    clock=monotonic,
    heartbeat=None,
) -> None:
    next_recovery = clock() + recovery_interval
    while not stop_event.is_set():
        if heartbeat is not None:
            heartbeat()
        if clock() >= next_recovery:
            enqueue_recoverable_jobs(workflows, queue, heartbeat=heartbeat)
            next_recovery = clock() + recovery_interval
        if stop_event.is_set():
            break
        processed = runner.process_one_from_queue(queue, workflows, handler, lease_owner, lease_seconds)
        if processed is None:
            stop_event.wait(poll_seconds)


def main() -> None:
    stop_event = Event()
    install_shutdown_handlers(stop_event)
    settings = load_settings()
    if not (settings.database_url and settings.redis_url):
        print("Truven worker requires DATABASE_URL and REDIS_URL; no local queue configured.")
        return
    engine = create_database_engine(settings.database_url)
    workflows = PostgresWorkflowRepository(engine)
    imports = PostgresImportRepository(engine)
    datasets = PostgresDatasetRepository(engine)
    queue = RedisJobQueue(settings.redis_url)
    storage = build_object_storage(settings)
    from app import main as api_main
    project_jobs = PostgresAnalysisJobProjectRepository(engine)
    durable_import = ImportProcessingHandler(imports, storage, datasets)
    project_import = ProjectImportProcessingHandler(
        storage,
        project_jobs,
        api_main.project_import_job_input,
        lambda workspace_id, project_id, filename, content, record, job: api_main.execute_import_background(
            workspace_id, project_id, filename, content, record, workflows, job
        ),
        api_main.save_import_job_result,
    )
    data_understanding = DataUnderstandingProcessingHandler(
        project_jobs,
        api_main.data_understanding_job_input,
        lambda workspace_id, project_id, dataset_id, job: api_main.perform_data_understanding_job(
            workspace_id, project_id, dataset_id, workflows, job
        ),
    )
    analysis_plan = AnalysisPlanProcessingHandler(
        project_jobs,
        api_main.analysis_plan_job_input,
        lambda workspace_id, project_id, dataset_id, job: api_main.perform_project_analysis_plan_job(
            workspace_id, project_id, dataset_id, workflows, job
        ),
    )
    clean_version_export = CleanVersionExportProcessingHandler(
        project_jobs,
        api_main.clean_version_export_job_input,
        lambda workspace_id, project_id, dataset_version_id, export_type, name, job: api_main.perform_clean_version_export_job(
            workspace_id, project_id, dataset_version_id, export_type, name, workflows, job
        ),
    )
    cleaning_plan = CleaningPlanProcessingHandler(
        project_jobs,
        api_main.cleaning_plan_job_input,
        lambda workspace_id, project_id, dataset_id, job: api_main.perform_project_cleaning_plan_job(
            workspace_id, project_id, dataset_id, workflows, job
        ),
    )
    low_risk_cleaning = LowRiskCleaningProcessingHandler(
        project_jobs,
        api_main.low_risk_cleaning_job_input,
        lambda workspace_id, project_id, dataset_id, job: api_main.perform_low_risk_cleaning_plan_job(
            workspace_id, project_id, dataset_id, workflows, job
        ),
    )
    filter_preview = FilterPreviewProcessingHandler(
        project_jobs,
        api_main.filter_preview_job_input,
        lambda workspace_id, project_id, dataset_id, request_text, job: api_main.perform_project_filter_preview_job(
            workspace_id, project_id, dataset_id, request_text, workflows, job
        ),
    )
    master_dataset_plan = MasterDatasetPlanProcessingHandler(
        project_jobs,
        api_main.master_dataset_plan_job_input,
        lambda workspace_id, project_id, job: api_main.perform_master_dataset_plan_job(
            workspace_id, project_id, workflows, job
        ),
    )
    suggested_questions = SuggestedQuestionsProcessingHandler(
        project_jobs,
        api_main.suggested_questions_job_input,
        lambda workspace_id, project_id, analysis_job_id, job: api_main.perform_agentic_suggested_questions_job(
            workspace_id, project_id, analysis_job_id, workflows, job
        ),
    )
    chart_request = ChartRequestProcessingHandler(
        project_jobs,
        api_main.chart_request_job_input,
        lambda workspace_id, project_id, analysis_job_id, request_text, job: api_main.perform_agentic_chart_request_job(
            workspace_id, project_id, analysis_job_id, request_text, workflows, job
        ),
    )
    tool_runs = PostgresToolRunRepository(engine)
    single_agentic_analysis = SingleAgenticAnalysisProcessingHandler(
        project_jobs,
        api_main.single_agentic_analysis_job_input,
        lambda workspace_id, project_id, dataset_id, request, job: api_main.perform_project_agentic_analysis_job(
            workspace_id,
            project_id,
            api_main.company_project_repository().get_project(workspace_id, project_id),
            api_main.load_project_dataset(workspace_id, project_id, dataset_id),
            request,
            workflows,
            tool_runs,
            job,
        ),
    )
    project_agentic_analysis = ProjectAgenticAnalysisProcessingHandler(
        project_jobs,
        api_main.project_agentic_analysis_job_input,
        lambda workspace_id, project_id, job: api_main.perform_all_project_agentic_analysis_job(
            workspace_id,
            project_id,
            api_main.company_project_repository().get_project(workspace_id, project_id),
            workflows,
            job,
        ),
    )
    ai_explanation = AIExplanationProcessingHandler(
        project_jobs,
        api_main.ai_explanation_job_input,
        lambda workspace_id, project_id, insight_id, job: api_main.perform_ai_explanation_job(
            workspace_id, project_id, insight_id, workflows, job
        ),
    )
    ask_ai = AskAIProcessingHandler(
        project_jobs,
        api_main.ask_ai_job_input,
        lambda workspace_id, project_id, request, job: api_main.perform_ask_ai_job(
            workspace_id, project_id, request, workflows, job
        ),
    )
    manager_report_draft = ManagerReportDraftProcessingHandler(
        project_jobs,
        api_main.manager_report_draft_job_input,
        lambda workspace_id, project_id, insight_ids, job: api_main.perform_combined_manager_report_draft_job(
            workspace_id, project_id, insight_ids, workflows, job
        ),
    )
    combined_manager_report_pdf = CombinedManagerReportPdfProcessingHandler(
        project_jobs,
        api_main.combined_manager_report_pdf_job_input,
        lambda workspace_id, project_id, insight_ids, name, job: api_main.perform_combined_manager_report_pdf_job(
            workspace_id, project_id, insight_ids, name, workflows, job
        ),
    )
    manager_report_pdf = ManagerReportPdfProcessingHandler(
        project_jobs,
        api_main.manager_report_pdf_job_input,
        lambda workspace_id, project_id, insight_id, name, job: api_main.perform_manager_report_pdf_job(
            workspace_id, project_id, insight_id, name, workflows, job
        ),
    )
    evidence_pdf = EvidencePdfProcessingHandler(
        project_jobs,
        api_main.evidence_pdf_job_input,
        lambda workspace_id, project_id, name, evidence, job: api_main.perform_evidence_pdf_export_job(
            workspace_id, project_id, name, evidence, workflows, job
        ),
    )
    project_export_package = ProjectExportPackageProcessingHandler(
        project_jobs,
        api_main.project_export_package_job_input,
        lambda workspace_id, project_id, name, job: api_main.perform_project_export_package_job(
            workspace_id, project_id, name, workflows, job
        ),
    )
    source_clean_output_export = SourceCleanOutputExportProcessingHandler(
        project_jobs,
        api_main.source_clean_output_export_job_input,
        lambda workspace_id, project_id, dataset_id, export_type, name, job: api_main.perform_source_clean_output_export_job(
            workspace_id, project_id, dataset_id, export_type, name, workflows, job
        ),
    )
    source_group_output_export = SourceGroupOutputExportProcessingHandler(
        project_jobs,
        api_main.source_group_output_export_job_input,
        lambda workspace_id, project_id, source_type, export_type, name, job: api_main.perform_project_source_group_output_export_job(
            workspace_id, project_id, source_type, export_type, name, workflows, job
        ),
    )
    handlers_by_step = build_durable_handler_map(
        durable_import,
        {
            "project-import": project_import,
            "data-understanding": data_understanding,
            "analysis-plan": analysis_plan,
            "clean-version-export": clean_version_export,
            "cleaning-plan": cleaning_plan,
            "cleaning-apply": low_risk_cleaning,
            "filter-preview": filter_preview,
            "master-dataset-plan": master_dataset_plan,
            "suggested-questions": suggested_questions,
            "chart-request": chart_request,
            "single-agentic-analysis": single_agentic_analysis,
            "project-agentic-analysis": project_agentic_analysis,
            "ai-explanation": ai_explanation,
            "ask-ai": ask_ai,
            "manager-report-draft": manager_report_draft,
            "combined-manager-report-pdf": combined_manager_report_pdf,
            "manager-report-pdf": manager_report_pdf,
            "evidence-pdf": evidence_pdf,
            "project-export-package": project_export_package,
            "source-clean-output-export": source_clean_output_export,
            "source-group-output-export": source_group_output_export,
        },
    )
    handler = DurableWorkerHandler(handlers_by_step)
    lease_owner = "worker-{0}".format(uuid4().hex)
    lease_seconds = float(getenv("TRUVEN_WORKER_LEASE_SECONDS", "60"))
    recovery_interval = max(1.0, lease_seconds / 2)
    health_path = getenv("TRUVEN_WORKER_HEALTH_PATH", DEFAULT_HEALTH_PATH)
    heartbeat = lambda: mark_worker_heartbeat(health_path)
    enqueue_recoverable_jobs(workflows, queue, heartbeat=heartbeat)
    runner = WorkerRunner(None, heartbeat=heartbeat)
    print("Truven durable worker started; Redis queue consumer is active.")
    run_worker_loop(
        runner,
        queue,
        workflows,
        handler,
        lease_owner,
        lease_seconds,
        stop_event,
        float(getenv("TRUVEN_WORKER_POLL_SECONDS", "0.25")),
        recovery_interval,
        heartbeat=heartbeat,
    )
    print("Truven durable worker stopped.")


if __name__ == "__main__":
    main()
