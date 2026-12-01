from app import main


EXPECTED_RUNNERS = {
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


def test_retry_plan_registry_and_runner_mapping_stay_in_sync(monkeypatch):
    monkeypatch.setattr(
        main,
        "PROJECT_JOB_RETRY_RESOLVERS",
        (
            ("first", lambda _job, _project_id: None),
            ("second", lambda _job, _project_id: "payload"),
            ("third", lambda _job, _project_id: "later"),
        ),
    )

    plan = main.project_job_retry_plan(object(), "project")

    assert plan.kind == "second"
    assert plan.payload == "payload"
    assert set(main.PROJECT_JOB_RETRY_RUNNER_NAMES) == set(EXPECTED_RUNNERS)
    assert main.PROJECT_JOB_RETRY_RUNNER_NAMES == EXPECTED_RUNNERS


def test_every_retry_plan_builds_the_expected_background_runner(monkeypatch):
    class Projects:
        def get_project(self, _workspace_id, project_id):
            return {"id": project_id}

    monkeypatch.setattr(main, "PERSISTENT_COMPANY_PROJECTS", None)
    monkeypatch.setattr(main, "company_project_repository", lambda: Projects())
    monkeypatch.setattr(main, "load_project_dataset", lambda _workspace_id, _project_id, dataset_id: {"id": dataset_id})
    payloads = {
        "project-import": (
            main.ImportRecord("import", "workspace", "sales.csv", "0" * 64, 0, "raw/workspace/import/sales.csv", "2026-10-17T00:00:00+00:00"),
            b"",
        ),
        "ai-explanation": "insight",
        "ask-ai": object(),
        "manager-report-draft": ["insight"],
        "combined-manager-report-pdf": (["insight"], "report.pdf"),
        "manager-report-pdf": ("insight", "report.pdf"),
        "evidence-pdf": ("evidence.pdf", {"source": "dataset"}),
        "project-export-package": "project.zip",
        "clean-version-export": ("version", "CSV", "clean.csv"),
        "source-clean-output-export": ("dataset", "CSV", "source.csv"),
        "source-group-output-export": ("TABLE", "CSV", "tables.csv"),
        "data-understanding": "dataset",
        "analysis-plan": "dataset",
        "filter-preview": ("dataset", "Geliri 100 üzerinde göster"),
        "master-dataset-plan": True,
        "cleaning-plan": "dataset",
        "cleaning-apply": "dataset",
        "single-agentic-analysis": ("dataset", main.AnalysisRequest()),
        "project-agentic-analysis": True,
        "suggested-questions": "analysis-job",
        "chart-request": ("analysis-job", "Geliri grafikle göster"),
    }
    workflows = object()
    queued = object()

    for kind, payload in payloads.items():
        runner, args = main.project_job_retry_task(
            main.ProjectJobRetryPlan(kind, payload),
            "workspace",
            "project",
            workflows,
            queued,
        )

        assert runner.__name__ == EXPECTED_RUNNERS[kind]
        assert args[-1] is queued
