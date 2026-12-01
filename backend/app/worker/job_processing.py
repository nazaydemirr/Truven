from app.core.errors import ErrorCode, TruvenError


ANALYSIS_PLAN_STEPS = {"analysis-plan-planning", "analysis-plan-profile"}
AI_EXPLANATION_STEPS = {"ai-explanation-planning", "ai-explanation-generating"}
ASK_AI_STEPS = {"ask-ai-planning", "ask-ai-answering"}
CHART_REQUEST_STEPS = {"chart-request-planning", "chart-request-rendering"}
CLEAN_VERSION_EXPORT_STEPS = {"clean-export-planning", "clean-export-rendering"}
COMBINED_MANAGER_REPORT_PDF_STEPS = {"combined-manager-report-planning", "combined-manager-report-rendering"}
CLEANING_PLAN_STEPS = {"cleaning-plan-planning", "cleaning-plan-fields"}
DATA_UNDERSTANDING_STEPS = {"data-understanding-planning", "data-understanding-fields"}
EVIDENCE_PDF_STEPS = {"evidence-pdf-planning", "evidence-pdf-rendering"}
FILTER_PREVIEW_STEPS = {"filter-preview-planning", "filter-preview-matching"}
LOW_RISK_CLEANING_STEPS = {"cleaning-planning", "cleaning-apply", "cleaning-version"}
MASTER_DATASET_PLAN_STEPS = {"master-dataset-planning", "master-dataset-plan-review"}
MANAGER_REPORT_DRAFT_STEPS = {"manager-report-draft-planning", "manager-report-draft-writing"}
MANAGER_REPORT_PDF_STEPS = {"manager-report-planning", "manager-report-rendering"}
PROJECT_EXPORT_PACKAGE_STEPS = {"export-package-planning", "export-package-building"}
PROJECT_AGENTIC_ANALYSIS_STEPS = {"project-analysis-planning", "project-analysis-sources", "project-analysis-evidence"}
SINGLE_AGENTIC_ANALYSIS_STEPS = {"analysis-query", "analysis-planning", "analysis-tools", "analysis-evidence"}
SOURCE_CLEAN_OUTPUT_EXPORT_STEPS = {"source-output-export-planning", "source-output-export-rendering"}
SOURCE_GROUP_OUTPUT_EXPORT_STEPS = {"source-group-export-planning", "source-group-export-rendering"}
SUGGESTED_QUESTIONS_STEPS = {"suggested-questions-planning", "suggested-questions-generating"}


class AnalysisPlanProcessingHandler:
    def __init__(self, project_jobs, resolve_dataset_id, execute):
        self._project_jobs = project_jobs
        self._resolve_dataset_id = resolve_dataset_id
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            dataset_id = self._resolve_dataset_id(job, project_id)
            if dataset_id is None:
                raise ValueError("Analysis plan input is missing or invalid")
            self._execute(job.workspace_id, project_id, dataset_id, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Analysis plan input is no longer available") from exc


class AIExplanationProcessingHandler:
    def __init__(self, project_jobs, resolve_insight_id, execute):
        self._project_jobs = project_jobs
        self._resolve_insight_id = resolve_insight_id
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            insight_id = self._resolve_insight_id(job, project_id)
            if insight_id is None:
                raise ValueError("AI explanation input is missing or invalid")
            self._execute(job.workspace_id, project_id, insight_id, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "AI explanation input is no longer available") from exc


class AskAIProcessingHandler:
    def __init__(self, project_jobs, resolve_request, execute):
        self._project_jobs = project_jobs
        self._resolve_request = resolve_request
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            request = self._resolve_request(job, project_id)
            if request is None:
                raise ValueError("Ask AI input is missing or invalid")
            self._execute(job.workspace_id, project_id, request, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Ask AI input is no longer available") from exc


class CleaningPlanProcessingHandler:
    def __init__(self, project_jobs, resolve_dataset_id, execute):
        self._project_jobs = project_jobs
        self._resolve_dataset_id = resolve_dataset_id
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            dataset_id = self._resolve_dataset_id(job, project_id)
            if dataset_id is None:
                raise ValueError("Cleaning plan input is missing or invalid")
            self._execute(job.workspace_id, project_id, dataset_id, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Cleaning plan input is no longer available") from exc


class CleanVersionExportProcessingHandler:
    def __init__(self, project_jobs, resolve_input, execute):
        self._project_jobs = project_jobs
        self._resolve_input = resolve_input
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            scoped_input = self._resolve_input(job, project_id)
            if scoped_input is None:
                raise ValueError("Clean version export input is missing or invalid")
            dataset_version_id, export_type, name = scoped_input
            self._execute(job.workspace_id, project_id, dataset_version_id, export_type, name, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Clean version export input is no longer available") from exc


class DataUnderstandingProcessingHandler:
    def __init__(self, project_jobs, resolve_dataset_id, execute):
        self._project_jobs = project_jobs
        self._resolve_dataset_id = resolve_dataset_id
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            dataset_id = self._resolve_dataset_id(job, project_id)
            if dataset_id is None:
                raise ValueError("Data understanding input is missing or invalid")
            self._execute(job.workspace_id, project_id, dataset_id, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Data understanding input is no longer available") from exc


class EvidencePdfProcessingHandler:
    def __init__(self, project_jobs, resolve_input, execute):
        self._project_jobs = project_jobs
        self._resolve_input = resolve_input
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            scoped_input = self._resolve_input(job, project_id)
            if scoped_input is None:
                raise ValueError("Evidence PDF input is missing or invalid")
            name, evidence = scoped_input
            self._execute(job.workspace_id, project_id, name, evidence, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Evidence PDF input is no longer available") from exc


class ProjectExportPackageProcessingHandler:
    def __init__(self, project_jobs, resolve_name, execute):
        self._project_jobs = project_jobs
        self._resolve_name = resolve_name
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            name = self._resolve_name(job, project_id)
            if name is None:
                raise ValueError("Project export package input is missing or invalid")
            self._execute(job.workspace_id, project_id, name, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Project export package input is no longer available") from exc


class SourceCleanOutputExportProcessingHandler:
    def __init__(self, project_jobs, resolve_input, execute):
        self._project_jobs = project_jobs
        self._resolve_input = resolve_input
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            scoped_input = self._resolve_input(job, project_id)
            if scoped_input is None:
                raise ValueError("Source clean output export input is missing or invalid")
            dataset_id, export_type, name = scoped_input
            self._execute(job.workspace_id, project_id, dataset_id, export_type, name, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Source clean output export input is no longer available") from exc


class SourceGroupOutputExportProcessingHandler:
    def __init__(self, project_jobs, resolve_input, execute):
        self._project_jobs = project_jobs
        self._resolve_input = resolve_input
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            scoped_input = self._resolve_input(job, project_id)
            if scoped_input is None:
                raise ValueError("Source group output export input is missing or invalid")
            source_type, export_type, name = scoped_input
            self._execute(job.workspace_id, project_id, source_type, export_type, name, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Source group output export input is no longer available") from exc


class LowRiskCleaningProcessingHandler:
    def __init__(self, project_jobs, resolve_dataset_id, execute):
        self._project_jobs = project_jobs
        self._resolve_dataset_id = resolve_dataset_id
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            dataset_id = self._resolve_dataset_id(job, project_id)
            if dataset_id is None:
                raise ValueError("Cleaning input is missing or invalid")
            self._execute(job.workspace_id, project_id, dataset_id, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Cleaning input is no longer available") from exc


class FilterPreviewProcessingHandler:
    def __init__(self, project_jobs, resolve_input, execute):
        self._project_jobs = project_jobs
        self._resolve_input = resolve_input
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            scoped_input = self._resolve_input(job, project_id)
            if scoped_input is None:
                raise ValueError("Filter preview input is missing or invalid")
            dataset_id, request_text = scoped_input
            self._execute(job.workspace_id, project_id, dataset_id, request_text, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Filter preview input is no longer available") from exc


class MasterDatasetPlanProcessingHandler:
    def __init__(self, project_jobs, validate_input, execute):
        self._project_jobs = project_jobs
        self._validate_input = validate_input
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            if not self._validate_input(job, project_id):
                raise ValueError("Master dataset plan input is missing or invalid")
            self._execute(job.workspace_id, project_id, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Master dataset plan input is no longer available") from exc


class ManagerReportDraftProcessingHandler:
    def __init__(self, project_jobs, resolve_insight_ids, execute):
        self._project_jobs = project_jobs
        self._resolve_insight_ids = resolve_insight_ids
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            insight_ids = self._resolve_insight_ids(job, project_id)
            if insight_ids is None:
                raise ValueError("Manager report draft input is missing or invalid")
            self._execute(job.workspace_id, project_id, insight_ids, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Manager report draft input is no longer available") from exc


class ManagerReportPdfProcessingHandler:
    def __init__(self, project_jobs, resolve_input, execute):
        self._project_jobs = project_jobs
        self._resolve_input = resolve_input
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            scoped_input = self._resolve_input(job, project_id)
            if scoped_input is None:
                raise ValueError("Manager report PDF input is missing or invalid")
            insight_id, name = scoped_input
            self._execute(job.workspace_id, project_id, insight_id, name, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Manager report PDF input is no longer available") from exc


class SuggestedQuestionsProcessingHandler:
    def __init__(self, project_jobs, resolve_analysis_job_id, execute):
        self._project_jobs = project_jobs
        self._resolve_analysis_job_id = resolve_analysis_job_id
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            analysis_job_id = self._resolve_analysis_job_id(job, project_id)
            if analysis_job_id is None:
                raise ValueError("Suggested questions input is missing or invalid")
            self._execute(job.workspace_id, project_id, analysis_job_id, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Suggested questions input is no longer available") from exc


class ChartRequestProcessingHandler:
    def __init__(self, project_jobs, resolve_input, execute):
        self._project_jobs = project_jobs
        self._resolve_input = resolve_input
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            scoped_input = self._resolve_input(job, project_id)
            if scoped_input is None:
                raise ValueError("Chart request input is missing or invalid")
            analysis_job_id, request_text = scoped_input
            self._execute(job.workspace_id, project_id, analysis_job_id, request_text, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Chart request input is no longer available") from exc


class CombinedManagerReportPdfProcessingHandler:
    def __init__(self, project_jobs, resolve_input, execute):
        self._project_jobs = project_jobs
        self._resolve_input = resolve_input
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            scoped_input = self._resolve_input(job, project_id)
            if scoped_input is None:
                raise ValueError("Combined manager report PDF input is missing or invalid")
            insight_ids, name = scoped_input
            self._execute(job.workspace_id, project_id, insight_ids, name, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Combined manager report PDF input is no longer available") from exc


class SingleAgenticAnalysisProcessingHandler:
    def __init__(self, project_jobs, resolve_input, execute):
        self._project_jobs = project_jobs
        self._resolve_input = resolve_input
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            scoped_input = self._resolve_input(job, project_id)
            if scoped_input is None:
                raise ValueError("Agentic analysis input is missing or invalid")
            dataset_id, request = scoped_input
            self._execute(job.workspace_id, project_id, dataset_id, request, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Agentic analysis input is no longer available") from exc


class ProjectAgenticAnalysisProcessingHandler:
    def __init__(self, project_jobs, validate_input, execute):
        self._project_jobs = project_jobs
        self._validate_input = validate_input
        self._execute = execute

    def __call__(self, job) -> None:
        try:
            project_id = self._project_jobs.project_id_for_job(job.id)
            if not self._validate_input(job, project_id):
                raise ValueError("Project analysis input is missing or invalid")
            self._execute(job.workspace_id, project_id, job)
        except (KeyError, StopIteration, ValueError) as exc:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Project analysis input is no longer available") from exc


class DurableWorkerHandler:
    def __init__(self, handlers_by_step):
        self._handlers_by_step = dict(handlers_by_step)

    def __call__(self, job) -> None:
        handler = self._handlers_by_step.get(job.current_step)
        if handler is None:
            raise ValueError("Unsupported durable worker step: {0}".format(job.current_step))
        handler(job)
