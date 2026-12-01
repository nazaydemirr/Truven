import { describe, expect, it, vi } from "vitest";
import { createAgenticInsightDraft, createForecastInsightDraft, createProjectSourceCleanOutputExport, createProjectSourceGroupOutputExport, getAgenticChartPlan, getAgenticChartViewRequestJob, getAgenticSuggestedQuestionsJob, getDataUnderstandingJob, getLatestProjectAllSourceAnalysisResult, getNaturalLanguageFilterPreviewJob, getProjectAllSourceAnalysisResult, getProjectAnalysisPlanJob, getProjectAnalysisResult, getProjectCleaningPlanApplyJob, getProjectCleaningPlanJob, getProjectCleaningSummary, getProjectDatasetPreview, getProjectForecast, getProjectMasterDatasetPlanJob, getProjectSourceCleanOutputExportJob, getProjectSourceGroupOutputExportJob, getProjectTableCandidatePreview, listProjectAllSourceAnalysisHistory, listProjectDatasets, listProjectSourceInventory, previewProjectSourceCleanOutput, previewProjectSourceGroupOutput, publishAgenticInsight, publishForecastInsight, requestAgenticChartView, runProjectAgenticAnalysis, runProjectAllSourceAgenticAnalysis, startAgenticChartViewRequestJob, startAgenticSuggestedQuestionsJob, startDataUnderstandingJob, startNaturalLanguageFilterPreviewJob, startProjectAgenticAnalysisJob, startProjectAllSourceAgenticAnalysisJob, startProjectAnalysisPlanJob, startProjectCleaningPlanApplyJob, startProjectCleaningPlanJob, startProjectMasterDatasetPlanJob, startProjectSourceCleanOutputExportJob, startProjectSourceGroupOutputExportJob, submitCleaningPlanForReview } from "./projectDatasetApi";

describe("project dataset API", () => {
  it("loads only the datasets that belong to the selected project", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({
      items: [{ id: "ds_sales", name: "sales.csv", raw_version_id: "version_sales" }, { id: "ds_stock", name: "stock.csv", raw_version_id: "version_stock" }],
    }), { status: 200 }));

    await expect(listProjectDatasets("workspace_1", "project_1", fetcher)).resolves.toEqual([
      { id: "ds_sales", name: "sales.csv", rawVersionId: "version_sales" },
      { id: "ds_stock", name: "stock.csv", rawVersionId: "version_stock" },
    ]);
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/workspace_1/projects/project_1/datasets");
  });

  it("forwards an optional abort signal to the project dataset request", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [] }), { status: 200 }));
    const controller = new AbortController();

    await expect(listProjectDatasets("workspace_1", "project_1", fetcher, controller.signal)).resolves.toEqual([]);
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/workspace_1/projects/project_1/datasets", { signal: controller.signal });
  });

  it("forwards an optional abort signal to the dataset preview request", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ dataset_id: "dataset_1", columns: [], rows: [], row_count: 0 }), { status: 200 }));
    const controller = new AbortController();

    await expect(getProjectDatasetPreview("workspace_1", "project_1", "dataset_1", fetcher, controller.signal)).resolves.toEqual({ datasetId: "dataset_1", columns: [], rows: [], rowCount: 0 });
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/workspace_1/projects/project_1/datasets/dataset_1/preview", { signal: controller.signal });
  });

  it("forwards an optional abort signal to the cleaning summary request", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ state: "PENDING", raw_version_id: "version_1", raw_row_count: 0, clean_row_count: null, changes: [], plan_steps: [] }), { status: 200 }));
    const controller = new AbortController();

    await expect(getProjectCleaningSummary("workspace_1", "project_1", "dataset_1", fetcher, controller.signal)).resolves.toEqual({ state: "PENDING", rawVersionId: "version_1", rawRowCount: 0, changes: [], planSteps: [] });
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/workspace_1/projects/project_1/datasets/dataset_1/cleaning-summary", { signal: controller.signal });
  });

  it("forwards an optional abort signal to the source clean output preview", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({
      name: "Yorumlar temiz çıktı",
      output_kind: "structured_rows",
      columns: ["comment"],
      rows: [{ comment: "İyi" }],
      row_count: 1,
      history: { source_name: "yorum.png", source_type: "IMAGE", output_kind_label: "Yapılandırılmış satırlar", raw_item_count: 1, clean_row_count: 1 },
      field_suggestions: { state: "READY", fields: ["comment"] },
    }), { status: 200 }));
    const controller = new AbortController();

    await expect(previewProjectSourceCleanOutput("workspace_1", "project_1", "source_1", fetcher, controller.signal)).resolves.toMatchObject({ name: "Yorumlar temiz çıktı", rowCount: 1 });
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/workspace_1/projects/project_1/datasets/source_1/source-clean-output", { signal: controller.signal });
  });

  it("forwards an optional abort signal to the source group output preview", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ source_type: "TABLE", source_count: 1, structured_source_count: 1, columns: ["sales"], rows: [{ sales: "120" }], row_count: 1, excluded: [] }), { status: 200 }));
    const controller = new AbortController();

    await expect(previewProjectSourceGroupOutput("workspace_1", "project_1", "TABLE", fetcher, controller.signal)).resolves.toMatchObject({ sourceType: "TABLE", sourceCount: 1, rowCount: 1 });
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/workspace_1/projects/project_1/source-groups/TABLE/structured-output", { signal: controller.signal });
  });

  it("forwards an optional abort signal to the table candidate preview", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ state: "READY", columns: ["sales"], rows: [{ sales: "120" }], candidate_index: 2, candidate_count: 3 }), { status: 200 }));
    const controller = new AbortController();

    await expect(getProjectTableCandidatePreview("workspace_1", "project_1", "source_1", 2, fetcher, controller.signal)).resolves.toMatchObject({ datasetId: "source_1", candidateIndex: 2, candidateCount: 3 });
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/workspace_1/projects/project_1/datasets/source_1/table-candidate/preview?candidate_index=2", { signal: controller.signal });
  });
});

it("keeps forecast insight draft and publication on the selected project analysis route", async () => {
  const draftFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ title: "Gelir tahmini", summary: "Özet", plain_language: { what_we_saw: "Gördük", why_it_matters: "Önemli", next_step: "Kontrol et" }, confidence: { score: 68, label: "Orta" }, evidence: { limitations: ["Kesin değil"] } }), { status: 200 }));
  const controller = new AbortController();
  await expect(createForecastInsightDraft("ws", "project", "job", draftFetcher, controller.signal)).resolves.toMatchObject({ title: "Gelir tahmini", plainLanguage: { nextStep: "Kontrol et" } });
  expect(draftFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/analysis/job/forecast-insight-draft", { method: "POST", signal: controller.signal });

  const publishFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "ins_forecast", reused: false }), { status: 201 }));
  await expect(publishForecastInsight("ws", "project", "job", publishFetcher)).resolves.toEqual({ id: "ins_forecast", reused: false });
  expect(publishFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/analysis/job/forecast-insight", { method: "POST" });
});

describe("listProjectSourceInventory", () => {
  it("maps only safe structural inventory metadata", async () => {
    const fetcher = async () => new Response(JSON.stringify({ items: [{ id: "image_1", name: "ekran", source_type: "IMAGE", readiness: "REVIEW_REQUIRED", readiness_reason: "OCR_REVIEW_REQUIRED", ocr_confidence: 84.39, summary: { item_count: 1, field_count: 0, quality_issue_count: 0 } }] }), { status: 200 });
    await expect(listProjectSourceInventory("workspace_1", "project_1", fetcher)).resolves.toEqual([{ id: "image_1", name: "ekran", sourceType: "IMAGE", readiness: "REVIEW_REQUIRED", readinessReason: "OCR_REVIEW_REQUIRED", ocrConfidence: 84.39, summary: { itemCount: 1, fieldCount: 0, qualityIssueCount: 0 } }]);
  });

  it("forwards an optional abort signal to the source inventory request", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [] }), { status: 200 }));
    const controller = new AbortController();

    await expect(listProjectSourceInventory("workspace_1", "project_1", fetcher, controller.signal)).resolves.toEqual([]);
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/workspace_1/projects/project_1/source-inventory", { signal: controller.signal });
  });
});

describe("source clean output exports", () => {
  it("creates a project-scoped Excel output for extracted source text", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "exp_1", name: "Yorumlar temiz çıktı", export_type: "XLSX" }), { status: 201 }));
    await expect(createProjectSourceCleanOutputExport("ws_1", "prj_1", "source_1", "XLSX", "Yorumlar temiz çıktı", fetcher)).resolves.toEqual({ id: "exp_1", name: "Yorumlar temiz çıktı", exportType: "XLSX" });
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/datasets/source_1/source-clean-output/exports/XLSX", expect.objectContaining({ method: "POST" }));
  });

  it("starts and polls extracted source text exports as a background job", async () => {
    const startFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_source_output", state: "QUEUED", current_step: "source-output-export-planning" }), { status: 202 }));
    await expect(startProjectSourceCleanOutputExportJob("ws_1", "prj_1", "source_1", "XLSX", "Yorumlar temiz çıktı", startFetcher)).resolves.toEqual({ jobId: "job_source_output", state: "QUEUED", currentStep: "source-output-export-planning" });
    expect(startFetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/datasets/source_1/source-clean-output/exports/XLSX/jobs", expect.objectContaining({ method: "POST", body: JSON.stringify({ name: "Yorumlar temiz çıktı" }) }));

    const resultFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_source_output", state: "COMPLETED", current_step: "source-output-export-complete", result: { id: "exp_1", name: "Yorumlar temiz çıktı", export_type: "XLSX" } }), { status: 200 }));
    const controller = new AbortController();
    await expect(getProjectSourceCleanOutputExportJob("ws_1", "prj_1", "source_1", "XLSX", "job_source_output", resultFetcher, controller.signal)).resolves.toMatchObject({ jobId: "job_source_output", state: "COMPLETED", result: { id: "exp_1", exportType: "XLSX" } });
    expect(resultFetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/datasets/source_1/source-clean-output/exports/XLSX/jobs/job_source_output", { signal: controller.signal });
  });

  it("starts and polls source group output exports as a background job", async () => {
    const syncFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "exp_group", name: "Görseller işlenebilir çıktı", export_type: "CSV" }), { status: 201 }));
    await expect(createProjectSourceGroupOutputExport("ws_1", "prj_1", "IMAGE", "CSV", "Görseller işlenebilir çıktı", syncFetcher)).resolves.toEqual({ id: "exp_group", name: "Görseller işlenebilir çıktı", exportType: "CSV" });
    expect(syncFetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/source-groups/IMAGE/structured-output/exports/CSV", expect.objectContaining({ method: "POST" }));

    const startFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_group_output", state: "QUEUED", current_step: "source-group-export-planning" }), { status: 202 }));
    await expect(startProjectSourceGroupOutputExportJob("ws_1", "prj_1", "IMAGE", "CSV", "Görseller işlenebilir çıktı", startFetcher)).resolves.toEqual({ jobId: "job_group_output", state: "QUEUED", currentStep: "source-group-export-planning" });
    expect(startFetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/source-groups/IMAGE/structured-output/exports/CSV/jobs", expect.objectContaining({ method: "POST", body: JSON.stringify({ name: "Görseller işlenebilir çıktı" }) }));

    const resultFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_group_output", state: "COMPLETED", current_step: "source-group-export-complete", result: { id: "exp_group", name: "Görseller işlenebilir çıktı", export_type: "CSV" } }), { status: 200 }));
    const controller = new AbortController();
    await expect(getProjectSourceGroupOutputExportJob("ws_1", "prj_1", "IMAGE", "CSV", "job_group_output", resultFetcher, controller.signal)).resolves.toMatchObject({ jobId: "job_group_output", state: "COMPLETED", result: { id: "exp_group", exportType: "CSV" } });
    expect(resultFetcher).toHaveBeenCalledWith("/api/workspaces/ws_1/projects/prj_1/source-groups/IMAGE/structured-output/exports/CSV/jobs/job_group_output", { signal: controller.signal });
  });
});

describe("agentic insight API", () => {
  it("runs every eligible source separately and preserves excluded-source reasons", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ state: "COMPLETED", items: [{ dataset_id: "sales", name: "Satışlar", state: "COMPLETED", job_id: "job-sales", insight_id: "ins-sales", tool_run_count: 2, skipped_intents: [] }], excluded: [{ dataset_id: "image-table", name: "Tarama", reason: "Doğrulama gerekli." }] }), { status: 201 }));

    await expect(runProjectAllSourceAgenticAnalysis("ws", "project", fetcher)).resolves.toEqual({ state: "COMPLETED", items: [{ datasetId: "sales", name: "Satışlar", state: "COMPLETED", jobId: "job-sales", insightId: "ins-sales", toolRunCount: 2, skippedIntents: [] }], excluded: [{ datasetId: "image-table", name: "Tarama", reason: "Doğrulama gerekli." }] });
  });
  it("maps a plain-language draft and publishes it only through the selected project route", async () => {
    const draftFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ title: "Değişim", summary: "Özet", plain_language: { what_we_saw: "Gördük", why_it_matters: "Önemli", next_step: "Kontrol et" }, confidence: { score: 80, label: "Yüksek" }, evidence: { limitations: ["Nedensellik yok"] } }), { status: 200 }));
    const controller = new AbortController();
    await expect(createAgenticInsightDraft("ws", "project", "job", draftFetcher, controller.signal)).resolves.toEqual({ title: "Değişim", summary: "Özet", plainLanguage: { whatWeSaw: "Gördük", whyItMatters: "Önemli", nextStep: "Kontrol et" }, confidence: { score: 80, label: "Yüksek" }, evidence: { limitations: ["Nedensellik yok"] } });
    expect(draftFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/analysis/job/insight-draft", { method: "POST", signal: controller.signal });

    const publishFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "ins_1", reused: false }), { status: 201 }));
    await expect(publishAgenticInsight("ws", "project", "job", publishFetcher)).resolves.toEqual({ id: "ins_1", reused: false });
    expect(publishFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/analysis/job/insights", { method: "POST" });
  });

  it("starts and polls suggested questions as a background job", async () => {
    const startFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_questions", state: "QUEUED", current_step: "suggested-questions-planning" }), { status: 202 }));
    await expect(startAgenticSuggestedQuestionsJob("ws", "project", "analysis_1", startFetcher)).resolves.toEqual({ jobId: "job_questions", state: "QUEUED", currentStep: "suggested-questions-planning" });
    expect(startFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/analysis/analysis_1/suggested-questions/jobs", { method: "POST" });

    const questions = ["Bu değişim hangi dönemde belirginleşti?", "Değişim tüm kırılımlarda benzer mi?"];
    const resultFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_questions", state: "COMPLETED", current_step: "suggested-questions-complete", result: { state: "COMPLETED", questions } }), { status: 200 }));
    const controller = new AbortController();
    await expect(getAgenticSuggestedQuestionsJob("ws", "project", "analysis_1", "job_questions", resultFetcher, controller.signal)).resolves.toEqual({ jobId: "job_questions", state: "COMPLETED", currentStep: "suggested-questions-complete", result: questions });
    expect(resultFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/analysis/analysis_1/suggested-questions/jobs/job_questions", { signal: controller.signal });
  });
});

it("maps a project-scoped chart plan with its table alternative", async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ state: "READY", chart_type: "BAR", title: "Kırılımlar", description: "Karşılaştırma", reason: "Birden fazla değer var", data: [{ label: "İzmir", value: 180 }], table: { columns: ["bölge", "gelir"], rows: [{ bölge: "İzmir", gelir: 180 }] }, evidence: { analysis_job_id: "job_1", tool: "group_mean.v1", scope_row_count: 15 } }), { status: 200 }));
  const controller = new AbortController();

  await expect(getAgenticChartPlan("ws", "project", "job_1", fetcher, controller.signal)).resolves.toEqual({ state: "READY", chartType: "BAR", title: "Kırılımlar", description: "Karşılaştırma", reason: "Birden fazla değer var", data: [{ label: "İzmir", value: 180 }], table: { columns: ["bölge", "gelir"], rows: [{ bölge: "İzmir", gelir: 180 }] }, evidence: { analysisJobId: "job_1", tool: "group_mean.v1", scopeRowCount: 15 } });
  expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/analysis/job_1/chart-plan", { method: "POST", signal: controller.signal });
});

it("sends a natural language chart request only to the selected analysis", async () => {
  const payload = { state: "READY", message: "Görünüm hazır", chart_plan: { state: "TABLE_ONLY", chart_type: null, title: "Tablo", description: "Özet", reason: "Tek sayı", data: [], table: { columns: ["ölçüm", "değer"], rows: [{ ölçüm: "Değişim", değer: 10 }] }, evidence: { analysis_job_id: "job_1", tool: "trend.v1", scope_row_count: 15 } } };
  const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify(payload), { status: 200 }));

  await expect(requestAgenticChartView("ws", "project", "job_1", "Geliri tablo olarak göster", fetcher)).resolves.toEqual({ state: "READY", message: "Görünüm hazır", chartPlan: { state: "TABLE_ONLY", chartType: null, title: "Tablo", description: "Özet", reason: "Tek sayı", data: [], table: { columns: ["ölçüm", "değer"], rows: [{ ölçüm: "Değişim", değer: 10 }] }, evidence: { analysisJobId: "job_1", tool: "trend.v1", scopeRowCount: 15 } } });
  expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/analysis/job_1/chart-request", expect.objectContaining({ body: JSON.stringify({ request: "Geliri tablo olarak göster" }) }));
});

it("starts and polls chart view requests from the selected analysis route", async () => {
  const startFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_chart", state: "QUEUED", current_step: "chart-request-planning" }), { status: 202 }));
  await expect(startAgenticChartViewRequestJob("ws", "project", "job_1", "Geliri tablo olarak göster", startFetcher)).resolves.toEqual({ jobId: "job_chart", state: "QUEUED", currentStep: "chart-request-planning" });
  expect(startFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/analysis/job_1/chart-request/jobs", expect.objectContaining({ method: "POST", body: JSON.stringify({ request: "Geliri tablo olarak göster" }) }));

  const payload = { state: "READY", message: "Görünüm hazır", chart_plan: { state: "TABLE_ONLY", chart_type: null, title: "Tablo", description: "Özet", reason: "Tek sayı", data: [], table: { columns: ["ölçüm", "değer"], rows: [{ ölçüm: "Değişim", değer: 10 }] }, evidence: { analysis_job_id: "job_1", tool: "trend.v1", scope_row_count: 15 } } };
  const resultFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_chart", state: "COMPLETED", current_step: "chart-request-complete", result: payload }), { status: 200 }));
  const controller = new AbortController();
  await expect(getAgenticChartViewRequestJob("ws", "project", "job_1", "job_chart", resultFetcher, controller.signal)).resolves.toEqual({ jobId: "job_chart", state: "COMPLETED", currentStep: "chart-request-complete", result: { state: "READY", message: "Görünüm hazır", chartPlan: { state: "TABLE_ONLY", chartType: null, title: "Tablo", description: "Özet", reason: "Tek sayı", data: [], table: { columns: ["ölçüm", "değer"], rows: [{ ölçüm: "Değişim", değer: 10 }] }, evidence: { analysisJobId: "job_1", tool: "trend.v1", scopeRowCount: 15 } } } });
  expect(resultFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/analysis/job_1/chart-request/jobs/job_chart", { signal: controller.signal });
});

it("sends an approved filter plan only with the analysis request", async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ job_id: "job_1", state: "COMPLETED", tool_runs: [], skipped_intents: [] }), { status: 201 }));
  await runProjectAgenticAnalysis("ws", "project", "dataset", [{ field: "gelir", operator: "GT", value: "150", label: "gelir üzerinde 150" }], fetcher);
  expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/datasets/dataset/analysis/agentic", expect.objectContaining({ body: JSON.stringify({ filter_plan: [{ field: "gelir", operator: "GT", value: "150" }] }) }));
});

it("starts an async agentic analysis job without waiting for the result", async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_1", state: "QUEUED", current_step: "analysis-planning" }), { status: 202 }));

  await expect(startProjectAgenticAnalysisJob("ws", "project", "dataset", [{ field: "gelir", operator: "GT", value: "150", label: "gelir üzerinde 150" }], fetcher)).resolves.toEqual({ jobId: "job_1", state: "QUEUED", currentStep: "analysis-planning" });
  expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/datasets/dataset/analysis/agentic/jobs", expect.objectContaining({ method: "POST", body: JSON.stringify({ filter_plan: [{ field: "gelir", operator: "GT", value: "150" }] }) }));
});

it("starts and polls analysis plan jobs from the selected dataset route", async () => {
  const startFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_plan", state: "QUEUED", current_step: "analysis-plan-planning" }), { status: 202 }));
  await expect(startProjectAnalysisPlanJob("ws", "project", "dataset", startFetcher)).resolves.toEqual({ jobId: "job_plan", state: "QUEUED", currentStep: "analysis-plan-planning" });
  expect(startFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/datasets/dataset/analysis-plan/jobs", { method: "POST" });

  const result = { state: "FALLBACK", profile: { row_count: 2, fields: [] }, quality: { issue_count: 0 }, tool_catalog: [], intents: [{ intent: "trend", fields: ["tarih", "gelir"], reason: "Zaman içinde değişim", priority: 1 }], error_code: "LLM_NOT_CONFIGURED" };
  const resultFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_plan", state: "COMPLETED", current_step: "analysis-plan-complete", result }), { status: 200 }));
  await expect(getProjectAnalysisPlanJob("ws", "project", "dataset", "job_plan", resultFetcher)).resolves.toEqual({ jobId: "job_plan", state: "COMPLETED", currentStep: "analysis-plan-complete", result });
  expect(resultFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/datasets/dataset/analysis-plan/jobs/job_plan");
});

it("starts and polls natural language filter previews from the selected dataset route", async () => {
  const startFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_filter", state: "QUEUED", current_step: "filter-preview-planning" }), { status: 202 }));
  await expect(startNaturalLanguageFilterPreviewJob("ws", "project", "dataset", "gelir 150 üzeri", startFetcher)).resolves.toEqual({ jobId: "job_filter", state: "QUEUED", currentStep: "filter-preview-planning" });
  expect(startFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/datasets/dataset/filter-preview/jobs", expect.objectContaining({ method: "POST", body: JSON.stringify({ request: "gelir 150 üzeri" }) }));

  const result = { state: "READY", message: "Filtre hazır", filters: [{ field: "gelir", operator: "GT", value: "150", label: "gelir üzerinde 150" }], matching_row_count: 1 };
  const resultFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_filter", state: "COMPLETED", current_step: "filter-preview-complete", result }), { status: 200 }));
  const controller = new AbortController();
  await expect(getNaturalLanguageFilterPreviewJob("ws", "project", "dataset", "job_filter", resultFetcher, controller.signal)).resolves.toEqual({ jobId: "job_filter", state: "COMPLETED", currentStep: "filter-preview-complete", result: { state: "READY", message: "Filtre hazır", filters: result.filters, matchingRowCount: 1 } });
  expect(resultFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/datasets/dataset/filter-preview/jobs/job_filter", { signal: controller.signal });
});

it("starts and polls data understanding jobs from the selected dataset route", async () => {
  const startFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_understanding", state: "QUEUED", current_step: "data-understanding-planning" }), { status: 202 }));
  await expect(startDataUnderstandingJob("ws", "project", "dataset", startFetcher)).resolves.toEqual({ jobId: "job_understanding", state: "QUEUED", currentStep: "data-understanding-planning" });
  expect(startFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/datasets/dataset/data-understanding/jobs", { method: "POST" });

  const resultFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_understanding", state: "COMPLETED", current_step: "data-understanding-complete", result: { state: "FALLBACK", error_code: "LLM_NOT_CONFIGURED", fields: [{ name: "gelir", semantic_type: "metric", confidence: 80, reason: "Sayı", pii_risk: false }] } }), { status: 200 }));
  const controller = new AbortController();
  await expect(getDataUnderstandingJob("ws", "project", "dataset", "job_understanding", resultFetcher, controller.signal)).resolves.toEqual({ jobId: "job_understanding", state: "COMPLETED", currentStep: "data-understanding-complete", result: { state: "FALLBACK", errorCode: "LLM_NOT_CONFIGURED", fields: [{ name: "gelir", semantic_type: "metric", confidence: 80, reason: "Sayı", pii_risk: false }] } });
  expect(resultFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/datasets/dataset/data-understanding/jobs/job_understanding", { signal: controller.signal });
});

it("starts and polls master dataset planning jobs from the selected project route", async () => {
  const startFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_master", state: "QUEUED", current_step: "master-dataset-planning" }), { status: 202 }));
  await expect(startProjectMasterDatasetPlanJob("ws", "project", startFetcher)).resolves.toEqual({ jobId: "job_master", state: "QUEUED", currentStep: "master-dataset-planning" });
  expect(startFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/master-dataset-plan/jobs", { method: "POST" });

  const resultFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_master", state: "COMPLETED", current_step: "master-dataset-plan-complete", result: { state: "FALLBACK", master_dataset_id: "sales", record_grain: "Her satış", enrichments: [{ dataset_id: "customers", left_key: "customer_id", right_key: "customer_id", columns_to_add: ["segment"], reason: "Segment kırılımı eklenebilir." }], deferred_connections: [], summary: "Satışlara segment ekleme önerisi." } }), { status: 200 }));
  const controller = new AbortController();
  await expect(getProjectMasterDatasetPlanJob("ws", "project", "job_master", resultFetcher, controller.signal)).resolves.toEqual({ jobId: "job_master", state: "COMPLETED", currentStep: "master-dataset-plan-complete", result: { state: "FALLBACK", masterDatasetId: "sales", recordGrain: "Her satış", enrichments: [{ datasetId: "customers", leftKey: "customer_id", rightKey: "customer_id", columnsToAdd: ["segment"], reason: "Segment kırılımı eklenebilir." }], deferredConnections: [], summary: "Satışlara segment ekleme önerisi." } });
  expect(resultFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/master-dataset-plan/jobs/job_master", { signal: controller.signal });
});

it("starts and polls cleaning plan jobs from the selected dataset route", async () => {
  const startFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_plan", state: "QUEUED", current_step: "cleaning-plan-planning" }), { status: 202 }));
  await expect(startProjectCleaningPlanJob("ws", "project", "dataset", startFetcher)).resolves.toEqual({ jobId: "job_plan", state: "QUEUED", currentStep: "cleaning-plan-planning" });
  expect(startFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/datasets/dataset/cleaning-plan/jobs", { method: "POST" });

  const resultFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_plan", state: "COMPLETED", current_step: "cleaning-plan-complete", result: { state: "READY_FOR_REVIEW", steps: [{ field: "email", action: "protect_pii", risk: "HIGH", approval_required: true, reason: "Hassas alan" }] } }), { status: 200 }));
  const controller = new AbortController();
  await expect(getProjectCleaningPlanJob("ws", "project", "dataset", "job_plan", resultFetcher, controller.signal)).resolves.toEqual({ jobId: "job_plan", state: "COMPLETED", currentStep: "cleaning-plan-complete", result: { state: "READY_FOR_REVIEW", steps: [{ field: "email", action: "protect_pii", risk: "HIGH", approval_required: true, reason: "Hassas alan" }] } });
  expect(resultFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/datasets/dataset/cleaning-plan/jobs/job_plan", { signal: controller.signal });
});

it("submits the visible cleaning plan for review without forcing a second plan build", async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "review_1" }), { status: 201 }));
  const plan = { state: "READY_FOR_REVIEW" as const, steps: [{ field: "email", action: "protect_pii", risk: "HIGH" as const, approval_required: true, reason: "Hassas alan" }] };

  await expect(submitCleaningPlanForReview("ws", "project", "dataset", plan, fetcher)).resolves.toEqual({ id: "review_1" });
  expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/datasets/dataset/cleaning-plan/review", expect.objectContaining({ method: "POST", body: JSON.stringify({ plan }) }));
});

it("starts and polls async cleaning apply jobs from the selected dataset route", async () => {
  const startFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_clean", state: "QUEUED", current_step: "cleaning-planning" }), { status: 202 }));
  await expect(startProjectCleaningPlanApplyJob("ws", "project", "dataset", startFetcher)).resolves.toEqual({ jobId: "job_clean", state: "QUEUED", currentStep: "cleaning-planning" });
  expect(startFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/datasets/dataset/cleaning-plan/apply/jobs", { method: "POST" });

  const resultFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_clean", state: "COMPLETED", current_step: "cleaning-complete", result: { clean_version_id: "clean_v1", dataset_id: "dataset", row_count: 2, reused: false, history: { raw_row_count: 2, clean_row_count: 2, changes: [{ type: "date_normalized", count: 2, reason_code: "DATE_FORMAT" }] } } }), { status: 200 }));
  const controller = new AbortController();
  await expect(getProjectCleaningPlanApplyJob("ws", "project", "dataset", "job_clean", resultFetcher, controller.signal)).resolves.toEqual({ jobId: "job_clean", state: "COMPLETED", currentStep: "cleaning-complete", result: { cleanVersionId: "clean_v1", datasetId: "dataset", rowCount: 2, reused: false, history: { raw_row_count: 2, clean_row_count: 2, changes: [{ type: "date_normalized", count: 2, reasonCode: "DATE_FORMAT" }] } } });
  expect(resultFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/datasets/dataset/cleaning-plan/apply/jobs/job_clean", { signal: controller.signal });
});

it("polls an async analysis job result from the selected project route", async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_1", state: "COMPLETED", current_step: "analysis-complete", items: [{ id: "run_1", tool_name: "trend.v1" }], skipped_intents: [{ intent: "forecast", reason: "düzenli tarih yok" }] }), { status: 200 }));
  const controller = new AbortController();

  await expect(getProjectAnalysisResult("ws", "project", "job_1", fetcher, controller.signal)).resolves.toEqual({ jobId: "job_1", state: "COMPLETED", currentStep: "analysis-complete", toolRuns: [{ id: "run_1", toolName: "trend.v1" }], skippedIntents: [{ intent: "forecast", reason: "düzenli tarih yok" }] });
  expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/analysis/job_1", { signal: controller.signal });
});

it("starts and polls project-wide async analysis orchestration", async () => {
  const startFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_project", state: "QUEUED", current_step: "project-analysis-planning", dataset_version_ids: ["sales", "reviews"] }), { status: 202 }));
  await expect(startProjectAllSourceAgenticAnalysisJob("ws", "project", ["sales", "reviews"], startFetcher)).resolves.toEqual({ jobId: "job_project", state: "QUEUED", currentStep: "project-analysis-planning", datasetIds: ["sales", "reviews"] });
  expect(startFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/analysis/agentic/jobs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ dataset_ids: ["sales", "reviews"] }),
  });

  const resultFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "job_project", state: "COMPLETED", current_step: "project-analysis-complete", dataset_version_ids: ["sales", "scan"], result: { state: "COMPLETED", items: [{ dataset_id: "sales", name: "Satışlar", state: "COMPLETED", job_id: "job_sales", tool_run_count: 2, skipped_intents: [] }], excluded: [{ dataset_id: "scan", name: "Tarama", reason: "Doğrulama gerekli." }] } }), { status: 200 }));
  const controller = new AbortController();
  await expect(getProjectAllSourceAnalysisResult("ws", "project", "job_project", resultFetcher, controller.signal)).resolves.toEqual({ jobId: "job_project", state: "COMPLETED", currentStep: "project-analysis-complete", datasetIds: ["sales", "scan"], result: { state: "COMPLETED", items: [{ datasetId: "sales", name: "Satışlar", state: "COMPLETED", jobId: "job_sales", toolRunCount: 2, skippedIntents: [] }], excluded: [{ datasetId: "scan", name: "Tarama", reason: "Doğrulama gerekli." }] } });
  expect(resultFetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/analysis/agentic/jobs/job_project", { signal: controller.signal });
});

it("loads the latest completed project-wide analysis after a refresh", async () => {
  const item = { id: "job_latest", state: "COMPLETED", current_step: "project-analysis-complete", created_at: "2026-10-25T08:30:00Z", dataset_version_ids: ["sales"], result: { state: "COMPLETED", items: [{ dataset_id: "sales", name: "Satışlar", state: "COMPLETED", job_id: "job_sales", tool_run_count: 1, skipped_intents: [] }], excluded: [] } };
  const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ item }), { status: 200 }));

  await expect(getLatestProjectAllSourceAnalysisResult("ws", "project", fetcher)).resolves.toEqual({ jobId: "job_latest", state: "COMPLETED", currentStep: "project-analysis-complete", createdAt: "2026-10-25T08:30:00Z", datasetIds: ["sales"], result: { state: "COMPLETED", items: [{ datasetId: "sales", name: "Satışlar", state: "COMPLETED", jobId: "job_sales", toolRunCount: 1, skippedIntents: [] }], excluded: [] } });
  expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/analysis/agentic/jobs/latest");

  const emptyFetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ item: null }), { status: 200 }));
  await expect(getLatestProjectAllSourceAnalysisResult("ws", "project", emptyFetcher)).resolves.toBeUndefined();
});

it("forwards an optional abort signal to the latest project analysis request", async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ item: null }), { status: 200 }));
  const controller = new AbortController();

  await expect(getLatestProjectAllSourceAnalysisResult("ws", "project", fetcher, controller.signal)).resolves.toBeUndefined();
  expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/analysis/agentic/jobs/latest", { signal: controller.signal });
});

it("loads project analysis history without inventing a missing result", async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [
    { id: "job_new", state: "COMPLETED", current_step: "project-analysis-complete", created_at: "2026-10-25T09:00:00Z", dataset_version_ids: ["sales", "reviews"], result: { state: "COMPLETED", items: [{ dataset_id: "sales", name: "Satışlar", state: "COMPLETED", job_id: "job_sales", tool_run_count: 1, skipped_intents: [] }], excluded: [] } },
    { id: "job_old", state: "COMPLETED", current_step: "project-analysis-complete", dataset_version_ids: ["sales"], result: null },
  ] }), { status: 200 }));

  await expect(listProjectAllSourceAnalysisHistory("ws", "project", fetcher)).resolves.toEqual([
    { jobId: "job_new", state: "COMPLETED", currentStep: "project-analysis-complete", createdAt: "2026-10-25T09:00:00Z", datasetIds: ["sales", "reviews"], result: { state: "COMPLETED", items: [{ datasetId: "sales", name: "Satışlar", state: "COMPLETED", jobId: "job_sales", toolRunCount: 1, skippedIntents: [] }], excluded: [] } },
    { jobId: "job_old", state: "COMPLETED", currentStep: "project-analysis-complete", datasetIds: ["sales"] },
  ]);
  expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/analysis/agentic/jobs/history");
});

it("forwards an optional abort signal to the project analysis history request", async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [] }), { status: 200 }));
  const controller = new AbortController();

  await expect(listProjectAllSourceAnalysisHistory("ws", "project", fetcher, controller.signal)).resolves.toEqual([]);
  expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/analysis/agentic/jobs/history", { signal: controller.signal });
});

it("loads a forecast only from the selected project analysis", async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ state: "READY", message: "Hazır", eligibility: { period_count: 12, usable_record_count: 12, unusable_record_count: 0 }, forecast: { prediction: 120, lower_bound: 100, upper_bound: 140, next_period: "2026-02-01T00:00:00", validation_mape: 8.2, method: "Hareketli ortalama", candidate_mapes: { "Hareketli ortalama": 8.2, "Son değer": 12.4 } } }), { status: 200 }));
  const controller = new AbortController();
  await expect(getProjectForecast("ws", "project", "job", fetcher, controller.signal)).resolves.toMatchObject({ state: "READY", forecast: { prediction: 120, validationMape: 8.2, candidateMapes: { "Son değer": 12.4 } } });
  expect(fetcher).toHaveBeenCalledWith("/api/workspaces/ws/projects/project/analysis/job/forecast", { signal: controller.signal });
});

it("maps plain guidance when the selected project data is not a time series", async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ state: "NOT_AVAILABLE", message: "Tarih alanı yok", guidance: { missing: ["DATE"], next_steps: ["Tarih alanı ekleyin."] } }), { status: 200 }));
  await expect(getProjectForecast("ws", "project", "job", fetcher)).resolves.toEqual({ state: "NOT_AVAILABLE", message: "Tarih alanı yok", guidance: { missing: ["DATE"], nextSteps: ["Tarih alanı ekleyin."] } });
});
