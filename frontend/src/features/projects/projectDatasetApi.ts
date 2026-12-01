export type ProjectDatasetSummary = { id: string; name: string; rawVersionId?: string; importState?: string; errorCode?: string };
export type ProjectDatasetPreview = { datasetId: string; columns: string[]; rows: Array<Record<string, string>>; rowCount: number };
export type ProjectSourceInventoryItem = {
  id: string;
  name: string;
  sourceType: "TABLE" | "DOCUMENT" | "IMAGE";
  sourceKind?: "TABLE" | "IMAGE_TABLE" | "FEEDBACK_IMAGE" | "DOCUMENT_TABLE" | "DOCUMENT_TEXT" | "UNREADABLE";
  readiness: "READY" | "REVIEW_REQUIRED";
  readinessReason: string;
  analysisParticipation?: "ELIGIBLE" | "VALIDATION_REQUIRED" | "UNAVAILABLE";
  participationReason?: string;
  nextAction?: string;
  ocrConfidence?: number;
  summary: { itemCount: number; fieldCount: number; qualityIssueCount: number };
  tableCandidate?: { state: "READY" | "REVIEW_REQUIRED" | "NOT_TABULAR"; reason: string; columnCount?: number; rowCount?: number; candidateCount?: number; columns?: string[]; rows?: Array<Record<string, string>>; sourceType?: string; confidence?: number };
};
export type ProjectTableCandidatePreview = { datasetId: string; state: "REVIEW_REQUIRED" | "NOT_AVAILABLE"; columns: string[]; rows: Array<Record<string, string>>; candidateIndex: number; candidateCount: number };
export type SourceCleanOutputPreview = { name: string; outputKind: "FEEDBACK_TEXT" | "FEEDBACK_RECORDS" | "DOCUMENT_TEXT"; columns: string[]; rows: Array<Record<string, string>>; rowCount: number; history: { sourceName: string; sourceType: "IMAGE" | "DOCUMENT"; outputKindLabel: string; rawItemCount: number; cleanRowCount: number }; fieldSuggestions: { state: "COMPLETED" | "FALLBACK"; fields: Array<{ name: string; semantic_type: string; confidence: number; reason: string; pii_risk: boolean }> } };
export type ProjectSourceGroupOutput = {
  sourceType: "IMAGE" | "TABLE" | "DOCUMENT";
  sourceCount: number;
  structuredSourceCount: number;
  columns: string[];
  rows: Array<Record<string, string>>;
  rowCount: number;
  excluded: Array<{ datasetId: string; name: string; reason: string }>;
};
export type ProjectSourceOutputExport = { id: string; name: string; exportType: string };
export type ProjectSourceOutputExportJobStart = { jobId: string; state: string; currentStep: string };
export type ProjectSourceOutputExportJobResult = ProjectSourceOutputExportJobStart & { result?: ProjectSourceOutputExport };
export type ProjectAnalysisResult = {
  jobId: string;
  state: "COMPLETED";
  planState?: "COMPLETED" | "FALLBACK";
  toolRuns: Array<{ id: string; toolName: string }>;
  skippedIntents: Array<{ intent: string; reason: string }>;
};
export type AnalysisPlan = { state: "COMPLETED" | "FALLBACK"; profile: { row_count: number; fields: Array<Record<string, unknown>> }; quality: Record<string, unknown>; tool_catalog: Array<Record<string, unknown>>; intents: Array<{ intent: string; fields: string[]; reason: string; priority: number }>; error_code?: string };
export type AnalysisPlanJobStart = { jobId: string; state: string; currentStep: string };
export type AnalysisPlanJobResult = AnalysisPlanJobStart & { result?: AnalysisPlan };
export type ProjectAnalysisJobStart = { jobId: string; state: string; currentStep: string; datasetIds?: string[]; createdAt?: string };
export type ProjectAnalysisJobResult = ProjectAnalysisJobStart & { toolRuns: ProjectAnalysisResult["toolRuns"]; skippedIntents: ProjectAnalysisResult["skippedIntents"] };
export type ProjectAllSourceAnalysis = { state: "COMPLETED" | "NO_ELIGIBLE_SOURCES"; items: Array<{ datasetId: string; name: string; state: "COMPLETED"; jobId: string; insightId?: string; toolRunCount: number; skippedIntents: ProjectAnalysisResult["skippedIntents"] }>; excluded: Array<{ datasetId: string; name: string; reason: string }> };
export type ProjectAllSourceAnalysisJobResult = ProjectAnalysisJobStart & { result: ProjectAllSourceAnalysis };
export type ProjectAllSourceAnalysisHistoryItem = ProjectAnalysisJobStart & { result?: ProjectAllSourceAnalysis };
export type ProjectForecast = {
  state: "READY" | "NOT_READY" | "NOT_AVAILABLE";
  message: string;
  eligibility?: { periodCount: number; usableRecordCount: number; unusableRecordCount: number; cadenceDays?: number };
  guidance?: { missing: string[]; nextSteps: string[] };
  forecast?: { prediction: number; lowerBound: number; upperBound: number; nextPeriod: string; validationMape: number; method: string; candidateMapes?: Record<string, number> };
};
export type AgenticInsightDraft = {
  title: string;
  summary: string;
  plainLanguage: { whatWeSaw: string; whyItMatters: string; nextStep: string };
  confidence: { score: number; label: string };
  evidence: { limitations: string[]; sourceScope?: { included: Array<{ datasetId: string; name: string }>; excluded: Array<{ datasetId: string; name: string; reason: string }>; relatedSources: Array<{ datasetId: string; name: string; context: Array<{ leftField: string; rightField: string; coverage: number }> }> } };
};
export type AgenticChartPlan = {
  state: "READY" | "TABLE_ONLY";
  chartType: "BAR" | "LINE" | null;
  title: string;
  description: string;
  reason: string;
  data: Array<{ label: string; value: number }>;
  table: { columns: string[]; rows: Array<Record<string, string | number>> };
  evidence: { analysisJobId: string; tool: string; scopeRowCount: number };
};
export type ChartViewRequestResult = { state: "READY" | "NEEDS_CLARIFICATION"; message: string; chartPlan: AgenticChartPlan | null };
export type ChartViewRequestJobStart = { jobId: string; state: string; currentStep: string };
export type ChartViewRequestJobResult = ChartViewRequestJobStart & { result?: ChartViewRequestResult };
export type SuggestedQuestionsJobStart = { jobId: string; state: string; currentStep: string };
export type SuggestedQuestionsJobResult = SuggestedQuestionsJobStart & { result?: string[] };
export type NaturalLanguageFilterPreview = { state: "READY" | "NEEDS_CLARIFICATION"; message: string; filters: Array<{ field: string; operator: string; value: string; label: string }>; matchingRowCount: number | null };
export type FilterPreviewJobStart = { jobId: string; state: string; currentStep: string };
export type FilterPreviewJobResult = FilterPreviewJobStart & { result?: NaturalLanguageFilterPreview };
export type ProjectCleaningSummary = { state: "COMPLETED" | "PENDING"; rawVersionId: string; rawRowCount: number; cleanVersionId?: string; cleanRowCount?: number; changes: Array<{ type: string; count: number; reasonCode: string }>; planSteps: Array<{ field: string; action: string; approvalRequired: boolean }> };
export type DataUnderstandingResult = { state: "COMPLETED" | "FALLBACK"; errorCode?: string; fields: Array<{ name: string; semantic_type: string; confidence: number; reason: string; pii_risk: boolean }> };
export type DataUnderstandingJobStart = { jobId: string; state: string; currentStep: string };
export type DataUnderstandingJobResult = DataUnderstandingJobStart & { result?: DataUnderstandingResult };
export type CleaningPlan = { state: "READY" | "READY_FOR_REVIEW"; steps: Array<{ field: string; action: string; risk: "LOW" | "MEDIUM" | "HIGH"; approval_required: boolean; reason: string }> };
export type CleaningPlanJobStart = { jobId: string; state: string; currentStep: string };
export type CleaningPlanJobResult = CleaningPlanJobStart & { result?: CleaningPlan };
export type CleanedVersionResult = { cleanVersionId: string; datasetId: string; rowCount: number; reused: boolean; history?: { raw_row_count: number; clean_row_count: number; changes: ProjectCleaningSummary["changes"] } };
export type CleaningApplyJobStart = { jobId: string; state: string; currentStep: string };
export type CleaningApplyJobResult = CleaningApplyJobStart & { result?: CleanedVersionResult };
export type MasterDatasetPlan = {
  state: "COMPLETED" | "FALLBACK" | "NO_ELIGIBLE_DATASETS";
  masterDatasetId?: string;
  recordGrain?: string;
  enrichments: Array<{ datasetId: string; leftKey: string; rightKey: string; columnsToAdd: string[]; reason: string; connection?: { status: "AUTO_APPROVED" | "REVIEW_REQUIRED"; coverage: number; cardinality: string } }>;
  deferredConnections: Array<{ datasetId: string; sourceName: string; reason: string; connection?: { status: "REVIEW_REQUIRED" | "NO_CANDIDATE"; coverage: number; cardinality: string } }>;
  summary: string;
  errorCode?: string;
};
export type MasterDatasetPlanJobStart = { jobId: string; state: string; currentStep: string };
export type MasterDatasetPlanJobResult = MasterDatasetPlanJobStart & { result?: MasterDatasetPlan };
type Fetcher = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;

export async function listProjectDatasets(workspaceId: string, projectId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ProjectDatasetSummary[]> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Proje veri setleri yüklenemedi.");
  return payload.items.map((item: { id: string; name: string; raw_version_id?: string; import_state?: string; error_code?: string }) => ({
    id: item.id,
    name: item.name,
    ...(item.raw_version_id ? { rawVersionId: item.raw_version_id } : {}),
    ...(item.import_state ? { importState: item.import_state } : {}),
    ...(item.error_code ? { errorCode: item.error_code } : {}),
  }));
}

export async function listProjectSourceInventory(workspaceId: string, projectId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ProjectSourceInventoryItem[]> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/source-inventory`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Kaynak envanteri yüklenemedi.");
  return payload.items.map((item: {
    id: string; name: string; source_type: "TABLE" | "DOCUMENT" | "IMAGE"; readiness: "READY" | "REVIEW_REQUIRED";
    source_kind: "TABLE" | "IMAGE_TABLE" | "FEEDBACK_IMAGE" | "DOCUMENT_TABLE" | "DOCUMENT_TEXT" | "UNREADABLE"; readiness_reason: string;
    analysis_participation: "ELIGIBLE" | "VALIDATION_REQUIRED" | "UNAVAILABLE"; participation_reason: string; next_action: string;
    ocr_confidence?: number; table_candidate?: { state: "READY" | "REVIEW_REQUIRED" | "NOT_TABULAR"; reason: string; column_count?: number; row_count?: number; candidate_count?: number; columns?: string[]; rows?: Array<Record<string, string>>; source_type?: string; confidence?: number }; summary: { item_count: number; field_count: number; quality_issue_count: number };
  }) => ({
    id: item.id,
    name: item.name,
    sourceType: item.source_type,
    sourceKind: item.source_kind,
    readiness: item.readiness,
    readinessReason: item.readiness_reason,
    analysisParticipation: item.analysis_participation,
    participationReason: item.participation_reason,
    nextAction: item.next_action,
    ...(item.ocr_confidence !== undefined ? { ocrConfidence: item.ocr_confidence } : {}),
    ...(item.table_candidate ? { tableCandidate: { state: item.table_candidate.state, reason: item.table_candidate.reason, ...(item.table_candidate.column_count !== undefined ? { columnCount: item.table_candidate.column_count } : {}), ...(item.table_candidate.row_count !== undefined ? { rowCount: item.table_candidate.row_count } : {}), ...(item.table_candidate.candidate_count !== undefined ? { candidateCount: item.table_candidate.candidate_count } : {}), ...(item.table_candidate.columns ? { columns: item.table_candidate.columns } : {}), ...(item.table_candidate.rows ? { rows: item.table_candidate.rows } : {}), ...(item.table_candidate.source_type ? { sourceType: item.table_candidate.source_type } : {}), ...(item.table_candidate.confidence !== undefined ? { confidence: item.table_candidate.confidence } : {}) } } : {}),
    summary: { itemCount: item.summary.item_count, fieldCount: item.summary.field_count, qualityIssueCount: item.summary.quality_issue_count },
  }));
}

export async function getProjectTableCandidatePreview(workspaceId: string, projectId: string, datasetId: string, candidateIndex = 1, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ProjectTableCandidatePreview> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/table-candidate/preview?candidate_index=${candidateIndex}`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Tablo önizlemesi yüklenemedi.");
  return { datasetId, state: payload.state, columns: payload.columns, rows: payload.rows, candidateIndex: payload.candidate_index ?? candidateIndex, candidateCount: payload.candidate_count ?? 1 };
}

export async function submitProjectTableCandidateReview(workspaceId: string, projectId: string, datasetId: string, candidateIndex = 1, fetcher: Fetcher = fetch): Promise<{ id: string }> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/table-candidate/review?candidate_index=${candidateIndex}`), { method: "POST" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Tablo incelemeye gönderilemedi.");
  return { id: payload.id };
}

export async function startProjectAnalysisPlanJob(workspaceId: string, projectId: string, datasetId: string, fetcher: Fetcher = fetch): Promise<AnalysisPlanJobStart> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/analysis-plan/jobs`), { method: "POST" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Analiz planı kuyruğa alınamadı.");
  return { jobId: payload.id, state: payload.state, currentStep: payload.current_step };
}

export async function getProjectAnalysisPlanJob(workspaceId: string, projectId: string, datasetId: string, jobId: string, fetcher: Fetcher = fetch): Promise<AnalysisPlanJobResult> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/analysis-plan/jobs/${encodeURIComponent(jobId)}`));
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Analiz planı işi yüklenemedi.");
  return {
    jobId: payload.id,
    state: payload.state,
    currentStep: payload.current_step,
    ...(payload.result ? { result: payload.result as AnalysisPlan } : {}),
  };
}

export async function previewProjectSourceCleanOutput(workspaceId: string, projectId: string, datasetId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<SourceCleanOutputPreview> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/source-clean-output`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Temiz çıktı önizlemesi hazırlanamadı.");
  return { name: payload.name, outputKind: payload.output_kind, columns: payload.columns, rows: payload.rows, rowCount: payload.row_count, history: { sourceName: payload.history.source_name, sourceType: payload.history.source_type, outputKindLabel: payload.history.output_kind_label, rawItemCount: payload.history.raw_item_count, cleanRowCount: payload.history.clean_row_count }, fieldSuggestions: { state: payload.field_suggestions.state, fields: payload.field_suggestions.fields } };
}

export async function createProjectSourceCleanOutputExport(workspaceId: string, projectId: string, datasetId: string, exportType: "CSV" | "XLSX", name: string, fetcher: Fetcher = fetch): Promise<{ id: string; name: string; exportType: string }> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/source-clean-output/exports/${exportType}`), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Temiz çıktı oluşturulamadı.");
  return { id: payload.id, name: payload.name, exportType: payload.export_type };
}

export async function startProjectSourceCleanOutputExportJob(workspaceId: string, projectId: string, datasetId: string, exportType: "CSV" | "XLSX", name: string, fetcher: Fetcher = fetch): Promise<ProjectSourceOutputExportJobStart> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/source-clean-output/exports/${exportType}/jobs`), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Temiz çıktı kuyruğa alınamadı.");
  return { jobId: payload.id, state: payload.state, currentStep: payload.current_step };
}

export async function getProjectSourceCleanOutputExportJob(workspaceId: string, projectId: string, datasetId: string, exportType: "CSV" | "XLSX", jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ProjectSourceOutputExportJobResult> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/source-clean-output/exports/${exportType}/jobs/${encodeURIComponent(jobId)}`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Temiz çıktı işi yüklenemedi.");
  return {
    jobId: payload.id,
    state: payload.state,
    currentStep: payload.current_step,
    ...(payload.result ? { result: { id: payload.result.id, name: payload.result.name, exportType: payload.result.export_type } } : {}),
  };
}

export async function previewProjectSourceGroupOutput(workspaceId: string, projectId: string, sourceType: "IMAGE" | "TABLE" | "DOCUMENT", fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ProjectSourceGroupOutput> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/source-groups/${sourceType}/structured-output`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Kaynak grubu önizlemesi hazırlanamadı.");
  return {
    sourceType: payload.source_type,
    sourceCount: payload.source_count,
    structuredSourceCount: payload.structured_source_count,
    columns: payload.columns,
    rows: payload.rows,
    rowCount: payload.row_count,
    excluded: (payload.excluded ?? []).map((item: { dataset_id: string; name: string; reason: string }) => ({ datasetId: item.dataset_id, name: item.name, reason: item.reason })),
  };
}

export async function createProjectSourceGroupOutputExport(workspaceId: string, projectId: string, sourceType: "IMAGE" | "TABLE" | "DOCUMENT", exportType: "CSV" | "XLSX", name: string, fetcher: Fetcher = fetch): Promise<{ id: string; name: string; exportType: string }> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/source-groups/${sourceType}/structured-output/exports/${exportType}`), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Kaynak grubu Excel çıktısı oluşturulamadı.");
  return { id: payload.id, name: payload.name, exportType: payload.export_type };
}

export async function startProjectSourceGroupOutputExportJob(workspaceId: string, projectId: string, sourceType: "IMAGE" | "TABLE" | "DOCUMENT", exportType: "CSV" | "XLSX", name: string, fetcher: Fetcher = fetch): Promise<ProjectSourceOutputExportJobStart> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/source-groups/${sourceType}/structured-output/exports/${exportType}/jobs`), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Kaynak grubu çıktısı kuyruğa alınamadı.");
  return { jobId: payload.id, state: payload.state, currentStep: payload.current_step };
}

export async function getProjectSourceGroupOutputExportJob(workspaceId: string, projectId: string, sourceType: "IMAGE" | "TABLE" | "DOCUMENT", exportType: "CSV" | "XLSX", jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ProjectSourceOutputExportJobResult> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/source-groups/${sourceType}/structured-output/exports/${exportType}/jobs/${encodeURIComponent(jobId)}`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Kaynak grubu çıktı işi yüklenemedi.");
  return {
    jobId: payload.id,
    state: payload.state,
    currentStep: payload.current_step,
    ...(payload.result ? { result: { id: payload.result.id, name: payload.result.name, exportType: payload.result.export_type } } : {}),
  };
}

export async function getProjectCleaningSummary(workspaceId: string, projectId: string, datasetId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ProjectCleaningSummary> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/cleaning-summary`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Temizleme özeti yüklenemedi.");
  return { state: payload.state, rawVersionId: payload.raw_version_id, rawRowCount: payload.raw_row_count, ...(payload.clean_version_id ? { cleanVersionId: payload.clean_version_id } : {}), ...(payload.clean_row_count !== null ? { cleanRowCount: payload.clean_row_count } : {}), changes: payload.changes.map((item: { type: string; count: number; reason_code: string }) => ({ type: item.type, count: item.count, reasonCode: item.reason_code })), planSteps: (payload.plan_steps ?? []).map((item: { field: string; action: string; approval_required: boolean }) => ({ field: item.field, action: item.action, approvalRequired: Boolean(item.approval_required) })) };
}

export async function understandProjectDataset(workspaceId: string, projectId: string, datasetId: string, fetcher: Fetcher = fetch): Promise<DataUnderstandingResult> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/data-understanding`), { method: "POST" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Alan analizi tamamlanamadı.");
  return dataUnderstandingFromPayload(payload);
}

function dataUnderstandingFromPayload(payload: Record<string, any>): DataUnderstandingResult {
  return { state: payload.state, ...(payload.error_code ? { errorCode: payload.error_code } : {}), fields: payload.fields };
}

export async function startDataUnderstandingJob(workspaceId: string, projectId: string, datasetId: string, fetcher: Fetcher = fetch): Promise<DataUnderstandingJobStart> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/data-understanding/jobs`), { method: "POST" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Alan analizi kuyruğa alınamadı.");
  return { jobId: payload.id, state: payload.state, currentStep: payload.current_step };
}

export async function getDataUnderstandingJob(workspaceId: string, projectId: string, datasetId: string, jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<DataUnderstandingJobResult> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/data-understanding/jobs/${encodeURIComponent(jobId)}`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Alan analizi işi yüklenemedi.");
  return {
    jobId: payload.id,
    state: payload.state,
    currentStep: payload.current_step,
    ...(payload.result ? { result: dataUnderstandingFromPayload(payload.result) } : {}),
  };
}

export async function createProjectCleaningPlan(workspaceId: string, projectId: string, datasetId: string, fetcher: Fetcher = fetch): Promise<CleaningPlan> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/cleaning-plan`), { method: "POST" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Temizleme planı oluşturulamadı.");
  return cleaningPlanFromPayload(payload);
}

function cleaningPlanFromPayload(payload: Record<string, any>): CleaningPlan {
  return { state: payload.state, steps: payload.steps };
}

export async function startProjectCleaningPlanJob(workspaceId: string, projectId: string, datasetId: string, fetcher: Fetcher = fetch): Promise<CleaningPlanJobStart> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/cleaning-plan/jobs`), { method: "POST" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Temizleme planı kuyruğa alınamadı.");
  return { jobId: payload.id, state: payload.state, currentStep: payload.current_step };
}

export async function getProjectCleaningPlanJob(workspaceId: string, projectId: string, datasetId: string, jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<CleaningPlanJobResult> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/cleaning-plan/jobs/${encodeURIComponent(jobId)}`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Temizleme planı işi yüklenemedi.");
  return {
    jobId: payload.id,
    state: payload.state,
    currentStep: payload.current_step,
    ...(payload.result ? { result: cleaningPlanFromPayload(payload.result) } : {}),
  };
}

export async function createProjectMasterDatasetPlan(workspaceId: string, projectId: string, fetcher: Fetcher = fetch): Promise<MasterDatasetPlan> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/master-dataset-plan`), { method: "POST" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Ana veri planı oluşturulamadı.");
  return masterDatasetPlanFromPayload(payload);
}

function masterDatasetPlanFromPayload(payload: Record<string, any>): MasterDatasetPlan {
  return {
    state: payload.state,
    ...(payload.master_dataset_id ? { masterDatasetId: payload.master_dataset_id } : {}),
    ...(payload.record_grain ? { recordGrain: payload.record_grain } : {}),
    enrichments: (payload.enrichments ?? []).map((item: { dataset_id: string; left_key: string; right_key: string; columns_to_add: string[]; reason: string; connection?: { status: "AUTO_APPROVED" | "REVIEW_REQUIRED"; coverage: number; cardinality: string } }) => ({ datasetId: item.dataset_id, leftKey: item.left_key, rightKey: item.right_key, columnsToAdd: item.columns_to_add, reason: item.reason, ...(item.connection ? { connection: item.connection } : {}) })),
    deferredConnections: (payload.deferred_connections ?? []).map((item: { dataset_id: string; source_name: string; reason: string; connection?: { status: "REVIEW_REQUIRED" | "NO_CANDIDATE"; coverage: number; cardinality: string } }) => ({ datasetId: item.dataset_id, sourceName: item.source_name, reason: item.reason, ...(item.connection ? { connection: item.connection } : {}) })),
    summary: payload.summary,
    ...(payload.error_code ? { errorCode: payload.error_code } : {}),
  };
}

export async function startProjectMasterDatasetPlanJob(workspaceId: string, projectId: string, fetcher: Fetcher = fetch): Promise<MasterDatasetPlanJobStart> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/master-dataset-plan/jobs`), { method: "POST" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Ana veri planı kuyruğa alınamadı.");
  return { jobId: payload.id, state: payload.state, currentStep: payload.current_step };
}

export async function getProjectMasterDatasetPlanJob(workspaceId: string, projectId: string, jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<MasterDatasetPlanJobResult> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/master-dataset-plan/jobs/${encodeURIComponent(jobId)}`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Ana veri planı işi yüklenemedi.");
  return {
    jobId: payload.id,
    state: payload.state,
    currentStep: payload.current_step,
    ...(payload.result ? { result: masterDatasetPlanFromPayload(payload.result) } : {}),
  };
}

export async function submitProjectMasterDatasetPlanForReview(workspaceId: string, projectId: string, plan: MasterDatasetPlan, fetcher: Fetcher = fetch): Promise<{ id: string }> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/master-dataset-plan/review`), {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ plan: {
      master_dataset_id: plan.masterDatasetId,
      record_grain: plan.recordGrain,
      summary: plan.summary,
      enrichments: plan.enrichments.map((item) => ({ dataset_id: item.datasetId, left_key: item.leftKey, right_key: item.rightKey, columns_to_add: item.columnsToAdd, reason: item.reason })),
    } }),
  });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Ana veri planı incelemeye gönderilemedi.");
  return { id: payload.id };
}

export async function submitCleaningPlanForReview(workspaceId: string, projectId: string, datasetId: string, planOrFetcher?: CleaningPlan | Fetcher, fetcher: Fetcher = fetch): Promise<{ id: string }> {
  const plan = typeof planOrFetcher === "function" ? undefined : planOrFetcher;
  const requestFetcher = typeof planOrFetcher === "function" ? planOrFetcher : fetcher;
  const response = await requestFetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/cleaning-plan/review`), {
    method: "POST",
    ...(plan ? { headers: { "Content-Type": "application/json" }, body: JSON.stringify({ plan }) } : {}),
  });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "İnceleme kaydı oluşturulamadı.");
  return { id: payload.id };
}

export async function applyProjectCleaningPlan(workspaceId: string, projectId: string, datasetId: string, fetcher: Fetcher = fetch): Promise<CleanedVersionResult> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/cleaning-plan/apply`), { method: "POST" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Temizlenmiş sürüm oluşturulamadı.");
  return {
    cleanVersionId: payload.clean_version_id, datasetId: payload.dataset_id, rowCount: payload.row_count, reused: payload.reused,
    ...(payload.history ? { history: { raw_row_count: payload.history.raw_row_count, clean_row_count: payload.history.clean_row_count, changes: payload.history.changes.map((item: { type: string; count: number; reason_code: string }) => ({ type: item.type, count: item.count, reasonCode: item.reason_code })) } } : {}),
  };
}

export async function startProjectCleaningPlanApplyJob(workspaceId: string, projectId: string, datasetId: string, fetcher: Fetcher = fetch): Promise<CleaningApplyJobStart> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/cleaning-plan/apply/jobs`), { method: "POST" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Temizlenmiş sürüm kuyruğa alınamadı.");
  return { jobId: payload.id, state: payload.state, currentStep: payload.current_step };
}

function cleanedVersionResult(payload: { clean_version_id: string; dataset_id: string; row_count: number; reused: boolean; history?: { raw_row_count: number; clean_row_count: number; changes: Array<{ type: string; count: number; reason_code: string }> } }): CleanedVersionResult {
  return {
    cleanVersionId: payload.clean_version_id, datasetId: payload.dataset_id, rowCount: payload.row_count, reused: payload.reused,
    ...(payload.history ? { history: { raw_row_count: payload.history.raw_row_count, clean_row_count: payload.history.clean_row_count, changes: payload.history.changes.map((item) => ({ type: item.type, count: item.count, reasonCode: item.reason_code })) } } : {}),
  };
}

export async function getProjectCleaningPlanApplyJob(workspaceId: string, projectId: string, datasetId: string, jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<CleaningApplyJobResult> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/cleaning-plan/apply/jobs/${encodeURIComponent(jobId)}`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Temizleme işi yüklenemedi.");
  return {
    jobId: payload.id,
    state: payload.state,
    currentStep: payload.current_step,
    ...(payload.result ? { result: cleanedVersionResult(payload.result) } : {}),
  };
}

export async function retryProjectDatasetImport(workspaceId: string, projectId: string, datasetId: string, fetcher: Fetcher = fetch): Promise<{ state: string }> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/retry-import`), { method: "POST" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "İçe aktarma yeniden başlatılamadı.");
  return { state: payload.state };
}

export async function runProjectAnalysis(workspaceId: string, projectId: string, datasetId: string, fetcher: Fetcher = fetch): Promise<ProjectAnalysisResult> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/analysis`), { method: "POST" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Analiz başlatılamadı.");
  return { jobId: payload.job_id, state: payload.state, toolRuns: payload.tool_runs.map((item: { id: string; tool_name: string }) => ({ id: item.id, toolName: item.tool_name })), skippedIntents: [] };
}

export async function runProjectAgenticAnalysis(workspaceId: string, projectId: string, datasetId: string, filterPlan: NaturalLanguageFilterPreview["filters"] = [], fetcher: Fetcher = fetch): Promise<ProjectAnalysisResult> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/analysis/agentic`), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(filterPlan.length ? { filter_plan: filterPlan.map(({ field, operator, value }) => ({ field, operator, value })) } : {}) });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "AI destekli analiz başlatılamadı.");
  return {
    jobId: payload.job_id,
    state: payload.state,
    ...(payload.plan_state ? { planState: payload.plan_state } : {}),
    toolRuns: (payload.tool_runs ?? []).map((item: { id: string; tool_name: string }) => ({ id: item.id, toolName: item.tool_name })),
    skippedIntents: (payload.skipped_intents ?? []).map((item: { intent: string; reason: string }) => ({ intent: item.intent, reason: item.reason })),
  };
}

export async function startProjectAgenticAnalysisJob(workspaceId: string, projectId: string, datasetId: string, filterPlan: NaturalLanguageFilterPreview["filters"] = [], fetcher: Fetcher = fetch): Promise<ProjectAnalysisJobStart> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/analysis/agentic/jobs`), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(filterPlan.length ? { filter_plan: filterPlan.map(({ field, operator, value }) => ({ field, operator, value })) } : {}) });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "AI destekli analiz kuyruğa alınamadı.");
  return { jobId: payload.id, state: payload.state, currentStep: payload.current_step };
}

export async function getProjectAnalysisResult(workspaceId: string, projectId: string, jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ProjectAnalysisJobResult> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/analysis/${encodeURIComponent(jobId)}`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Analiz sonucu yüklenemedi.");
  return {
    jobId: payload.id,
    state: payload.state,
    currentStep: payload.current_step,
    toolRuns: (payload.items ?? []).map((item: { id: string; tool_name: string }) => ({ id: item.id, toolName: item.tool_name })),
    skippedIntents: (payload.skipped_intents ?? []).map((item: { intent: string; reason: string }) => ({ intent: item.intent, reason: item.reason })),
  };
}

function mapProjectAllSourceAnalysis(payload: any): ProjectAllSourceAnalysis {
  return { state: payload.state, items: (payload.items ?? []).map((item: { dataset_id: string; name: string; state: "COMPLETED"; job_id: string; insight_id?: string | null; tool_run_count: number; skipped_intents?: Array<{ intent: string; reason: string }> }) => ({ datasetId: item.dataset_id, name: item.name, state: item.state, jobId: item.job_id, ...(item.insight_id ? { insightId: item.insight_id } : {}), toolRunCount: item.tool_run_count, skippedIntents: item.skipped_intents ?? [] })), excluded: (payload.excluded ?? []).map((item: { dataset_id: string; name: string; reason: string }) => ({ datasetId: item.dataset_id, name: item.name, reason: item.reason })) };
}

export async function runProjectAllSourceAgenticAnalysis(workspaceId: string, projectId: string, fetcher: Fetcher = fetch): Promise<ProjectAllSourceAnalysis> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/analysis/agentic`), { method: "POST" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Projedeki kaynaklar analiz edilemedi.");
  return mapProjectAllSourceAnalysis(payload);
}

export async function startProjectAllSourceAgenticAnalysisJob(workspaceId: string, projectId: string, datasetIds?: string[], fetcher: Fetcher = fetch): Promise<ProjectAnalysisJobStart> {
  const request: RequestInit = datasetIds
    ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ dataset_ids: datasetIds }) }
    : { method: "POST" };
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/analysis/agentic/jobs`), request);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Proje analizi kuyruğa alınamadı.");
  return { jobId: payload.id, state: payload.state, currentStep: payload.current_step, ...(payload.dataset_version_ids ? { datasetIds: payload.dataset_version_ids } : {}), ...(payload.created_at ? { createdAt: payload.created_at } : {}) };
}

function mapProjectAllSourceAnalysisJob(payload: Record<string, any>): ProjectAllSourceAnalysisJobResult {
  return {
    jobId: payload.id,
    state: payload.state,
    currentStep: payload.current_step,
    ...(payload.dataset_version_ids ? { datasetIds: payload.dataset_version_ids } : {}),
    ...(payload.created_at ? { createdAt: payload.created_at } : {}),
    result: mapProjectAllSourceAnalysis(payload.result ?? { state: "NO_ELIGIBLE_SOURCES", items: [], excluded: [] }),
  };
}

function mapProjectAllSourceAnalysisHistoryItem(payload: Record<string, any>): ProjectAllSourceAnalysisHistoryItem {
  return {
    jobId: payload.id,
    state: payload.state,
    currentStep: payload.current_step,
    ...(payload.dataset_version_ids ? { datasetIds: payload.dataset_version_ids } : {}),
    ...(payload.created_at ? { createdAt: payload.created_at } : {}),
    ...(payload.result ? { result: mapProjectAllSourceAnalysis(payload.result) } : {}),
  };
}

export async function listProjectAllSourceAnalysisHistory(workspaceId: string, projectId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ProjectAllSourceAnalysisHistoryItem[]> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/analysis/agentic/jobs/history`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Proje analiz geçmişi yüklenemedi.");
  return (payload.items ?? []).map(mapProjectAllSourceAnalysisHistoryItem);
}

export async function getLatestProjectAllSourceAnalysisResult(workspaceId: string, projectId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ProjectAllSourceAnalysisJobResult | undefined> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/analysis/agentic/jobs/latest`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Son proje analizi yüklenemedi.");
  return payload.item ? mapProjectAllSourceAnalysisJob(payload.item) : undefined;
}

export async function getProjectAllSourceAnalysisResult(workspaceId: string, projectId: string, jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ProjectAllSourceAnalysisJobResult> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/analysis/agentic/jobs/${encodeURIComponent(jobId)}`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Proje analizi sonucu yüklenemedi.");
  return mapProjectAllSourceAnalysisJob(payload);
}

export async function getProjectForecast(workspaceId: string, projectId: string, jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ProjectForecast> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/analysis/${encodeURIComponent(jobId)}/forecast`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Tahmin bilgisi yüklenemedi.");
  return {
    state: payload.state,
    message: payload.message,
    ...(payload.guidance ? { guidance: { missing: payload.guidance.missing ?? [], nextSteps: payload.guidance.next_steps ?? [] } } : {}),
    ...(payload.eligibility ? { eligibility: { periodCount: payload.eligibility.period_count, usableRecordCount: payload.eligibility.usable_record_count, unusableRecordCount: payload.eligibility.unusable_record_count, ...(payload.eligibility.cadence_days ? { cadenceDays: payload.eligibility.cadence_days } : {}) } } : {}),
    ...(payload.forecast ? { forecast: { prediction: payload.forecast.prediction, lowerBound: payload.forecast.lower_bound, upperBound: payload.forecast.upper_bound, nextPeriod: payload.forecast.next_period, validationMape: payload.forecast.validation_mape, method: payload.forecast.method, ...(payload.forecast.candidate_mapes ? { candidateMapes: payload.forecast.candidate_mapes } : {}) } } : {}),
  };
}

export async function createAgenticInsightDraft(workspaceId: string, projectId: string, jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<AgenticInsightDraft> {
  const init: RequestInit = signal ? { method: "POST", signal } : { method: "POST" };
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/analysis/${encodeURIComponent(jobId)}/insight-draft`), init);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "İçgörü taslağı oluşturulamadı.");
  return {
    title: payload.title,
    summary: payload.summary,
    plainLanguage: { whatWeSaw: payload.plain_language.what_we_saw, whyItMatters: payload.plain_language.why_it_matters, nextStep: payload.plain_language.next_step },
    confidence: payload.confidence,
    evidence: { limitations: payload.evidence.limitations, ...(payload.evidence.source_scope ? { sourceScope: { included: (payload.evidence.source_scope.included ?? []).map((item: { dataset_id: string; name: string }) => ({ datasetId: item.dataset_id, name: item.name })), excluded: (payload.evidence.source_scope.excluded ?? []).map((item: { dataset_id: string; name: string; reason: string }) => ({ datasetId: item.dataset_id, name: item.name, reason: item.reason })), relatedSources: (payload.evidence.source_scope.related_sources ?? []).map((item: { dataset_id: string; name: string; context: Array<{ left_field: string; right_field: string; coverage: number }> }) => ({ datasetId: item.dataset_id, name: item.name, context: item.context.map((context) => ({ leftField: context.left_field, rightField: context.right_field, coverage: context.coverage })) })) } } : {}) },
  };
}

export async function createForecastInsightDraft(workspaceId: string, projectId: string, jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<AgenticInsightDraft> {
  const init: RequestInit = signal ? { method: "POST", signal } : { method: "POST" };
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/analysis/${encodeURIComponent(jobId)}/forecast-insight-draft`), init);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Tahmin içgörüsü taslağı oluşturulamadı.");
  return { title: payload.title, summary: payload.summary, plainLanguage: { whatWeSaw: payload.plain_language.what_we_saw, whyItMatters: payload.plain_language.why_it_matters, nextStep: payload.plain_language.next_step }, confidence: payload.confidence, evidence: { limitations: payload.evidence.limitations } };
}

export async function publishAgenticInsight(workspaceId: string, projectId: string, jobId: string, fetcher: Fetcher = fetch): Promise<{ id: string; reused: boolean }> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/analysis/${encodeURIComponent(jobId)}/insights`), { method: "POST" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "İçgörü yayınlanamadı.");
  return { id: payload.id, reused: Boolean(payload.reused) };
}

export async function publishForecastInsight(workspaceId: string, projectId: string, jobId: string, fetcher: Fetcher = fetch): Promise<{ id: string; reused: boolean }> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/analysis/${encodeURIComponent(jobId)}/forecast-insight`), { method: "POST" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Tahmin içgörüsü kaydedilemedi.");
  return { id: payload.id, reused: Boolean(payload.reused) };
}

export async function getAgenticSuggestedQuestions(workspaceId: string, projectId: string, jobId: string, fetcher: Fetcher = fetch): Promise<string[]> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/analysis/${encodeURIComponent(jobId)}/suggested-questions`), { method: "POST" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Soru önerileri hazırlanamadı.");
  return payload.questions;
}

export async function startAgenticSuggestedQuestionsJob(workspaceId: string, projectId: string, analysisJobId: string, fetcher: Fetcher = fetch): Promise<SuggestedQuestionsJobStart> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/analysis/${encodeURIComponent(analysisJobId)}/suggested-questions/jobs`), { method: "POST" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Soru önerileri kuyruğa alınamadı.");
  return { jobId: payload.id, state: payload.state, currentStep: payload.current_step };
}

export async function getAgenticSuggestedQuestionsJob(workspaceId: string, projectId: string, analysisJobId: string, jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<SuggestedQuestionsJobResult> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/analysis/${encodeURIComponent(analysisJobId)}/suggested-questions/jobs/${encodeURIComponent(jobId)}`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Soru önerileri işi yüklenemedi.");
  return {
    jobId: payload.id,
    state: payload.state,
    currentStep: payload.current_step,
    ...(payload.result?.questions ? { result: payload.result.questions } : {}),
  };
}

export async function getAgenticChartPlan(workspaceId: string, projectId: string, jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<AgenticChartPlan> {
  const init: RequestInit = signal ? { method: "POST", signal } : { method: "POST" };
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/analysis/${encodeURIComponent(jobId)}/chart-plan`), init);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Grafik planı oluşturulamadı.");
  return {
    state: payload.state,
    chartType: payload.chart_type,
    title: payload.title,
    description: payload.description,
    reason: payload.reason,
    data: payload.data,
    table: payload.table,
    evidence: { analysisJobId: payload.evidence.analysis_job_id, tool: payload.evidence.tool, scopeRowCount: payload.evidence.scope_row_count },
  };
}

export async function requestAgenticChartView(workspaceId: string, projectId: string, jobId: string, request: string, fetcher: Fetcher = fetch): Promise<ChartViewRequestResult> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/analysis/${encodeURIComponent(jobId)}/chart-request`), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ request }) });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Görsel isteği yorumlanamadı.");
  return chartViewRequestFromPayload(payload);
}

function chartViewRequestFromPayload(payload: Record<string, any>): ChartViewRequestResult {
  const mapPlan = (plan: typeof payload.chart_plan): AgenticChartPlan | null => plan ? {
    state: plan.state, chartType: plan.chart_type, title: plan.title, description: plan.description, reason: plan.reason, data: plan.data, table: plan.table,
    evidence: { analysisJobId: plan.evidence.analysis_job_id, tool: plan.evidence.tool, scopeRowCount: plan.evidence.scope_row_count },
  } : null;
  return { state: payload.state, message: payload.message, chartPlan: mapPlan(payload.chart_plan) };
}

export async function startAgenticChartViewRequestJob(workspaceId: string, projectId: string, analysisJobId: string, request: string, fetcher: Fetcher = fetch): Promise<ChartViewRequestJobStart> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/analysis/${encodeURIComponent(analysisJobId)}/chart-request/jobs`), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ request }) });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Görsel isteği kuyruğa alınamadı.");
  return { jobId: payload.id, state: payload.state, currentStep: payload.current_step };
}

export async function getAgenticChartViewRequestJob(workspaceId: string, projectId: string, analysisJobId: string, jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ChartViewRequestJobResult> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/analysis/${encodeURIComponent(analysisJobId)}/chart-request/jobs/${encodeURIComponent(jobId)}`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Görsel isteği işi yüklenemedi.");
  return {
    jobId: payload.id,
    state: payload.state,
    currentStep: payload.current_step,
    ...(payload.result ? { result: chartViewRequestFromPayload(payload.result) } : {}),
  };
}

export async function previewNaturalLanguageFilter(workspaceId: string, projectId: string, datasetId: string, request: string, fetcher: Fetcher = fetch): Promise<NaturalLanguageFilterPreview> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/filter-preview`), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ request }) });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Filtre önizlemesi oluşturulamadı.");
  return filterPreviewFromPayload(payload);
}

function filterPreviewFromPayload(payload: Record<string, any>): NaturalLanguageFilterPreview {
  return { state: payload.state, message: payload.message, filters: payload.filters, matchingRowCount: payload.matching_row_count };
}

export async function startNaturalLanguageFilterPreviewJob(workspaceId: string, projectId: string, datasetId: string, request: string, fetcher: Fetcher = fetch): Promise<FilterPreviewJobStart> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/filter-preview/jobs`), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ request }) });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Filtre önizlemesi kuyruğa alınamadı.");
  return { jobId: payload.id, state: payload.state, currentStep: payload.current_step };
}

export async function getNaturalLanguageFilterPreviewJob(workspaceId: string, projectId: string, datasetId: string, jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<FilterPreviewJobResult> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/filter-preview/jobs/${encodeURIComponent(jobId)}`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Filtre önizlemesi işi yüklenemedi.");
  return {
    jobId: payload.id,
    state: payload.state,
    currentStep: payload.current_step,
    ...(payload.result ? { result: filterPreviewFromPayload(payload.result) } : {}),
  };
}

export async function getProjectDatasetPreview(workspaceId: string, projectId: string, datasetId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ProjectDatasetPreview> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/preview`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Veri önizlemesi yüklenemedi.");
  return { datasetId: payload.dataset_id, columns: payload.columns, rows: payload.rows, rowCount: payload.row_count };
}
import { apiPath } from "../../api";
