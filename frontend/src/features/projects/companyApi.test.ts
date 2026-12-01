import { describe, expect, it, vi } from "vitest";
import { CompanyDeletionBlockedError, createCompany, createProject, deleteCompany, deleteProject, listCompanies, listProjects } from "./companyApi";

describe("company API", () => {
  it("loads companies with their project counts for a workspace", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [{ id: "cmp_1", name: "Kuzey Yıldızı", project_count: 2 }] }), { status: 200 }));

    await expect(listCompanies("workspace_1", fetcher)).resolves.toEqual([{ id: "cmp_1", name: "Kuzey Yıldızı", projectCount: 2 }]);
  });

  it("loads the selected company's projects", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [{ id: "prj_1", name: "Satış", objective: "Geliri incele", status: "ACTIVE", created_at: "2026-08-17T18:00:00Z" }] }), { status: 200 }));
    const controller = new AbortController();

    await expect(listProjects("workspace_1", "cmp_1", fetcher, controller.signal)).resolves.toMatchObject([{ id: "prj_1", name: "Satış", objective: "Geliri incele", status: "ACTIVE", createdAt: "2026-08-17T18:00:00Z", datasetCount: 0, workspaceStatus: "VERI_BEKLIYOR" }]);
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/workspace_1/companies/cmp_1/projects", { signal: controller.signal });
  });

  it("creates a company from its name", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "cmp_2", name: "DöngürÇingin" }), { status: 201 }));

    await expect(createCompany("workspace_1", "DöngürÇingin", fetcher)).resolves.toEqual({ id: "cmp_2", name: "DöngürÇingin", projectCount: 0 });
  });

  it("creates a project under the selected company", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "prj_2", name: "Stok analizi", objective: "Stok kapsamı", status: "ACTIVE", created_at: "2026-08-17T18:00:00Z" }), { status: 201 }));

    await expect(createProject("workspace_1", "cmp_1", "Stok analizi", "Stok kapsamı", fetcher)).resolves.toMatchObject({ id: "prj_2", name: "Stok analizi", objective: "Stok kapsamı", status: "ACTIVE", createdAt: "2026-08-17T18:00:00Z", datasetCount: 0, workspaceStatus: "VERI_BEKLIYOR" });
  });

  it("deletes only the requested project", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "prj_2", name: "Stok analizi", company_id: "cmp_1" }), { status: 200 }));

    await expect(deleteProject("workspace_1", "prj_2", fetcher)).resolves.toEqual({ id: "prj_2", name: "Stok analizi", companyId: "cmp_1" });
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/workspace_1/projects/prj_2", { method: "DELETE" });
  });

  it("deletes a company and reports the number of its deleted projects", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "cmp_1", name: "Kuzey Yıldızı", deleted_project_count: 2 }), { status: 200 }));

    await expect(deleteCompany("workspace_1", "cmp_1", fetcher)).resolves.toEqual({ id: "cmp_1", name: "Kuzey Yıldızı", deletedProjectCount: 2 });
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/workspace_1/companies/cmp_1", { method: "DELETE" });
  });

  it("preserves structured blocking projects when company deletion is rejected", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({
      detail: 'Açık işi olan projeler: "Satış". Silmeden önce bu işleri iptal edin veya tamamlayın.',
      code: "OPEN_PROJECT_JOBS",
      blocking_project_count: 1,
      blocking_projects: [{ id: "prj_1", name: "Satış" }],
    }), { status: 409 }));

    const error = await deleteCompany("workspace_1", "cmp_1", fetcher).catch((reason: unknown) => reason);

    expect(error).toBeInstanceOf(CompanyDeletionBlockedError);
    expect(error).toMatchObject({
      message: 'Açık işi olan projeler: "Satış". Silmeden önce bu işleri iptal edin veya tamamlayın.',
      code: "OPEN_PROJECT_JOBS",
      blockingProjects: [{ id: "prj_1", name: "Satış" }],
      blockingProjectCount: 1,
    });
  });
});
