export type PendingReview = {
  id: string;
  subjectRef: string;
  state: "PENDING";
  detail: {
    title?: string;
    reason?: string;
    impact?: string;
    recommendation?: string;
    source_name?: string;
    source_version?: string;
    candidate?: { row_count?: number; column_count?: number; reason?: string };
    plan?: { summary?: string; enrichments?: Array<unknown> };
    lineage?: Array<{ source_name?: string }>;
    preview?: { columns?: string[]; rows?: Array<Record<string, unknown>> };
  };
};
export type ReviewDecision = { id: string; decision: "APPROVE" | "REJECT" | "EDIT"; actorId: string; jobState: string };
type Fetcher = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;

export async function listPendingReviews(workspaceId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<PendingReview[]> {
  return listReviews(apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/reviews`), fetcher, signal);
}

export async function listProjectPendingReviews(workspaceId: string, projectId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<PendingReview[]> {
  const url = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/reviews`);
  return coalesceRequest(fetcher, url, async () => {
    const reviews = await listReviews(url, fetcher, signal);
    publishProjectDataUpdate({ workspaceId, projectId, section: "reviews", data: reviews });
    return reviews;
  }, signal);
}

async function listReviews(url: string, fetcher: Fetcher, signal?: AbortSignal): Promise<PendingReview[]> {
  const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "İnceleme kuyruğu yüklenemedi.");
  return payload.items.map((item: { id: string; subject_ref: string; state: "PENDING"; detail?: PendingReview["detail"] }) => ({ id: item.id, subjectRef: item.subject_ref, state: item.state, detail: item.detail ?? {} }));
}

export async function submitReviewDecision(reviewItemId: string, decision: ReviewDecision["decision"], payload: Record<string, unknown>, bearerToken: string, fetcher: Fetcher = fetch): Promise<ReviewDecision> {
  const response = await fetcher(apiPath(`/reviews/${encodeURIComponent(reviewItemId)}/decisions`), {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${bearerToken}` },
    body: JSON.stringify({ decision, payload }),
  });
  const body = await response.json();
  if (!response.ok) throw new Error(body.detail ?? "İnceleme kararı kaydedilemedi.");
  return { id: body.id, decision: body.decision, actorId: body.actor_id, jobState: body.job_state };
}
import { apiPath } from "../../api";
import { coalesceRequest } from "../../apiRequestCoalescer";
import { publishProjectDataUpdate } from "../../projectDataUpdates";
