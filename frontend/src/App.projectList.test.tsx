// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, expect, it, vi } from "vitest";
import App from "./App";

const mounted: { root: Root; host: HTMLDivElement }[] = [];
const json = (payload: unknown, status = 200) => new Response(JSON.stringify(payload), { status });
const project = (name = "Satış projesi") => ({ id: "project_1", name, status: "ACTIVE", objective: null, created_at: "2026-10-28T09:00:00Z" });
const errorCopy = "Projeler yüklenemedi. Bağlantınızı kontrol edip tekrar deneyin.";

function deferred() {
  let resolve!: (response: Response) => void;
  const promise = new Promise<Response>((done) => { resolve = done; });
  return { promise, resolve };
}

async function settle() {
  await act(async () => { await new Promise((done) => setTimeout(done, 0)); });
}

afterEach(async () => {
  for (const { root, host } of mounted.splice(0)) {
    await act(async () => root.unmount());
    host.remove();
  }
  window.localStorage.clear();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
});

async function choose(host: HTMLElement, name: string) {
  await act(async () => host.querySelector<HTMLButtonElement>(".workspace-switch")!.click());
  const button = Array.from(host.querySelectorAll<HTMLButtonElement>("#company-panel-sidebar .company-option > button:first-child"))
    .find((item) => item.textContent?.includes(name))!;
  await act(async () => button.click());
  await settle();
}

async function setup(load: (companyId: string, signal?: AbortSignal) => Promise<Response>) {
  (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  const loads = vi.fn(load);
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path.endsWith("/companies")) return Promise.resolve(json({ items: [
      { id: "company_a", name: "Birinci şirket", project_count: 1 },
      { id: "company_b", name: "İkinci şirket", project_count: 0 },
    ] }));
    const match = path.match(/\/companies\/(company_[ab])\/projects$/);
    if (match) return loads(match[1], init?.signal ?? undefined);
    return Promise.resolve(json({ items: [] }));
  }));
  const host = document.createElement("div");
  document.body.appendChild(host);
  const root = createRoot(host);
  mounted.push({ host, root });
  await act(async () => root.render(<App />));
  await settle();
  await choose(host, "Birinci şirket");
  return { host, loads };
}

function retry(host: HTMLElement, inMenu = false) {
  const container = host.querySelector(inMenu ? ".project-selector-menu" : ".dataset-list")!;
  return Array.from(container.querySelectorAll<HTMLButtonElement>("button"))
    .find((button) => button.textContent === "Projeleri yeniden yükle")!;
}

it.each([
  ["HTTP", () => Promise.resolve(json({ detail: "Unavailable" }, 503))],
  ["network", () => Promise.reject(new TypeError("Failed to fetch"))],
  ["JSON", () => Promise.resolve(new Response("Bad gateway", { status: 502 }))],
] as const)("shows %s failure and loads the list on retry", async (_kind, fail) => {
  const pending = deferred();
  let count = 0;
  const { host, loads } = await setup(() => ++count === 1 ? fail() : pending.promise);
  const list = host.querySelector(".dataset-list")!;
  expect(list.querySelector('[role="alert"]')?.textContent).toBe(errorCopy);
  expect(list.textContent).not.toContain("Bu filtreye uyan proje yok.");
  await act(async () => retry(host).click());
  expect(list.querySelector('[role="status"]')?.textContent).toBe("Projeler yükleniyor…");
  expect(list.textContent).not.toContain("Bu filtreye uyan proje yok.");
  expect(document.activeElement?.id).toBe("project-list-title");
  pending.resolve(json({ items: [project()] }));
  await settle();
  expect(loads).toHaveBeenCalledTimes(2);
  expect(list.textContent).toContain("Satış projesi");
  expect(list.querySelector('[role="alert"]')).toBeNull();
});

it("separates the initial pending request from a confirmed empty list in both surfaces", async () => {
  const pending = deferred();
  const { host } = await setup(() => pending.promise);
  expect(host.querySelector('.dataset-list [role="status"]')?.textContent).toBe("Projeler yükleniyor…");
  expect(host.textContent).not.toContain("Bu filtreye uyan proje yok.");
  await act(async () => host.querySelector<HTMLButtonElement>(".project-selector-trigger")!.click());
  expect(host.querySelector('.project-selector-menu [role="status"]')?.textContent).toBe("Projeler yükleniyor…");
  expect(host.textContent).not.toContain("Henüz aktif proje yok.");
  pending.resolve(json({ items: [] }));
  await settle();
  expect(host.querySelector(".project-selector-empty")?.textContent).toBe("Henüz aktif proje yok.");
  expect(host.querySelector(".dataset-list")?.textContent).toContain("Bu filtreye uyan proje yok.");
});

it("retries from the keyboard-accessible project selector without losing menu focus", async () => {
  const pending = deferred();
  let count = 0;
  const { host } = await setup(() => ++count === 1 ? Promise.resolve(json({}, 503)) : pending.promise);
  await act(async () => host.querySelector<HTMLButtonElement>(".project-selector-trigger")!.click());
  expect(retry(host, true).getAttribute("role")).toBe("menuitem");
  await act(async () => retry(host, true).click());
  expect(document.activeElement).toBe(host.querySelector(".project-selector-menu"));
  pending.resolve(json({ items: [project()] }));
  await settle();
  await act(async () => document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Home", bubbles: true })));
  expect(document.activeElement?.textContent).toContain("Satış projesi");
});

it.each([true, false])("ignores an aborted company's late response (success=%s)", async (success) => {
  const pending = deferred();
  const signals: AbortSignal[] = [];
  const { host } = await setup((company, signal) => {
    if (company === "company_a") {
      signals.push(signal!);
      return pending.promise;
    }
    return Promise.resolve(json({ items: [project("Yeni şirket projesi")] }));
  });
  await choose(host, "İkinci şirket");
  expect(signals[0].aborted).toBe(true);
  pending.resolve(success ? json({ items: [project("Eski şirket projesi")] }) : json({}, 503));
  await settle();
  expect(host.querySelector(".dataset-list")?.textContent).toContain("Yeni şirket projesi");
  expect(host.textContent).not.toContain("Eski şirket projesi");
  expect(host.querySelector('.dataset-list [role="alert"]')).toBeNull();
});
