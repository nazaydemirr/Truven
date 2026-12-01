import { describe, expect, it, vi } from "vitest";
import { getCleanVersionExportJob, getCombinedManagerReportDraftJob, getCombinedManagerReportPdfJob, getEvidencePdfExportJob, getProjectExportPackageJob, listProjectCleanVersions, listProjectExports, listProjectReportInsights, startCleanVersionExportJob, startCombinedManagerReportDraftJob, startCombinedManagerReportPdfJob, startEvidencePdfExportJob, startProjectExportPackageJob } from "./reportApi";

describe("report API", () => {
  it("loads export records from the selected project only", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [{ id: "exp_1", name: "Satış raporu", export_type: "PDF", state: "COMPLETED", created_at: "2026-08-12T10:00:00Z" }] }), { status: 200 }));
    const controller = new AbortController();
    await expect(listProjectExports("ws_1", "prj_1", fetcher, controller.signal)).resolves.toEqual([{ id: "exp_1", name: "Satış raporu", exportType: "PDF", state: "COMPLETED", createdAt: "2026-08-12T10:00:00Z" }]);
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/exports", { signal: controller.signal });
  });

  it("loads only the selected project's clean versions", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [{ id: "dsv_clean", dataset_id: "ds_1", dataset_name: "Eylül satışları", row_count: 120, created_at: "2026-08-16T10:00:00Z" }] }), { status: 200 }));
    const controller = new AbortController();

    await expect(listProjectCleanVersions("ws_1", "prj_1", fetcher, controller.signal)).resolves.toEqual([{ id: "dsv_clean", datasetId: "ds_1", datasetName: "Eylül satışları", rowCount: 120, createdAt: "2026-08-16T10:00:00Z" }]);
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/clean-versions", { signal: controller.signal });
  });

  it("loads project insights with the caller's cancellation scope", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [{ id: "ins_1", result: { title: "Gelir artışı", summary: "Gelir yükseldi.", confidence: { score: 82, label: "Yüksek" }, evidence: { limitations: ["Nedensellik yok"] } } }] }), { status: 200 }));
    const controller = new AbortController();

    await expect(listProjectReportInsights("ws_1", "prj_1", fetcher, controller.signal)).resolves.toEqual([{ id: "ins_1", title: "Gelir artışı", summary: "Gelir yükseldi.", confidence: { score: 82, label: "Yüksek" }, limitations: ["Nedensellik yok"] }]);
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/insights", { signal: controller.signal });
  });

  it("starts and polls clean version export creation as a background job", async () => {
    const startFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_clean_export", state: "QUEUED", current_step: "clean-export-planning" }), { status: 202 }));
    await expect(startCleanVersionExportJob("ws_1", "prj_1", "dsv_clean", "XLSX", "Satış temiz veri", startFetcher)).resolves.toEqual({ jobId: "job_clean_export", state: "QUEUED", currentStep: "clean-export-planning" });
    expect(startFetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/dataset-versions/dsv_clean/exports/XLSX/jobs", expect.objectContaining({ method: "POST", body: JSON.stringify({ name: "Satış temiz veri" }) }));

    const resultFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_clean_export", state: "COMPLETED", current_step: "clean-export-complete", result: { id: "exp_xlsx", name: "Satış temiz veri", export_type: "XLSX", state: "COMPLETED", created_at: "2026-08-20T10:00:00Z" } }), { status: 200 }));
    const controller = new AbortController();
    await expect(getCleanVersionExportJob("ws_1", "prj_1", "dsv_clean", "XLSX", "job_clean_export", resultFetcher, controller.signal)).resolves.toMatchObject({ jobId: "job_clean_export", state: "COMPLETED", result: { id: "exp_xlsx", exportType: "XLSX" } });
    expect(resultFetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/dataset-versions/dsv_clean/exports/XLSX/jobs/job_clean_export", { signal: controller.signal });
  });

  it("starts and polls project package creation as a background job", async () => {
    const startFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_zip", state: "QUEUED", current_step: "export-package-planning" }), { status: 202 }));
    await expect(startProjectExportPackageJob("ws_1", "prj_1", "Eylül çıktı paketi", startFetcher)).resolves.toEqual({ jobId: "job_zip", state: "QUEUED", currentStep: "export-package-planning" });
    expect(startFetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/exports/project-package/jobs", expect.objectContaining({ method: "POST", body: JSON.stringify({ name: "Eylül çıktı paketi" }) }));

    const resultFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_zip", state: "COMPLETED", current_step: "export-package-complete", result: { id: "exp_zip", name: "Eylül çıktı paketi", export_type: "ZIP", state: "COMPLETED", created_at: "2026-08-20T10:00:00Z" } }), { status: 200 }));
    const controller = new AbortController();
    await expect(getProjectExportPackageJob("ws_1", "prj_1", "job_zip", resultFetcher, controller.signal)).resolves.toMatchObject({ jobId: "job_zip", state: "COMPLETED", result: { id: "exp_zip", exportType: "ZIP" } });
    expect(resultFetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/exports/project-package/jobs/job_zip", { signal: controller.signal });
  });

  it("starts and polls evidence PDF creation as a background job", async () => {
    const evidence = { source: "Nitel kaynak kapsam özeti", scope: "2 kayıt", confidence: "Strong", limitations: "Nedensellik çıkarmaz" };
    const startFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_pdf", state: "QUEUED", current_step: "evidence-pdf-planning" }), { status: 202 }));
    await expect(startEvidencePdfExportJob("ws_1", "prj_1", "Nitel kaynak kanıt raporu", evidence, startFetcher)).resolves.toEqual({ jobId: "job_pdf", state: "QUEUED", currentStep: "evidence-pdf-planning" });
    expect(startFetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/exports/evidence-pdf/jobs", expect.objectContaining({ method: "POST", body: JSON.stringify({ name: "Nitel kaynak kanıt raporu", evidence }) }));

    const resultFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_pdf", state: "COMPLETED", current_step: "evidence-pdf-complete", result: { id: "exp_pdf", name: "Nitel kaynak kanıt raporu", export_type: "PDF", state: "COMPLETED", created_at: "2026-08-20T10:00:00Z" } }), { status: 200 }));
    const controller = new AbortController();
    await expect(getEvidencePdfExportJob("ws_1", "prj_1", "job_pdf", resultFetcher, controller.signal)).resolves.toMatchObject({ jobId: "job_pdf", state: "COMPLETED", result: { id: "exp_pdf", exportType: "PDF" } });
    expect(resultFetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/exports/evidence-pdf/jobs/job_pdf", { signal: controller.signal });
  });

  it("starts and polls a combined management-report draft as a background job", async () => {
    const startFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_draft", state: "QUEUED", current_step: "manager-report-draft-planning" }), { status: 202 }));
    await expect(startCombinedManagerReportDraftJob("ws_1", "prj_1", ["ins_1"], startFetcher)).resolves.toEqual({ jobId: "job_draft", state: "QUEUED", currentStep: "manager-report-draft-planning" });
    expect(startFetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/manager-report-draft/jobs", expect.objectContaining({ method: "POST", body: JSON.stringify({ insight_ids: ["ins_1"] }) }));

    const resultFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_draft", state: "COMPLETED", current_step: "manager-report-draft-complete", result: { state: "FALLBACK", title: "Eylül için birleşik yönetici özeti", executive_summary: "Kısa özet", sections: [{ heading: "Gelir", body: "İzmir öne çıktı." }], limitations: ["Nedensellik yok"], evidence: { insight_count: 1, analysis_job_ids: ["job_1"] } } }), { status: 200 }));
    const controller = new AbortController();
    await expect(getCombinedManagerReportDraftJob("ws_1", "prj_1", "job_draft", resultFetcher, controller.signal)).resolves.toMatchObject({ jobId: "job_draft", state: "COMPLETED", result: { title: "Eylül için birleşik yönetici özeti", executiveSummary: "Kısa özet", evidence: { insightCount: 1 } } });
    expect(resultFetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/manager-report-draft/jobs/job_draft", { signal: controller.signal });
  });

  it("starts and polls combined management-report PDF creation as a background job", async () => {
    const startFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_pdf", state: "QUEUED", current_step: "combined-manager-report-planning" }), { status: 202 }));
    await expect(startCombinedManagerReportPdfJob("ws_1", "prj_1", ["ins_1"], "Eylül yönetici raporu", startFetcher)).resolves.toEqual({ jobId: "job_pdf", state: "QUEUED", currentStep: "combined-manager-report-planning" });
    expect(startFetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/manager-report-pdf/jobs", expect.objectContaining({ method: "POST", body: JSON.stringify({ insight_ids: ["ins_1"], name: "Eylül yönetici raporu" }) }));

    const resultFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_pdf", state: "COMPLETED", current_step: "combined-manager-report-complete", result: { id: "exp_pdf", name: "Eylül yönetici raporu", export_type: "PDF", state: "COMPLETED", created_at: "2026-08-20T10:00:00Z" } }), { status: 200 }));
    const controller = new AbortController();
    await expect(getCombinedManagerReportPdfJob("ws_1", "prj_1", "job_pdf", resultFetcher, controller.signal)).resolves.toMatchObject({ jobId: "job_pdf", state: "COMPLETED", result: { id: "exp_pdf", exportType: "PDF" } });
    expect(resultFetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/manager-report-pdf/jobs/job_pdf", { signal: controller.signal });
  });

});
