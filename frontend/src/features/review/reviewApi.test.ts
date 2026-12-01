import { describe, expect, it, vi } from "vitest";
import { listPendingReviews, listProjectPendingReviews, submitReviewDecision } from "./reviewApi";

describe("review API", () => {
  it("loads only pending review items for the active workspace", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [{ id: "rev_1", subject_ref: "version_1:amount", state: "PENDING" }] }), { status: 200 }));
    const controller = new AbortController();

    await expect(listPendingReviews("workspace_1", fetcher, controller.signal)).resolves.toEqual([{ id: "rev_1", subjectRef: "version_1:amount", state: "PENDING", detail: {} }]);
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/workspace_1/reviews", { signal: controller.signal });
  });

  it("loads pending reviews from the selected project scope", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [] }), { status: 200 }));

    await expect(listProjectPendingReviews("workspace_1", "project_1", fetcher)).resolves.toEqual([]);
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/workspace_1/projects/project_1/reviews");
  });

  it("coalesces callers that share a signal and isolates a new request scope", async () => {
    const fetcher = vi.fn(async () => new Response(JSON.stringify({ items: [] }), { status: 200 }));
    const firstController = new AbortController();
    const secondController = new AbortController();

    await Promise.all([
      listProjectPendingReviews("ws", "project", fetcher, firstController.signal),
      listProjectPendingReviews("ws", "project", fetcher, firstController.signal),
      listProjectPendingReviews("ws", "project", fetcher, secondController.signal),
    ]);

    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(fetcher).toHaveBeenNthCalledWith(1, "/api/workspaces/ws/projects/project/reviews", { signal: firstController.signal });
    expect(fetcher).toHaveBeenNthCalledWith(2, "/api/workspaces/ws/projects/project/reviews", { signal: secondController.signal });
  });

  it("submits a review decision with an authenticated bearer token and no actor payload", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "rdec_1", decision: "APPROVE", actor_id: "user_1", job_state: "RUNNING" }), { status: 200 }));

    await expect(submitReviewDecision("rev_1", "APPROVE", {}, "review-token", fetcher)).resolves.toMatchObject({ decision: "APPROVE", actorId: "user_1" });
    expect(fetcher).toHaveBeenCalledWith("/api/reviews/rev_1/decisions", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: "Bearer review-token" },
      body: JSON.stringify({ decision: "APPROVE", payload: {} }),
    });
  });
});
