import { apiPath } from "../../api";

export type ImportSubmission = {
  state: string;
  datasetId: string;
  datasetVersionId: string;
  datasetName: string;
  rowCount: number;
};
export type ImportJobStart = { jobId: string; state: string; currentStep: string };
export type ImportJobResult = ImportJobStart & { result?: { submissions: ImportSubmission[] }; error?: string };
type Fetcher = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;

export async function submitImport(file: File, fetcher: Fetcher = fetch, projectId?: string): Promise<ImportSubmission[]> {
  const body = new FormData();
  body.append("file", file);
  const endpoint = projectId ? apiPath(`/imports?project_id=${encodeURIComponent(projectId)}`) : apiPath("/imports");
  const response = await fetcher(endpoint, { method: "POST", body });
  const payload = await readJsonResponse(response);
  if (!response.ok) throw new Error(importErrorMessage(response, payload));
  if (!payload) throw new Error("İçe aktarma sunucusundan okunabilir bir yanıt alınamadı.");
  const importPayload = payload as ImportSuccessPayload;
  const submissions = importPayload.submissions ?? [{ dataset: importPayload.dataset, dataset_version_id: importPayload.dataset_version_id, job: importPayload.job }];
  return submissions.map((item: { dataset: { id: string; name: string; rows: unknown[] }; dataset_version_id: string; job: { state: string } }) => ({ state: item.job.state, datasetId: item.dataset.id, datasetVersionId: item.dataset_version_id, datasetName: item.dataset.name, rowCount: item.dataset.rows.length }));
}

export async function startImportJob(workspaceId: string, projectId: string, file: File, fetcher: Fetcher = fetch): Promise<ImportJobStart> {
  const body = new FormData();
  body.append("file", file);
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/imports/jobs`), { method: "POST", body });
  const payload = await readJsonResponse(response);
  if (!response.ok) throw new Error(importErrorMessage(response, payload));
  if (!payload) throw new Error("İçe aktarma işi başlatılamadı.");
  return { jobId: String(payload.id), state: String(payload.state), currentStep: String(payload.current_step) };
}

export async function getImportJob(workspaceId: string, projectId: string, jobId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ImportJobResult> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/imports/jobs/${encodeURIComponent(jobId)}`);
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await readJsonResponse(response);
  if (!response.ok) throw new Error(importErrorMessage(response, payload));
  if (!payload) throw new Error("İçe aktarma işinin durumu alınamadı.");
  const result = payload.result as { submissions?: Array<{ state: string; dataset_id: string; dataset_version_id: string; dataset_name: string; row_count: number }> } | undefined;
  return {
    jobId: String(payload.id),
    state: String(payload.state),
    currentStep: String(payload.current_step),
    ...(result?.submissions ? { result: { submissions: result.submissions.map((item) => ({ state: item.state, datasetId: item.dataset_id, datasetVersionId: item.dataset_version_id, datasetName: item.dataset_name, rowCount: item.row_count })) } } : {}),
    ...(payload.error ? { error: String(payload.error) } : {}),
  };
}

type ImportErrorPayload = { detail?: string; error?: { message?: string } };
type ImportResult = { dataset: { id: string; name: string; rows: unknown[] }; dataset_version_id: string; job: { state: string } };
type ImportSuccessPayload = ImportResult & { submissions?: ImportResult[] };

async function readJsonResponse(response: Response): Promise<Record<string, unknown> | null> {
  try {
    return await response.json() as Record<string, unknown>;
  } catch {
    return null;
  }
}

function importErrorMessage(response: Response, payload: Record<string, unknown> | null): string {
  if (response.status === 413) return "Dosya yükleme sınırını aşıyor. En fazla 50 MB dosya seçin.";
  const error = payload as ImportErrorPayload | null;
  return error?.error?.message ?? error?.detail ?? "İçe aktarma tamamlanamadı. Lütfen tekrar deneyin.";
}
