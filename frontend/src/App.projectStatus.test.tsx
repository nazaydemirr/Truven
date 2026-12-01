// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, expect, it, vi } from "vitest";
import App from "./App";

const mounted: { root: Root; host: HTMLDivElement }[] = [];
const json = (payload: unknown, status = 200) => new Response(JSON.stringify(payload), { status });
const record = (status: string, id = "project_1", name = "Satış projesi") => ({ id, name, objective: "Geliri incele", status,
  created_at: "2026-10-28T09:00:00Z", dataset_count: 2, insight_count: 3, report_count: 4, review_count: 0,
  last_activity_at: "2026-10-28T10:00:00Z", last_activity_type: "REPORT_CREATED", workspace_status: status === "ARCHIVED" ? "ARSIVLENDI" : "GUNCEL" });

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

async function setup(status: "ACTIVE" | "ARCHIVED", patch: () => Promise<Response>) {
  (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  const writes = vi.fn(patch);
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (init?.method === "PATCH") return writes();
    if (path.endsWith("/companies")) return Promise.resolve(json({ items: [
      { id: "company_a", name: "Birinci şirket", project_count: 2 }, { id: "company_b", name: "İkinci şirket", project_count: 0 },
    ] }));
    if (path.endsWith("/companies/company_a/projects")) return Promise.resolve(json({ items: [record(status), record(status, "project_2", "Diğer proje")] }));
    return Promise.resolve(json({ items: [] }));
  }));
  const host = document.createElement("div");
  document.body.appendChild(host);
  const root = createRoot(host);
  mounted.push({ host, root });
  await act(async () => root.render(<App />));
  await settle();
  await choose(host, "Birinci şirket");
  if (status === "ARCHIVED") {
    const archived = Array.from(host.querySelectorAll<HTMLButtonElement>(".project-filter button")).find((button) => button.textContent === "Arşivlenmiş")!;
    await act(async () => archived.click());
  }
  return { host, writes };
}

function row(host: HTMLElement) {
  return Array.from(host.querySelectorAll<HTMLElement>(".project-history-row"))
    .find((item) => item.querySelector(".dataset-name strong")?.textContent === "Satış projesi")!;
}

it.each([
  ["ACTIVE", "HTTP", () => Promise.resolve(json({}, 503))],
  ["ACTIVE", "network", () => Promise.reject(new TypeError("Failed to fetch"))],
  ["ACTIVE", "JSON", () => Promise.resolve(new Response("Bad gateway", { status: 502 }))],
  ["ARCHIVED", "HTTP", () => Promise.resolve(json({}, 503))],
  ["ARCHIVED", "network", () => Promise.reject(new TypeError("Failed to fetch"))],
  ["ARCHIVED", "JSON", () => Promise.resolve(new Response("Bad gateway", { status: 502 }))],
] as const)("reports %s %s failure and retries without losing summary data", async (status, _kind, fail) => {
  let attempts = 0;
  const next = status === "ACTIVE" ? "ARCHIVED" : "ACTIVE";
  const { host, writes } = await setup(status, () => ++attempts === 1 ? fail() : Promise.resolve(json(record(next))));
  await act(async () => row(host).querySelector<HTMLButtonElement>(".archive-button")!.click());
  await settle();
  const error = row(host).querySelector<HTMLElement>('[role="alert"]');
  expect(error?.textContent).toContain(status === "ACTIVE" ? "Proje arşivlenemedi." : "Proje arşivden çıkarılamadı.");
  expect(row(host).querySelector(".archive-button")?.getAttribute("aria-describedby")).toBe(error?.id);
  expect(row(host).textContent).toContain("2 veri seti · 3 içgörü · 4 rapor");
  await act(async () => row(host).querySelector<HTMLButtonElement>(".archive-button")!.click());
  await settle();
  expect(writes).toHaveBeenCalledTimes(2);
  const filter = Array.from(host.querySelectorAll<HTMLButtonElement>(".project-filter button"))
    .find((button) => button.textContent === (next === "ARCHIVED" ? "Arşivlenmiş" : "Aktif projeler"))!;
  await act(async () => filter.click());
  expect(row(host).textContent).toContain("2 veri seti · 3 içgörü · 4 rapor");
  expect(row(host).querySelector('[role="alert"]')).toBeNull();
  expect(row(host).textContent).toContain("Son rapor üretildi");
});

it("locks only the pending project and prevents synchronous duplicate status requests", async () => {
  let complete!: (value: Response) => void;
  const pending = new Promise<Response>((resolve) => { complete = resolve; });
  const { host, writes } = await setup("ACTIVE", () => pending);
  const button = row(host).querySelector<HTMLButtonElement>(".archive-button")!;
  await act(async () => { button.click(); button.click(); });
  expect(writes).toHaveBeenCalledTimes(1);
  expect(row(host).getAttribute("aria-busy")).toBe("true");
  expect(button.textContent).toBe("Arşivleniyor…");
  for (const control of row(host).querySelectorAll<HTMLButtonElement>("button")) expect(control.disabled).toBe(true);
  const other = Array.from(host.querySelectorAll<HTMLElement>(".project-history-row")).find((item) => item !== row(host))!;
  expect(other.querySelector<HTMLButtonElement>(".archive-button")!.disabled).toBe(false);
  complete(json(record("ARCHIVED")));
  await settle();
});

it.each([true, false])("does not apply an old company's late status response (success=%s)", async (success) => {
  let complete!: (value: Response) => void;
  const pending = new Promise<Response>((resolve) => { complete = resolve; });
  const { host } = await setup("ACTIVE", () => pending);
  await act(async () => row(host).querySelector<HTMLButtonElement>(".archive-button")!.click());
  await choose(host, "İkinci şirket");
  complete(success ? json(record("ARCHIVED")) : json({}, 503));
  await settle();
  expect(host.querySelector(".topbar .crumb")?.textContent).toContain("İkinci şirket");
  expect(host.querySelector(".project-status-error")).toBeNull();
  expect(host.textContent).not.toContain("Satış projesi");
});
