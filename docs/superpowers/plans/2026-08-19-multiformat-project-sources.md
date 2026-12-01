# Multi-Format Project Sources Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add project-scoped CSV, XLSX, JSON, PDF and image sources that are genuinely parsed, processed and previewed.

**Architecture:** Introduce source adapters that return structured datasets or document text blocks. Preserve raw files and project scope in the existing durable import workflow; only structured sources enter the existing clean/analysis path.

**Tech Stack:** FastAPI, PostgreSQL, Redis worker, S3-compatible storage, React/TypeScript/Vitest, openpyxl, pypdf, Pillow and Tesseract OCR.

**Spec:** `docs/superpowers/specs/2026-08-19-multiformat-project-sources-design.md`

## Global Constraints

- Every source, derived dataset, extraction and error is constrained to the active project.
- Raw source files are immutable; no raw PDF/image/binary is sent to the external LLM.
- Supported formats are CSV, XLSX, JSON, PDF, PNG, JPG and JPEG; `.xlsm` remains rejected.
- All format-specific failures use classified codes and Turkish recovery copy.
- A task does not advance until its focused tests pass.

---

### Task 1: Structured source adapter and XLSX/JSON parsing

**Files:**
- Create: `backend/app/parsers/source_adapter.py`
- Modify: `backend/app/parsers/xlsx_parser.py`
- Modify: `backend/app/services/data_engine.py`
- Modify: `backend/tests/test_parsers.py`

**Interfaces:**
- Produces `parse_structured_sources(filename: str, content: bytes, workspace_id: str) -> list[Dataset]`.
- One XLSX worksheet becomes a dataset named `<workbook stem> · <worksheet name>`.

- [x] Write parser tests for JSON and a two-sheet XLSX.
- [x] Run `python3 -m pytest backend/tests/test_parsers.py -q` and confirm the new assertions fail.
- [x] Implement the adapter with CSV delegation, UTF-8 JSON object/list validation, and read-only XLSX conversion.
- [x] Re-run `python3 -m pytest backend/tests/test_parsers.py -q` and confirm pass.

### Task 2: Durable multi-dataset structured import

**Files:**
- Modify: `backend/app/main.py`
- Modify: `backend/app/services/import_dispatch.py`
- Modify: `backend/app/worker/import_processing.py`
- Modify: `backend/tests/test_company_projects.py`
- Modify: `frontend/src/features/import/importApi.ts`
- Modify: `frontend/src/features/import/NewAnalysis.tsx`
- Modify: `frontend/src/features/import/NewAnalysis.test.tsx`

**Interfaces:**
- `POST /api/imports` returns `datasets: list[...]` for source adapters that produce more than one dataset and retains the singular compatibility payload for one dataset.
- `submitImport` returns `ImportSubmission[]`.

- [x] Add API/UI tests proving a two-sheet workbook is accepted and each derived dataset belongs only to the selected project.
- [x] Run focused tests and confirm failure.
- [x] Record immutable raw source once, dispatch one durable job per derived raw version, and show all accepted items in the queue.
- [x] Run focused API/frontend tests and confirm pass.

### Task 3: PDF source extraction

**Files:**
- Create: `backend/app/parsers/pdf_parser.py`
- Modify: `requirements.txt`
- Modify: `backend/app/main.py`
- Modify: `backend/app/worker/import_processing.py`
- Modify: `backend/tests/test_parsers.py`
- Modify: `backend/tests/test_import_processing.py`

**Interfaces:**
- Produces local `extract_pdf_text(content: bytes) -> list[dict[str, str]]` rows with `page` and `text`.

- [x] Add a text-PDF fixture and a failing extraction test.
- [x] Add `pypdf`; parse pages locally with an empty-text safe result.
- [x] Persist PDF extraction metadata and complete document jobs without tabular cleaning.
- [x] Run focused parser/worker tests and confirm pass.

### Task 4: Image OCR source extraction

**Files:**
- Create: `backend/app/parsers/image_parser.py`
- Modify: `requirements.txt`
- Modify: `backend/Dockerfile`
- Modify: `backend/app/main.py`
- Modify: `backend/app/worker/import_processing.py`
- Modify: `backend/tests/test_parsers.py`

**Interfaces:**
- Produces `extract_image_text(content: bytes) -> dict` with `text`, `confidence`, `width`, and `height`.

- [x] Add image fixture and failing OCR/parser contract test.
- [x] Add Tesseract/Pillow dependencies and local OCR implementation.
- [x] Persist extraction confidence; low-confidence output is marked for review rather than treated as a numeric table.
- [x] Run focused parser/worker tests and confirm pass.

### Task 5: Source-aware UI previews and recovery copy

**Files:**
- Modify: `frontend/src/features/import/NewAnalysis.tsx`
- Modify: `frontend/src/features/review/DataHubReview.tsx`
- Modify: `frontend/src/styles.css`
- Modify: `frontend/src/features/import/NewAnalysis.test.tsx`
- Modify: `frontend/src/features/review/DataHubReview.test.tsx`

- [x] Add failing UI tests for all allowed extensions and source-type-specific status copy.
- [x] Show category-aware picker copy and queue icons; do not advertise unsupported sources.
- [x] Render document/image extraction preview safely in Data Hub.
- [x] Run focused frontend tests and confirm pass.

### Task 6: Full end-to-end verification

**Files:**
- Create: `backend/tests/test_multiformat_project_e2e.py`
- Modify: `docs/RELEASE_GATE.md`

- [x] Add an end-to-end fixture scenario covering CSV, XLSX, JSON, PDF and image uploads under one project.
- [x] Verify project isolation by switching to a second project with no sources.
- [x] Run backend suite, frontend suite, production build and Docker durable test suite.
- [x] Rebuild local services and manually verify each source preview, existing AI flow, report download and retry behavior.
