// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, expect, it, vi } from "vitest";
import App from "./App";

vi.mock("./features/reports/Reports", () => ({ Reports: () => <p>Rapor görünümü</p> }));

const mounted: { root: Root; host: HTMLDivElement }[] = [];
const json = (payload: unknown, status = 200) => new Response(JSON.stringify(payload), { status });
const created = () => json({ id: "company_new", name: "Yeni şirket" }, 201);
const errorCopy = "Şirket eklenemedi. Yazdığınız ad korundu. Lütfen tekrar deneyin.";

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

async function setup(post: () => Promise<Response>, mobile = false) {
  (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  vi.stubGlobal("matchMedia", vi.fn((query: string) => ({ matches: mobile && query === "(max-width: 767px)",
    media: query, onchange: null, addEventListener: vi.fn(), removeEventListener: vi.fn(),
    addListener: vi.fn(), removeListener: vi.fn(), dispatchEvent: vi.fn() })));
  const writes = vi.fn(post);
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    if (String(input).endsWith("/companies")) {
      return init?.method === "POST" ? writes() : Promise.resolve(json({ items: [{ id: "company_old", name: "Mevcut şirket", project_count: 0 }] }));
    }
    return Promise.resolve(json({ items: [] }));
  }));
  const host = document.createElement("div");
  document.body.appendChild(host);
  const root = createRoot(host);
  mounted.push({ host, root });
  await act(async () => root.render(<App />));
  await settle();
  const reports = Array.from(host.querySelectorAll<HTMLButtonElement>(".nav-item")).find((button) => button.textContent?.includes("Raporlar"))!;
  await act(async () => reports.click());
  const trigger = host.querySelector<HTMLButtonElement>(mobile ? ".mobile-company-trigger" : ".workspace-switch")!;
  await act(async () => trigger.click());
  const suffix = mobile ? "mobile" : "sidebar";
  const panel = host.querySelector<HTMLElement>(`#company-panel-${suffix}`)!;
  const input = panel.querySelector<HTMLInputElement>("input")!;
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(input, "Yeni şirket");
    input.dispatchEvent(new Event("input", { bubbles: true }));
  });
  return { host, panel, trigger, input, writes, form: panel.querySelector<HTMLFormElement>("form")!, suffix };
}

async function submit(form: HTMLFormElement) {
  await act(async () => { form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })); });
  await settle();
}

it.each([
  ["HTTP", () => Promise.resolve(json({}, 503))],
  ["network", () => Promise.reject(new TypeError("Failed to fetch"))],
  ["JSON", () => Promise.resolve(new Response("Bad gateway", { status: 502 }))],
] as const)("shows %s errors in the active panel and retries", async (_kind, fail) => {
  let count = 0;
  const { host, panel, form, input, writes, suffix } = await setup(() => ++count === 1 ? fail() : Promise.resolve(created()));
  await submit(form);
  const alert = panel.querySelector<HTMLElement>('[role="alert"]');
  expect(alert?.textContent).toBe(errorCopy);
  expect(document.activeElement).toBe(alert);
  expect(form.getAttribute("aria-describedby")).toBe(`company-create-error-${suffix}`);
  expect(input.value).toBe("Yeni şirket");
  expect(input.disabled).toBe(false);
  expect(host.querySelector('.dataset-list .connection-error')).toBeNull();
  await submit(form);
  expect(writes).toHaveBeenCalledTimes(2);
  expect(host.querySelector("#company-panel-sidebar")).toBeNull();
  expect(host.querySelector(".topbar .crumb")?.textContent).toContain("Yeni şirket");
  expect(host.textContent).toContain("Yeni şirket projeleri");
  expect(host.textContent).not.toContain("Rapor görünümü");
});

it("focuses the mobile panel's unique error and recovers", async () => {
  let count = 0;
  const { host, panel, input, form } = await setup(() => ++count === 1 ? Promise.resolve(json({}, 503)) : Promise.resolve(created()), true);
  await submit(form);
  const alert = panel.querySelector('[role="alert"]');
  expect(alert?.id).toBe("company-create-error-mobile");
  expect(alert?.textContent).toBe(errorCopy);
  expect(document.activeElement).toBe(alert);
  expect(input.value).toBe("Yeni şirket");
  await submit(form);
  expect(host.querySelector("#company-panel-mobile")).toBeNull();
  expect(host.querySelector(".topbar .crumb")?.textContent).toContain("Yeni şirket");
  expect(host.textContent).toContain("Yeni şirket projeleri");
});

it("locks company controls and prevents duplicate submissions across both panels", async () => {
  let complete!: (value: Response) => void;
  const pending = new Promise<Response>((resolve) => { complete = resolve; });
  const { host, form, panel, writes } = await setup(() => pending);
  await act(async () => {
    form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    host.querySelector("#company-panel-mobile form")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  });
  expect(writes).toHaveBeenCalledTimes(1);
  expect(form.getAttribute("aria-busy")).toBe("true");
  for (const control of panel.querySelectorAll<HTMLInputElement | HTMLButtonElement>("input,button")) expect(control.disabled).toBe(true);
  complete(created());
  await settle();
});

it.each([true, false])("does not change context when a closed panel's response arrives (success=%s)", async (success) => {
  let complete!: (value: Response) => void;
  const pending = new Promise<Response>((resolve) => { complete = resolve; });
  const { host, form } = await setup(() => pending);
  await submit(form);
  await act(async () => document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })));
  complete(success ? created() : json({}, 503));
  await settle();
  expect(host.querySelector(".topbar .crumb")?.textContent).toContain("Şirket seçin");
  expect(host.textContent).toContain("Rapor görünümü");
  const home = Array.from(host.querySelectorAll<HTMLButtonElement>(".nav-item")).find((button) => button.textContent?.includes("Ana sayfa"))!;
  await act(async () => home.click());
  expect(host.querySelector('.dataset-list .connection-error')).toBeNull();
  expect(host.querySelector("#company-panel-sidebar")).toBeNull();
});

it("clears the old panel error on reopening while preserving the draft name", async () => {
  const { host, form, trigger } = await setup(() => Promise.resolve(json({}, 503)));
  await submit(form);
  expect(host.querySelector('#company-panel-sidebar [role="alert"]')).not.toBeNull();
  await act(async () => document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })));
  await act(async () => trigger.click());
  expect(host.querySelector('#company-panel-sidebar [role="alert"]')).toBeNull();
  expect(host.querySelector<HTMLInputElement>("#company-name-sidebar")?.value).toBe("Yeni şirket");
});
