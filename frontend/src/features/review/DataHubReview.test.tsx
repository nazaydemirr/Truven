import { describe, expect, it } from "vitest";
import { renderToString } from "react-dom/server";
import type { ProjectAllSourceAnalysisHistoryItem, ProjectSourceInventoryItem } from "../projects/projectDatasetApi";
import { agenticAnalysisCopy, agenticInsightDraftCopy, allSourceAnalysisRows, allSourceAnalysisScopeRows, analysisStepRows, analysisToolLabel, appendProjectAnalysisComparisonTrail, cleaningChangeCopy, cleaningVersionCopy, DataHub, DataReadinessGuide, datasetVersionStatus, importFailureRecovery, masterDatasetPlanCopy, previewDatasetId, projectAnalysisComparisonReturnTarget, projectAnalysisCoverage, projectAnalysisEvidenceAttentionCount, projectAnalysisEvidenceAttentionPositionLabel, projectAnalysisEvidenceAttentionStatus, projectAnalysisEvidenceAttentionTargetDescription, projectAnalysisEvidenceAttentionTargetPosition, projectAnalysisEvidenceAttentionTargetTitle, projectAnalysisEvidenceComparisons, projectAnalysisEvidenceFocus, projectAnalysisEvidenceHistory, projectAnalysisEvidenceNeighbors, projectAnalysisEvidencePosition, projectAnalysisEvidenceSummary, projectAnalysisEvidenceTimeline, projectAnalysisHistoryChanges, projectAnalysisHistoryDifference, projectAnalysisProgress, projectAnalysisReanalysisIds, projectAnalysisRunDate, projectAnalysisScopeChange, projectAnalysisStepLabel, qualityIssueCopy, qualityReadinessCopy, resolveProjectDataset, QualityPanel, ReviewQueue, reviewApprovalLabel, reviewDecisionCopy, reviewDecisionHelp, sourceCleanOutputName, sourceInventoryCopy, sourceParticipationCopy, sourcePreviewDescription, tableCandidateCopy, type AnalysisComparisonReturn } from "./DataHubReview";

describe("Data Hub and Review Queue", () => {
  it("renders the required data tabs and keeps original data read-only", () => {
    const html = renderToString(<DataHub onOpenReview={() => undefined} companyName="DöngürÇingin" projectName="Stok analizi" />);

    expect(html).toContain("Kaynak veri");
    expect(html).toContain("Temizlenmiş veri");
    expect(html).toContain("Kalite sorunları");
    expect(html).toContain("Salt okunur kaynak sürümü");
    expect(html).toContain("Veri ve analiz");
    expect(html).toContain("Bu projedeki veri setleri");
  });

  it("offers the project-wide analysis action from the data workspace", () => {
    const html = renderToString(<DataHub onOpenReview={() => undefined} onAddDataset={() => undefined} projectId="project_1" />);

    expect(html).toContain("Analiz için kaynak seçin");
    expect(html).toContain("Gelişmiş işlemler");
    expect(html).toContain("Bağlantıları planla");
  });

  it("keeps the low-risk cleaning action explicit for the user", () => {
    const html = renderToString(<DataHub onOpenReview={() => undefined} projectId="project_1" />);
    expect(html).not.toContain("Temizlenmiş sürüm oluşturuluyor…");
  });

  it("explains that a master-data plan is only a recommendation", () => {
    const copy = masterDatasetPlanCopy({ state: "FALLBACK", masterDatasetId: "sales", recordGrain: "Her satış", enrichments: [], deferredConnections: [], summary: "Satışlar başlangıç olarak önerildi." }, [{ id: "sales", name: "Satışlar" }]);
    expect(copy.masterName).toBe("Satışlar");
    expect(copy.description).toContain("önerildi");
  });

  it("explains agentic analysis completion without technical jargon", () => {
    const copy = agenticAnalysisCopy({ jobId: "job_1", state: "COMPLETED", planState: "COMPLETED", toolRuns: [{ id: "run_1", toolName: "trend.v1" }], skippedIntents: [{ intent: "qualitative", reason: "not implemented" }] });
    expect(copy.plan).toContain("AI");
    expect(copy.completed).toContain("1 kontrol tamamlandı");
    expect(copy.completed).toContain("sonuç üretilmedi");
  });

  it("turns completed and skipped analysis work into user-visible steps", () => {
    const rows = analysisStepRows({ jobId: "job_1", state: "COMPLETED", planState: "COMPLETED", toolRuns: [{ id: "run_1", toolName: "trend.v1" }], skippedIntents: [{ intent: "qualitative", reason: "metin aracı hazır değil" }] });

    expect(rows).toEqual([
      { id: "run_1", title: "Trend kontrolü", detail: "Doğrulanmış kontrol tamamlandı.", state: "completed" },
      { id: "skipped-qualitative-0", title: "Metin incelemesi", detail: "metin aracı hazır değil", state: "skipped" },
    ]);
    expect(analysisToolLabel("custom.tool")).toBe("custom.tool");
  });

  it("shows project-wide analysis as one row per source instead of one opaque result", () => {
    const rows = allSourceAnalysisRows({
      state: "COMPLETED",
      items: [{ datasetId: "dataset_1", name: "Satışlar", state: "COMPLETED", jobId: "job_1", insightId: "insight_1", toolRunCount: 2, skippedIntents: [{ intent: "forecast", reason: "düzensiz dönem" }] }],
      excluded: [{ datasetId: "dataset_2", name: "Görsel notlar", reason: "Önce tablo doğrulaması gerekli." }],
    });

    expect(rows[0]).toMatchObject({ name: "Satışlar", state: "completed", summary: "İçgörüye dönüştü" });
    expect(rows[0].detail).toContain("2 doğrulanmış kontrol");
    expect(rows[0].detail).toContain("Tahmin incelemesi");
    expect(rows[0].evidenceSteps).toEqual(["Kaynak", "2 kontrol", "Kanıt paketi", "İçgörü"]);
    expect(rows[1]).toMatchObject({ name: "Görsel notlar", state: "review", summary: "Analize alınamadı" });
    expect(rows[1].evidenceSteps).toEqual(["Kaynak", "Kontrol gerekli"]);
  });

  it("keeps the approved source order visible while analysis moves from pending to evidence", () => {
    const sources = [
      { id: "dataset_1", name: "Satışlar", sourceType: "TABLE", sourceKind: "TABLE", readiness: "READY", readinessReason: "Hazır", analysisParticipation: "ELIGIBLE", participationReason: "Hazır", nextAction: "Analiz et", summary: { itemCount: 2, fieldCount: 2, qualityIssueCount: 0 } },
      { id: "dataset_2", name: "Yorumlar", sourceType: "DOCUMENT", sourceKind: "DOCUMENT_TEXT", readiness: "READY", readinessReason: "Hazır", analysisParticipation: "ELIGIBLE", participationReason: "Hazır", nextAction: "Analiz et", summary: { itemCount: 3, fieldCount: 1, qualityIssueCount: 0 } },
    ] as const;

    expect(allSourceAnalysisScopeRows(["dataset_2", "dataset_1"], [...sources], undefined, "running")).toEqual([
      { id: "dataset_2", name: "Yorumlar", state: "pending", status: "Analiz bekliyor" },
      { id: "dataset_1", name: "Satışlar", state: "pending", status: "Analiz bekliyor" },
    ]);
    expect(allSourceAnalysisScopeRows(["dataset_2", "dataset_1"], [...sources], {
      state: "COMPLETED",
      items: [{ datasetId: "dataset_2", name: "Yorumlar", state: "COMPLETED", jobId: "job_2", insightId: "insight_2", toolRunCount: 1, skippedIntents: [] }],
      excluded: [{ datasetId: "dataset_1", name: "Satışlar", reason: "Doğrulama gerekli." }],
    }, "completed")).toEqual([
      { id: "dataset_2", name: "Yorumlar", state: "completed", status: "Kanıt paketi ve içgörü hazır" },
      { id: "dataset_1", name: "Satışlar", state: "review", status: "Doğrulama gerekli." },
    ]);
  });

  it("separates a restored analysis scope from the project's current sources", () => {
    const sources = [
      { id: "dataset_sales", name: "Satışlar", sourceType: "TABLE", sourceKind: "TABLE", readiness: "READY", readinessReason: "Hazır", analysisParticipation: "ELIGIBLE", participationReason: "Hazır", nextAction: "Analiz et", summary: { itemCount: 2, fieldCount: 2, qualityIssueCount: 0 } },
      { id: "dataset_new", name: "Yeni yorumlar", sourceType: "DOCUMENT", sourceKind: "DOCUMENT_TEXT", readiness: "READY", readinessReason: "Hazır", analysisParticipation: "ELIGIBLE", participationReason: "Hazır", nextAction: "Analiz et", summary: { itemCount: 3, fieldCount: 1, qualityIssueCount: 0 } },
      { id: "dataset_review", name: "Doğrulanacak tarama", sourceType: "IMAGE", sourceKind: "IMAGE_TABLE", readiness: "REVIEW_REQUIRED", readinessReason: "Tabloyu doğrulayın", analysisParticipation: "VALIDATION_REQUIRED", participationReason: "Doğrulama gerekli", nextAction: "İncele", summary: { itemCount: 1, fieldCount: 2, qualityIssueCount: 0 } },
    ] as const;

    const result = {
      state: "COMPLETED" as const,
      items: [{ datasetId: "dataset_sales", name: "Satışlar", state: "COMPLETED" as const, jobId: "job_sales", toolRunCount: 2, skippedIntents: [] }],
      excluded: [{ datasetId: "dataset_review", name: "Doğrulanacak tarama", reason: "Önce doğrulama gerekli." }],
    };
    const currentSources = sources.map((source) => source.id === "dataset_review" ? { ...source, analysisParticipation: "ELIGIBLE" as const, readiness: "READY" as const } : source);
    const change = projectAnalysisScopeChange(["dataset_sales", "dataset_removed", "dataset_review"], currentSources, result);

    expect(change.added.map((item) => item.id)).toEqual(["dataset_new"]);
    expect(change.regained.map((item) => item.id)).toEqual(["dataset_review"]);
    expect(change.removedIds).toEqual(["dataset_removed"]);
    expect(change.unavailable).toEqual([]);
    expect(change.copy).toBe("Kapsam değişti: 1 yeni kaynak bu geçmiş çalışmaya dahil değil; 1 kaynak yeniden analize hazır; 1 eski kaynak artık projede bulunmuyor.");
    expect(projectAnalysisReanalysisIds(["dataset_sales", "dataset_removed", "dataset_review"], currentSources, result)).toEqual(["dataset_new", "dataset_review"]);
    expect(projectAnalysisRunDate()).toBe("Zaman kaydı bulunmuyor");
    expect(projectAnalysisRunDate("not-a-date")).toBe("Zaman kaydı okunamadı");
  });

  it("explains each analysis history scope against the previous run", () => {
    expect(projectAnalysisHistoryDifference(["sales", "reviews"], ["sales"])).toEqual({ addedIds: ["reviews"], removedIds: [], copy: "Önceki çalışmaya göre 1 kaynak eklendi." });
    expect(projectAnalysisHistoryDifference(["sales"], ["sales", "reviews"])).toEqual({ addedIds: [], removedIds: ["reviews"], copy: "Önceki çalışmaya göre 1 kaynak çıkarıldı." });
    expect(projectAnalysisHistoryDifference(["sales"], ["sales"]).copy).toBe("Önceki çalışma ile aynı kaynak kapsamı.");
    expect(projectAnalysisHistoryDifference(["sales"]).copy).toBe("İlk kayıtlı proje analizi.");
  });

  it("separates current, older-only, and unseen sources in the visible analysis history", () => {
    const sources = [
      { id: "sales", name: "Satışlar", sourceType: "TABLE", readiness: "READY", readinessReason: "Hazır", analysisParticipation: "ELIGIBLE", summary: { itemCount: 2, fieldCount: 2, qualityIssueCount: 0 } },
      { id: "comments", name: "Yorumlar", sourceType: "DOCUMENT", readiness: "READY", readinessReason: "Hazır", analysisParticipation: "ELIGIBLE", summary: { itemCount: 2, fieldCount: 1, qualityIssueCount: 0 } },
      { id: "new", name: "Yeni kaynak", sourceType: "TABLE", readiness: "READY", readinessReason: "Hazır", analysisParticipation: "ELIGIBLE", summary: { itemCount: 1, fieldCount: 1, qualityIssueCount: 0 } },
      { id: "scan", name: "Tarama", sourceType: "IMAGE", readiness: "REVIEW_REQUIRED", readinessReason: "Doğrulama gerekli", analysisParticipation: "VALIDATION_REQUIRED", summary: { itemCount: 1, fieldCount: 1, qualityIssueCount: 0 } },
    ] as ProjectSourceInventoryItem[];
    const history: ProjectAllSourceAnalysisHistoryItem[] = [
      { jobId: "latest", state: "COMPLETED", currentStep: "project-analysis-complete", result: { state: "COMPLETED", items: [{ datasetId: "sales", name: "Satışlar", state: "COMPLETED", jobId: "sales_job", toolRunCount: 1, skippedIntents: [] }], excluded: [] } },
      { jobId: "older", state: "COMPLETED", currentStep: "project-analysis-complete", result: { state: "COMPLETED", items: [{ datasetId: "comments", name: "Yorumlar", state: "COMPLETED", jobId: "comments_job", toolRunCount: 1, skippedIntents: [] }], excluded: [] } },
    ];

    const coverage = projectAnalysisCoverage(sources, history);
    expect(coverage.available).toBe(true);
    expect(coverage.latestSources.map((source) => source.id)).toEqual(["sales"]);
    expect(coverage.olderSources.map((source) => source.id)).toEqual(["comments"]);
    expect(coverage.unseenSources.map((source) => source.id)).toEqual(["new"]);
    expect(coverage.unavailableSources.map((source) => source.id)).toEqual(["scan"]);
    expect(coverage.olderEvidenceAt).toEqual({ comments: undefined });
  });

  it("compares each current source only with its previous successful evidence", () => {
    const current = { state: "COMPLETED" as const, items: [
      { datasetId: "same", name: "Aynı", state: "COMPLETED" as const, jobId: "same_now", insightId: "insight_same", toolRunCount: 1, skippedIntents: [] },
      { datasetId: "changed", name: "Değişen", state: "COMPLETED" as const, jobId: "changed_now", insightId: "insight_new", toolRunCount: 1, skippedIntents: [] },
      { datasetId: "limited", name: "Sınırlı", state: "COMPLETED" as const, jobId: "limited_now", toolRunCount: 1, skippedIntents: [] },
      { datasetId: "first", name: "İlk", state: "COMPLETED" as const, jobId: "first_now", insightId: "insight_first", toolRunCount: 1, skippedIntents: [] },
    ], excluded: [] };
    const history: ProjectAllSourceAnalysisHistoryItem[] = [
      { jobId: "newer-but-not-current", state: "COMPLETED", currentStep: "project-analysis-complete", result: { state: "COMPLETED", items: [{ datasetId: "same", name: "Aynı", state: "COMPLETED", jobId: "future", insightId: "wrong_future", toolRunCount: 1, skippedIntents: [] }], excluded: [] } },
      { jobId: "current", state: "COMPLETED", currentStep: "project-analysis-complete", result: current },
      { jobId: "previous", state: "COMPLETED", currentStep: "project-analysis-complete", createdAt: "2026-10-24T07:00:00Z", result: { state: "COMPLETED", items: [
        { datasetId: "same", name: "Aynı", state: "COMPLETED", jobId: "same_old", insightId: "insight_same", toolRunCount: 1, skippedIntents: [] },
        { datasetId: "changed", name: "Değişen", state: "COMPLETED", jobId: "changed_old", insightId: "insight_old", toolRunCount: 1, skippedIntents: [] },
        { datasetId: "limited", name: "Sınırlı", state: "COMPLETED", jobId: "limited_old", insightId: "insight_limited", toolRunCount: 1, skippedIntents: [] },
      ], excluded: [] } },
    ];

    const comparisons = projectAnalysisEvidenceComparisons(current, "current", history);
    expect(comparisons.map((item) => [item.datasetId, item.state])).toEqual([["same", "revalidated"], ["changed", "new_insight"], ["limited", "not_comparable"], ["first", "first_evidence"]]);
    expect(comparisons[0]).toMatchObject({ previousJobId: "previous", previousCreatedAt: "2026-10-24T07:00:00Z" });
    expect(projectAnalysisEvidenceHistory("same", "current", history, "2026-10-24T08:00:00Z")).toEqual([
      { jobId: "newer-but-not-current", createdAt: undefined, isCurrent: false },
      { jobId: "current", createdAt: "2026-10-24T08:00:00Z", isCurrent: true },
      { jobId: "previous", createdAt: "2026-10-24T07:00:00Z", isCurrent: false },
    ]);
    expect(projectAnalysisEvidenceHistory("same", "newly-completed", history, "2026-10-24T09:00:00Z")[0]).toEqual({ jobId: "newly-completed", createdAt: "2026-10-24T09:00:00Z", isCurrent: true });
    expect(projectAnalysisEvidenceHistory("same", undefined, history)).toEqual([]);
    const evidenceTimeline = projectAnalysisEvidenceTimeline("same", "current", current, history, "2026-10-24T08:00:00Z");
    expect(evidenceTimeline.map((item) => [item.jobId, item.state, item.label])).toEqual([
      ["newer-but-not-current", "new_insight", "Yeni içgörü"],
      ["current", "revalidated", "Yeniden doğrulandı"],
      ["previous", "first_evidence", "İlk kanıt paketi"],
    ]);
    expect(projectAnalysisEvidenceAttentionCount(evidenceTimeline)).toBe(1);
    expect(projectAnalysisEvidenceAttentionCount([{ state: "revalidated" }, { state: "first_evidence" }])).toBe(0);
    expect(projectAnalysisEvidenceAttentionCount([{ state: "new_insight" }, { state: "not_comparable" }])).toBe(2);
    expect(projectAnalysisEvidenceAttentionPositionLabel(0, 2)).toBe(", dikkat sırası 1/2");
    expect(projectAnalysisEvidenceAttentionPositionLabel(1, 2)).toBe(", dikkat sırası 2/2");
    expect(projectAnalysisEvidenceAttentionPositionLabel(4, 2)).toBe(", dikkat sırası 2/2");
    expect(projectAnalysisEvidenceAttentionPositionLabel(0, 1)).toBe("");
    expect(projectAnalysisEvidenceAttentionPositionLabel(-1, 2)).toBe("");
    expect(projectAnalysisEvidenceAttentionStatus(0, 2, "Yeni içgörü")).toBe("Dikkat paketi 1/2 · Yeni içgörü");
    expect(projectAnalysisEvidenceAttentionStatus(1, 2, "Karşılaştırma sınırlı")).toBe("Dikkat paketi 2/2 · Karşılaştırma sınırlı");
    expect(projectAnalysisEvidenceAttentionStatus(4, 2)).toBe("Dikkat paketi 2/2");
    expect(projectAnalysisEvidenceAttentionStatus(-1, 2)).toBe("Dikkat paketi 1/2");
    expect(projectAnalysisEvidenceAttentionStatus(0, 1, "Yeni içgörü")).toBe("");
    expect(projectAnalysisEvidenceAttentionTargetPosition(0, 3, "previous")).toBe("3/3");
    expect(projectAnalysisEvidenceAttentionTargetPosition(0, 3, "next")).toBe("2/3");
    expect(projectAnalysisEvidenceAttentionTargetPosition(2, 3, "next")).toBe("1/3");
    expect(projectAnalysisEvidenceAttentionTargetPosition(4, 3, "previous")).toBe("2/3");
    expect(projectAnalysisEvidenceAttentionTargetPosition(-1, 3, "previous")).toBe("3/3");
    expect(projectAnalysisEvidenceAttentionTargetPosition(0, 1, "next")).toBe("");
    const attentionTargets = [
      { createdAt: "2026-10-24T08:00:00Z", label: "Yeni içgörü" },
      { createdAt: "2026-10-23T08:00:00Z", label: "Karşılaştırma sınırlı" },
      { createdAt: "2026-10-22T08:00:00Z", label: "Yeni içgörü" },
    ];
    expect(projectAnalysisEvidenceAttentionTargetDescription(attentionTargets, 0, "previous")).toBe("3/3, 22 Eki 2026 11:00, Yeni içgörü");
    expect(projectAnalysisEvidenceAttentionTargetDescription(attentionTargets, 0, "next")).toBe("2/3, 23 Eki 2026 11:00, Karşılaştırma sınırlı");
    expect(projectAnalysisEvidenceAttentionTargetDescription(attentionTargets.slice(0, 1), 0, "next")).toBe("");
    expect(projectAnalysisEvidenceAttentionTargetTitle("previous", "3/3, 22 Eki 2026 11:00, Yeni içgörü")).toBe("Önceki dikkat paketi: 3/3, 22 Eki 2026 11:00, Yeni içgörü");
    expect(projectAnalysisEvidenceAttentionTargetTitle("next", "2/3, 23 Eki 2026 11:00, Karşılaştırma sınırlı")).toBe("Sonraki dikkat paketi: 2/3, 23 Eki 2026 11:00, Karşılaştırma sınırlı");
    expect(projectAnalysisEvidenceAttentionTargetTitle("next", "")).toBe("Sonraki dikkat paketi");
    expect(projectAnalysisEvidenceNeighbors(evidenceTimeline)).toMatchObject({ newer: { jobId: "newer-but-not-current" }, older: { jobId: "previous" } });
    expect(projectAnalysisEvidenceNeighbors([{ isCurrent: true, jobId: "only" }])).toEqual({ newer: undefined, older: undefined });
    expect(projectAnalysisEvidenceNeighbors([{ isCurrent: false, jobId: "missing" }])).toEqual({ newer: undefined, older: undefined });
    expect(projectAnalysisEvidenceTimeline("limited", "current", current, history).map((item) => item.state)).toEqual(["not_comparable", "first_evidence"]);
    expect(projectAnalysisEvidencePosition("same", "current", history)).toEqual({ position: 2, total: 3 });
    expect(projectAnalysisEvidencePosition("first", "current", history)).toEqual({ position: 1, total: 1 });
    expect(projectAnalysisEvidencePosition("same", "newly-completed", history)).toEqual({ position: 1, total: 4 });
    expect(projectAnalysisEvidencePosition("same", undefined, history)).toBeUndefined();
    expect(projectAnalysisEvidenceSummary(current, "current", history)).toEqual({ newInsightCount: 1, revalidatedCount: 1, firstEvidenceCount: 1, notComparableCount: 1 });
    expect(projectAnalysisEvidenceFocus(current, "current", history)).toEqual([
      { datasetId: "changed", name: "Değişen", state: "new_insight", label: "Yeni içgörü" },
      { datasetId: "limited", name: "Sınırlı", state: "not_comparable", label: "Karşılaştırma sınırlı" },
    ]);
    expect(projectAnalysisHistoryChanges(history).map((item) => item.jobId)).toEqual(["newer-but-not-current", "current"]);
  });

  it("bounds the comparison return trail without losing its newest origin", () => {
    const result = { state: "COMPLETED" as const, items: [], excluded: [] };
    const targets: AnalysisComparisonReturn[] = Array.from({ length: 6 }, (_, index) => ({
      jobId: `job_${index + 1}`,
      datasetIds: [`dataset_${index + 1}`],
      result,
      datasetId: `dataset_${index + 1}`,
      sourceName: `Kaynak ${index + 1}`,
    }));
    const trail = targets.reduce((current, target) => appendProjectAnalysisComparisonTrail(current, target), [] as AnalysisComparisonReturn[]);

    expect(trail.map((item) => item.jobId)).toEqual(["job_1", "job_4", "job_5", "job_6"]);
    expect(appendProjectAnalysisComparisonTrail([], targets[0], 1).map((item) => item.jobId)).toEqual(["job_1"]);
    expect(projectAnalysisComparisonReturnTarget(trail, "previous")?.jobId).toBe("job_6");
    expect(projectAnalysisComparisonReturnTarget(trail, "origin")?.jobId).toBe("job_1");
    expect(projectAnalysisComparisonReturnTarget([], "origin")).toBeUndefined();
  });

  it("groups project-wide analysis progress by the real parent job identity", () => {
    const progress = projectAnalysisProgress([
      { id: "job_project", state: "RUNNING", currentStep: "project-analysis-sources", scope: "project", datasetVersionIds: [], jobGroupId: "group_1" },
      { id: "job_child_done", state: "COMPLETED", currentStep: "analysis-complete", scope: "source", datasetVersionIds: ["version_1"], parentJobId: "job_project", jobGroupId: "group_1" },
      { id: "job_child_active", state: "RUNNING", currentStep: "analysis-tools", scope: "source", datasetVersionIds: ["version_2"], parentJobId: "job_project", jobGroupId: "group_1" },
      { id: "job_other", state: "RUNNING", currentStep: "analysis-tools", scope: "source", datasetVersionIds: ["version_3"], jobGroupId: "group_other" },
    ]);

    expect(progress.parent?.id).toBe("job_project");
    expect(progress.children.map((job) => job.id)).toEqual(["job_child_done", "job_child_active"]);
    expect(progress.completedChildCount).toBe(1);
    expect(progress.activeChildCount).toBe(1);
    expect(projectAnalysisStepLabel("analysis-tools")).toBe("Kontroller çalışıyor");
  });

  it("keeps the insight draft focused on a plain-language next step", () => {
    const copy = agenticInsightDraftCopy({ title: "Değişim", summary: "Özet", plainLanguage: { whatWeSaw: "Gördük", whyItMatters: "Önemli", nextStep: "Kontrol et" }, confidence: { score: 80, label: "Yüksek" }, evidence: { limitations: ["Nedensellik kanıtlanmaz"] } });
    expect(copy.title).toBe("Değişim");
    expect(copy.limitation).toContain("Nedensellik");
  });

  it("renders the review split view with structured decision actions", () => {
    const html = renderToString(<ReviewQueue onReturnToDataHub={() => undefined} workspaceId="workspace_1" />);

    expect(html).toContain("İnceleme kuyruğu");
    expect(html).toContain("İncelenecek bir karar seçin");
    expect(html).toContain("Öneriyi onayla");
    expect(html).toContain("Reddet");
    expect(html).toContain("Seçeneği düzenle");
    expect(html).toContain("Karar vermek için bir inceleme seçin.");
  });

  it("uses the actual outcome of a review type in approval and recovery copy", () => {
    const cleaning = { id: "review_1", subjectRef: "dataset_1:cleaning-plan", state: "PENDING", detail: {} } as const;
    const table = { id: "review_2", subjectRef: "dataset_1:table-candidate", state: "PENDING", detail: {} } as const;

    expect(reviewApprovalLabel(cleaning)).toBe("Onayla ve temiz sürüm oluştur");
    expect(reviewDecisionHelp(table)).toContain("ayrı bir tablo veri seti oluşturulur");
    expect(reviewDecisionCopy(cleaning, "APPROVE")).toContain("Kaynak veri korunarak temiz sürüm oluşturuldu");
    expect(reviewDecisionCopy(table, "REJECT")).toContain("Kaynak veri ve mevcut sürüm korunuyor");
  });

  it("renders persisted quality issues in plain language with their affected row", () => {
    const html = renderToString(<QualityPanel onOpenReview={() => undefined} status="loaded" snapshot={{
      profile: { row_count: 2, columns: [{ name: "customer_id" }, { name: "sales" }] },
      qualityIssues: [{ row: 2, column: null, type: "duplicate", action: "review", reasonCode: "DUPLICATE_RECORD" }],
    }} />);

    expect(html).toContain("Tekrarlanan kayıt");
    expect(html).toContain("2. satır");
    expect(html).toContain("İncele ve karar ver");
  });

  it("turns real quality findings into a plain-language readiness guide", () => {
    const snapshot = { profile: { row_count: 3, columns: [{ name: "ciro" }] }, qualityIssues: [{ row: 2, column: null, type: "duplicate", action: "review", reasonCode: "DUPLICATE_RECORD" }] };
    const html = renderToString(<DataReadinessGuide status="loaded" snapshot={snapshot} onOpenQuality={() => undefined} />);

    expect(qualityReadinessCopy("loaded", snapshot).title).toBe("Analizden önce karar gerekiyor");
    expect(html).toContain("Kalite kontrolünü aç");
    expect(html).toContain("tekrarlanan kayıt");
  });

  it("marks a checked dataset ready without inventing a score", () => {
    expect(qualityReadinessCopy("loaded", { profile: { row_count: 2, columns: [] }, qualityIssues: [] }).title).toBe("Veri analize hazır");
  });

  it("does not present a missing row-quality profile for a visual source as an error", () => {
    expect(qualityReadinessCopy("not_applicable").title).toBe("Kaynak yapılandırıldı");
    expect(qualityReadinessCopy("not_applicable").detail).toContain("satır bazında kalite profili üretmiyor");
  });

  it("keeps recovery available when the readiness check cannot load", () => {
    const html = renderToString(<DataReadinessGuide status="error" onOpenQuality={() => undefined} onRetry={() => undefined} />);
    expect(html).toContain("Kalite kontrolünü tekrar dene");
    expect(html).toContain("Veriniz değişmedi");
  });

  it("explains quality concerns and cleaning history without internal codes", () => {
    expect(qualityIssueCopy({ row: 5, column: "ciro", type: "outlier", action: "review", reasonCode: "OUTLIER_VALUE" }).title).toBe("Alışılmadık değer");
    expect(cleaningChangeCopy({ type: "duplicate_removed", count: 2, reasonCode: "DUPLICATE_RECORD" }).title).toBe("Tekrarlanan kayıtlar çıkarıldı");
  });

  it("gives a downloaded visual or PDF text output a readable name", () => {
    expect(sourceCleanOutputName("Eylül müşteri yorumları.PNG")).toBe("Eylül müşteri yorumları — işlenebilir çıktı");
    expect(sourceCleanOutputName("kampanya_notları.pdf")).toBe("kampanya_notları — işlenebilir çıktı");
  });

  it("describes clean-version lineage without exposing technical identifiers", () => {
    const copy = cleaningVersionCopy({ state: "COMPLETED", rawVersionId: "raw-secret", rawRowCount: 11, cleanVersionId: "clean-secret", cleanRowCount: 10, changes: [], planSteps: [] });
    expect(copy.description).toContain("11 ham kayıttan 10 kayıt");
    expect(copy.description).not.toContain("raw-secret");
  });

  it("does not label the source version as a clean version while inspecting quality", () => {
    expect(datasetVersionStatus("quality")).toBe("Kaynak sürümü");
    expect(datasetVersionStatus("cleaned")).toBe("Clean v2");
  });

  it("uses the dataset identity for previews while retaining the version identity for quality", () => {
    expect(previewDatasetId("dataset_123", "version_456")).toBe("dataset_123");
  });

  it("restores the newest project dataset together with its raw version after a refresh", () => {
    expect(resolveProjectDataset([
      { id: "dataset_new", name: "Eylül satışları", rawVersionId: "version_new" },
      { id: "dataset_old", name: "Ağustos satışları", rawVersionId: "version_old" },
    ])).toEqual({ id: "dataset_new", name: "Eylül satışları", rawVersionId: "version_new" });
  });

  it("keeps the currently selected dataset when it belongs to the selected project", () => {
    expect(resolveProjectDataset([
      { id: "dataset_new", name: "Eylül satışları", rawVersionId: "version_new" },
      { id: "dataset_old", name: "Ağustos satışları", rawVersionId: "version_old" },
    ], "dataset_old")).toEqual({ id: "dataset_old", name: "Ağustos satışları", rawVersionId: "version_old" });
  });

  it("turns a persisted failure code into safe recovery copy", () => {
    expect(importFailureRecovery("CSV_PARSE_ERROR")).toContain("UTF-8 CSV");
    expect(importFailureRecovery("unknown_internal_error")).not.toContain("unknown_internal_error");
  });

  it("describes document and image extraction previews without presenting them as tables", () => {
    expect(sourcePreviewDescription({ datasetId: "pdf_1", columns: ["page", "text"], rows: [], rowCount: 2 })).toContain("belge");
    expect(sourcePreviewDescription({ datasetId: "image_1", columns: ["image", "text", "confidence"], rows: [], rowCount: 1 })).toContain("görsel");
  });

  it("uses source-type-specific inventory copy without exposing OCR content", () => {
    expect(sourceInventoryCopy({ id: "csv", name: "satış", sourceType: "TABLE", readiness: "READY", readinessReason: "TABULAR_PROFILE_READY", summary: { itemCount: 500, fieldCount: 16, qualityIssueCount: 0 } })).toContain("500 kayıt");
    const imageCopy = sourceInventoryCopy({ id: "image", name: "ekran", sourceType: "IMAGE", readiness: "REVIEW_REQUIRED", readinessReason: "OCR_REVIEW_REQUIRED", ocrConfidence: 84.39, summary: { itemCount: 1, fieldCount: 0, qualityIssueCount: 0 } });
    expect(imageCopy).toContain("OCR güveni %84.39");
    expect(imageCopy).not.toContain("çıkarılan metin");
  });

  it("shows a table candidate as review-required rather than an automatic conversion", () => {
    expect(tableCandidateCopy({ id: "image", name: "ekran", sourceType: "IMAGE", readiness: "REVIEW_REQUIRED", readinessReason: "OCR_REVIEW_REQUIRED", summary: { itemCount: 1, fieldCount: 0, qualityIssueCount: 0 }, tableCandidate: { state: "REVIEW_REQUIRED", reason: "Doğrulama gerekir.", rowCount: 3, columnCount: 2 } })).toContain("Tablo adayı: 3 satır · 2 sütun");
  });

  it("explains whether a source will be analysed, needs validation, or cannot be used", () => {
    expect(sourceParticipationCopy({ id: "comment", name: "yorum", sourceType: "IMAGE", sourceKind: "FEEDBACK_IMAGE", readiness: "READY", readinessReason: "TEXT_EXTRACTION_READY", analysisParticipation: "ELIGIBLE", participationReason: "Metin kullanılabilir.", nextAction: "Analize alınacak.", summary: { itemCount: 1, fieldCount: 0, qualityIssueCount: 0 } })).toEqual({ label: "Analize alınacak", tone: "included" });
    expect(sourceParticipationCopy({ id: "table", name: "tablo", sourceType: "IMAGE", sourceKind: "IMAGE_TABLE", readiness: "REVIEW_REQUIRED", readinessReason: "IMAGE_TABLE_VERIFICATION_REQUIRED", analysisParticipation: "VALIDATION_REQUIRED", participationReason: "Doğrulama gerekli.", nextAction: "Önizleyin.", summary: { itemCount: 1, fieldCount: 0, qualityIssueCount: 0 } })).toEqual({ label: "Doğrulama bekliyor", tone: "review" });
    expect(sourceInventoryCopy({ id: "empty", name: "boş", sourceType: "DOCUMENT", sourceKind: "UNREADABLE", readiness: "REVIEW_REQUIRED", readinessReason: "NO_READABLE_CONTENT", analysisParticipation: "UNAVAILABLE", participationReason: "İçerik yok.", nextAction: "Yeniden yükleyin.", summary: { itemCount: 0, fieldCount: 0, qualityIssueCount: 0 } })).toContain("Okunabilir içerik bulunamadı");
  });
});
