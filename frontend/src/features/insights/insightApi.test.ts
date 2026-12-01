import { describe, expect, it, vi } from "vitest";
import { getAIExplanationJob, getAskAIJob, listProjectInsights, startAIExplanationJob, startAskAIJob } from "./insightApi";

describe("project insight listing", () => {
  it("coalesces callers that share a signal and isolates a new request scope", async () => {
    const fetcher = vi.fn(async () => new Response(JSON.stringify({ items: [] }), { status: 200 }));
    const firstController = new AbortController();
    const secondController = new AbortController();

    await Promise.all([
      listProjectInsights("ws", "project", fetcher, firstController.signal),
      listProjectInsights("ws", "project", fetcher, firstController.signal),
      listProjectInsights("ws", "project", fetcher, secondController.signal),
    ]);

    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(fetcher).toHaveBeenNthCalledWith(1, "/api/workspaces/ws/projects/project/insights", { signal: firstController.signal });
    expect(fetcher).toHaveBeenNthCalledWith(2, "/api/workspaces/ws/projects/project/insights", { signal: secondController.signal });
  });
});

describe("AI explanation jobs", () => {
  it("starts and polls an explanation inside the selected project", async () => {
    const startFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_explanation", state: "QUEUED", current_step: "ai-explanation-planning" }), { status: 202 }));

    await expect(startAIExplanationJob("ws", "project", "insight_1", startFetcher)).resolves.toEqual({ jobId: "job_explanation", state: "QUEUED", currentStep: "ai-explanation-planning" });
    expect(startFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/insights/insight_1/ai-explanations/jobs", { method: "POST" });

    const explanation = { id: "aiexp_1", state: "completed", content: { summary: "Özet", evidence: "Kanıt", limitations: ["Sınır"], next_check: "Kontrol et", action_reason: "Neden" }, error_code: null, created_at: "2026-10-15T10:00:00Z", completed_at: "2026-10-15T10:00:01Z" };
    const resultFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_explanation", state: "COMPLETED", current_step: "ai-explanation-complete", result: explanation }), { status: 200 }));

    await expect(getAIExplanationJob("ws", "project", "insight_1", "job_explanation", resultFetcher)).resolves.toEqual({
      jobId: "job_explanation",
      state: "COMPLETED",
      currentStep: "ai-explanation-complete",
      result: { id: "aiexp_1", state: "completed", content: explanation.content, errorCode: null, createdAt: "2026-10-15T10:00:00Z", completedAt: "2026-10-15T10:00:01Z" },
    });
    expect(resultFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/insights/insight_1/ai-explanations/jobs/job_explanation");
  });
});

describe("Ask AI jobs", () => {
  it("validates, starts, and polls a project-scoped evidence question", async () => {
    const startFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_question", state: "QUEUED", current_step: "ask-ai-planning" }), { status: 202 }));

    await expect(startAskAIJob("ws", "project", "İlk neyi kontrol etmeliyim?", "insight_1", startFetcher)).resolves.toEqual({ jobId: "job_question", state: "QUEUED", currentStep: "ask-ai-planning" });
    expect(startFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/ask-ai/jobs", expect.objectContaining({ method: "POST", body: JSON.stringify({ question: "İlk neyi kontrol etmeliyim?", insight_ids: ["insight_1"] }) }));

    const answer = { id: "aiexp_question", state: "completed", content: { summary: "Özet", evidence: "Kanıt", limitations: ["Sınır"], next_check: "Kontrol et", action_reason: "Neden" }, error_code: null, created_at: "2026-10-16T10:00:00Z", completed_at: "2026-10-16T10:00:01Z" };
    const resultFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_question", state: "COMPLETED", current_step: "ask-ai-complete", result: answer }), { status: 200 }));

    await expect(getAskAIJob("ws", "project", "job_question", resultFetcher)).resolves.toEqual({
      jobId: "job_question",
      state: "COMPLETED",
      currentStep: "ask-ai-complete",
      result: { id: "aiexp_question", state: "completed", content: answer.content, errorCode: null, createdAt: "2026-10-16T10:00:00Z", completedAt: "2026-10-16T10:00:01Z" },
    });
    expect(resultFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/ask-ai/jobs/job_question");
  });
});
