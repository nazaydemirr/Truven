import { describe, expect, it, vi } from "vitest";
import { cancelProjectJob, jobScope, listProjectJobs, retryProjectJob } from "./jobApi";

describe("project job API", () => {
  it("maps project workflow jobs into frontend state", async () => {
    const snapshot = await listProjectJobs("ws_1", "prj_1", async () => new Response(JSON.stringify({
      items: [{
        id: "job_1",
        state: "RUNNING",
        current_step: "agentic-analysis",
        dataset_version_ids: ["dsv_1"],
        has_checkpoint: true,
        failure_code: null,
        created_at: "2026-10-12T09:00:00Z",
        parent_job_id: "job_project",
        job_group_id: "job_project",
        retryable: true,
      }],
      queue: { queued_count: 2, running_count: 1, oldest_queued_at: "2026-10-12T08:58:00Z" },
    }), { status: 200 }));

    expect(snapshot.items[0]).toMatchObject({
      id: "job_1",
      state: "RUNNING",
      currentStep: "agentic-analysis",
      scope: "source",
      datasetVersionIds: ["dsv_1"],
      checkpointSaved: true,
      createdAt: "2026-10-12T09:00:00Z",
      parentJobId: "job_project",
      jobGroupId: "job_project",
      retryable: true,
    });
    expect(snapshot.queue).toEqual({ queuedCount: 2, runningCount: 1, oldestQueuedAt: "2026-10-12T08:58:00Z" });
  });

  it("keeps older API responses usable with an empty queue summary", async () => {
    const snapshot = await listProjectJobs("ws_1", "prj_1", async () => new Response(JSON.stringify({ items: [] }), { status: 200 }));

    expect(snapshot).toEqual({ items: [], queue: { queuedCount: 0, runningCount: 0 } });
  });

  it("forwards an abort signal to project job listing", async () => {
    const fetcher = vi.fn(async () => new Response(JSON.stringify({ items: [] }), { status: 200 }));
    const controller = new AbortController();

    await listProjectJobs("ws_1", "prj_1", fetcher, controller.signal);

    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/jobs", { signal: controller.signal });
  });

  it("classifies project-wide and source-level analysis jobs for grouping", () => {
    expect(jobScope("project-analysis-sources")).toBe("project");
    expect(jobScope("analysis-tools")).toBe("source");
    expect(jobScope("agentic-analysis")).toBe("source");
    expect(jobScope("cleaning-apply")).toBe("source");
    expect(jobScope("cleaning-plan-review", "job_project")).toBe("source");
    expect(jobScope("cleaning-plan-review")).toBe("source");
  });

  it("requests project-scoped cancellation without pretending the job already stopped", async () => {
    const fetcher = async () => new Response(JSON.stringify({ id: "job_1", state: "RUNNING", cancel_requested: true }), { status: 202 });

    await expect(cancelProjectJob("ws_1", "prj_1", "job_1", fetcher)).resolves.toEqual({ id: "job_1", state: "RUNNING", cancelRequested: true });
  });

  it("surfaces a backend cancellation error", async () => {
    const fetcher = async () => new Response(JSON.stringify({ detail: "Completed jobs cannot be cancelled" }), { status: 409 });

    await expect(cancelProjectJob("ws_1", "prj_1", "job_done", fetcher)).rejects.toThrow("Completed jobs cannot be cancelled");
  });

  it("requeues a retryable job through the project-scoped command", async () => {
    const fetcher = vi.fn(async () => new Response(JSON.stringify({ id: "job_1", state: "QUEUED", retry_count: 1 }), { status: 202 }));

    await expect(retryProjectJob("ws_1", "prj_1", "job_1", fetcher)).resolves.toEqual({ id: "job_1", state: "QUEUED", retryCount: 1 });
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/jobs/job_1/retry", { method: "POST" });
  });
});
