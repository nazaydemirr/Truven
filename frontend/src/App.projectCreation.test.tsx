// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, expect, it, vi } from "vitest";
import App from "./App";

vi.mock("./features/review/DataHubReview", () => ({ DataHub: () => <p>Veri ve analiz görünümü</p>, ReviewQueue: () => null }));

const mounted: { root: Root; host: HTMLDivElement }[] = [];
const errorCopy = "Proje oluşturulamadı. Bilgileriniz korundu. Lütfen tekrar deneyin.";
const response = (payload: unknown, status = 200) => new Response(JSON.stringify(payload), { status });
const created = () => response({ id: "project_new", name: "Satış analizi", objective: "Geliri incele", status: "ACTIVE", created_at: "2026-10-28T09:00:00Z" }, 201);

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

async function chooseCompany(host: HTMLElement, name: string) {
  await act(async () => host.querySelector<HTMLButtonElement>(".workspace-switch")!.click());
  const option = Array.from(host.querySelectorAll<HTMLButtonElement>("#company-panel-sidebar .company-option > button:first-child"))
    .find((button) => button.textContent?.includes(name));
  expect(option).toBeDefined();
  await act(async () => option!.click());
  await settle();
}

async function setup(post: () => Promise<Response>) {
  (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  const writes = vi.fn(post);
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (init?.method === "POST" && path.endsWith("/projects")) return writes();
    if (path.endsWith("/companies")) return response({ items: [
      { id: "company_1", name: "Birinci şirket", project_count: 0 },
      { id: "company_2", name: "İkinci şirket", project_count: 0 },
    ] });
    return response({ items: [] });
  }));
  const host = document.createElement("div");
  document.body.appendChild(host);
  const root = createRoot(host);
  mounted.push({ host, root });
  await act(async () => root.render(<App />));
  await settle();
  await chooseCompany(host, "Birinci şirket");
  await act(async () => host.querySelector<HTMLButtonElement>(".create-project-button")!.click());
  for (const [id, value] of [["project-name-home", "Satış analizi"], ["project-objective-home", "Geliri incele"]]) {
    const input = host.querySelector<HTMLInputElement>(`#${id}`)!;
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(input, value);
      input.dispatchEvent(new Event("input", { bubbles: true }));
    });
  }
  return { host, writes, form: host.querySelector<HTMLFormElement>(".project-create-inline")! };
}

async function submit(form: HTMLFormElement) {
  await act(async () => { form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })); });
  await settle();
}

it.each([
  ["HTTP failure", () => Promise.resolve(response({ detail: "Unavailable" }, 503))],
  ["network failure", () => Promise.reject(new TypeError("Failed to fetch"))],
  ["non-JSON failure", () => Promise.resolve(new Response("Bad gateway", { status: 502 }))],
] as const)("preserves the form and recovers after %s", async (_kind, fail) => {
  let attempts = 0;
  const { host, writes, form } = await setup(() => ++attempts === 1 ? fail() : Promise.resolve(created()));
  await submit(form);
  const alert = host.querySelector<HTMLElement>("#project-create-error");
  expect(alert?.textContent).toBe(errorCopy);
  expect(alert?.getAttribute("role")).toBe("alert");
  expect(document.activeElement).toBe(alert);
  expect(form.getAttribute("aria-describedby")).toBe("project-create-error");
  expect(host.querySelector<HTMLInputElement>("#project-name-home")?.value).toBe("Satış analizi");
  expect(host.querySelector<HTMLInputElement>("#project-objective-home")?.value).toBe("Geliri incele");
  expect(form.querySelector<HTMLButtonElement>('[type="submit"]')?.disabled).toBe(false);
  await submit(form);
  expect(writes).toHaveBeenCalledTimes(2);
  expect(host.querySelector(".project-create-inline")).toBeNull();
  expect(host.querySelector(".project-selector-trigger strong")?.textContent).toBe("Satış analizi");
  expect(host.textContent).toContain("Veri ve analiz görünümü");
});

it("locks controls and prevents duplicate synchronous submissions", async () => {
  let complete!: (value: Response) => void;
  const pending = new Promise<Response>((resolve) => { complete = resolve; });
  const { form, writes } = await setup(() => pending);
  await act(async () => {
    form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  });
  expect(writes).toHaveBeenCalledTimes(1);
  expect(form.getAttribute("aria-busy")).toBe("true");
  for (const control of form.querySelectorAll<HTMLInputElement | HTMLButtonElement>("input, button")) {
    expect(control.disabled).toBe(true);
  }
  complete(created());
  await settle();
});

it.each([true, false])("ignores an old company's late response (success=%s)", async (success) => {
  let complete!: (value: Response) => void;
  const pending = new Promise<Response>((resolve) => { complete = resolve; });
  const { host, form } = await setup(() => pending);
  await submit(form);
  await chooseCompany(host, "İkinci şirket");
  complete(success ? created() : response({ detail: "Unavailable" }, 503));
  await settle();
  await settle();
  expect(host.querySelector(".project-selector-trigger strong")?.textContent).toBe("Proje seçin");
  expect(host.querySelector("#project-create-error")).toBeNull();
  expect(host.querySelector(".topbar .crumb")?.textContent).toContain("İkinci şirket");
  expect(host.textContent).not.toContain("Veri ve analiz görünümü");
});

it("clears an old error when the form is reopened", async () => {
  const { host, form } = await setup(() => Promise.resolve(response({ detail: "Unavailable" }, 503)));
  await submit(form);
  expect(host.querySelector("#project-create-error")).not.toBeNull();
  const cancel = Array.from(form.querySelectorAll("button")).find((button) => button.textContent === "Vazgeç")!;
  await act(async () => cancel.click());
  await act(async () => host.querySelector<HTMLButtonElement>(".create-project-button")!.click());
  expect(host.querySelector("#project-create-error")).toBeNull();
  expect(host.querySelector<HTMLInputElement>("#project-name-home")?.value).toBe("Satış analizi");
});
