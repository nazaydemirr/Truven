// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { NewAnalysis } from "./NewAnalysis";

async function flushEffects() {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

describe("New Analysis import lifecycle", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("aborts import polling when its project changes and on unmount", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const pollingSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const startMatch = url.match(/\/projects\/(project_[12])\/imports\/jobs$/);
      if (startMatch && init?.method === "POST") {
        const suffix = startMatch[1].slice(-1);
        return Promise.resolve(new Response(JSON.stringify({ id: `job_import_${suffix}`, state: "QUEUED", current_step: "import-uploaded" }), { status: 202 }));
      }
      const pollMatch = url.match(/\/projects\/(project_[12])\/imports\/jobs\/job_import_[12]$/);
      if (pollMatch) {
        const projectId = pollMatch[1];
        const signal = init?.signal;
        if (signal) pollingSignals.set(projectId, signal);
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
      }
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const host = document.createElement("div");
    const root = createRoot(host);
    const renderAnalysis = (projectId: string) => <NewAnalysis workspaceId="workspace_1" projectId={projectId} projectName={`Proje ${projectId.slice(-1)}`} />;
    const addFile = async (name: string) => {
      const input = host.querySelector<HTMLInputElement>('input[type="file"]');
      Object.defineProperty(input, "files", { configurable: true, value: [new File(["id,value\n1,10"], name, { type: "text/csv" })] });
      await act(async () => input?.dispatchEvent(new Event("change", { bubbles: true })));
      await flushEffects();
    };

    await act(async () => root.render(renderAnalysis("project_1")));
    await flushEffects();
    await addFile("birinci.csv");
    expect(pollingSignals.get("project_1")?.aborted).toBe(false);

    await act(async () => root.render(renderAnalysis("project_2")));
    await flushEffects();
    expect(pollingSignals.get("project_1")?.aborted).toBe(true);
    expect(host.textContent).not.toContain("birinci.csv");
    expect(host.textContent).not.toContain("İçe aktarma tamamlanamadı");

    await addFile("ikinci.csv");
    expect(pollingSignals.get("project_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(pollingSignals.get("project_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });
});
