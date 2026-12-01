// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ReviewQueue } from "./DataHubReview";

const initialReviews = [
  { id: "review_1", subject_ref: "dataset_1:cleaning-plan", state: "PENDING", detail: { title: "Satış temizleme planı", reason: "Eksik değerler kontrol edilmeli.", source_name: "Satışlar.csv" } },
  { id: "review_2", subject_ref: "dataset_2:table-candidate", state: "PENDING", detail: { title: "Müşteri tablosu", reason: "Tablo yapısı doğrulanmalı.", source_name: "Müşteriler.xlsx" } },
];

async function flushEffects() {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

describe("ReviewQueue refresh recovery", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("aborts the active project review request when its scope changes or unmounts", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const reviewSignals = new Map<string, AbortSignal>();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const match = String(input).match(/\/projects\/(project_[12])\/reviews$/);
      if (!match) return Promise.resolve(new Response(JSON.stringify({ detail: "Not found" }), { status: 404 }));
      const projectId = match[1];
      const signal = init?.signal;
      if (signal) reviewSignals.set(projectId, signal);
      return new Promise<Response>((_resolve, reject) => signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
    }));
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => {
      root.render(<ReviewQueue onReturnToDataHub={() => undefined} workspaceId="workspace_1" projectId="project_1" />);
    });
    await flushEffects();
    expect(reviewSignals.get("project_1")?.aborted).toBe(false);

    await act(async () => {
      root.render(<ReviewQueue onReturnToDataHub={() => undefined} workspaceId="workspace_1" projectId="project_2" />);
    });
    await flushEffects();
    expect(reviewSignals.get("project_1")?.aborted).toBe(true);
    expect(reviewSignals.get("project_2")?.aborted).toBe(false);

    await act(async () => root.unmount());
    expect(reviewSignals.get("project_2")?.aborted).toBe(true);
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("preserves the last successful list and selection when a refresh fails", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    let reviewRequests = 0;
    let rejectRefresh: (() => void) | undefined;
    const fetcher = vi.fn((input: RequestInfo | URL) => {
      const path = String(input);
      if (!path.endsWith("/reviews")) return Promise.resolve(new Response(JSON.stringify({ detail: "Not found" }), { status: 404 }));
      reviewRequests += 1;
      if (reviewRequests === 2) {
        return new Promise<Response>((_resolve, reject) => {
          rejectRefresh = () => reject(new Error("temporary connection failure"));
        });
      }
      const items = reviewRequests === 1
        ? initialReviews
        : initialReviews.map((item) => item.id === "review_2" ? { ...item, detail: { ...item.detail, reason: "Güncel tablo yapısı doğrulanmalı." } } : item);
      return Promise.resolve(new Response(JSON.stringify({ items }), { status: 200, headers: { "Content-Type": "application/json" } }));
    });
    vi.stubGlobal("fetch", fetcher);
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => {
      root.render(<ReviewQueue onReturnToDataHub={() => undefined} workspaceId="workspace_1" projectId="project_1" />);
    });
    await flushEffects();

    const reviewCards = host.querySelectorAll<HTMLButtonElement>(".review-card");
    await act(async () => reviewCards[1]?.click());
    expect(host.querySelector(".review-detail h2")?.textContent).toBe("Müşteri tablosu");

    await act(async () => host.querySelector<HTMLButtonElement>('[aria-label="Kararları yenile"]')?.click());
    expect(host.querySelectorAll(".review-card")).toHaveLength(2);
    expect(host.querySelector(".review-detail h2")?.textContent).toBe("Müşteri tablosu");
    expect(host.querySelector(".review-list")?.getAttribute("aria-busy")).toBe("true");

    await act(async () => {
      rejectRefresh?.();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });

    expect(host.textContent).toContain("Kararlar yenilenemedi");
    expect(host.textContent).toContain("Son başarılı liste ve seçiminiz korunuyor.");
    expect(host.querySelectorAll(".review-card")).toHaveLength(2);
    expect(host.querySelector(".review-detail h2")?.textContent).toBe("Müşteri tablosu");

    await act(async () => host.querySelector<HTMLButtonElement>(".review-refresh-warning button")?.click());
    await flushEffects();

    expect(reviewRequests).toBe(3);
    expect(host.textContent).not.toContain("Kararlar yenilenemedi");
    expect(host.textContent).toContain("Güncel tablo yapısı doğrulanmalı.");
    expect(host.querySelector(".review-detail h2")?.textContent).toBe("Müşteri tablosu");

    await act(async () => root.unmount());
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("keeps a newer same-project review list when an aborted refresh resolves late", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    let listRequests = 0;
    let staleRefreshSignal: AbortSignal | undefined;
    let resolveStaleRefresh: ((response: Response) => void) | undefined;
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/projects/project_1/reviews")) {
        listRequests += 1;
        if (listRequests === 1) return Promise.resolve(new Response(JSON.stringify({ items: initialReviews }), { status: 200 }));
        if (listRequests === 2) {
          staleRefreshSignal = init?.signal ?? undefined;
          return new Promise<Response>((resolve) => { resolveStaleRefresh = resolve; });
        }
        return Promise.resolve(new Response(JSON.stringify({ items: [initialReviews[1]] }), { status: 200 }));
      }
      if (url.endsWith("/reviews/review_1/decisions") && init?.method === "POST") {
        return Promise.resolve(new Response(JSON.stringify({ id: "decision_1", decision: "APPROVE", actor_id: "user_1", job_state: "QUEUED" }), { status: 201 }));
      }
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => root.render(<ReviewQueue onReturnToDataHub={() => undefined} workspaceId="workspace_1" projectId="project_1" />));
    await flushEffects();

    await act(async () => host.querySelector<HTMLButtonElement>('[aria-label="Kararları yenile"]')?.click());
    expect(staleRefreshSignal?.aborted).toBe(false);
    expect(host.querySelector(".review-list")?.getAttribute("aria-busy")).toBe("true");

    await act(async () => host.querySelector<HTMLButtonElement>(".review-action-bar .ui-button")?.click());
    await flushEffects();
    expect(listRequests).toBe(3);
    expect(staleRefreshSignal?.aborted).toBe(true);
    expect(host.querySelector(".review-detail h2")?.textContent).toBe("Müşteri tablosu");

    await act(async () => {
      resolveStaleRefresh?.(new Response(JSON.stringify({ items: [{ id: "review_stale", subject_ref: "dataset_stale:cleaning-plan", state: "PENDING", detail: { title: "Eski karar listesi", reason: "Bu yanıt geç döndü." } }] }), { status: 200 }));
      await Promise.resolve();
    });
    expect(host.querySelector(".review-detail h2")?.textContent).toBe("Müşteri tablosu");
    expect(host.textContent).not.toContain("Eski karar listesi");

    await act(async () => root.unmount());
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("ignores stale decision responses after the selected review or project changes", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const decisionResolvers = new Map<string, (response: Response) => void>();
    let projectTwoLists = 0;
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const decisionMatch = url.match(/\/reviews\/(review_[123])\/decisions$/);
      if (decisionMatch && init?.method === "POST") return new Promise<Response>((resolve) => decisionResolvers.set(decisionMatch[1], resolve));
      if (url.endsWith("/projects/project_1/reviews")) return Promise.resolve(new Response(JSON.stringify({ items: initialReviews }), { status: 200 }));
      if (url.endsWith("/projects/project_2/reviews")) {
        projectTwoLists += 1;
        const items = projectTwoLists === 1
          ? [{ id: "review_3", subject_ref: "dataset_3:cleaning-plan", state: "PENDING", detail: { title: "Stok temizleme planı", reason: "Aykırı değerler kontrol edilmeli.", source_name: "Stok.csv" } }]
          : [];
        return Promise.resolve(new Response(JSON.stringify({ items }), { status: 200 }));
      }
      return Promise.resolve(new Response(JSON.stringify({ detail: `Unexpected request: ${url}` }), { status: 404 }));
    }));
    const host = document.createElement("div");
    const root = createRoot(host);
    const renderQueue = (projectId: string) => <ReviewQueue onReturnToDataHub={() => undefined} workspaceId="workspace_1" projectId={projectId} />;
    const approve = async () => {
      await act(async () => host.querySelector<HTMLButtonElement>(".review-action-bar .ui-button")?.click());
      await Promise.resolve();
    };

    await act(async () => root.render(renderQueue("project_1")));
    await flushEffects();

    await approve();
    expect(decisionResolvers.has("review_1")).toBe(true);
    await act(async () => host.querySelectorAll<HTMLButtonElement>(".review-card")[1]?.click());
    expect(host.querySelector(".review-detail h2")?.textContent).toBe("Müşteri tablosu");
    await act(async () => {
      decisionResolvers.get("review_1")?.(new Response(JSON.stringify({ id: "decision_1", decision: "APPROVE", actor_id: "user_1", job_state: "QUEUED" }), { status: 201 }));
      await Promise.resolve();
    });
    expect(host.textContent).not.toContain("Öneri onaylandı");

    await approve();
    expect(decisionResolvers.has("review_2")).toBe(true);
    await act(async () => root.render(renderQueue("project_2")));
    await flushEffects();
    expect(host.querySelector(".review-detail h2")?.textContent).toBe("Stok temizleme planı");
    await act(async () => {
      decisionResolvers.get("review_2")?.(new Response(JSON.stringify({ detail: "Eski karar hatası" }), { status: 500 }));
      await Promise.resolve();
    });
    expect(host.textContent).not.toContain("Eski karar hatası");

    await approve();
    expect(decisionResolvers.has("review_3")).toBe(true);
    await act(async () => {
      decisionResolvers.get("review_3")?.(new Response(JSON.stringify({ id: "decision_3", decision: "APPROVE", actor_id: "user_1", job_state: "QUEUED" }), { status: 201 }));
      await Promise.resolve();
    });
    await flushEffects();
    expect(host.textContent).toContain("Öneri onaylandı. Kaynak veri korunarak temiz sürüm oluşturuldu.");
    expect(host.textContent).toContain("Bu proje için bekleyen karar yok");

    await act(async () => root.unmount());
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });
});
