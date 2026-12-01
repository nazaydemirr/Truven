import { describe, expect, it, vi } from "vitest";
import { getImportJob, startImportJob, submitImport } from "./importApi";

describe("submitImport", () => {
  it("sends the selected file to the import endpoint and returns job state", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({
      dataset: { id: "dataset_123", name: "satış.csv", rows: [{ id: "c1" }] },
      dataset_version_id: "version_123",
      job: { state: "WAITING_FOR_REVIEW" },
    }), { status: 200 }));
    const file = new File(["id,sales\n1,20"], "satış.csv", { type: "text/csv" });

    const result = await submitImport(file, fetcher);

    expect(fetcher).toHaveBeenCalledWith("/api/imports", expect.objectContaining({ method: "POST" }));
    expect(result[0].state).toBe("WAITING_FOR_REVIEW");
    expect(result[0].datasetVersionId).toBe("version_123");
    expect(result[0].datasetName).toBe("satış.csv");
    expect(result[0].rowCount).toBe(1);
  });

  it("includes the selected project in the import request", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({
      dataset: { id: "dataset_456", name: "stok.csv", rows: [] }, dataset_version_id: "version_456", job: { state: "COMPLETED" },
    }), { status: 200 }));

    await submitImport(new File(["sku,stock\nA,10"], "stok.csv"), fetcher, "project_123");

    expect(fetcher).toHaveBeenCalledWith("/api/imports?project_id=project_123", expect.objectContaining({ method: "POST" }));
  });

  it("shows a clear upload-limit error when a proxy returns an HTML 413 page", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response("<html><h1>413 Request Entity Too Large</h1></html>", {
      status: 413,
      headers: { "content-type": "text/html" },
    }));

    await expect(submitImport(new File(["image"], "yorum.png", { type: "image/png" }), fetcher)).rejects.toThrow(
      "Dosya yükleme sınırını aşıyor. En fazla 50 MB dosya seçin.",
    );
  });

  it("starts a project-scoped import job without waiting for parsing", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_import", state: "QUEUED", current_step: "import-uploaded" }), { status: 202 }));

    const result = await startImportJob("ws_1", "prj_1", new File(["id,sales\n1,20"], "satış.csv"), fetcher);

    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/imports/jobs", expect.objectContaining({ method: "POST" }));
    expect(result).toEqual({ jobId: "job_import", state: "QUEUED", currentStep: "import-uploaded" });
  });

  it("maps the completed import job to lightweight submissions", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({
      id: "job_import",
      state: "COMPLETED",
      current_step: "import-complete",
      result: { submissions: [{ state: "COMPLETED", dataset_id: "dataset_1", dataset_version_id: "version_1", dataset_name: "satış", row_count: 2 }] },
    }), { status: 200 }));
    const controller = new AbortController();

    const result = await getImportJob("ws_1", "prj_1", "job_import", fetcher, controller.signal);

    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/imports/jobs/job_import", { signal: controller.signal });
    expect(result.result?.submissions[0]).toEqual({ state: "COMPLETED", datasetId: "dataset_1", datasetVersionId: "version_1", datasetName: "satış", rowCount: 2 });
  });
});
