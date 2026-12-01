# Multi-Format Project Sources Design

## Goal

Allow a selected project to accept structured spreadsheets and document/image sources without breaking the existing project-scoped dataset, worker, insight, report, and decision flows.

## Source categories

| Category | Formats | Durable result | Existing flow |
|---|---|---|---|
| Structured | CSV, XLSX, JSON | One tabular dataset per CSV/JSON document or non-empty XLSX worksheet | Preview, quality, clean version, deterministic analysis, insights and exports |
| Document | PDF | A project-scoped document source plus extracted text blocks | Source preview and evidence-only AI context; no fabricated numeric insight |
| Visual document | PNG, JPG, JPEG | A project-scoped image source plus OCR text blocks and extraction confidence | Source preview and evidence-only AI context; low-confidence output is reviewable |

## Architecture

`SourceAdapter` is the internal boundary from an uploaded immutable file to one or more `ParsedSource` values. A parsed structured source yields headers and rows; a document source yields page/block text plus extraction metadata. The upload endpoint persists the raw file first, records source type and metadata, and queues each parsed source through the existing durable workflow.

Structured-source worker jobs continue through profile, quality and clean-version creation. Document-source jobs persist extraction metadata and complete without running duplicate-removal thresholds designed for tabular rows. Every record remains linked to its raw source, dataset/version, workspace and selected project.

## User flow

The existing New Analysis page exposes a single file picker and drop zone for `.csv`, `.xlsx`, `.json`, `.pdf`, `.png`, `.jpg`, and `.jpeg`. Copy groups them as tables, documents and images; an icon and queue status identify each selected item. Macro-enabled Excel remains rejected. Multi-sheet workbooks produce separate named dataset entries, for example `Satış raporu · Ağustos` and `Satış raporu · Kampanyalar`.

Data Hub uses the selected project context unchanged. Structured datasets render their table preview. Document/image sources render their extracted text preview and source type. Existing numeric insight controls only activate where a structured dataset can support them; document/image content is available only to evidence-constrained AI explanation/question flows after a verified evidence package exists.

## Safety and limits

- Raw files are immutable and stored before background processing.
- Existing 50 MB input limit applies to every format; XLSX has at most 15 worksheets.
- `.xlsm` remains blocked.
- PDF parsing is local and text-only; embedded executable content is never run.
- OCR is local. Raw binary image/PDF content is never sent to the external LLM.
- Extracted document/OCR text carries source type, page/image position, and confidence. Low confidence produces review guidance rather than invented structured data.
- User-visible failures contain a classified error code and recovery copy, never an exception message.

## Dependencies

- `openpyxl` is already present for XLSX.
- Add `pypdf` for local PDF text extraction.
- Add `Pillow`, `pytesseract`, and OS package `tesseract-ocr` for local image OCR.

## Verification

Each source category has parser tests, durable worker tests and API/UI tests. The final pass uploads fixture CSV, XLSX with multiple worksheets, JSON, text PDF and text image to one project; verifies their project-only listing and previews; then switches projects to verify isolation. Existing AI, report and CSV workflows are regression-tested unchanged.
