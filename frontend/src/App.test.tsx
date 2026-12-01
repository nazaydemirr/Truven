// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { renderToString } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { stageLabel } from "./features/jobs/jobPresentation";
import { THEME_STORAGE_KEY } from "./theme";

async function flushEffects() {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

describe("Truven workspace", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
    window.localStorage.clear();
    document.body.style.overflow = "";
    vi.unstubAllGlobals();
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("explains the company-to-project workflow and navigation tools in Turkish", () => {
    const html = renderToString(<App />);

    expect(html).toContain("Şirket seçin, proje oluşturun, veriyi analiz edin.");
    expect(html).toContain("Yeni proje oluştur");
    expect(html).toContain("Projeler");
    expect(html).toContain("Veri ve analiz");
    expect(html).toContain("Veri ekleyin, kaliteyi inceleyin ve veri eşleştirmelerini yönetin.");
    expect(html).toContain("Başlamak için şirketinizi ekleyin");
  });

  it("uses task-oriented navigation instead of technical queue and global AI labels", () => {
    const html = renderToString(<App />);

    expect(html).toContain("Veri ve analiz");
    expect(html).toContain("Karar bekleyenler");
    expect(html).not.toContain(">Kanıta sor<");
    expect(html).not.toContain("İnceleme kuyruğu");
  });

  it("requires a selected company before a project can be created", () => {
    const html = renderToString(<App />);

    expect(html).toContain("Önce şirket seçin");
    expect(html).toContain("Yeni proje oluştur</button>");
    expect(html).toContain('disabled=""');
  });

  it("renders mobile navigation for every project-scoped destination", () => {
    const html = renderToString(<App />);

    expect(html).toContain('aria-label="Mobil navigasyon"');
    expect(html).toContain("Veri ve analiz");
    expect(html).toContain("İçgörüler");
    expect(html).toContain("Raporlar");
    expect(html).toContain("Karar bekleyenler");
  });

  it("keeps company selection and creation reachable from the mobile header", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    vi.stubGlobal("matchMedia", vi.fn((query: string) => ({
      matches: query === "(max-width: 767px)",
      media: query,
      onchange: null,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })));
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith("/companies")) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      return new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 });
    }));
    const host = document.createElement("div");
    document.body.appendChild(host);
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    await flushEffects();

    const mobileTrigger = host.querySelector<HTMLButtonElement>(".mobile-company-trigger");
    expect(mobileTrigger?.getAttribute("aria-label")).toBe("Şirket seç veya ekle");
    expect(mobileTrigger?.getAttribute("aria-expanded")).toBe("false");

    await act(async () => mobileTrigger?.click());
    expect(mobileTrigger?.getAttribute("aria-expanded")).toBe("true");
    expect(host.querySelector(".company-panel-mobile")).not.toBeNull();
    expect(host.querySelector("#company-name-mobile")).not.toBeNull();
    expect(host.querySelector("#company-name-sidebar")).not.toBeNull();
    expect(document.activeElement).toBe(host.querySelector("#company-name-mobile"));
    expect(mobileTrigger?.getAttribute("aria-controls")).toBe("company-panel-mobile");

    await act(async () => document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })));
    expect(host.querySelector(".company-panel-mobile")).toBeNull();
    expect(document.activeElement).toBe(mobileTrigger);

    await act(async () => mobileTrigger?.click());

    await act(async () => host.querySelector<HTMLButtonElement>(".project-selector-trigger")?.click());
    expect(host.querySelector(".company-panel-mobile")).toBeNull();
    expect(host.querySelector(".project-selector-menu")).not.toBeNull();

    await act(async () => host.querySelector<HTMLButtonElement>(".project-selector-create")?.click());
    expect(host.querySelector(".project-selector-menu")).toBeNull();
    expect(host.querySelector(".company-panel-mobile")).not.toBeNull();
    expect(document.activeElement).toBe(host.querySelector("#company-name-mobile"));

    await act(async () => document.body.dispatchEvent(new Event("pointerdown", { bubbles: true })));
    expect(host.querySelector(".company-panel-mobile")).toBeNull();
    expect(mobileTrigger?.getAttribute("aria-expanded")).toBe("false");

    await act(async () => root.unmount());
    host.remove();
  });

  it("returns desktop company panel focus to its own trigger", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    vi.stubGlobal("matchMedia", vi.fn((query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })));
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith("/companies")) return new Response(JSON.stringify({ items: [{ id: "cmp_1", name: "Masaüstü şirketi", project_count: 0 }] }), { status: 200 });
      return new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 });
    }));
    const host = document.createElement("div");
    document.body.appendChild(host);
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    await flushEffects();
    const trigger = host.querySelector<HTMLButtonElement>(".workspace-switch");
    await act(async () => trigger?.click());

    const firstCompany = host.querySelector<HTMLButtonElement>("#company-panel-sidebar .company-option > button:first-child");
    expect(document.activeElement).toBe(firstCompany);
    expect(trigger?.getAttribute("aria-controls")).toBe("company-panel-sidebar");
    expect(host.querySelector("#company-panel-sidebar")?.getAttribute("role")).toBe("dialog");

    await act(async () => document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })));
    expect(host.querySelector("#company-panel-sidebar")).toBeNull();
    expect(trigger?.getAttribute("aria-expanded")).toBe("false");
    expect(document.activeElement).toBe(trigger);

    await act(async () => trigger?.click());
    await act(async () => document.body.dispatchEvent(new Event("pointerdown", { bubbles: true })));
    expect(host.querySelector("#company-panel-sidebar")).toBeNull();

    await act(async () => root.unmount());
    host.remove();
  });

  it("aborts the previous project request when the selected company changes", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const projectSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path.endsWith("/companies")) return Promise.resolve(new Response(JSON.stringify({ items: [
        { id: "cmp_1", name: "Birinci şirket", project_count: 1 },
        { id: "cmp_2", name: "İkinci şirket", project_count: 1 },
      ] }), { status: 200 }));
      const companyMatch = path.match(/\/companies\/(cmp_[12])\/projects$/);
      if (companyMatch) {
        const companyId = companyMatch[1];
        const signal = init?.signal;
        if (signal) projectSignals.set(companyId, signal);
        if (companyId === "cmp_2") return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 }));
    }));
    const host = document.createElement("div");
    document.body.appendChild(host);
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    await flushEffects();
    const companyTrigger = host.querySelector<HTMLButtonElement>(".workspace-switch");
    await act(async () => companyTrigger?.click());
    let companyButtons = Array.from(host.querySelectorAll<HTMLButtonElement>(".company-option > button:first-child"));
    await act(async () => companyButtons[0]?.click());
    await flushEffects();
    expect(projectSignals.get("cmp_1")?.aborted).toBe(false);

    await act(async () => companyTrigger?.click());
    companyButtons = Array.from(host.querySelectorAll<HTMLButtonElement>(".company-option > button:first-child"));
    await act(async () => companyButtons[1]?.click());
    await flushEffects();

    expect(projectSignals.get("cmp_1")?.aborted).toBe(true);
    expect(projectSignals.get("cmp_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(projectSignals.get("cmp_2")?.aborted).toBe(true);
    host.remove();
  });

  it("aborts the previous jobs request when the selected project changes", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    window.localStorage.setItem("truven.selected-project", JSON.stringify({ companyId: "cmp_1", projectId: "prj_1" }));
    const jobSignals = new Map<string, AbortSignal>();
    const project = (id: string, name: string) => ({
      id, name, objective: null, status: "ACTIVE", created_at: "2026-10-27T00:00:00Z",
      dataset_count: 0, insight_count: 0, report_count: 0, review_count: 0, workspace_status: "VERI_BEKLIYOR",
    });
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path.endsWith("/companies")) return Promise.resolve(new Response(JSON.stringify({ items: [{ id: "cmp_1", name: "İş şirketi", project_count: 2 }] }), { status: 200 }));
      if (path.endsWith("/companies/cmp_1/projects")) return Promise.resolve(new Response(JSON.stringify({ items: [project("prj_1", "Eski proje"), project("prj_2", "Yeni proje")] }), { status: 200 }));
      const jobsMatch = path.match(/\/projects\/(prj_[12])\/jobs$/);
      if (jobsMatch) {
        const projectId = jobsMatch[1];
        const signal = init?.signal;
        if (signal) jobSignals.set(projectId, signal);
        if (projectId === "prj_2") return Promise.resolve(new Response(JSON.stringify({ items: [], queue: {} }), { status: 200 }));
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      if (/\/projects\/prj_[12]\/(insights|reviews)$/.test(path)) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 }));
    }));
    const host = document.createElement("div");
    document.body.appendChild(host);
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    await flushEffects();
    await flushEffects();
    await flushEffects();
    expect(jobSignals.get("prj_1")?.aborted).toBe(false);

    await act(async () => host.querySelector<HTMLButtonElement>(".project-selector-trigger")?.click());
    const projectButtons = Array.from(host.querySelectorAll<HTMLButtonElement>(".project-selector-list button"));
    await act(async () => projectButtons[1]?.click());
    await flushEffects();

    expect(jobSignals.get("prj_1")?.aborted).toBe(true);
    expect(jobSignals.get("prj_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(jobSignals.get("prj_2")?.aborted).toBe(true);
    host.remove();
  });

  it("aborts the previous insight request when the selected project changes", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    window.localStorage.setItem("truven.selected-project", JSON.stringify({ companyId: "cmp_1", projectId: "prj_1" }));
    const insightSignals = new Map<string, AbortSignal>();
    const project = (id: string, name: string) => ({
      id, name, objective: null, status: "ACTIVE", created_at: "2026-10-27T00:00:00Z",
      dataset_count: 0, insight_count: 0, report_count: 0, review_count: 0, workspace_status: "VERI_BEKLIYOR",
    });
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path.endsWith("/companies")) return Promise.resolve(new Response(JSON.stringify({ items: [{ id: "cmp_1", name: "İçgörü şirketi", project_count: 2 }] }), { status: 200 }));
      if (path.endsWith("/companies/cmp_1/projects")) return Promise.resolve(new Response(JSON.stringify({ items: [project("prj_1", "Eski proje"), project("prj_2", "Yeni proje")] }), { status: 200 }));
      const insightsMatch = path.match(/\/projects\/(prj_[12])\/insights$/);
      if (insightsMatch) {
        const projectId = insightsMatch[1];
        const signal = init?.signal;
        if (signal) insightSignals.set(projectId, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      if (/\/projects\/prj_[12]\/reviews$/.test(path)) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (/\/projects\/prj_[12]\/jobs$/.test(path)) return Promise.resolve(new Response(JSON.stringify({ items: [], queue: {} }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 }));
    }));
    const host = document.createElement("div");
    document.body.appendChild(host);
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    await flushEffects();
    await flushEffects();
    await flushEffects();
    expect(insightSignals.get("prj_1")?.aborted).toBe(false);

    await act(async () => host.querySelector<HTMLButtonElement>(".project-selector-trigger")?.click());
    const projectButtons = Array.from(host.querySelectorAll<HTMLButtonElement>(".project-selector-list button"));
    await act(async () => projectButtons[1]?.click());
    await flushEffects();

    expect(insightSignals.get("prj_1")?.aborted).toBe(true);
    expect(insightSignals.get("prj_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(insightSignals.get("prj_2")?.aborted).toBe(true);
    host.remove();
  });

  it("aborts the previous review request when the selected project changes", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    window.localStorage.setItem("truven.selected-project", JSON.stringify({ companyId: "cmp_1", projectId: "prj_1" }));
    const reviewSignals = new Map<string, AbortSignal>();
    const project = (id: string, name: string) => ({
      id, name, objective: null, status: "ACTIVE", created_at: "2026-10-27T00:00:00Z",
      dataset_count: 0, insight_count: 0, report_count: 0, review_count: 0, workspace_status: "VERI_BEKLIYOR",
    });
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path.endsWith("/companies")) return Promise.resolve(new Response(JSON.stringify({ items: [{ id: "cmp_1", name: "İnceleme şirketi", project_count: 2 }] }), { status: 200 }));
      if (path.endsWith("/companies/cmp_1/projects")) return Promise.resolve(new Response(JSON.stringify({ items: [project("prj_1", "Eski proje"), project("prj_2", "Yeni proje")] }), { status: 200 }));
      const reviewsMatch = path.match(/\/projects\/(prj_[12])\/reviews$/);
      if (reviewsMatch) {
        const projectId = reviewsMatch[1];
        const signal = init?.signal;
        if (signal) reviewSignals.set(projectId, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      if (/\/projects\/prj_[12]\/insights$/.test(path)) return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
      if (/\/projects\/prj_[12]\/jobs$/.test(path)) return Promise.resolve(new Response(JSON.stringify({ items: [], queue: {} }), { status: 200 }));
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 }));
    }));
    const host = document.createElement("div");
    document.body.appendChild(host);
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    await flushEffects();
    await flushEffects();
    await flushEffects();
    expect(reviewSignals.get("prj_1")?.aborted).toBe(false);

    await act(async () => host.querySelector<HTMLButtonElement>(".project-selector-trigger")?.click());
    const projectButtons = Array.from(host.querySelectorAll<HTMLButtonElement>(".project-selector-list button"));
    await act(async () => projectButtons[1]?.click());
    await flushEffects();

    expect(reviewSignals.get("prj_1")?.aborted).toBe(true);
    expect(reviewSignals.get("prj_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(reviewSignals.get("prj_2")?.aborted).toBe(true);
    host.remove();
  });

  it("keeps permanent deletion focus-contained and blocks dismissal while deleting", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const deletionResponse = deferred<Response>();
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path.endsWith("/companies") && !init?.method) return new Response(JSON.stringify({ items: [{ id: "cmp_1", name: "Silme Akışı", project_count: 2 }] }), { status: 200 });
      if (path.endsWith("/companies/cmp_1") && init?.method === "DELETE") return deletionResponse.promise;
      return new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 });
    }));
    const host = document.createElement("div");
    document.body.appendChild(host);
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    await flushEffects();
    await act(async () => host.querySelector<HTMLButtonElement>(".workspace-switch")?.click());
    const deleteTrigger = host.querySelector<HTMLButtonElement>('.company-delete-trigger[aria-label="Silme Akışı şirketini sil"]');
    await act(async () => deleteTrigger?.click());

    let dialog = host.querySelector<HTMLElement>(".deletion-dialog");
    let confirmation = host.querySelector<HTMLInputElement>("#delete-confirmation");
    const closeButton = host.querySelector<HTMLButtonElement>('[aria-label="Silme penceresini kapat"]');
    const cancelButton = Array.from(host.querySelectorAll<HTMLButtonElement>(".deletion-dialog button")).find((button) => button.textContent === "Vazgeç");
    expect(dialog?.getAttribute("aria-describedby")).toBe("deletion-description deletion-note");
    expect(document.activeElement).toBe(confirmation);
    expect(document.body.style.overflow).toBe("hidden");

    await act(async () => {
      cancelButton?.focus();
      document.dispatchEvent(new KeyboardEvent("keydown", { key: "Tab", bubbles: true }));
    });
    expect(document.activeElement).toBe(closeButton);
    await act(async () => {
      closeButton?.focus();
      document.dispatchEvent(new KeyboardEvent("keydown", { key: "Tab", shiftKey: true, bubbles: true }));
    });
    expect(document.activeElement).toBe(cancelButton);

    await act(async () => document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })));
    expect(host.querySelector(".deletion-dialog")).toBeNull();
    expect(document.body.style.overflow).toBe("");
    expect(document.activeElement).toBe(deleteTrigger);

    await act(async () => deleteTrigger?.click());
    await act(async () => host.querySelector<HTMLElement>(".deletion-dialog-backdrop")?.click());
    expect(host.querySelector(".deletion-dialog")).toBeNull();
    expect(document.activeElement).toBe(deleteTrigger);

    await act(async () => deleteTrigger?.click());
    confirmation = host.querySelector<HTMLInputElement>("#delete-confirmation");
    await act(async () => {
      if (!confirmation) return;
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(confirmation, "Silme Akışı");
      confirmation.dispatchEvent(new Event("input", { bubbles: true }));
    });
    const confirmButton = Array.from(host.querySelectorAll<HTMLButtonElement>(".deletion-dialog button")).find((button) => button.textContent === "Kalıcı olarak sil");
    expect(confirmButton?.disabled).toBe(false);
    await act(async () => confirmButton?.click());
    dialog = host.querySelector<HTMLElement>(".deletion-dialog");
    expect(dialog).not.toBeNull();
    expect(host.querySelector<HTMLButtonElement>('[aria-label="Silme penceresini kapat"]')?.disabled).toBe(true);

    await act(async () => {
      host.querySelector<HTMLElement>(".deletion-dialog-backdrop")?.click();
      document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    });
    expect(host.querySelector(".deletion-dialog")).not.toBeNull();
    expect(document.body.style.overflow).toBe("hidden");

    deletionResponse.resolve(new Response(JSON.stringify({ id: "cmp_1", name: "Silme Akışı", deleted_project_count: 2 }), { status: 200 }));
    await flushEffects();
    expect(host.querySelector(".deletion-dialog")).toBeNull();
    expect(document.body.style.overflow).toBe("");
    expect(document.activeElement).toBe(host.querySelector(".workspace-switch"));

    await act(async () => root.unmount());
    host.remove();
  });

  it("keeps permanent deletion actionable when active jobs block the request", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const activeJobError = 'Açık işi olan projeler: "Aylık satış analizi". Silmeden önce bu işleri iptal edin veya tamamlayın.';
    let deleteRequestCount = 0;
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path.endsWith("/companies") && !init?.method) return new Response(JSON.stringify({ items: [{ id: "cmp_1", name: "Aktif İşler", project_count: 1 }] }), { status: 200 });
      if (path.endsWith("/companies/cmp_1") && init?.method === "DELETE") {
        deleteRequestCount += 1;
        return new Response(JSON.stringify({ detail: activeJobError }), { status: 409 });
      }
      return new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 });
    }));
    const host = document.createElement("div");
    document.body.appendChild(host);
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    await flushEffects();
    await act(async () => host.querySelector<HTMLButtonElement>(".workspace-switch")?.click());
    const deleteTrigger = host.querySelector<HTMLButtonElement>('.company-delete-trigger[aria-label="Aktif İşler şirketini sil"]');
    await act(async () => deleteTrigger?.click());

    const confirmation = host.querySelector<HTMLInputElement>("#delete-confirmation");
    await act(async () => {
      if (!confirmation) return;
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(confirmation, "Aktif İşler");
      confirmation.dispatchEvent(new Event("input", { bubbles: true }));
    });
    const confirmButton = Array.from(host.querySelectorAll<HTMLButtonElement>(".deletion-dialog button")).find((button) => button.textContent === "Kalıcı olarak sil");

    await act(async () => confirmButton?.click());
    await flushEffects();

    expect(deleteRequestCount).toBe(1);
    expect(host.querySelector('[role="alert"]')?.textContent).toBe(activeJobError);
    expect(host.querySelector<HTMLInputElement>("#delete-confirmation")?.value).toBe("Aktif İşler");
    expect(confirmButton?.disabled).toBe(false);
    expect(host.querySelector<HTMLButtonElement>('[aria-label="Silme penceresini kapat"]')?.disabled).toBe(false);
    expect(document.body.style.overflow).toBe("hidden");

    await act(async () => confirmButton?.click());
    await flushEffects();
    expect(deleteRequestCount).toBe(2);

    await act(async () => host.querySelector<HTMLButtonElement>('[aria-label="Silme penceresini kapat"]')?.click());
    expect(host.querySelector(".deletion-dialog")).toBeNull();
    expect(document.body.style.overflow).toBe("");
    expect(document.activeElement).toBe(deleteTrigger);

    await act(async () => root.unmount());
    host.remove();
  });

  it("opens the blocking project's jobs from a company deletion conflict", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const project = {
      id: "prj_1", name: "Aylık satış analizi", objective: null, status: "ACTIVE", created_at: "2026-10-18T08:00:00Z",
      dataset_count: 0, insight_count: 0, report_count: 0, review_count: 0, workspace_status: "ANALIZ_SURUYOR",
    };
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path.endsWith("/companies") && !init?.method) return new Response(JSON.stringify({ items: [{ id: "cmp_1", name: "Aktif İşler", project_count: 1 }] }), { status: 200 });
      if (path.endsWith("/companies/cmp_1") && init?.method === "DELETE") return new Response(JSON.stringify({
        detail: 'Açık işi olan projeler: "Aylık satış analizi". Silmeden önce bu işleri iptal edin veya tamamlayın.',
        code: "OPEN_PROJECT_JOBS",
        blocking_project_count: 1,
        blocking_projects: [{ id: "prj_1", name: "Aylık satış analizi" }],
      }), { status: 409 });
      if (path.endsWith("/companies/cmp_1/projects")) return new Response(JSON.stringify({ items: [project] }), { status: 200 });
      if (path.endsWith("/projects/prj_1/jobs")) return new Response(JSON.stringify({
        items: [{ id: "job_1", state: "QUEUED", current_step: "analysis", dataset_version_ids: [], retryable: false, created_at: "2026-10-18T08:01:00Z" }],
        queue: { queued_count: 1, running_count: 0, oldest_queued_at: "2026-10-18T08:01:00Z" },
      }), { status: 200 });
      if (/\/projects\/prj_1\/(insights|reviews|datasets|source-inventory)$/.test(path)) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      return new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 });
    }));
    const host = document.createElement("div");
    document.body.appendChild(host);
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    await flushEffects();
    await act(async () => host.querySelector<HTMLButtonElement>(".workspace-switch")?.click());
    await act(async () => host.querySelector<HTMLButtonElement>('.company-delete-trigger[aria-label="Aktif İşler şirketini sil"]')?.click());
    const confirmation = host.querySelector<HTMLInputElement>("#delete-confirmation");
    await act(async () => {
      if (!confirmation) return;
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(confirmation, "Aktif İşler");
      confirmation.dispatchEvent(new Event("input", { bubbles: true }));
    });
    const confirmButton = Array.from(host.querySelectorAll<HTMLButtonElement>(".deletion-dialog button")).find((button) => button.textContent === "Kalıcı olarak sil");
    await act(async () => confirmButton?.click());
    await flushEffects();

    const openJobsButton = host.querySelector<HTMLButtonElement>('[aria-label="Aylık satış analizi projesinin işlerini aç"]');
    expect(openJobsButton?.textContent).toContain("İşleri aç");
    await act(async () => openJobsButton?.click());
    for (let turn = 0; turn < 5; turn += 1) await flushEffects();

    expect(host.querySelector(".deletion-dialog")).toBeNull();
    expect(host.querySelector(".crumb")?.textContent).toContain("Aktif İşler / Aylık satış analizi");
    expect(host.querySelector(".job-drawer")?.textContent).toContain("Arka plan işleri");
    expect(host.querySelector(".job-drawer")?.textContent).toContain("Kuyruktan çıkar");
    expect(document.activeElement).toBe(host.querySelector<HTMLButtonElement>('[aria-label="İş ayrıntılarını kapat"]'));

    await act(async () => root.unmount());
    host.remove();
  });

  it("owns project menu focus, arrow navigation, Escape, and outside dismissal", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    window.localStorage.setItem("truven.selected-project", JSON.stringify({ companyId: "cmp_1", projectId: "prj_1" }));
    const project = (id: string, name: string) => ({
      id, name, objective: null, status: "ACTIVE", created_at: "2026-10-18T08:00:00Z",
      dataset_count: 0, insight_count: 0, report_count: 0, review_count: 0, workspace_status: "VERI_BEKLIYOR",
    });
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith("/companies")) return new Response(JSON.stringify({ items: [{ id: "cmp_1", name: "Menü şirketi", project_count: 2 }] }), { status: 200 });
      if (path.endsWith("/companies/cmp_1/projects")) return new Response(JSON.stringify({ items: [project("prj_1", "Birinci proje"), project("prj_2", "İkinci proje")] }), { status: 200 });
      if (/\/projects\/prj_1\/(insights|reviews|jobs|datasets|source-inventory)$/.test(path)) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      return new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 });
    }));
    const host = document.createElement("div");
    document.body.appendChild(host);
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    await flushEffects();
    await flushEffects();
    await flushEffects();
    const trigger = host.querySelector<HTMLButtonElement>(".project-selector-trigger");
    await act(async () => trigger?.click());

    let items = Array.from(host.querySelectorAll<HTMLButtonElement>('#project-selector-menu [role="menuitem"]'));
    expect(items.map((item) => item.textContent?.trim())).toEqual(expect.arrayContaining([expect.stringContaining("Birinci proje"), expect.stringContaining("İkinci proje"), "Yeni proje oluştur"]));
    expect(document.activeElement).toBe(items[0]);
    expect(trigger?.getAttribute("aria-controls")).toBe("project-selector-menu");

    await act(async () => document.activeElement?.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true })));
    expect(document.activeElement).toBe(items[1]);
    await act(async () => document.activeElement?.dispatchEvent(new KeyboardEvent("keydown", { key: "End", bubbles: true })));
    expect(document.activeElement).toBe(items[items.length - 1]);
    await act(async () => document.activeElement?.dispatchEvent(new KeyboardEvent("keydown", { key: "Home", bubbles: true })));
    expect(document.activeElement).toBe(items[0]);
    await act(async () => document.activeElement?.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowUp", bubbles: true })));
    expect(document.activeElement).toBe(items[items.length - 1]);

    await act(async () => document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })));
    expect(host.querySelector("#project-selector-menu")).toBeNull();
    expect(trigger?.getAttribute("aria-expanded")).toBe("false");
    expect(document.activeElement).toBe(trigger);

    await act(async () => trigger?.click());
    items = Array.from(host.querySelectorAll<HTMLButtonElement>('#project-selector-menu [role="menuitem"]'));
    expect(document.activeElement).toBe(items[0]);
    await act(async () => document.body.dispatchEvent(new Event("pointerdown", { bubbles: true })));
    expect(host.querySelector("#project-selector-menu")).toBeNull();
    expect(trigger?.getAttribute("aria-expanded")).toBe("false");

    await act(async () => root.unmount());
    host.remove();
  });

  it("starts from the system theme and persists the user's explicit choice", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    vi.stubGlobal("matchMedia", vi.fn(() => ({
      matches: true,
      media: "(prefers-color-scheme: dark)",
      onchange: null,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })));
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith("/companies")) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      return new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 });
    }));
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    await flushEffects();

    const toggle = host.querySelector<HTMLButtonElement>(".theme-toggle");
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(toggle?.getAttribute("aria-label")).toBe("Açık moda geç");
    expect(toggle?.getAttribute("aria-pressed")).toBe("true");

    await act(async () => toggle?.click());

    expect(document.documentElement.dataset.theme).toBe("light");
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");
    expect(toggle?.getAttribute("aria-label")).toBe("Koyu moda geç");
    expect(toggle?.getAttribute("aria-pressed")).toBe("false");

    await act(async () => root.unmount());
  });

  it("labels backend analysis job steps in user-facing Turkish", () => {
    expect(stageLabel("analysis-planning")).toBe("Analiz planı hazırlanıyor");
    expect(stageLabel("analysis-plan-profile")).toBe("Veri profili değerlendiriliyor");
    expect(stageLabel("analysis-plan-complete")).toBe("Analiz planı hazır");
    expect(stageLabel("filter-preview-matching")).toBe("Filtre eşleşmeleri sayılıyor");
    expect(stageLabel("filter-preview-complete")).toBe("Filtre önizlemesi hazır");
    expect(stageLabel("chart-request-rendering")).toBe("Görünüm planı hazırlanıyor");
    expect(stageLabel("chart-request-complete")).toBe("Görsel istek hazır");
    expect(stageLabel("suggested-questions-generating")).toBe("Takip soruları oluşturuluyor");
    expect(stageLabel("suggested-questions-complete")).toBe("Takip soruları hazır");
    expect(stageLabel("ai-explanation-generating")).toBe("AI açıklaması oluşturuluyor");
    expect(stageLabel("ai-explanation-complete")).toBe("AI açıklaması hazır");
    expect(stageLabel("ask-ai-answering")).toBe("Kanıta dayalı yanıt hazırlanıyor");
    expect(stageLabel("ask-ai-complete")).toBe("Kanıta dayalı yanıt hazır");
    expect(stageLabel("manager-report-draft-writing")).toBe("Rapor özeti yazılıyor");
    expect(stageLabel("manager-report-draft-complete")).toBe("Yönetici raporu taslağı hazır");
    expect(stageLabel("analysis-tools")).toBe("Kontroller çalışıyor");
    expect(stageLabel("analysis-evidence")).toBe("Kanıt kaydediliyor");
    expect(stageLabel("analysis-complete")).toBe("Analiz tamamlandı");
    expect(stageLabel("data-understanding-fields")).toBe("Alanlar anlamlandırılıyor");
    expect(stageLabel("master-dataset-plan-review")).toBe("Bağlantılar kontrol ediliyor");
    expect(stageLabel("master-dataset-plan-complete")).toBe("Ana veri planı hazır");
    expect(stageLabel("cleaning-plan-fields")).toBe("Temizleme adımları değerlendiriliyor");
    expect(stageLabel("cleaning-plan-complete")).toBe("Temizleme planı hazır");
    expect(stageLabel("project-analysis-sources")).toBe("Kaynaklar tek tek analiz ediliyor");
    expect(stageLabel("project-analysis-complete")).toBe("Proje analizi tamamlandı");
    expect(stageLabel("source-output-export-rendering")).toBe("Kaynak çıktı dosyası oluşturuluyor");
    expect(stageLabel("source-group-export-complete")).toBe("Kaynak grubu çıktısı hazır");
  });

  it("keeps retryable jobs visible when another project endpoint fails", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    window.localStorage.setItem("truven.selected-project", JSON.stringify({ companyId: "cmp_1", projectId: "prj_1" }));
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith("/companies")) return new Response(JSON.stringify({ items: [{ id: "cmp_1", name: "Akış şirketi", project_count: 1 }] }), { status: 200 });
      if (path.endsWith("/companies/cmp_1/projects")) return new Response(JSON.stringify({ items: [{
        id: "prj_1", name: "Dayanıklı yenileme", objective: null, status: "ACTIVE", created_at: "2026-10-17T08:00:00Z",
        dataset_count: 0, insight_count: 0, report_count: 0, review_count: 0, workspace_status: "VERI_BEKLIYOR",
      }] }), { status: 200 });
      if (path.endsWith("/projects/prj_1/jobs")) return new Response(JSON.stringify({ items: [{
        id: "job_failed", state: "FAILED", current_step: "export-package-rendering", dataset_version_ids: [],
        failure_code: "WORKFLOW_TIMEOUT", retryable: true, created_at: "2026-10-17T08:01:00Z",
      }] }), { status: 200 });
      if (path.endsWith("/projects/prj_1/insights")) return new Response(JSON.stringify({ detail: "temporary" }), { status: 503 });
      if (path.endsWith("/projects/prj_1/reviews")) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      if (path.endsWith("/projects/prj_1/datasets") || path.endsWith("/projects/prj_1/source-inventory")) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      return new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 });
    });
    vi.stubGlobal("fetch", fetcher);
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    await flushEffects();
    await flushEffects();
    await flushEffects();
    await flushEffects();

    expect(host.querySelector(".project-refresh-warning")).toBeNull();
    await act(async () => window.dispatchEvent(new Event("truven:jobs-updated")));
    await flushEffects();

    expect(host.querySelector(".project-refresh-warning")).toBeNull();
    expect(host.textContent).toContain("Bazı bilgiler yenilenemedi");
    await act(async () => host.querySelector<HTMLButtonElement>(".topbar-upload")?.click());
    const refreshWarning = host.querySelector<HTMLButtonElement>(".project-refresh-warning");
    expect(refreshWarning?.textContent).toContain("İçgörüler güncel değil");
    expect(refreshWarning?.getAttribute("aria-label")).toContain("İçgörüler");
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/00000000-0000-0000-0000-000000000001/projects/prj_1/jobs", { signal: expect.any(AbortSignal) });

    fetcher.mockClear();
    await act(async () => refreshWarning?.click());
    await flushEffects();
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/00000000-0000-0000-0000-000000000001/projects/prj_1/insights", { signal: expect.any(AbortSignal) });
    expect(host.querySelector(".project-refresh-warning")?.textContent).toContain("İçgörüler güncel değil");

    const trigger = host.querySelector<HTMLButtonElement>(".job-trigger");
    expect(trigger?.textContent).toContain("Tamamlanamadı");
    await act(async () => trigger?.click());
    expect(host.textContent).toContain("Arka plan işlemi kesintiye uğradı");
    expect(host.textContent).not.toContain("WORKFLOW_TIMEOUT");
    expect(host.textContent).toContain("Başarısız adımı yeniden dene");

    await act(async () => root.unmount());
  });

  it("keeps job refresh failures in the topbar on the project overview", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    window.localStorage.setItem("truven.selected-project", JSON.stringify({ companyId: "cmp_1", projectId: "prj_1" }));
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith("/companies")) return new Response(JSON.stringify({ items: [{ id: "cmp_1", name: "İş izleme şirketi", project_count: 1 }] }), { status: 200 });
      if (path.endsWith("/companies/cmp_1/projects")) return new Response(JSON.stringify({ items: [{
        id: "prj_1", name: "İş izleme", objective: null, status: "ACTIVE", created_at: "2026-10-17T08:00:00Z",
        dataset_count: 0, insight_count: 0, report_count: 0, review_count: 0, workspace_status: "VERI_BEKLIYOR",
      }] }), { status: 200 });
      if (path.endsWith("/projects/prj_1/jobs")) return new Response(JSON.stringify({ detail: "temporary" }), { status: 503 });
      if (/\/projects\/prj_1\/(insights|reviews|datasets|source-inventory)$/.test(path)) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      return new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 });
    });
    vi.stubGlobal("fetch", fetcher);
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    await flushEffects();
    await flushEffects();
    await flushEffects();
    await flushEffects();
    expect(host.querySelector(".project-refresh-warning")).toBeNull();

    await act(async () => window.dispatchEvent(new Event("truven:jobs-updated")));
    await flushEffects();
    const refreshWarning = host.querySelector<HTMLButtonElement>(".project-refresh-warning");
    expect(refreshWarning?.textContent).toContain("İş durumu güncel değil");

    fetcher.mockClear();
    await act(async () => refreshWarning?.click());
    await flushEffects();
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/00000000-0000-0000-0000-000000000001/projects/prj_1/jobs", { signal: expect.any(AbortSignal) });

    await act(async () => root.unmount());
  });

  it("silently retries a transient project refresh failure before showing a warning", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    vi.useFakeTimers();
    window.localStorage.setItem("truven.selected-project", JSON.stringify({ companyId: "cmp_1", projectId: "prj_1" }));
    let insightRequests = 0;
    let reviewRequests = 0;
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith("/companies")) return new Response(JSON.stringify({ items: [{ id: "cmp_1", name: "Geçici hata şirketi", project_count: 1 }] }), { status: 200 });
      if (path.endsWith("/companies/cmp_1/projects")) return new Response(JSON.stringify({ items: [{
        id: "prj_1", name: "Sessiz kurtarma", objective: null, status: "ACTIVE", created_at: "2026-10-17T08:00:00Z",
        dataset_count: 0, insight_count: 0, report_count: 0, review_count: 0, workspace_status: "VERI_BEKLIYOR",
      }] }), { status: 200 });
      if (path.endsWith("/projects/prj_1/insights")) {
        insightRequests += 1;
        if (insightRequests === 1) return new Response(JSON.stringify({ detail: "temporary" }), { status: 503 });
        return new Response(JSON.stringify({ items: [] }), { status: 200 });
      }
      if (path.endsWith("/projects/prj_1/reviews")) {
        reviewRequests += 1;
        return new Response(JSON.stringify({ items: [] }), { status: 200 });
      }
      if (/\/projects\/prj_1\/(jobs|datasets|source-inventory)$/.test(path)) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      return new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 });
    });
    vi.stubGlobal("fetch", fetcher);
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    for (let turn = 0; turn < 5; turn += 1) await act(async () => { await vi.advanceTimersByTimeAsync(0); });

    expect(insightRequests).toBe(1);
    expect(reviewRequests).toBe(1);
    expect(host.querySelector(".project-refresh-warning")).toBeNull();
    expect(host.textContent).toContain("Kısmi görünüm");

    await act(async () => { await vi.advanceTimersByTimeAsync(1200); });
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });

    expect(insightRequests).toBe(2);
    expect(host.querySelector(".project-refresh-warning")).toBeNull();
    expect(host.textContent).not.toContain("Kısmi görünüm");
    expect(host.textContent).not.toContain("Bazı bilgiler yenilenemedi");

    await act(async () => root.unmount());
  });

  it("polls only job state while work is processing and refreshes related panels once it finishes", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    vi.useFakeTimers();
    window.localStorage.setItem("truven.selected-project", JSON.stringify({ companyId: "cmp_1", projectId: "prj_1" }));
    let jobRequests = 0;
    let insightRequests = 0;
    let reviewRequests = 0;
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith("/companies")) return new Response(JSON.stringify({ items: [{ id: "cmp_1", name: "Akıllı yenileme şirketi", project_count: 1 }] }), { status: 200 });
      if (path.endsWith("/companies/cmp_1/projects")) return new Response(JSON.stringify({ items: [{
        id: "prj_1", name: "Duruma duyarlı yenileme", objective: null, status: "ACTIVE", created_at: "2026-10-17T08:00:00Z",
        dataset_count: 0, insight_count: 0, report_count: 0, review_count: 0, workspace_status: "VERI_BEKLIYOR",
      }] }), { status: 200 });
      if (path.endsWith("/projects/prj_1/jobs")) {
        jobRequests += 1;
        return new Response(JSON.stringify({ items: [{
          id: "job_poll", state: jobRequests < 3 ? "RUNNING" : "COMPLETED", current_step: jobRequests < 3 ? "analysis-tools" : "analysis-complete",
          dataset_version_ids: [], retryable: false, created_at: "2026-10-17T08:01:00Z",
        }] }), { status: 200 });
      }
      if (path.endsWith("/projects/prj_1/insights")) {
        insightRequests += 1;
        return new Response(JSON.stringify({ items: [] }), { status: 200 });
      }
      if (path.endsWith("/projects/prj_1/reviews")) {
        reviewRequests += 1;
        return new Response(JSON.stringify({ items: [] }), { status: 200 });
      }
      if (/\/projects\/prj_1\/(datasets|source-inventory)$/.test(path)) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      return new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 });
    });
    vi.stubGlobal("fetch", fetcher);
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    for (let turn = 0; turn < 5; turn += 1) await act(async () => { await vi.advanceTimersByTimeAsync(0); });

    expect(jobRequests).toBe(1);
    expect(insightRequests).toBe(1);
    expect(reviewRequests).toBe(1);

    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(jobRequests).toBe(2);
    expect(insightRequests).toBe(1);
    expect(reviewRequests).toBe(1);

    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(jobRequests).toBe(3);
    expect(insightRequests).toBe(2);
    expect(reviewRequests).toBe(2);

    await act(async () => { await vi.advanceTimersByTimeAsync(10000); });
    expect(jobRequests).toBe(3);

    await act(async () => root.unmount());
  });

  it("keeps polling when active work exists outside the visible job history", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    vi.useFakeTimers();
    window.localStorage.setItem("truven.selected-project", JSON.stringify({ companyId: "cmp_1", projectId: "prj_1" }));
    let jobRequests = 0;
    let insightRequests = 0;
    let reviewRequests = 0;
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith("/companies")) return new Response(JSON.stringify({ items: [{ id: "cmp_1", name: "Yoğun kuyruk şirketi", project_count: 1 }] }), { status: 200 });
      if (path.endsWith("/companies/cmp_1/projects")) return new Response(JSON.stringify({ items: [{
        id: "prj_1", name: "Geçmiş sınırı", objective: null, status: "ACTIVE", created_at: "2026-10-17T08:00:00Z",
        dataset_count: 0, insight_count: 0, report_count: 0, review_count: 0, workspace_status: "VERI_BEKLIYOR",
      }] }), { status: 200 });
      if (path.endsWith("/projects/prj_1/jobs")) {
        jobRequests += 1;
        const processing = jobRequests < 3;
        return new Response(JSON.stringify({
          items: [{
            id: "job_history_only", state: "COMPLETED", current_step: "analysis-complete", dataset_version_ids: [],
            retryable: false, created_at: "2026-10-17T08:02:00Z",
          }],
          queue: { queued_count: processing ? 1 : 0, running_count: 0, oldest_queued_at: processing ? "2026-10-17T08:01:00Z" : null },
        }), { status: 200 });
      }
      if (path.endsWith("/projects/prj_1/insights")) {
        insightRequests += 1;
        return new Response(JSON.stringify({ items: [] }), { status: 200 });
      }
      if (path.endsWith("/projects/prj_1/reviews")) {
        reviewRequests += 1;
        return new Response(JSON.stringify({ items: [] }), { status: 200 });
      }
      if (/\/projects\/prj_1\/(datasets|source-inventory)$/.test(path)) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      return new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 });
    });
    vi.stubGlobal("fetch", fetcher);
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    for (let turn = 0; turn < 5; turn += 1) await act(async () => { await vi.advanceTimersByTimeAsync(0); });

    expect(jobRequests).toBe(1);
    expect(host.querySelector(".job-trigger")?.textContent).toContain("1 iş sırada");

    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(jobRequests).toBe(2);

    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(jobRequests).toBe(3);
    expect(insightRequests).toBe(2);
    expect(reviewRequests).toBe(2);

    await act(async () => { await vi.advanceTimersByTimeAsync(10000); });
    expect(jobRequests).toBe(3);

    await act(async () => root.unmount());
  });

  it("pauses active job polling while the page is hidden and refreshes on return", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    vi.useFakeTimers();
    let visibility: DocumentVisibilityState = "hidden";
    vi.spyOn(document, "visibilityState", "get").mockImplementation(() => visibility);
    window.localStorage.setItem("truven.selected-project", JSON.stringify({ companyId: "cmp_1", projectId: "prj_1" }));
    let jobRequests = 0;
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith("/companies")) return new Response(JSON.stringify({ items: [{ id: "cmp_1", name: "Görünürlük şirketi", project_count: 1 }] }), { status: 200 });
      if (path.endsWith("/companies/cmp_1/projects")) return new Response(JSON.stringify({ items: [{
        id: "prj_1", name: "Sekme görünürlüğü", objective: null, status: "ACTIVE", created_at: "2026-10-17T08:00:00Z",
        dataset_count: 0, insight_count: 0, report_count: 0, review_count: 0, workspace_status: "VERI_BEKLIYOR",
      }] }), { status: 200 });
      if (path.endsWith("/projects/prj_1/jobs")) {
        jobRequests += 1;
        return new Response(JSON.stringify({ items: [{
          id: "job_visible", state: "RUNNING", current_step: "analysis-tools", dataset_version_ids: [],
          retryable: false, created_at: "2026-10-17T08:01:00Z",
        }] }), { status: 200 });
      }
      if (/\/projects\/prj_1\/(insights|reviews|datasets|source-inventory)$/.test(path)) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      return new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 });
    });
    vi.stubGlobal("fetch", fetcher);
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    for (let turn = 0; turn < 5; turn += 1) await act(async () => { await vi.advanceTimersByTimeAsync(0); });

    expect(jobRequests).toBe(1);
    await act(async () => { await vi.advanceTimersByTimeAsync(10000); });
    expect(jobRequests).toBe(1);

    visibility = "visible";
    await act(async () => document.dispatchEvent(new Event("visibilitychange")));
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(jobRequests).toBe(2);

    await act(async () => root.unmount());
  });

  it("backs off repeated job refresh failures and recovers when the connection returns", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    vi.useFakeTimers();
    let online = true;
    vi.spyOn(navigator, "onLine", "get").mockImplementation(() => online);
    window.localStorage.setItem("truven.selected-project", JSON.stringify({ companyId: "cmp_1", projectId: "prj_1" }));
    let jobRequests = 0;
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith("/companies")) return new Response(JSON.stringify({ items: [{ id: "cmp_1", name: "Bağlantı şirketi", project_count: 1 }] }), { status: 200 });
      if (path.endsWith("/companies/cmp_1/projects")) return new Response(JSON.stringify({ items: [{
        id: "prj_1", name: "Kademeli toparlanma", objective: null, status: "ACTIVE", created_at: "2026-10-17T08:00:00Z",
        dataset_count: 0, insight_count: 0, report_count: 0, review_count: 0, workspace_status: "VERI_BEKLIYOR",
      }] }), { status: 200 });
      if (path.endsWith("/projects/prj_1/jobs")) {
        jobRequests += 1;
        if (jobRequests === 2 || jobRequests === 3) return new Response(JSON.stringify({ detail: "temporary" }), { status: 503 });
        return new Response(JSON.stringify({ items: [{
          id: "job_backoff", state: "RUNNING", current_step: "analysis-tools", dataset_version_ids: [],
          retryable: false, created_at: "2026-10-17T08:01:00Z",
        }] }), { status: 200 });
      }
      if (/\/projects\/prj_1\/(insights|reviews|datasets|source-inventory)$/.test(path)) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      return new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 });
    });
    vi.stubGlobal("fetch", fetcher);
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    for (let turn = 0; turn < 5; turn += 1) await act(async () => { await vi.advanceTimersByTimeAsync(0); });

    expect(jobRequests).toBe(1);
    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(jobRequests).toBe(2);
    expect(host.querySelector(".project-refresh-warning")).toBeNull();

    await act(async () => { await vi.advanceTimersByTimeAsync(1199); });
    expect(jobRequests).toBe(2);
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(jobRequests).toBe(3);
    expect(host.querySelector(".project-refresh-warning")?.textContent).toContain("İş durumu güncel değil");

    online = false;
    await act(async () => window.dispatchEvent(new Event("offline")));
    await act(async () => { await vi.advanceTimersByTimeAsync(30000); });
    expect(jobRequests).toBe(3);

    online = true;
    await act(async () => window.dispatchEvent(new Event("online")));
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(jobRequests).toBe(4);
    expect(host.querySelector(".project-refresh-warning")).toBeNull();

    await act(async () => { await vi.advanceTimersByTimeAsync(4999); });
    expect(jobRequests).toBe(4);
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    expect(jobRequests).toBe(5);

    await act(async () => root.unmount());
  });

  it("ignores an older project refresh that resolves after a newer job update", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    window.localStorage.setItem("truven.selected-project", JSON.stringify({ companyId: "cmp_1", projectId: "prj_1" }));
    const firstJobs = deferred<Response>();
    let jobRequestCount = 0;
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith("/companies")) return new Response(JSON.stringify({ items: [{ id: "cmp_1", name: "Akış şirketi", project_count: 1 }] }), { status: 200 });
      if (path.endsWith("/companies/cmp_1/projects")) return new Response(JSON.stringify({ items: [{
        id: "prj_1", name: "Yarış kontrolü", objective: null, status: "ACTIVE", created_at: "2026-10-17T08:00:00Z",
        dataset_count: 0, insight_count: 0, report_count: 0, review_count: 0, workspace_status: "VERI_BEKLIYOR",
      }] }), { status: 200 });
      if (path.endsWith("/projects/prj_1/jobs")) {
        jobRequestCount += 1;
        if (jobRequestCount === 1) return firstJobs.promise;
        return new Response(JSON.stringify({ items: [{
          id: "job_new", state: "FAILED", current_step: "analysis-complete", dataset_version_ids: [],
          failure_code: "NEW_FAILURE", retryable: true, created_at: "2026-10-17T08:02:00Z",
        }] }), { status: 200 });
      }
      if (path.endsWith("/projects/prj_1/insights") || path.endsWith("/projects/prj_1/reviews") || path.endsWith("/projects/prj_1/datasets") || path.endsWith("/projects/prj_1/source-inventory")) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      return new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 });
    });
    vi.stubGlobal("fetch", fetcher);
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    await flushEffects();
    await flushEffects();
    await flushEffects();
    expect(jobRequestCount).toBe(1);

    await act(async () => window.dispatchEvent(new Event("truven:jobs-updated")));
    await flushEffects();
    expect(host.querySelector(".job-trigger")?.textContent).toContain("Analiz tamamlandı");

    firstJobs.resolve(new Response(JSON.stringify({ items: [{
      id: "job_old", state: "FAILED", current_step: "export-package-rendering", dataset_version_ids: [],
      failure_code: "OLD_FAILURE", retryable: true, created_at: "2026-10-17T08:01:00Z",
    }] }), { status: 200 }));
    await flushEffects();

    expect(host.querySelector(".job-trigger")?.textContent).toContain("Analiz tamamlandı");
    expect(host.textContent).not.toContain("Proje paketi oluşturuluyor");

    await act(async () => root.unmount());
  });

  it("keeps current sibling results when a targeted retry supersedes only one section", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    window.localStorage.setItem("truven.selected-project", JSON.stringify({ companyId: "cmp_1", projectId: "prj_1" }));
    const delayedJobs = deferred<Response>();
    let delayNextJobs = false;
    let jobRequests = 0;
    const jobResponse = (id: string, step: string) => new Response(JSON.stringify({ items: [{
      id, state: "FAILED", current_step: step, dataset_version_ids: [], failure_code: "WORKFLOW_TIMEOUT",
      retryable: true, created_at: "2026-10-17T08:01:00Z",
    }] }), { status: 200 });
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith("/companies")) return new Response(JSON.stringify({ items: [{ id: "cmp_1", name: "Bölümlü yarış şirketi", project_count: 1 }] }), { status: 200 });
      if (path.endsWith("/companies/cmp_1/projects")) return new Response(JSON.stringify({ items: [{
        id: "prj_1", name: "Bölümlü yarış", objective: null, status: "ACTIVE", created_at: "2026-10-17T08:00:00Z",
        dataset_count: 0, insight_count: 0, report_count: 0, review_count: 0, workspace_status: "VERI_BEKLIYOR",
      }] }), { status: 200 });
      if (path.endsWith("/projects/prj_1/jobs")) {
        jobRequests += 1;
        if (delayNextJobs) {
          delayNextJobs = false;
          return delayedJobs.promise;
        }
        return jobResponse("job_old", "export-package-rendering");
      }
      if (path.endsWith("/projects/prj_1/insights")) return new Response(JSON.stringify({ detail: "temporary" }), { status: 503 });
      if (/\/projects\/prj_1\/(reviews|datasets|source-inventory)$/.test(path)) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      return new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 });
    });
    vi.stubGlobal("fetch", fetcher);
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    await flushEffects();
    await flushEffects();
    await flushEffects();
    await flushEffects();

    await act(async () => window.dispatchEvent(new Event("truven:jobs-updated")));
    await flushEffects();
    expect(host.querySelector(".project-refresh-warning")).toBeNull();
    expect(host.textContent).toContain("Bazı bilgiler yenilenemedi");
    await act(async () => host.querySelector<HTMLButtonElement>(".topbar-upload")?.click());
    const refreshWarning = host.querySelector<HTMLButtonElement>(".project-refresh-warning");
    expect(refreshWarning?.textContent).toContain("İçgörüler güncel değil");
    expect(jobRequests).toBe(2);

    delayNextJobs = true;
    await act(async () => window.dispatchEvent(new Event("truven:jobs-updated")));
    expect(jobRequests).toBe(3);

    await act(async () => refreshWarning?.click());
    await flushEffects();
    delayedJobs.resolve(jobResponse("job_new", "suggested-questions-complete"));
    await flushEffects();

    expect(host.querySelector(".job-trigger")?.textContent).toContain("Takip soruları hazır");
    expect(host.querySelector(".project-refresh-warning")?.textContent).toContain("İçgörüler güncel değil");

    await act(async () => root.unmount());
  });

  it("does not apply a retried job list after the user switches projects", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    window.localStorage.setItem("truven.selected-project", JSON.stringify({ companyId: "cmp_1", projectId: "prj_1" }));
    const retryResponse = deferred<Response>();
    let firstProjectJobRequests = 0;
    const project = (id: string, name: string) => ({
      id, name, objective: null, status: "ACTIVE", created_at: "2026-10-17T08:00:00Z",
      dataset_count: 0, insight_count: 0, report_count: 0, review_count: 0, workspace_status: "VERI_BEKLIYOR",
    });
    const jobResponse = (id: string, step: string, failureCode: string) => new Response(JSON.stringify({ items: [{
      id, state: "FAILED", current_step: step, dataset_version_ids: [], failure_code: failureCode,
      retryable: true, created_at: "2026-10-17T08:01:00Z",
    }] }), { status: 200 });
    const fetcher = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path.endsWith("/companies")) return new Response(JSON.stringify({ items: [{ id: "cmp_1", name: "Akış şirketi", project_count: 2 }] }), { status: 200 });
      if (path.endsWith("/companies/cmp_1/projects")) return new Response(JSON.stringify({ items: [project("prj_1", "Eski proje"), project("prj_2", "Yeni proje")] }), { status: 200 });
      if (path.endsWith("/projects/prj_1/jobs/job_old/retry") && init?.method === "POST") return retryResponse.promise;
      if (path.endsWith("/projects/prj_1/jobs")) {
        firstProjectJobRequests += 1;
        return jobResponse(firstProjectJobRequests === 1 ? "job_old" : "job_old_refreshed", "export-package-rendering", "OLD_FAILURE");
      }
      if (path.endsWith("/projects/prj_2/jobs")) return jobResponse("job_new", "suggested-questions-complete", "NEW_FAILURE");
      if (/\/projects\/prj_[12]\/(insights|reviews|datasets|source-inventory)$/.test(path)) return new Response(JSON.stringify({ items: [] }), { status: 200 });
      return new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 });
    });
    vi.stubGlobal("fetch", fetcher);
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => root.render(<App />));
    await flushEffects();
    await flushEffects();
    await flushEffects();
    await flushEffects();

    await act(async () => host.querySelector<HTMLButtonElement>(".job-trigger")?.click());
    await act(async () => host.querySelector<HTMLButtonElement>(".job-drawer-actions > .ui-button")?.click());
    await flushEffects();
    await act(async () => host.querySelector<HTMLButtonElement>(".project-selector-trigger")?.click());
    const newProject = Array.from(host.querySelectorAll<HTMLButtonElement>('[role="menuitem"]')).find((button) => button.textContent?.includes("Yeni proje"));
    await act(async () => newProject?.click());
    await flushEffects();
    await flushEffects();

    expect(host.querySelector(".job-trigger")?.textContent).toContain("Takip soruları hazır");
    retryResponse.resolve(new Response(JSON.stringify({ id: "job_old", state: "QUEUED", retry_count: 1 }), { status: 202 }));
    await flushEffects();
    await flushEffects();

    expect(firstProjectJobRequests).toBe(1);
    expect(host.querySelector(".job-trigger")?.textContent).toContain("Takip soruları hazır");
    expect(host.textContent).not.toContain("Proje paketi oluşturuluyor");

    await act(async () => root.unmount());
  });
});
