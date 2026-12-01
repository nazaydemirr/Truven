export type CompanySummary = { id: string; name: string; projectCount: number };
export type ProjectSummary = { id: string; name: string; objective: string | null; status: string; createdAt: string; datasetCount: number; insightCount: number; reportCount: number; reviewCount: number; lastActivityAt: string; lastActivityType: string; workspaceStatus: string };
export type BlockingProject = { id: string; name: string };
type Fetcher = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;

export class CompanyDeletionBlockedError extends Error {
  readonly code = "OPEN_PROJECT_JOBS";

  constructor(message: string, readonly blockingProjects: BlockingProject[], readonly blockingProjectCount: number) {
    super(message);
    this.name = "CompanyDeletionBlockedError";
  }
}

export async function listCompanies(workspaceId: string, fetcher: Fetcher = fetch): Promise<CompanySummary[]> {
  const response = await fetcher(`/api/workspaces/${encodeURIComponent(workspaceId)}/companies`);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Şirketler yüklenemedi.");
  return payload.items.map((item: { id: string; name: string; project_count: number }) => ({ id: item.id, name: item.name, projectCount: item.project_count }));
}

export async function createCompany(workspaceId: string, name: string, fetcher: Fetcher = fetch): Promise<CompanySummary> {
  const response = await fetcher(`/api/workspaces/${encodeURIComponent(workspaceId)}/companies`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Şirket oluşturulamadı.");
  return { id: payload.id, name: payload.name, projectCount: 0 };
}

export async function listProjects(workspaceId: string, companyId: string, fetcher: Fetcher = fetch, signal?: AbortSignal): Promise<ProjectSummary[]> {
  const response = await fetcher(`/api/workspaces/${encodeURIComponent(workspaceId)}/companies/${encodeURIComponent(companyId)}/projects`, signal ? { signal } : undefined);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Projeler yüklenemedi.");
  return payload.items.map((item: { id: string; name: string; objective: string | null; status: string; created_at: string; dataset_count?: number; insight_count?: number; report_count?: number; review_count?: number; last_activity_at?: string; last_activity_type?: string; workspace_status?: string }) => ({ id: item.id, name: item.name, objective: item.objective, status: item.status, createdAt: item.created_at, datasetCount: item.dataset_count ?? 0, insightCount: item.insight_count ?? 0, reportCount: item.report_count ?? 0, reviewCount: item.review_count ?? 0, lastActivityAt: item.last_activity_at ?? item.created_at, lastActivityType: item.last_activity_type ?? "PROJECT_CREATED", workspaceStatus: item.workspace_status ?? "VERI_BEKLIYOR" }));
}

export async function createProject(workspaceId: string, companyId: string, name: string, objective: string, fetcher: Fetcher = fetch): Promise<ProjectSummary> {
  const response = await fetcher(`/api/workspaces/${encodeURIComponent(workspaceId)}/companies/${encodeURIComponent(companyId)}/projects`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name, objective: objective || null }) });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Proje oluşturulamadı.");
  return { id: payload.id, name: payload.name, objective: payload.objective, status: payload.status, createdAt: payload.created_at, datasetCount: 0, insightCount: 0, reportCount: 0, reviewCount: 0, lastActivityAt: payload.created_at, lastActivityType: "PROJECT_CREATED", workspaceStatus: "VERI_BEKLIYOR" };
}

export async function updateProjectStatus(workspaceId: string, projectId: string, status: "ACTIVE" | "ARCHIVED", fetcher: Fetcher = fetch): Promise<ProjectSummary> {
  const response = await fetcher(`/api/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ status }) });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Proje durumu güncellenemedi.");
  return { id: payload.id, name: payload.name, objective: payload.objective, status: payload.status, createdAt: payload.created_at, datasetCount: payload.dataset_count ?? 0, insightCount: payload.insight_count ?? 0, reportCount: payload.report_count ?? 0, reviewCount: payload.review_count ?? 0, lastActivityAt: payload.last_activity_at ?? payload.created_at, lastActivityType: payload.last_activity_type ?? "PROJECT_CREATED", workspaceStatus: payload.workspace_status ?? "VERI_BEKLIYOR" };
}

export async function deleteProject(workspaceId: string, projectId: string, fetcher: Fetcher = fetch): Promise<{ id: string; name: string; companyId: string }> {
  const response = await fetcher(`/api/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}`, { method: "DELETE" });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail ?? "Proje silinemedi.");
  return { id: payload.id, name: payload.name, companyId: payload.company_id };
}

export async function deleteCompany(workspaceId: string, companyId: string, fetcher: Fetcher = fetch): Promise<{ id: string; name: string; deletedProjectCount: number }> {
  const response = await fetcher(`/api/workspaces/${encodeURIComponent(workspaceId)}/companies/${encodeURIComponent(companyId)}`, { method: "DELETE" });
  const payload = await response.json();
  if (!response.ok) {
    const message = typeof payload.detail === "string" ? payload.detail : "Şirket silinemedi.";
    if (response.status === 409 && payload.code === "OPEN_PROJECT_JOBS" && Array.isArray(payload.blocking_projects)) {
      const blockingProjects = payload.blocking_projects
        .filter((item: unknown): item is { id: string; name: string } => Boolean(item) && typeof (item as { id?: unknown }).id === "string" && typeof (item as { name?: unknown }).name === "string")
        .slice(0, 20)
        .map((item: { id: string; name: string }) => ({ id: item.id, name: item.name }));
      const count = typeof payload.blocking_project_count === "number" ? Math.max(blockingProjects.length, payload.blocking_project_count) : blockingProjects.length;
      throw new CompanyDeletionBlockedError(message, blockingProjects, count);
    }
    throw new Error(message);
  }
  return { id: payload.id, name: payload.name, deletedProjectCount: payload.deleted_project_count };
}
