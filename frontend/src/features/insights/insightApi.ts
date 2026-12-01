export type ProjectDataset = { id: string; name: string };
export type ConnectionRecord = {
  id: string; leftDatasetId: string; rightDatasetId: string;
  result: { status: string; key?: string; right_key?: string; coverage: number; cardinality: string; explanation: string; measures?: { semantic: { score: number }; type: { left: string; right: string; compatible: boolean }; time_granularity: { status: string; left?: string | null; right?: string | null } } };
  createdAt: string;
};
export type ProjectInsight = {
  id: string; datasetId: string; result: { status: string; title: string; summary: string; confidence: { score: number; label: string }; evidence: { summary?: Record<string, unknown>; limitations: string[]; trace: Record<string, unknown> } };
  evidence: { summary?: Record<string, unknown>; limitations: string[]; trace: Record<string, unknown> };
  createdAt: string;
};
export type InsightWorkspaceItem = ProjectInsight & {
  source: { name: string; type: string | null; kind: string | null; count?: number; names?: string[] };
  summaryKind: string | null;
  chart: { kind: "SINGLE_SHARE"; label: string; value: number; total: number; share?: number | null } | null;
  recommendation: { title: string; detail: string; measure?: string; limitations: string[] };
};
export type InsightWorkspaceOverview = {
  summary: { sourceCount: number; structuredSourceCount: number; structuredRecordCount: number; verifiedInsightCount: number };
  items: InsightWorkspaceItem[];
};
export type AIExplanation = {
  id: string; state: "pending" | "completed" | "rejected" | "unavailable";
  content: { summary: string; evidence?: string; limitations: string[]; next_check: string; action_reason?: string } | null;
  errorCode: string | null; createdAt: string; completedAt: string | null;
};
export type AIExplanationJobStart = { jobId: string; state: string; currentStep: string };
export type AIExplanationJobResult = AIExplanationJobStart & { result?: AIExplanation };
export type AskAIJobStart = { jobId: string; state: string; currentStep: string };
export type AskAIJobResult = AskAIJobStart & { result?: AIExplanation };
type Fetcher = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;
const root = (workspaceId: string, projectId: string) => apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}`);

async function payload(response: Response, fallback: string) {
  const body = await response.json();
  if (!response.ok) throw new Error(body.detail ?? fallback);
  return body;
}
export async function listProjectDatasets(workspaceId: string, projectId: string, fetcher: Fetcher = fetch): Promise<ProjectDataset[]> {
  const body = await payload(await fetcher(`${root(workspaceId, projectId)}/datasets`), "Veri setleri yüklenemedi.");
  return body.items;
}
const connection = (item: { id: string; left_dataset_id: string; right_dataset_id: string; result: ConnectionRecord["result"]; created_at: string }): ConnectionRecord => ({ id: item.id, leftDatasetId: item.left_dataset_id, rightDatasetId: item.right_dataset_id, result: item.result, createdAt: item.created_at });
export async function listProjectConnections(workspaceId: string, projectId: string, fetcher: Fetcher = fetch): Promise<ConnectionRecord[]> {
  const body = await payload(await fetcher(`${root(workspaceId, projectId)}/connections`), "Bağlantılar yüklenemedi.");
  return body.items.map(connection);
}
export async function createProjectConnection(workspaceId: string, projectId: string, leftDatasetId: string, rightDatasetId: string, fetcher: Fetcher = fetch): Promise<ConnectionRecord> {
  return connection(await payload(await fetcher(`${root(workspaceId, projectId)}/connections`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ left_dataset_id: leftDatasetId, right_dataset_id: rightDatasetId }) }), "Bağlantı oluşturulamadı."));
}
const insight = (item: { id: string; dataset_id: string; result: ProjectInsight["result"]; evidence: ProjectInsight["evidence"]; created_at: string }): ProjectInsight => ({ id: item.id, datasetId: item.dataset_id, result: item.result, evidence: item.evidence, createdAt: item.created_at });
export async function listProjectInsights(workspaceId: string, projectId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ProjectInsight[]> {
  const url = `${root(workspaceId, projectId)}/insights`;
  return coalesceRequest(fetcher, url, async () => {
    const response = signal ? await fetcher(url, { signal }) : await fetcher(url);
    const body = await payload(response, "İçgörüler yüklenemedi.");
    const insights = body.items.map(insight);
    publishProjectDataUpdate({ workspaceId, projectId, section: "insights", data: insights });
    return insights;
  }, signal);
}
export async function getProjectInsightWorkspaceOverview(workspaceId: string, projectId: string, fetcher: Fetcher = fetch): Promise<InsightWorkspaceOverview> {
  const body = await payload(await fetcher(root(workspaceId, projectId) + "/insights/overview"), "İçgörü çalışma alanı yüklenemedi.");
  return {
    summary: {
      sourceCount: body.summary.source_count,
      structuredSourceCount: body.summary.structured_source_count,
      structuredRecordCount: body.summary.structured_record_count,
      verifiedInsightCount: body.summary.verified_insight_count,
    },
    items: body.items.map((item: {
      id: string; dataset_id: string; result: ProjectInsight["result"]; evidence: ProjectInsight["evidence"]; created_at: string;
      source: { name: string; type: string | null; kind: string | null; count?: number; names?: string[] }; summary_kind: string | null;
      chart: { kind: "SINGLE_SHARE"; label: string; value: number; total: number; share?: number | null } | null;
      recommendation: { title: string; detail: string; measure?: string; limitations: string[] };
    }) => ({
      ...insight(item),
      source: item.source,
      summaryKind: item.summary_kind,
      chart: item.chart,
      recommendation: item.recommendation,
    })),
  };
}
export async function createProjectInsight(workspaceId: string, projectId: string, datasetId: string, fetcher: Fetcher = fetch): Promise<ProjectInsight> {
  return insight(await payload(await fetcher(`${root(workspaceId, projectId)}/datasets/${encodeURIComponent(datasetId)}/insights`, { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }), "İçgörü doğrulanamadı."));
}
const aiExplanation = (item: { id: string; state: AIExplanation["state"]; content: AIExplanation["content"]; error_code: string | null; created_at: string; completed_at: string | null }): AIExplanation => ({ id: item.id, state: item.state, content: item.content, errorCode: item.error_code, createdAt: item.created_at, completedAt: item.completed_at });
export async function createAIExplanation(workspaceId: string, projectId: string, insightId: string, fetcher: Fetcher = fetch): Promise<AIExplanation> {
  return aiExplanation(await payload(await fetcher(`${root(workspaceId, projectId)}/insights/${encodeURIComponent(insightId)}/ai-explanations`, { method: "POST" }), "AI açıklaması oluşturulamadı."));
}
export async function startAIExplanationJob(workspaceId: string, projectId: string, insightId: string, fetcher: Fetcher = fetch): Promise<AIExplanationJobStart> {
  const body = await payload(await fetcher(`${root(workspaceId, projectId)}/insights/${encodeURIComponent(insightId)}/ai-explanations/jobs`, { method: "POST" }), "AI açıklaması kuyruğa alınamadı.");
  return { jobId: body.id, state: body.state, currentStep: body.current_step };
}
export async function getAIExplanationJob(workspaceId: string, projectId: string, insightId: string, jobId: string, fetcher: Fetcher = fetch): Promise<AIExplanationJobResult> {
  const body = await payload(await fetcher(`${root(workspaceId, projectId)}/insights/${encodeURIComponent(insightId)}/ai-explanations/jobs/${encodeURIComponent(jobId)}`), "AI açıklaması işi yüklenemedi.");
  return { jobId: body.id, state: body.state, currentStep: body.current_step, ...(body.result ? { result: aiExplanation(body.result) } : {}) };
}
export async function askAI(workspaceId: string, projectId: string, question: string, insightId: string, fetcher: Fetcher = fetch): Promise<AIExplanation> {
  return aiExplanation(await payload(await fetcher(`${root(workspaceId, projectId)}/ask-ai`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question, insight_ids: [insightId] }) }), "Kanıta soru sorulamadı."));
}
export async function startAskAIJob(workspaceId: string, projectId: string, question: string, insightId: string, fetcher: Fetcher = fetch): Promise<AskAIJobStart> {
  const body = await payload(await fetcher(`${root(workspaceId, projectId)}/ask-ai/jobs`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question, insight_ids: [insightId] }) }), "Soru kuyruğa alınamadı.");
  return { jobId: body.id, state: body.state, currentStep: body.current_step };
}
export async function getAskAIJob(workspaceId: string, projectId: string, jobId: string, fetcher: Fetcher = fetch): Promise<AskAIJobResult> {
  const body = await payload(await fetcher(`${root(workspaceId, projectId)}/ask-ai/jobs/${encodeURIComponent(jobId)}`), "Kanıta soru işi yüklenemedi.");
  return { jobId: body.id, state: body.state, currentStep: body.current_step, ...(body.result ? { result: aiExplanation(body.result) } : {}) };
}
import { apiPath } from "../../api";
import { coalesceRequest } from "../../apiRequestCoalescer";
import { publishProjectDataUpdate } from "../../projectDataUpdates";
