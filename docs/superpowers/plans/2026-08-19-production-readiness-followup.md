# Production Readiness Follow-up Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the imported-data workflow honest, durable across refreshes, and actionable when background processing fails.

**Architecture:** Keep raw dataset IDs and dataset-version IDs distinct in the frontend context. The API remains authoritative for project-scoped dataset selection and exposes safe workflow state/errors; the UI loads the latest available project dataset after refresh and renders a recoverable import state. The import UI advertises only file types handled by the current CSV pipeline.

**Tech Stack:** React/TypeScript/Vitest, FastAPI, PostgreSQL workflow records, Docker Compose, pytest.

**Spec:** Existing durable-workspace requirements and live UI findings recorded in this thread.

## Global Constraints

- All data, clean versions, quality records, reports, insights, and AI responses remain scoped to the selected project.
- No personal data or raw rows are sent to the external LLM.
- The frontend must not advertise unsupported file formats.
- Worker failures must surface safe user-facing recovery text and must not expose stack traces or credentials.

---

### Task 1: Honest import capability and resilient small valid datasets

**Files:**
- Modify: `frontend/src/features/import/NewAnalysis.tsx`
- Modify: `backend/app/services/data_engine.py`
- Modify: `backend/tests/test_import_processing.py`
- Test: `frontend/src/features/import/NewAnalysis.test.tsx`

- [x] Add a failing UI assertion that the import form advertises CSV only.
- [x] Verify a ten-row valid CSV creates a durable clean version.
- [x] Make CSV the only accepted/displayed first-release format and retain the ten-row cleaning threshold.
- [x] Run focused frontend/backend tests.

### Task 2: Durable selected-dataset context

**Files:**
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/features/review/DataHubReview.tsx`
- Modify: `frontend/src/features/projects/projectDatasetApi.ts`
- Test: `frontend/src/features/review/DataHubReview.test.tsx`

- [x] Add failing tests for resolving the newest project dataset and retaining separate dataset/version identities.
- [x] Add a project-scoped dataset-selection API payload when needed.
- [x] Restore the newest project dataset and its raw version in Data Hub after refresh; allow choosing another project dataset.
- [x] Run focused tests and a browser refresh check.

### Task 3: Safe import failure status and recovery

**Files:**
- Modify: `backend/app/models/workflow.py`
- Modify: `backend/app/worker/runner.py`
- Modify: `backend/app/main.py`
- Modify: `frontend/src/features/review/DataHubReview.tsx`
- Test: `backend/tests/test_worker_runner.py`, `frontend/src/features/review/DataHubReview.test.tsx`

- [x] Add failing tests that a failed job persists a safe error code and project reads expose it.
- [x] Persist only classified error codes from worker failures.
- [x] Return project dataset state including safe failure/retry guidance.
- [x] Render a clear failed-import panel with a retry action.
- [x] Run focused tests and one intentional synthetic failure.

### Task 4: Full regression and live UI verification

**Files:**
- Test: `backend/tests`, `frontend/src/**/*.test.tsx`

- [x] Run backend suite, frontend suite and production build.
- [x] Rebuild local API/worker services.
- [x] Verify refresh, upload, preview, insight, AI explanation, Ask AI, export and project isolation in the browser.
