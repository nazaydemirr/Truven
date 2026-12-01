import { describe, expect, it, vi } from "vitest";
import { fetchQuality } from "./qualityApi";

describe("fetchQuality", () => {
  it("reads persisted profile and reason-coded issues for the selected dataset version", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({
      profile: { row_count: 2, columns: [{ name: "customer_id" }] },
      quality_issues: [{ row: 2, column: null, type: "duplicate", action: "review", reason_code: "DUPLICATE_RECORD" }],
    }), { status: 200 }));

    const result = await fetchQuality("version_123", fetcher);

    expect(fetcher).toHaveBeenCalledWith("/api/dataset-versions/version_123/quality");
    expect(result.profile.row_count).toBe(2);
    expect(result.qualityIssues[0].reasonCode).toBe("DUPLICATE_RECORD");
  });

  it("forwards an optional abort signal to the quality request", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ profile: { row_count: 0, columns: [] }, quality_issues: [] }), { status: 200 }));
    const controller = new AbortController();

    await expect(fetchQuality("version_123", fetcher, controller.signal)).resolves.toMatchObject({ profile: { row_count: 0 }, qualityIssues: [] });
    expect(fetcher).toHaveBeenCalledWith("/api/dataset-versions/version_123/quality", { signal: controller.signal });
  });
});
