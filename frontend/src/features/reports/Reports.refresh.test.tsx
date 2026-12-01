// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Reports } from "./Reports";

async function flushEffects() {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

async function flushPromises() {
  await act(async () => {
    await Promise.resolve();
    await Promise.resolve();
  });
}

function responseFor(projectId: string, section: string) {
  const suffix = projectId.slice(-1);
  if (section === "exports") {
    return new Response(JSON.stringify({ items: [{ id: `export_${suffix}`, name: `Proje ${suffix} raporu`, export_type: "PDF", state: "COMPLETED", created_at: "2026-10-27T10:00:00Z" }] }), { status: 200 });
  }
  if (section === "clean-versions") {
    return new Response(JSON.stringify({ items: [{ id: `version_${suffix}`, dataset_id: `dataset_${suffix}`, dataset_name: `Proje ${suffix} temiz veri`, row_count: Number(suffix), created_at: "2026-10-27T10:00:00Z" }] }), { status: 200 });
  }
  return new Response(JSON.stringify({ items: [{ id: `insight_${suffix}`, result: { title: `Proje ${suffix} içgörüsü`, summary: `Proje ${suffix} özeti`, confidence: { score: 82, label: "Yüksek" }, evidence: { limitations: ["Nedensellik yok"] } } }] }), { status: 200 });
}

describe("Reports initial data lifecycle", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts the old project package, ignores late responses, and cancels on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const signals = new Map<string, AbortSignal>();
    const resolvers = new Map<string, (response: Response) => void>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const match = String(input).match(/\/projects\/(project_[123])\/(exports|clean-versions|insights)$/);
      if (!match) return Promise.resolve(new Response(JSON.stringify({ detail: "Unexpected request" }), { status: 404 }));
      const [, projectId, section] = match;
      const key = `${projectId}:${section}`;
      if (init?.signal) signals.set(key, init.signal);
      if (projectId === "project_2") return Promise.resolve(responseFor(projectId, section));
      return new Promise<Response>((resolve) => resolvers.set(key, resolve));
    }));
    const host = document.createElement("div");
    const root = createRoot(host);
    const renderReports = (projectId: string) => <Reports workspaceId="workspace_1" projectId={projectId} projectName={`Proje ${projectId.slice(-1)}`} />;

    await act(async () => root.render(renderReports("project_1")));
    await flushEffects();
    expect(signals.size).toBe(3);

    await act(async () => root.render(renderReports("project_2")));
    await flushEffects();
    expect([...signals.entries()].filter(([key]) => key.startsWith("project_1:")).every(([, signal]) => signal.aborted)).toBe(true);
    expect(host.textContent).toContain("Proje 2 raporu");
    expect(host.textContent).toContain("Proje 2 içgörüsü");
    expect(host.textContent).toContain("Proje 2 temiz veri");

    await act(async () => {
      for (const section of ["exports", "clean-versions", "insights"]) {
        resolvers.get(`project_1:${section}`)?.(responseFor("project_1", section));
      }
    });
    await flushEffects();
    expect(host.textContent).not.toContain("Proje 1 raporu");
    expect(host.textContent).not.toContain("Proje 1 içgörüsü");
    expect(host.textContent).not.toContain("Proje 1 temiz veri");
    expect(host.textContent).toContain("Proje 2 raporu");

    await act(async () => root.render(renderReports("project_3")));
    await flushEffects();
    expect([...signals.entries()].filter(([key]) => key.startsWith("project_2:")).every(([, signal]) => signal.aborted)).toBe(true);
    expect([...signals.entries()].filter(([key]) => key.startsWith("project_3:")).every(([, signal]) => !signal.aborted)).toBe(true);

    await act(async () => root.unmount());
    expect([...signals.entries()].filter(([key]) => key.startsWith("project_3:")).every(([, signal]) => signal.aborted)).toBe(true);
  });

  it("isolates clean export polling to its project and selected version", async () => {
    vi.useFakeTimers();
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const pollingSignals = new Map<string, AbortSignal>();
    const pollingResolvers = new Map<string, (response: Response) => void>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const projectMatch = url.match(/\/projects\/(project_[12])\//);
      const projectId = projectMatch?.[1];
      if (!projectId) return Promise.resolve(new Response(JSON.stringify({ detail: "Unexpected request" }), { status: 404 }));
      const suffix = projectId.slice(-1);
      if (url.endsWith("/exports") && !init?.method) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/clean-versions")) return Promise.resolve(responseFor(projectId, "clean-versions"));
      if (url.endsWith("/insights")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith(`/dataset-versions/version_${suffix}/exports/CSV/jobs`) && init?.method === "POST") {
        return Promise.resolve(new Response(JSON.stringify({ id: `job_export_${suffix}`, state: "QUEUED", current_step: "clean-export-planning" }), { status: 202 }));
      }
      if (url.endsWith(`/dataset-versions/version_${suffix}/exports/CSV/jobs/job_export_${suffix}`)) {
        if (init?.signal) pollingSignals.set(projectId, init.signal);
        return new Promise<Response>((resolve) => pollingResolvers.set(projectId, resolve));
      }
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const host = document.createElement("div");
    const root = createRoot(host);
    const renderReports = (projectId: string) => <Reports workspaceId="workspace_1" projectId={projectId} projectName={`Proje ${projectId.slice(-1)}`} />;
    const clickCsvExport = async () => {
      const button = [...host.querySelectorAll("button")].find((item) => item.textContent?.includes("CSV hazırla"));
      expect(button).toBeTruthy();
      await act(async () => button?.dispatchEvent(new MouseEvent("click", { bubbles: true })));
      await flushPromises();
      await act(async () => vi.advanceTimersByTimeAsync(900));
      await flushPromises();
    };

    await act(async () => root.render(renderReports("project_1")));
    await flushPromises();
    await clickCsvExport();
    expect(pollingSignals.get("project_1")?.aborted).toBe(false);

    await act(async () => root.render(renderReports("project_2")));
    await flushPromises();
    expect(pollingSignals.get("project_1")?.aborted).toBe(true);
    expect(host.textContent).not.toContain("CSV indir");
    expect(host.querySelector('[role="alert"]')).toBeNull();

    await act(async () => pollingResolvers.get("project_1")?.(new Response(JSON.stringify({ id: "job_export_1", state: "COMPLETED", current_step: "clean-export-complete", result: { id: "old_export", name: "Eski proje temiz veri", export_type: "CSV", state: "COMPLETED", created_at: "2026-10-27T10:00:00Z" } }), { status: 200 })));
    await flushPromises();
    expect(host.textContent).not.toContain("CSV indir");
    expect(host.textContent).not.toContain("Eski proje temiz veri");
    expect(host.querySelector('[role="alert"]')).toBeNull();

    await clickCsvExport();
    expect(pollingSignals.get("project_2")?.aborted).toBe(false);
    await act(async () => root.unmount());
    expect(pollingSignals.get("project_2")?.aborted).toBe(true);
    pollingResolvers.get("project_2")?.(new Response(JSON.stringify({ id: "job_export_2", state: "COMPLETED" }), { status: 200 }));
    await flushPromises();
  });

  it("isolates project package polling to the project lifecycle", async () => {
    vi.useFakeTimers();
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const pollingSignals = new Map<string, AbortSignal>();
    const pollingResolvers = new Map<string, (response: Response) => void>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const projectMatch = url.match(/\/projects\/(project_[12])\//);
      const projectId = projectMatch?.[1];
      if (!projectId) return Promise.resolve(new Response(JSON.stringify({ detail: "Unexpected request" }), { status: 404 }));
      const suffix = projectId.slice(-1);
      if (url.endsWith("/exports") && !init?.method) return Promise.resolve(responseFor(projectId, "exports"));
      if (url.endsWith("/clean-versions")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/insights")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/exports/project-package/jobs") && init?.method === "POST") {
        return Promise.resolve(new Response(JSON.stringify({ id: `job_package_${suffix}`, state: "QUEUED", current_step: "export-package-planning" }), { status: 202 }));
      }
      if (url.endsWith(`/exports/project-package/jobs/job_package_${suffix}`)) {
        if (init?.signal) pollingSignals.set(projectId, init.signal);
        return new Promise<Response>((resolve) => pollingResolvers.set(projectId, resolve));
      }
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const host = document.createElement("div");
    const root = createRoot(host);
    const renderReports = (projectId: string) => <Reports workspaceId="workspace_1" projectId={projectId} projectName={`Proje ${projectId.slice(-1)}`} />;
    const clickPackageExport = async () => {
      const button = [...host.querySelectorAll("button")].find((item) => item.textContent?.includes("ZIP paketi oluştur"));
      expect(button).toBeTruthy();
      await act(async () => button?.dispatchEvent(new MouseEvent("click", { bubbles: true })));
      await flushPromises();
      await act(async () => vi.advanceTimersByTimeAsync(900));
      await flushPromises();
    };

    await act(async () => root.render(renderReports("project_1")));
    await flushPromises();
    await clickPackageExport();
    expect(pollingSignals.get("project_1")?.aborted).toBe(false);
    expect(host.textContent).toContain("Proje paketi arka planda hazırlanıyor.");

    await act(async () => root.render(renderReports("project_2")));
    await flushPromises();
    expect(pollingSignals.get("project_1")?.aborted).toBe(true);
    expect(host.textContent).not.toContain("Proje paketi arka planda hazırlanıyor.");
    expect(host.textContent).not.toContain("Proje paketi hazırlandı.");

    await act(async () => pollingResolvers.get("project_1")?.(new Response(JSON.stringify({ id: "job_package_1", state: "COMPLETED", current_step: "export-package-complete", result: { id: "old_package", name: "Eski proje paketi", export_type: "ZIP", state: "COMPLETED", created_at: "2026-10-27T10:00:00Z" } }), { status: 200 })));
    await flushPromises();
    expect(host.textContent).not.toContain("Eski proje paketi");
    expect(host.textContent).not.toContain("Proje paketi hazırlandı.");
    expect(host.querySelector('[role="alert"]')).toBeNull();

    await clickPackageExport();
    expect(pollingSignals.get("project_2")?.aborted).toBe(false);
    await act(async () => root.unmount());
    expect(pollingSignals.get("project_2")?.aborted).toBe(true);
    pollingResolvers.get("project_2")?.(new Response(JSON.stringify({ id: "job_package_2", state: "COMPLETED" }), { status: 200 }));
    await flushPromises();
  });

  it("isolates evidence PDF polling to the project and selected insight", async () => {
    vi.useFakeTimers();
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const startCounts = new Map<string, number>();
    const pollingSignals = new Map<string, AbortSignal>();
    const pollingResolvers = new Map<string, (response: Response) => void>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const projectMatch = url.match(/\/projects\/(project_[12])\//);
      const projectId = projectMatch?.[1];
      if (!projectId) return Promise.resolve(new Response(JSON.stringify({ detail: "Unexpected request" }), { status: 404 }));
      const suffix = projectId.slice(-1);
      if (url.endsWith("/exports") && !init?.method) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/clean-versions")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/insights")) {
        return Promise.resolve(new Response(JSON.stringify({ items: [
          { id: `insight_${suffix}_a`, result: { title: `Proje ${suffix} içgörüsü A`, summary: "Birinci kanıt", confidence: { score: 82, label: "Yüksek" }, evidence: { limitations: ["Nedensellik yok"] } } },
          { id: `insight_${suffix}_b`, result: { title: `Proje ${suffix} içgörüsü B`, summary: "İkinci kanıt", confidence: { score: 76, label: "Orta" }, evidence: { limitations: ["Örneklem sınırlı"] } } },
        ] }), { status: 200 }));
      }
      if (url.endsWith("/exports/evidence-pdf/jobs") && init?.method === "POST") {
        const count = (startCounts.get(projectId) ?? 0) + 1;
        startCounts.set(projectId, count);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_evidence_${suffix}_${count}`, state: "QUEUED", current_step: "evidence-pdf-planning" }), { status: 202 }));
      }
      const pollMatch = url.match(/\/exports\/evidence-pdf\/jobs\/(job_evidence_[12]_\d+)$/);
      if (pollMatch) {
        const jobId = pollMatch[1];
        if (init?.signal) pollingSignals.set(jobId, init.signal);
        return new Promise<Response>((resolve) => pollingResolvers.set(jobId, resolve));
      }
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const host = document.createElement("div");
    const root = createRoot(host);
    const renderReports = (projectId: string) => <Reports workspaceId="workspace_1" projectId={projectId} projectName={`Proje ${projectId.slice(-1)}`} />;
    const clickInsight = async (index: number) => {
      const checkbox = host.querySelectorAll<HTMLInputElement>('.manager-insight-selection input[type="checkbox"]')[index];
      expect(checkbox).toBeTruthy();
      await act(async () => checkbox?.dispatchEvent(new MouseEvent("click", { bubbles: true })));
      await flushPromises();
    };
    const startEvidenceExport = async () => {
      const button = [...host.querySelectorAll("button")].find((item) => item.textContent?.includes("Kanıt raporu oluştur"));
      expect(button).toBeTruthy();
      expect(button?.disabled).toBe(false);
      await act(async () => button?.dispatchEvent(new MouseEvent("click", { bubbles: true })));
      await flushPromises();
      await act(async () => vi.advanceTimersByTimeAsync(900));
      await flushPromises();
    };

    await act(async () => root.render(renderReports("project_1")));
    await flushPromises();
    await clickInsight(0);
    await startEvidenceExport();
    expect(pollingSignals.get("job_evidence_1_1")?.aborted).toBe(false);

    await clickInsight(1);
    expect(pollingSignals.get("job_evidence_1_1")?.aborted).toBe(true);
    await act(async () => pollingResolvers.get("job_evidence_1_1")?.(new Response(JSON.stringify({ id: "job_evidence_1_1", state: "COMPLETED", current_step: "evidence-pdf-complete", result: { id: "old_evidence", name: "Eski kanıt raporu", export_type: "PDF", state: "COMPLETED", created_at: "2026-10-27T10:00:00Z" } }), { status: 200 })));
    await flushPromises();
    expect(host.textContent).not.toContain("Eski kanıt raporu");
    expect(host.querySelector('[role="alert"]')).toBeNull();

    await clickInsight(1);
    await startEvidenceExport();
    expect(pollingSignals.get("job_evidence_1_2")?.aborted).toBe(false);
    await act(async () => root.render(renderReports("project_2")));
    await flushPromises();
    expect(pollingSignals.get("job_evidence_1_2")?.aborted).toBe(true);

    await clickInsight(0);
    await startEvidenceExport();
    expect(pollingSignals.get("job_evidence_2_1")?.aborted).toBe(false);
    await act(async () => root.unmount());
    expect(pollingSignals.get("job_evidence_2_1")?.aborted).toBe(true);
    pollingResolvers.get("job_evidence_1_2")?.(new Response(JSON.stringify({ id: "job_evidence_1_2", state: "COMPLETED" }), { status: 200 }));
    pollingResolvers.get("job_evidence_2_1")?.(new Response(JSON.stringify({ id: "job_evidence_2_1", state: "COMPLETED" }), { status: 200 }));
    await flushPromises();
  });

  it("isolates manager preview polling to the project and insight selection", async () => {
    vi.useFakeTimers();
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const startCounts = new Map<string, number>();
    const pollingSignals = new Map<string, AbortSignal>();
    const pollingResolvers = new Map<string, (response: Response) => void>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const projectMatch = url.match(/\/projects\/(project_[12])\//);
      const projectId = projectMatch?.[1];
      if (!projectId) return Promise.resolve(new Response(JSON.stringify({ detail: "Unexpected request" }), { status: 404 }));
      const suffix = projectId.slice(-1);
      if (url.endsWith("/exports") && !init?.method) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/clean-versions")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/insights")) {
        return Promise.resolve(new Response(JSON.stringify({ items: [
          { id: `insight_${suffix}_a`, result: { title: `Proje ${suffix} içgörüsü A`, summary: "Birinci kanıt", confidence: { score: 82, label: "Yüksek" }, evidence: { limitations: ["Nedensellik yok"] } } },
          { id: `insight_${suffix}_b`, result: { title: `Proje ${suffix} içgörüsü B`, summary: "İkinci kanıt", confidence: { score: 76, label: "Orta" }, evidence: { limitations: ["Örneklem sınırlı"] } } },
        ] }), { status: 200 }));
      }
      if (url.endsWith("/manager-report-draft/jobs") && init?.method === "POST") {
        const count = (startCounts.get(projectId) ?? 0) + 1;
        startCounts.set(projectId, count);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_draft_${suffix}_${count}`, state: "QUEUED", current_step: "manager-report-draft-planning" }), { status: 202 }));
      }
      const pollMatch = url.match(/\/manager-report-draft\/jobs\/(job_draft_[12]_\d+)$/);
      if (pollMatch) {
        const jobId = pollMatch[1];
        if (init?.signal) pollingSignals.set(jobId, init.signal);
        return new Promise<Response>((resolve) => pollingResolvers.set(jobId, resolve));
      }
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const host = document.createElement("div");
    const root = createRoot(host);
    const renderReports = (projectId: string) => <Reports workspaceId="workspace_1" projectId={projectId} projectName={`Proje ${projectId.slice(-1)}`} />;
    const clickInsight = async (index: number) => {
      const checkbox = host.querySelectorAll<HTMLInputElement>('.manager-insight-selection input[type="checkbox"]')[index];
      expect(checkbox).toBeTruthy();
      await act(async () => checkbox?.dispatchEvent(new MouseEvent("click", { bubbles: true })));
      await flushPromises();
    };
    const startPreview = async () => {
      const button = [...host.querySelectorAll("button")].find((item) => item.textContent?.includes("Önizlemeyi hazırla"));
      expect(button).toBeTruthy();
      expect(button?.disabled).toBe(false);
      await act(async () => button?.dispatchEvent(new MouseEvent("click", { bubbles: true })));
      await flushPromises();
      await act(async () => vi.advanceTimersByTimeAsync(900));
      await flushPromises();
    };

    await act(async () => root.render(renderReports("project_1")));
    await flushPromises();
    await clickInsight(0);
    await startPreview();
    expect(pollingSignals.get("job_draft_1_1")?.aborted).toBe(false);

    await clickInsight(1);
    expect(pollingSignals.get("job_draft_1_1")?.aborted).toBe(true);
    await act(async () => pollingResolvers.get("job_draft_1_1")?.(new Response(JSON.stringify({ id: "job_draft_1_1", state: "COMPLETED", current_step: "manager-report-draft-complete", result: { state: "FALLBACK", title: "Eski yönetici önizlemesi", executive_summary: "Eski özet", sections: [{ heading: "Eski bölüm", body: "Eski içerik" }], limitations: ["Eski sınırlama"], evidence: { insight_count: 1, analysis_job_ids: ["analysis_old"] } } }), { status: 200 })));
    await flushPromises();
    expect(host.textContent).not.toContain("Eski yönetici önizlemesi");
    expect(host.querySelector('[role="alert"]')).toBeNull();

    await clickInsight(1);
    await startPreview();
    expect(pollingSignals.get("job_draft_1_2")?.aborted).toBe(false);
    await act(async () => root.render(renderReports("project_2")));
    await flushPromises();
    expect(pollingSignals.get("job_draft_1_2")?.aborted).toBe(true);

    await clickInsight(0);
    await startPreview();
    expect(pollingSignals.get("job_draft_2_1")?.aborted).toBe(false);
    await act(async () => root.unmount());
    expect(pollingSignals.get("job_draft_2_1")?.aborted).toBe(true);
    pollingResolvers.get("job_draft_1_2")?.(new Response(JSON.stringify({ id: "job_draft_1_2", state: "COMPLETED" }), { status: 200 }));
    pollingResolvers.get("job_draft_2_1")?.(new Response(JSON.stringify({ id: "job_draft_2_1", state: "COMPLETED" }), { status: 200 }));
    await flushPromises();
  });

  it("isolates manager PDF polling to the project, selection, and preview", async () => {
    vi.useFakeTimers();
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const draftCounts = new Map<string, number>();
    const pdfCounts = new Map<string, number>();
    const pollingSignals = new Map<string, AbortSignal>();
    const pollingResolvers = new Map<string, (response: Response) => void>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const projectMatch = url.match(/\/projects\/(project_[12])\//);
      const projectId = projectMatch?.[1];
      if (!projectId) return Promise.resolve(new Response(JSON.stringify({ detail: "Unexpected request" }), { status: 404 }));
      const suffix = projectId.slice(-1);
      if (url.endsWith("/exports") && !init?.method) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/clean-versions")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/insights")) {
        return Promise.resolve(new Response(JSON.stringify({ items: [
          { id: `insight_${suffix}_a`, result: { title: `Proje ${suffix} içgörüsü A`, summary: "Birinci kanıt", confidence: { score: 82, label: "Yüksek" }, evidence: { limitations: ["Nedensellik yok"] } } },
          { id: `insight_${suffix}_b`, result: { title: `Proje ${suffix} içgörüsü B`, summary: "İkinci kanıt", confidence: { score: 76, label: "Orta" }, evidence: { limitations: ["Örneklem sınırlı"] } } },
        ] }), { status: 200 }));
      }
      if (url.endsWith("/manager-report-draft/jobs") && init?.method === "POST") {
        const count = (draftCounts.get(projectId) ?? 0) + 1;
        draftCounts.set(projectId, count);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_draft_pdf_${suffix}_${count}`, state: "QUEUED", current_step: "manager-report-draft-planning" }), { status: 202 }));
      }
      const draftPollMatch = url.match(/\/manager-report-draft\/jobs\/job_draft_pdf_([12])_(\d+)$/);
      if (draftPollMatch) {
        const [, projectSuffix, count] = draftPollMatch;
        return Promise.resolve(new Response(JSON.stringify({ id: `job_draft_pdf_${projectSuffix}_${count}`, state: "COMPLETED", current_step: "manager-report-draft-complete", result: { state: "FALLBACK", title: `Proje ${projectSuffix} önizlemesi ${count}`, executive_summary: "Güncel özet", sections: [{ heading: "Bulgular", body: "Güncel içerik" }], limitations: ["Nedensellik yok"], evidence: { insight_count: 1, analysis_job_ids: [`analysis_${projectSuffix}`] } } }), { status: 200 }));
      }
      if (url.endsWith("/manager-report-pdf/jobs") && init?.method === "POST") {
        const count = (pdfCounts.get(projectId) ?? 0) + 1;
        pdfCounts.set(projectId, count);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_manager_pdf_${suffix}_${count}`, state: "QUEUED", current_step: "combined-manager-report-planning" }), { status: 202 }));
      }
      const pdfPollMatch = url.match(/\/manager-report-pdf\/jobs\/(job_manager_pdf_[12]_\d+)$/);
      if (pdfPollMatch) {
        const jobId = pdfPollMatch[1];
        if (init?.signal) pollingSignals.set(jobId, init.signal);
        return new Promise<Response>((resolve) => pollingResolvers.set(jobId, resolve));
      }
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const host = document.createElement("div");
    const root = createRoot(host);
    const renderReports = (projectId: string) => <Reports workspaceId="workspace_1" projectId={projectId} projectName={`Proje ${projectId.slice(-1)}`} />;
    const clickInsight = async (index: number) => {
      const checkbox = host.querySelectorAll<HTMLInputElement>('.manager-insight-selection input[type="checkbox"]')[index];
      expect(checkbox).toBeTruthy();
      await act(async () => checkbox?.dispatchEvent(new MouseEvent("click", { bubbles: true })));
      await flushPromises();
    };
    const preparePreview = async () => {
      const button = [...host.querySelectorAll("button")].find((item) => item.textContent?.includes("Önizlemeyi hazırla"));
      expect(button).toBeTruthy();
      await act(async () => button?.dispatchEvent(new MouseEvent("click", { bubbles: true })));
      await flushPromises();
      await act(async () => vi.advanceTimersByTimeAsync(900));
      await flushPromises();
      expect(host.textContent).toContain("Güncel özet");
    };
    const startManagerPdf = async () => {
      const button = [...host.querySelectorAll("button")].find((item) => item.textContent?.includes("PDF rapor oluştur"));
      expect(button).toBeTruthy();
      await act(async () => button?.dispatchEvent(new MouseEvent("click", { bubbles: true })));
      await flushPromises();
      await act(async () => vi.advanceTimersByTimeAsync(900));
      await flushPromises();
    };

    await act(async () => root.render(renderReports("project_1")));
    await flushPromises();
    await clickInsight(0);
    await preparePreview();
    await startManagerPdf();
    expect(pollingSignals.get("job_manager_pdf_1_1")?.aborted).toBe(false);

    await clickInsight(1);
    expect(pollingSignals.get("job_manager_pdf_1_1")?.aborted).toBe(true);
    await act(async () => pollingResolvers.get("job_manager_pdf_1_1")?.(new Response(JSON.stringify({ id: "job_manager_pdf_1_1", state: "COMPLETED", current_step: "combined-manager-report-complete", result: { id: "old_manager_pdf", name: "Eski birleşik PDF", export_type: "PDF", state: "COMPLETED", created_at: "2026-10-27T10:00:00Z" } }), { status: 200 })));
    await flushPromises();
    expect(host.textContent).not.toContain("Eski birleşik PDF");
    expect(host.textContent).not.toContain("Kütüphaneye eklendi");
    expect(host.querySelector('[role="alert"]')).toBeNull();

    await clickInsight(1);
    await preparePreview();
    await startManagerPdf();
    expect(pollingSignals.get("job_manager_pdf_1_2")?.aborted).toBe(false);
    await act(async () => root.render(renderReports("project_2")));
    await flushPromises();
    expect(pollingSignals.get("job_manager_pdf_1_2")?.aborted).toBe(true);

    await clickInsight(0);
    await preparePreview();
    await startManagerPdf();
    expect(pollingSignals.get("job_manager_pdf_2_1")?.aborted).toBe(false);
    await act(async () => root.unmount());
    expect(pollingSignals.get("job_manager_pdf_2_1")?.aborted).toBe(true);
    pollingResolvers.get("job_manager_pdf_1_2")?.(new Response(JSON.stringify({ id: "job_manager_pdf_1_2", state: "COMPLETED" }), { status: 200 }));
    pollingResolvers.get("job_manager_pdf_2_1")?.(new Response(JSON.stringify({ id: "job_manager_pdf_2_1", state: "COMPLETED" }), { status: 200 }));
    await flushPromises();
  });
});
