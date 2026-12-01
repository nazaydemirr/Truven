export type ProjectExport = { id: string; name: string; exportType: string; state: string; createdAt: string; storageRef?: string };
export type CleanVersionExportJobStart = { jobId: string; state: string; currentStep: string };
export type CleanVersionExportJobResult = CleanVersionExportJobStart & { result?: ProjectExport };
export type ProjectExportPackageJobStart = { jobId: string; state: string; currentStep: string };
export type ProjectExportPackageJobResult = ProjectExportPackageJobStart & { result?: ProjectExport };
export type EvidencePdfJobStart = { jobId: string; state: string; currentStep: string };
export type EvidencePdfJobResult = EvidencePdfJobStart & { result?: ProjectExport };
export type ManagerReportPdfJobStart = { jobId: string; state: string; currentStep: string };
export type ManagerReportPdfJobResult = ManagerReportPdfJobStart & { result?: ProjectExport };
export type CombinedManagerReportDraftJobStart = { jobId: string; state: string; currentStep: string };
export type CombinedManagerReportDraftJobResult = CombinedManagerReportDraftJobStart & { result?: CombinedManagerReportDraft };
export type CleanDatasetVersion = { id: string; datasetId: string; datasetName: string; rowCount: number; createdAt: string };
export type ReportInsight = { id: string; title: string; summary: string; confidence: { score: number; label: string }; limitations: string[] };
export type CombinedManagerReportDraft = { state: "FALLBACK"; title: string; executiveSummary: string; sections: Array<{ heading: string; body: string }>; limitations: string[]; evidence: { insightCount: number; analysisJobIds: string[] } };
type Fetcher = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;
let activeReportProjectId: string | undefined;

async function readResponsePayload(response: Response): Promise<Record<string, any>> {
  const body = await response.text();
  if (!body) return {};
  try { return JSON.parse(body) as Record<string, any>; }
  catch { return { detail: response.status >= 500 ? "Sunucu bu çıktıyı şu anda oluşturamadı. Lütfen tekrar deneyin." : "İşlem tamamlanamadı." }; }
}

export function setActiveReportProject(projectId: string | undefined) { activeReportProjectId = projectId; }
export function getActiveReportProject() { return activeReportProjectId; }

export async function listProjectExports(workspaceId: string, projectId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ProjectExport[]> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/exports`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await readResponsePayload(response);
  if (!response.ok) throw new Error(payload.detail ?? "Raporlar yüklenemedi.");
  return payload.items.map((item: { id: string; name: string; export_type: string; state: string; created_at: string; storage_ref?: string }) => ({ id: item.id, name: item.name, exportType: item.export_type, state: item.state, createdAt: item.created_at, storageRef: item.storage_ref }));
}

export async function listProjectCleanVersions(workspaceId: string, projectId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<CleanDatasetVersion[]> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/clean-versions`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await readResponsePayload(response);
  if (!response.ok) throw new Error(payload.detail ?? "Temiz veri sürümleri yüklenemedi.");
  return payload.items.map((item: { id: string; dataset_id: string; dataset_name?: string; row_count: number; created_at: string }) => ({ id: item.id, datasetId: item.dataset_id, datasetName: item.dataset_name ?? "Veri seti", rowCount: item.row_count, createdAt: item.created_at }));
}

export async function startCleanVersionExportJob(workspaceId: string, projectId: string, versionId: string, exportType: "CSV" | "XLSX", name: string, fetcher: Fetcher = fetch): Promise<CleanVersionExportJobStart> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/dataset-versions/${encodeURIComponent(versionId)}/exports/${exportType}/jobs`), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
  const payload = await readResponsePayload(response);
  if (!response.ok) throw new Error(payload.detail ?? "Temiz veri dışa aktarımı kuyruğa alınamadı.");
  return { jobId: payload.id, state: payload.state, currentStep: payload.current_step };
}

export async function getCleanVersionExportJob(workspaceId: string, projectId: string, versionId: string, exportType: "CSV" | "XLSX", jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<CleanVersionExportJobResult> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/dataset-versions/${encodeURIComponent(versionId)}/exports/${exportType}/jobs/${encodeURIComponent(jobId)}`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await readResponsePayload(response);
  if (!response.ok) throw new Error(payload.detail ?? "Temiz veri dışa aktarım işi yüklenemedi.");
  return {
    jobId: payload.id,
    state: payload.state,
    currentStep: payload.current_step,
    ...(payload.result ? { result: projectExportFromPayload(payload.result) } : {}),
  };
}

function projectExportFromPayload(payload: Record<string, any>): ProjectExport {
  return { id: payload.id, name: payload.name, exportType: payload.export_type, state: payload.state, createdAt: payload.created_at ?? new Date().toISOString(), storageRef: payload.storage_ref };
}

export async function startProjectExportPackageJob(workspaceId: string, projectId: string, name: string, fetcher: Fetcher = fetch): Promise<ProjectExportPackageJobStart> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/exports/project-package/jobs`), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
  const payload = await readResponsePayload(response);
  if (!response.ok) throw new Error(payload.detail ?? "Proje paketi kuyruğa alınamadı.");
  return { jobId: payload.id, state: payload.state, currentStep: payload.current_step };
}

export async function getProjectExportPackageJob(workspaceId: string, projectId: string, jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ProjectExportPackageJobResult> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/exports/project-package/jobs/${encodeURIComponent(jobId)}`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await readResponsePayload(response);
  if (!response.ok) throw new Error(payload.detail ?? "Proje paketi işi yüklenemedi.");
  return {
    jobId: payload.id,
    state: payload.state,
    currentStep: payload.current_step,
    ...(payload.result ? { result: projectExportFromPayload(payload.result) } : {}),
  };
}

export async function listProjectReportInsights(workspaceId: string, projectId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ReportInsight[]> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/insights`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await readResponsePayload(response);
  if (!response.ok) throw new Error(payload.detail ?? "Doğrulanmış içgörüler yüklenemedi.");
  return payload.items.map((item: { id: string; result: { title: string; summary: string; confidence: { score: number; label: string }; evidence: { limitations: string[] } } }) => ({ id: item.id, title: item.result.title, summary: item.result.summary, confidence: item.result.confidence, limitations: item.result.evidence.limitations }));
}

export async function startEvidencePdfExportJob(workspaceId: string, projectId: string, name: string, evidence: Record<string, string>, fetcher: Fetcher = fetch): Promise<EvidencePdfJobStart> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/exports/evidence-pdf/jobs`), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, evidence }),
  });
  const payload = await readResponsePayload(response);
  if (!response.ok) throw new Error(payload.detail ?? "Kanıt raporu kuyruğa alınamadı.");
  return { jobId: payload.id, state: payload.state, currentStep: payload.current_step };
}

export async function getEvidencePdfExportJob(workspaceId: string, projectId: string, jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<EvidencePdfJobResult> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/exports/evidence-pdf/jobs/${encodeURIComponent(jobId)}`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await readResponsePayload(response);
  if (!response.ok) throw new Error(payload.detail ?? "Kanıt raporu işi yüklenemedi.");
  return {
    jobId: payload.id,
    state: payload.state,
    currentStep: payload.current_step,
    ...(payload.result ? { result: projectExportFromPayload(payload.result) } : {}),
  };
}

function combinedManagerReportDraftFromPayload(payload: Record<string, any>): CombinedManagerReportDraft {
  return { state: payload.state, title: payload.title, executiveSummary: payload.executive_summary, sections: payload.sections, limitations: payload.limitations, evidence: { insightCount: payload.evidence.insight_count, analysisJobIds: payload.evidence.analysis_job_ids } };
}

export async function startCombinedManagerReportDraftJob(workspaceId: string, projectId: string, insightIds: string[], fetcher: Fetcher = fetch): Promise<CombinedManagerReportDraftJobStart> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/manager-report-draft/jobs`), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ insight_ids: insightIds }) });
  const payload = await readResponsePayload(response);
  if (!response.ok) throw new Error(payload.detail ?? "Birleşik yönetici özeti kuyruğa alınamadı.");
  return { jobId: payload.id, state: payload.state, currentStep: payload.current_step };
}

export async function getCombinedManagerReportDraftJob(workspaceId: string, projectId: string, jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<CombinedManagerReportDraftJobResult> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/manager-report-draft/jobs/${encodeURIComponent(jobId)}`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await readResponsePayload(response);
  if (!response.ok) throw new Error(payload.detail ?? "Birleşik yönetici özeti işi yüklenemedi.");
  return {
    jobId: payload.id,
    state: payload.state,
    currentStep: payload.current_step,
    ...(payload.result ? { result: combinedManagerReportDraftFromPayload(payload.result) } : {}),
  };
}

export async function startCombinedManagerReportPdfJob(workspaceId: string, projectId: string, insightIds: string[], name: string, fetcher: Fetcher = fetch): Promise<ManagerReportPdfJobStart> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/manager-report-pdf/jobs`), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ insight_ids: insightIds, name }) });
  const payload = await readResponsePayload(response);
  if (!response.ok) throw new Error(payload.detail ?? "Birleşik PDF kuyruğa alınamadı.");
  return { jobId: payload.id, state: payload.state, currentStep: payload.current_step };
}

export async function getCombinedManagerReportPdfJob(workspaceId: string, projectId: string, jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ManagerReportPdfJobResult> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/manager-report-pdf/jobs/${encodeURIComponent(jobId)}`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await readResponsePayload(response);
  if (!response.ok) throw new Error(payload.detail ?? "Birleşik PDF işi yüklenemedi.");
  return {
    jobId: payload.id,
    state: payload.state,
    currentStep: payload.current_step,
    ...(payload.result ? { result: projectExportFromPayload(payload.result) } : {}),
  };
}

import { apiPath } from "../../api";
