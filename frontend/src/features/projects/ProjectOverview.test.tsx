// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { renderToString } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ProjectOverview } from "./ProjectOverview";
import { getProjectOverviewStatus } from "./projectOverviewState";
import { publishProjectDataUpdate } from "../../projectDataUpdates";

const data = {
  datasets: [{ id: "sales", name: "Eylül satışları" }, { id: "comments", name: "Müşteri yorumları" }],
  reviews: [],
  insights: [{ id: "ins-sales", datasetId: "sales", createdAt: "2026-08-26", result: { status: "VERIFIED", title: "Gelir artışı görüldü", summary: "Gelir önceki döneme göre daha yüksek görünüyor.", confidence: { score: 80, label: "Güçlü" }, evidence: { limitations: [], trace: {} } }, evidence: { limitations: [], trace: {} } }],
};

describe("Project overview", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("shows the selected project's workflow and individual sources", () => {
    const html = renderToString(<ProjectOverview workspaceId="ws" projectId="project" projectName="Eylül analizi" initialData={data} onOpenData={() => undefined} onOpenInsights={() => undefined} onOpenReviews={() => undefined} />);

    expect(html).toContain("Eylül analizi");
    expect(html).toContain("İçgörüler hazır");
    expect(html).toContain("Kaynak durumu");
    expect(html).toContain("Eylül satışları");
    expect(html).toContain("Veri hazırlığı");
    expect(html).toContain("Sonraki adım");

    const rendered = new DOMParser().parseFromString(html, "text/html");
    expect(rendered.querySelector("h1#project-overview-title")?.textContent).toBe("Eylül analizi");
    expect(rendered.querySelectorAll("h1")).toHaveLength(1);
    expect(rendered.querySelectorAll("h2")).toHaveLength(0);
  });

  it("derives the next action from the project's real readiness", () => {
    const waiting = getProjectOverviewStatus({ sourceCount: 0, reviewSourceCount: 0, structuredCount: 0, eligibleSourceCount: 0, reviewCount: 0, insightCount: 0 });
    const review = getProjectOverviewStatus({ sourceCount: 3, reviewSourceCount: 1, structuredCount: 20, eligibleSourceCount: 2, reviewCount: 0, insightCount: 0 });
    const ready = getProjectOverviewStatus({ sourceCount: 2, reviewSourceCount: 0, structuredCount: 20, eligibleSourceCount: 2, reviewCount: 0, insightCount: 0 });
    const complete = getProjectOverviewStatus({ sourceCount: 2, reviewSourceCount: 0, structuredCount: 20, eligibleSourceCount: 2, reviewCount: 0, insightCount: 4 });

    expect(waiting).toMatchObject({ label: "Kaynak bekliyor", actionTarget: "data" });
    expect(review).toMatchObject({ label: "Doğrulama gerekli", actionTarget: "data" });
    expect(ready).toMatchObject({ label: "Analize hazır", actionTarget: "data" });
    expect(complete).toMatchObject({ label: "İçgörüler hazır", actionTarget: "insights" });
    expect(ready.flow.map((step) => step.state)).toEqual(["complete", "complete", "active", "pending"]);
  });

  it("guides the user to review when a project has pending decisions", () => {
    const html = renderToString(<ProjectOverview workspaceId="ws" projectId="project" projectName="Eylül analizi" initialData={{ ...data, reviews: [{ id: "review-1" }] as never }} onOpenData={() => undefined} onOpenInsights={() => undefined} onOpenReviews={() => undefined} />);

    expect(html).toContain("1 kararınızı bekliyor");
    expect(html).toContain("Kararları incele");
  });

  it("keeps project activity and source navigation in the overview", () => {
    const html = renderToString(<ProjectOverview workspaceId="ws" projectId="project" projectName="Eylül analizi" initialData={data} onOpenData={() => undefined} onOpenInsights={() => undefined} onOpenReviews={() => undefined} />);

    expect(html).toContain("Proje etkinlikleri");
    expect(html).toContain("Tüm kaynakları görüntüle");
    expect(html).toContain("Müşteri yorumları");
  });

  it("aborts the active dataset request when the project changes or unmounts", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const datasetSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      const datasetMatch = path.match(/\/projects\/(project_[12])\/datasets$/);
      if (datasetMatch) {
        const projectId = datasetMatch[1];
        const signal = init?.signal;
        if (signal) datasetSignals.set(projectId, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      if (/\/projects\/project_[12]\/(insights|reviews|source-inventory)$/.test(path)) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 }));
    }));
    const host = document.createElement("div");
    const root = createRoot(host);
    const renderOverview = (projectId: string) => <ProjectOverview workspaceId="ws" projectId={projectId} projectName={projectId} onOpenData={() => undefined} onOpenInsights={() => undefined} onOpenReviews={() => undefined} />;

    await act(async () => root.render(renderOverview("project_1")));
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)); });
    expect(datasetSignals.get("project_1")?.aborted).toBe(false);

    await act(async () => root.render(renderOverview("project_2")));
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)); });
    expect(datasetSignals.get("project_1")?.aborted).toBe(true);
    expect(datasetSignals.get("project_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(datasetSignals.get("project_2")?.aborted).toBe(true);
  });

  it("aborts the active source inventory request when the project changes or unmounts", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const sourceSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      const sourceMatch = path.match(/\/projects\/(project_[12])\/source-inventory$/);
      if (sourceMatch) {
        const projectId = sourceMatch[1];
        const signal = init?.signal;
        if (signal) sourceSignals.set(projectId, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      if (/\/projects\/project_[12]\/(insights|reviews|datasets)$/.test(path)) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 }));
    }));
    const host = document.createElement("div");
    const root = createRoot(host);
    const renderOverview = (projectId: string) => <ProjectOverview workspaceId="ws" projectId={projectId} projectName={projectId} onOpenData={() => undefined} onOpenInsights={() => undefined} onOpenReviews={() => undefined} />;

    await act(async () => root.render(renderOverview("project_1")));
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)); });
    expect(sourceSignals.get("project_1")?.aborted).toBe(false);

    await act(async () => root.render(renderOverview("project_2")));
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)); });
    expect(sourceSignals.get("project_1")?.aborted).toBe(true);
    expect(sourceSignals.get("project_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(sourceSignals.get("project_2")?.aborted).toBe(true);
  });

  it("keeps successful project sections visible when insights cannot be loaded", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    let insightRequests = 0;
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith("/insights")) {
        insightRequests += 1;
        if (insightRequests === 1) return new Response(JSON.stringify({ detail: "temporary" }), { status: 503 });
        return new Response(JSON.stringify({ items: [{
          id: "ins_1", dataset_id: "sales", created_at: "2026-10-17T08:00:00Z",
          result: { status: "VERIFIED", title: "Satış özeti", summary: "Satışlar doğrulandı.", confidence: { score: 88, label: "Güçlü" }, evidence: { limitations: [], trace: {} } },
          evidence: { limitations: [], trace: {} },
        }] }), { status: 200 });
      }
      if (path.endsWith("/datasets")) return new Response(JSON.stringify({ items: [{ id: "sales", name: "Ekim satışları" }] }), { status: 200 });
      if (path.endsWith("/reviews")) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      if (path.endsWith("/source-inventory")) return new Response(JSON.stringify({ items: [{
        id: "sales", name: "Ekim satışları", source_type: "TABLE", source_kind: "TABLE", readiness: "READY",
        readiness_reason: "Kaynak hazır", analysis_participation: "ELIGIBLE", participation_reason: "Analize katılabilir",
        next_action: "Analizi başlatın", summary: { item_count: 24, field_count: 4, quality_issue_count: 0 },
      }] }), { status: 200 });
      return new Response(JSON.stringify({ detail: "Not found" }), { status: 404 });
    });
    vi.stubGlobal("fetch", fetcher);
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => {
      root.render(<ProjectOverview workspaceId="ws" projectId="project" projectName="Ekim analizi" onOpenData={() => undefined} onOpenInsights={() => undefined} onOpenReviews={() => undefined} />);
      await new Promise((resolve) => setTimeout(resolve, 0));
    });

    expect(host.textContent).toContain("Kısmi görünüm");
    expect(host.textContent).toContain("Şu bölümler geçici olarak alınamadı: içgörüler");
    expect(host.textContent).toContain("Ekim satışları");
    expect(host.textContent).toContain("24 kayıt");
    expect(host.textContent).toContain("Eksik bilgileri yenile");
    expect(host.textContent).not.toContain("Proje özeti yüklenemedi");
    expect(host.textContent).not.toContain("Henüz kaynak eklenmedi");

    await act(async () => publishProjectDataUpdate({
      workspaceId: "ws",
      projectId: "other-project",
      section: "insights",
      data: [{ ...data.insights[0], result: { ...data.insights[0].result, title: "Başka proje içgörüsü" } }],
    }));
    expect(host.textContent).toContain("Kısmi görünüm");
    expect(host.textContent).not.toContain("Başka proje içgörüsü");

    fetcher.mockClear();
    await act(async () => host.querySelector<HTMLButtonElement>(".overview-partial-warning .secondary-action")?.click());
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)); });

    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/insights");
    expect(host.textContent).toContain("İçgörüler hazır");
    expect(host.textContent).toContain("1 hazır");
    expect(host.textContent).toContain("Ekim satışları");
    expect(host.textContent).not.toContain("Kısmi görünüm");
    expect(host.textContent).not.toContain("Bazı bilgiler yenilenemedi");

    await act(async () => root.unmount());
  });
});
