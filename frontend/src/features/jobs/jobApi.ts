import { apiPath } from "../../api";

export type ProjectJobState = "QUEUED" | "RUNNING" | "WAITING_FOR_REVIEW" | "PAUSED" | "FAILED" | "CANCELLED" | "COMPLETED";

export type ProjectJob = {
  id: string;
  state: ProjectJobState;
  currentStep: string;
  scope: "project" | "source" | "other";
  datasetVersionIds: string[];
  checkpointSaved?: boolean;
  failureCode?: string;
  createdAt?: string;
  parentJobId?: string;
  jobGroupId?: string;
  retryable?: boolean;
};

export type ProjectQueueSummary = {
  queuedCount: number;
  runningCount: number;
  oldestQueuedAt?: string;
};

export type ProjectJobsSnapshot = {
  items: ProjectJob[];
  queue: ProjectQueueSummary;
};

type Fetcher = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;

export function jobScope(currentStep: string, parentJobId?: string): ProjectJob["scope"] {
  if (currentStep.startsWith("project-analysis-")) return "project";
  if (parentJobId || currentStep.startsWith("analysis-") || currentStep.startsWith("cleaning-") || currentStep === "analysis" || currentStep === "agentic-analysis") return "source";
  return "other";
}

export async function listProjectJobs(workspaceId: string, projectId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ProjectJobsSnapshot> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/jobs`), signal ? { signal } : undefined);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Proje işleri yüklenemedi.");
  return {
    items: payload.items.map((item: { id: string; state: ProjectJobState; current_step: string; dataset_version_ids?: string[]; has_checkpoint?: boolean; failure_code?: string | null; created_at?: string | null; parent_job_id?: string | null; job_group_id?: string | null; retryable?: boolean }) => ({
      id: item.id,
      state: item.state,
      currentStep: item.current_step,
      scope: jobScope(item.current_step, item.parent_job_id ?? undefined),
      datasetVersionIds: item.dataset_version_ids ?? [],
      checkpointSaved: item.has_checkpoint === true,
      retryable: item.retryable === true,
      ...(item.failure_code ? { failureCode: item.failure_code } : {}),
      ...(item.created_at ? { createdAt: item.created_at } : {}),
      ...(item.parent_job_id ? { parentJobId: item.parent_job_id } : {}),
      ...(item.job_group_id ? { jobGroupId: item.job_group_id } : {}),
    })),
    queue: {
      queuedCount: payload.queue?.queued_count ?? 0,
      runningCount: payload.queue?.running_count ?? 0,
      ...(payload.queue?.oldest_queued_at ? { oldestQueuedAt: payload.queue.oldest_queued_at } : {}),
    },
  };
}

export async function cancelProjectJob(workspaceId: string, projectId: string, jobId: string, fetcher: Fetcher = fetch): Promise<{ id: string; state: ProjectJobState; cancelRequested: boolean }> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/jobs/${encodeURIComponent(jobId)}/cancel`), { method: "POST" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "İptal isteği kaydedilemedi.");
  return { id: payload.id, state: payload.state, cancelRequested: payload.cancel_requested === true };
}

export async function retryProjectJob(workspaceId: string, projectId: string, jobId: string, fetcher: Fetcher = fetch): Promise<{ id: string; state: ProjectJobState; retryCount: number }> {
  const response = await fetcher(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/jobs/${encodeURIComponent(jobId)}/retry`), { method: "POST" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "İş yeniden kuyruğa alınamadı.");
  return { id: payload.id, state: payload.state, retryCount: payload.retry_count };
}
