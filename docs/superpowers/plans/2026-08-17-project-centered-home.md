# Project-Centered Home Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the selected project the persistent context for all workspace features and provide a usable, durable project lifecycle from creation through archive.

**Architecture:** The backend will expose a company-scoped project summary with durable project status and aggregate counts from existing project-scoped records. The frontend will use that summary as the home-page source of truth, persist the selected company/project locally, and pass the selected project ID into every feature route.

**Tech Stack:** FastAPI, SQLAlchemy/PostgreSQL, Python 3.9, React, TypeScript, Vite, Vitest, pytest.

## Global Constraints

- Do not show fabricated data, insights, counts, dates, or analysis results.
- All datasets, insights, reports, and reviews remain scoped by `workspace_id` and `project_id`.
- Use relative `/api` URLs in the frontend.
- Python type annotations must remain compatible with Python 3.9.

---

### Task 1: Durable project lifecycle and summary API

**Files:**
- Modify: `backend/app/models/companies.py`
- Modify: `backend/app/main.py`
- Modify: `backend/tests/test_company_projects.py`

**Interfaces:**
- Produces `PATCH /api/workspaces/{workspace_id}/projects/{project_id}` accepting `{ "status": "ACTIVE" | "ARCHIVED" }`.
- Extends project list payload with `dataset_count`, `insight_count`, `review_count`, `report_count`, `last_activity_at`, and a derived `workspace_status`.

- [ ] Write API tests for aggregate counts, last activity, archive/unarchive, and workspace isolation.
- [ ] Run the focused test and verify failure before implementation.
- [ ] Implement repository updates and aggregate payload construction for both memory and PostgreSQL repositories.
- [ ] Run the focused test and verify success.

### Task 2: Project summary client and persisted selection

**Files:**
- Modify: `frontend/src/features/projects/companyApi.ts`
- Modify: `frontend/src/features/projects/companyApi.test.ts`
- Create: `frontend/src/features/projects/projectContext.ts`
- Create: `frontend/src/features/projects/projectContext.test.ts`

**Interfaces:**
- `ProjectSummary` includes backend aggregate fields.
- `loadProjectContext()` and `saveProjectContext()` store only `{ companyId, projectId }` in browser storage.
- `updateProjectStatus(workspaceId, projectId, status)` calls the lifecycle API.

- [ ] Write failing tests for payload mapping, status update, and persisted context validation.
- [ ] Implement the minimal API adapter and storage helper.
- [ ] Run the focused Vitest suites.

### Task 3: Project-centered home and creation flow

**Files:**
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/App.test.tsx`
- Modify: `frontend/src/styles.css`

**Interfaces:**
- Home displays only projects for `selectedCompany` under the heading `{company.name} projeleri`.
- A single `+ Yeni proje oluştur` button opens a dialog using the already-selected company.
- The dialog asks for project name, optional objective, and an explicit `Veriyi daha sonra ekle` choice.

- [ ] Write failing render tests for the one-project-list home, selected state, empty state, and single project-create trigger.
- [ ] Implement the dialog and remove duplicated hero/dropzone calls to action.
- [ ] Implement project cards with real counts, last activity, and explicit status.
- [ ] Run frontend tests and build.

### Task 4: Project actions and project-aware overview

**Files:**
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/features/insights/InsightWorkspace.tsx`
- Modify: `frontend/src/features/review/DataHubReview.tsx`
- Modify: `frontend/src/features/reports/Reports.tsx`
- Modify: associated Vitest files

**Interfaces:**
- Selecting a project updates the breadcrumb and every feature receives its project ID.
- Home shows up to three real insights from the selected project, or a correct empty state.
- Archive/unarchive is a reversible project action; archived projects are hidden by default and available through the project-status filter.

- [ ] Write failing tests for selected-project empty states and archive filters.
- [ ] Wire project selection into all four feature surfaces and render only selected-project summaries.
- [ ] Add search and status filter controls with accessible labels.
- [ ] Run frontend tests and build.

### Task 5: End-to-end verification

**Files:**
- Modify: `backend/tests/test_company_projects.py`
- Modify: `frontend/src/App.test.tsx`

- [ ] Seed two companies and several projects through the API; verify records never cross company/project boundaries.
- [ ] Verify archive/unarchive and summary aggregation with backend pytest.
- [ ] Verify create/select/archive/filter flow in the local browser, using only test data.
- [ ] Run `PYTHONPATH=backend python3 -m pytest backend/tests -q`.
- [ ] Run `npm test && npm run build` from `frontend/`.
