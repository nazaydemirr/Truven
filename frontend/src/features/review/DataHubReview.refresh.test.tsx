// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { closeProjectAnalysisEvidenceHistory, DataHub, focusProjectAnalysisEvidenceAttention, focusProjectAnalysisEvidenceAttentionByKey } from "./DataHubReview";

async function flushEffects() {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

describe("DataHub refresh context", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("shows readiness as waiting for empty projects and preserves the document state across project changes", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      const hasDocument = url.includes("/projects/project_document/");
      let payload: unknown = { columns: [], rows: [], row_count: 0, changes: [], plan_steps: [], history: [], state: "PENDING" };
      if (url.endsWith("/datasets")) payload = { items: hasDocument ? [{ id: "document_1", name: "Belge", raw_version_id: "version_1", import_state: "COMPLETED" }] : [] };
      else if (url.endsWith("/source-inventory")) payload = { items: hasDocument ? [{ id: "document_1", name: "Belge", source_type: "DOCUMENT", source_kind: "DOCUMENT_TEXT", readiness: "READY", readiness_reason: "Hazır", analysis_participation: "ELIGIBLE", participation_reason: "Hazır", next_action: "İncele", summary: { item_count: 1, field_count: 1, quality_issue_count: 0 } }] : [] };
      else if (url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) payload = { items: [] };
      else if (url.endsWith("/analysis/agentic/jobs/latest")) payload = { item: null };
      return Promise.resolve(new Response(JSON.stringify(payload), { status: 200 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const addDataset = vi.fn();
    const renderHub = (projectId: string) => <DataHub onOpenReview={() => undefined} onAddDataset={addDataset} workspaceId="workspace_1" projectId={projectId} />;
    const readinessText = () => container.querySelector('[aria-label="Veri hazırlık durumu"]')?.textContent;
    try {
      await act(async () => root.render(renderHub("project_empty")));
      await flushEffects();
      expect(readinessText()).toContain("Veri kontrolü bekliyor");
      expect(readinessText()).not.toContain("Kaynak yapılandırıldı");
      expect(container.querySelector(".analysis-source-detail")?.textContent).toContain("Henüz kaynak eklenmedi");
      expect(container.querySelector(".analysis-source-detail")?.textContent).not.toContain("çıktı hazırlanıyor");
      expect(container.querySelector(".analysis-lineage")).toBeNull();
      const addButton = container.querySelector<HTMLButtonElement>(".analysis-next-step button");
      expect(addButton?.textContent).toContain("Veri ekle");
      expect(addButton?.disabled).toBe(false);
      await act(async () => addButton?.click());
      expect(addDataset).toHaveBeenCalledOnce();

      await act(async () => root.render(renderHub("project_document")));
      await flushEffects();
      expect(readinessText()).toContain("Kaynak yapılandırıldı");
      expect(container.querySelector(".analysis-source-detail")?.textContent).not.toContain("Henüz kaynak eklenmedi");

      await act(async () => root.render(renderHub("project_empty")));
      await flushEffects();
      expect(readinessText()).toContain("Veri kontrolü bekliyor");
      expect(readinessText()).not.toContain("Kaynak yapılandırıldı");
      expect(container.querySelector(".analysis-next-step")?.textContent).toContain("İlk veri kaynağını ekleyin");
      expect(container.querySelector(".analysis-next-step")?.textContent).not.toContain("Yapılandırılmış çıktıyı kontrol edin");
    } finally {
      await act(async () => root.unmount());
      delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
    }
  });

  it.each(["loading", "error"])("does not claim a project is empty while its source inventory is %s", async (inventoryState) => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/source-inventory")) {
        if (inventoryState === "loading") return new Promise<Response>(() => undefined);
        return Promise.resolve(new Response(JSON.stringify({ detail: "Inventory unavailable" }), { status: 500 }));
      }
      return Promise.resolve(new Response(JSON.stringify(url.endsWith("/latest") ? { item: null } : { items: [] }), { status: 200 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    try {
      await act(async () => root.render(<DataHub onOpenReview={() => undefined} onAddDataset={() => undefined} workspaceId="workspace_1" projectId="project_1" />));
      await flushEffects();
      expect(container.querySelector(".analysis-source-detail")?.textContent).not.toContain("Henüz kaynak eklenmedi");
      expect(container.querySelector(".analysis-next-step")?.textContent).not.toContain("İlk veri kaynağını ekleyin");
    } finally {
      await act(async () => root.unmount());
      delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
    }
  });

  it("aborts the active dataset list when the project changes or unmounts", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const datasetSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const datasetMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (datasetMatch) {
        const projectId = datasetMatch[1];
        const signal = init?.signal;
        if (signal) datasetSignals.set(projectId, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} />;

    await act(async () => root.render(renderHub("project_1")));
    await flushEffects();
    expect(datasetSignals.get("project_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2")));
    await flushEffects();
    expect(datasetSignals.get("project_1")?.aborted).toBe(true);
    expect(datasetSignals.get("project_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(datasetSignals.get("project_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts the active source inventory when the project changes or unmounts", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const inventorySignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const inventoryMatch = url.match(/\/projects\/(project_[12])\/source-inventory$/);
      if (inventoryMatch) {
        const projectId = inventoryMatch[1];
        const signal = init?.signal;
        if (signal) inventorySignals.set(projectId, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      if (url.endsWith("/datasets") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} />;

    await act(async () => root.render(renderHub("project_1")));
    await flushEffects();
    expect(inventorySignals.get("project_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2")));
    await flushEffects();
    expect(inventorySignals.get("project_1")?.aborted).toBe(true);
    expect(inventorySignals.get("project_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(inventorySignals.get("project_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts the active persisted insight list when the project changes or unmounts", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const insightSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const insightMatch = url.match(/\/projects\/(project_[12])\/insights$/);
      if (insightMatch) {
        const projectId = insightMatch[1];
        const signal = init?.signal;
        if (signal) insightSignals.set(projectId, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      if (url.endsWith("/datasets") || url.endsWith("/source-inventory") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} />;

    await act(async () => root.render(renderHub("project_1")));
    await flushEffects();
    expect(insightSignals.get("project_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2")));
    await flushEffects();
    expect(insightSignals.get("project_1")?.aborted).toBe(true);
    expect(insightSignals.get("project_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(insightSignals.get("project_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts the active analysis history list when the project changes or unmounts", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const historySignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const historyMatch = url.match(/\/projects\/(project_[12])\/analysis\/agentic\/jobs\/history$/);
      if (historyMatch) {
        const projectId = historyMatch[1];
        const signal = init?.signal;
        if (signal) historySignals.set(projectId, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      if (url.endsWith("/datasets") || url.endsWith("/source-inventory") || url.endsWith("/insights")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} />;

    await act(async () => root.render(renderHub("project_1")));
    await flushEffects();
    expect(historySignals.get("project_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2")));
    await flushEffects();
    expect(historySignals.get("project_1")?.aborted).toBe(true);
    expect(historySignals.get("project_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(historySignals.get("project_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts the latest analysis restore when the project changes or unmounts", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const restoreSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const restoreMatch = url.match(/\/projects\/(project_[12])\/analysis\/agentic\/jobs\/latest$/);
      if (restoreMatch) {
        const projectId = restoreMatch[1];
        const signal = init?.signal;
        if (signal) restoreSignals.set(projectId, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      if (url.endsWith("/datasets") || url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} />;

    await act(async () => root.render(renderHub("project_1")));
    await flushEffects();
    expect(restoreSignals.get("project_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2")));
    await flushEffects();
    expect(restoreSignals.get("project_1")?.aborted).toBe(true);
    expect(restoreSignals.get("project_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(restoreSignals.get("project_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts the active dataset preview when its project or source changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const previewSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const previewMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/preview$/);
      if (previewMatch) {
        const scope = `${previewMatch[1]}:${previewMatch[2]}`;
        const signal = init?.signal;
        if (signal) previewSignals.set(scope, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 0, changes: [], plan_steps: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} />;

    await act(async () => root.render(renderHub("project_1", "dataset_1")));
    await flushEffects();
    expect(previewSignals.get("project_1:dataset_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2", "dataset_2")));
    await flushEffects();
    expect(previewSignals.get("project_1:dataset_1")?.aborted).toBe(true);
    expect(previewSignals.get("project_2:dataset_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(previewSignals.get("project_2:dataset_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts the active cleaning summary when its project or dataset changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const cleaningSummarySignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const summaryMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/cleaning-summary$/);
      if (summaryMatch) {
        const scope = `${summaryMatch[1]}:${summaryMatch[2]}`;
        const signal = init?.signal;
        if (signal) cleaningSummarySignals.set(scope, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: [], rows: [], row_count: 0 }), { status: 200 }));
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} />;

    await act(async () => root.render(renderHub("project_1", "dataset_1")));
    await flushEffects();
    expect(cleaningSummarySignals.get("project_1:dataset_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2", "dataset_2")));
    await flushEffects();
    expect(cleaningSummarySignals.get("project_1:dataset_1")?.aborted).toBe(true);
    expect(cleaningSummarySignals.get("project_2:dataset_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(cleaningSummarySignals.get("project_2:dataset_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts the active source clean output preview when its project or visual source changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const sourceOutputSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const outputMatch = url.match(/\/projects\/(project_[12])\/datasets\/(source_[12])\/source-clean-output$/);
      if (outputMatch) {
        const scope = `${outputMatch[1]}:${outputMatch[2]}`;
        const signal = init?.signal;
        if (signal) sourceOutputSignals.set(scope, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `source_${suffix}`, name: `Görsel ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      const inventoryMatch = url.match(/\/projects\/(project_[12])\/source-inventory$/);
      if (inventoryMatch) {
        const suffix = inventoryMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `source_${suffix}`, name: `Görsel ${suffix}`, source_type: "IMAGE", source_kind: "FEEDBACK_IMAGE", readiness: "READY", readiness_reason: "Hazır", analysis_participation: "ELIGIBLE", participation_reason: "Hazır", next_action: "İncele", summary: { item_count: 1, field_count: 1, quality_issue_count: 0 } }] }), { status: 200 }));
      }
      if (/\/datasets\/source_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("source_1") ? "source_1" : "source_2", columns: [], rows: [], row_count: 0 }), { status: 200 }));
      if (/\/datasets\/source_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 0, changes: [], plan_steps: [] }), { status: 200 }));
      if (url.endsWith("/source-groups/IMAGE/structured-output")) return Promise.resolve(new Response(JSON.stringify({ source_type: "IMAGE", source_count: 1, structured_source_count: 1, columns: [], rows: [], row_count: 0, excluded: [] }), { status: 200 }));
      if (url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, sourceId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={sourceId} />;

    await act(async () => root.render(renderHub("project_1", "source_1")));
    await flushEffects();
    await flushEffects();
    expect(sourceOutputSignals.get("project_1:source_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2", "source_2")));
    await flushEffects();
    await flushEffects();
    expect(sourceOutputSignals.get("project_1:source_1")?.aborted).toBe(true);
    expect(sourceOutputSignals.get("project_2:source_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(sourceOutputSignals.get("project_2:source_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts the active source group output preview when its project or source group changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const groupOutputSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const outputMatch = url.match(/\/projects\/(project_[12])\/source-groups\/(TABLE|IMAGE)\/structured-output$/);
      if (outputMatch) {
        const scope = `${outputMatch[1]}:${outputMatch[2]}`;
        const signal = init?.signal;
        if (signal) groupOutputSignals.set(scope, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `source_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      const inventoryMatch = url.match(/\/projects\/(project_[12])\/source-inventory$/);
      if (inventoryMatch) {
        const suffix = inventoryMatch[1].slice(-1);
        const isTable = suffix === "1";
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `source_${suffix}`, name: `Kaynak ${suffix}`, source_type: isTable ? "TABLE" : "IMAGE", source_kind: isTable ? "TABLE" : "IMAGE_TABLE", readiness: "READY", readiness_reason: "Hazır", analysis_participation: "ELIGIBLE", participation_reason: "Hazır", next_action: "İncele", summary: { item_count: 1, field_count: 1, quality_issue_count: 0 } }] }), { status: 200 }));
      }
      if (/\/datasets\/source_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("source_1") ? "source_1" : "source_2", columns: [], rows: [], row_count: 0 }), { status: 200 }));
      if (/\/datasets\/source_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 0, changes: [], plan_steps: [] }), { status: 200 }));
      if (url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, sourceId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={sourceId} />;

    await act(async () => root.render(renderHub("project_1", "source_1")));
    await flushEffects();
    await flushEffects();
    expect(groupOutputSignals.get("project_1:TABLE")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2", "source_2")));
    await flushEffects();
    await flushEffects();
    expect(groupOutputSignals.get("project_1:TABLE")?.aborted).toBe(true);
    expect(groupOutputSignals.get("project_2:IMAGE")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(groupOutputSignals.get("project_2:IMAGE")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts the active row quality request when its dataset version changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const qualitySignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const qualityMatch = url.match(/\/dataset-versions\/(version_[12])\/quality$/);
      if (qualityMatch) {
        const signal = init?.signal;
        if (signal) qualitySignals.set(qualityMatch[1], signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Tablo ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      const inventoryMatch = url.match(/\/projects\/(project_[12])\/source-inventory$/);
      if (inventoryMatch) {
        const suffix = inventoryMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Tablo ${suffix}`, source_type: "TABLE", source_kind: "TABLE", readiness: "READY", readiness_reason: "Hazır", analysis_participation: "ELIGIBLE", participation_reason: "Hazır", next_action: "İncele", summary: { item_count: 1, field_count: 1, quality_issue_count: 0 } }] }), { status: 200 }));
      }
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: [], rows: [], row_count: 0 }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 0, changes: [], plan_steps: [] }), { status: 200 }));
      if (url.endsWith("/source-groups/TABLE/structured-output")) return Promise.resolve(new Response(JSON.stringify({ source_type: "TABLE", source_count: 1, structured_source_count: 1, columns: [], rows: [], row_count: 0, excluded: [] }), { status: 200 }));
      if (url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string, versionId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} datasetVersionId={versionId} />;

    await act(async () => root.render(renderHub("project_1", "dataset_1", "version_1")));
    await flushEffects();
    await flushEffects();
    expect(qualitySignals.get("version_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2", "dataset_2", "version_2")));
    await flushEffects();
    await flushEffects();
    expect(qualitySignals.get("version_1")?.aborted).toBe(true);
    expect(qualitySignals.get("version_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(qualitySignals.get("version_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts the active table candidate preview when its project or source changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const candidateSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const candidateMatch = url.match(/\/projects\/(project_[12])\/datasets\/(source_[12])\/table-candidate\/preview\?candidate_index=1$/);
      if (candidateMatch) {
        const scope = `${candidateMatch[1]}:${candidateMatch[2]}`;
        const signal = init?.signal;
        if (signal) candidateSignals.set(scope, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `source_${suffix}`, name: `Tarama ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      const inventoryMatch = url.match(/\/projects\/(project_[12])\/source-inventory$/);
      if (inventoryMatch) {
        const suffix = inventoryMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `source_${suffix}`, name: `Tarama ${suffix}`, source_type: "IMAGE", source_kind: "IMAGE_TABLE", readiness: "REVIEW_REQUIRED", readiness_reason: "Tablo seçimi gerekli", analysis_participation: "VALIDATION_REQUIRED", participation_reason: "Doğrulama gerekli", next_action: "Tabloyu seç", table_candidate: { state: "REVIEW_REQUIRED", reason: "Bir tablo adayı bulundu", candidate_count: 1, column_count: 1, row_count: 1 }, summary: { item_count: 1, field_count: 1, quality_issue_count: 0 } }] }), { status: 200 }));
      }
      if (/\/datasets\/source_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("source_1") ? "source_1" : "source_2", columns: [], rows: [], row_count: 0 }), { status: 200 }));
      if (/\/datasets\/source_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 0, changes: [], plan_steps: [] }), { status: 200 }));
      if (url.endsWith("/source-groups/IMAGE/structured-output")) return Promise.resolve(new Response(JSON.stringify({ source_type: "IMAGE", source_count: 1, structured_source_count: 0, columns: [], rows: [], row_count: 0, excluded: [] }), { status: 200 }));
      if (url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, sourceId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={sourceId} />;
    const clickPreview = async () => {
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Tablo önizlemesini gör")?.click();
      });
      await flushEffects();
    };

    await act(async () => root.render(renderHub("project_1", "source_1")));
    await flushEffects();
    await flushEffects();
    await clickPreview();
    expect(candidateSignals.get("project_1:source_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2", "source_2")));
    await flushEffects();
    await flushEffects();
    expect(candidateSignals.get("project_1:source_1")?.aborted).toBe(true);
    await clickPreview();
    expect(candidateSignals.get("project_2:source_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(candidateSignals.get("project_2:source_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("ignores a table candidate submission result after its project and source scope changes", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const submissionResolvers = new Map<string, (response: Response) => void>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const submissionMatch = url.match(/\/projects\/(project_[12])\/datasets\/(source_[12])\/table-candidate\/review\?candidate_index=1$/);
      if (submissionMatch && init?.method === "POST") {
        const scope = `${submissionMatch[1]}:${submissionMatch[2]}`;
        return new Promise<Response>((resolve) => submissionResolvers.set(scope, resolve));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `source_${suffix}`, name: `Tarama ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      const inventoryMatch = url.match(/\/projects\/(project_[12])\/source-inventory$/);
      if (inventoryMatch) {
        const suffix = inventoryMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `source_${suffix}`, name: `Tarama ${suffix}`, source_type: "IMAGE", source_kind: "IMAGE_TABLE", readiness: "REVIEW_REQUIRED", readiness_reason: "Tablo seçimi gerekli", analysis_participation: "VALIDATION_REQUIRED", participation_reason: "Doğrulama gerekli", next_action: "Tabloyu seç", table_candidate: { state: "REVIEW_REQUIRED", reason: "Bir tablo adayı bulundu", candidate_count: 1, column_count: 1, row_count: 1 }, summary: { item_count: 1, field_count: 1, quality_issue_count: 0 } }] }), { status: 200 }));
      }
      if (/\/datasets\/source_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("source_1") ? "source_1" : "source_2", columns: [], rows: [], row_count: 0 }), { status: 200 }));
      if (/\/datasets\/source_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 0, changes: [], plan_steps: [] }), { status: 200 }));
      if (url.endsWith("/source-groups/IMAGE/structured-output")) return Promise.resolve(new Response(JSON.stringify({ source_type: "IMAGE", source_count: 1, structured_source_count: 0, columns: [], rows: [], row_count: 0, excluded: [] }), { status: 200 }));
      if (url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, sourceId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={sourceId} />;
    const clickSubmit = async () => {
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "İncelemeye gönder")?.click();
      });
      await flushEffects();
    };

    await act(async () => root.render(renderHub("project_1", "source_1")));
    await flushEffects();
    await flushEffects();
    await clickSubmit();
    expect(submissionResolvers.has("project_1:source_1")).toBe(true);

    await act(async () => root.render(renderHub("project_2", "source_2")));
    await flushEffects();
    await flushEffects();
    await act(async () => submissionResolvers.get("project_1:source_1")?.(new Response(JSON.stringify({ id: "review_1" }), { status: 201 })));
    await flushEffects();
    expect(container.textContent).not.toContain("Seçtiğiniz tablo inceleme kuyruğuna gönderildi");

    await clickSubmit();
    expect(submissionResolvers.has("project_2:source_2")).toBe(true);
    await act(async () => submissionResolvers.get("project_2:source_2")?.(new Response(JSON.stringify({ id: "review_2" }), { status: 201 })));
    await flushEffects();
    expect(container.textContent).toContain("Seçtiğiniz tablo inceleme kuyruğuna gönderildi");

    await act(async () => root.unmount());
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("ignores an import retry result after its project and dataset scope changes", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const retryResolvers = new Map<string, (response: Response) => void>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const retryMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/retry-import$/);
      if (retryMatch && init?.method === "POST") {
        const scope = `${retryMatch[1]}:${retryMatch[2]}`;
        return new Promise<Response>((resolve) => retryResolvers.set(scope, resolve));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Hatalı kaynak ${suffix}`, import_state: "FAILED", error_code: "MALFORMED_CSV" }] }), { status: 200 }));
      }
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: [], rows: [], row_count: 0 }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 0, changes: [], plan_steps: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} />;
    const clickRetry = async () => {
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Tekrar dene")?.click();
      });
      await flushEffects();
    };

    await act(async () => root.render(renderHub("project_1", "dataset_1")));
    await flushEffects();
    await flushEffects();
    await clickRetry();
    expect(retryResolvers.has("project_1:dataset_1")).toBe(true);

    await act(async () => root.render(renderHub("project_2", "dataset_2")));
    await flushEffects();
    await flushEffects();
    await act(async () => retryResolvers.get("project_1:dataset_1")?.(new Response(JSON.stringify({ state: "QUEUED" }), { status: 202 })));
    await flushEffects();
    expect(container.textContent).toContain("İçe aktarma tamamlanamadı");
    expect(container.textContent).not.toContain("Yeniden başlatılıyor…");

    await clickRetry();
    expect(retryResolvers.has("project_2:dataset_2")).toBe(true);
    await act(async () => retryResolvers.get("project_2:dataset_2")?.(new Response(JSON.stringify({ state: "QUEUED" }), { status: 202 })));
    await flushEffects();
    expect(container.textContent).not.toContain("İçe aktarma tamamlanamadı");

    await act(async () => root.unmount());
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts filter preview polling when its project or dataset scope changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const filterSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const filterStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs$/);
      if (filterStartMatch && init?.method === "POST") {
        const suffix = filterStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_filter_${suffix}`, state: "QUEUED", current_step: "filter-preview-planning" }), { status: 202 }));
      }
      const filterPollMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs\/job_filter_[12]$/);
      if (filterPollMatch) {
        const scope = `${filterPollMatch[1]}:${filterPollMatch[2]}`;
        const signal = init?.signal;
        if (signal) filterSignals.set(scope, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: [], rows: [], row_count: 0 }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 0, changes: [], plan_steps: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} />;
    const flushMicrotasks = async () => {
      await act(async () => {
        for (let step = 0; step < 6; step += 1) await Promise.resolve();
      });
    };
    const startFilterPreview = async () => {
      const input = container.querySelector<HTMLInputElement>('input[aria-label="Filtre isteğiniz"]');
      if (input && !input.value) {
        await act(async () => {
          Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value")?.set?.call(input, "gelir 150 üzeri");
          input.dispatchEvent(new Event("input", { bubbles: true }));
        });
      }
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Filtreyi önizle")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
    };
    const analysisPollDelayForTest = 900;

    await act(async () => root.render(renderHub("project_1", "dataset_1")));
    await flushEffects();
    await flushEffects();
    const advancedTools = container.querySelector<HTMLDetailsElement>("details.analysis-advanced");
    await act(async () => {
      if (advancedTools) {
        advancedTools.open = true;
        advancedTools.dispatchEvent(new Event("toggle", { bubbles: true }));
      }
    });
    await flushEffects();
    vi.useFakeTimers();

    await startFilterPreview();
    expect(filterSignals.get("project_1:dataset_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2", "dataset_2")));
    await flushMicrotasks();
    expect(filterSignals.get("project_1:dataset_1")?.aborted).toBe(true);
    expect(container.textContent).not.toContain("Filtre önizlemesi hazırlanamadı");

    await startFilterPreview();
    expect(filterSignals.get("project_2:dataset_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(filterSignals.get("project_2:dataset_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts single dataset analysis polling when its project or dataset scope changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const analysisSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const filterStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs$/);
      if (filterStartMatch && init?.method === "POST") {
        const suffix = filterStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_filter_${suffix}`, state: "QUEUED", current_step: "filter-preview-planning" }), { status: 202 }));
      }
      const filterPollMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs\/job_filter_[12]$/);
      if (filterPollMatch) return Promise.resolve(new Response(JSON.stringify({ id: `job_filter_${filterPollMatch[1].slice(-1)}`, state: "COMPLETED", current_step: "filter-preview-complete", result: { state: "READY", message: "Filtre hazır", filters: [{ field: "gelir", operator: "GT", value: "150", label: "gelir üzerinde 150" }], matching_row_count: 1 } }), { status: 200 }));
      const analysisStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/analysis\/agentic\/jobs$/);
      if (analysisStartMatch && init?.method === "POST") {
        const suffix = analysisStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_analysis_${suffix}`, state: "QUEUED", current_step: "analysis-planning" }), { status: 202 }));
      }
      const analysisPollMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]$/);
      if (analysisPollMatch) {
        const projectId = analysisPollMatch[1];
        const signal = init?.signal;
        if (signal) analysisSignals.set(projectId, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: ["gelir"], rows: [{ gelir: "200" }], row_count: 1 }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 1, changes: [], plan_steps: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} />;
    const analysisPollDelayForTest = 900;
    const flushMicrotasks = async () => {
      await act(async () => {
        for (let step = 0; step < 6; step += 1) await Promise.resolve();
      });
    };
    const startAnalysis = async () => {
      const input = container.querySelector<HTMLInputElement>('input[aria-label="Filtre isteğiniz"]');
      if (input && !input.value) {
        await act(async () => {
          Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value")?.set?.call(input, "gelir 150 üzeri");
          input.dispatchEvent(new Event("input", { bubbles: true }));
        });
      }
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Filtreyi önizle")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Bu kapsamla analiz et")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
    };

    await act(async () => root.render(renderHub("project_1", "dataset_1")));
    await flushEffects();
    await flushEffects();
    const advancedTools = container.querySelector<HTMLDetailsElement>("details.analysis-advanced");
    await act(async () => {
      if (advancedTools) {
        advancedTools.open = true;
        advancedTools.dispatchEvent(new Event("toggle", { bubbles: true }));
      }
    });
    await flushEffects();
    vi.useFakeTimers();

    await startAnalysis();
    expect(analysisSignals.get("project_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2", "dataset_2")));
    await flushMicrotasks();
    expect(analysisSignals.get("project_1")?.aborted).toBe(true);
    expect(container.textContent).not.toContain("Analiz tamamlanamadı");
    expect(container.textContent).not.toContain("Analiz işi arka planda başlatıldı");

    await startAnalysis();
    expect(analysisSignals.get("project_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(analysisSignals.get("project_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts suggested question polling when its analysis project or dataset scope changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const questionSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const filterStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs$/);
      if (filterStartMatch && init?.method === "POST") {
        const suffix = filterStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_filter_${suffix}`, state: "QUEUED", current_step: "filter-preview-planning" }), { status: 202 }));
      }
      const filterPollMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs\/job_filter_[12]$/);
      if (filterPollMatch) return Promise.resolve(new Response(JSON.stringify({ id: `job_filter_${filterPollMatch[1].slice(-1)}`, state: "COMPLETED", current_step: "filter-preview-complete", result: { state: "READY", message: "Filtre hazır", filters: [{ field: "gelir", operator: "GT", value: "150", label: "gelir üzerinde 150" }], matching_row_count: 1 } }), { status: 200 }));
      const analysisStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/analysis\/agentic\/jobs$/);
      if (analysisStartMatch && init?.method === "POST") {
        const suffix = analysisStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_analysis_${suffix}`, state: "QUEUED", current_step: "analysis-planning" }), { status: 202 }));
      }
      const analysisPollMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]$/);
      if (analysisPollMatch) {
        const suffix = analysisPollMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_analysis_${suffix}`, state: "COMPLETED", current_step: "analysis-complete", items: [{ id: `run_${suffix}`, tool_name: "trend.v1" }], skipped_intents: [] }), { status: 200 }));
      }
      const questionStartMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/suggested-questions\/jobs$/);
      if (questionStartMatch && init?.method === "POST") {
        const suffix = questionStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_questions_${suffix}`, state: "QUEUED", current_step: "suggested-questions-planning" }), { status: 202 }));
      }
      const questionPollMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/suggested-questions\/jobs\/job_questions_[12]$/);
      if (questionPollMatch) {
        const projectId = questionPollMatch[1];
        const signal = init?.signal;
        if (signal) questionSignals.set(projectId, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      if (/\/analysis\/job_analysis_[12]\/insight-draft$/.test(url) && init?.method === "POST") return Promise.resolve(new Response(JSON.stringify({ title: "Değişim", summary: "Özet", plain_language: { what_we_saw: "Gördük", why_it_matters: "Önemli", next_step: "Kontrol et" }, confidence: { score: 80, label: "Yüksek" }, evidence: { limitations: [] } }), { status: 200 }));
      if (/\/analysis\/job_analysis_[12]\/chart-plan$/.test(url) && init?.method === "POST") return Promise.resolve(new Response(JSON.stringify({ state: "READY", chart_type: "BAR", title: "Kırılımlar", description: "Karşılaştırma", reason: "Karşılaştırma uygun", data: [{ label: "A", value: 1 }], table: { columns: ["grup", "değer"], rows: [{ grup: "A", değer: 1 }] }, evidence: { analysis_job_id: url.includes("job_analysis_1") ? "job_analysis_1" : "job_analysis_2", tool: "trend.v1", scope_row_count: 1 } }), { status: 200 }));
      if (/\/analysis\/job_analysis_[12]\/forecast$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "NOT_AVAILABLE", message: "Tarih alanı yok", guidance: { missing: ["DATE"], next_steps: ["Tarih alanı ekleyin."] } }), { status: 200 }));
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: ["gelir"], rows: [{ gelir: "200" }], row_count: 1 }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 1, changes: [], plan_steps: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} />;
    const analysisPollDelayForTest = 900;
    const flushMicrotasks = async () => {
      await act(async () => {
        for (let step = 0; step < 8; step += 1) await Promise.resolve();
      });
    };
    const startQuestionPolling = async () => {
      const input = container.querySelector<HTMLInputElement>('input[aria-label="Filtre isteğiniz"]');
      if (input && !input.value) {
        await act(async () => {
          Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value")?.set?.call(input, "gelir 150 üzeri");
          input.dispatchEvent(new Event("input", { bubbles: true }));
        });
      }
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Filtreyi önizle")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Bu kapsamla analiz et")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
    };

    await act(async () => root.render(renderHub("project_1", "dataset_1")));
    await flushEffects();
    await flushEffects();
    const advancedTools = container.querySelector<HTMLDetailsElement>("details.analysis-advanced");
    await act(async () => {
      if (advancedTools) {
        advancedTools.open = true;
        advancedTools.dispatchEvent(new Event("toggle", { bubbles: true }));
      }
    });
    await flushEffects();
    vi.useFakeTimers();

    await startQuestionPolling();
    expect(questionSignals.get("project_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2", "dataset_2")));
    await flushMicrotasks();
    expect(questionSignals.get("project_1")?.aborted).toBe(true);
    expect(container.textContent).not.toContain("Soru önerileri hazırlanamadı");

    await startQuestionPolling();
    expect(questionSignals.get("project_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(questionSignals.get("project_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts insight draft creation when its analysis project or dataset scope changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const draftSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const filterStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs$/);
      if (filterStartMatch && init?.method === "POST") {
        const suffix = filterStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_filter_${suffix}`, state: "QUEUED", current_step: "filter-preview-planning" }), { status: 202 }));
      }
      const filterPollMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs\/job_filter_[12]$/);
      if (filterPollMatch) return Promise.resolve(new Response(JSON.stringify({ id: `job_filter_${filterPollMatch[1].slice(-1)}`, state: "COMPLETED", current_step: "filter-preview-complete", result: { state: "READY", message: "Filtre hazır", filters: [{ field: "gelir", operator: "GT", value: "150", label: "gelir üzerinde 150" }], matching_row_count: 1 } }), { status: 200 }));
      const analysisStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/analysis\/agentic\/jobs$/);
      if (analysisStartMatch && init?.method === "POST") {
        const suffix = analysisStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_analysis_${suffix}`, state: "QUEUED", current_step: "analysis-planning" }), { status: 202 }));
      }
      const analysisPollMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]$/);
      if (analysisPollMatch) {
        const suffix = analysisPollMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_analysis_${suffix}`, state: "COMPLETED", current_step: "analysis-complete", items: [{ id: `run_${suffix}`, tool_name: "trend.v1" }], skipped_intents: [] }), { status: 200 }));
      }
      const questionStartMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/suggested-questions\/jobs$/);
      if (questionStartMatch && init?.method === "POST") {
        const suffix = questionStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_questions_${suffix}`, state: "QUEUED", current_step: "suggested-questions-planning" }), { status: 202 }));
      }
      const questionPollMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/suggested-questions\/jobs\/job_questions_[12]$/);
      if (questionPollMatch) return Promise.resolve(new Response(JSON.stringify({ id: `job_questions_${questionPollMatch[1].slice(-1)}`, state: "COMPLETED", current_step: "suggested-questions-complete", result: { state: "COMPLETED", questions: ["Hangi kırılım değişti?"] } }), { status: 200 }));
      const draftMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/insight-draft$/);
      if (draftMatch && init?.method === "POST") {
        const projectId = draftMatch[1];
        const signal = init.signal;
        if (signal) draftSignals.set(projectId, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      if (/\/analysis\/job_analysis_[12]\/chart-plan$/.test(url) && init?.method === "POST") return Promise.resolve(new Response(JSON.stringify({ state: "READY", chart_type: "BAR", title: "Kırılımlar", description: "Karşılaştırma", reason: "Karşılaştırma uygun", data: [{ label: "A", value: 1 }], table: { columns: ["grup", "değer"], rows: [{ grup: "A", değer: 1 }] }, evidence: { analysis_job_id: url.includes("job_analysis_1") ? "job_analysis_1" : "job_analysis_2", tool: "trend.v1", scope_row_count: 1 } }), { status: 200 }));
      if (/\/analysis\/job_analysis_[12]\/forecast$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "NOT_AVAILABLE", message: "Tarih alanı yok", guidance: { missing: ["DATE"], next_steps: ["Tarih alanı ekleyin."] } }), { status: 200 }));
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: ["gelir"], rows: [{ gelir: "200" }], row_count: 1 }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 1, changes: [], plan_steps: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} />;
    const analysisPollDelayForTest = 900;
    const flushMicrotasks = async () => {
      await act(async () => {
        for (let step = 0; step < 8; step += 1) await Promise.resolve();
      });
    };
    const startDraftCreation = async () => {
      const input = container.querySelector<HTMLInputElement>('input[aria-label="Filtre isteğiniz"]');
      if (input && !input.value) {
        await act(async () => {
          Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value")?.set?.call(input, "gelir 150 üzeri");
          input.dispatchEvent(new Event("input", { bubbles: true }));
        });
      }
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Filtreyi önizle")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Bu kapsamla analiz et")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
    };

    await act(async () => root.render(renderHub("project_1", "dataset_1")));
    await flushEffects();
    await flushEffects();
    const advancedTools = container.querySelector<HTMLDetailsElement>("details.analysis-advanced");
    await act(async () => {
      if (advancedTools) {
        advancedTools.open = true;
        advancedTools.dispatchEvent(new Event("toggle", { bubbles: true }));
      }
    });
    await flushEffects();
    vi.useFakeTimers();

    await startDraftCreation();
    expect(draftSignals.get("project_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2", "dataset_2")));
    await flushMicrotasks();
    expect(draftSignals.get("project_1")?.aborted).toBe(true);
    expect(container.textContent).not.toContain("doğrulanmış bir içgörü taslağı için yeterli kanıt oluşmadı");

    await startDraftCreation();
    expect(draftSignals.get("project_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(draftSignals.get("project_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts chart plan creation when its analysis project or dataset scope changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const chartSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const filterStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs$/);
      if (filterStartMatch && init?.method === "POST") {
        const suffix = filterStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_filter_${suffix}`, state: "QUEUED", current_step: "filter-preview-planning" }), { status: 202 }));
      }
      const filterPollMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs\/job_filter_[12]$/);
      if (filterPollMatch) return Promise.resolve(new Response(JSON.stringify({ id: `job_filter_${filterPollMatch[1].slice(-1)}`, state: "COMPLETED", current_step: "filter-preview-complete", result: { state: "READY", message: "Filtre hazır", filters: [{ field: "gelir", operator: "GT", value: "150", label: "gelir üzerinde 150" }], matching_row_count: 1 } }), { status: 200 }));
      const analysisStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/analysis\/agentic\/jobs$/);
      if (analysisStartMatch && init?.method === "POST") {
        const suffix = analysisStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_analysis_${suffix}`, state: "QUEUED", current_step: "analysis-planning" }), { status: 202 }));
      }
      const analysisPollMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]$/);
      if (analysisPollMatch) {
        const suffix = analysisPollMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_analysis_${suffix}`, state: "COMPLETED", current_step: "analysis-complete", items: [{ id: `run_${suffix}`, tool_name: "trend.v1" }], skipped_intents: [] }), { status: 200 }));
      }
      const questionStartMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/suggested-questions\/jobs$/);
      if (questionStartMatch && init?.method === "POST") {
        const suffix = questionStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_questions_${suffix}`, state: "QUEUED", current_step: "suggested-questions-planning" }), { status: 202 }));
      }
      const questionPollMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/suggested-questions\/jobs\/job_questions_[12]$/);
      if (questionPollMatch) return Promise.resolve(new Response(JSON.stringify({ id: `job_questions_${questionPollMatch[1].slice(-1)}`, state: "COMPLETED", current_step: "suggested-questions-complete", result: { state: "COMPLETED", questions: ["Hangi kırılım değişti?"] } }), { status: 200 }));
      if (/\/analysis\/job_analysis_[12]\/insight-draft$/.test(url) && init?.method === "POST") return Promise.resolve(new Response(JSON.stringify({ title: "Değişim", summary: "Özet", plain_language: { what_we_saw: "Gördük", why_it_matters: "Önemli", next_step: "Kontrol et" }, confidence: { score: 80, label: "Yüksek" }, evidence: { limitations: [] } }), { status: 200 }));
      const chartMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/chart-plan$/);
      if (chartMatch && init?.method === "POST") {
        const projectId = chartMatch[1];
        const signal = init.signal;
        if (signal) chartSignals.set(projectId, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      if (/\/analysis\/job_analysis_[12]\/forecast$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "NOT_AVAILABLE", message: "Tarih alanı yok", guidance: { missing: ["DATE"], next_steps: ["Tarih alanı ekleyin."] } }), { status: 200 }));
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: ["gelir"], rows: [{ gelir: "200" }], row_count: 1 }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 1, changes: [], plan_steps: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} />;
    const analysisPollDelayForTest = 900;
    const flushMicrotasks = async () => {
      await act(async () => {
        for (let step = 0; step < 8; step += 1) await Promise.resolve();
      });
    };
    const startChartCreation = async () => {
      const input = container.querySelector<HTMLInputElement>('input[aria-label="Filtre isteğiniz"]');
      if (input && !input.value) {
        await act(async () => {
          Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value")?.set?.call(input, "gelir 150 üzeri");
          input.dispatchEvent(new Event("input", { bubbles: true }));
        });
      }
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Filtreyi önizle")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Bu kapsamla analiz et")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
    };

    await act(async () => root.render(renderHub("project_1", "dataset_1")));
    await flushEffects();
    await flushEffects();
    const advancedTools = container.querySelector<HTMLDetailsElement>("details.analysis-advanced");
    await act(async () => {
      if (advancedTools) {
        advancedTools.open = true;
        advancedTools.dispatchEvent(new Event("toggle", { bubbles: true }));
      }
    });
    await flushEffects();
    vi.useFakeTimers();

    await startChartCreation();
    expect(chartSignals.get("project_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2", "dataset_2")));
    await flushMicrotasks();
    expect(chartSignals.get("project_1")?.aborted).toBe(true);
    expect(container.textContent).not.toContain("doğrulanmış bir içgörü taslağı için yeterli kanıt oluşmadı");

    await startChartCreation();
    expect(chartSignals.get("project_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(chartSignals.get("project_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts forecast loading when its analysis project or dataset scope changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const forecastSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const filterStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs$/);
      if (filterStartMatch && init?.method === "POST") {
        const suffix = filterStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_filter_${suffix}`, state: "QUEUED", current_step: "filter-preview-planning" }), { status: 202 }));
      }
      const filterPollMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs\/job_filter_[12]$/);
      if (filterPollMatch) return Promise.resolve(new Response(JSON.stringify({ id: `job_filter_${filterPollMatch[1].slice(-1)}`, state: "COMPLETED", current_step: "filter-preview-complete", result: { state: "READY", message: "Filtre hazır", filters: [{ field: "gelir", operator: "GT", value: "150", label: "gelir üzerinde 150" }], matching_row_count: 1 } }), { status: 200 }));
      const analysisStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/analysis\/agentic\/jobs$/);
      if (analysisStartMatch && init?.method === "POST") {
        const suffix = analysisStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_analysis_${suffix}`, state: "QUEUED", current_step: "analysis-planning" }), { status: 202 }));
      }
      const analysisPollMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]$/);
      if (analysisPollMatch) {
        const suffix = analysisPollMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_analysis_${suffix}`, state: "COMPLETED", current_step: "analysis-complete", items: [{ id: `run_${suffix}`, tool_name: "trend.v1" }], skipped_intents: [] }), { status: 200 }));
      }
      const questionStartMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/suggested-questions\/jobs$/);
      if (questionStartMatch && init?.method === "POST") {
        const suffix = questionStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_questions_${suffix}`, state: "QUEUED", current_step: "suggested-questions-planning" }), { status: 202 }));
      }
      const questionPollMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/suggested-questions\/jobs\/job_questions_[12]$/);
      if (questionPollMatch) return Promise.resolve(new Response(JSON.stringify({ id: `job_questions_${questionPollMatch[1].slice(-1)}`, state: "COMPLETED", current_step: "suggested-questions-complete", result: { state: "COMPLETED", questions: ["Hangi kırılım değişti?"] } }), { status: 200 }));
      if (/\/analysis\/job_analysis_[12]\/insight-draft$/.test(url) && init?.method === "POST") return Promise.resolve(new Response(JSON.stringify({ title: "Değişim", summary: "Özet", plain_language: { what_we_saw: "Gördük", why_it_matters: "Önemli", next_step: "Kontrol et" }, confidence: { score: 80, label: "Yüksek" }, evidence: { limitations: [] } }), { status: 200 }));
      if (/\/analysis\/job_analysis_[12]\/chart-plan$/.test(url) && init?.method === "POST") return Promise.resolve(new Response(JSON.stringify({ state: "READY", chart_type: "BAR", title: "Kırılımlar", description: "Karşılaştırma", reason: "Karşılaştırma uygun", data: [{ label: "A", value: 1 }], table: { columns: ["grup", "değer"], rows: [{ grup: "A", değer: 1 }] }, evidence: { analysis_job_id: url.includes("job_analysis_1") ? "job_analysis_1" : "job_analysis_2", tool: "trend.v1", scope_row_count: 1 } }), { status: 200 }));
      const forecastMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/forecast$/);
      if (forecastMatch) {
        const projectId = forecastMatch[1];
        const signal = init?.signal;
        if (signal) forecastSignals.set(projectId, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: ["gelir"], rows: [{ gelir: "200" }], row_count: 1 }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 1, changes: [], plan_steps: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} />;
    const analysisPollDelayForTest = 900;
    const flushMicrotasks = async () => {
      await act(async () => {
        for (let step = 0; step < 8; step += 1) await Promise.resolve();
      });
    };
    const startForecastLoading = async () => {
      const input = container.querySelector<HTMLInputElement>('input[aria-label="Filtre isteğiniz"]');
      if (input && !input.value) {
        await act(async () => {
          Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value")?.set?.call(input, "gelir 150 üzeri");
          input.dispatchEvent(new Event("input", { bubbles: true }));
        });
      }
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Filtreyi önizle")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Bu kapsamla analiz et")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
    };

    await act(async () => root.render(renderHub("project_1", "dataset_1")));
    await flushEffects();
    await flushEffects();
    const advancedTools = container.querySelector<HTMLDetailsElement>("details.analysis-advanced");
    await act(async () => {
      if (advancedTools) {
        advancedTools.open = true;
        advancedTools.dispatchEvent(new Event("toggle", { bubbles: true }));
      }
    });
    await flushEffects();
    vi.useFakeTimers();

    await startForecastLoading();
    expect(forecastSignals.get("project_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2", "dataset_2")));
    await flushMicrotasks();
    expect(forecastSignals.get("project_1")?.aborted).toBe(true);
    expect(container.textContent).not.toContain("doğrulanmış bir içgörü taslağı için yeterli kanıt oluşmadı");

    await startForecastLoading();
    expect(forecastSignals.get("project_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(forecastSignals.get("project_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts forecast insight draft creation when its analysis project or dataset scope changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const forecastDraftSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const filterStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs$/);
      if (filterStartMatch && init?.method === "POST") {
        const suffix = filterStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_filter_${suffix}`, state: "QUEUED", current_step: "filter-preview-planning" }), { status: 202 }));
      }
      const filterPollMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs\/job_filter_[12]$/);
      if (filterPollMatch) return Promise.resolve(new Response(JSON.stringify({ id: `job_filter_${filterPollMatch[1].slice(-1)}`, state: "COMPLETED", current_step: "filter-preview-complete", result: { state: "READY", message: "Filtre hazır", filters: [{ field: "gelir", operator: "GT", value: "150", label: "gelir üzerinde 150" }], matching_row_count: 1 } }), { status: 200 }));
      const analysisStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/analysis\/agentic\/jobs$/);
      if (analysisStartMatch && init?.method === "POST") {
        const suffix = analysisStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_analysis_${suffix}`, state: "QUEUED", current_step: "analysis-planning" }), { status: 202 }));
      }
      const analysisPollMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]$/);
      if (analysisPollMatch) {
        const suffix = analysisPollMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_analysis_${suffix}`, state: "COMPLETED", current_step: "analysis-complete", items: [{ id: `run_${suffix}`, tool_name: "trend.v1" }], skipped_intents: [] }), { status: 200 }));
      }
      const questionStartMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/suggested-questions\/jobs$/);
      if (questionStartMatch && init?.method === "POST") {
        const suffix = questionStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_questions_${suffix}`, state: "QUEUED", current_step: "suggested-questions-planning" }), { status: 202 }));
      }
      const questionPollMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/suggested-questions\/jobs\/job_questions_[12]$/);
      if (questionPollMatch) return Promise.resolve(new Response(JSON.stringify({ id: `job_questions_${questionPollMatch[1].slice(-1)}`, state: "COMPLETED", current_step: "suggested-questions-complete", result: { state: "COMPLETED", questions: ["Hangi kırılım değişti?"] } }), { status: 200 }));
      if (/\/analysis\/job_analysis_[12]\/insight-draft$/.test(url) && init?.method === "POST") return Promise.resolve(new Response(JSON.stringify({ title: "Değişim", summary: "Özet", plain_language: { what_we_saw: "Gördük", why_it_matters: "Önemli", next_step: "Kontrol et" }, confidence: { score: 80, label: "Yüksek" }, evidence: { limitations: [] } }), { status: 200 }));
      if (/\/analysis\/job_analysis_[12]\/chart-plan$/.test(url) && init?.method === "POST") return Promise.resolve(new Response(JSON.stringify({ state: "READY", chart_type: "BAR", title: "Kırılımlar", description: "Karşılaştırma", reason: "Karşılaştırma uygun", data: [{ label: "A", value: 1 }], table: { columns: ["grup", "değer"], rows: [{ grup: "A", değer: 1 }] }, evidence: { analysis_job_id: url.includes("job_analysis_1") ? "job_analysis_1" : "job_analysis_2", tool: "trend.v1", scope_row_count: 1 } }), { status: 200 }));
      if (/\/analysis\/job_analysis_[12]\/forecast$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "READY", message: "Tahmin hazır", eligibility: { period_count: 12, usable_record_count: 12, unusable_record_count: 0 }, forecast: { prediction: 120, lower_bound: 100, upper_bound: 140, next_period: "2026-02-01T00:00:00", validation_mape: 8.2, method: "Hareketli ortalama" } }), { status: 200 }));
      const forecastDraftMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/forecast-insight-draft$/);
      if (forecastDraftMatch && init?.method === "POST") {
        const projectId = forecastDraftMatch[1];
        const signal = init.signal;
        if (signal) forecastDraftSignals.set(projectId, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: ["gelir"], rows: [{ gelir: "200" }], row_count: 1 }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 1, changes: [], plan_steps: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} />;
    const analysisPollDelayForTest = 900;
    const flushMicrotasks = async () => {
      await act(async () => {
        for (let step = 0; step < 10; step += 1) await Promise.resolve();
      });
    };
    const startForecastDraftCreation = async () => {
      const input = container.querySelector<HTMLInputElement>('input[aria-label="Filtre isteğiniz"]');
      if (input && !input.value) {
        await act(async () => {
          Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value")?.set?.call(input, "gelir 150 üzeri");
          input.dispatchEvent(new Event("input", { bubbles: true }));
        });
      }
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Filtreyi önizle")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Bu kapsamla analiz et")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
    };

    await act(async () => root.render(renderHub("project_1", "dataset_1")));
    await flushEffects();
    await flushEffects();
    const advancedTools = container.querySelector<HTMLDetailsElement>("details.analysis-advanced");
    await act(async () => {
      if (advancedTools) {
        advancedTools.open = true;
        advancedTools.dispatchEvent(new Event("toggle", { bubbles: true }));
      }
    });
    await flushEffects();
    vi.useFakeTimers();

    await startForecastDraftCreation();
    expect(forecastDraftSignals.get("project_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2", "dataset_2")));
    await flushMicrotasks();
    expect(forecastDraftSignals.get("project_1")?.aborted).toBe(true);
    expect(container.textContent).not.toContain("doğrulanmış kanıt paketi hazırlanamadı");

    await startForecastDraftCreation();
    expect(forecastDraftSignals.get("project_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(forecastDraftSignals.get("project_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("ignores a forecast insight publication result after its project, dataset, or analysis scope changes", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const publishResolvers = new Map<string, (response: Response) => void>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const filterStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs$/);
      if (filterStartMatch && init?.method === "POST") {
        const suffix = filterStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_filter_${suffix}`, state: "QUEUED", current_step: "filter-preview-planning" }), { status: 202 }));
      }
      const filterPollMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs\/job_filter_[12]$/);
      if (filterPollMatch) return Promise.resolve(new Response(JSON.stringify({ id: `job_filter_${filterPollMatch[1].slice(-1)}`, state: "COMPLETED", current_step: "filter-preview-complete", result: { state: "READY", message: "Filtre hazır", filters: [{ field: "gelir", operator: "GT", value: "150", label: "gelir üzerinde 150" }], matching_row_count: 1 } }), { status: 200 }));
      const analysisStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/analysis\/agentic\/jobs$/);
      if (analysisStartMatch && init?.method === "POST") {
        const suffix = analysisStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_analysis_${suffix}`, state: "QUEUED", current_step: "analysis-planning" }), { status: 202 }));
      }
      const analysisPollMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]$/);
      if (analysisPollMatch) {
        const suffix = analysisPollMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_analysis_${suffix}`, state: "COMPLETED", current_step: "analysis-complete", items: [{ id: `run_${suffix}`, tool_name: "trend.v1" }], skipped_intents: [] }), { status: 200 }));
      }
      const questionStartMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/suggested-questions\/jobs$/);
      if (questionStartMatch && init?.method === "POST") {
        const suffix = questionStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_questions_${suffix}`, state: "QUEUED", current_step: "suggested-questions-planning" }), { status: 202 }));
      }
      const questionPollMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/suggested-questions\/jobs\/job_questions_[12]$/);
      if (questionPollMatch) return Promise.resolve(new Response(JSON.stringify({ id: `job_questions_${questionPollMatch[1].slice(-1)}`, state: "COMPLETED", current_step: "suggested-questions-complete", result: { state: "COMPLETED", questions: ["Hangi kırılım değişti?"] } }), { status: 200 }));
      if (/\/analysis\/job_analysis_[12]\/insight-draft$/.test(url) && init?.method === "POST") return Promise.resolve(new Response(JSON.stringify({ title: "Değişim", summary: "Özet", plain_language: { what_we_saw: "Gördük", why_it_matters: "Önemli", next_step: "Kontrol et" }, confidence: { score: 80, label: "Yüksek" }, evidence: { limitations: [] } }), { status: 200 }));
      if (/\/analysis\/job_analysis_[12]\/chart-plan$/.test(url) && init?.method === "POST") return Promise.resolve(new Response(JSON.stringify({ state: "READY", chart_type: "BAR", title: "Kırılımlar", description: "Karşılaştırma", reason: "Karşılaştırma uygun", data: [{ label: "A", value: 1 }], table: { columns: ["grup", "değer"], rows: [{ grup: "A", değer: 1 }] }, evidence: { analysis_job_id: url.includes("job_analysis_1") ? "job_analysis_1" : "job_analysis_2", tool: "trend.v1", scope_row_count: 1 } }), { status: 200 }));
      if (/\/analysis\/job_analysis_[12]\/forecast$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "READY", message: "Tahmin hazır", eligibility: { period_count: 12, usable_record_count: 12, unusable_record_count: 0 }, forecast: { prediction: 120, lower_bound: 100, upper_bound: 140, next_period: "2026-02-01T00:00:00", validation_mape: 8.2, method: "Hareketli ortalama" } }), { status: 200 }));
      if (/\/analysis\/job_analysis_[12]\/forecast-insight-draft$/.test(url) && init?.method === "POST") return Promise.resolve(new Response(JSON.stringify({ title: "Gelir tahmini", summary: "Özet", plain_language: { what_we_saw: "Gördük", why_it_matters: "Önemli", next_step: "Kontrol et" }, confidence: { score: 68, label: "Orta" }, evidence: { limitations: ["Kesin değil"] } }), { status: 200 }));
      const publishMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/forecast-insight$/);
      if (publishMatch && init?.method === "POST") return new Promise<Response>((resolve) => publishResolvers.set(publishMatch[1], resolve));
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: ["gelir"], rows: [{ gelir: "200" }], row_count: 1 }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 1, changes: [], plan_steps: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} />;
    const analysisPollDelayForTest = 900;
    const flushMicrotasks = async () => {
      await act(async () => {
        for (let step = 0; step < 10; step += 1) await Promise.resolve();
      });
    };
    const startForecastPanel = async () => {
      const input = container.querySelector<HTMLInputElement>('input[aria-label="Filtre isteğiniz"]');
      if (input && !input.value) {
        await act(async () => {
          Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value")?.set?.call(input, "gelir 150 üzeri");
          input.dispatchEvent(new Event("input", { bubbles: true }));
        });
      }
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Filtreyi önizle")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Bu kapsamla analiz et")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
    };
    const publishForecast = async () => {
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Tahmini içgörü olarak kaydet")?.click();
      });
      await flushMicrotasks();
    };

    await act(async () => root.render(renderHub("project_1", "dataset_1")));
    await flushEffects();
    await flushEffects();
    const advancedTools = container.querySelector<HTMLDetailsElement>("details.analysis-advanced");
    await act(async () => {
      if (advancedTools) {
        advancedTools.open = true;
        advancedTools.dispatchEvent(new Event("toggle", { bubbles: true }));
      }
    });
    await flushEffects();
    vi.useFakeTimers();

    await startForecastPanel();
    await publishForecast();
    expect(publishResolvers.has("project_1")).toBe(true);

    await act(async () => root.render(renderHub("project_2", "dataset_2")));
    await flushMicrotasks();
    await act(async () => publishResolvers.get("project_1")?.(new Response(JSON.stringify({ id: "insight_1", reused: false }), { status: 201 })));
    await flushMicrotasks();
    expect(container.textContent).not.toContain("Tahmin içgörüsü bu projeye kaydedildi");
    expect(container.textContent).not.toContain("Tahmin içgörüsü kaydedilemedi");

    await startForecastPanel();
    await publishForecast();
    expect(publishResolvers.has("project_2")).toBe(true);
    await act(async () => publishResolvers.get("project_2")?.(new Response(JSON.stringify({ id: "insight_2", reused: false }), { status: 201 })));
    await flushMicrotasks();
    expect(container.textContent).toContain("Tahmin içgörüsü bu projeye kaydedildi");

    await act(async () => root.unmount());
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("ignores an insight publication result after its project, dataset, or analysis scope changes", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const publishResolvers = new Map<string, (response: Response) => void>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const filterStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs$/);
      if (filterStartMatch && init?.method === "POST") {
        const suffix = filterStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_filter_${suffix}`, state: "QUEUED", current_step: "filter-preview-planning" }), { status: 202 }));
      }
      const filterPollMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs\/job_filter_[12]$/);
      if (filterPollMatch) return Promise.resolve(new Response(JSON.stringify({ id: `job_filter_${filterPollMatch[1].slice(-1)}`, state: "COMPLETED", current_step: "filter-preview-complete", result: { state: "READY", message: "Filtre hazır", filters: [{ field: "gelir", operator: "GT", value: "150", label: "gelir üzerinde 150" }], matching_row_count: 1 } }), { status: 200 }));
      const analysisStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/analysis\/agentic\/jobs$/);
      if (analysisStartMatch && init?.method === "POST") {
        const suffix = analysisStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_analysis_${suffix}`, state: "QUEUED", current_step: "analysis-planning" }), { status: 202 }));
      }
      const analysisPollMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]$/);
      if (analysisPollMatch) {
        const suffix = analysisPollMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_analysis_${suffix}`, state: "COMPLETED", current_step: "analysis-complete", items: [{ id: `run_${suffix}`, tool_name: "trend.v1" }], skipped_intents: [] }), { status: 200 }));
      }
      const questionStartMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/suggested-questions\/jobs$/);
      if (questionStartMatch && init?.method === "POST") {
        const suffix = questionStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_questions_${suffix}`, state: "QUEUED", current_step: "suggested-questions-planning" }), { status: 202 }));
      }
      const questionPollMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/suggested-questions\/jobs\/job_questions_[12]$/);
      if (questionPollMatch) return Promise.resolve(new Response(JSON.stringify({ id: `job_questions_${questionPollMatch[1].slice(-1)}`, state: "COMPLETED", current_step: "suggested-questions-complete", result: { state: "COMPLETED", questions: ["Hangi kırılım değişti?"] } }), { status: 200 }));
      if (/\/analysis\/job_analysis_[12]\/insight-draft$/.test(url) && init?.method === "POST") return Promise.resolve(new Response(JSON.stringify({ title: "Değişim", summary: "Özet", plain_language: { what_we_saw: "Gördük", why_it_matters: "Önemli", next_step: "Kontrol et" }, confidence: { score: 80, label: "Yüksek" }, evidence: { limitations: [] } }), { status: 200 }));
      if (/\/analysis\/job_analysis_[12]\/chart-plan$/.test(url) && init?.method === "POST") return Promise.resolve(new Response(JSON.stringify({ state: "READY", chart_type: "BAR", title: "Kırılımlar", description: "Karşılaştırma", reason: "Karşılaştırma uygun", data: [{ label: "A", value: 1 }], table: { columns: ["grup", "değer"], rows: [{ grup: "A", değer: 1 }] }, evidence: { analysis_job_id: url.includes("job_analysis_1") ? "job_analysis_1" : "job_analysis_2", tool: "trend.v1", scope_row_count: 1 } }), { status: 200 }));
      if (/\/analysis\/job_analysis_[12]\/forecast$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "NOT_AVAILABLE", message: "Tarih alanı yok", guidance: { missing: ["DATE"], next_steps: ["Tarih alanı ekleyin."] } }), { status: 200 }));
      const publishMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/insights$/);
      if (publishMatch && init?.method === "POST") return new Promise<Response>((resolve) => publishResolvers.set(publishMatch[1], resolve));
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: ["gelir"], rows: [{ gelir: "200" }], row_count: 1 }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 1, changes: [], plan_steps: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} />;
    const analysisPollDelayForTest = 900;
    const flushMicrotasks = async () => {
      await act(async () => {
        for (let step = 0; step < 10; step += 1) await Promise.resolve();
      });
    };
    const startInsightPanel = async () => {
      const input = container.querySelector<HTMLInputElement>('input[aria-label="Filtre isteğiniz"]');
      if (input && !input.value) {
        await act(async () => {
          Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value")?.set?.call(input, "gelir 150 üzeri");
          input.dispatchEvent(new Event("input", { bubbles: true }));
        });
      }
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Filtreyi önizle")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Bu kapsamla analiz et")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
    };
    const publishInsight = async () => {
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "İçgörü olarak kaydet")?.click();
      });
      await flushMicrotasks();
    };

    await act(async () => root.render(renderHub("project_1", "dataset_1")));
    await flushEffects();
    await flushEffects();
    const advancedTools = container.querySelector<HTMLDetailsElement>("details.analysis-advanced");
    await act(async () => {
      if (advancedTools) {
        advancedTools.open = true;
        advancedTools.dispatchEvent(new Event("toggle", { bubbles: true }));
      }
    });
    await flushEffects();
    vi.useFakeTimers();

    await startInsightPanel();
    await publishInsight();
    expect(publishResolvers.has("project_1")).toBe(true);

    await act(async () => root.render(renderHub("project_2", "dataset_2")));
    await flushMicrotasks();
    await act(async () => publishResolvers.get("project_1")?.(new Response(JSON.stringify({ id: "insight_1", reused: false }), { status: 201 })));
    await flushMicrotasks();
    expect(container.textContent).not.toContain("İçgörü bu projeye kaydedildi");
    expect(container.textContent).not.toContain("İçgörü yayınlanamadı");

    await startInsightPanel();
    await publishInsight();
    expect(publishResolvers.has("project_2")).toBe(true);
    await act(async () => publishResolvers.get("project_2")?.(new Response(JSON.stringify({ id: "insight_2", reused: false }), { status: 201 })));
    await flushMicrotasks();
    expect(container.textContent).toContain("İçgörü bu projeye kaydedildi");

    await act(async () => root.unmount());
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts chart view polling when its project, dataset, or analysis scope changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const chartRequestSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const filterStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs$/);
      if (filterStartMatch && init?.method === "POST") {
        const suffix = filterStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_filter_${suffix}`, state: "QUEUED", current_step: "filter-preview-planning" }), { status: 202 }));
      }
      const filterPollMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/filter-preview\/jobs\/job_filter_[12]$/);
      if (filterPollMatch) return Promise.resolve(new Response(JSON.stringify({ id: `job_filter_${filterPollMatch[1].slice(-1)}`, state: "COMPLETED", current_step: "filter-preview-complete", result: { state: "READY", message: "Filtre hazır", filters: [{ field: "gelir", operator: "GT", value: "150", label: "gelir üzerinde 150" }], matching_row_count: 1 } }), { status: 200 }));
      const analysisStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/analysis\/agentic\/jobs$/);
      if (analysisStartMatch && init?.method === "POST") {
        const suffix = analysisStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_analysis_${suffix}`, state: "QUEUED", current_step: "analysis-planning" }), { status: 202 }));
      }
      const analysisPollMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]$/);
      if (analysisPollMatch) {
        const suffix = analysisPollMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_analysis_${suffix}`, state: "COMPLETED", current_step: "analysis-complete", items: [{ id: `run_${suffix}`, tool_name: "trend.v1" }], skipped_intents: [] }), { status: 200 }));
      }
      const questionStartMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/suggested-questions\/jobs$/);
      if (questionStartMatch && init?.method === "POST") {
        const suffix = questionStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_questions_${suffix}`, state: "QUEUED", current_step: "suggested-questions-planning" }), { status: 202 }));
      }
      const questionPollMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/suggested-questions\/jobs\/job_questions_[12]$/);
      if (questionPollMatch) return Promise.resolve(new Response(JSON.stringify({ id: `job_questions_${questionPollMatch[1].slice(-1)}`, state: "COMPLETED", current_step: "suggested-questions-complete", result: { state: "COMPLETED", questions: ["Hangi kırılım değişti?"] } }), { status: 200 }));
      if (/\/analysis\/job_analysis_[12]\/insight-draft$/.test(url) && init?.method === "POST") return Promise.resolve(new Response(JSON.stringify({ title: "Değişim", summary: "Özet", plain_language: { what_we_saw: "Gördük", why_it_matters: "Önemli", next_step: "Kontrol et" }, confidence: { score: 80, label: "Yüksek" }, evidence: { limitations: [] } }), { status: 200 }));
      if (/\/analysis\/job_analysis_[12]\/chart-plan$/.test(url) && init?.method === "POST") return Promise.resolve(new Response(JSON.stringify({ state: "READY", chart_type: "BAR", title: "Kırılımlar", description: "Karşılaştırma", reason: "Karşılaştırma uygun", data: [{ label: "A", value: 1 }], table: { columns: ["grup", "değer"], rows: [{ grup: "A", değer: 1 }] }, evidence: { analysis_job_id: url.includes("job_analysis_1") ? "job_analysis_1" : "job_analysis_2", tool: "trend.v1", scope_row_count: 1 } }), { status: 200 }));
      if (/\/analysis\/job_analysis_[12]\/forecast$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "NOT_AVAILABLE", message: "Tarih alanı yok", guidance: { missing: ["DATE"], next_steps: ["Tarih alanı ekleyin."] } }), { status: 200 }));
      const chartStartMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/chart-request\/jobs$/);
      if (chartStartMatch && init?.method === "POST") {
        const suffix = chartStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_chart_${suffix}`, state: "QUEUED", current_step: "chart-request-planning" }), { status: 202 }));
      }
      const chartPollMatch = url.match(/\/projects\/(project_[12])\/analysis\/job_analysis_[12]\/chart-request\/jobs\/job_chart_[12]$/);
      if (chartPollMatch) {
        const projectId = chartPollMatch[1];
        const signal = init?.signal;
        if (signal) chartRequestSignals.set(projectId, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: ["gelir"], rows: [{ gelir: "200" }], row_count: 1 }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 1, changes: [], plan_steps: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} />;
    const analysisPollDelayForTest = 900;
    const flushMicrotasks = async () => {
      await act(async () => {
        for (let step = 0; step < 10; step += 1) await Promise.resolve();
      });
    };
    const startAnalysis = async () => {
      const input = container.querySelector<HTMLInputElement>('input[aria-label="Filtre isteğiniz"]');
      if (input && !input.value) {
        await act(async () => {
          Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value")?.set?.call(input, "gelir 150 üzeri");
          input.dispatchEvent(new Event("input", { bubbles: true }));
        });
      }
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Filtreyi önizle")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Bu kapsamla analiz et")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
    };
    const startChartRequest = async () => {
      const input = container.querySelector<HTMLInputElement>('input[aria-label="Görsel isteğiniz"]');
      await act(async () => {
        Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value")?.set?.call(input, "Geliri tablo olarak göster");
        input?.dispatchEvent(new Event("input", { bubbles: true }));
      });
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Görseli hazırla")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
      await flushMicrotasks();
    };

    await act(async () => root.render(renderHub("project_1", "dataset_1")));
    await flushEffects();
    await flushEffects();
    const advancedTools = container.querySelector<HTMLDetailsElement>("details.analysis-advanced");
    await act(async () => {
      if (advancedTools) {
        advancedTools.open = true;
        advancedTools.dispatchEvent(new Event("toggle", { bubbles: true }));
      }
    });
    await flushEffects();
    vi.useFakeTimers();

    await startAnalysis();
    await startChartRequest();
    expect(chartRequestSignals.get("project_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2", "dataset_2")));
    await flushMicrotasks();
    expect(chartRequestSignals.get("project_1")?.aborted).toBe(true);
    expect(container.textContent).not.toContain("Görsel isteği tamamlanamadı");

    await startAnalysis();
    await startChartRequest();
    expect(chartRequestSignals.get("project_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(chartRequestSignals.get("project_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts data understanding polling when its project or dataset scope changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const understandingSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const understandingStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/data-understanding\/jobs$/);
      if (understandingStartMatch && init?.method === "POST") {
        const suffix = understandingStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_understanding_${suffix}`, state: "QUEUED", current_step: "data-understanding-planning" }), { status: 202 }));
      }
      const understandingPollMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/data-understanding\/jobs\/job_understanding_[12]$/);
      if (understandingPollMatch) {
        const scope = `${understandingPollMatch[1]}:${understandingPollMatch[2]}`;
        const signal = init?.signal;
        if (signal) understandingSignals.set(scope, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: [], rows: [], row_count: 0 }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 0, changes: [], plan_steps: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} />;
    const understandingPollDelayForTest = 900;
    const flushMicrotasks = async () => {
      await act(async () => {
        for (let step = 0; step < 6; step += 1) await Promise.resolve();
      });
    };
    const startUnderstanding = async () => {
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Alanları anla")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(understandingPollDelayForTest); });
    };

    await act(async () => root.render(renderHub("project_1", "dataset_1")));
    await flushEffects();
    await flushEffects();
    const advancedTools = container.querySelector<HTMLDetailsElement>("details.analysis-advanced");
    await act(async () => {
      if (advancedTools) {
        advancedTools.open = true;
        advancedTools.dispatchEvent(new Event("toggle", { bubbles: true }));
      }
    });
    await flushEffects();
    vi.useFakeTimers();

    await startUnderstanding();
    expect(understandingSignals.get("project_1:dataset_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2", "dataset_2")));
    await flushMicrotasks();
    expect(understandingSignals.get("project_1:dataset_1")?.aborted).toBe(true);
    expect(container.textContent).not.toContain("Alan analizi tamamlanamadı");

    await startUnderstanding();
    expect(understandingSignals.get("project_2:dataset_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(understandingSignals.get("project_2:dataset_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts cleaning plan polling when its project or dataset scope changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const cleaningPlanSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const cleaningPlanStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/cleaning-plan\/jobs$/);
      if (cleaningPlanStartMatch && init?.method === "POST") {
        const suffix = cleaningPlanStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_plan_${suffix}`, state: "QUEUED", current_step: "cleaning-plan-planning" }), { status: 202 }));
      }
      const cleaningPlanPollMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/cleaning-plan\/jobs\/job_plan_[12]$/);
      if (cleaningPlanPollMatch) {
        const scope = `${cleaningPlanPollMatch[1]}:${cleaningPlanPollMatch[2]}`;
        const signal = init?.signal;
        if (signal) cleaningPlanSignals.set(scope, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: [], rows: [], row_count: 0 }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 0, changes: [], plan_steps: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} />;
    const cleaningPlanPollDelayForTest = 900;
    const flushMicrotasks = async () => {
      await act(async () => {
        for (let step = 0; step < 6; step += 1) await Promise.resolve();
      });
    };
    const startCleaningPlan = async () => {
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Temizleme planı")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(cleaningPlanPollDelayForTest); });
    };

    await act(async () => root.render(renderHub("project_1", "dataset_1")));
    await flushEffects();
    await flushEffects();
    const advancedTools = container.querySelector<HTMLDetailsElement>("details.analysis-advanced");
    await act(async () => {
      if (advancedTools) {
        advancedTools.open = true;
        advancedTools.dispatchEvent(new Event("toggle", { bubbles: true }));
      }
    });
    await flushEffects();
    vi.useFakeTimers();

    await startCleaningPlan();
    expect(cleaningPlanSignals.get("project_1:dataset_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2", "dataset_2")));
    await flushMicrotasks();
    expect(cleaningPlanSignals.get("project_1:dataset_1")?.aborted).toBe(true);
    expect(container.textContent).not.toContain("Temizleme planı oluşturulamadı");

    await startCleaningPlan();
    expect(cleaningPlanSignals.get("project_2:dataset_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(cleaningPlanSignals.get("project_2:dataset_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("ignores a cleaning plan review submission result after its project and dataset scope changes", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const reviewResolvers = new Map<string, (response: Response) => void>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const reviewMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/cleaning-plan\/review$/);
      if (reviewMatch && init?.method === "POST") {
        const scope = `${reviewMatch[1]}:${reviewMatch[2]}`;
        return new Promise<Response>((resolve) => reviewResolvers.set(scope, resolve));
      }
      const cleaningPlanStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/cleaning-plan\/jobs$/);
      if (cleaningPlanStartMatch && init?.method === "POST") {
        const suffix = cleaningPlanStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_plan_${suffix}`, state: "QUEUED", current_step: "cleaning-plan-planning" }), { status: 202 }));
      }
      const cleaningPlanPollMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/cleaning-plan\/jobs\/job_plan_[12]$/);
      if (cleaningPlanPollMatch) {
        const suffix = cleaningPlanPollMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_plan_${suffix}`, state: "COMPLETED", current_step: "cleaning-plan-complete", result: { state: "READY_FOR_REVIEW", steps: [{ field: "email", action: "protect_pii", risk: "HIGH", approval_required: true, reason: "Hassas alan" }] } }), { status: 200 }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: [], rows: [], row_count: 0 }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 0, changes: [], plan_steps: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} />;
    const cleaningPlanPollDelayForTest = 900;
    const flushMicrotasks = async () => {
      await act(async () => {
        for (let step = 0; step < 6; step += 1) await Promise.resolve();
      });
    };
    const createCleaningPlan = async () => {
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Temizleme planı")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(cleaningPlanPollDelayForTest); });
      await flushMicrotasks();
    };
    const submitCleaningPlan = async () => {
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "İnceleme kuyruğuna gönder")?.click();
      });
      await flushMicrotasks();
    };

    await act(async () => root.render(renderHub("project_1", "dataset_1")));
    await flushEffects();
    await flushEffects();
    const advancedTools = container.querySelector<HTMLDetailsElement>("details.analysis-advanced");
    await act(async () => {
      if (advancedTools) {
        advancedTools.open = true;
        advancedTools.dispatchEvent(new Event("toggle", { bubbles: true }));
      }
    });
    await flushEffects();
    vi.useFakeTimers();

    await createCleaningPlan();
    await submitCleaningPlan();
    expect(reviewResolvers.has("project_1:dataset_1")).toBe(true);

    await act(async () => root.render(renderHub("project_2", "dataset_2")));
    await flushMicrotasks();
    await act(async () => reviewResolvers.get("project_1:dataset_1")?.(new Response(JSON.stringify({ id: "review_1" }), { status: 201 })));
    await flushMicrotasks();
    expect(container.textContent).not.toContain("İnceleme kaydı oluşturuldu");

    await createCleaningPlan();
    await submitCleaningPlan();
    expect(reviewResolvers.has("project_2:dataset_2")).toBe(true);
    await act(async () => reviewResolvers.get("project_2:dataset_2")?.(new Response(JSON.stringify({ id: "review_2" }), { status: 201 })));
    await flushMicrotasks();
    expect(container.textContent).toContain("İnceleme kaydı oluşturuldu");

    await act(async () => root.unmount());
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts cleaning apply polling when its project or dataset scope changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const cleaningApplySignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const cleaningPlanStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/cleaning-plan\/jobs$/);
      if (cleaningPlanStartMatch && init?.method === "POST") {
        const suffix = cleaningPlanStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_plan_${suffix}`, state: "QUEUED", current_step: "cleaning-plan-planning" }), { status: 202 }));
      }
      const cleaningPlanPollMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/cleaning-plan\/jobs\/job_plan_[12]$/);
      if (cleaningPlanPollMatch) {
        const suffix = cleaningPlanPollMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_plan_${suffix}`, state: "COMPLETED", current_step: "cleaning-plan-complete", result: { state: "READY", steps: [{ field: "email", action: "normalize", risk: "LOW", approval_required: false, reason: "Biçim birleştirilebilir" }] } }), { status: 200 }));
      }
      const cleaningApplyStartMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/cleaning-plan\/apply\/jobs$/);
      if (cleaningApplyStartMatch && init?.method === "POST") {
        const suffix = cleaningApplyStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_clean_${suffix}`, state: "QUEUED", current_step: "cleaning-planning" }), { status: 202 }));
      }
      const cleaningApplyPollMatch = url.match(/\/projects\/(project_[12])\/datasets\/(dataset_[12])\/cleaning-plan\/apply\/jobs\/job_clean_[12]$/);
      if (cleaningApplyPollMatch) {
        const scope = `${cleaningApplyPollMatch[1]}:${cleaningApplyPollMatch[2]}`;
        const signal = init?.signal;
        if (signal) cleaningApplySignals.set(scope, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: [], rows: [], row_count: 0 }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) {
        const suffix = url.includes("dataset_1") ? "1" : "2";
        return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_version_id: `version_${suffix}`, raw_row_count: 1, clean_row_count: null, changes: [], plan_steps: [] }), { status: 200 }));
      }
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} />;
    const pollDelayForTest = 900;
    const flushMicrotasks = async () => {
      await act(async () => {
        for (let step = 0; step < 6; step += 1) await Promise.resolve();
      });
    };
    const createAndApplyPlan = async () => {
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Temizleme planı")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(pollDelayForTest); });
      await flushMicrotasks();
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Temizlenmiş sürüm oluştur")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(pollDelayForTest); });
    };

    await act(async () => root.render(renderHub("project_1", "dataset_1")));
    await flushEffects();
    await flushEffects();
    const advancedTools = container.querySelector<HTMLDetailsElement>("details.analysis-advanced");
    await act(async () => {
      if (advancedTools) {
        advancedTools.open = true;
        advancedTools.dispatchEvent(new Event("toggle", { bubbles: true }));
      }
    });
    await flushEffects();
    vi.useFakeTimers();

    await createAndApplyPlan();
    expect(cleaningApplySignals.get("project_1:dataset_1")?.aborted).toBe(false);
    expect(container.textContent).toContain("Temiz sürüm arka planda başlatıldı");

    await act(async () => root.render(renderHub("project_2", "dataset_2")));
    await flushMicrotasks();
    expect(cleaningApplySignals.get("project_1:dataset_1")?.aborted).toBe(true);
    expect(container.textContent).not.toContain("Temiz sürüm arka planda başlatıldı");
    expect(container.textContent).not.toContain("Temizlenmiş sürüm oluşturulamadı");

    await createAndApplyPlan();
    expect(cleaningApplySignals.get("project_2:dataset_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(cleaningApplySignals.get("project_2:dataset_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts master dataset plan polling when its project scope changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const masterPlanSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const masterPlanStartMatch = url.match(/\/projects\/(project_[12])\/master-dataset-plan\/jobs$/);
      if (masterPlanStartMatch && init?.method === "POST") {
        const suffix = masterPlanStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_master_${suffix}`, state: "QUEUED", current_step: "master-dataset-planning" }), { status: 202 }));
      }
      const masterPlanPollMatch = url.match(/\/projects\/(project_[12])\/master-dataset-plan\/jobs\/job_master_[12]$/);
      if (masterPlanPollMatch) {
        const projectId = masterPlanPollMatch[1];
        const signal = init?.signal;
        if (signal) masterPlanSignals.set(projectId, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: [], rows: [], row_count: 0 }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 0, changes: [], plan_steps: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} />;
    const masterPlanPollDelayForTest = 900;
    const flushMicrotasks = async () => {
      await act(async () => {
        for (let step = 0; step < 6; step += 1) await Promise.resolve();
      });
    };
    const startMasterPlan = async () => {
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Bağlantıları planla")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(masterPlanPollDelayForTest); });
    };

    await act(async () => root.render(renderHub("project_1", "dataset_1")));
    await flushEffects();
    await flushEffects();
    const advancedTools = container.querySelector<HTMLDetailsElement>("details.analysis-advanced");
    await act(async () => {
      if (advancedTools) {
        advancedTools.open = true;
        advancedTools.dispatchEvent(new Event("toggle", { bubbles: true }));
      }
    });
    await flushEffects();
    vi.useFakeTimers();

    await startMasterPlan();
    expect(masterPlanSignals.get("project_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2", "dataset_2")));
    await flushMicrotasks();
    expect(masterPlanSignals.get("project_1")?.aborted).toBe(true);
    expect(container.textContent).not.toContain("Ana veri planı oluşturulamadı");

    await startMasterPlan();
    expect(masterPlanSignals.get("project_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(masterPlanSignals.get("project_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("ignores a master dataset plan review submission result after its project scope changes", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const reviewResolvers = new Map<string, (response: Response) => void>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const reviewMatch = url.match(/\/projects\/(project_[12])\/master-dataset-plan\/review$/);
      if (reviewMatch && init?.method === "POST") return new Promise<Response>((resolve) => reviewResolvers.set(reviewMatch[1], resolve));
      const masterPlanStartMatch = url.match(/\/projects\/(project_[12])\/master-dataset-plan\/jobs$/);
      if (masterPlanStartMatch && init?.method === "POST") {
        const suffix = masterPlanStartMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_master_${suffix}`, state: "QUEUED", current_step: "master-dataset-planning" }), { status: 202 }));
      }
      const masterPlanPollMatch = url.match(/\/projects\/(project_[12])\/master-dataset-plan\/jobs\/job_master_[12]$/);
      if (masterPlanPollMatch) {
        const suffix = masterPlanPollMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_master_${suffix}`, state: "COMPLETED", current_step: "master-dataset-plan-complete", result: { state: "FALLBACK", master_dataset_id: `dataset_${suffix}`, record_grain: "Her kayıt", enrichments: [], deferred_connections: [], summary: `Kaynak ${suffix} başlangıç olarak önerildi.` } }), { status: 200 }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      if (url.endsWith("/source-inventory") || url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: [], rows: [], row_count: 0 }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 0, changes: [], plan_steps: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, datasetId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={datasetId} />;
    const masterPlanPollDelayForTest = 900;
    const flushMicrotasks = async () => {
      await act(async () => {
        for (let step = 0; step < 6; step += 1) await Promise.resolve();
      });
    };
    const createMasterPlan = async () => {
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Bağlantıları planla")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(masterPlanPollDelayForTest); });
      await flushMicrotasks();
    };
    const submitMasterPlan = async () => {
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Birleştirme onayına gönder")?.click();
      });
      await flushMicrotasks();
    };

    await act(async () => root.render(renderHub("project_1", "dataset_1")));
    await flushEffects();
    await flushEffects();
    const advancedTools = container.querySelector<HTMLDetailsElement>("details.analysis-advanced");
    await act(async () => {
      if (advancedTools) {
        advancedTools.open = true;
        advancedTools.dispatchEvent(new Event("toggle", { bubbles: true }));
      }
    });
    await flushEffects();
    vi.useFakeTimers();

    await createMasterPlan();
    await submitMasterPlan();
    expect(reviewResolvers.has("project_1")).toBe(true);

    await act(async () => root.render(renderHub("project_2", "dataset_2")));
    await flushMicrotasks();
    await createMasterPlan();
    await act(async () => reviewResolvers.get("project_1")?.(new Response(JSON.stringify({ id: "review_1" }), { status: 201 })));
    await flushMicrotasks();
    expect(container.textContent).not.toContain("Plan inceleme kuyruğuna gönderildi");
    expect(container.textContent).toContain("Birleştirme onayına gönder");

    await submitMasterPlan();
    expect(reviewResolvers.has("project_2")).toBe(true);
    await act(async () => reviewResolvers.get("project_2")?.(new Response(JSON.stringify({ id: "review_2" }), { status: 201 })));
    await flushMicrotasks();
    expect(container.textContent).toContain("Plan inceleme kuyruğuna gönderildi");

    await act(async () => root.unmount());
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts source clean output polling when its project or source scope changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const sourceExportSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const startMatch = url.match(/\/projects\/(project_[12])\/datasets\/(source_[12])\/source-clean-output\/exports\/CSV\/jobs$/);
      if (startMatch && init?.method === "POST") {
        const suffix = startMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_source_output_${suffix}`, state: "QUEUED", current_step: "source-output-export-planning" }), { status: 202 }));
      }
      const pollMatch = url.match(/\/projects\/(project_[12])\/datasets\/(source_[12])\/source-clean-output\/exports\/CSV\/jobs\/job_source_output_[12]$/);
      if (pollMatch) {
        const scope = `${pollMatch[1]}:${pollMatch[2]}`;
        const signal = init?.signal;
        if (signal) sourceExportSignals.set(scope, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `source_${suffix}`, name: `Görsel ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      const inventoryMatch = url.match(/\/projects\/(project_[12])\/source-inventory$/);
      if (inventoryMatch) {
        const suffix = inventoryMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `source_${suffix}`, name: `Görsel ${suffix}`, source_type: "IMAGE", source_kind: "FEEDBACK_IMAGE", readiness: "READY", readiness_reason: "Hazır", analysis_participation: "ELIGIBLE", participation_reason: "Hazır", next_action: "İncele", summary: { item_count: 1, field_count: 1, quality_issue_count: 0 } }] }), { status: 200 }));
      }
      if (/\/datasets\/source_[12]\/source-clean-output$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ name: "Temiz çıktı", output_kind: "FEEDBACK_RECORDS", columns: ["comment"], rows: [{ comment: "İyi" }], row_count: 1, history: { source_name: "Görsel", source_type: "IMAGE", output_kind_label: "Yorumlar", raw_item_count: 1, clean_row_count: 1 }, field_suggestions: { state: "COMPLETED", fields: [] } }), { status: 200 }));
      if (/\/datasets\/source_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("source_1") ? "source_1" : "source_2", columns: [], rows: [], row_count: 0 }), { status: 200 }));
      if (/\/datasets\/source_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 0, changes: [], plan_steps: [] }), { status: 200 }));
      if (url.endsWith("/source-groups/IMAGE/structured-output")) return Promise.resolve(new Response(JSON.stringify({ source_type: "IMAGE", source_count: 1, structured_source_count: 1, columns: ["comment"], rows: [{ comment: "İyi" }], row_count: 1, excluded: [] }), { status: 200 }));
      if (url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, sourceId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={sourceId} />;
    const sourceExportPollDelayForTest = 900;
    const flushMicrotasks = async () => {
      await act(async () => {
        for (let step = 0; step < 6; step += 1) await Promise.resolve();
      });
    };
    const startSourceExport = async () => {
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "CSV oluştur")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(sourceExportPollDelayForTest); });
    };

    await act(async () => root.render(renderHub("project_1", "source_1")));
    await flushEffects();
    await flushEffects();
    vi.useFakeTimers();

    await startSourceExport();
    expect(sourceExportSignals.get("project_1:source_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2", "source_2")));
    await flushMicrotasks();
    expect(sourceExportSignals.get("project_1:source_1")?.aborted).toBe(true);
    expect(container.textContent).not.toContain("Temiz çıktı oluşturulamadı");
    expect(container.textContent).not.toContain("İndirme şimdi başlıyor");

    await startSourceExport();
    expect(sourceExportSignals.get("project_2:source_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(sourceExportSignals.get("project_2:source_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts source group export polling when its project or source type scope changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const groupExportSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const startMatch = url.match(/\/projects\/(project_[12])\/source-groups\/(TABLE|IMAGE)\/structured-output\/exports\/XLSX\/jobs$/);
      if (startMatch && init?.method === "POST") {
        const suffix = startMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_group_output_${suffix}`, state: "QUEUED", current_step: "source-group-export-planning" }), { status: 202 }));
      }
      const pollMatch = url.match(/\/projects\/(project_[12])\/source-groups\/(TABLE|IMAGE)\/structured-output\/exports\/XLSX\/jobs\/job_group_output_[12]$/);
      if (pollMatch) {
        const scope = `${pollMatch[1]}:${pollMatch[2]}`;
        const signal = init?.signal;
        if (signal) groupExportSignals.set(scope, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `source_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      const inventoryMatch = url.match(/\/projects\/(project_[12])\/source-inventory$/);
      if (inventoryMatch) {
        const suffix = inventoryMatch[1].slice(-1);
        const sourceType = suffix === "1" ? "TABLE" : "IMAGE";
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `source_${suffix}`, name: `Kaynak ${suffix}`, source_type: sourceType, source_kind: sourceType === "TABLE" ? "TABLE" : "IMAGE_TABLE", readiness: "READY", readiness_reason: "Hazır", analysis_participation: "ELIGIBLE", participation_reason: "Hazır", next_action: "İncele", summary: { item_count: 1, field_count: 1, quality_issue_count: 0 } }] }), { status: 200 }));
      }
      if (/\/datasets\/source_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("source_1") ? "source_1" : "source_2", columns: [], rows: [], row_count: 0 }), { status: 200 }));
      if (/\/datasets\/source_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 0, changes: [], plan_steps: [] }), { status: 200 }));
      if (/\/source-groups\/(TABLE|IMAGE)\/structured-output$/.test(url)) {
        const sourceType = url.includes("/TABLE/") ? "TABLE" : "IMAGE";
        return Promise.resolve(new Response(JSON.stringify({ source_type: sourceType, source_count: 1, structured_source_count: 1, columns: ["value"], rows: [{ value: "1" }], row_count: 1, excluded: [] }), { status: 200 }));
      }
      if (url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string, sourceId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} datasetId={sourceId} />;
    const groupExportPollDelayForTest = 900;
    const flushMicrotasks = async () => {
      await act(async () => {
        for (let step = 0; step < 6; step += 1) await Promise.resolve();
      });
    };
    const startGroupExport = async () => {
      await act(async () => {
        Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent?.includes("Excel çıktısı oluştur"))?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(groupExportPollDelayForTest); });
    };

    await act(async () => root.render(renderHub("project_1", "source_1")));
    await flushEffects();
    await flushEffects();
    vi.useFakeTimers();

    await startGroupExport();
    expect(groupExportSignals.get("project_1:TABLE")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2", "source_2")));
    await flushMicrotasks();
    expect(groupExportSignals.get("project_1:TABLE")?.aborted).toBe(true);
    expect(container.textContent).not.toContain("Kaynak grubu çıktısı oluşturulamadı");
    expect(container.textContent).not.toContain("İndirme şimdi başlıyor");

    await startGroupExport();
    expect(groupExportSignals.get("project_2:IMAGE")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(groupExportSignals.get("project_2:IMAGE")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("moves focus circularly between evidence attention targets", () => {
    const attentionDetails = document.createElement("details");
    attentionDetails.innerHTML = '<summary>Kronoloji</summary><button data-evidence-attention-target="true">İlk</button><button data-evidence-attention-target="true">İkinci</button><button data-evidence-attention-target="true">Üçüncü</button>';
    attentionDetails.open = true;
    document.body.appendChild(attentionDetails);
    const attentionTargets = attentionDetails.querySelectorAll("button");
    const attentionSummary = attentionDetails.querySelector("summary");

    expect(focusProjectAnalysisEvidenceAttention(attentionDetails, "first")).toBe(0);
    expect(document.activeElement).toBe(attentionTargets[0]);
    expect(focusProjectAnalysisEvidenceAttention(attentionDetails, "next")).toBe(1);
    expect(document.activeElement).toBe(attentionTargets[1]);
    expect(focusProjectAnalysisEvidenceAttention(attentionDetails, "next")).toBe(2);
    expect(focusProjectAnalysisEvidenceAttention(attentionDetails, "next")).toBe(0);
    expect(focusProjectAnalysisEvidenceAttention(attentionDetails, "previous")).toBe(2);
    expect(focusProjectAnalysisEvidenceAttentionByKey(attentionDetails, "ArrowRight")).toBe(0);
    expect(document.activeElement).toBe(attentionTargets[0]);
    expect(focusProjectAnalysisEvidenceAttentionByKey(attentionDetails, "ArrowLeft")).toBe(2);
    expect(document.activeElement).toBe(attentionTargets[2]);
    expect(focusProjectAnalysisEvidenceAttentionByKey(attentionDetails, "Home")).toBe(0);
    expect(document.activeElement).toBe(attentionTargets[0]);
    expect(focusProjectAnalysisEvidenceAttentionByKey(attentionDetails, "End")).toBe(2);
    expect(document.activeElement).toBe(attentionTargets[2]);
    expect(focusProjectAnalysisEvidenceAttentionByKey(attentionDetails, "Enter")).toBeUndefined();
    expect(document.activeElement).toBe(attentionTargets[2]);
    expect(closeProjectAnalysisEvidenceHistory(attentionDetails)).toBe(true);
    expect(attentionDetails.open).toBe(false);
    expect(document.activeElement).toBe(attentionSummary);
    expect(closeProjectAnalysisEvidenceHistory(attentionDetails)).toBe(false);
    expect(document.activeElement).toBe(attentionSummary);
    attentionDetails.remove();
  });

  it("renders and operates the multi-attention evidence toolbar", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const analysisItem = (insightId: string | undefined, jobId: string) => ({
      dataset_id: "dataset_sales",
      name: "Satışlar",
      state: "COMPLETED",
      job_id: jobId,
      insight_id: insightId,
      tool_run_count: 1,
      skipped_intents: [],
    });
    const historyItems = [{
      id: "job_current",
      state: "COMPLETED",
      current_step: "project-analysis-complete",
      created_at: "2026-10-25T08:30:00Z",
      dataset_version_ids: ["dataset_sales"],
      result: { state: "COMPLETED", items: [analysisItem(undefined, "job_source_current")], excluded: [] },
    }, {
      id: "job_middle",
      state: "COMPLETED",
      current_step: "project-analysis-complete",
      created_at: "2026-10-24T07:00:00Z",
      dataset_version_ids: ["dataset_sales"],
      result: { state: "COMPLETED", items: [analysisItem("insight_middle", "job_source_middle")], excluded: [] },
    }, {
      id: "job_oldest",
      state: "COMPLETED",
      current_step: "project-analysis-complete",
      created_at: "2026-10-23T06:00:00Z",
      dataset_version_ids: ["dataset_sales"],
      result: { state: "COMPLETED", items: [analysisItem("insight_oldest", "job_source_oldest")], excluded: [] },
    }];
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/analysis/agentic/jobs/history")) return new Response(JSON.stringify({ items: historyItems }), { status: 200 });
      if (url.endsWith("/analysis/agentic/jobs/latest")) return new Response(JSON.stringify({ item: historyItems[0] }), { status: 200 });
      if (url.endsWith("/datasets")) return new Response(JSON.stringify({ items: [{ id: "dataset_sales", name: "Satışlar", raw_version_id: "version_sales", import_state: "COMPLETED" }] }), { status: 200 });
      if (url.endsWith("/source-inventory")) return new Response(JSON.stringify({ items: [{ id: "dataset_sales", name: "Satışlar", source_type: "TABLE", source_kind: "TABLE", readiness: "READY", readiness_reason: "Hazır", analysis_participation: "ELIGIBLE", participation_reason: "Hazır", next_action: "Analiz et", summary: { item_count: 2, field_count: 2, quality_issue_count: 0 } }] }), { status: 200 });
      if (url.endsWith("/insights")) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      if (url.endsWith("/dataset_sales/preview")) return new Response(JSON.stringify({ dataset_id: "dataset_sales", columns: ["day", "sales"], rows: [{ day: "1", sales: "120" }], row_count: 1 }), { status: 200 });
      if (url.endsWith("/dataset_sales/cleaning-summary")) return new Response(JSON.stringify({ state: "PENDING", raw_version_id: "version_sales", raw_row_count: 1, clean_row_count: null, changes: [], plan_steps: [] }), { status: 200 });
      if (url.endsWith("/version_sales/quality")) return new Response(JSON.stringify({ profile: { row_count: 1, columns: [{ name: "day" }, { name: "sales" }] }, quality_issues: [] }), { status: 200 });
      if (url.endsWith("/source-groups/TABLE/structured-output")) return new Response(JSON.stringify({ source_type: "TABLE", source_count: 1, structured_source_count: 1, columns: ["day", "sales"], rows: [{ day: "1", sales: "120" }], row_count: 1, excluded: [] }), { status: 200 });
      return new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 });
    });
    vi.stubGlobal("fetch", fetcher);
    const container = document.createElement("div");
    document.body.appendChild(container);
    const root = createRoot(container);

    await act(async () => {
      root.render(<DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId="project_1" />);
    });
    await flushEffects();
    await flushEffects();
    await flushEffects();

    const evidenceHistory = container.querySelector<HTMLDetailsElement>(".analysis-evidence-history");
    await act(async () => {
      evidenceHistory?.querySelector("summary")?.click();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });

    const attentionTargets = evidenceHistory?.querySelectorAll<HTMLElement>("[data-evidence-attention-target]");
    const attentionNav = evidenceHistory?.querySelector<HTMLElement>(".analysis-evidence-attention-nav");
    const attentionButtons = attentionNav?.querySelectorAll<HTMLButtonElement>("button");
    expect(attentionTargets).toHaveLength(2);
    expect(attentionNav?.querySelector("span")?.textContent).toBe("Dikkat paketi 1/2 · Karşılaştırma sınırlı");
    expect(attentionNav?.querySelector("span")?.className).toBe("is-not_comparable");
    expect(attentionTargets?.[0]?.getAttribute("aria-label")).toBe("Satışlar açık kanıt paketi: 25 Eki 2026 11:30, Karşılaştırma sınırlı, dikkat sırası 1/2");
    expect(attentionTargets?.[1]?.getAttribute("aria-label")).toBe("Satışlar kanıt çalışmasını aç: 24 Eki 2026 10:00, Yeni içgörü, dikkat sırası 2/2");
    expect(attentionButtons?.[0]?.getAttribute("aria-keyshortcuts")).toBe("ArrowLeft Home");
    expect(attentionButtons?.[1]?.getAttribute("aria-keyshortcuts")).toBe("ArrowRight End");
    expect(attentionButtons?.[1]?.getAttribute("aria-label")).toBe("Satışlar için sonraki dikkat paketine odaklan: 2/2, 24 Eki 2026 10:00, Yeni içgörü");
    expect(document.activeElement).toBe(attentionTargets?.[0]);

    await act(async () => {
      attentionButtons?.[1]?.click();
      await Promise.resolve();
    });
    expect(document.activeElement).toBe(attentionTargets?.[1]);
    expect(attentionNav?.querySelector("span")?.textContent).toBe("Dikkat paketi 2/2 · Yeni içgörü");
    expect(attentionNav?.querySelector("span")?.className).toBe("is-new_insight");
    expect(attentionButtons?.[0]?.getAttribute("aria-label")).toBe("Satışlar için önceki dikkat paketine odaklan: 1/2, 25 Eki 2026 11:30, Karşılaştırma sınırlı");

    await act(async () => {
      attentionButtons?.[0]?.focus();
      attentionButtons?.[0]?.dispatchEvent(new KeyboardEvent("keydown", { key: "Home", bubbles: true }));
      await Promise.resolve();
    });
    expect(document.activeElement).toBe(attentionTargets?.[0]);
    expect(attentionNav?.querySelector("span")?.textContent).toBe("Dikkat paketi 1/2 · Karşılaştırma sınırlı");
    expect(attentionNav?.querySelector("span")?.className).toBe("is-not_comparable");

    await act(async () => {
      attentionTargets?.[0]?.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(evidenceHistory?.open).toBe(false);
    expect(document.activeElement).toBe(evidenceHistory?.querySelector("summary"));

    await act(async () => root.unmount());
    container.remove();
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("restores the newest persisted dataset and previews it after a page refresh", async () => {
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/datasets")) return new Response(JSON.stringify({
        items: [{ id: "dataset_september", name: "Eylül satışları", raw_version_id: "version_september", import_state: "COMPLETED" }],
      }), { status: 200 });
      if (url.endsWith("/source-inventory")) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      if (url.endsWith("/dataset_september/cleaning-summary")) return new Response(JSON.stringify({ state: "PENDING", raw_row_count: 1, clean_row_count: null, changes: [] }), { status: 200 });
      if (url.endsWith("/dataset_september/preview")) return new Response(JSON.stringify({
        dataset_id: "dataset_september", columns: ["day", "sales"], rows: [{ day: "1", sales: "120" }], row_count: 1,
      }), { status: 200 });
      if (url.endsWith("/version_september/quality")) return new Response(JSON.stringify({
        profile: { row_count: 1, columns: [{ name: "day" }, { name: "sales" }] }, quality_issues: [],
      }), { status: 200 });
      return new Response(JSON.stringify({ detail: "Not found" }), { status: 404 });
    });
    vi.stubGlobal("fetch", fetcher);
    const container = document.createElement("div");
    const root = createRoot(container);

    await act(async () => {
      root.render(<DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId="project_1" projectName="Eylül analizi" />);
    });
    await flushEffects();
    await flushEffects();
    await flushEffects();

    expect(container.textContent).toContain("Eylül satışları");
    expect(container.textContent).toContain("120");
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/workspace_1/projects/project_1/datasets", { signal: expect.any(AbortSignal) });

    await act(async () => root.unmount());
  });

  it("reopens the latest completed project analysis after a page refresh", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const fetcher = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/analysis/agentic/jobs/history")) return new Response(JSON.stringify({ items: [{
        id: "job_project_latest",
        state: "COMPLETED",
        current_step: "project-analysis-complete",
        created_at: "2026-10-25T08:30:00Z",
        dataset_version_ids: ["dataset_sales", "dataset_review"],
        result: { state: "COMPLETED", items: [{ dataset_id: "dataset_sales", name: "Satışlar", state: "COMPLETED", job_id: "job_sales", insight_id: "insight_sales_new", tool_run_count: 2, skipped_intents: [] }], excluded: [{ dataset_id: "dataset_review", name: "Eski tarama", reason: "Doğrulama gerekli." }] },
      }, {
        id: "job_project_old",
        state: "COMPLETED",
        current_step: "project-analysis-complete",
        created_at: "2026-10-24T07:00:00Z",
        dataset_version_ids: ["dataset_sales", "dataset_review"],
        result: { state: "COMPLETED", items: [{ dataset_id: "dataset_sales", name: "Satışlar", state: "COMPLETED", job_id: "job_sales_old", insight_id: "insight_sales", tool_run_count: 1, skipped_intents: [] }, { dataset_id: "dataset_review", name: "Eski tarama", state: "COMPLETED", job_id: "job_review_old", tool_run_count: 1, skipped_intents: [] }], excluded: [] },
      }] }), { status: 200 });
      if (url.endsWith("/analysis/agentic/jobs/latest")) return new Response(JSON.stringify({ item: {
        id: "job_project_latest",
        state: "COMPLETED",
        current_step: "project-analysis-complete",
        created_at: "2026-10-25T08:30:00Z",
        dataset_version_ids: ["dataset_sales", "dataset_review"],
        result: { state: "COMPLETED", items: [{ dataset_id: "dataset_sales", name: "Satışlar", state: "COMPLETED", job_id: "job_sales", insight_id: "insight_sales_new", tool_run_count: 2, skipped_intents: [] }], excluded: [{ dataset_id: "dataset_review", name: "Eski tarama", reason: "Doğrulama gerekli." }] },
      } }), { status: 200 });
      if (url.endsWith("/datasets")) return new Response(JSON.stringify({ items: [{ id: "dataset_sales", name: "Satışlar", raw_version_id: "version_sales", import_state: "COMPLETED" }] }), { status: 200 });
      if (url.endsWith("/source-inventory")) return new Response(JSON.stringify({ items: [{ id: "dataset_sales", name: "Satışlar", source_type: "TABLE", source_kind: "TABLE", readiness: "READY", readiness_reason: "Hazır", analysis_participation: "ELIGIBLE", participation_reason: "Hazır", next_action: "Analiz et", summary: { item_count: 2, field_count: 2, quality_issue_count: 0 } }, { id: "dataset_review", name: "Eski tarama", source_type: "IMAGE", source_kind: "FEEDBACK_IMAGE", readiness: "READY", readiness_reason: "Hazır", analysis_participation: "ELIGIBLE", participation_reason: "Hazır", next_action: "Analiz et", summary: { item_count: 1, field_count: 1, quality_issue_count: 0 } }, { id: "dataset_comments", name: "Yeni yorumlar", source_type: "DOCUMENT", source_kind: "DOCUMENT_TEXT", readiness: "READY", readiness_reason: "Hazır", analysis_participation: "ELIGIBLE", participation_reason: "Hazır", next_action: "Analiz et", summary: { item_count: 3, field_count: 1, quality_issue_count: 0 } }] }), { status: 200 });
      if (url.endsWith("/insights")) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      if (url.endsWith("/dataset_sales/preview")) return new Response(JSON.stringify({ dataset_id: "dataset_sales", columns: ["day", "sales"], rows: [{ day: "1", sales: "120" }], row_count: 1 }), { status: 200 });
      if (url.endsWith("/dataset_sales/cleaning-summary")) return new Response(JSON.stringify({ state: "PENDING", raw_version_id: "version_sales", raw_row_count: 1, clean_row_count: null, changes: [], plan_steps: [] }), { status: 200 });
      if (url.endsWith("/version_sales/quality")) return new Response(JSON.stringify({ profile: { row_count: 1, columns: [{ name: "day" }, { name: "sales" }] }, quality_issues: [] }), { status: 200 });
      if (url.endsWith("/source-groups/TABLE/structured-output")) return new Response(JSON.stringify({ source_type: "TABLE", source_count: 1, structured_source_count: 1, columns: ["day", "sales"], rows: [{ day: "1", sales: "120" }], row_count: 1, excluded: [] }), { status: 200 });
      if (url.endsWith("/analysis/agentic/jobs") && init?.method === "POST") return new Promise<Response>(() => undefined);
      return new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 });
    });
    vi.stubGlobal("fetch", fetcher);
    const container = document.createElement("div");
    document.body.appendChild(container);
    const root = createRoot(container);

    await act(async () => {
      root.render(<DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId="project_1" />);
    });
    await flushEffects();
    await flushEffects();
    await flushEffects();

    expect(container.textContent).toContain("Son tamamlanan kaynak analizi");
    expect(container.textContent).toContain("1 kaynak için son tamamlanan analiz yeniden açıldı.");
    expect(container.textContent).toContain("Kapsam değişti: 1 yeni kaynak bu geçmiş çalışmaya dahil değil; 1 kaynak yeniden analize hazır.");
    expect(container.querySelector<HTMLButtonElement>(".analysis-run-scope-action button")?.textContent).toContain("2 değişen kaynağı analiz et");
    expect(container.textContent).toContain("Proje iş kaydı: job_project_latest");
    expect(container.textContent).toContain("Kaynak2 kontrolKanıt paketiİçgörü");
    expect(container.textContent).toContain("Yeni içgörü");
    expect(container.querySelector(".analysis-change-focus")?.textContent).toContain("Değişiklik odağı1 yeni içgörü");
    expect(container.querySelector(".analysis-change-focus")?.textContent).toContain("SatışlarYeni içgörü");
    const focusedResult = container.querySelector<HTMLElement>('[data-analysis-source-id="dataset_sales"]');
    expect(focusedResult?.tabIndex).toBe(-1);
    expect(focusedResult?.querySelector(".analysis-evidence-position")?.textContent).toBe("Görünür geçmiş: 1/2 kanıt paketi · 1 dikkat gerektiren · en yeniden eskiye");
    const evidenceHistory = focusedResult?.querySelector<HTMLDetailsElement>(".analysis-evidence-history");
    expect(evidenceHistory?.open).toBe(false);
    expect(evidenceHistory?.querySelector("summary")?.getAttribute("aria-label")).toBe("Satışlar kanıt kronolojisi: 1/2 paket, 1 dikkat gerektiren paket; açıldığında ilk dikkat paketine odaklanır, aç veya kapat");
    await act(async () => {
      evidenceHistory?.querySelector("summary")?.click();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(evidenceHistory?.open).toBe(true);
    const currentAttentionEvidence = evidenceHistory?.querySelector<HTMLElement>(".analysis-evidence-history-current");
    expect(currentAttentionEvidence?.getAttribute("aria-label")).toBe("Satışlar açık kanıt paketi: 25 Eki 2026 11:30, Yeni içgörü");
    expect(document.activeElement).toBe(currentAttentionEvidence);
    expect(evidenceHistory?.querySelector(".analysis-evidence-attention-nav")).toBeNull();
    const initialEvidenceRows = evidenceHistory?.querySelectorAll(".analysis-evidence-history-list > li");
    expect(initialEvidenceRows).toHaveLength(2);
    expect(initialEvidenceRows?.[0]?.getAttribute("aria-current")).toBe("true");
    expect(initialEvidenceRows?.[1]?.hasAttribute("aria-current")).toBe(false);
    expect(evidenceHistory?.textContent).toContain("25 Eki 2026 11:30Yeni içgörüŞu an açık");
    expect(evidenceHistory?.textContent).toContain("24 Eki 2026 10:00İlk kanıt paketi");
    expect(evidenceHistory?.querySelector<HTMLButtonElement>('[aria-label="Satışlar kanıt çalışmasını aç: 24 Eki 2026 10:00, İlk kanıt paketi"]')).not.toBeNull();
    expect(evidenceHistory?.querySelector('[aria-label="Satışlar için daha yeni kanıtı aç: 25 Eki 2026 11:30, Yeni içgörü"]')).toBeNull();
    expect(evidenceHistory?.querySelector<HTMLButtonElement>('[aria-label="Satışlar için daha eski kanıtı aç: 24 Eki 2026 10:00, İlk kanıt paketi"]')?.textContent).toBe("Daha eski kanıt24 Eki 2026 10:00İlk kanıt paketi");
    await act(async () => {
      container.querySelector<HTMLButtonElement>('[aria-label="Satışlar sonucuna git: Yeni içgörü"]')?.click();
      await Promise.resolve();
    });
    expect(document.activeElement).toBe(focusedResult);
    expect(container.textContent).toContain("Analiz geçmişi");
    expect(container.textContent).toContain("Güncel kapsam durumu");
    expect(container.textContent).toContain("2/3 uygun kaynağın son 8 çalışmada en az bir kanıt paketi var.");
    expect(container.textContent).toContain("Toplam kanıt kapsaması67%");
    expect(container.textContent).toContain("Son çalışma tazeliği33%");
    const historyCoverage = container.querySelector<HTMLProgressElement>('progress[aria-label="Son sekiz çalışmada kanıtı bulunan kaynak oranı"]');
    const latestCoverage = container.querySelector<HTMLProgressElement>('progress[aria-label="Son çalışmada kanıtı bulunan kaynak oranı"]');
    expect([historyCoverage?.value, historyCoverage?.max]).toEqual([2, 3]);
    expect([latestCoverage?.value, latestCoverage?.max]).toEqual([1, 3]);
    expect(container.textContent).toContain("Son 8 çalışmada yok");
    expect(container.textContent).toContain("Yalnız önceki çalışmalarda1Eski tarama");
    expect(container.textContent).toContain("Önceki çalışma kanıtları");
    expect(container.textContent).toContain("Son başarılı kanıt: 24 Eki 2026 10:00");
    expect(container.querySelector<HTMLButtonElement>(".analysis-older-refresh > .secondary-action")?.textContent).toContain("1 eski kanıtı yenile");
    expect(container.textContent).toContain("Son 8 çalışmada yok1Yeni yorumlar");
    expect(container.textContent).toContain("Önceki çalışma ile aynı kaynak kapsamı.");
    expect(container.textContent).toContain("İlk kayıtlı proje analizi.");
    expect(container.textContent).toContain("job_project_old");
    const historyRows = container.querySelectorAll(".analysis-history > ol > li");
    expect(historyRows[0]?.querySelector(".analysis-history-evidence-summary")?.textContent).toContain("1 yeni içgörü");
    expect(historyRows[1]?.querySelector(".analysis-history-evidence-summary")?.textContent).toContain("2 ilk kanıt");
    expect(container.querySelector(".analysis-history-filter")?.textContent).toContain("Değişiklik olanlar 1");
    await act(async () => {
      container.querySelectorAll<HTMLButtonElement>(".analysis-history-filter button")[1]?.click();
      await Promise.resolve();
    });
    expect(container.querySelectorAll(".analysis-history > ol > li")).toHaveLength(1);
    expect(container.querySelector(".analysis-history > ol > li")?.textContent).toContain("job_project_latest");
    await act(async () => {
      container.querySelectorAll<HTMLButtonElement>(".analysis-history-filter button")[0]?.click();
      await Promise.resolve();
    });
    expect(container.querySelectorAll(".analysis-history > ol > li")).toHaveLength(2);
    expect(container.querySelector(".analysis-run-context time")?.getAttribute("datetime")).toBe("2026-10-25T08:30:00Z");
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/workspace_1/projects/project_1/analysis/agentic/jobs/latest", { signal: expect.any(AbortSignal) });
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/workspace_1/projects/project_1/analysis/agentic/jobs/history", { signal: expect.any(AbortSignal) });

    const previousEvidenceButton = container.querySelector<HTMLButtonElement>('[aria-label="Satışlar için önceki kanıt çalışmasını aç: 24 Eki 2026 10:00"]');
    expect(previousEvidenceButton?.querySelector("time")?.getAttribute("datetime")).toBe("2026-10-24T07:00:00Z");
    const evidenceHistoryButton = container.querySelector<HTMLButtonElement>('[aria-label="Satışlar kanıt çalışmasını aç: 24 Eki 2026 10:00, İlk kanıt paketi"]');
    expect(evidenceHistoryButton?.querySelector("time")?.getAttribute("datetime")).toBe("2026-10-24T07:00:00Z");
    const olderEvidenceButton = container.querySelector<HTMLButtonElement>('[aria-label="Satışlar için daha eski kanıtı aç: 24 Eki 2026 10:00, İlk kanıt paketi"]');
    await act(async () => {
      olderEvidenceButton?.click();
      await Promise.resolve();
    });
    expect(container.textContent).toContain("2 kaynaklık geçmiş çalışma açıldı.");
    expect(container.textContent).toContain("Proje iş kaydı: job_project_old");
    expect(container.querySelector(".analysis-history > ol > li.is-active code")?.textContent).toBe("job_project_old");
    expect(container.querySelector('[data-analysis-source-id="dataset_sales"] .analysis-evidence-position')?.textContent).toBe("Görünür geçmiş: 2/2 kanıt paketi · 1 dikkat gerektiren · en yeniden eskiye");
    expect(container.querySelector('[data-analysis-source-id="dataset_sales"] .analysis-evidence-history-list')?.textContent).toContain("25 Eki 2026 11:30Yeni içgörü");
    expect(container.querySelector('[data-analysis-source-id="dataset_sales"] .analysis-evidence-history-list')?.textContent).toContain("24 Eki 2026 10:00İlk kanıt paketiŞu an açık");
    const openedEvidenceRows = container.querySelectorAll('[data-analysis-source-id="dataset_sales"] .analysis-evidence-history-list > li');
    expect(openedEvidenceRows[0]?.hasAttribute("aria-current")).toBe(false);
    expect(openedEvidenceRows[1]?.getAttribute("aria-current")).toBe("true");
    expect(container.querySelector<HTMLButtonElement>('[aria-label="Satışlar için daha yeni kanıtı aç: 25 Eki 2026 11:30, Yeni içgörü"]')?.textContent).toBe("Daha yeni kanıt25 Eki 2026 11:30Yeni içgörü");
    expect(container.querySelector('[aria-label="Satışlar için daha eski kanıtı aç: 24 Eki 2026 10:00, İlk kanıt paketi"]')).toBeNull();
    expect(document.activeElement).toBe(container.querySelector('[data-analysis-source-id="dataset_sales"]'));
    const openedHistory = container.querySelector<HTMLDetailsElement>('[data-analysis-source-id="dataset_sales"] .analysis-evidence-history');
    const historicalAttentionEvidence = openedHistory?.querySelector<HTMLButtonElement>('[aria-label="Satışlar kanıt çalışmasını aç: 25 Eki 2026 11:30, Yeni içgörü"]');
    await act(async () => {
      openedHistory?.querySelector("summary")?.click();
      await new Promise((resolve) => setTimeout(resolve, 0));
      openedHistory?.querySelector("summary")?.click();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(openedHistory?.open).toBe(true);
    expect(document.activeElement).toBe(historicalAttentionEvidence);
    const comparisonReturnButton = container.querySelector<HTMLButtonElement>('[aria-label="Satışlar karşılaştırmasına dön: 25 Eki 2026 11:30"]');
    expect(comparisonReturnButton?.textContent).toContain("Karşılaştırmaya dönSatışlar · 25 Eki 2026 11:30");
    expect(container.querySelector(".analysis-comparison-origin")).toBeNull();
    await act(async () => {
      comparisonReturnButton?.click();
      await new Promise<void>((resolve) => window.requestAnimationFrame(() => resolve()));
    });
    expect(container.textContent).toContain("1 kaynaklık geçmiş çalışma açıldı.");
    expect(container.textContent).toContain("Proje iş kaydı: job_project_latest");
    expect(container.querySelector(".analysis-history > ol > li.is-active code")?.textContent).toBe("job_project_latest");
    expect(document.activeElement).toBe(container.querySelector('[data-analysis-source-id="dataset_sales"]'));
    expect(container.querySelector(".analysis-comparison-return")).toBeNull();

    await act(async () => {
      container.querySelector<HTMLButtonElement>(".analysis-coverage-actions button")?.click();
      await Promise.resolve();
    });
    const analysisCall = fetcher.mock.calls.find(([input, init]) => String(input).endsWith("/analysis/agentic/jobs") && init?.method === "POST");
    expect(JSON.parse(String(analysisCall?.[1]?.body))).toEqual({ dataset_ids: ["dataset_comments"] });

    await act(async () => {
      [...container.querySelectorAll<HTMLButtonElement>(".analysis-history button")].find((button) => button.textContent === "Çalışmayı aç")?.click();
      await Promise.resolve();
    });
    expect(container.textContent).toContain("2 kaynaklık geçmiş çalışma açıldı.");
    expect(container.textContent).toContain("Proje iş kaydı: job_project_old");
    expect(container.querySelector(".analysis-comparison-return")).toBeNull();

    await act(async () => root.unmount());
    container.remove();
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("keeps the last cleaning history visible when its targeted refresh fails", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    let cleaningSummaryRequests = 0;
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/datasets")) return new Response(JSON.stringify({ items: [{ id: "dataset_sales", name: "Satışlar", raw_version_id: "version_sales", import_state: "COMPLETED" }] }), { status: 200 });
      if (url.endsWith("/source-inventory")) return new Response(JSON.stringify({ items: [{ id: "dataset_sales", name: "Satışlar", source_type: "TABLE", source_kind: "TABLE", readiness: "READY", readiness_reason: "Hazır", analysis_participation: "ELIGIBLE", participation_reason: "Hazır", next_action: "Analiz et", summary: { item_count: 2, field_count: 2, quality_issue_count: 0 } }] }), { status: 200 });
      if (url.endsWith("/insights")) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      if (url.endsWith("/dataset_sales/preview")) return new Response(JSON.stringify({ dataset_id: "dataset_sales", columns: ["day", "sales"], rows: [{ day: "1", sales: "120" }], row_count: 1 }), { status: 200 });
      if (url.endsWith("/version_sales/quality")) return new Response(JSON.stringify({ profile: { row_count: 1, columns: [{ name: "day" }, { name: "sales" }] }, quality_issues: [] }), { status: 200 });
      if (url.endsWith("/source-groups/TABLE/structured-output")) return new Response(JSON.stringify({ source_type: "TABLE", source_count: 1, structured_source_count: 1, columns: ["day", "sales"], rows: [{ day: "1", sales: "120" }], row_count: 1, excluded: [] }), { status: 200 });
      if (url.endsWith("/dataset_sales/cleaning-summary")) {
        cleaningSummaryRequests += 1;
        if (cleaningSummaryRequests === 2) return new Response(JSON.stringify({ detail: "temporary" }), { status: 503 });
        const change = cleaningSummaryRequests === 1
          ? { type: "duplicate_removed", count: 2, reason_code: "DUPLICATE_RECORD" }
          : { type: "date_normalized", count: 3, reason_code: "DATE_FORMAT" };
        return new Response(JSON.stringify({ state: "COMPLETED", raw_version_id: "version_sales", raw_row_count: 10, clean_version_id: "version_clean", clean_row_count: 8, changes: [change], plan_steps: [] }), { status: 200 });
      }
      return new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 });
    });
    vi.stubGlobal("fetch", fetcher);
    const container = document.createElement("div");
    const root = createRoot(container);

    await act(async () => {
      root.render(<DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId="project_1" datasetId="dataset_sales" datasetVersionId="version_sales" />);
    });
    await flushEffects();
    await flushEffects();

    const changesTab = Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find((button) => button.textContent === "Değişiklikler");
    await act(async () => changesTab?.click());
    expect(container.textContent).toContain("Tekrarlanan kayıtlar çıkarıldı");

    await act(async () => container.querySelector<HTMLButtonElement>('[aria-label="Temizleme özetini yenile"]')?.click());
    await flushEffects();

    expect(cleaningSummaryRequests).toBe(2);
    expect(container.textContent).toContain("Temizleme özeti yenilenemedi");
    expect(container.textContent).toContain("Tekrarlanan kayıtlar çıkarıldı");
    expect(container.textContent).not.toContain("Temizleme tamamlandığında");

    await act(async () => container.querySelector<HTMLButtonElement>('[aria-label="Temizleme özetini yenile"]')?.click());
    await flushEffects();

    expect(cleaningSummaryRequests).toBe(3);
    expect(container.textContent).toContain("Tarih yazımları eşitlendi");
    expect(container.textContent).not.toContain("Temizleme özeti yenilenemedi");

    await act(async () => root.unmount());
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("preserves preview rows through a failed refresh and distinguishes a real empty result", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    let previewRequests = 0;
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/datasets")) return new Response(JSON.stringify({ items: [{ id: "dataset_sales", name: "Satışlar", raw_version_id: "version_sales", import_state: "COMPLETED" }] }), { status: 200 });
      if (url.endsWith("/source-inventory")) return new Response(JSON.stringify({ items: [{ id: "dataset_sales", name: "Satışlar", source_type: "TABLE", source_kind: "TABLE", readiness: "READY", readiness_reason: "Hazır", analysis_participation: "ELIGIBLE", participation_reason: "Hazır", next_action: "Analiz et", summary: { item_count: 1, field_count: 2, quality_issue_count: 0 } }] }), { status: 200 });
      if (url.endsWith("/insights")) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      if (url.endsWith("/version_sales/quality")) return new Response(JSON.stringify({ profile: { row_count: 1, columns: [{ name: "day" }, { name: "sales" }] }, quality_issues: [] }), { status: 200 });
      if (url.endsWith("/source-groups/TABLE/structured-output")) return new Response(JSON.stringify({ source_type: "TABLE", source_count: 1, structured_source_count: 1, columns: ["day", "sales"], rows: [{ day: "1", sales: "120" }], row_count: 1, excluded: [] }), { status: 200 });
      if (url.endsWith("/dataset_sales/cleaning-summary")) return new Response(JSON.stringify({ state: "PENDING", raw_version_id: "version_sales", raw_row_count: 1, clean_row_count: null, changes: [], plan_steps: [] }), { status: 200 });
      if (url.endsWith("/dataset_sales/preview")) {
        previewRequests += 1;
        if (previewRequests === 2) return new Response(JSON.stringify({ detail: "temporary" }), { status: 503 });
        const body = previewRequests === 1
          ? { dataset_id: "dataset_sales", columns: ["day", "sales"], rows: [{ day: "1", sales: "120" }], row_count: 1 }
          : { dataset_id: "dataset_sales", columns: ["day", "sales"], rows: [], row_count: 0 };
        return new Response(JSON.stringify(body), { status: 200 });
      }
      return new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 });
    });
    vi.stubGlobal("fetch", fetcher);
    const container = document.createElement("div");
    const root = createRoot(container);

    await act(async () => {
      root.render(<DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId="project_1" datasetId="dataset_sales" datasetVersionId="version_sales" />);
    });
    await flushEffects();
    await flushEffects();

    expect(container.textContent).toContain("120");
    await act(async () => container.querySelector<HTMLButtonElement>('[aria-label="Veri önizlemesini yenile"]')?.click());
    await flushEffects();

    expect(previewRequests).toBe(2);
    expect(container.textContent).toContain("Önizleme yenilenemedi");
    expect(container.textContent).toContain("120");
    expect(container.textContent).not.toContain("Görüntülenecek satır yok");

    await act(async () => container.querySelector<HTMLButtonElement>('[aria-label="Veri önizlemesini yenile"]')?.click());
    await flushEffects();

    expect(previewRequests).toBe(3);
    expect(container.textContent).toContain("Görüntülenecek satır yok");
    expect(container.textContent).toContain("Önizleme başarıyla yüklendi");
    expect(container.textContent).not.toContain("Önizleme yenilenemedi");

    await act(async () => root.unmount());
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("keeps successful project data visible and retries only failed source sections", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    let inventoryRequests = 0;
    let insightRequests = 0;
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/datasets")) return new Response(JSON.stringify({ items: [{ id: "dataset_sales", name: "Satışlar", raw_version_id: "version_sales", import_state: "COMPLETED" }] }), { status: 200 });
      if (url.endsWith("/source-inventory")) {
        inventoryRequests += 1;
        if (inventoryRequests === 1) return new Response(JSON.stringify({ detail: "temporary inventory failure" }), { status: 503 });
        return new Response(JSON.stringify({ items: [{ id: "dataset_sales", name: "Satışlar", source_type: "TABLE", source_kind: "TABLE", readiness: "READY", readiness_reason: "Hazır", analysis_participation: "ELIGIBLE", participation_reason: "Hazır", next_action: "Analiz et", summary: { item_count: 1, field_count: 2, quality_issue_count: 0 } }] }), { status: 200 });
      }
      if (url.endsWith("/insights")) {
        insightRequests += 1;
        if (insightRequests === 1) return new Response(JSON.stringify({ detail: "temporary insight failure" }), { status: 503 });
        return new Response(JSON.stringify({ items: [] }), { status: 200 });
      }
      if (url.endsWith("/dataset_sales/preview")) return new Response(JSON.stringify({ dataset_id: "dataset_sales", columns: ["day", "sales"], rows: [{ day: "1", sales: "120" }], row_count: 1 }), { status: 200 });
      if (url.endsWith("/dataset_sales/cleaning-summary")) return new Response(JSON.stringify({ state: "PENDING", raw_version_id: "version_sales", raw_row_count: 1, clean_row_count: null, changes: [], plan_steps: [] }), { status: 200 });
      if (url.endsWith("/version_sales/quality")) return new Response(JSON.stringify({ profile: { row_count: 1, columns: [{ name: "day" }, { name: "sales" }] }, quality_issues: [] }), { status: 200 });
      if (url.endsWith("/source-groups/TABLE/structured-output")) return new Response(JSON.stringify({ source_type: "TABLE", source_count: 1, structured_source_count: 1, columns: ["day", "sales"], rows: [{ day: "1", sales: "120" }], row_count: 1, excluded: [] }), { status: 200 });
      return new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 });
    });
    vi.stubGlobal("fetch", fetcher);
    const container = document.createElement("div");
    const root = createRoot(container);

    await act(async () => {
      root.render(<DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId="project_1" datasetId="dataset_sales" datasetVersionId="version_sales" />);
    });
    await flushEffects();
    await flushEffects();

    expect(container.textContent).toContain("Satışlar");
    expect(container.textContent).toContain("Bazı proje bilgileri yenilenemedi");
    expect(container.textContent).toContain("kaynak envanteri, analiz durumu");
    expect(container.textContent).toContain("Analiz durumu bekleniyor");

    fetcher.mockClear();
    await act(async () => container.querySelector<HTMLButtonElement>(".data-hub-load-warning button")?.click());
    await flushEffects();
    await flushEffects();

    const retryUrls = fetcher.mock.calls.map(([input]) => String(input));
    expect(retryUrls.filter((url) => url.endsWith("/source-inventory"))).toHaveLength(1);
    expect(retryUrls.filter((url) => url.endsWith("/insights"))).toHaveLength(1);
    expect(retryUrls.some((url) => /\/projects\/project_1\/datasets$/.test(url))).toBe(false);
    expect(container.textContent).not.toContain("Bazı proje bilgileri yenilenemedi");
    expect(container.textContent).toContain("Bu projedeki kaynaklar");

    await act(async () => root.unmount());
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("submits only the sources the user keeps in the analysis scope", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const fetcher = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/datasets")) return new Response(JSON.stringify({ items: [
        { id: "dataset_sales", name: "Satışlar", raw_version_id: "version_sales", import_state: "COMPLETED" },
        { id: "dataset_reviews", name: "Yorumlar", raw_version_id: "version_reviews", import_state: "COMPLETED" },
      ] }), { status: 200 });
      if (url.endsWith("/source-inventory")) return new Response(JSON.stringify({ items: [
        { id: "dataset_sales", name: "Satışlar", source_type: "TABLE", source_kind: "TABLE", readiness: "READY", readiness_reason: "Hazır", analysis_participation: "ELIGIBLE", participation_reason: "Hazır", next_action: "Analiz et", summary: { item_count: 2, field_count: 2, quality_issue_count: 0 } },
        { id: "dataset_reviews", name: "Yorumlar", source_type: "TABLE", source_kind: "TABLE", readiness: "READY", readiness_reason: "Hazır", analysis_participation: "ELIGIBLE", participation_reason: "Hazır", next_action: "Analiz et", summary: { item_count: 3, field_count: 2, quality_issue_count: 0 } },
      ] }), { status: 200 });
      if (url.endsWith("/insights")) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      if (url.endsWith("/dataset_sales/preview")) return new Response(JSON.stringify({ dataset_id: "dataset_sales", columns: ["day", "sales"], rows: [{ day: "1", sales: "120" }], row_count: 1 }), { status: 200 });
      if (url.endsWith("/dataset_sales/cleaning-summary")) return new Response(JSON.stringify({ state: "PENDING", raw_version_id: "version_sales", raw_row_count: 1, clean_row_count: null, changes: [], plan_steps: [] }), { status: 200 });
      if (url.endsWith("/version_sales/quality")) return new Response(JSON.stringify({ profile: { row_count: 1, columns: [{ name: "day" }, { name: "sales" }] }, quality_issues: [] }), { status: 200 });
      if (url.endsWith("/source-groups/TABLE/structured-output")) return new Response(JSON.stringify({ source_type: "TABLE", source_count: 2, structured_source_count: 2, columns: ["day", "sales"], rows: [{ day: "1", sales: "120" }], row_count: 1, excluded: [] }), { status: 200 });
      if (url.endsWith("/analysis/agentic/jobs") && init?.method === "POST") return new Promise<Response>(() => undefined);
      return new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 });
    });
    vi.stubGlobal("fetch", fetcher);
    const container = document.createElement("div");
    const root = createRoot(container);

    await act(async () => {
      root.render(<DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId="project_1" datasetId="dataset_sales" datasetVersionId="version_sales" />);
    });
    await flushEffects();
    await flushEffects();

    const reviewSource = container.querySelector<HTMLInputElement>('input[name="analysis-source"][value="dataset_reviews"]');
    expect(reviewSource?.checked).toBe(true);
    await act(async () => reviewSource?.click());
    expect(container.querySelector(".analysis-workspace-actions .ui-button")?.textContent).toContain("1 kaynağı analiz et");

    await act(async () => {
      container.querySelector<HTMLButtonElement>(".analysis-workspace-actions .ui-button")?.click();
      await Promise.resolve();
    });

    const analysisCall = fetcher.mock.calls.find(([input]) => String(input).endsWith("/analysis/agentic/jobs"));
    expect(analysisCall?.[1]).toMatchObject({ method: "POST" });
    expect(JSON.parse(String(analysisCall?.[1]?.body))).toEqual({ dataset_ids: ["dataset_sales"] });

    await act(async () => root.unmount());
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("aborts project-wide analysis polling when its project scope changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const analysisSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const startMatch = url.match(/\/projects\/(project_[12])\/analysis\/agentic\/jobs$/);
      if (startMatch && init?.method === "POST") {
        const suffix = startMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_project_${suffix}`, state: "QUEUED", current_step: "project-analysis-planning", dataset_version_ids: [`dataset_${suffix}`] }), { status: 202 }));
      }
      const pollMatch = url.match(/\/projects\/(project_[12])\/analysis\/agentic\/jobs\/job_project_[12]$/);
      if (pollMatch) {
        const projectId = pollMatch[1];
        const signal = init?.signal;
        if (signal) analysisSignals.set(projectId, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      const projectMatch = url.match(/\/projects\/(project_[12])\/datasets$/);
      if (projectMatch) {
        const suffix = projectMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, raw_version_id: `version_${suffix}`, import_state: "COMPLETED" }] }), { status: 200 }));
      }
      const inventoryMatch = url.match(/\/projects\/(project_[12])\/source-inventory$/);
      if (inventoryMatch) {
        const suffix = inventoryMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ items: [{ id: `dataset_${suffix}`, name: `Kaynak ${suffix}`, source_type: "TABLE", source_kind: "TABLE", readiness: "READY", readiness_reason: "Hazır", analysis_participation: "ELIGIBLE", participation_reason: "Hazır", next_action: "Analiz et", summary: { item_count: 1, field_count: 1, quality_issue_count: 0 } }] }), { status: 200 }));
      }
      if (url.endsWith("/insights") || url.endsWith("/analysis/agentic/jobs/history")) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (url.endsWith("/analysis/agentic/jobs/latest")) return Promise.resolve(new Response(JSON.stringify({ item: null }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/preview$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ dataset_id: url.includes("dataset_1") ? "dataset_1" : "dataset_2", columns: ["value"], rows: [{ value: "1" }], row_count: 1 }), { status: 200 }));
      if (/\/datasets\/dataset_[12]\/cleaning-summary$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ state: "PENDING", raw_row_count: 1, changes: [], plan_steps: [] }), { status: 200 }));
      if (/\/versions\/version_[12]\/quality$/.test(url)) return Promise.resolve(new Response(JSON.stringify({ profile: { row_count: 1, columns: [{ name: "value" }] }, quality_issues: [] }), { status: 200 }));
      if (url.endsWith("/source-groups/TABLE/structured-output")) return Promise.resolve(new Response(JSON.stringify({ source_type: "TABLE", source_count: 1, structured_source_count: 1, columns: ["value"], rows: [{ value: "1" }], row_count: 1, excluded: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    const renderHub = (projectId: string) => <DataHub onOpenReview={() => undefined} workspaceId="workspace_1" projectId={projectId} />;
    const analysisPollDelayForTest = 900;
    const flushMicrotasks = async () => {
      await act(async () => {
        for (let step = 0; step < 8; step += 1) await Promise.resolve();
      });
    };
    const startAnalysis = async () => {
      await act(async () => {
        container.querySelector<HTMLButtonElement>(".analysis-workspace-actions .ui-button")?.click();
      });
      await flushMicrotasks();
      await act(async () => { await vi.advanceTimersByTimeAsync(analysisPollDelayForTest); });
    };

    await act(async () => root.render(renderHub("project_1")));
    await flushEffects();
    await flushEffects();
    vi.useFakeTimers();

    await startAnalysis();
    expect(analysisSignals.get("project_1")?.aborted).toBe(false);

    await act(async () => root.render(renderHub("project_2")));
    await flushMicrotasks();
    expect(analysisSignals.get("project_1")?.aborted).toBe(true);
    expect(container.textContent).not.toContain("Kaynaklar analiz edilemedi");
    expect(container.textContent).not.toContain("Proje analizi arka planda başlatıldı");

    await startAnalysis();
    expect(analysisSignals.get("project_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(analysisSignals.get("project_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });
});
