import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowDown, ArrowLeft, ArrowRight, Check, CheckCircle2, ChevronDown, CircleAlert, ClipboardList, Clock3, Eye, FileSpreadsheet, FileText, Filter, Folder, History, Image, PencilLine, RefreshCw, ShieldCheck, Upload, XCircle } from "lucide-react";
import { apiPath } from "../../api";
import { DataTable } from "../../components/ui/DataTable";
import { Status } from "../../components/ui/Status";
import { Tabs } from "../../components/ui/Tabs";
import { listProjectInsights, type ProjectInsight } from "../insights/insightApi";
import type { ProjectJob } from "../jobs/jobApi";
import { fetchQuality } from "./qualityApi";
import type { QualitySnapshot } from "./qualityApi";
import { listPendingReviews, listProjectPendingReviews, submitReviewDecision, type PendingReview } from "./reviewApi";
import { createAgenticInsightDraft, createForecastInsightDraft, getAgenticChartPlan, getAgenticChartViewRequestJob, getAgenticSuggestedQuestionsJob, getDataUnderstandingJob, getLatestProjectAllSourceAnalysisResult, getNaturalLanguageFilterPreviewJob, getProjectAllSourceAnalysisResult, getProjectAnalysisResult, getProjectCleaningPlanApplyJob, getProjectCleaningPlanJob, getProjectCleaningSummary, getProjectDatasetPreview, getProjectForecast, getProjectMasterDatasetPlanJob, getProjectSourceCleanOutputExportJob, getProjectSourceGroupOutputExportJob, getProjectTableCandidatePreview, listProjectAllSourceAnalysisHistory, listProjectDatasets, listProjectSourceInventory, previewProjectSourceCleanOutput, previewProjectSourceGroupOutput, publishAgenticInsight, publishForecastInsight, retryProjectDatasetImport, startAgenticChartViewRequestJob, startAgenticSuggestedQuestionsJob, startDataUnderstandingJob, startNaturalLanguageFilterPreviewJob, startProjectAgenticAnalysisJob, startProjectAllSourceAgenticAnalysisJob, startProjectCleaningPlanApplyJob, startProjectCleaningPlanJob, startProjectMasterDatasetPlanJob, startProjectSourceCleanOutputExportJob, startProjectSourceGroupOutputExportJob, submitCleaningPlanForReview, submitProjectMasterDatasetPlanForReview, submitProjectTableCandidateReview, type AgenticChartPlan, type AgenticInsightDraft, type ChartViewRequestResult, type CleanedVersionResult, type CleaningPlan, type DataUnderstandingResult, type MasterDatasetPlan, type NaturalLanguageFilterPreview, type ProjectAllSourceAnalysis, type ProjectAllSourceAnalysisHistoryItem, type ProjectAnalysisResult, type ProjectCleaningSummary, type ProjectDatasetPreview, type ProjectDatasetSummary, type ProjectForecast, type ProjectSourceInventoryItem, type ProjectSourceOutputExport, type ProjectTableCandidatePreview, type SourceCleanOutputPreview } from "../projects/projectDatasetApi";

const dataTabs = [
  { id: "original", label: "Kaynak veri" },
  { id: "cleaned", label: "Temizlenmiş veri" },
  { id: "changes", label: "Değişiklikler" },
  { id: "quality", label: "Kalite sorunları" },
  { id: "analysis", label: "Analiz" },
];

export function datasetVersionStatus(activeTab: string) {
  if (activeTab === "original") return "Salt okunur kaynak sürümü";
  if (activeTab === "cleaned") return "Clean v2";
  return "Kaynak sürümü";
}

export function previewDatasetId(datasetId?: string, datasetVersionId?: string) {
  return datasetId ?? datasetVersionId;
}

export function sourcePreviewDescription(preview?: ProjectDatasetPreview) {
  if (preview?.columns.join(",") === "page,text") return "Bu belge kaynağından çıkarılan metin, sayfa bazında salt okunur gösterilir.";
  if (preview?.columns.join(",") === "image,text,confidence") return "Bu görsel kaynağından OCR ile çıkarılan metin ve güven düzeyi salt okunur gösterilir.";
  return "Tablo kaynağının satırları salt okunur gösterilir.";
}

export function resolveProjectDataset(items: ProjectDatasetSummary[], selectedDatasetId?: string) {
  return items.find((item) => item.id === selectedDatasetId) ?? items[0];
}

export function sourceInventoryCopy(item: ProjectSourceInventoryItem) {
  if (item.sourceKind === "UNREADABLE") return "Okunabilir içerik bulunamadı; bu kaynak şu anda analizde kullanılamaz.";
  if (item.sourceKind === "IMAGE_TABLE") return `Görsel · OCR güveni %${item.ocrConfidence ?? "—"} · Tablo olarak doğrulama bekliyor`;
  if (item.sourceKind === "FEEDBACK_IMAGE") return `Görsel · OCR güveni %${item.ocrConfidence ?? "—"} · Yorum ve serbest metin kaynağı olarak algılandı`;
  if (item.sourceKind === "DOCUMENT_TABLE") return `Belge · ${item.summary.itemCount} sayfa · Tablo olarak doğrulama bekliyor`;
  if (item.sourceKind === "DOCUMENT_TEXT") return `Belge · ${item.summary.itemCount} sayfa · Metin kaynağı olarak algılandı`;
  const type = item.sourceType === "TABLE" ? "Tablo" : item.sourceType === "IMAGE" ? "Görsel" : "Belge";
  if (item.sourceType === "IMAGE") return `${type} · OCR güveni %${item.ocrConfidence ?? "—"} · İçerik sınıflandırılıyor`;
  if (item.sourceType === "DOCUMENT") return `${type} · ${item.summary.itemCount} sayfa · İçerik sınıflandırılıyor`;
  const quality = item.summary.qualityIssueCount ? ` · ${item.summary.qualityIssueCount} kalite notu` : "";
  return `${type} · ${item.summary.itemCount} kayıt · ${item.summary.fieldCount} alan${quality} · Analize hazır`;
}

export function sourceParticipationCopy(item: ProjectSourceInventoryItem) {
  if (item.analysisParticipation === "VALIDATION_REQUIRED") return { label: "Doğrulama bekliyor", tone: "review" };
  if (item.analysisParticipation === "UNAVAILABLE") return { label: "Şu an kullanılamıyor", tone: "unavailable" };
  return { label: "Analize alınacak", tone: "included" };
}

export function sourceFormatCopy(item: ProjectSourceInventoryItem) {
  const name = item.name.toLocaleLowerCase("tr-TR");
  if (item.sourceKind === "IMAGE_TABLE") return "Görsel tablo";
  if (item.sourceKind === "FEEDBACK_IMAGE") return "Görsel yorumlar";
  if (item.sourceType === "IMAGE") return "Görsel";
  if (item.sourceType === "DOCUMENT") return name.endsWith(".pdf") ? "PDF" : "Belge";
  if (/\.(xlsx?|xlsm)$/i.test(name)) return "Excel";
  if (/\.json$/i.test(name)) return "JSON";
  if (/\.(csv|tsv)$/i.test(name)) return "CSV";
  return "Tablo";
}

export function sourceRecordCopy(item: ProjectSourceInventoryItem, structuredRowCount?: number) {
  if (structuredRowCount !== undefined) return `${structuredRowCount} ${item.sourceKind === "FEEDBACK_IMAGE" ? "yorum" : "kayıt"}`;
  if (item.sourceKind === "FEEDBACK_IMAGE") return `${item.summary.itemCount} görsel`;
  if (item.sourceType === "DOCUMENT") return `${item.summary.itemCount} sayfa`;
  return `${item.summary.itemCount} kayıt`;
}

type SourceGroup = { key: "IMAGE" | "TABLE" | "DOCUMENT"; label: string; items: ProjectSourceInventoryItem[] };
type SourceGroupOutput = { columns: string[]; rows: Array<Record<string, string>>; rowCount: number; structuredSourceCount: number; pendingSourceCount: number };
const analysisPollDelay = 900;

function wait(ms: number) {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

function sourceGroupLabel(key: SourceGroup["key"]) {
  if (key === "IMAGE") return "Görseller";
  if (key === "TABLE") return "Tablolar";
  return "Belgeler";
}

function sourceGroupRecordLabel(key?: SourceGroup["key"]) {
  if (key === "IMAGE") return "Görsel yorum kayıtları";
  if (key === "TABLE") return "Tablo kayıtları";
  return "Belge kayıtları";
}

function sourceIcon(item: ProjectSourceInventoryItem, size = 18) {
  if (item.sourceType === "IMAGE") return <Image size={size} aria-hidden="true" />;
  if (item.sourceType === "DOCUMENT") return <FileText size={size} aria-hidden="true" />;
  return <FileSpreadsheet size={size} aria-hidden="true" />;
}

export function sourceCleanOutputName(sourceName: string) {
  const readableName = sourceName.replace(/\.(png|jpe?g|pdf)$/i, "").trim() || "Kaynak";
  return `${readableName} — işlenebilir çıktı`;
}

export function tableCandidateCopy(item: ProjectSourceInventoryItem) {
  if (!item.tableCandidate || item.tableCandidate.state === "NOT_TABULAR") return null;
  return `Tablo adayı: ${item.tableCandidate.rowCount} satır · ${item.tableCandidate.columnCount} sütun. ${item.tableCandidate.reason}`;
}

export function masterDatasetPlanCopy(plan: MasterDatasetPlan, datasets: ProjectDatasetSummary[]) {
  const masterName = datasets.find((dataset) => dataset.id === plan.masterDatasetId)?.name ?? "Bir ana tablo";
  if (plan.state === "NO_ELIGIBLE_DATASETS") return { title: "Ana veri için uygun tablo yok", description: plan.summary, masterName };
  return { title: "Ana veri önerisi", description: plan.summary, masterName };
}

export function importFailureRecovery(errorCode?: string) {
  const recovery = {
    CSV_PARSE_ERROR: "Başlık içeren UTF-8 CSV dosyasını yeniden yükleyin.",
    ENCODING_ERROR: "Dosyayı UTF-8 olarak kaydedip yeniden deneyin.",
    INSUFFICIENT_DATA: "Daha fazla geçerli kayıt ekleyip yeniden deneyin.",
  } as Record<string, string>;
  return recovery[errorCode ?? ""] ?? "İçe aktarmayı yeniden deneyin; sorun sürerse veri dosyasını gözden geçirin.";
}

export function agenticAnalysisCopy(result: ProjectAnalysisResult) {
  const plan = result.planState === "COMPLETED" ? "AI, bu veri yapısına uygun analiz adımlarını seçti." : "Veri yapısına göre güvenli analiz adımları seçildi.";
  const completed = result.toolRuns.length ? `${result.toolRuns.length} kontrol tamamlandı.` : "Bu veri için çalıştırılabilir sayısal kontrol bulunmadı.";
  const skipped = result.skippedIntents.length ? ` ${result.skippedIntents.length} inceleme türü için güvenli araç henüz olmadığı için sonuç üretilmedi.` : "";
  return { plan, completed: `${completed}${skipped}` };
}

type AnalysisStepRow = { id: string; title: string; detail: string; state: "completed" | "skipped" };
type AllSourceAnalysisRow = { id: string; name: string; state: "completed" | "review"; summary: string; detail: string; evidenceSteps: string[]; jobId?: string };
export type AnalysisComparisonReturn = { jobId: string; createdAt?: string; datasetIds: string[]; result: ProjectAllSourceAnalysis; datasetId: string; sourceName: string };
type AllSourceAnalysisScopeRow = { id: string; name: string; state: "completed" | "review" | "pending"; status: string };
type ProjectAnalysisProgress = { parent?: ProjectJob; children: ProjectJob[]; activeChildCount: number; completedChildCount: number; failedChildCount: number };

export function analysisToolLabel(toolName: string) {
  const labels: Record<string, string> = {
    "trend.v1": "Trend kontrolü",
    "outliers.v1": "Sıradışı değer kontrolü",
    "group_mean.v1": "Kırılım karşılaştırması",
    "correlation.v1": "İlişki kontrolü",
    "quality.review.v1": "Kalite özeti",
    "qualitative.review.v1": "Metin tekrarları",
    "forecast.eligibility.v1": "Tahmin uygunluğu",
    "forecast.selection.v1": "Tahmin seçimi",
  };
  return labels[toolName] ?? toolName;
}

export function analysisIntentLabel(intent: string) {
  const labels: Record<string, string> = {
    trend: "Trend incelemesi",
    distribution: "Dağılım incelemesi",
    comparison: "Karşılaştırma incelemesi",
    relationship: "İlişki incelemesi",
    qualitative: "Metin incelemesi",
    quality: "Kalite incelemesi",
    forecast_eligibility: "Tahmin uygunluğu",
    forecast: "Tahmin incelemesi",
  };
  return labels[intent] ?? intent;
}

export function analysisStepRows(result?: ProjectAnalysisResult): AnalysisStepRow[] {
  if (!result) return [];
  return [
    ...result.toolRuns.map((run) => ({
      id: run.id,
      title: analysisToolLabel(run.toolName),
      detail: "Doğrulanmış kontrol tamamlandı.",
      state: "completed" as const,
    })),
    ...result.skippedIntents.map((item, index) => ({
      id: `skipped-${item.intent}-${index}`,
      title: analysisIntentLabel(item.intent),
      detail: item.reason,
      state: "skipped" as const,
    })),
  ];
}

export function allSourceAnalysisRows(result?: ProjectAllSourceAnalysis): AllSourceAnalysisRow[] {
  if (!result) return [];
  return [
    ...result.items.map((item) => {
      const skipped = item.skippedIntents.map((skippedIntent) => analysisIntentLabel(skippedIntent.intent)).join(", ");
      return {
        id: item.datasetId,
        name: item.name,
        state: "completed" as const,
        summary: item.insightId ? "İçgörüye dönüştü" : "Analiz tamamlandı",
        detail: `${item.toolRunCount} doğrulanmış kontrol tamamlandı${skipped ? `; atlanan incelemeler: ${skipped}` : ""}.`,
        evidenceSteps: ["Kaynak", `${item.toolRunCount} kontrol`, "Kanıt paketi", ...(item.insightId ? ["İçgörü"] : [])],
        jobId: item.jobId,
      };
    }),
    ...result.excluded.map((item) => ({
      id: `excluded-${item.datasetId}`,
      name: item.name,
      state: "review" as const,
      summary: "Analize alınamadı",
      detail: item.reason,
      evidenceSteps: ["Kaynak", "Kontrol gerekli"],
    })),
  ];
}

export function allSourceAnalysisScopeRows(scopeIds: string[], sources: ProjectSourceInventoryItem[], result: ProjectAllSourceAnalysis | undefined, state: "running" | "completed" | "error"): AllSourceAnalysisScopeRow[] {
  const resultIds = [...(result?.items.map((item) => item.datasetId) ?? []), ...(result?.excluded.map((item) => item.datasetId) ?? [])];
  const orderedIds = scopeIds.length ? scopeIds : resultIds;
  return orderedIds.map((id) => {
    const completed = result?.items.find((item) => item.datasetId === id);
    const excluded = result?.excluded.find((item) => item.datasetId === id);
    const name = completed?.name ?? excluded?.name ?? sources.find((item) => item.id === id)?.name ?? "Seçili kaynak";
    if (completed) return { id, name, state: "completed", status: completed.insightId ? "Kanıt paketi ve içgörü hazır" : "Kanıt paketi hazır" };
    if (excluded) return { id, name, state: "review", status: excluded.reason };
    return { id, name, state: "pending", status: state === "error" ? "Analiz tamamlanamadı" : "Analiz bekliyor" };
  });
}

export function projectAnalysisScopeChange(scopeIds: string[], sources: ProjectSourceInventoryItem[], result?: ProjectAllSourceAnalysis) {
  const historicalScope = new Set(scopeIds);
  const currentById = new Map(sources.map((source) => [source.id, source]));
  const historicallyExcluded = new Set(result?.excluded.map((item) => item.datasetId) ?? []);
  const added = sources.filter((source) => source.analysisParticipation === "ELIGIBLE" && !historicalScope.has(source.id));
  const regained = sources.filter((source) => source.analysisParticipation === "ELIGIBLE" && historicalScope.has(source.id) && historicallyExcluded.has(source.id));
  const removedIds = scopeIds.filter((id) => !currentById.has(id));
  const unavailable = scopeIds.map((id) => currentById.get(id)).filter((source): source is ProjectSourceInventoryItem => Boolean(source && source.analysisParticipation !== "ELIGIBLE"));
  const changes = [
    ...(added.length ? [`${added.length} yeni kaynak bu geçmiş çalışmaya dahil değil`] : []),
    ...(regained.length ? [`${regained.length} kaynak yeniden analize hazır`] : []),
    ...(removedIds.length ? [`${removedIds.length} eski kaynak artık projede bulunmuyor`] : []),
    ...(unavailable.length ? [`${unavailable.length} kaynak artık analize hazır değil`] : []),
  ];
  return {
    added,
    regained,
    removedIds,
    unavailable,
    changed: changes.length > 0,
    copy: changes.length ? `Kapsam değişti: ${changes.join("; ")}.` : "Kapsam değişmedi; güncel kaynaklar bu çalışmanın kapsamıyla eşleşiyor.",
  };
}

export function projectAnalysisReanalysisIds(scopeIds: string[], sources: ProjectSourceInventoryItem[], result?: ProjectAllSourceAnalysis) {
  const historicalScope = new Set(scopeIds);
  const historicallyExcluded = new Set(result?.excluded.map((item) => item.datasetId) ?? []);
  return sources
    .filter((source) => source.analysisParticipation === "ELIGIBLE" && (!historicalScope.has(source.id) || historicallyExcluded.has(source.id)))
    .map((source) => source.id);
}

export function projectAnalysisRunDate(value?: string) {
  if (!value) return "Zaman kaydı bulunmuyor";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Zaman kaydı okunamadı";
  return new Intl.DateTimeFormat("tr-TR", { dateStyle: "medium", timeStyle: "short" }).format(date);
}

export function projectAnalysisHistoryDifference(currentIds: string[], previousIds?: string[]) {
  if (!previousIds) return { addedIds: [], removedIds: [], copy: "İlk kayıtlı proje analizi." };
  const current = new Set(currentIds);
  const previous = new Set(previousIds);
  const addedIds = [...current].filter((id) => !previous.has(id));
  const removedIds = [...previous].filter((id) => !current.has(id));
  if (!addedIds.length && !removedIds.length) return { addedIds, removedIds, copy: "Önceki çalışma ile aynı kaynak kapsamı." };
  const changes = [
    ...(addedIds.length ? [`${addedIds.length} kaynak eklendi`] : []),
    ...(removedIds.length ? [`${removedIds.length} kaynak çıkarıldı`] : []),
  ];
  return { addedIds, removedIds, copy: `Önceki çalışmaya göre ${changes.join(" · ")}.` };
}

export function projectAnalysisCoverage(sources: ProjectSourceInventoryItem[], history: ProjectAllSourceAnalysisHistoryItem[]) {
  const eligibleSources = sources.filter((source) => source.analysisParticipation === "ELIGIBLE");
  const unavailableSources = sources.filter((source) => source.analysisParticipation !== "ELIGIBLE");
  const latest = history[0];
  if (latest && !latest.result) {
    return { available: false as const, eligibleSources, unavailableSources, latestSources: [], olderSources: [], unseenSources: [], olderEvidenceAt: {} as Record<string, string | undefined> };
  }
  const latestIds = new Set(latest?.result?.items.map((item) => item.datasetId) ?? []);
  const olderIds = new Set(history.slice(1).flatMap((item) => item.result?.items.map((result) => result.datasetId) ?? []));
  const latestSources = eligibleSources.filter((source) => latestIds.has(source.id));
  const olderSources = eligibleSources.filter((source) => !latestIds.has(source.id) && olderIds.has(source.id));
  const unseenSources = eligibleSources.filter((source) => !latestIds.has(source.id) && !olderIds.has(source.id));
  const olderEvidenceAt = Object.fromEntries(olderSources.map((source) => {
    const evidenceRun = history.slice(1).find((item) => item.result?.items.some((result) => result.datasetId === source.id));
    return [source.id, evidenceRun?.createdAt];
  }));
  return { available: true as const, eligibleSources, unavailableSources, latestSources, olderSources, unseenSources, olderEvidenceAt };
}

export function projectAnalysisEvidenceComparisons(result: ProjectAllSourceAnalysis | undefined, currentJobId: string | undefined, history: ProjectAllSourceAnalysisHistoryItem[]) {
  if (!result) return [];
  const currentIndex = currentJobId ? history.findIndex((item) => item.jobId === currentJobId) : -1;
  const previousRuns = currentIndex >= 0 ? history.slice(currentIndex + 1) : history.filter((item) => item.jobId !== currentJobId);
  return result.items.map((item) => {
    const previousRun = previousRuns.find((run) => run.result?.items.some((candidate) => candidate.datasetId === item.datasetId));
    const previousItem = previousRun?.result?.items.find((candidate) => candidate.datasetId === item.datasetId);
    if (!previousItem) return { datasetId: item.datasetId, state: "first_evidence" as const, label: "İlk kanıt paketi", detail: "Bu kaynak için görünür geçmişte daha eski başarılı bir kanıt bulunmuyor.", previousJobId: undefined, previousCreatedAt: undefined };
    const previous = { previousJobId: previousRun?.jobId, previousCreatedAt: previousRun?.createdAt };
    if (!item.insightId || !previousItem.insightId) return { datasetId: item.datasetId, state: "not_comparable" as const, label: "Karşılaştırma sınırlı", detail: "Çalışmalardan en az biri kalıcı bir içgörü kimliği taşımıyor.", ...previous };
    if (item.insightId === previousItem.insightId) return { datasetId: item.datasetId, state: "revalidated" as const, label: "Yeniden doğrulandı", detail: "Aynı kalıcı içgörü yeniden üretildi; yeni bir içgörü kaydı oluşmadı.", ...previous };
    return { datasetId: item.datasetId, state: "new_insight" as const, label: "Yeni içgörü", detail: "Kalıcı içgörü kimliği önceki başarılı çalışmadan farklı.", ...previous };
  });
}

export function projectAnalysisEvidencePosition(datasetId: string, currentJobId: string | undefined, history: ProjectAllSourceAnalysisHistoryItem[]) {
  const entries = projectAnalysisEvidenceHistory(datasetId, currentJobId, history);
  if (!entries.length) return undefined;
  return { position: entries.findIndex((item) => item.isCurrent) + 1, total: entries.length };
}

export function projectAnalysisEvidenceHistory(datasetId: string, currentJobId: string | undefined, history: ProjectAllSourceAnalysisHistoryItem[], currentCreatedAt?: string) {
  if (!currentJobId) return [];
  const entries = history
    .filter((item) => item.result?.items.some((result) => result.datasetId === datasetId))
    .map((item) => ({ jobId: item.jobId, createdAt: item.createdAt, isCurrent: item.jobId === currentJobId }));
  const currentIndex = entries.findIndex((item) => item.isCurrent);
  if (currentIndex < 0) entries.unshift({ jobId: currentJobId, createdAt: currentCreatedAt, isCurrent: true });
  else if (!entries[currentIndex].createdAt && currentCreatedAt) entries[currentIndex] = { ...entries[currentIndex], createdAt: currentCreatedAt };
  return entries;
}

export function projectAnalysisEvidenceTimeline(datasetId: string, currentJobId: string | undefined, currentResult: ProjectAllSourceAnalysis | undefined, history: ProjectAllSourceAnalysisHistoryItem[], currentCreatedAt?: string) {
  return projectAnalysisEvidenceHistory(datasetId, currentJobId, history, currentCreatedAt).map((entry) => {
    const runResult = entry.isCurrent ? currentResult : history.find((item) => item.jobId === entry.jobId)?.result;
    const comparison = projectAnalysisEvidenceComparisons(runResult, entry.jobId, history).find((item) => item.datasetId === datasetId);
    return { ...entry, state: comparison?.state ?? "not_comparable" as const, label: comparison?.label ?? "Karşılaştırma sınırlı" };
  });
}

export function isProjectAnalysisEvidenceAttention(state: string) {
  return state === "new_insight" || state === "not_comparable";
}

export function projectAnalysisEvidenceAttentionCount<T extends { state: string }>(timeline: T[]) {
  return timeline.filter((item) => isProjectAnalysisEvidenceAttention(item.state)).length;
}

export function projectAnalysisEvidenceAttentionPositionLabel(attentionIndex: number, attentionCount: number) {
  if (attentionIndex < 0 || attentionCount <= 1) return "";
  const position = Math.min(attentionIndex + 1, attentionCount);
  return `, dikkat sırası ${position}/${attentionCount}`;
}

export function projectAnalysisEvidenceAttentionStatus(attentionIndex: number, attentionCount: number, attentionLabel?: string) {
  if (attentionCount <= 1) return "";
  const position = Math.min(Math.max(attentionIndex + 1, 1), attentionCount);
  const status = `Dikkat paketi ${position}/${attentionCount}`;
  return attentionLabel ? `${status} · ${attentionLabel}` : status;
}

function projectAnalysisEvidenceAttentionTargetIndex(attentionIndex: number, attentionCount: number, direction: "previous" | "next") {
  if (attentionCount <= 1) return undefined;
  const currentIndex = Math.min(Math.max(attentionIndex, 0), attentionCount - 1);
  return direction === "previous" ? (currentIndex - 1 + attentionCount) % attentionCount : (currentIndex + 1) % attentionCount;
}

export function projectAnalysisEvidenceAttentionTargetPosition(attentionIndex: number, attentionCount: number, direction: "previous" | "next") {
  const targetIndex = projectAnalysisEvidenceAttentionTargetIndex(attentionIndex, attentionCount, direction);
  if (targetIndex === undefined) return "";
  return `${targetIndex + 1}/${attentionCount}`;
}

export function projectAnalysisEvidenceAttentionTargetDescription<T extends { createdAt?: string; label: string }>(entries: T[], attentionIndex: number, direction: "previous" | "next") {
  const targetIndex = projectAnalysisEvidenceAttentionTargetIndex(attentionIndex, entries.length, direction);
  if (targetIndex === undefined) return "";
  const target = entries[targetIndex];
  return `${targetIndex + 1}/${entries.length}, ${projectAnalysisRunDate(target.createdAt)}, ${target.label}`;
}

export function projectAnalysisEvidenceAttentionTargetTitle(direction: "previous" | "next", description: string) {
  const label = direction === "previous" ? "Önceki dikkat paketi" : "Sonraki dikkat paketi";
  return description ? `${label}: ${description}` : label;
}

export function focusProjectAnalysisEvidenceAttention(details: HTMLDetailsElement | null, direction: "first" | "last" | "previous" | "next") {
  if (!details) return undefined;
  const targets = Array.from(details.querySelectorAll<HTMLElement>("[data-evidence-attention-target]"));
  if (!targets.length) return undefined;
  const storedIndex = Number.parseInt(details.dataset.attentionIndex ?? "0", 10);
  const currentIndex = Number.isFinite(storedIndex) ? Math.min(Math.max(storedIndex, 0), targets.length - 1) : 0;
  const targetIndex = direction === "first" ? 0 : direction === "last" ? targets.length - 1 : direction === "previous" ? (currentIndex - 1 + targets.length) % targets.length : (currentIndex + 1) % targets.length;
  details.dataset.attentionIndex = String(targetIndex);
  targets[targetIndex]?.focus();
  return targetIndex;
}

export function focusProjectAnalysisEvidenceAttentionByKey(details: HTMLDetailsElement | null, key: string) {
  if (key === "ArrowLeft") return focusProjectAnalysisEvidenceAttention(details, "previous");
  if (key === "ArrowRight") return focusProjectAnalysisEvidenceAttention(details, "next");
  if (key === "Home") return focusProjectAnalysisEvidenceAttention(details, "first");
  if (key === "End") return focusProjectAnalysisEvidenceAttention(details, "last");
  return undefined;
}

export function closeProjectAnalysisEvidenceHistory(details: HTMLDetailsElement | null) {
  if (!details?.open) return false;
  details.open = false;
  details.querySelector<HTMLElement>("summary")?.focus();
  return true;
}

export function projectAnalysisEvidenceNeighbors<T extends { isCurrent: boolean }>(timeline: T[]) {
  const currentIndex = timeline.findIndex((item) => item.isCurrent);
  if (currentIndex < 0) return { newer: undefined, older: undefined };
  return { newer: timeline[currentIndex - 1], older: timeline[currentIndex + 1] };
}

export function projectAnalysisEvidenceSummary(result: ProjectAllSourceAnalysis | undefined, currentJobId: string | undefined, history: ProjectAllSourceAnalysisHistoryItem[]) {
  const comparisons = projectAnalysisEvidenceComparisons(result, currentJobId, history);
  return {
    newInsightCount: comparisons.filter((item) => item.state === "new_insight").length,
    revalidatedCount: comparisons.filter((item) => item.state === "revalidated").length,
    firstEvidenceCount: comparisons.filter((item) => item.state === "first_evidence").length,
    notComparableCount: comparisons.filter((item) => item.state === "not_comparable").length,
  };
}

export function projectAnalysisHistoryChanges(history: ProjectAllSourceAnalysisHistoryItem[]) {
  return history.filter((item) => {
    const summary = projectAnalysisEvidenceSummary(item.result, item.jobId, history);
    return summary.newInsightCount > 0 || summary.notComparableCount > 0;
  });
}

export function projectAnalysisEvidenceFocus(result: ProjectAllSourceAnalysis | undefined, currentJobId: string | undefined, history: ProjectAllSourceAnalysisHistoryItem[]) {
  const sourceNames = new Map(result?.items.map((item) => [item.datasetId, item.name]) ?? []);
  return projectAnalysisEvidenceComparisons(result, currentJobId, history)
    .filter((item) => item.state === "new_insight" || item.state === "not_comparable")
    .map((item) => ({ datasetId: item.datasetId, name: sourceNames.get(item.datasetId) ?? "İlgili kaynak", state: item.state, label: item.label }));
}

export function appendProjectAnalysisComparisonTrail(current: AnalysisComparisonReturn[], target: AnalysisComparisonReturn, limit = 4) {
  const boundedLimit = Math.max(1, limit);
  const next = [...current, target];
  if (next.length <= boundedLimit) return next;
  if (boundedLimit === 1) return [next[0]];
  return [next[0], ...next.slice(-(boundedLimit - 1))];
}

export function projectAnalysisComparisonReturnTarget(trail: AnalysisComparisonReturn[], destination: "previous" | "origin") {
  if (!trail.length) return undefined;
  return destination === "origin" ? trail[0] : trail[trail.length - 1];
}

function focusAnalysisResult(datasetId: string) {
  const target = document.getElementById(`analysis-result-${encodeURIComponent(datasetId)}`);
  target?.scrollIntoView?.({ block: "center" });
  target?.focus();
}

export function projectAnalysisStepLabel(step: string) {
  const labels: Record<string, string> = {
    "project-analysis-planning": "Proje kapsamı hazırlanıyor",
    "project-analysis-sources": "Kaynak işleri çalışıyor",
    "project-analysis-evidence": "Kanıt paketi kaydediliyor",
    "project-analysis-complete": "Proje analizi tamamlandı",
    "analysis-query": "Kapsam hazırlanıyor",
    "analysis-planning": "Analiz planı hazırlanıyor",
    "analysis-tools": "Kontroller çalışıyor",
    "analysis-evidence": "Kanıt kaydediliyor",
    "analysis-complete": "Kaynak analizi tamamlandı",
    "agentic-analysis": "Kaynak analizi çalışıyor",
    analysis: "Kaynak analizi çalışıyor",
  };
  return labels[step] ?? step.replace(/[-_:]/g, " ");
}

export function projectAnalysisProgress(jobs: ProjectJob[] = []): ProjectAnalysisProgress {
  const activeProjectJobs = jobs.filter((job) => job.scope === "project" && job.currentStep.startsWith("project-analysis-") && !["COMPLETED", "CANCELLED"].includes(job.state));
  const completedProjectJobs = jobs.filter((job) => job.scope === "project" && job.currentStep.startsWith("project-analysis-"));
  const parent = activeProjectJobs[0] ?? completedProjectJobs[0];
  const children = parent ? jobs.filter((job) => job.scope === "source" && (job.parentJobId === parent.id || (job.jobGroupId && job.jobGroupId === parent.jobGroupId))) : [];
  return {
    parent,
    children,
    activeChildCount: children.filter((job) => !["COMPLETED", "FAILED", "CANCELLED"].includes(job.state)).length,
    completedChildCount: children.filter((job) => job.state === "COMPLETED").length,
    failedChildCount: children.filter((job) => job.state === "FAILED").length,
  };
}

export function agenticInsightDraftCopy(draft: AgenticInsightDraft) {
  return { title: draft.title, limitation: draft.evidence.limitations[0] ?? "Bu bulgu yalnız seçili proje verisine dayanır." };
}

type QualityStatus = "idle" | "loading" | "loaded" | "error" | "not_applicable";
type DataSectionStatus = "idle" | "loading" | "loaded" | "refreshing" | "error";
type PreviewStatus = "idle" | "loading" | "loaded" | "refreshing" | "error";
type CleaningSummaryStatus = "idle" | "loading" | "loaded" | "refreshing" | "error";

export function DataHub({ onOpenReview, onOpenInsights, onAddDataset, datasetId, datasetVersionId, datasetName, companyName, projectName, workspaceId, projectId, projectJobs = [] }: { onOpenReview: () => void; onOpenInsights?: () => void; onAddDataset?: () => void; datasetId?: string; datasetVersionId?: string; datasetName?: string; companyName?: string; projectName?: string; workspaceId?: string; projectId?: string; projectJobs?: ProjectJob[] }) {
  const [activeTab, setActiveTab] = useState("original");
  const [qualityStatus, setQualityStatus] = useState<QualityStatus>(datasetVersionId ? "loading" : "idle");
  const [qualitySnapshot, setQualitySnapshot] = useState<QualitySnapshot | undefined>();
  const [qualityError, setQualityError] = useState<string | undefined>();
  const [projectDatasets, setProjectDatasets] = useState<ProjectDatasetSummary[]>([]);
  const [sourceInventory, setSourceInventory] = useState<ProjectSourceInventoryItem[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string | undefined>(datasetId);
  const [selectedDatasetVersionId, setSelectedDatasetVersionId] = useState<string | undefined>(datasetVersionId);
  const [preview, setPreview] = useState<ProjectDatasetPreview>();
  const [previewStatus, setPreviewStatus] = useState<PreviewStatus>("idle");
  const [cleaningSummary, setCleaningSummary] = useState<ProjectCleaningSummary>();
  const [cleaningSummaryStatus, setCleaningSummaryStatus] = useState<CleaningSummaryStatus>("idle");
  const [retryState, setRetryState] = useState<"idle" | "submitting" | "error">("idle");
  const [projectDatasetsStatus, setProjectDatasetsStatus] = useState<DataSectionStatus>(projectId ? "loading" : "idle");
  const [sourceInventoryStatus, setSourceInventoryStatus] = useState<DataSectionStatus>(projectId ? "loading" : "idle");
  const [persistedInsightsStatus, setPersistedInsightsStatus] = useState<DataSectionStatus>(projectId ? "loading" : "idle");
  const [analysisHistoryStatus, setAnalysisHistoryStatus] = useState<DataSectionStatus>(projectId ? "loading" : "idle");
  const [sourceGroupReloadKey, setSourceGroupReloadKey] = useState(0);
  const [advancedToolsOpen, setAdvancedToolsOpen] = useState(false);
  const [analysisState, setAnalysisState] = useState<"idle" | "running" | "completed" | "error">("idle");
  const [analysisMessage, setAnalysisMessage] = useState("");
  const [analysisPlanMessage, setAnalysisPlanMessage] = useState("");
  const [analysisJobId, setAnalysisJobId] = useState<string>();
  const [analysisResult, setAnalysisResult] = useState<ProjectAnalysisResult>();
  const [insightDraft, setInsightDraft] = useState<AgenticInsightDraft>();
  const [insightDraftMessage, setInsightDraftMessage] = useState("");
  const [insightPublishState, setInsightPublishState] = useState<"idle" | "publishing" | "published" | "error">("idle");
  const [suggestedQuestions, setSuggestedQuestions] = useState<string[]>([]);
  const [chartPlan, setChartPlan] = useState<AgenticChartPlan>();
  const [forecast, setForecast] = useState<ProjectForecast>();
  const [forecastInsightDraft, setForecastInsightDraft] = useState<AgenticInsightDraft>();
  const [forecastPublishState, setForecastPublishState] = useState<"idle" | "publishing" | "published" | "error">("idle");
  const [forecastInsightMessage, setForecastInsightMessage] = useState("");
  const [chartRequest, setChartRequest] = useState("");
  const [chartRequestState, setChartRequestState] = useState<"idle" | "loading" | "error">("idle");
  const [chartRequestMessage, setChartRequestMessage] = useState("");
  const [filterRequest, setFilterRequest] = useState("");
  const [filterPreview, setFilterPreview] = useState<NaturalLanguageFilterPreview>();
  const [filterState, setFilterState] = useState<"idle" | "loading" | "error">("idle");
  const [understanding, setUnderstanding] = useState<DataUnderstandingResult>();
  const [understandingState, setUnderstandingState] = useState<"idle" | "running" | "error">("idle");
  const [cleaningPlan, setCleaningPlan] = useState<CleaningPlan>();
  const [planState, setPlanState] = useState<"idle" | "running" | "error">("idle");
  const [cleaningApplyState, setCleaningApplyState] = useState<"idle" | "running" | "completed" | "error">("idle");
  const [cleaningApplyMessage, setCleaningApplyMessage] = useState("");
  const [masterDatasetPlan, setMasterDatasetPlan] = useState<MasterDatasetPlan>();
  const [masterPlanState, setMasterPlanState] = useState<"idle" | "running" | "error">("idle");
  const [masterPlanReviewState, setMasterPlanReviewState] = useState<"idle" | "submitting" | "submitted" | "error">("idle");
  const [reviewSubmitted, setReviewSubmitted] = useState(false);
  const [tableCandidatePreview, setTableCandidatePreview] = useState<ProjectTableCandidatePreview>();
  const [tableCandidateIndexes, setTableCandidateIndexes] = useState<Record<string, number>>({});
  const [tableCandidateState, setTableCandidateState] = useState<"idle" | "loading" | "submitting" | "error" | "submitted">("idle");
  const [tableCandidateMessage, setTableCandidateMessage] = useState("");
  const [sourceOutputState, setSourceOutputState] = useState<"idle" | "creating" | "error" | "created">("idle");
  const [sourceOutputMessage, setSourceOutputMessage] = useState("");
  const [sourceOutputDownloadUrl, setSourceOutputDownloadUrl] = useState("");
  const [sourceOutputPreview, setSourceOutputPreview] = useState<SourceCleanOutputPreview>();
  const [sourceGroupOutput, setSourceGroupOutput] = useState<SourceGroupOutput>();
  const [isStructuredDataExpanded, setIsStructuredDataExpanded] = useState(false);
  const [allSourceAnalysis, setAllSourceAnalysis] = useState<ProjectAllSourceAnalysis>();
  const [allSourceAnalysisState, setAllSourceAnalysisState] = useState<"idle" | "running" | "completed" | "error">("idle");
  const [allSourceAnalysisMessage, setAllSourceAnalysisMessage] = useState("");
  const [allSourceAnalysisJobId, setAllSourceAnalysisJobId] = useState<string>();
  const [allSourceAnalysisCreatedAt, setAllSourceAnalysisCreatedAt] = useState<string>();
  const [allSourceAnalysisRestored, setAllSourceAnalysisRestored] = useState(false);
  const [allSourceAnalysisHistory, setAllSourceAnalysisHistory] = useState<ProjectAllSourceAnalysisHistoryItem[]>([]);
  const [analysisComparisonTrail, setAnalysisComparisonTrail] = useState<AnalysisComparisonReturn[]>([]);
  const [persistedInsights, setPersistedInsights] = useState<ProjectInsight[]>([]);
  const [selectedAnalysisSourceIds, setSelectedAnalysisSourceIds] = useState<string[]>([]);
  const [allSourceAnalysisScopeIds, setAllSourceAnalysisScopeIds] = useState<string[]>([]);
  useEffect(() => {
    setSelectedDatasetId(datasetId);
    setSelectedDatasetVersionId(datasetVersionId);
  }, [datasetId, datasetVersionId, projectId]);
  const activeDatasetId = selectedDatasetId ?? datasetId;
  const activeDatasetVersionId = selectedDatasetVersionId ?? datasetVersionId;
  const projectDataScope = `${workspaceId ?? ""}:${projectId ?? ""}`;
  const projectDataScopeRef = useRef(projectDataScope);
  const projectDatasetsRef = useRef(projectDatasets);
  const sourceInventoryRef = useRef(sourceInventory);
  const persistedInsightsRef = useRef(persistedInsights);
  const allSourceAnalysisHistoryRef = useRef(allSourceAnalysisHistory);
  const analysisSelectionScopeRef = useRef("");
  const selectedDatasetIdRef = useRef(selectedDatasetId);
  const projectDataRequestRef = useRef({ datasets: 0, inventory: 0, insights: 0, analysisHistory: 0 });
  const projectDatasetsControllerRef = useRef<AbortController | undefined>(undefined);
  const sourceInventoryControllerRef = useRef<AbortController | undefined>(undefined);
  const persistedInsightsControllerRef = useRef<AbortController | undefined>(undefined);
  const analysisHistoryControllerRef = useRef<AbortController | undefined>(undefined);
  const allSourceAnalysisRestoreRequestRef = useRef(0);
  const allSourceAnalysisRequestRef = useRef(0);
  const allSourceAnalysisControllerRef = useRef<AbortController | undefined>(undefined);
  const qualityRequestRef = useRef(0);
  const qualityControllerRef = useRef<AbortController | undefined>(undefined);
  const tableCandidatePreviewRequestRef = useRef(0);
  const tableCandidatePreviewControllerRef = useRef<AbortController | undefined>(undefined);
  const tableCandidateSubmissionRequestRef = useRef(0);
  const retryImportRequestRef = useRef(0);
  const filterPreviewRequestRef = useRef(0);
  const filterPreviewControllerRef = useRef<AbortController | undefined>(undefined);
  const dataUnderstandingRequestRef = useRef(0);
  const dataUnderstandingControllerRef = useRef<AbortController | undefined>(undefined);
  const cleaningPlanRequestRef = useRef(0);
  const cleaningPlanControllerRef = useRef<AbortController | undefined>(undefined);
  const cleaningPlanReviewSubmissionRequestRef = useRef(0);
  const cleaningApplyRequestRef = useRef(0);
  const cleaningApplyControllerRef = useRef<AbortController | undefined>(undefined);
  const masterDatasetPlanRequestRef = useRef(0);
  const masterDatasetPlanControllerRef = useRef<AbortController | undefined>(undefined);
  const masterPlanReviewSubmissionRequestRef = useRef(0);
  const sourceCleanOutputRequestRef = useRef(0);
  const sourceCleanOutputControllerRef = useRef<AbortController | undefined>(undefined);
  const sourceGroupExportRequestRef = useRef(0);
  const sourceGroupExportControllerRef = useRef<AbortController | undefined>(undefined);
  const analysisRequestRef = useRef(0);
  const analysisControllerRef = useRef<AbortController | undefined>(undefined);
  const insightPublishRequestRef = useRef(0);
  const forecastPublishRequestRef = useRef(0);
  const chartViewRequestRef = useRef(0);
  const chartViewRequestControllerRef = useRef<AbortController | undefined>(undefined);
  const analysisJobIdRef = useRef(analysisJobId);
  const activeDatasetIdRef = useRef(activeDatasetId);
  projectDataScopeRef.current = projectDataScope;
  projectDatasetsRef.current = projectDatasets;
  sourceInventoryRef.current = sourceInventory;
  persistedInsightsRef.current = persistedInsights;
  allSourceAnalysisHistoryRef.current = allSourceAnalysisHistory;
  selectedDatasetIdRef.current = selectedDatasetId;
  analysisJobIdRef.current = analysisJobId;
  activeDatasetIdRef.current = activeDatasetId;
  const previewId = previewDatasetId(activeDatasetId, activeDatasetVersionId);
  const previewScope = `${workspaceId ?? ""}:${projectId ?? ""}:${previewId ?? ""}`;
  const previewScopeRef = useRef(previewScope);
  const previewRef = useRef(preview);
  const previewRequestRef = useRef(0);
  const previewControllerRef = useRef<AbortController | undefined>(undefined);
  previewScopeRef.current = previewScope;
  previewRef.current = preview;
  const cleaningSummaryScope = `${workspaceId ?? ""}:${projectId ?? ""}:${activeDatasetId ?? ""}`;
  const cleaningSummaryScopeRef = useRef(cleaningSummaryScope);
  const cleaningSummaryRef = useRef(cleaningSummary);
  const cleaningSummaryRequestRef = useRef(0);
  const cleaningSummaryControllerRef = useRef<AbortController | undefined>(undefined);
  cleaningSummaryScopeRef.current = cleaningSummaryScope;
  cleaningSummaryRef.current = cleaningSummary;
  const activeDataset = resolveProjectDataset(projectDatasets, activeDatasetId);
  const activeSource = sourceInventory.find((item) => item.id === activeDatasetId);
  const hasActiveSource = activeSource !== undefined;
  const projectHasNoSources = projectDatasetsStatus === "loaded" && sourceInventoryStatus === "loaded" && projectDatasets.length === 0 && sourceInventory.length === 0 && !activeDatasetId;
  const rowQualityAvailable = activeSource?.sourceType === "TABLE";
  const sourceGroups: SourceGroup[] = (["IMAGE", "TABLE", "DOCUMENT"] as const).map((key) => ({ key, label: sourceGroupLabel(key), items: sourceInventory.filter((item) => item.sourceType === key) }));
  const activeSourceGroup = sourceGroups.find((group) => group.items.some((item) => item.id === activeDatasetId)) ?? sourceGroups.find((group) => group.items.length > 0);
  const sourceGroupExportScope = `${projectDataScope}:${activeSourceGroup?.key ?? ""}`;
  const sourceGroupExportScopeRef = useRef(sourceGroupExportScope);
  sourceGroupExportScopeRef.current = sourceGroupExportScope;
  const activeDatasetName = activeDataset?.name ?? datasetName;
  const failedImport = activeDataset?.importState === "FAILED";
  const isOriginal = activeTab === "original";
  const loadQuality = useCallback(async () => {
    const requestId = ++qualityRequestRef.current;
    qualityControllerRef.current?.abort();
    qualityControllerRef.current = undefined;
    if (!rowQualityAvailable) {
      setQualitySnapshot(undefined);
      setQualityError(undefined);
      setQualityStatus(hasActiveSource ? "not_applicable" : "idle");
      return;
    }
    if (!activeDatasetVersionId) return;
    const controller = new AbortController();
    qualityControllerRef.current = controller;
    setQualityStatus("loading");
    setQualityError(undefined);
    try {
      const snapshot = await fetchQuality(activeDatasetVersionId, fetch, controller.signal);
      if (qualityRequestRef.current !== requestId) return;
      setQualitySnapshot(snapshot);
      setQualityStatus("loaded");
    } catch (error) {
      if (!controller.signal.aborted && qualityRequestRef.current === requestId) {
        setQualityStatus("error");
        setQualityError(error instanceof Error ? error.message : "Kalite bilgisi yüklenemedi.");
      }
    } finally {
      if (qualityControllerRef.current === controller) qualityControllerRef.current = undefined;
    }
  }, [activeDatasetVersionId, rowQualityAvailable, hasActiveSource]);
  useEffect(() => {
    void loadQuality();
    return () => { qualityControllerRef.current?.abort(); qualityControllerRef.current = undefined; qualityRequestRef.current += 1; };
  }, [loadQuality]);
  useEffect(() => {
    setTableCandidatePreview(undefined);
    setTableCandidateState("idle");
    setTableCandidateMessage("");
    return () => {
      tableCandidatePreviewControllerRef.current?.abort();
      tableCandidatePreviewControllerRef.current = undefined;
      tableCandidatePreviewRequestRef.current += 1;
      tableCandidateSubmissionRequestRef.current += 1;
    };
  }, [projectDataScope, activeDatasetId]);
  useEffect(() => {
    setRetryState("idle");
    return () => { retryImportRequestRef.current += 1; };
  }, [projectDataScope, activeDatasetId]);
  useEffect(() => {
    setFilterPreview(undefined);
    setFilterState("idle");
    return () => {
      filterPreviewControllerRef.current?.abort();
      filterPreviewControllerRef.current = undefined;
      filterPreviewRequestRef.current += 1;
    };
  }, [projectDataScope, activeDatasetId]);
  useEffect(() => {
    setUnderstanding(undefined);
    setUnderstandingState("idle");
    return () => {
      dataUnderstandingControllerRef.current?.abort();
      dataUnderstandingControllerRef.current = undefined;
      dataUnderstandingRequestRef.current += 1;
    };
  }, [projectDataScope, activeDatasetId]);
  useEffect(() => {
    setCleaningPlan(undefined);
    setPlanState("idle");
    setReviewSubmitted(false);
    return () => {
      cleaningPlanControllerRef.current?.abort();
      cleaningPlanControllerRef.current = undefined;
      cleaningPlanRequestRef.current += 1;
      cleaningPlanReviewSubmissionRequestRef.current += 1;
    };
  }, [projectDataScope, activeDatasetId]);
  useEffect(() => {
    setCleaningApplyState("idle");
    setCleaningApplyMessage("");
    return () => {
      cleaningApplyControllerRef.current?.abort();
      cleaningApplyControllerRef.current = undefined;
      cleaningApplyRequestRef.current += 1;
    };
  }, [projectDataScope, activeDatasetId]);
  useEffect(() => {
    setMasterDatasetPlan(undefined);
    setMasterPlanState("idle");
    setMasterPlanReviewState("idle");
    return () => {
      masterDatasetPlanControllerRef.current?.abort();
      masterDatasetPlanControllerRef.current = undefined;
      masterDatasetPlanRequestRef.current += 1;
      masterPlanReviewSubmissionRequestRef.current += 1;
    };
  }, [projectDataScope]);
  useEffect(() => {
    setSourceOutputState("idle");
    setSourceOutputMessage("");
    setSourceOutputDownloadUrl("");
    return () => {
      sourceCleanOutputControllerRef.current?.abort();
      sourceCleanOutputControllerRef.current = undefined;
      sourceCleanOutputRequestRef.current += 1;
    };
  }, [projectDataScope, activeDatasetId]);
  useEffect(() => {
    setSourceOutputState("idle");
    setSourceOutputMessage("");
    setSourceOutputDownloadUrl("");
    return () => {
      sourceGroupExportControllerRef.current?.abort();
      sourceGroupExportControllerRef.current = undefined;
      sourceGroupExportRequestRef.current += 1;
    };
  }, [sourceGroupExportScope]);
  useEffect(() => {
    setAnalysisState("idle");
    setAnalysisMessage("");
    setAnalysisPlanMessage("");
    setAnalysisJobId(undefined);
    setAnalysisResult(undefined);
    setInsightDraft(undefined);
    setInsightPublishState("idle");
    setInsightDraftMessage("");
    setSuggestedQuestions([]);
    setChartPlan(undefined);
    setChartRequest("");
    setChartRequestState("idle");
    setChartRequestMessage("");
    setForecast(undefined);
    setForecastInsightDraft(undefined);
    setForecastPublishState("idle");
    setForecastInsightMessage("");
    return () => {
      analysisControllerRef.current?.abort();
      analysisControllerRef.current = undefined;
      analysisRequestRef.current += 1;
      insightPublishRequestRef.current += 1;
      forecastPublishRequestRef.current += 1;
      chartViewRequestControllerRef.current?.abort();
      chartViewRequestControllerRef.current = undefined;
      chartViewRequestRef.current += 1;
    };
  }, [projectDataScope, activeDatasetId]);
  async function loadProjectDatasets(preserveExisting = true) {
    if (!workspaceId || !projectId) {
      projectDatasetsControllerRef.current?.abort();
      projectDatasetsControllerRef.current = undefined;
      setProjectDatasetsStatus("idle");
      return;
    }
    const requestedScope = `${workspaceId}:${projectId}`;
    const requestId = ++projectDataRequestRef.current.datasets;
    const controller = new AbortController();
    projectDatasetsControllerRef.current?.abort();
    projectDatasetsControllerRef.current = controller;
    if (!preserveExisting) { projectDatasetsRef.current = []; setProjectDatasets([]); }
    setProjectDatasetsStatus(projectDatasetsRef.current.length ? "refreshing" : "loading");
    try {
      const items = await listProjectDatasets(workspaceId, projectId, fetch, controller.signal);
      if (projectDataScopeRef.current !== requestedScope || projectDataRequestRef.current.datasets !== requestId) return;
      projectDatasetsRef.current = items;
      setProjectDatasets(items);
      const selected = resolveProjectDataset(items, selectedDatasetIdRef.current ?? datasetId);
      setSelectedDatasetId(selected?.id);
      setSelectedDatasetVersionId(selected?.rawVersionId);
      setProjectDatasetsStatus("loaded");
    } catch {
      if (!controller.signal.aborted && projectDataScopeRef.current === requestedScope && projectDataRequestRef.current.datasets === requestId) setProjectDatasetsStatus("error");
    } finally {
      if (projectDatasetsControllerRef.current === controller) projectDatasetsControllerRef.current = undefined;
    }
  }
  async function loadSourceInventory(preserveExisting = true) {
    if (!workspaceId || !projectId) {
      sourceInventoryControllerRef.current?.abort();
      sourceInventoryControllerRef.current = undefined;
      setSourceInventoryStatus("idle");
      return;
    }
    const requestedScope = `${workspaceId}:${projectId}`;
    const requestId = ++projectDataRequestRef.current.inventory;
    const controller = new AbortController();
    sourceInventoryControllerRef.current?.abort();
    sourceInventoryControllerRef.current = controller;
    if (!preserveExisting) {
      sourceInventoryRef.current = [];
      analysisSelectionScopeRef.current = "";
      setSourceInventory([]);
      setSelectedAnalysisSourceIds([]);
    }
    setSourceInventoryStatus(sourceInventoryRef.current.length ? "refreshing" : "loading");
    try {
      const items = await listProjectSourceInventory(workspaceId, projectId, fetch, controller.signal);
      if (projectDataScopeRef.current !== requestedScope || projectDataRequestRef.current.inventory !== requestId) return;
      sourceInventoryRef.current = items;
      setSourceInventory(items);
      const eligibleIds = items.filter((item) => item.analysisParticipation === "ELIGIBLE").map((item) => item.id);
      setSelectedAnalysisSourceIds((current) => {
        if (analysisSelectionScopeRef.current !== requestedScope) {
          analysisSelectionScopeRef.current = requestedScope;
          return eligibleIds;
        }
        const eligible = new Set(eligibleIds);
        return current.filter((id) => eligible.has(id));
      });
      setSourceInventoryStatus("loaded");
    } catch {
      if (!controller.signal.aborted && projectDataScopeRef.current === requestedScope && projectDataRequestRef.current.inventory === requestId) setSourceInventoryStatus("error");
    } finally {
      if (sourceInventoryControllerRef.current === controller) sourceInventoryControllerRef.current = undefined;
    }
  }
  async function loadPersistedInsights(preserveExisting = true) {
    if (!workspaceId || !projectId) {
      persistedInsightsControllerRef.current?.abort();
      persistedInsightsControllerRef.current = undefined;
      setPersistedInsightsStatus("idle");
      return;
    }
    const requestedScope = `${workspaceId}:${projectId}`;
    const requestId = ++projectDataRequestRef.current.insights;
    const controller = new AbortController();
    persistedInsightsControllerRef.current?.abort();
    persistedInsightsControllerRef.current = controller;
    if (!preserveExisting) { persistedInsightsRef.current = []; setPersistedInsights([]); }
    setPersistedInsightsStatus(persistedInsightsRef.current.length ? "refreshing" : "loading");
    try {
      const items = await listProjectInsights(workspaceId, projectId, fetch, controller.signal);
      if (projectDataScopeRef.current !== requestedScope || projectDataRequestRef.current.insights !== requestId) return;
      persistedInsightsRef.current = items;
      setPersistedInsights(items);
      setPersistedInsightsStatus("loaded");
    } catch {
      if (!controller.signal.aborted && projectDataScopeRef.current === requestedScope && projectDataRequestRef.current.insights === requestId) setPersistedInsightsStatus("error");
    } finally {
      if (persistedInsightsControllerRef.current === controller) persistedInsightsControllerRef.current = undefined;
    }
  }
  async function loadAnalysisHistory(preserveExisting = true) {
    if (!workspaceId || !projectId) {
      analysisHistoryControllerRef.current?.abort();
      analysisHistoryControllerRef.current = undefined;
      setAnalysisHistoryStatus("idle");
      return;
    }
    const requestedScope = `${workspaceId}:${projectId}`;
    const requestId = ++projectDataRequestRef.current.analysisHistory;
    const controller = new AbortController();
    analysisHistoryControllerRef.current?.abort();
    analysisHistoryControllerRef.current = controller;
    if (!preserveExisting) { allSourceAnalysisHistoryRef.current = []; setAllSourceAnalysisHistory([]); }
    setAnalysisHistoryStatus(allSourceAnalysisHistoryRef.current.length ? "refreshing" : "loading");
    try {
      const items = await listProjectAllSourceAnalysisHistory(workspaceId, projectId, fetch, controller.signal);
      if (projectDataScopeRef.current !== requestedScope || projectDataRequestRef.current.analysisHistory !== requestId) return;
      allSourceAnalysisHistoryRef.current = items;
      setAllSourceAnalysisHistory(items);
      setAnalysisHistoryStatus("loaded");
    } catch {
      if (!controller.signal.aborted && projectDataScopeRef.current === requestedScope && projectDataRequestRef.current.analysisHistory === requestId) setAnalysisHistoryStatus("error");
    } finally {
      if (analysisHistoryControllerRef.current === controller) analysisHistoryControllerRef.current = undefined;
    }
  }
  useEffect(() => {
    setAllSourceAnalysis(undefined);
    setAllSourceAnalysisState("idle");
    setAllSourceAnalysisMessage("");
    setAllSourceAnalysisJobId(undefined);
    setAllSourceAnalysisCreatedAt(undefined);
    setAllSourceAnalysisRestored(false);
    setAllSourceAnalysisScopeIds([]);
    setAllSourceAnalysisHistory([]);
    setAnalysisComparisonTrail([]);
    void loadProjectDatasets(false);
    void loadSourceInventory(false);
    void loadPersistedInsights(false);
    void loadAnalysisHistory(false);
    return () => {
      projectDatasetsControllerRef.current?.abort();
      projectDatasetsControllerRef.current = undefined;
      sourceInventoryControllerRef.current?.abort();
      sourceInventoryControllerRef.current = undefined;
      persistedInsightsControllerRef.current?.abort();
      persistedInsightsControllerRef.current = undefined;
      analysisHistoryControllerRef.current?.abort();
      analysisHistoryControllerRef.current = undefined;
      allSourceAnalysisControllerRef.current?.abort();
      allSourceAnalysisControllerRef.current = undefined;
      projectDataRequestRef.current.datasets += 1;
      projectDataRequestRef.current.inventory += 1;
      projectDataRequestRef.current.insights += 1;
      projectDataRequestRef.current.analysisHistory += 1;
      allSourceAnalysisRestoreRequestRef.current += 1;
      allSourceAnalysisRequestRef.current += 1;
    };
  }, [projectDataScope]);
  useEffect(() => {
    if (!workspaceId || !projectId) return;
    const controller = new AbortController();
    const requestedScope = `${workspaceId}:${projectId}`;
    const requestId = ++allSourceAnalysisRestoreRequestRef.current;
    void getLatestProjectAllSourceAnalysisResult(workspaceId, projectId, fetch, controller.signal).then((restored) => {
      if (!restored || projectDataScopeRef.current !== requestedScope || allSourceAnalysisRestoreRequestRef.current !== requestId) return;
      setAllSourceAnalysisJobId(restored.jobId);
      setAllSourceAnalysisCreatedAt(restored.createdAt);
      setAllSourceAnalysisRestored(true);
      setAllSourceAnalysisScopeIds(restored.datasetIds ?? []);
      setAllSourceAnalysis(restored.result);
      setAllSourceAnalysisState("completed");
      setAllSourceAnalysisMessage(restored.result.state === "COMPLETED" ? `${restored.result.items.length} kaynak için son tamamlanan analiz yeniden açıldı.` : "Son tamamlanan proje analizi yeniden açıldı; analize hazır kaynak bulunamadı.");
    }).catch(() => undefined);
    return () => { controller.abort(); allSourceAnalysisRestoreRequestRef.current += 1; };
  }, [projectDataScope]);
  useEffect(() => {
    if (allSourceAnalysisState === "completed") void loadPersistedInsights();
  }, [allSourceAnalysisState]);
  async function loadDatasetPreview(preserveExisting = true) {
    if (!workspaceId || !projectId || !previewId) {
      previewControllerRef.current?.abort();
      previewControllerRef.current = undefined;
      setPreviewStatus("idle");
      return;
    }
    const requestedScope = `${workspaceId}:${projectId}:${previewId}`;
    const requestId = ++previewRequestRef.current;
    const controller = new AbortController();
    previewControllerRef.current?.abort();
    previewControllerRef.current = controller;
    if (!preserveExisting) {
      previewRef.current = undefined;
      setPreview(undefined);
    }
    setPreviewStatus(previewRef.current ? "refreshing" : "loading");
    try {
      const nextPreview = await getProjectDatasetPreview(workspaceId, projectId, previewId, fetch, controller.signal);
      if (previewScopeRef.current !== requestedScope || previewRequestRef.current !== requestId) return;
      previewRef.current = nextPreview;
      setPreview(nextPreview);
      setPreviewStatus("loaded");
    } catch {
      if (!controller.signal.aborted && previewScopeRef.current === requestedScope && previewRequestRef.current === requestId) setPreviewStatus("error");
    } finally {
      if (previewControllerRef.current === controller) previewControllerRef.current = undefined;
    }
  }
  useEffect(() => {
    void loadDatasetPreview(false);
    return () => { previewControllerRef.current?.abort(); previewControllerRef.current = undefined; previewRequestRef.current += 1; };
  }, [previewScope]);
  async function loadCleaningSummary(preserveExisting = true) {
    if (!workspaceId || !projectId || !activeDatasetId) {
      cleaningSummaryControllerRef.current?.abort();
      cleaningSummaryControllerRef.current = undefined;
      setCleaningSummaryStatus("idle");
      return;
    }
    const requestedScope = `${workspaceId}:${projectId}:${activeDatasetId}`;
    const requestId = ++cleaningSummaryRequestRef.current;
    const controller = new AbortController();
    cleaningSummaryControllerRef.current?.abort();
    cleaningSummaryControllerRef.current = controller;
    if (!preserveExisting) {
      cleaningSummaryRef.current = undefined;
      setCleaningSummary(undefined);
    }
    setCleaningSummaryStatus(cleaningSummaryRef.current ? "refreshing" : "loading");
    try {
      const summary = await getProjectCleaningSummary(workspaceId, projectId, activeDatasetId, fetch, controller.signal);
      if (cleaningSummaryScopeRef.current !== requestedScope || cleaningSummaryRequestRef.current !== requestId) return;
      cleaningSummaryRef.current = summary;
      setCleaningSummary(summary);
      setCleaningSummaryStatus("loaded");
    } catch {
      if (!controller.signal.aborted && cleaningSummaryScopeRef.current === requestedScope && cleaningSummaryRequestRef.current === requestId) setCleaningSummaryStatus("error");
    } finally {
      if (cleaningSummaryControllerRef.current === controller) cleaningSummaryControllerRef.current = undefined;
    }
  }
  useEffect(() => {
    void loadCleaningSummary(false);
    return () => { cleaningSummaryControllerRef.current?.abort(); cleaningSummaryControllerRef.current = undefined; cleaningSummaryRequestRef.current += 1; };
  }, [cleaningSummaryScope]);
  useEffect(() => {
    let cancelled = false;
    const controller = new AbortController();
    setSourceOutputPreview(undefined);
    if (!workspaceId || !projectId || activeSource?.sourceKind !== "FEEDBACK_IMAGE") return () => { cancelled = true; controller.abort(); };
    void previewProjectSourceCleanOutput(workspaceId, projectId, activeSource.id, fetch, controller.signal)
      .then((output) => { if (!cancelled) setSourceOutputPreview(output); })
      .catch(() => { if (!cancelled && !controller.signal.aborted) setSourceOutputPreview(undefined); });
    return () => { cancelled = true; controller.abort(); };
  }, [workspaceId, projectId, activeSource?.id, activeSource?.sourceKind]);
  useEffect(() => {
    let cancelled = false;
    const controller = new AbortController();
    setSourceGroupOutput(undefined);
    setIsStructuredDataExpanded(false);
    if (!workspaceId || !projectId || !activeSourceGroup) return () => { cancelled = true; controller.abort(); };
    void previewProjectSourceGroupOutput(workspaceId, projectId, activeSourceGroup.key, fetch, controller.signal).then((output) => {
      if (!cancelled) setSourceGroupOutput({
        columns: output.columns,
        rows: output.rows,
        rowCount: output.rowCount,
        structuredSourceCount: output.structuredSourceCount,
        pendingSourceCount: output.excluded.length,
      });
    }).catch(() => { if (!cancelled && !controller.signal.aborted) setSourceGroupOutput(undefined); });
    return () => { cancelled = true; controller.abort(); };
  }, [workspaceId, projectId, activeSourceGroup?.key, sourceGroupReloadKey]);
  const reviewCount = qualitySnapshot?.qualityIssues.filter((issue) => issue.action === "review").length ?? 0;
  const rowCount = qualitySnapshot?.profile.row_count;
  const hasDataset = Boolean(previewId);
  const eligibleAnalysisSources = sourceInventory.filter((item) => item.analysisParticipation === "ELIGIBLE");
  const eligibleSourceCount = eligibleAnalysisSources.length;
  const structuredSourceCount = sourceInventory.filter((item) => item.analysisParticipation === "ELIGIBLE" && item.sourceKind !== "UNREADABLE").length;
  const structuredStageComplete = eligibleSourceCount > 0 && structuredSourceCount === eligibleSourceCount;
  const persistedAnalysedDatasetIds = new Set(persistedInsights.filter((item) => item.evidence.trace.auto_generated_by === "all-source-analysis.v1").map((item) => item.datasetId));
  const analysedDatasetIds = new Set([...persistedAnalysedDatasetIds, ...(allSourceAnalysis?.items.map((item) => item.datasetId) ?? [])]);
  const analysedEligibleSourceCount = eligibleAnalysisSources.filter((item) => analysedDatasetIds.has(item.id)).length;
  const pendingAnalysisSources = eligibleAnalysisSources.filter((item) => !analysedDatasetIds.has(item.id));
  const pendingAnalysisSourceIds = new Set(pendingAnalysisSources.map((item) => item.id));
  const changedScopeAnalysisIds = allSourceAnalysisRestored && allSourceAnalysis && ["loaded", "refreshing"].includes(sourceInventoryStatus)
    ? projectAnalysisReanalysisIds(allSourceAnalysisScopeIds, sourceInventory, allSourceAnalysis).filter((id) => pendingAnalysisSourceIds.has(id))
    : [];
  const selectedAnalysisSourceCount = selectedAnalysisSourceIds.filter((id) => pendingAnalysisSources.some((item) => item.id === id)).length;
  const analysisStageComplete = eligibleSourceCount > 0 && analysedEligibleSourceCount === eligibleSourceCount;
  const allPendingSourcesSelected = pendingAnalysisSources.length > 0 && pendingAnalysisSources.every((item) => selectedAnalysisSourceIds.includes(item.id));
  useEffect(() => {
    if (!analysedDatasetIds.size) return;
    setSelectedAnalysisSourceIds((current) => current.filter((id) => !analysedDatasetIds.has(id)));
  }, [projectDataScope, persistedInsights, allSourceAnalysis]);
  const analysisStatusUnavailable = persistedInsightsStatus === "error" && persistedInsights.length === 0 && allSourceAnalysisState !== "completed";
  const failedProjectDataSections = [
    ...(projectDatasetsStatus === "error" ? ["veri setleri"] : []),
    ...(sourceInventoryStatus === "error" ? ["kaynak envanteri"] : []),
    ...(persistedInsightsStatus === "error" ? ["analiz durumu"] : []),
  ];
  const projectDataRefreshing = [projectDatasetsStatus, sourceInventoryStatus, persistedInsightsStatus].some((status) => status === "loading" || status === "refreshing");
  const currentWorkflowStage = allSourceAnalysisState === "running" ? 3 : analysisStageComplete ? 3 : structuredStageComplete ? 2 : 1;
  const selectedSourceParticipation = activeSource ? sourceParticipationCopy(activeSource) : undefined;
  const activeSourceNeedsStructure = Boolean(activeSourceGroup);
  const selectedRows = sourceGroupOutput?.rows ?? [];
  const selectedColumns = sourceGroupOutput?.columns ?? [];
  const selectedSourceLabel = activeSourceGroup?.label ?? "Kaynak";
  const selectedRecordCopy = sourceGroupOutput ? `${sourceGroupOutput.rowCount} yapılandırılmış kayıt` : activeSource ? sourceRecordCopy(activeSource) : `${rowCount ?? "—"} kayıt`;
  const groupOutputPreview = sourceGroupOutput;
  const groupParticipation = activeSourceGroup?.items.some((item) => item.analysisParticipation === "VALIDATION_REQUIRED") ? { label: "Doğrulama gereken kaynak var", tone: "review" } : activeSourceGroup?.items.every((item) => item.analysisParticipation === "UNAVAILABLE") ? { label: "Kullanılabilir kaynak yok", tone: "unavailable" } : { label: "Analize alınacak", tone: "included" };
  const allSourceProgress = projectAnalysisProgress(projectJobs);
  const analysisActionLabel = allSourceAnalysisState === "running" ? "Seçili kaynaklar analiz ediliyor…" : analysisStatusUnavailable ? "Analiz durumu bekleniyor" : analysisStageComplete ? "İçgörüleri aç" : selectedAnalysisSourceCount ? `${selectedAnalysisSourceCount} kaynağı analiz et` : "Analiz için kaynak seçin";
  async function retryImport() {
    if (!workspaceId || !projectId || !activeDatasetId) return;
    const requestId = ++retryImportRequestRef.current;
    const requestedScope = `${workspaceId}:${projectId}`;
    const requestedDatasetId = activeDatasetId;
    setRetryState("submitting");
    try {
      const result = await retryProjectDatasetImport(workspaceId, projectId, requestedDatasetId);
      if (retryImportRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || !projectDatasetsRef.current.some((item) => item.id === requestedDatasetId)) return;
      setProjectDatasets((items) => items.map((item) => item.id === requestedDatasetId ? { ...item, importState: result.state, errorCode: undefined } : item));
      setRetryState("idle");
    } catch {
      if (retryImportRequestRef.current === requestId && projectDataScopeRef.current === requestedScope && projectDatasetsRef.current.some((item) => item.id === requestedDatasetId)) setRetryState("error");
    }
  }
  async function runAnalysis(filterPlan: NaturalLanguageFilterPreview["filters"] = []) {
    if (!workspaceId || !projectId || !activeDatasetId) return;
    const datasetId = activeDatasetId;
    const requestedScope = projectDataScope;
    const requestId = ++analysisRequestRef.current;
    insightPublishRequestRef.current += 1;
    forecastPublishRequestRef.current += 1;
    chartViewRequestControllerRef.current?.abort();
    chartViewRequestControllerRef.current = undefined;
    chartViewRequestRef.current += 1;
    const controller = new AbortController();
    analysisControllerRef.current?.abort();
    analysisControllerRef.current = controller;
    setAnalysisState("running");
    setAnalysisMessage(""); setAnalysisPlanMessage(""); setAnalysisJobId(undefined); setAnalysisResult(undefined); setInsightDraft(undefined); setInsightDraftMessage(""); setInsightPublishState("idle"); setSuggestedQuestions([]); setChartPlan(undefined); setForecast(undefined); setForecastInsightDraft(undefined); setForecastPublishState("idle"); setForecastInsightMessage(""); setChartRequest(""); setChartRequestMessage(""); setChartRequestState("idle");
    try {
      const started = await startProjectAgenticAnalysisJob(workspaceId, projectId, datasetId, filterPlan);
      if (controller.signal.aborted || analysisRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) return;
      setAnalysisJobId(started.jobId);
      setAnalysisPlanMessage("Analiz işi arka planda başlatıldı.");
      setAnalysisMessage("Kapsam hazırlanıyor; adımları üst çubuktaki arka plan işleri panelinden izleyebilirsiniz.");
      window.dispatchEvent(new Event("truven:jobs-updated"));
      const result = await waitForAnalysisResult(datasetId, started.jobId, controller.signal, requestId, requestedScope);
      if (controller.signal.aborted || analysisRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) return;
      setAnalysisState("completed");
      const copy = agenticAnalysisCopy(result);
      setAnalysisPlanMessage(copy.plan);
      setAnalysisMessage(`${copy.completed} Bu analiz artık üst çubuktaki arka plan işleri panelinden de izlenebilir.`);
      setAnalysisJobId(result.jobId);
      setAnalysisResult(result);
      try {
        const suggestedQuestionsJob = await startAgenticSuggestedQuestionsJob(workspaceId, projectId, result.jobId);
        if (controller.signal.aborted || analysisRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) return;
        window.dispatchEvent(new Event("truven:jobs-updated"));
        const [draft, questions, chart, nextForecast] = await Promise.all([
          createAgenticInsightDraft(workspaceId, projectId, result.jobId, fetch, controller.signal),
          waitForSuggestedQuestions(datasetId, result.jobId, suggestedQuestionsJob.jobId, controller.signal, requestId, requestedScope),
          getAgenticChartPlan(workspaceId, projectId, result.jobId, fetch, controller.signal),
          getProjectForecast(workspaceId, projectId, result.jobId, fetch, controller.signal),
        ]);
        if (controller.signal.aborted || analysisRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) return;
        setInsightDraft(draft);
        setSuggestedQuestions(questions);
        setChartPlan(chart);
        setForecast(nextForecast);
        if (nextForecast.state === "READY") {
          try {
            const nextDraft = await createForecastInsightDraft(workspaceId, projectId, result.jobId, fetch, controller.signal);
            if (!controller.signal.aborted && analysisRequestRef.current === requestId && projectDataScopeRef.current === requestedScope && activeDatasetIdRef.current === datasetId) setForecastInsightDraft(nextDraft);
          } catch {
            if (!controller.signal.aborted && analysisRequestRef.current === requestId && projectDataScopeRef.current === requestedScope && activeDatasetIdRef.current === datasetId) setForecastInsightMessage("Tahmin gösteriliyor; içgörü olarak kaydetmek için doğrulanmış kanıt paketi hazırlanamadı.");
          }
        }
      }
      catch { if (!controller.signal.aborted && analysisRequestRef.current === requestId && projectDataScopeRef.current === requestedScope && activeDatasetIdRef.current === datasetId) setInsightDraftMessage("Analiz tamamlandı; doğrulanmış bir içgörü taslağı için yeterli kanıt oluşmadı."); }
    } catch (error) {
      if (!controller.signal.aborted && analysisRequestRef.current === requestId && projectDataScopeRef.current === requestedScope && activeDatasetIdRef.current === datasetId) {
        setAnalysisState("error");
        setAnalysisMessage(error instanceof Error ? error.message : "Analiz tamamlanamadı.");
      }
    } finally {
      if (analysisControllerRef.current === controller) analysisControllerRef.current = undefined;
    }
  }
  async function waitForAnalysisResult(datasetId: string, jobId: string, signal: AbortSignal, requestId: number, requestedScope: string): Promise<ProjectAnalysisResult> {
    if (!workspaceId || !projectId) throw new Error("Proje seçimi bulunamadı.");
    for (let attempt = 0; attempt < 45; attempt += 1) {
      await wait(analysisPollDelay);
      if (signal.aborted || analysisRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) throw new DOMException("Aborted", "AbortError");
      const current = await getProjectAnalysisResult(workspaceId, projectId, jobId, fetch, signal);
      if (signal.aborted || analysisRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) throw new DOMException("Aborted", "AbortError");
      window.dispatchEvent(new Event("truven:jobs-updated"));
      if (current.state === "FAILED") throw new Error("Analiz tamamlanamadı. Arka plan işleri panelinden hata kodunu kontrol edin.");
      if (current.state === "COMPLETED") return { jobId: current.jobId, state: "COMPLETED", toolRuns: current.toolRuns, skippedIntents: current.skippedIntents };
    }
    throw new Error("Analiz arka planda devam ediyor. Sonucu üst çubuktaki arka plan işleri panelinden izleyebilirsiniz.");
  }
  async function waitForSuggestedQuestions(datasetId: string, analysisId: string, jobId: string, signal: AbortSignal, requestId: number, requestedScope: string): Promise<string[]> {
    if (!workspaceId || !projectId) throw new Error("Proje seçimi bulunamadı.");
    for (let attempt = 0; attempt < 45; attempt += 1) {
      await wait(analysisPollDelay);
      if (signal.aborted || analysisRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) throw new DOMException("Aborted", "AbortError");
      const current = await getAgenticSuggestedQuestionsJob(workspaceId, projectId, analysisId, jobId, fetch, signal);
      if (signal.aborted || analysisRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) throw new DOMException("Aborted", "AbortError");
      window.dispatchEvent(new Event("truven:jobs-updated"));
      if (current.state === "FAILED") throw new Error("Soru önerileri hazırlanamadı. Arka plan işleri panelinden hata kodunu kontrol edin.");
      if (current.state === "COMPLETED" && current.result) return current.result;
    }
    throw new Error("Soru önerileri arka planda devam ediyor. Sonucu üst çubuktaki arka plan işleri panelinden izleyebilirsiniz.");
  }
  function showAnalysisHistoryItem(item: ProjectAllSourceAnalysisHistoryItem, focusDatasetId?: string) {
    if (!item.result) return;
    setAllSourceAnalysisJobId(item.jobId);
    setAllSourceAnalysisCreatedAt(item.createdAt);
    setAllSourceAnalysisRestored(true);
    setAllSourceAnalysisScopeIds(item.datasetIds ?? []);
    setAllSourceAnalysis(item.result);
    setAllSourceAnalysisState("completed");
    setAllSourceAnalysisMessage(item.result.state === "COMPLETED" ? `${item.result.items.length} kaynaklık geçmiş çalışma açıldı.` : "Geçmiş çalışmada analize hazır kaynak bulunamadı.");
    window.requestAnimationFrame(() => focusDatasetId ? focusAnalysisResult(focusDatasetId) : document.getElementById("all-source-analysis-result")?.focus());
  }
  function openAnalysisHistoryItem(item: ProjectAllSourceAnalysisHistoryItem) {
    setAnalysisComparisonTrail([]);
    showAnalysisHistoryItem(item);
  }
  function openAnalysisHistoryJob(jobId: string, datasetId: string, sourceName: string, focusSource = false) {
    const item = allSourceAnalysisHistory.find((candidate) => candidate.jobId === jobId && candidate.result);
    if (!item || !allSourceAnalysisJobId || !allSourceAnalysis) return;
    const target = { jobId: allSourceAnalysisJobId, createdAt: allSourceAnalysisCreatedAt, datasetIds: [...allSourceAnalysisScopeIds], result: allSourceAnalysis, datasetId, sourceName };
    setAnalysisComparisonTrail((current) => appendProjectAnalysisComparisonTrail(current, target));
    showAnalysisHistoryItem(item, focusSource ? datasetId : undefined);
  }
  function returnToAnalysisComparison() {
    const target = projectAnalysisComparisonReturnTarget(analysisComparisonTrail, "previous");
    if (!target) return;
    setAnalysisComparisonTrail((current) => current.slice(0, -1));
    showAnalysisHistoryItem({ jobId: target.jobId, state: "COMPLETED", currentStep: "project-analysis-complete", createdAt: target.createdAt, datasetIds: target.datasetIds, result: target.result }, target.datasetId);
  }
  function returnToAnalysisComparisonOrigin() {
    const target = projectAnalysisComparisonReturnTarget(analysisComparisonTrail, "origin");
    if (!target) return;
    setAnalysisComparisonTrail([]);
    showAnalysisHistoryItem({ jobId: target.jobId, state: "COMPLETED", currentStep: "project-analysis-complete", createdAt: target.createdAt, datasetIds: target.datasetIds, result: target.result }, target.datasetId);
  }
  async function runAllSourceAnalysis(requestedDatasetIds?: string[], allowPreviouslyAnalysed = false) {
    if (!workspaceId || !projectId) return;
    const requested = new Set(requestedDatasetIds ?? selectedAnalysisSourceIds);
    const analysisCandidates = allowPreviouslyAnalysed ? eligibleAnalysisSources : pendingAnalysisSources;
    const selectedDatasetIds = analysisCandidates.filter((item) => requested.has(item.id)).map((item) => item.id);
    if (!selectedDatasetIds.length) return;
    const requestedScope = projectDataScope;
    const requestId = ++allSourceAnalysisRequestRef.current;
    const controller = new AbortController();
    allSourceAnalysisControllerRef.current?.abort();
    allSourceAnalysisControllerRef.current = controller;
    setAnalysisComparisonTrail([]);
    setAllSourceAnalysisScopeIds(selectedDatasetIds);
    setAllSourceAnalysisCreatedAt(undefined);
    setAllSourceAnalysisRestored(false);
    setAllSourceAnalysisState("running"); setAllSourceAnalysisMessage(""); setAllSourceAnalysis(undefined);
    try {
      const started = await startProjectAllSourceAgenticAnalysisJob(workspaceId, projectId, selectedDatasetIds);
      if (controller.signal.aborted || allSourceAnalysisRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope) return;
      setAllSourceAnalysisJobId(started.jobId);
      setAllSourceAnalysisCreatedAt(started.createdAt);
      if (started.datasetIds?.length) setAllSourceAnalysisScopeIds(started.datasetIds);
      window.dispatchEvent(new Event("truven:jobs-updated"));
      setAllSourceAnalysisMessage("Proje analizi arka planda başlatıldı; kaynaklar tek tek işleniyor.");
      const result = await waitForAllSourceAnalysisResult(started.jobId, controller.signal, requestId, requestedScope);
      if (controller.signal.aborted || allSourceAnalysisRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope) return;
      setAllSourceAnalysis(result); setAllSourceAnalysisState("completed");
      const completedDatasetIds = new Set(result.items.map((item) => item.datasetId));
      setSelectedAnalysisSourceIds((current) => current.filter((id) => !completedDatasetIds.has(id)));
      setAllSourceAnalysisMessage(result.state === "COMPLETED" ? `${result.items.length} kaynak ayrı ayrı analiz edildi.` : "Analize hazır kaynak bulunamadı.");
      void loadAnalysisHistory();
    } catch (error) {
      if (!controller.signal.aborted && allSourceAnalysisRequestRef.current === requestId && projectDataScopeRef.current === requestedScope) {
        setAllSourceAnalysisState("error");
        setAllSourceAnalysisMessage(error instanceof Error ? error.message : "Kaynaklar analiz edilemedi.");
      }
    } finally {
      if (allSourceAnalysisControllerRef.current === controller) allSourceAnalysisControllerRef.current = undefined;
    }
  }
  async function waitForAllSourceAnalysisResult(jobId: string, signal: AbortSignal, requestId: number, requestedScope: string): Promise<ProjectAllSourceAnalysis> {
    if (!workspaceId || !projectId) throw new Error("Proje seçimi bulunamadı.");
    for (let attempt = 0; attempt < 60; attempt += 1) {
      await wait(analysisPollDelay);
      if (signal.aborted || allSourceAnalysisRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope) throw new DOMException("Aborted", "AbortError");
      const current = await getProjectAllSourceAnalysisResult(workspaceId, projectId, jobId, fetch, signal);
      if (signal.aborted || allSourceAnalysisRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope) throw new DOMException("Aborted", "AbortError");
      window.dispatchEvent(new Event("truven:jobs-updated"));
      if (current.state === "FAILED") throw new Error("Proje analizi tamamlanamadı. Arka plan işleri panelinden hata kodunu kontrol edin.");
      if (current.state === "COMPLETED") return current.result;
    }
    throw new Error("Proje analizi arka planda devam ediyor. Sonucu üst çubuktaki arka plan işleri panelinden izleyebilirsiniz.");
  }
  async function publishInsightDraft() {
    if (!workspaceId || !projectId || !activeDatasetId || !analysisJobId || !insightDraft) return;
    const datasetId = activeDatasetId;
    const jobId = analysisJobId;
    const requestedScope = projectDataScope;
    const analysisRequestId = analysisRequestRef.current;
    const requestId = ++insightPublishRequestRef.current;
    setInsightPublishState("publishing"); setInsightDraftMessage("");
    try {
      const result = await publishAgenticInsight(workspaceId, projectId, jobId);
      if (insightPublishRequestRef.current !== requestId || analysisRequestRef.current !== analysisRequestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId || analysisJobIdRef.current !== jobId) return;
      setInsightPublishState("published");
      setInsightDraftMessage(result.reused ? "Bu analizden üretilen içgörü zaten bu projede kayıtlı." : "İçgörü bu projeye kaydedildi. İçgörüler ve raporlar ekranında kullanılabilir.");
    } catch (error) {
      if (insightPublishRequestRef.current !== requestId || analysisRequestRef.current !== analysisRequestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId || analysisJobIdRef.current !== jobId) return;
      setInsightPublishState("error");
      setInsightDraftMessage(error instanceof Error ? error.message : "İçgörü yayınlanamadı.");
    }
  }
  async function publishForecastInsightDraft() {
    if (!workspaceId || !projectId || !activeDatasetId || !analysisJobId || !forecastInsightDraft) return;
    const datasetId = activeDatasetId;
    const jobId = analysisJobId;
    const requestedScope = projectDataScope;
    const analysisRequestId = analysisRequestRef.current;
    const requestId = ++forecastPublishRequestRef.current;
    setForecastPublishState("publishing"); setForecastInsightMessage("");
    try {
      const result = await publishForecastInsight(workspaceId, projectId, jobId);
      if (forecastPublishRequestRef.current !== requestId || analysisRequestRef.current !== analysisRequestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId || analysisJobIdRef.current !== jobId) return;
      setForecastPublishState("published");
      setForecastInsightMessage(result.reused ? "Bu tahmin içgörüsü zaten bu projede kayıtlı." : "Tahmin içgörüsü bu projeye kaydedildi; İçgörüler ve Raporlar ekranında kullanılabilir.");
    } catch (error) {
      if (forecastPublishRequestRef.current !== requestId || analysisRequestRef.current !== analysisRequestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId || analysisJobIdRef.current !== jobId) return;
      setForecastPublishState("error");
      setForecastInsightMessage(error instanceof Error ? error.message : "Tahmin içgörüsü kaydedilemedi.");
    }
  }
  async function previewFilter() {
    if (!workspaceId || !projectId || !activeDatasetId || !filterRequest.trim()) return;
    const datasetId = activeDatasetId;
    const requestedScope = projectDataScope;
    const requestId = ++filterPreviewRequestRef.current;
    const controller = new AbortController();
    filterPreviewControllerRef.current?.abort();
    filterPreviewControllerRef.current = controller;
    setFilterState("loading"); setFilterPreview(undefined);
    try {
      const started = await startNaturalLanguageFilterPreviewJob(workspaceId, projectId, datasetId, filterRequest);
      if (controller.signal.aborted || filterPreviewRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) return;
      window.dispatchEvent(new Event("truven:jobs-updated"));
      const result = await waitForFilterPreview(datasetId, started.jobId, controller.signal, requestId, requestedScope);
      if (controller.signal.aborted || filterPreviewRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) return;
      setFilterPreview(result);
      setFilterState("idle");
    }
    catch {
      if (!controller.signal.aborted && filterPreviewRequestRef.current === requestId && projectDataScopeRef.current === requestedScope && activeDatasetIdRef.current === datasetId) setFilterState("error");
    } finally {
      if (filterPreviewControllerRef.current === controller) filterPreviewControllerRef.current = undefined;
    }
  }
  async function waitForFilterPreview(datasetId: string, jobId: string, signal: AbortSignal, requestId: number, requestedScope: string): Promise<NaturalLanguageFilterPreview> {
    if (!workspaceId || !projectId) throw new Error("Proje seçimi bulunamadı.");
    for (let attempt = 0; attempt < 45; attempt += 1) {
      await wait(analysisPollDelay);
      if (signal.aborted || filterPreviewRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) throw new DOMException("Aborted", "AbortError");
      const current = await getNaturalLanguageFilterPreviewJob(workspaceId, projectId, datasetId, jobId, fetch, signal);
      if (signal.aborted || filterPreviewRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) throw new DOMException("Aborted", "AbortError");
      window.dispatchEvent(new Event("truven:jobs-updated"));
      if (current.state === "FAILED") throw new Error("Filtre önizlemesi tamamlanamadı. Arka plan işleri panelinden hata kodunu kontrol edin.");
      if (current.state === "COMPLETED" && current.result) return current.result;
    }
    throw new Error("Filtre önizlemesi arka planda devam ediyor. Sonucu üst çubuktaki arka plan işleri panelinden izleyebilirsiniz.");
  }
  async function requestChartView() {
    if (!workspaceId || !projectId || !activeDatasetId || !analysisJobId || !chartRequest.trim()) return;
    const datasetId = activeDatasetId;
    const analysisId = analysisJobId;
    const requestedScope = projectDataScope;
    const analysisRequestId = analysisRequestRef.current;
    const requestId = ++chartViewRequestRef.current;
    const controller = new AbortController();
    chartViewRequestControllerRef.current?.abort();
    chartViewRequestControllerRef.current = controller;
    setChartRequestState("loading"); setChartRequestMessage("");
    try {
      const started = await startAgenticChartViewRequestJob(workspaceId, projectId, analysisId, chartRequest);
      if (controller.signal.aborted || chartViewRequestRef.current !== requestId || analysisRequestRef.current !== analysisRequestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId || analysisJobIdRef.current !== analysisId) return;
      window.dispatchEvent(new Event("truven:jobs-updated"));
      const result = await waitForChartRequest(datasetId, analysisId, started.jobId, controller.signal, requestId, analysisRequestId, requestedScope);
      if (controller.signal.aborted || chartViewRequestRef.current !== requestId || analysisRequestRef.current !== analysisRequestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId || analysisJobIdRef.current !== analysisId) return;
      setChartRequestMessage(result.message);
      if (result.chartPlan) setChartPlan(result.chartPlan);
      setChartRequestState("idle");
    } catch (error) {
      if (controller.signal.aborted || chartViewRequestRef.current !== requestId || analysisRequestRef.current !== analysisRequestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId || analysisJobIdRef.current !== analysisId) return;
      setChartRequestState("error");
      setChartRequestMessage(error instanceof Error ? error.message : "Görsel isteği yorumlanamadı.");
    } finally {
      if (chartViewRequestControllerRef.current === controller) chartViewRequestControllerRef.current = undefined;
    }
  }
  async function waitForChartRequest(datasetId: string, analysisId: string, jobId: string, signal: AbortSignal, requestId: number, analysisRequestId: number, requestedScope: string): Promise<ChartViewRequestResult> {
    if (!workspaceId || !projectId) throw new Error("Proje seçimi bulunamadı.");
    for (let attempt = 0; attempt < 45; attempt += 1) {
      await wait(analysisPollDelay);
      if (signal.aborted || chartViewRequestRef.current !== requestId || analysisRequestRef.current !== analysisRequestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId || analysisJobIdRef.current !== analysisId) throw new DOMException("Aborted", "AbortError");
      const current = await getAgenticChartViewRequestJob(workspaceId, projectId, analysisId, jobId, fetch, signal);
      if (signal.aborted || chartViewRequestRef.current !== requestId || analysisRequestRef.current !== analysisRequestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId || analysisJobIdRef.current !== analysisId) throw new DOMException("Aborted", "AbortError");
      window.dispatchEvent(new Event("truven:jobs-updated"));
      if (current.state === "FAILED") throw new Error("Görsel isteği tamamlanamadı. Arka plan işleri panelinden hata kodunu kontrol edin.");
      if (current.state === "COMPLETED" && current.result) return current.result;
    }
    throw new Error("Görsel isteği arka planda devam ediyor. Sonucu üst çubuktaki arka plan işleri panelinden izleyebilirsiniz.");
  }
  async function understandFields() {
    if (!workspaceId || !projectId || !activeDatasetId) return;
    const datasetId = activeDatasetId;
    const requestedScope = projectDataScope;
    const requestId = ++dataUnderstandingRequestRef.current;
    const controller = new AbortController();
    dataUnderstandingControllerRef.current?.abort();
    dataUnderstandingControllerRef.current = controller;
    setUnderstandingState("running"); setUnderstanding(undefined);
    try {
      const started = await startDataUnderstandingJob(workspaceId, projectId, datasetId);
      if (controller.signal.aborted || dataUnderstandingRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) return;
      window.dispatchEvent(new Event("truven:jobs-updated"));
      const result = await waitForDataUnderstanding(datasetId, started.jobId, controller.signal, requestId, requestedScope);
      if (controller.signal.aborted || dataUnderstandingRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) return;
      setUnderstanding(result);
      setUnderstandingState("idle");
    }
    catch {
      if (!controller.signal.aborted && dataUnderstandingRequestRef.current === requestId && projectDataScopeRef.current === requestedScope && activeDatasetIdRef.current === datasetId) setUnderstandingState("error");
    } finally {
      if (dataUnderstandingControllerRef.current === controller) dataUnderstandingControllerRef.current = undefined;
    }
  }
  async function waitForDataUnderstanding(datasetId: string, jobId: string, signal: AbortSignal, requestId: number, requestedScope: string): Promise<DataUnderstandingResult> {
    if (!workspaceId || !projectId) throw new Error("Proje seçimi bulunamadı.");
    for (let attempt = 0; attempt < 45; attempt += 1) {
      await wait(analysisPollDelay);
      if (signal.aborted || dataUnderstandingRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) throw new DOMException("Aborted", "AbortError");
      const current = await getDataUnderstandingJob(workspaceId, projectId, datasetId, jobId, fetch, signal);
      if (signal.aborted || dataUnderstandingRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) throw new DOMException("Aborted", "AbortError");
      window.dispatchEvent(new Event("truven:jobs-updated"));
      if (current.state === "FAILED") throw new Error("Alan analizi tamamlanamadı. Arka plan işleri panelinden hata kodunu kontrol edin.");
      if (current.state === "COMPLETED" && current.result) return current.result;
    }
    throw new Error("Alan analizi arka planda devam ediyor. Sonucu üst çubuktaki arka plan işleri panelinden izleyebilirsiniz.");
  }
  async function createPlan() {
    if (!workspaceId || !projectId || !activeDatasetId) return;
    const datasetId = activeDatasetId;
    const requestedScope = projectDataScope;
    const requestId = ++cleaningPlanRequestRef.current;
    const controller = new AbortController();
    cleaningPlanControllerRef.current?.abort();
    cleaningPlanControllerRef.current = controller;
    setPlanState("running"); setCleaningPlan(undefined);
    try {
      const started = await startProjectCleaningPlanJob(workspaceId, projectId, datasetId);
      if (controller.signal.aborted || cleaningPlanRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) return;
      window.dispatchEvent(new Event("truven:jobs-updated"));
      const result = await waitForCleaningPlan(datasetId, started.jobId, controller.signal, requestId, requestedScope);
      if (controller.signal.aborted || cleaningPlanRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) return;
      setCleaningPlan(result);
      setPlanState("idle");
    } catch {
      if (!controller.signal.aborted && cleaningPlanRequestRef.current === requestId && projectDataScopeRef.current === requestedScope && activeDatasetIdRef.current === datasetId) setPlanState("error");
    } finally {
      if (cleaningPlanControllerRef.current === controller) cleaningPlanControllerRef.current = undefined;
    }
  }
  async function waitForCleaningPlan(datasetId: string, jobId: string, signal: AbortSignal, requestId: number, requestedScope: string): Promise<CleaningPlan> {
    if (!workspaceId || !projectId) throw new Error("Proje seçimi bulunamadı.");
    for (let attempt = 0; attempt < 45; attempt += 1) {
      await wait(analysisPollDelay);
      if (signal.aborted || cleaningPlanRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) throw new DOMException("Aborted", "AbortError");
      const current = await getProjectCleaningPlanJob(workspaceId, projectId, datasetId, jobId, fetch, signal);
      if (signal.aborted || cleaningPlanRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) throw new DOMException("Aborted", "AbortError");
      window.dispatchEvent(new Event("truven:jobs-updated"));
      if (current.state === "FAILED") throw new Error("Temizleme planı tamamlanamadı. Arka plan işleri panelinden hata kodunu kontrol edin.");
      if (current.state === "COMPLETED" && current.result) return current.result;
    }
    throw new Error("Temizleme planı arka planda devam ediyor. Sonucu üst çubuktaki arka plan işleri panelinden izleyebilirsiniz.");
  }
  async function createMasterPlan() {
    if (!workspaceId || !projectId) return;
    const requestedScope = projectDataScope;
    const requestId = ++masterDatasetPlanRequestRef.current;
    const controller = new AbortController();
    masterDatasetPlanControllerRef.current?.abort();
    masterDatasetPlanControllerRef.current = controller;
    setMasterPlanState("running"); setMasterDatasetPlan(undefined); setMasterPlanReviewState("idle");
    try {
      const started = await startProjectMasterDatasetPlanJob(workspaceId, projectId);
      if (controller.signal.aborted || masterDatasetPlanRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope) return;
      window.dispatchEvent(new Event("truven:jobs-updated"));
      const result = await waitForMasterDatasetPlan(started.jobId, controller.signal, requestId, requestedScope);
      if (controller.signal.aborted || masterDatasetPlanRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope) return;
      setMasterDatasetPlan(result);
      setMasterPlanState("idle");
    } catch {
      if (!controller.signal.aborted && masterDatasetPlanRequestRef.current === requestId && projectDataScopeRef.current === requestedScope) setMasterPlanState("error");
    } finally {
      if (masterDatasetPlanControllerRef.current === controller) masterDatasetPlanControllerRef.current = undefined;
    }
  }
  async function waitForMasterDatasetPlan(jobId: string, signal: AbortSignal, requestId: number, requestedScope: string): Promise<MasterDatasetPlan> {
    if (!workspaceId || !projectId) throw new Error("Proje seçimi bulunamadı.");
    for (let attempt = 0; attempt < 45; attempt += 1) {
      await wait(analysisPollDelay);
      if (signal.aborted || masterDatasetPlanRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope) throw new DOMException("Aborted", "AbortError");
      const current = await getProjectMasterDatasetPlanJob(workspaceId, projectId, jobId, fetch, signal);
      if (signal.aborted || masterDatasetPlanRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope) throw new DOMException("Aborted", "AbortError");
      window.dispatchEvent(new Event("truven:jobs-updated"));
      if (current.state === "FAILED") throw new Error("Ana veri planı tamamlanamadı. Arka plan işleri panelinden hata kodunu kontrol edin.");
      if (current.state === "COMPLETED" && current.result) return current.result;
    }
    throw new Error("Ana veri planı arka planda devam ediyor. Sonucu üst çubuktaki arka plan işleri panelinden izleyebilirsiniz.");
  }
  async function submitMasterPlanReview() {
    if (!workspaceId || !projectId || !masterDatasetPlan?.masterDatasetId) return;
    const requestedScope = projectDataScope;
    const requestId = ++masterPlanReviewSubmissionRequestRef.current;
    const plan = masterDatasetPlan;
    setMasterPlanReviewState("submitting");
    try {
      await submitProjectMasterDatasetPlanForReview(workspaceId, projectId, plan);
      if (masterPlanReviewSubmissionRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope) return;
      setMasterPlanReviewState("submitted");
    } catch {
      if (masterPlanReviewSubmissionRequestRef.current === requestId && projectDataScopeRef.current === requestedScope) setMasterPlanReviewState("error");
    }
  }
  async function submitPlanReview() {
    if (!workspaceId || !projectId || !activeDatasetId || !cleaningPlan) return;
    const datasetId = activeDatasetId;
    const requestedScope = projectDataScope;
    const requestId = ++cleaningPlanReviewSubmissionRequestRef.current;
    const plan = cleaningPlan;
    setPlanState("running");
    try {
      await submitCleaningPlanForReview(workspaceId, projectId, datasetId, plan);
      if (cleaningPlanReviewSubmissionRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) return;
      setReviewSubmitted(true);
      setPlanState("idle");
    } catch {
      if (cleaningPlanReviewSubmissionRequestRef.current === requestId && projectDataScopeRef.current === requestedScope && activeDatasetIdRef.current === datasetId) setPlanState("error");
    }
  }
  async function applyCleaningPlan() {
    if (!workspaceId || !projectId || !activeDatasetId) return;
    const datasetId = activeDatasetId;
    const requestedScope = projectDataScope;
    const requestId = ++cleaningApplyRequestRef.current;
    const controller = new AbortController();
    cleaningApplyControllerRef.current?.abort();
    cleaningApplyControllerRef.current = controller;
    setCleaningApplyState("running"); setCleaningApplyMessage("");
    try {
      const started = await startProjectCleaningPlanApplyJob(workspaceId, projectId, datasetId);
      if (controller.signal.aborted || cleaningApplyRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) return;
      setCleaningApplyMessage("Temiz sürüm arka planda başlatıldı; iş panelinden izleyebilirsiniz.");
      window.dispatchEvent(new Event("truven:jobs-updated"));
      const result = await waitForCleaningApplyResult(datasetId, started.jobId, controller.signal, requestId, requestedScope);
      if (controller.signal.aborted || cleaningApplyRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) return;
      const currentSummary = cleaningSummaryRef.current;
      if (result.history && currentSummary) {
        setCleaningSummary({ state: "COMPLETED", rawVersionId: currentSummary.rawVersionId, rawRowCount: result.history.raw_row_count, cleanVersionId: result.cleanVersionId, cleanRowCount: result.history.clean_row_count, changes: result.history.changes, planSteps: currentSummary.planSteps });
        setCleaningSummaryStatus("loaded");
      }
      setCleaningApplyState("completed");
      setCleaningApplyMessage(result.reused ? "Bu plan için temizlenmiş sürüm zaten vardı; mevcut sürüm gösteriliyor." : "Temizlenmiş sürüm oluşturuldu. Kaynak dosya değişmeden kaldı.");
    } catch (error) {
      if (!controller.signal.aborted && cleaningApplyRequestRef.current === requestId && projectDataScopeRef.current === requestedScope && activeDatasetIdRef.current === datasetId) {
        setCleaningApplyState("error");
        setCleaningApplyMessage(error instanceof Error ? error.message : "Temizlenmiş sürüm oluşturulamadı.");
      }
    } finally {
      if (cleaningApplyControllerRef.current === controller) cleaningApplyControllerRef.current = undefined;
    }
  }
  async function waitForCleaningApplyResult(datasetId: string, jobId: string, signal: AbortSignal, requestId: number, requestedScope: string): Promise<CleanedVersionResult> {
    if (!workspaceId || !projectId) throw new Error("Proje seçimi bulunamadı.");
    for (let attempt = 0; attempt < 45; attempt += 1) {
      await wait(analysisPollDelay);
      if (signal.aborted || cleaningApplyRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) throw new DOMException("Aborted", "AbortError");
      const current = await getProjectCleaningPlanApplyJob(workspaceId, projectId, datasetId, jobId, fetch, signal);
      if (signal.aborted || cleaningApplyRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) throw new DOMException("Aborted", "AbortError");
      window.dispatchEvent(new Event("truven:jobs-updated"));
      if (current.state === "FAILED") throw new Error("Temizleme işi tamamlanamadı. Arka plan işleri panelinden hata kodunu kontrol edin.");
      if (current.state === "COMPLETED" && current.result) return current.result;
    }
    throw new Error("Temizleme işi arka planda devam ediyor. Sonucu üst çubuktaki arka plan işleri panelinden izleyebilirsiniz.");
  }
  async function previewTableCandidate(id: string, candidateIndex = tableCandidateIndexes[id] ?? 1) {
    if (!workspaceId || !projectId) return;
    const requestId = ++tableCandidatePreviewRequestRef.current;
    const controller = new AbortController();
    tableCandidatePreviewControllerRef.current?.abort();
    tableCandidatePreviewControllerRef.current = controller;
    setTableCandidateState("loading"); setTableCandidateMessage("");
    try {
      const preview = await getProjectTableCandidatePreview(workspaceId, projectId, id, candidateIndex, fetch, controller.signal);
      if (tableCandidatePreviewRequestRef.current !== requestId) return;
      setTableCandidatePreview(preview);
      setTableCandidateState("idle");
    } catch (error) {
      if (!controller.signal.aborted && tableCandidatePreviewRequestRef.current === requestId) {
        setTableCandidateState("error");
        setTableCandidateMessage(error instanceof Error ? error.message : "Tablo önizlemesi yüklenemedi.");
      }
    } finally {
      if (tableCandidatePreviewControllerRef.current === controller) tableCandidatePreviewControllerRef.current = undefined;
    }
  }
  async function submitTableCandidate(id: string, candidateIndex = tableCandidateIndexes[id] ?? 1) {
    if (!workspaceId || !projectId) return;
    const requestId = ++tableCandidateSubmissionRequestRef.current;
    const requestedScope = `${workspaceId}:${projectId}`;
    setTableCandidateState("submitting"); setTableCandidateMessage("");
    try {
      await submitProjectTableCandidateReview(workspaceId, projectId, id, candidateIndex);
      if (tableCandidateSubmissionRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || !sourceInventoryRef.current.some((item) => item.id === id)) return;
      setTableCandidateState("submitted");
      setTableCandidateMessage("Seçtiğiniz tablo inceleme kuyruğuna gönderildi. Onay gelmeden ana veriye eklenmez.");
    } catch (error) {
      if (tableCandidateSubmissionRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || !sourceInventoryRef.current.some((item) => item.id === id)) return;
      setTableCandidateState("error");
      setTableCandidateMessage(error instanceof Error ? error.message : "Tablo incelemeye gönderilemedi.");
    }
  }
  async function createSourceOutput(item: ProjectSourceInventoryItem, exportType: "CSV" | "XLSX") {
    if (!workspaceId || !projectId) return;
    const datasetId = item.id;
    const requestedScope = projectDataScope;
    const requestId = ++sourceCleanOutputRequestRef.current;
    const controller = new AbortController();
    sourceCleanOutputControllerRef.current?.abort();
    sourceCleanOutputControllerRef.current = controller;
    sourceGroupExportControllerRef.current?.abort();
    sourceGroupExportControllerRef.current = undefined;
    sourceGroupExportRequestRef.current += 1;
    setSourceOutputState("creating"); setSourceOutputMessage(""); setSourceOutputDownloadUrl("");
    try {
      const started = await startProjectSourceCleanOutputExportJob(workspaceId, projectId, datasetId, exportType, sourceCleanOutputName(item.name));
      if (controller.signal.aborted || sourceCleanOutputRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) return;
      window.dispatchEvent(new Event("truven:jobs-updated"));
      const artifact = await waitForSourceCleanOutputExport(datasetId, exportType, started.jobId, controller.signal, requestId, requestedScope);
      if (controller.signal.aborted || sourceCleanOutputRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) return;
      const downloadUrl = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/exports/${encodeURIComponent(artifact.id)}/download`);
      setSourceOutputState("created");
      setSourceOutputDownloadUrl(downloadUrl);
      setSourceOutputMessage(`${exportType === "CSV" ? "CSV" : "Excel paketi"} hazırlandı. İndirme şimdi başlıyor; başlamazsa aşağıdaki bağlantıyı kullanın.`);
      window.location.assign(downloadUrl);
    } catch (error) {
      if (!controller.signal.aborted && sourceCleanOutputRequestRef.current === requestId && projectDataScopeRef.current === requestedScope && activeDatasetIdRef.current === datasetId) {
        setSourceOutputState("error");
        setSourceOutputMessage(error instanceof Error ? error.message : "Temiz çıktı oluşturulamadı.");
      }
    } finally {
      if (sourceCleanOutputControllerRef.current === controller) sourceCleanOutputControllerRef.current = undefined;
    }
  }
  async function waitForSourceCleanOutputExport(datasetId: string, exportType: "CSV" | "XLSX", jobId: string, signal: AbortSignal, requestId: number, requestedScope: string): Promise<ProjectSourceOutputExport> {
    if (!workspaceId || !projectId) throw new Error("Proje seçimi bulunamadı.");
    for (let attempt = 0; attempt < 45; attempt += 1) {
      await wait(analysisPollDelay);
      if (signal.aborted || sourceCleanOutputRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) throw new DOMException("Aborted", "AbortError");
      const current = await getProjectSourceCleanOutputExportJob(workspaceId, projectId, datasetId, exportType, jobId, fetch, signal);
      if (signal.aborted || sourceCleanOutputRequestRef.current !== requestId || projectDataScopeRef.current !== requestedScope || activeDatasetIdRef.current !== datasetId) throw new DOMException("Aborted", "AbortError");
      window.dispatchEvent(new Event("truven:jobs-updated"));
      if (current.state === "FAILED") throw new Error("Temiz çıktı oluşturulamadı. Arka plan işleri panelinden hata kodunu kontrol edin.");
      if (current.state === "COMPLETED" && current.result) return current.result;
    }
    throw new Error("Temiz çıktı arka planda devam ediyor. Sonucu üst çubuktaki arka plan işleri panelinden izleyebilirsiniz.");
  }
  async function createSourceGroupOutput(sourceType: SourceGroup["key"], exportType: "CSV" | "XLSX") {
    if (!workspaceId || !projectId) return;
    const requestedScope = sourceGroupExportScope;
    const requestId = ++sourceGroupExportRequestRef.current;
    const controller = new AbortController();
    sourceGroupExportControllerRef.current?.abort();
    sourceGroupExportControllerRef.current = controller;
    sourceCleanOutputControllerRef.current?.abort();
    sourceCleanOutputControllerRef.current = undefined;
    sourceCleanOutputRequestRef.current += 1;
    setSourceOutputState("creating"); setSourceOutputMessage(""); setSourceOutputDownloadUrl("");
    try {
      const started = await startProjectSourceGroupOutputExportJob(workspaceId, projectId, sourceType, exportType, `${sourceGroupLabel(sourceType)} — işlenebilir çıktı`);
      if (controller.signal.aborted || sourceGroupExportRequestRef.current !== requestId || sourceGroupExportScopeRef.current !== requestedScope) return;
      window.dispatchEvent(new Event("truven:jobs-updated"));
      const artifact = await waitForSourceGroupOutputExport(sourceType, exportType, started.jobId, controller.signal, requestId, requestedScope);
      if (controller.signal.aborted || sourceGroupExportRequestRef.current !== requestId || sourceGroupExportScopeRef.current !== requestedScope) return;
      const downloadUrl = apiPath(`/workspaces/${encodeURIComponent(workspaceId)}/projects/${encodeURIComponent(projectId)}/exports/${encodeURIComponent(artifact.id)}/download`);
      setSourceOutputState("created");
      setSourceOutputDownloadUrl(downloadUrl);
      setSourceOutputMessage(`${exportType === "CSV" ? "CSV" : "Excel"} çıktısı bu gruptaki tüm yapılandırılmış kayıtlarla hazırlandı. İndirme şimdi başlıyor; başlamazsa aşağıdaki bağlantıyı kullanın.`);
      window.location.assign(downloadUrl);
    } catch (error) {
      if (!controller.signal.aborted && sourceGroupExportRequestRef.current === requestId && sourceGroupExportScopeRef.current === requestedScope) {
        setSourceOutputState("error");
        setSourceOutputMessage(error instanceof Error ? error.message : "Kaynak grubu çıktısı oluşturulamadı.");
      }
    } finally {
      if (sourceGroupExportControllerRef.current === controller) sourceGroupExportControllerRef.current = undefined;
    }
  }
  async function waitForSourceGroupOutputExport(sourceType: SourceGroup["key"], exportType: "CSV" | "XLSX", jobId: string, signal: AbortSignal, requestId: number, requestedScope: string): Promise<ProjectSourceOutputExport> {
    if (!workspaceId || !projectId) throw new Error("Proje seçimi bulunamadı.");
    for (let attempt = 0; attempt < 45; attempt += 1) {
      await wait(analysisPollDelay);
      if (signal.aborted || sourceGroupExportRequestRef.current !== requestId || sourceGroupExportScopeRef.current !== requestedScope) throw new DOMException("Aborted", "AbortError");
      const current = await getProjectSourceGroupOutputExportJob(workspaceId, projectId, sourceType, exportType, jobId, fetch, signal);
      if (signal.aborted || sourceGroupExportRequestRef.current !== requestId || sourceGroupExportScopeRef.current !== requestedScope) throw new DOMException("Aborted", "AbortError");
      window.dispatchEvent(new Event("truven:jobs-updated"));
      if (current.state === "FAILED") throw new Error("Kaynak grubu çıktısı oluşturulamadı. Arka plan işleri panelinden hata kodunu kontrol edin.");
      if (current.state === "COMPLETED" && current.result) return current.result;
    }
    throw new Error("Kaynak grubu çıktısı arka planda devam ediyor. Sonucu üst çubuktaki arka plan işleri panelinden izleyebilirsiniz.");
  }
  return <section className="data-hub analysis-workspace" aria-labelledby="data-hub-title">
    <header className="analysis-workspace-heading">
      <div><h1 id="data-hub-title">Veri ve analiz</h1><p>Kaynakları türlerine göre hazırlayın ve proje genelinde analiz edin.</p></div>
      <div className="analysis-workspace-actions"><span className={eligibleSourceCount ? "analysis-ready" : "analysis-ready is-empty"}><i aria-hidden="true" /> {projectHasNoSources ? "Henüz kaynak eklenmedi" : analysisStatusUnavailable ? "Analiz durumu doğrulanamadı" : analysisStageComplete ? `${eligibleSourceCount} kaynak analiz edildi` : sourceInventoryStatus === "error" && !sourceInventory.length ? "Kaynak envanteri yüklenemedi" : analysedEligibleSourceCount ? `${analysedEligibleSourceCount} analiz edildi · ${pendingAnalysisSources.length} hazır` : `${sourceInventory.length} kaynaktan ${eligibleSourceCount}’ü analize hazır`}</span><button className="ui-button" type="button" onClick={() => analysisStageComplete && onOpenInsights ? onOpenInsights() : void runAllSourceAnalysis()} disabled={!projectId || allSourceAnalysisState === "running" || analysisStatusUnavailable || (analysisStageComplete ? !onOpenInsights : !selectedAnalysisSourceCount)}>{analysisActionLabel}<ArrowRight size={16} aria-hidden="true" /></button></div>
    </header>
    {failedProjectDataSections.length > 0 && <section className="data-hub-load-warning" role="status"><CircleAlert size={20} aria-hidden="true" /><div><strong>Bazı proje bilgileri yenilenemedi</strong><p>Son başarılı bilgiler korunuyor. Eksik bölümler: {failedProjectDataSections.join(", ")}.</p></div><button type="button" className="secondary-action" onClick={() => { if (projectDatasetsStatus === "error") void loadProjectDatasets(); if (sourceInventoryStatus === "error") void loadSourceInventory(); if (persistedInsightsStatus === "error") void loadPersistedInsights(); }}><RefreshCw size={16} aria-hidden="true" /> Eksik bilgileri yenile</button></section>}
    <ol className="analysis-stage-nav" aria-label="Analiz aşamaları"><li className={currentWorkflowStage > 1 ? "is-complete" : "is-active"}><span>{currentWorkflowStage > 1 ? <Check size={16} aria-label="Tamamlandı" /> : "1"}</span><div><strong>Kaynak türleri</strong><small>{currentWorkflowStage > 1 ? "Kaynaklar gruplandırıldı" : "Kaynakları gruplandırın"}</small></div></li><li className={currentWorkflowStage > 2 ? "is-complete" : currentWorkflowStage === 2 ? "is-active" : ""}><span>{currentWorkflowStage > 2 ? <Check size={16} aria-label="Tamamlandı" /> : "2"}</span><div><strong>Yapılandır</strong><small>{currentWorkflowStage > 2 ? "Kayıtlar yapılandırıldı" : currentWorkflowStage === 2 ? "Yapılandırılmış veriyi kontrol edin" : "Veriyi yapılandırın ve doğrulayın"}</small></div></li><li className={analysisStageComplete ? "is-complete" : currentWorkflowStage === 3 ? "is-active" : ""}><span>{analysisStageComplete ? <Check size={16} aria-label="Tamamlandı" /> : "3"}</span><div><strong>Analiz sonuçları</strong><small>{analysisStageComplete ? "İçgörüler hazır" : currentWorkflowStage === 3 ? "Kaynaklar analiz ediliyor" : "Sonuçları inceleyin ve paylaşın"}</small></div></li></ol>
    {eligibleSourceCount > 0 && !analysisStageComplete && <section className="analysis-scope" aria-labelledby="analysis-scope-title"><header><div><h2 id="analysis-scope-title">Analiz kapsamı</h2><span aria-live="polite">{selectedAnalysisSourceCount} seçili · {analysedEligibleSourceCount} analiz edildi</span></div><button type="button" className="text-button" disabled={allSourceAnalysisState === "running" || pendingAnalysisSources.length === 0} onClick={() => setSelectedAnalysisSourceIds(allPendingSourcesSelected ? [] : pendingAnalysisSources.map((item) => item.id))}>{allPendingSourcesSelected ? "Seçimi temizle" : "Tümünü seç"}</button></header><div className="analysis-scope-options" role="group" aria-label="Analize dahil edilecek kaynaklar">{eligibleAnalysisSources.map((item) => { const analysed = analysedDatasetIds.has(item.id); const selected = selectedAnalysisSourceIds.includes(item.id); return <label key={item.id} className={selected ? "is-selected" : analysed ? "is-complete" : ""}><input type="checkbox" name="analysis-source" value={item.id} checked={selected} disabled={analysed || allSourceAnalysisState === "running"} onChange={(event) => { const checked = event.currentTarget.checked; setSelectedAnalysisSourceIds((current) => checked ? [...current, item.id] : current.filter((id) => id !== item.id)); }} /><span className="analysis-scope-icon">{analysed ? <Check size={16} aria-hidden="true" /> : sourceIcon(item, 17)}</span><span><strong>{item.name}</strong><small>{sourceFormatCopy(item)} · {analysed ? "Analiz edildi" : sourceRecordCopy(item)}</small></span></label>; })}</div></section>}
    <section className="analysis-console" aria-label="Proje veri çalışma alanı">
      <section className="analysis-source-list analysis-source-groups" aria-labelledby="analysis-source-title"><header><h2 id="analysis-source-title">Kaynak türleri ({sourceGroups.filter((group) => group.items.length > 0).length})</h2><button type="button" className="icon-action" aria-label="Kaynakları yenile" disabled={projectDataRefreshing} onClick={() => { void loadProjectDatasets(); void loadSourceInventory(); void loadPersistedInsights(); setSourceGroupReloadKey((value) => value + 1); }}><RefreshCw size={17} aria-hidden="true" /></button></header><div className="analysis-source-columns"><span>Tür</span><span>Özet</span><span>Durum</span></div><ul>{sourceGroups.filter((group) => group.items.length > 0).map((group) => { const eligibleItems = group.items.filter((item) => item.analysisParticipation === "ELIGIBLE"); const eligible = eligibleItems.length; const selected = group.key === activeSourceGroup?.key; const groupAnalysisComplete = eligible > 0 && eligibleItems.every((item) => analysedDatasetIds.has(item.id)); const participation = group.items.some((item) => item.analysisParticipation === "VALIDATION_REQUIRED") ? { label: "Doğrulama gerekli", tone: "review" } : groupAnalysisComplete ? { label: "Analiz tamamlandı", tone: "included" } : eligible ? { label: "Hazır", tone: "included" } : { label: "Kullanılamıyor", tone: "unavailable" }; const countLabel = group.key === "IMAGE" ? "görsel" : group.key === "DOCUMENT" ? "dosya" : "dosya"; return <li key={group.key}><button type="button" className={selected ? "is-selected" : ""} onClick={() => { const first = group.items[0]; setSelectedDatasetId(first.id); setSelectedDatasetVersionId(projectDatasets.find((dataset) => dataset.id === first.id)?.rawVersionId); }}><span className="analysis-source-name">{sourceIcon(group.items[0], 24)}<span><strong>{group.label}</strong><small>{group.items.length} {countLabel}</small></span></span><span className="analysis-group-summary">{selected && groupOutputPreview ? `${groupOutputPreview.rowCount} yapılandırılmış kayıt` : `${eligible} analiz için uygun`}</span><span className={`analysis-source-state is-${participation.tone}`}>{participation.tone === "included" ? <Check size={14} aria-hidden="true" /> : <CircleAlert size={14} aria-hidden="true" />}{participation.label}<ArrowRight size={14} aria-hidden="true" /></span></button></li>; })}</ul><details className="analysis-advanced" onToggle={(event) => setAdvancedToolsOpen(event.currentTarget.open)}><summary>Gelişmiş işlemler <ChevronDown size={18} aria-hidden="true" /></summary><div><button type="button" onClick={() => void understandFields()} disabled={!activeDatasetId || understandingState === "running"}>Alanları anla</button><button type="button" onClick={() => void createPlan()} disabled={!activeDatasetId || planState === "running"}>Temizleme planı</button><button type="button" onClick={() => void createMasterPlan()} disabled={masterPlanState === "running"}>Bağlantıları planla</button><button type="button" onClick={() => document.getElementById("filter-preview-title")?.scrollIntoView({ behavior: "smooth" })}>Sözle filtrele</button></div></details></section>
      <section className="analysis-source-detail" aria-labelledby="selected-source-title">
        {projectHasNoSources ? <>
          <header><div><FileSpreadsheet size={28} aria-hidden="true" /><div><h2 id="selected-source-title">Henüz kaynak eklenmedi</h2><p>Dosyalarınızı eklediğinizde bu projenin kaynaklarını burada göreceksiniz.</p></div></div></header>
          <div className="analysis-preview-empty"><FileText size={24} aria-hidden="true" /><p>İlk dosyanızı “Veri ekle” düğmesiyle yükleyin.</p></div>
        </> : <>
        <header><div>{activeSourceGroup?.items[0] ? sourceIcon(activeSourceGroup.items[0], 28) : <FileSpreadsheet size={28} aria-hidden="true" />}<div><h2 id="selected-source-title">{selectedSourceLabel}</h2><p>{activeSourceGroup?.items.length ?? 0} kaynak · {selectedRecordCopy}{sourceGroupOutput?.structuredSourceCount ? ` · ${sourceGroupOutput.structuredSourceCount} kaynak yapılandırıldı` : ""}</p></div></div><span className={`analysis-detail-status is-${groupParticipation.tone}`}>{groupParticipation.label}</span></header>
        {activeSourceNeedsStructure && <div className="analysis-detail-actions"><button type="button" className="secondary-action" onClick={() => { setIsStructuredDataExpanded(true); window.requestAnimationFrame(() => document.getElementById("structured-data-full")?.scrollIntoView({ behavior: "smooth", block: "start" })); }} disabled={sourceOutputState === "creating" || !sourceGroupOutput?.rowCount}><Eye size={16} aria-hidden="true" /> Yapılandırılmış veriyi incele</button><button type="button" className="secondary-action" onClick={() => activeSourceGroup && void createSourceGroupOutput(activeSourceGroup.key, "XLSX")} disabled={sourceOutputState === "creating" || !sourceGroupOutput?.rowCount}><FileSpreadsheet size={16} aria-hidden="true" /> Excel çıktısı oluştur</button></div>}
        <h3>{sourceGroupOutput ? "Yapılandırılmış veri önizleme" : "Yapılandırılmış çıktı hazırlanıyor"}</h3>
        {selectedColumns.length ? <DataTable headers={selectedColumns}>{selectedRows.slice(0, 8).map((row, index) => <tr key={index}>{selectedColumns.map((column) => <td key={column}>{row[column]}</td>)}</tr>)}</DataTable> : <div className="analysis-preview-empty">{activeSourceGroup?.items[0] ? sourceIcon(activeSourceGroup.items[0], 24) : <FileText size={24} aria-hidden="true" />}<p>Bu türdeki kaynaklar hazırlanıyor veya yapılandırılabilir kayıt bulunmuyor.</p></div>}
        <div className="analysis-lineage"><span>{activeSourceGroup?.items.length ?? 0} {selectedSourceLabel.toLocaleLowerCase("tr-TR")} kaynağı</span><ArrowRight size={15} aria-hidden="true" /><span>Yapılandırılmış kayıtlar</span><ArrowRight size={15} aria-hidden="true" /><span>Proje analizi</span></div>
        {activeSourceGroup && <details className="analysis-group-members"><summary><Folder size={17} aria-hidden="true" /> Bu gruptaki {activeSourceGroup.items.length} kaynak <ChevronDown size={17} aria-hidden="true" /></summary><ul>{activeSourceGroup.items.map((item) => <li key={item.id}><span>{sourceIcon(item, 15)} {item.name}</span><small>{sourceFormatCopy(item)} · {sourceParticipationCopy(item).label}</small></li>)}</ul></details>}
        {sourceOutputMessage && <p role={sourceOutputState === "error" ? "alert" : "status"} className="analysis-output-message">{sourceOutputMessage}{sourceOutputDownloadUrl && <> <a href={sourceOutputDownloadUrl}>Çıktıyı indir</a></>}</p>}
        </>}
      </section>
      <aside className="analysis-next-step"><div className="next-action-icon"><ClipboardList size={23} aria-hidden="true" /></div><h2>Sonraki adım</h2><strong>{projectHasNoSources ? "İlk veri kaynağını ekleyin" : analysisStatusUnavailable ? "Analiz durumu doğrulanamadı" : analysisStageComplete ? "İçgörüler hazır" : groupParticipation.tone === "review" ? "Tablo yapısını doğrulayın" : sourceGroupOutput ? `${sourceGroupRecordLabel(activeSourceGroup?.key)} hazır` : "Yapılandırılmış çıktıyı kontrol edin"}</strong><p>{projectHasNoSources ? "Kaynaklar eklendiğinde veri hazırlığı ve analiz adımları burada kullanılabilir olur." : analysisStatusUnavailable ? "Mevcut analiz sonucu alınamadı. Aynı analizi yeniden başlatmadan önce eksik proje bilgisini yenileyin." : analysisStageComplete ? "Tüm uygun kaynaklar analiz edildi. Doğrulanmış bulguları ve kanıtlarını İçgörüler ekranından inceleyebilirsiniz." : groupParticipation.tone === "review" ? "Bu türde doğrulama bekleyen kaynaklar var; onları onaylamadan analize katılmaz." : "Bu proje için uygun kaynaklardan elde edilen yapılandırılmış kayıtları birlikte görüyorsunuz. Her kayıt kendi kaynak dosyasıyla eşleşmeye devam eder."}</p><button type="button" className="ui-button" onClick={() => projectHasNoSources ? onAddDataset?.() : analysisStageComplete && onOpenInsights ? onOpenInsights() : void runAllSourceAnalysis()} disabled={projectHasNoSources ? !onAddDataset : !activeSourceGroup || allSourceAnalysisState === "running" || analysisStatusUnavailable || (analysisStageComplete ? !onOpenInsights : !selectedAnalysisSourceCount)}>{projectHasNoSources ? "Veri ekle" : analysisActionLabel}<ArrowRight size={16} aria-hidden="true" /></button></aside>
    </section>
    {isStructuredDataExpanded && selectedColumns.length > 0 && <section id="structured-data-full" className="structured-data-full" aria-labelledby="structured-data-full-title" tabIndex={-1}>
      <header><div><p className="structured-data-kicker">İşlenebilir veri</p><h2 id="structured-data-full-title">Yapılandırılmış veri — {selectedSourceLabel}</h2><p>{sourceGroupOutput?.rowCount ?? selectedRows.length} kaydı kaynak dosyasıyla eşleşmesini koruyarak inceleyin. {sourceGroupOutput && sourceGroupOutput.rowCount > selectedRows.length ? `İlk ${selectedRows.length} kayıt gösteriliyor.` : "Tüm kullanılabilir kayıtlar gösteriliyor."}</p></div><button type="button" className="secondary-action" onClick={() => setIsStructuredDataExpanded(false)}>Önizlemeye dön</button></header>
      <DataTable headers={selectedColumns}>{selectedRows.map((row, index) => <tr key={index}>{selectedColumns.map((column) => <td key={column}>{row[column]}</td>)}</tr>)}</DataTable>
    </section>}
    <div className="dataset-context" aria-label="Veri seti sürüm bilgisi"><FileSpreadsheet size={18} aria-hidden="true" /><span><strong>{activeDatasetName ?? "Kaynak bekleniyor"}</strong> · {rowCount ?? "—"} kayıt</span><Status tone={isOriginal ? "neutral" : activeTab === "cleaned" ? "success" : "neutral"}>{datasetVersionStatus(activeTab)}</Status></div>
    <DataReadinessGuide status={qualityStatus} snapshot={qualitySnapshot} onOpenQuality={() => setActiveTab("quality")} onRetry={() => void loadQuality()} />
    <section className="project-datasets" aria-label="Bu projedeki veri setleri"><div><h2>Bu projedeki veri setleri</h2><p>{projectDatasetsStatus === "loading" ? "Veri setleri yükleniyor…" : projectDatasetsStatus === "refreshing" ? `${projectDatasets.length} veri seti gösteriliyor; liste yenileniyor…` : projectDatasetsStatus === "error" ? projectDatasets.length ? `${projectDatasets.length} veri setinin son başarılı listesi gösteriliyor.` : "Veri setleri yüklenemedi." : projectDatasets.length ? `${projectDatasets.length} veri seti bu proje kapsamında tutuluyor.` : "Bu projeye henüz veri seti eklenmedi."}</p></div>{projectDatasets.length > 0 && <ul>{projectDatasets.map((item) => <li key={item.id}><button type="button" className={item.id === activeDatasetId ? "project-dataset is-selected" : "project-dataset"} onClick={() => { setSelectedDatasetId(item.id); setSelectedDatasetVersionId(item.rawVersionId); }}><FileSpreadsheet size={15} aria-hidden="true" /> {item.name}{item.id === activeDatasetId && <span>Şu an görüntüleniyor</span>}</button></li>)}</ul>}</section>
    {sourceInventory.length > 0 && <section className="source-inventory" aria-labelledby="source-inventory-title"><header><h2 id="source-inventory-title">Bu projedeki kaynaklar</h2><p>Sistem her dosyayı ayrı inceler. Aşağıda dosyanın ne olduğu ve sonraki adımı görünür; ham içerik burada gösterilmez.</p></header><ul>{sourceInventory.map((item) => { const participation = sourceParticipationCopy(item); return <li key={item.id}><span className={`source-type source-type-${item.sourceType.toLowerCase()}`}>{item.sourceType === "TABLE" ? "Tablo" : item.sourceType === "IMAGE" ? "Görsel" : "Belge"}</span><div><strong>{item.name}</strong><p>{sourceInventoryCopy(item)}</p>{item.participationReason && <p><strong>Analiz durumu:</strong> {item.participationReason}</p>}{item.nextAction && <p><strong>Sonraki adım:</strong> {item.nextAction}</p>}{tableCandidateCopy(item) && <p><strong>Tablo doğrulaması:</strong> {tableCandidateCopy(item)}</p>}{item.tableCandidate?.state === "REVIEW_REQUIRED" && <div className="source-actions">{(item.tableCandidate.candidateCount ?? 1) > 1 && <label>Bulunan tablo <select aria-label={`${item.name} tablosunu seç`} value={tableCandidateIndexes[item.id] ?? 1} onChange={(event) => setTableCandidateIndexes((current) => ({ ...current, [item.id]: Number(event.target.value) }))}>{Array.from({ length: item.tableCandidate.candidateCount ?? 1 }, (_, index) => <option key={index + 1} value={index + 1}>Tablo {index + 1}</option>)}</select></label>}<button type="button" className="text-button" onClick={() => void previewTableCandidate(item.id)}>{tableCandidateState === "loading" ? "Önizleme hazırlanıyor…" : "Tablo önizlemesini gör"}</button><button type="button" className="text-button" onClick={() => void submitTableCandidate(item.id)} disabled={tableCandidateState === "submitting"}>{tableCandidateState === "submitting" ? "Gönderiliyor…" : "İncelemeye gönder"}</button></div>}</div><span className={`source-readiness is-${participation.tone}`}>{participation.label}</span></li>; })}</ul>{tableCandidatePreview?.columns.length ? <section className="changes-panel" aria-live="polite"><h2>Çıkarılan tablo önizlemesi</h2><p>Tablo {tableCandidatePreview.candidateIndex} / {tableCandidatePreview.candidateCount}. Bu tablo henüz ana veriye eklenmedi; sütunları ve örnek satırları kontrol edin.</p><DataTable headers={tableCandidatePreview.columns}>{tableCandidatePreview.rows.map((row, index) => <tr key={index}>{tableCandidatePreview.columns.map((column) => <td key={column}>{row[column]}</td>)}</tr>)}</DataTable></section> : null}{tableCandidateMessage && <p role={tableCandidateState === "error" ? "alert" : "status"}>{tableCandidateMessage}</p>}</section>}
    {(() => { const selectedSource = activeSource; const canCreateOutput = selectedSource?.analysisParticipation === "ELIGIBLE" && (selectedSource.sourceKind === "FEEDBACK_IMAGE" || selectedSource.sourceKind === "DOCUMENT_TEXT"); return canCreateOutput && selectedSource ? <section className="changes-panel source-output-panel" aria-labelledby="source-output-title"><h2 id="source-output-title">İşlenebilir veri seti olarak dışa aktarın</h2><p>Yorumlar okunabilir satırlara ve alanlara ayrılır; kaynak görsel değişmeden kalır. Dosya adı: <strong>{sourceCleanOutputName(selectedSource.name)}</strong>.</p><div className="source-actions"><button type="button" className="secondary-action" disabled={sourceOutputState === "creating"} onClick={() => void createSourceOutput(selectedSource, "CSV")}>{sourceOutputState === "creating" ? "Hazırlanıyor…" : "CSV oluştur"}</button><button type="button" className="ui-button" disabled={sourceOutputState === "creating"} onClick={() => void createSourceOutput(selectedSource, "XLSX")}>Excel oluştur</button></div>{sourceOutputMessage && <p role={sourceOutputState === "error" ? "alert" : "status"}>{sourceOutputMessage}</p>}</section> : null; })()}
    {masterPlanState === "error" && <section className="quality-panel"><div><h2>Ana veri planı oluşturulamadı</h2><p role="alert">Veriler değiştirilmedi. Lütfen tekrar deneyin.</p></div></section>}
    {masterDatasetPlan && <MasterDatasetPlanPanel plan={masterDatasetPlan} datasets={projectDatasets} reviewState={masterPlanReviewState} onSubmitReview={() => void submitMasterPlanReview()} />}
    {failedImport && <section className="quality-panel" aria-label="İçe aktarma hatası"><div><h2>İçe aktarma tamamlanamadı</h2><p>{importFailureRecovery(activeDataset?.errorCode)}</p>{retryState === "error" && <p role="alert">İçe aktarma yeniden başlatılamadı. Lütfen tekrar deneyin.</p>}<button type="button" className="secondary-action" disabled={retryState === "submitting"} onClick={() => void retryImport()}>{retryState === "submitting" ? "Yeniden başlatılıyor…" : "Tekrar dene"}</button></div></section>}
    {analysisState !== "idle" && <AnalysisStatusPanel state={analysisState} message={analysisMessage} planMessage={analysisPlanMessage} jobId={analysisJobId} result={analysisResult} onRetry={() => void runAnalysis()} />}
    {allSourceAnalysisState !== "idle" && <AllSourceAnalysisPanel result={allSourceAnalysis} state={allSourceAnalysisState} message={allSourceAnalysisMessage} jobId={allSourceAnalysisJobId} createdAt={allSourceAnalysisCreatedAt} restored={allSourceAnalysisRestored} sourceInventoryStatus={sourceInventoryStatus} changedScopeAnalysisIds={changedScopeAnalysisIds} onAnalyzeChangedScope={(ids) => void runAllSourceAnalysis(ids)} onOpenPreviousEvidence={openAnalysisHistoryJob} comparisonReturn={projectAnalysisComparisonReturnTarget(analysisComparisonTrail, "previous")?.jobId !== allSourceAnalysisJobId ? projectAnalysisComparisonReturnTarget(analysisComparisonTrail, "previous") : undefined} comparisonOrigin={analysisComparisonTrail.length > 1 ? projectAnalysisComparisonReturnTarget(analysisComparisonTrail, "origin") : undefined} comparisonDepth={analysisComparisonTrail.length} onReturnComparison={returnToAnalysisComparison} onReturnComparisonOrigin={returnToAnalysisComparisonOrigin} progress={allSourceProgress} scopeIds={allSourceAnalysisScopeIds} sources={sourceInventory} history={allSourceAnalysisHistory} historyStatus={analysisHistoryStatus} />}
    {analysisHistoryStatus !== "idle" && <AnalysisHistoryPanel items={allSourceAnalysisHistory} status={analysisHistoryStatus} sourceInventoryStatus={sourceInventoryStatus} sources={sourceInventory} analysisCandidateIds={pendingAnalysisSources.map((item) => item.id)} analysisRunning={allSourceAnalysisState === "running"} activeJobId={allSourceAnalysisJobId} onAnalyzeMissing={(ids) => void runAllSourceAnalysis(ids)} onRefreshOlder={(ids) => void runAllSourceAnalysis(ids, true)} onOpen={openAnalysisHistoryItem} onRetry={() => void loadAnalysisHistory()} />}
    {insightDraft && <AgenticInsightDraftPanel draft={insightDraft} questions={suggestedQuestions} state={insightPublishState} message={insightDraftMessage} onPublish={() => void publishInsightDraft()} />}
    {chartPlan && <AgenticChartPlanPanel plan={chartPlan} request={chartRequest} requestState={chartRequestState} message={chartRequestMessage} onRequestChange={setChartRequest} onRequest={() => void requestChartView()} />}
    {forecast && <ForecastPanel forecast={forecast} draft={forecastInsightDraft} state={forecastPublishState} message={forecastInsightMessage} onPublish={() => void publishForecastInsightDraft()} />}
    {!insightDraft && insightDraftMessage && <p className="analysis-draft-message" role="status">{insightDraftMessage}</p>}
    {advancedToolsOpen && activeDatasetId && <section className="filter-preview" aria-labelledby="filter-preview-title"><h2 id="filter-preview-title">Veriyi sözle filtreleyin</h2><p>Örn. <em>gelir 100 bin üzeri</em> veya <em>bölge "İstanbul"</em>. Önce neyin filtreleneceğini görürsünüz; veri değişmez.</p><div><input aria-label="Filtre isteğiniz" value={filterRequest} onChange={(event) => setFilterRequest(event.target.value)} placeholder="Örn. gelir 150 üzeri" /><button className="secondary-action" type="button" disabled={filterState === "loading" || !filterRequest.trim()} onClick={() => void previewFilter()}>{filterState === "loading" ? "Kontrol ediliyor…" : "Filtreyi önizle"}</button></div>{filterState === "error" && <p role="alert">Filtre önizlemesi hazırlanamadı. Lütfen alan adını ve değeri açıkça yazın.</p>}{filterPreview && <p role="status">{filterPreview.message}{filterPreview.state === "READY" ? ` ${filterPreview.filters.map((item) => item.label).join(" · ")} — ${filterPreview.matchingRowCount} kayıt etkilenecek.` : ""}</p>}{filterPreview?.state === "READY" && <button className="ui-button" type="button" disabled={analysisState === "running"} onClick={() => void runAnalysis(filterPreview.filters)}>{analysisState === "running" ? "Analiz ediliyor…" : "Bu kapsamla analiz et"}</button>}</section>}
    {understandingState === "error" && <section className="quality-panel"><div><h2>Alan analizi tamamlanamadı</h2><p role="alert">Kaynak korunuyor. Lütfen tekrar deneyin.</p></div></section>}
    {understanding && <section className="understanding-panel" aria-live="polite"><header><div><h2>Alan anlama sonucu</h2><p>{understanding.state === "COMPLETED" ? "AI, yalnız güvenli profil üzerinden alan anlamlarını önerdi." : "AI yapılandırması olmadan güvenli profil kuralları kullanıldı."}</p></div><Status tone={understanding.state === "COMPLETED" ? "success" : "neutral"}>{understanding.state === "COMPLETED" ? "AI önerisi" : "Güvenli fallback"}</Status></header><ul>{understanding.fields.map((field) => <li key={field.name}><strong>{field.name}</strong><span>{field.semantic_type} · güven %{field.confidence}</span><p>{field.pii_risk ? "PII riski: ham içerik AI’a gönderilmedi." : field.reason}</p></li>)}</ul></section>}
    {planState === "error" && <section className="quality-panel"><div><h2>Temizleme planı oluşturulamadı</h2><p role="alert">Veri değiştirilmedi. Lütfen tekrar deneyin.</p></div></section>}
    {cleaningPlan && <section className="understanding-panel" aria-live="polite"><header><div><h2>Temizleme planı</h2><p>{reviewSubmitted ? "İnceleme kaydı oluşturuldu; onay gelene kadar veri değişmeyecek." : cleaningPlan.state === "READY_FOR_REVIEW" ? "Bazı öneriler uygulamadan önce inceleme gerektirir." : "Öneriler düşük riskli; temizlenmiş sürümü yalnız siz oluşturabilirsiniz."}</p></div><Status tone={cleaningPlan.state === "READY" ? "success" : "warning"}>{cleaningPlan.state === "READY" ? "Hazır" : "İnceleme gerekli"}</Status></header><ul>{cleaningPlan.steps.map((step) => <li key={`${step.field}-${step.action}`}><strong>{step.field}</strong><span>{step.action} · {step.risk === "LOW" ? "düşük risk" : "onay gerekli"}</span><p>{step.reason}</p></li>)}</ul>{cleaningPlan.state === "READY_FOR_REVIEW" && !reviewSubmitted && <button className="secondary-action" type="button" disabled={planState === "running"} onClick={() => void submitPlanReview()}>İnceleme kuyruğuna gönder</button>}{cleaningPlan.state === "READY" && <button className="secondary-action" type="button" disabled={cleaningApplyState === "running"} onClick={() => void applyCleaningPlan()}>{cleaningApplyState === "running" ? "Temiz sürüm oluşturuluyor…" : "Temizlenmiş sürüm oluştur"}</button>}{cleaningApplyState !== "idle" && <p role={cleaningApplyState === "error" ? "alert" : "status"} className={cleaningApplyState === "error" ? "plan-review-message is-error" : "plan-review-message"}>{cleaningApplyMessage}</p>}</section>}
    <Tabs tabs={dataTabs} activeId={activeTab} onChange={setActiveTab} />
    <div className="data-toolbar" aria-label="Tablo araçları"><span><strong>{preview?.rowCount ?? rowCount ?? 0}</strong> toplam · <strong>{preview?.rowCount ?? rowCount ?? 0}</strong> görünür · <strong>0</strong> seçili</span><div><button type="button" className="text-button" disabled={!hasDataset}>Sütunlar</button><button type="button" className="text-button" disabled={!hasDataset}>Yoğunluk</button><button type="button" className="text-button" disabled={!hasDataset}>Dışa aktar</button></div></div>
    {activeTab === "quality" ? <QualityPanel onOpenReview={onOpenReview} status={qualityStatus} snapshot={qualitySnapshot} error={qualityError} onRetry={loadQuality} /> : activeTab === "changes" ? <ChangesPanel hasDataset={hasDataset} summary={cleaningSummary} status={cleaningSummaryStatus} onRetry={() => void loadCleaningSummary()} /> : activeTab === "cleaned" ? <CleanedPanel hasDataset={hasDataset} summary={cleaningSummary} status={cleaningSummaryStatus} onRetry={() => void loadCleaningSummary()} /> : <DatasetPreviewPanel hasDataset={hasDataset} preview={preview} status={previewStatus} structuredOutput={sourceOutputPreview} onRetry={() => void loadDatasetPreview()} />}
    {activeTab === "original" && <p className="read-only-note"><Eye size={16} aria-hidden="true" /> Orijinal veri değiştirilemez; temizleme sonuçları yeni sürümde saklanır.</p>}
  </section>;
}

function MasterDatasetPlanPanel({ plan, datasets, reviewState, onSubmitReview }: { plan: MasterDatasetPlan; datasets: ProjectDatasetSummary[]; reviewState: "idle" | "submitting" | "submitted" | "error"; onSubmitReview: () => void }) {
  const copy = masterDatasetPlanCopy(plan, datasets);
  const datasetName = (id: string) => datasets.find((dataset) => dataset.id === id)?.name ?? "İlgili tablo";
  return <section className="understanding-panel master-dataset-plan" aria-live="polite"><header><div><h2>{copy.title}</h2><p>{copy.description}</p></div><Status tone={plan.state === "COMPLETED" ? "success" : "neutral"}>{plan.state === "COMPLETED" ? "AI önerisi" : plan.state === "NO_ELIGIBLE_DATASETS" ? "Tablo gerekli" : "Güvenli öneri"}</Status></header>{plan.masterDatasetId && <dl><div><dt>Başlangıç tablosu</dt><dd><strong>{copy.masterName}</strong></dd></div><div><dt>Her satır neyi anlatır?</dt><dd>{plan.recordGrain}</dd></div></dl>}{plan.enrichments.length > 0 && <><h3>Eklenebilecek bilgiler</h3><ul>{plan.enrichments.map((item) => <li key={item.datasetId}><strong>{datasetName(item.datasetId)}</strong><span>{item.columnsToAdd.join(", ")} eklenebilir</span><p>{item.reason}{item.connection ? ` Eşleşme kapsamı: %${item.connection.coverage}; ilişki: ${item.connection.cardinality === "ONE_TO_ONE" ? "bire bir" : "birden çoğa"}.` : ""}</p></li>)}</ul></>}{plan.deferredConnections.length > 0 && <section className="deferred-connections" aria-label="Ayrı tutulan kaynaklar"><h3>Şimdilik ayrı tutulan kaynaklar</h3><p>Bu kaynaklar analize kaybolmadan dahil edilir; yalnızca ana tabloya eklenmeleri güvenli bulunmadığı için ayrı tutulur.</p><ul>{plan.deferredConnections.map((item) => <li key={item.datasetId}><strong>{item.sourceName}</strong><p>{item.reason}</p></li>)}</ul></section>}<p className="plan-safety-note">Bu yalnızca bir öneridir. Henüz hiçbir tablo birleştirilmedi ve hiçbir veri değiştirilmedi.</p>{plan.masterDatasetId && reviewState !== "submitted" && <button className="secondary-action" type="button" disabled={reviewState === "submitting"} onClick={onSubmitReview}>{reviewState === "submitting" ? "İncelemeye gönderiliyor…" : "Birleştirme onayına gönder"}</button>}{reviewState === "submitted" && <p className="plan-review-message" role="status">Plan inceleme kuyruğuna gönderildi. Onay verilirse ayrı bir ana veri seti oluşturulur; kaynak dosyalar korunur.</p>}{reviewState === "error" && <p className="plan-review-message is-error" role="alert">Plan incelemeye gönderilemedi. Veriler değiştirilmedi; lütfen tekrar deneyin.</p>}</section>;
}

function analysisCoverageNames(sources: ProjectSourceInventoryItem[]) {
  if (!sources.length) return "Kaynak yok";
  const names = sources.slice(0, 2).map((source) => source.name).join(", ");
  return sources.length > 2 ? `${names} ve ${sources.length - 2} kaynak daha` : names;
}

function OlderEvidenceRefresh({ sources, evidenceAt, analysisRunning, onRefresh }: { sources: ProjectSourceInventoryItem[]; evidenceAt: Record<string, string | undefined>; analysisRunning: boolean; onRefresh: (ids: string[]) => void }) {
  const sourceIds = sources.map((source) => source.id);
  const sourceScopeKey = sourceIds.join("\u0000");
  const [selectedIds, setSelectedIds] = useState<string[]>(() => sourceIds);
  useEffect(() => {
    setSelectedIds(sourceIds);
  }, [sourceScopeKey]);
  const selected = sources.filter((source) => selectedIds.includes(source.id));
  const allSelected = sources.length > 0 && selected.length === sources.length;
  return <section className="analysis-older-refresh" aria-labelledby="analysis-older-refresh-title">
    <header><div><strong id="analysis-older-refresh-title">Önceki çalışma kanıtları</strong><p>Son başarılı zamanı kontrol edin; yalnız seçtikleriniz ayrı bir işte yeniden analiz edilir.</p></div><button type="button" className="text-button" disabled={analysisRunning} onClick={() => setSelectedIds(allSelected ? [] : sources.map((source) => source.id))}>{allSelected ? "Seçimi temizle" : "Tümünü seç"}</button></header>
    <ul>{sources.map((source) => <li key={source.id}><label><input type="checkbox" checked={selectedIds.includes(source.id)} disabled={analysisRunning} onChange={(event) => setSelectedIds((current) => event.target.checked ? [...current, source.id] : current.filter((id) => id !== source.id))} /><span><strong>{source.name}</strong><small>Son başarılı kanıt: {evidenceAt[source.id] ? <time dateTime={evidenceAt[source.id]}>{projectAnalysisRunDate(evidenceAt[source.id])}</time> : projectAnalysisRunDate()}</small></span></label></li>)}</ul>
    <button type="button" className="secondary-action" disabled={analysisRunning || !selected.length} onClick={() => onRefresh(selected.map((source) => source.id))}><RefreshCw size={15} aria-hidden="true" /> {analysisRunning ? "Eski kanıtlar yenileniyor…" : selected.length ? `${selected.length} eski kanıtı yenile` : "Yenilemek için kaynak seçin"}</button>
  </section>;
}

function AnalysisCoverageSummary({ history, sources, sourceInventoryStatus, analysisCandidateIds, analysisRunning, onAnalyzeMissing, onRefreshOlder }: { history: ProjectAllSourceAnalysisHistoryItem[]; sources: ProjectSourceInventoryItem[]; sourceInventoryStatus: DataSectionStatus; analysisCandidateIds: string[]; analysisRunning: boolean; onAnalyzeMissing: (ids: string[]) => void; onRefreshOlder: (ids: string[]) => void }) {
  if (["idle", "loading"].includes(sourceInventoryStatus)) return <div className="analysis-coverage-state">Güncel proje kapsamı karşılaştırılıyor…</div>;
  if (sourceInventoryStatus === "error") return <div className="analysis-coverage-state is-error"><CircleAlert size={16} aria-hidden="true" /> Güncel kaynaklar yüklenemediği için kapsam özeti hazırlanamadı.</div>;
  const coverage = projectAnalysisCoverage(sources, history);
  if (!coverage.available) return <div className="analysis-coverage-state is-error"><CircleAlert size={16} aria-hidden="true" /> Son çalışmanın sonucu okunamadığı için güncel kapsam güvenle karşılaştırılamadı.</div>;
  const eligibleCount = coverage.eligibleSources.length;
  const currentCount = coverage.latestSources.length;
  const visibleHistoryCount = currentCount + coverage.olderSources.length;
  const candidateIds = new Set(analysisCandidateIds);
  const actionableSources = coverage.unseenSources.filter((source) => candidateIds.has(source.id));
  const actionableIds = actionableSources.map((source) => source.id);
  const summary = !eligibleCount
    ? "Güncel projede analize uygun kaynak bulunmuyor."
    : !history.length
      ? `${eligibleCount} uygun kaynak ilk analiz çalışmasını bekliyor.`
      : `${visibleHistoryCount}/${eligibleCount} uygun kaynağın son 8 çalışmada en az bir kanıt paketi var.`;
  return <section className="analysis-coverage" aria-labelledby="analysis-coverage-title">
    <header><div><strong id="analysis-coverage-title">Güncel kapsam durumu</strong><p>{summary}</p></div><div className="analysis-coverage-actions">{actionableIds.length > 0 && <button type="button" className="secondary-action" disabled={analysisRunning} onClick={() => onAnalyzeMissing(actionableIds)}><ArrowRight size={15} aria-hidden="true" /> {analysisRunning ? "Eksik kaynaklar analiz ediliyor…" : `${actionableIds.length} eksik kaynağı analiz et`}</button>}</div></header>
    {eligibleCount > 0 && <div className="analysis-coverage-meters" aria-label="Kanıt kapsamı oranları">
      <div className="analysis-coverage-meter is-history"><header><span>Toplam kanıt kapsaması</span><strong>{Math.round(visibleHistoryCount / eligibleCount * 100)}%</strong></header><progress aria-label="Son sekiz çalışmada kanıtı bulunan kaynak oranı" value={visibleHistoryCount} max={eligibleCount}>{visibleHistoryCount}/{eligibleCount}</progress><small>{visibleHistoryCount}/{eligibleCount} kaynak · görünür analiz geçmişi</small></div>
      <div className="analysis-coverage-meter is-latest"><header><span>Son çalışma tazeliği</span><strong>{Math.round(currentCount / eligibleCount * 100)}%</strong></header><progress aria-label="Son çalışmada kanıtı bulunan kaynak oranı" value={currentCount} max={eligibleCount}>{currentCount}/{eligibleCount}</progress><small>{currentCount}/{eligibleCount} kaynak · en yeni çalışma</small></div>
    </div>}
    <dl>
      <div className="is-current"><dt><span aria-hidden="true" />Son çalışmada</dt><dd><strong>{coverage.latestSources.length}</strong><small>{analysisCoverageNames(coverage.latestSources)}</small></dd></div>
      <div className="is-older"><dt><span aria-hidden="true" />Yalnız önceki çalışmalarda</dt><dd><strong>{coverage.olderSources.length}</strong><small>{analysisCoverageNames(coverage.olderSources)}</small></dd></div>
      <div className="is-unseen"><dt><span aria-hidden="true" />Son 8 çalışmada yok</dt><dd><strong>{coverage.unseenSources.length}</strong><small>{analysisCoverageNames(coverage.unseenSources)}</small></dd></div>
    </dl>
    {coverage.olderSources.length > 0 && <OlderEvidenceRefresh sources={coverage.olderSources} evidenceAt={coverage.olderEvidenceAt} analysisRunning={analysisRunning} onRefresh={onRefreshOlder} />}
    {coverage.unseenSources.length > 0 && actionableSources.length === 0 && <p className="analysis-coverage-note">Bu kaynakların kayıtlı analizleri bulunduğu için son sekiz çalışma dışında kalsalar da otomatik olarak yeniden çalıştırılmıyor.</p>}
    {coverage.unavailableSources.length > 0 && <p className="analysis-coverage-note">{coverage.unavailableSources.length} kaynak şu anda analize uygun olmadığı için kapsam oranına dahil edilmedi.</p>}
  </section>;
}

function AnalysisHistoryPanel({ items, status, sourceInventoryStatus, sources, analysisCandidateIds, analysisRunning, activeJobId, onAnalyzeMissing, onRefreshOlder, onOpen, onRetry }: { items: ProjectAllSourceAnalysisHistoryItem[]; status: DataSectionStatus; sourceInventoryStatus: DataSectionStatus; sources: ProjectSourceInventoryItem[]; analysisCandidateIds: string[]; analysisRunning: boolean; activeJobId?: string; onAnalyzeMissing: (ids: string[]) => void; onRefreshOlder: (ids: string[]) => void; onOpen: (item: ProjectAllSourceAnalysisHistoryItem) => void; onRetry: () => void }) {
  const [historyView, setHistoryView] = useState<"all" | "changes">("all");
  const changedItems = projectAnalysisHistoryChanges(items);
  const visibleItems = historyView === "changes" ? changedItems : items;
  return <section className="analysis-history" aria-labelledby="analysis-history-title" aria-live="polite">
    <header>
      <div className="analysis-history-heading"><History size={20} aria-hidden="true" /><div><h2 id="analysis-history-title">Analiz geçmişi</h2><p>Her çalışma kendi zamanı, kaynak kapsamı ve kanıt sonucu ile ayrı tutulur.</p></div></div>
      {items.length > 0 && <Status tone="neutral">Son {items.length} çalışma</Status>}
    </header>
    <AnalysisCoverageSummary history={items} sources={sources} sourceInventoryStatus={sourceInventoryStatus} analysisCandidateIds={analysisCandidateIds} analysisRunning={analysisRunning} onAnalyzeMissing={onAnalyzeMissing} onRefreshOlder={onRefreshOlder} />
    {items.length > 0 && <div className="analysis-history-filter"><span><Filter size={15} aria-hidden="true" /> Geçmiş görünümü</span><div role="group" aria-label="Analiz geçmişi görünümü"><button type="button" aria-pressed={historyView === "all"} onClick={() => setHistoryView("all")}>Tüm çalışmalar <span>{items.length}</span></button><button type="button" aria-pressed={historyView === "changes"} onClick={() => setHistoryView("changes")}>Değişiklik olanlar <span>{changedItems.length}</span></button></div></div>}
    {status === "loading" && !items.length && <p className="analysis-history-state">Tamamlanan çalışmalar yükleniyor…</p>}
    {status === "error" && !items.length && <div className="analysis-history-state is-error"><p role="alert">Analiz geçmişi yüklenemedi. Mevcut sonuç etkilenmedi.</p><button type="button" className="secondary-action" onClick={onRetry}><RefreshCw size={15} aria-hidden="true" /> Tekrar dene</button></div>}
    {status === "loaded" && !items.length && <p className="analysis-history-state">Bu proje için tamamlanmış analiz çalışması bulunmuyor.</p>}
    {visibleItems.length > 0 && <ol>{visibleItems.map((item) => {
      const itemIndex = items.findIndex((candidate) => candidate.jobId === item.jobId);
      const difference = projectAnalysisHistoryDifference(item.datasetIds ?? [], items[itemIndex + 1]?.datasetIds);
      const evidenceSummary = projectAnalysisEvidenceSummary(item.result, item.jobId, items);
      const completedCount = item.result?.items.length ?? 0;
      const excludedCount = item.result?.excluded.length ?? 0;
      const active = item.jobId === activeJobId;
      return <li key={item.jobId} className={active ? "is-active" : undefined}>
        <span className="analysis-history-marker" aria-hidden="true" />
        <div className="analysis-history-copy"><div><strong>{item.createdAt ? <time dateTime={item.createdAt}>{projectAnalysisRunDate(item.createdAt)}</time> : projectAnalysisRunDate()}</strong>{active && <span className="analysis-history-active">Açık</span>}</div><p>{completedCount} tamamlanan kaynak{excludedCount ? ` · ${excludedCount} hariç kaynak` : ""}</p>{item.result && <div className="analysis-history-evidence-summary" aria-label={`${projectAnalysisRunDate(item.createdAt)} kanıt karşılaştırması`}>{evidenceSummary.newInsightCount > 0 && <span className="is-new">{evidenceSummary.newInsightCount} yeni içgörü</span>}{evidenceSummary.revalidatedCount > 0 && <span className="is-revalidated">{evidenceSummary.revalidatedCount} yeniden doğrulandı</span>}{evidenceSummary.firstEvidenceCount > 0 && <span className="is-first">{evidenceSummary.firstEvidenceCount} ilk kanıt</span>}{evidenceSummary.notComparableCount > 0 && <span className="is-limited">{evidenceSummary.notComparableCount} karşılaştırılamadı</span>}</div>}<small>{difference.copy}</small><code>{item.jobId}</code></div>
        <button type="button" className="text-button" disabled={active || !item.result} onClick={() => onOpen(item)}>{!item.result ? "Sonuç kullanılamıyor" : active ? "Görüntüleniyor" : "Çalışmayı aç"}</button>
      </li>;
    })}</ol>}
    {items.length > 0 && historyView === "changes" && !visibleItems.length && <p className="analysis-history-filter-empty">Görünür geçmişte yeni içgörü veya sınırlı karşılaştırma içeren çalışma yok.</p>}
    {status === "refreshing" && <p className="analysis-history-refresh">Geçmiş yenileniyor…</p>}
  </section>;
}

function AllSourceAnalysisPanel({ result, state, message, jobId, createdAt, restored, sourceInventoryStatus, changedScopeAnalysisIds, onAnalyzeChangedScope, onOpenPreviousEvidence, comparisonReturn, comparisonOrigin, comparisonDepth, onReturnComparison, onReturnComparisonOrigin, progress, scopeIds, sources, history, historyStatus }: { result?: ProjectAllSourceAnalysis; state: "running" | "completed" | "error"; message: string; jobId?: string; createdAt?: string; restored: boolean; sourceInventoryStatus: DataSectionStatus; changedScopeAnalysisIds: string[]; onAnalyzeChangedScope: (ids: string[]) => void; onOpenPreviousEvidence: (jobId: string, datasetId: string, sourceName: string, focusSource?: boolean) => void; comparisonReturn?: AnalysisComparisonReturn; comparisonOrigin?: AnalysisComparisonReturn; comparisonDepth: number; onReturnComparison: () => void; onReturnComparisonOrigin: () => void; progress: ProjectAnalysisProgress; scopeIds: string[]; sources: ProjectSourceInventoryItem[]; history: ProjectAllSourceAnalysisHistoryItem[]; historyStatus: DataSectionStatus }) {
  const [evidenceAttentionPositions, setEvidenceAttentionPositions] = useState<Record<string, number>>({});
  const rows = allSourceAnalysisRows(result);
  const scopeRows = allSourceAnalysisScopeRows(scopeIds, sources, result, state);
  const evidenceComparisons = history.length || ["loaded", "refreshing"].includes(historyStatus) ? projectAnalysisEvidenceComparisons(result, jobId, history) : [];
  const evidenceFocus = history.length || ["loaded", "refreshing"].includes(historyStatus) ? projectAnalysisEvidenceFocus(result, jobId, history) : [];
  const newInsightCount = evidenceFocus.filter((item) => item.state === "new_insight").length;
  const limitedComparisonCount = evidenceFocus.filter((item) => item.state === "not_comparable").length;
  const evidenceFocusCopy = [`${newInsightCount} yeni içgörü`, `${limitedComparisonCount} sınırlı karşılaştırma`].filter((item) => !item.startsWith("0 ")).join(" · ");
  const scopeChange = restored && ["loaded", "refreshing"].includes(sourceInventoryStatus) ? projectAnalysisScopeChange(scopeIds, sources, result) : undefined;
  const scopeChangeCopy = scopeChange?.copy ?? (sourceInventoryStatus === "error" ? "Güncel kaynak kapsamı yüklenemedi; bu geçmiş çalışmanın kapsamı değişmeden gösteriliyor." : "Güncel kaynak kapsamı karşılaştırılıyor.");
  return <section id="all-source-analysis-result" className="understanding-panel all-source-analysis" aria-live="polite" tabIndex={-1}>
    <header>
      <div><h2>{state === "running" ? "Proje kaynakları analiz ediliyor" : restored ? "Son tamamlanan kaynak analizi" : state === "completed" ? "Kaynak analizi tamamlandı" : "Kaynak analizi tamamlanamadı"}</h2><p>{message || "Her kaynak kendi kanıt paketiyle ayrı incelenir; dosyalar otomatik olarak birleştirilmez."}</p></div>
      <Status tone={state === "completed" ? "success" : state === "error" ? "warning" : "neutral"}>{restored ? "Son çalışma" : state === "completed" ? "Tamamlandı" : state === "error" ? "Tekrar deneyin" : "Devam ediyor"}</Status>
    </header>
    {comparisonReturn && <nav className="analysis-comparison-return" aria-label="Kanıt karşılaştırması gezinmesi"><button type="button" className="analysis-comparison-step" onClick={onReturnComparison} aria-label={`${comparisonReturn.sourceName} karşılaştırmasına dön: ${projectAnalysisRunDate(comparisonReturn.createdAt)}${comparisonDepth > 1 ? `, zincirde ${comparisonDepth} adım var` : ""}`}><ArrowLeft size={15} aria-hidden="true" /><span><strong>Karşılaştırmaya dön</strong><small>{comparisonReturn.sourceName} · {projectAnalysisRunDate(comparisonReturn.createdAt)}{comparisonDepth > 1 && <> · {comparisonDepth} dönüş adımı</>}</small></span></button>{comparisonOrigin && <button type="button" className="analysis-comparison-origin" onClick={onReturnComparisonOrigin} aria-label={`${comparisonOrigin.sourceName} başlangıç karşılaştırmasına dön: ${projectAnalysisRunDate(comparisonOrigin.createdAt)}`}><History size={15} aria-hidden="true" /><span><strong>Başlangıca dön</strong><small>{comparisonOrigin.sourceName} · {projectAnalysisRunDate(comparisonOrigin.createdAt)}</small></span></button>}</nav>}
    {restored && <div className={scopeChange?.changed ? "analysis-run-context has-changes" : "analysis-run-context"}><div className="analysis-run-meta"><Clock3 size={18} aria-hidden="true" /><span><strong>Son tamamlanan çalışma</strong><small>Çalışma başlatıldı: {createdAt ? <time dateTime={createdAt}>{projectAnalysisRunDate(createdAt)}</time> : projectAnalysisRunDate()}</small></span></div><div className="analysis-run-scope-action"><p>{scopeChangeCopy}</p>{changedScopeAnalysisIds.length > 0 && <button type="button" className="secondary-action" onClick={() => onAnalyzeChangedScope(changedScopeAnalysisIds)}><RefreshCw size={15} aria-hidden="true" /> {changedScopeAnalysisIds.length} değişen kaynağı analiz et</button>}</div></div>}
    {jobId && <p className="analysis-job-ref">Proje iş kaydı: <code>{jobId}</code></p>}
    {state === "running" && progress.parent && <div className="project-analysis-progress" aria-label="Proje analizi ilerlemesi">
      <div>
        <strong>{projectAnalysisStepLabel(progress.parent.currentStep)}</strong>
        <span>{progress.children.length ? `${progress.completedChildCount}/${progress.children.length} kaynak tamamlandı${progress.failedChildCount ? `, ${progress.failedChildCount} kaynak hata verdi` : ""}.` : "Kaynak işleri hazırlanıyor."}</span>
      </div>
      {progress.children.length > 0 && <ol>
        {progress.children.slice(0, 4).map((job) => <li key={job.id} className={job.state === "COMPLETED" ? "is-completed" : job.state === "FAILED" ? "is-failed" : "is-active"}>
          <span aria-hidden="true" />
          <div><strong>{projectAnalysisStepLabel(job.currentStep)}</strong><small>{job.state === "COMPLETED" ? "Tamamlandı" : job.state === "FAILED" ? "Hata verdi" : "Sıradaki küçük iş çalışıyor"}</small></div>
        </li>)}
      </ol>}
    </div>}
    {scopeRows.length > 0 && <section className="analysis-result-scope" aria-labelledby="analysis-result-scope-title"><header><div><ShieldCheck size={19} aria-hidden="true" /><span><strong id="analysis-result-scope-title">Bu çalışmanın kaynakları</strong><small>{scopeRows.length} seçili kaynak, birbiriyle karıştırılmadan ayrı kanıt paketleriyle izleniyor.</small></span></div></header><ul>{scopeRows.slice(0, 6).map((row) => { const source = sources.find((item) => item.id === row.id); return <li key={row.id} className={`is-${row.state}`}>{source ? sourceIcon(source, 16) : <FileSpreadsheet size={16} aria-hidden="true" />}<span><strong>{row.name}</strong><small>{row.status}</small></span></li>; })}</ul>{scopeRows.length > 6 && <p>{scopeRows.length - 6} kaynak daha aşağıdaki sonuç listesinde yer alıyor.</p>}</section>}
    {evidenceFocus.length > 0 && <section className="analysis-change-focus" aria-labelledby="analysis-change-focus-title">{newInsightCount > 0 ? <PencilLine size={18} aria-hidden="true" /> : <CircleAlert size={18} aria-hidden="true" />}<div><strong id="analysis-change-focus-title">Değişiklik odağı</strong><p>{evidenceFocusCopy}. Ayrıntılar kaynak satırlarında gösteriliyor.</p><ul>{evidenceFocus.map((item) => <li key={item.datasetId} className={`is-${item.state}`}><button type="button" aria-label={`${item.name} sonucuna git: ${item.label}`} onClick={() => focusAnalysisResult(item.datasetId)}><strong>{item.name}</strong><span>{item.label}</span><ArrowDown size={13} aria-hidden="true" /></button></li>)}</ul></div></section>}
    {rows.length ? <ol className="all-source-steps" aria-label="Kaynak bazında analiz sonucu">{rows.map((row) => {
      const comparison = evidenceComparisons.find((item) => item.datasetId === row.id);
      const evidenceTimeline = comparison ? projectAnalysisEvidenceTimeline(row.id, jobId, result, history, createdAt) : [];
      const evidencePosition = evidenceTimeline.length ? { position: evidenceTimeline.findIndex((item) => item.isCurrent) + 1, total: evidenceTimeline.length } : undefined;
      const evidenceAttentionEntries = evidenceTimeline.filter((item) => isProjectAnalysisEvidenceAttention(item.state));
      const evidenceAttentionCount = evidenceAttentionEntries.length;
      const evidenceAttentionPosition = Math.min(Math.max(evidenceAttentionPositions[row.id] ?? 0, 0), Math.max(evidenceAttentionCount - 1, 0));
      const evidenceAttentionState = evidenceAttentionEntries[evidenceAttentionPosition]?.state;
      const evidenceAttentionLabel = evidenceAttentionEntries[evidenceAttentionPosition]?.label;
      const previousAttentionDescription = projectAnalysisEvidenceAttentionTargetDescription(evidenceAttentionEntries, evidenceAttentionPosition, "previous");
      const nextAttentionDescription = projectAnalysisEvidenceAttentionTargetDescription(evidenceAttentionEntries, evidenceAttentionPosition, "next");
      const evidenceNeighbors = projectAnalysisEvidenceNeighbors(evidenceTimeline);
      return <li id={`analysis-result-${encodeURIComponent(row.id)}`} data-analysis-source-id={row.id} tabIndex={-1} key={row.id} className={row.state === "review" ? "needs-review" : "is-completed"}>
        {row.state === "review" ? <CircleAlert size={18} aria-hidden="true" /> : <CheckCircle2 size={18} aria-hidden="true" />}
        <div><strong>{row.name}</strong><span>{row.summary}</span><p>{row.detail}</p>{comparison && <div className={`analysis-evidence-comparison is-${comparison.state}`}>
          {comparison.state === "new_insight" ? <PencilLine size={16} aria-hidden="true" /> : comparison.state === "not_comparable" ? <CircleAlert size={16} aria-hidden="true" /> : comparison.state === "first_evidence" ? <ShieldCheck size={16} aria-hidden="true" /> : <CheckCircle2 size={16} aria-hidden="true" />}
          <div className="analysis-evidence-copy"><strong>{comparison.label}</strong>{evidencePosition && (evidencePosition.total > 1 ? <details className="analysis-evidence-history" onKeyDown={(event) => { if (event.key === "Escape" && closeProjectAnalysisEvidenceHistory(event.currentTarget)) { event.preventDefault(); event.stopPropagation(); } }} onToggle={(event) => { if (event.currentTarget.open && evidenceAttentionCount > 0) focusProjectAnalysisEvidenceAttention(event.currentTarget, "first"); }}><summary aria-label={`${row.name} kanıt kronolojisi: ${evidencePosition.position}/${evidencePosition.total} paket${evidenceAttentionCount > 0 ? `, ${evidenceAttentionCount} dikkat gerektiren paket; açıldığında ilk dikkat paketine odaklanır` : ""}, aç veya kapat`}><span className="analysis-evidence-position">Görünür geçmiş: <b>{evidencePosition.position}/{evidencePosition.total}</b> kanıt paketi{evidenceAttentionCount > 0 && <> · <span className="analysis-evidence-attention"><b>{evidenceAttentionCount}</b> dikkat gerektiren</span></>} · en yeniden eskiye</span><ChevronDown size={14} aria-hidden="true" /></summary><ol className="analysis-evidence-history-list" aria-label={`${row.name} başarılı kanıt çalışmaları`}>{evidenceTimeline.map((entry, index) => {
            const evidenceDate = projectAnalysisRunDate(entry.createdAt);
            const evidenceNeedsAttention = isProjectAnalysisEvidenceAttention(entry.state);
            const attentionIndex = evidenceNeedsAttention ? evidenceTimeline.slice(0, index).filter((item) => isProjectAnalysisEvidenceAttention(item.state)).length : -1;
            const attentionPositionLabel = projectAnalysisEvidenceAttentionPositionLabel(attentionIndex, evidenceAttentionCount);
            const rememberAttentionIndex = evidenceNeedsAttention ? (event: React.FocusEvent<HTMLElement>) => { const details = event.currentTarget.closest("details"); if (details) details.dataset.attentionIndex = String(attentionIndex); setEvidenceAttentionPositions((current) => current[row.id] === attentionIndex ? current : { ...current, [row.id]: attentionIndex }); } : undefined;
            return <li key={entry.jobId} className={[entry.isCurrent && "is-current", evidenceNeedsAttention && "is-attention"].filter(Boolean).join(" ") || undefined} aria-current={entry.isCurrent ? "true" : undefined}><b aria-hidden="true">{index + 1}</b>{entry.isCurrent ? <div className="analysis-evidence-history-current" tabIndex={evidenceNeedsAttention ? -1 : undefined} data-evidence-attention-target={evidenceNeedsAttention ? "true" : undefined} onFocus={rememberAttentionIndex} aria-label={evidenceNeedsAttention ? `${row.name} açık kanıt paketi: ${evidenceDate}, ${entry.label}${attentionPositionLabel}` : undefined}><div className="analysis-evidence-history-meta"><time dateTime={entry.createdAt}>{evidenceDate}</time><small className={`is-${entry.state}`}>{entry.label}</small></div><em>Şu an açık</em></div> : <button type="button" data-evidence-attention-target={evidenceNeedsAttention ? "true" : undefined} onFocus={rememberAttentionIndex} aria-label={`${row.name} kanıt çalışmasını aç: ${evidenceDate}, ${entry.label}${attentionPositionLabel}`} onClick={() => onOpenPreviousEvidence(entry.jobId, row.id, row.name, true)}><div className="analysis-evidence-history-meta"><time dateTime={entry.createdAt}>{evidenceDate}</time><small className={`is-${entry.state}`}>{entry.label}</small></div><ArrowRight size={13} aria-hidden="true" /></button>}</li>;
          })}</ol>{evidenceAttentionCount > 1 && <nav className="analysis-evidence-attention-nav" aria-label={`${row.name} dikkat paketleri arasında odak gezinmesi`} onKeyDown={(event) => { if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) { event.preventDefault(); focusProjectAnalysisEvidenceAttentionByKey(event.currentTarget.closest("details"), event.key); } }}><span className={evidenceAttentionState ? `is-${evidenceAttentionState}` : undefined} aria-live="polite" aria-atomic="true">{projectAnalysisEvidenceAttentionStatus(evidenceAttentionPosition, evidenceAttentionCount, evidenceAttentionLabel)}</span><div><button type="button" aria-keyshortcuts="ArrowLeft Home" title={projectAnalysisEvidenceAttentionTargetTitle("previous", previousAttentionDescription)} aria-label={`${row.name} için önceki dikkat paketine odaklan: ${previousAttentionDescription}`} onClick={(event) => focusProjectAnalysisEvidenceAttention(event.currentTarget.closest("details"), "previous")}><ArrowLeft size={14} aria-hidden="true" /></button><button type="button" aria-keyshortcuts="ArrowRight End" title={projectAnalysisEvidenceAttentionTargetTitle("next", nextAttentionDescription)} aria-label={`${row.name} için sonraki dikkat paketine odaklan: ${nextAttentionDescription}`} onClick={(event) => focusProjectAnalysisEvidenceAttention(event.currentTarget.closest("details"), "next")}><ArrowRight size={14} aria-hidden="true" /></button></div></nav>}<nav className="analysis-evidence-neighbors" aria-label={`${row.name} komşu kanıt paketleri`}>{evidenceNeighbors.newer && <button type="button" className="is-newer" aria-label={`${row.name} için daha yeni kanıtı aç: ${projectAnalysisRunDate(evidenceNeighbors.newer.createdAt)}, ${evidenceNeighbors.newer.label}`} onClick={() => onOpenPreviousEvidence(evidenceNeighbors.newer!.jobId, row.id, row.name, true)}><ArrowLeft size={13} aria-hidden="true" /><span><strong>Daha yeni kanıt</strong><small><time dateTime={evidenceNeighbors.newer.createdAt}>{projectAnalysisRunDate(evidenceNeighbors.newer.createdAt)}</time><span className={`analysis-evidence-neighbor-state is-${evidenceNeighbors.newer.state}`}>{evidenceNeighbors.newer.label}</span></small></span></button>}{evidenceNeighbors.older && <button type="button" className="is-older" aria-label={`${row.name} için daha eski kanıtı aç: ${projectAnalysisRunDate(evidenceNeighbors.older.createdAt)}, ${evidenceNeighbors.older.label}`} onClick={() => onOpenPreviousEvidence(evidenceNeighbors.older!.jobId, row.id, row.name, true)}><span><strong>Daha eski kanıt</strong><small><time dateTime={evidenceNeighbors.older.createdAt}>{projectAnalysisRunDate(evidenceNeighbors.older.createdAt)}</time><span className={`analysis-evidence-neighbor-state is-${evidenceNeighbors.older.state}`}>{evidenceNeighbors.older.label}</span></small></span><ArrowRight size={13} aria-hidden="true" /></button>}</nav></details> : <small className="analysis-evidence-position">Görünür geçmiş: <b>{evidencePosition.position}/{evidencePosition.total}</b> kanıt paketi · en yeniden eskiye</small>)}<small>{comparison.detail}{comparison.previousCreatedAt && <> Önceki kanıt: {comparison.previousJobId ? <button type="button" className="analysis-previous-evidence" aria-label={`${row.name} için önceki kanıt çalışmasını aç: ${projectAnalysisRunDate(comparison.previousCreatedAt)}`} onClick={() => onOpenPreviousEvidence(comparison.previousJobId!, row.id, row.name)}><time dateTime={comparison.previousCreatedAt}>{projectAnalysisRunDate(comparison.previousCreatedAt)}</time><ArrowRight size={13} aria-hidden="true" /></button> : <time dateTime={comparison.previousCreatedAt}>{projectAnalysisRunDate(comparison.previousCreatedAt)}</time>}.</>}</small></div>
        </div>}<div className="analysis-evidence-path" aria-label={`${row.name} kanıt zinciri`}>{row.evidenceSteps.map((step, index) => <span key={`${row.id}-${step}`}>{index > 0 && <ArrowRight size={13} aria-hidden="true" />}<b>{step}</b></span>)}</div>{row.jobId && <small>İş kaydı: <code>{row.jobId}</code></small>}</div>
      </li>;
    })}</ol> : null}
  </section>;
}

function AnalysisStatusPanel({ state, message, planMessage, jobId, result, onRetry }: { state: "running" | "completed" | "error"; message: string; planMessage: string; jobId?: string; result?: ProjectAnalysisResult; onRetry: () => void }) {
  const rows = analysisStepRows(result);
  return <section className="quality-panel analysis-status" aria-live="polite" aria-label="Analiz durumu">
    <div>
      <header>
        <div>
          <h2>{state === "completed" ? "Analiz tamamlandı" : state === "running" ? "Veri analiz ediliyor" : "Analiz tamamlanamadı"}</h2>
          {planMessage && <p className="analysis-plan-copy">{planMessage}</p>}
        </div>
        <Status tone={state === "completed" ? "success" : state === "error" ? "warning" : "neutral"}>{state === "completed" ? "Tamamlandı" : state === "error" ? "Kontrol gerekli" : "Çalışıyor"}</Status>
      </header>
      <p role={state === "error" ? "alert" : undefined}>{message || "Seçilen analiz kapsamı için doğrulanabilir adımlar hazırlanıyor."}</p>
      {jobId && <p className="analysis-job-ref">İş kaydı: <code>{jobId}</code></p>}
      {state === "completed" && <ol className="analysis-step-results" aria-label="Tamamlanan analiz adımları">{rows.length ? rows.map((row) => <li key={row.id} className={row.state === "skipped" ? "is-skipped" : "is-completed"}>{row.state === "skipped" ? <CircleAlert size={18} aria-hidden="true" /> : <CheckCircle2 size={18} aria-hidden="true" />}<div><strong>{row.title}</strong><span>{row.state === "skipped" ? "Atlandı" : "Tamamlandı"}</span><p>{row.detail}</p></div></li>) : <li className="is-skipped"><CircleAlert size={18} aria-hidden="true" /><div><strong>Çalıştırılabilir kontrol bulunmadı</strong><span>Atlandı</span><p>Bu veri için güvenle uygulanabilecek analiz aracı seçilemedi.</p></div></li>}</ol>}
      {state === "error" && <button className="secondary-action" type="button" onClick={onRetry}>Tekrar dene</button>}
    </div>
  </section>;
}

function AgenticInsightDraftPanel({ draft, questions, state, message, onPublish }: { draft: AgenticInsightDraft; questions: string[]; state: "idle" | "publishing" | "published" | "error"; message: string; onPublish: () => void }) {
  const copy = agenticInsightDraftCopy(draft);
  const scope = draft.evidence.sourceScope;
  return <section className="agentic-insight-draft" aria-live="polite" aria-labelledby="agentic-insight-draft-title"><header><div><p className="draft-kicker">Analizden çıkan doğrulanmış taslak</p><h2 id="agentic-insight-draft-title">{copy.title}</h2><p>{draft.summary}</p></div><Status tone="success">Güven: {draft.confidence.label} · {draft.confidence.score}</Status></header>{scope && <><p className="insight-source-scope"><strong>Bu bulguda kullanılan kaynak:</strong> {scope.included.map((item) => item.name).join(", ") || "—"}.{scope.excluded.length > 0 && " Diğer proje kaynakları bu bulguya doğrudan bağlanmadı."}</p>{scope.relatedSources.length > 0 && <p className="insight-source-scope"><strong>Ortak bağlam bulundu:</strong> {scope.relatedSources.map((item) => `${item.name} (${item.context.map((context) => `${context.leftField} · %${context.coverage} örtüşme`).join(", ")})`).join("; ")}. Bu, iki kaynağın aynı dönem veya kırılımda incelenebileceğini gösterir; birinin diğerini etkilediğini göstermez.</p>}</>}<dl><div><dt>Ne gördük?</dt><dd>{draft.plainLanguage.whatWeSaw}</dd></div><div><dt>Neden önemli?</dt><dd>{draft.plainLanguage.whyItMatters}</dd></div><div><dt>Sonraki adım</dt><dd>{draft.plainLanguage.nextStep}</dd></div></dl>{questions.length > 0 && <section className="suggested-questions" aria-label="Önerilen takip soruları"><h3>Şunları da inceleyebilirsiniz</h3><p>Bu sorular yalnız bu analizin doğrulanmış odağına göre önerilir.</p><ul>{questions.map((question) => <li key={question}>{question}</li>)}</ul></section>}<p className="draft-limitation">Sınır: {copy.limitation}</p>{state !== "published" && <button className="ui-button" type="button" disabled={state === "publishing"} onClick={onPublish}>{state === "publishing" ? "Kaydediliyor…" : "İçgörü olarak kaydet"}</button>}{message && <p className={state === "error" ? "draft-message is-error" : "draft-message"} role={state === "error" ? "alert" : "status"}>{message}</p>}</section>;
}

function AgenticChartPlanPanel({ plan, request, requestState, message, onRequestChange, onRequest }: { plan: AgenticChartPlan; request: string; requestState: "idle" | "loading" | "error"; message: string; onRequestChange: (value: string) => void; onRequest: () => void }) {
  const maxValue = Math.max(...plan.data.map((point) => Math.abs(point.value)), 1);
  const minLineValue = Math.min(...plan.data.map((point) => point.value), 0);
  const lineRange = Math.max(maxValue - minLineValue, 1);
  const lineCoordinate = (point: { value: number }, index: number) => ({ x: 24 + index * (552 / Math.max(1, plan.data.length - 1)), y: 156 - ((point.value - minLineValue) / lineRange) * 124 });
  const linePoints = plan.data.map((point, index) => { const coordinate = lineCoordinate(point, index); return `${coordinate.x},${coordinate.y}`; }).join(" ");
  const table = <DataTable headers={plan.table.columns}>{plan.table.rows.map((row, index) => <tr key={index}>{plan.table.columns.map((column) => <td key={column}>{row[column]}</td>)}</tr>)}</DataTable>;
  const summary = <><p className="chart-reason"><strong>Neden bu görünüm?</strong> {plan.reason}</p><p className="chart-scope">Yalnız bu analizde kullanılan {plan.evidence.scopeRowCount} kayıt gösterilir.</p><section className="chart-request" aria-label="Görsel isteği"><h3>Başka nasıl görmek istersiniz?</h3><p>Örn. “Aylara göre gelirleri grafikle göster”. Yalnız seçili projenin analiz kapsamı kullanılır.</p><div><input aria-label="Görsel isteğiniz" value={request} onChange={(event) => onRequestChange(event.target.value)} placeholder="Örn. kırılımları karşılaştır" /><button className="secondary-action" type="button" disabled={requestState === "loading" || !request.trim()} onClick={onRequest}>{requestState === "loading" ? "Hazırlanıyor…" : "Görseli hazırla"}</button></div>{message && <p className={requestState === "error" ? "chart-request-message is-error" : "chart-request-message"} role={requestState === "error" ? "alert" : "status"}>{message}</p>}</section></>;
  return <section className="agentic-chart-plan" aria-labelledby="agentic-chart-title"><header><div><h2 id="agentic-chart-title">{plan.title}</h2><p>{plan.description}</p></div><Status tone={plan.chartType ? "success" : "neutral"}>{plan.chartType ? "Grafik hazır" : "Tablo görünümü"}</Status></header>{plan.chartType === "BAR" ? <><div className="chart-bars" role="img" aria-label={`${plan.title}: ${plan.data.map((point) => `${point.label} ${point.value}`).join(", ")}`}>{plan.data.map((point) => <div className="chart-bar-row" key={point.label}><span>{point.label}</span><div className="chart-bar-track"><i style={{ width: `${Math.max(3, Math.abs(point.value) / maxValue * 100)}%` }} /></div><strong>{point.value.toLocaleString("tr-TR")}</strong></div>)}</div><details><summary>Sayıları tablo olarak gör</summary>{table}</details>{summary}</> : plan.chartType === "LINE" ? <><div className="chart-line" role="img" aria-label={`${plan.title}: ${plan.data.map((point) => `${point.label} ${point.value}`).join(", ")}`}><svg viewBox="0 0 600 180" preserveAspectRatio="none" aria-hidden="true"><line x1="24" x2="576" y1="156" y2="156" /><polyline points={linePoints} />{plan.data.map((point, index) => { const coordinate = lineCoordinate(point, index); return <circle key={point.label} cx={coordinate.x} cy={coordinate.y} r="4" />; })}</svg><div className="chart-line-labels">{plan.data.map((point) => <span key={point.label}>{point.label}</span>)}</div></div><details><summary>Sayıları tablo olarak gör</summary>{table}</details>{summary}</> : <><div className="chart-table-only">{table}</div>{summary}</>}</section>;
}

function ForecastPanel({ forecast, draft, state, message, onPublish }: { forecast: ProjectForecast; draft?: AgenticInsightDraft; state: "idle" | "publishing" | "published" | "error"; message: string; onPublish: () => void }) {
  if (forecast.state !== "READY" || !forecast.forecast) return <section className="forecast-panel" aria-live="polite"><h2>Tahmin durumu</h2><p>{forecast.message}</p>{forecast.eligibility && <p className="forecast-detail">Okunabilen dönem: {forecast.eligibility.periodCount}. Tahmin sunmak yerine önce yeterli, düzenli geçmiş veri toplanmalı.</p>}{forecast.guidance && <div className="forecast-guidance"><strong>Ne yapabilirsiniz?</strong><ul>{forecast.guidance.nextSteps.map((step) => <li key={step}>{step}</li>)}</ul></div>}</section>;
  const nextPeriod = new Date(forecast.forecast.nextPeriod).toLocaleDateString("tr-TR");
  const candidateCopy = forecast.forecast.candidateMapes && Object.entries(forecast.forecast.candidateMapes).map(([name, mape]) => `${name}: %${mape.toLocaleString("tr-TR")}`).join(" · ");
  return <section className="forecast-panel" aria-live="polite"><header><div><h2>Sonraki dönem için basit tahmin</h2><p>{forecast.message}</p></div><Status tone="neutral">Tahmin · kesin sonuç değil</Status></header><dl><div><dt>Tahmini değer</dt><dd>{forecast.forecast.prediction.toLocaleString("tr-TR")}</dd></div><div><dt>Olası aralık</dt><dd>{forecast.forecast.lowerBound.toLocaleString("tr-TR")} – {forecast.forecast.upperBound.toLocaleString("tr-TR")}</dd></div><div><dt>Kontrol hatası</dt><dd>%{forecast.forecast.validationMape.toLocaleString("tr-TR")}</dd></div></dl><p className="forecast-detail"><strong>Nasıl hesaplandı?</strong> {forecast.forecast.method}. Geçmişteki {forecast.eligibility?.periodCount} döneme düzenli aralıklarla bakar{forecast.eligibility?.cadenceDays ? ` (yaklaşık ${forecast.eligibility.cadenceDays} günde bir)` : ""}; dış etkenleri veya neden-sonuç ilişkisini tahmin etmez. Sonraki tahmini dönem: {nextPeriod}.</p>{candidateCopy && <p className="forecast-detail"><strong>Neden bu yöntem?</strong> Geçmiş veride daha düşük hata verdiği için seçildi. Karşılaştırma: {candidateCopy}.</p>}{draft && <div className="forecast-publish"><p><strong>İçgörü ve rapor bağlantısı:</strong> Bu tahmini, diğer bulgulardan ayrı bir kanıt paketi olarak yalnız seçili projeye kaydedebilirsiniz.</p>{state !== "published" && <button className="secondary-action" type="button" disabled={state === "publishing"} onClick={onPublish}>{state === "publishing" ? "Kaydediliyor…" : "Tahmini içgörü olarak kaydet"}</button>}{message && <p className={state === "error" ? "draft-message is-error" : "draft-message"} role={state === "error" ? "alert" : "status"}>{message}</p>}</div>}</section>;
}

function DatasetPreviewPanel({ hasDataset, preview, status, structuredOutput, onRetry }: { hasDataset: boolean; preview?: ProjectDatasetPreview; status: PreviewStatus; structuredOutput?: SourceCleanOutputPreview; onRetry: () => void }) {
  const busy = status === "loading" || status === "refreshing";
  if (!hasDataset) return <section className="quality-panel"><div><h2>Görüntülenecek veri seti yok</h2><p>Bu proje için veri eklediğinizde kaynak ve temiz sürüm burada görünür.</p></div></section>;
  if (status === "loading" && !preview) return <section className="quality-panel" aria-live="polite"><div><h2>Veri önizlemesi yükleniyor</h2><p>Seçili veri setinin görüntülenebilir satırları hazırlanıyor.</p></div></section>;
  if (status === "error" && !preview) return <section className="quality-panel"><div><h2>Önizleme yüklenemedi</h2><p role="alert">Bu veri sürümünün satırları alınamadı. Veri seti kaydı korunuyor.</p><button type="button" className="secondary-action" onClick={onRetry}>Tekrar dene</button></div></section>;
  if (!preview) return <section className="quality-panel" aria-live="polite"><div><h2>Veri önizlemesi hazırlanıyor</h2><p>Seçili veri setinin görüntülenebilir satırları kontrol ediliyor.</p></div></section>;
  const controls = <div className={status === "error" ? "dataset-preview-controls has-error" : "dataset-preview-controls"} role={status === "error" ? "status" : undefined}>
    {status === "error" && <span><CircleAlert size={18} aria-hidden="true" /><span><strong>Önizleme yenilenemedi</strong><small>Son başarılı satırlar gösterilmeye devam ediyor.</small></span></span>}
    <button type="button" className="text-button" aria-label="Veri önizlemesini yenile" disabled={busy} onClick={onRetry}><RefreshCw size={16} aria-hidden="true" /> {busy ? "Yenileniyor…" : status === "error" ? "Tekrar dene" : "Önizlemeyi yenile"}</button>
  </div>;
  if (preview.rowCount === 0 || preview.rows.length === 0) return <section className="quality-panel"><div><h2>Görüntülenecek satır yok</h2><p>Önizleme başarıyla yüklendi; seçili veri setinde henüz görüntülenebilir kayıt bulunmuyor.</p>{controls}</div></section>;
  return <div className="dataset-preview-shell">{controls}<SourcePreview preview={preview} structuredOutput={structuredOutput} /></div>;
}

function SourcePreview({ preview, structuredOutput }: { preview: ProjectDatasetPreview; structuredOutput?: SourceCleanOutputPreview }) {
  const isDocument = preview.columns.join(",") === "page,text";
  const isImage = preview.columns.join(",") === "image,text,confidence";
  if (!isDocument && !isImage) return <DataTable headers={preview.columns}>{preview.rows.map((row, index) => <tr key={index}>{preview.columns.map((column) => <td key={column}>{row[column]}</td>)}</tr>)}</DataTable>;
  const Icon = isDocument ? FileText : Image;
  if (isImage && structuredOutput) return <section className="source-extraction-preview" aria-label="Görselden çıkarılan yapılandırılmış veri">
    <header><Image size={20} aria-hidden="true" /><div><h2>İşlenebilir yorum kayıtları</h2><p>{structuredOutput.rowCount} yorum, analiz ve dışa aktarma için ayrı alanlara dönüştürüldü. Puan, OCR tarafından güvenilir okunmadığında boş bırakılır; sistem değer uydurmaz.</p></div></header>
    <div className="source-output-preview-result" aria-live="polite"><p><strong>{structuredOutput.rowCount} kayıt</strong> · {structuredOutput.history.outputKindLabel}</p><DataTable headers={structuredOutput.columns}>{structuredOutput.rows.map((row, index) => <tr key={index}>{structuredOutput.columns.map((column) => <td key={column}>{row[column]}</td>)}</tr>)}</DataTable></div>
    <details><summary>Ham OCR metnini incele</summary><div className="source-extraction-list">{preview.rows.map((row, index) => <article key={index}><strong>Görsel {row.image}</strong><p>{row.text || "Metin bulunamadı."}</p><span>OCR güveni: %{row.confidence ?? "0"}</span></article>)}</div></details>
  </section>;
  return <section className="source-extraction-preview" aria-label={isDocument ? "Belge metin önizlemesi" : "Görsel metin önizlemesi"}>
    <header><Icon size={20} aria-hidden="true" /><div><h2>{isDocument ? "Belgeden çıkarılan metin" : "Görselden çıkarılan metin"}</h2><p>{sourcePreviewDescription(preview)}</p></div></header>
    <div className="source-extraction-list">{preview.rows.map((row, index) => <article key={index}><strong>{isDocument ? `${row.page}. sayfa` : `Görsel ${row.image}`}</strong><p>{row.text || "Metin bulunamadı."}</p>{isImage && <span>OCR güveni: %{row.confidence ?? "0"}</span>}</article>)}</div>
  </section>;
}

function CleaningSummaryControls({ status, onRetry }: { status: CleaningSummaryStatus; onRetry: () => void }) {
  const busy = status === "loading" || status === "refreshing";
  return <div className={status === "error" ? "cleaning-summary-controls has-error" : "cleaning-summary-controls"} role={status === "error" ? "status" : undefined}>
    {status === "error" && <span><CircleAlert size={18} aria-hidden="true" /><span><strong>Temizleme özeti yenilenemedi</strong><small>Son başarılı bilgi varsa gösterilmeye devam ediyor.</small></span></span>}
    <button type="button" className="text-button" aria-label="Temizleme özetini yenile" disabled={busy} onClick={onRetry}><RefreshCw size={16} aria-hidden="true" /> {busy ? "Yenileniyor…" : status === "error" ? "Tekrar dene" : "Özeti yenile"}</button>
  </div>;
}

function CleanedPanel({ hasDataset, summary, status, onRetry }: { hasDataset: boolean; summary?: ProjectCleaningSummary; status: CleaningSummaryStatus; onRetry: () => void }) {
  if (!hasDataset) return <section className="changes-panel"><h2>Temizlenmiş veri</h2><p>Temiz sürümü görmek için önce bir veri seti ekleyin.</p></section>;
  if (status === "loading" && !summary) return <section className="changes-panel"><h2>Temizleme özeti yükleniyor</h2><p>Seçili veri setinin temiz sürüm bilgisi kontrol ediliyor.</p><CleaningSummaryControls status={status} onRetry={onRetry} /></section>;
  if (status === "error" && !summary) return <section className="changes-panel"><h2>Temizleme özeti yüklenemedi</h2><p>Temiz sürümün olup olmadığı doğrulanamadı. Bu durum temizleme yapılmadığı anlamına gelmez.</p><CleaningSummaryControls status={status} onRetry={onRetry} /></section>;
  if (!summary || summary.state === "PENDING") return <section className="changes-panel"><h2>Temizleme hazırlanıyor</h2><p>Ham kaynak korunuyor; temiz sürüm tamamlandığında burada kayıt sayısı ve değişiklik özeti görünür.</p><CleaningSummaryControls status={status} onRetry={onRetry} /></section>;
  const copy = cleaningVersionCopy(summary);
  return <section className="changes-panel"><h2>Temizlenmiş veri hazır</h2><p>{copy.description}</p><dl><div><dt>Kaynak sürüm</dt><dd>Korundu; hiçbir satır doğrudan değiştirilmedi.</dd></div><div><dt>Temiz sürüm</dt><dd>{copy.result}</dd></div></dl><CleaningSummaryControls status={status} onRetry={onRetry} /></section>;
}

function ChangesPanel({ hasDataset, summary, status, onRetry }: { hasDataset: boolean; summary?: ProjectCleaningSummary; status: CleaningSummaryStatus; onRetry: () => void }) {
  if (!hasDataset) return <section className="changes-panel" aria-label="Dönüşüm özeti"><h2>Değişiklik özeti</h2><p>Değişiklikleri görmek için önce bir veri seti ekleyin.</p></section>;
  if (status === "loading" && !summary) return <section className="changes-panel" aria-label="Dönüşüm özeti"><h2>Değişiklik özeti yükleniyor</h2><p>Seçili veri setinin temizleme geçmişi kontrol ediliyor.</p><CleaningSummaryControls status={status} onRetry={onRetry} /></section>;
  if (status === "error" && !summary) return <section className="changes-panel" aria-label="Dönüşüm özeti"><h2>Değişiklik özeti yüklenemedi</h2><p>Temizleme geçmişi doğrulanamadı. Bu durum değişiklik yapılmadığı anlamına gelmez.</p><CleaningSummaryControls status={status} onRetry={onRetry} /></section>;
  if (!summary || summary.state === "PENDING") return <section className="changes-panel" aria-label="Dönüşüm özeti"><h2>Değişiklik özeti</h2><p>Temizleme tamamlandığında, ham kaynağa dokunmadan yapılan değişiklikler burada listelenir.</p><CleaningSummaryControls status={status} onRetry={onRetry} /></section>;
  if (!summary.changes.length && !summary.planSteps.length) return <section className="changes-panel" aria-label="Dönüşüm özeti"><h2>Değişiklik özeti</h2><p>Bu kaynak için otomatik ve geri alınamaz bir değişiklik yapılmadı.</p><CleaningSummaryControls status={status} onRetry={onRetry} /></section>;
  return <section className="changes-panel" aria-label="Temizleme geçmişi"><h2>Veride neler değişti?</h2><p>Orijinal dosya korunur. Aşağıdaki işlemler yalnızca temizlenmiş kopyada yapıldı.</p>{summary.changes.length > 0 && <dl>{summary.changes.map((change) => <div key={change.reasonCode}><dt>{cleaningChangeCopy(change).title}</dt><dd><strong>{change.count}</strong> {cleaningChangeCopy(change).detail}</dd></div>)}</dl>}{summary.planSteps.length > 0 && <><h3>Uygulanan plan</h3><ul className="cleaning-plan-history">{summary.planSteps.map((step) => <li key={`${step.field}-${step.action}`}><strong>{step.field}</strong><span>{step.action === "normalize_date" ? "tarih biçimi eşitlendi" : step.action === "normalize_metric" ? "sayı biçimi eşitlendi" : step.action === "protect_pii" ? "hassas bilgi korundu" : "alan anlamı kontrol edildi"}</span></li>)}</ul></>}<CleaningSummaryControls status={status} onRetry={onRetry} /></section>;
}

export function cleaningVersionCopy(summary: ProjectCleaningSummary) {
  const cleanCount = summary.cleanRowCount ?? summary.rawRowCount;
  return { description: `${summary.rawRowCount} ham kayıttan ${cleanCount} kayıt üretildi. Ham kaynak değiştirilmedi.`, result: `${cleanCount} kayıt temiz kopyada kullanılmaya hazır.` };
}

export function cleaningChangeCopy(change: ProjectCleaningSummary["changes"][number]) {
  const copy: Record<string, { title: string; detail: string }> = {
    duplicate_removed: { title: "Tekrarlanan kayıtlar çıkarıldı", detail: "aynı bilgiyi tekrar ettiği için temiz kopyadan çıkarıldı." },
    metric_normalized: { title: "Sayı yazımları eşitlendi", detail: "değer okunabilsin diye aynı sayı biçimine getirildi." },
    date_normalized: { title: "Tarih yazımları eşitlendi", detail: "tarih okunabilsin diye aynı biçime getirildi." },
    whitespace_normalized: { title: "Gereksiz boşluklar temizlendi", detail: "hücredeki baştaki veya sondaki boşluklar kaldırıldı." },
  };
  return copy[change.type] ?? { title: "Veri biçimi düzenlendi", detail: "temiz kopyada daha tutarlı olacak şekilde düzenlendi." };
}

export function qualityIssueCopy(issue: QualitySnapshot["qualityIssues"][number]) {
  const copy: Record<string, { title: string; description: string }> = {
    DUPLICATE_RECORD: { title: "Tekrarlanan kayıt", description: "Bu satır, başka bir satırla aynı görünüyor. Yanlışlıkla iki kez eklenmiş olabilir." },
    MISSING_VALUE: { title: "Eksik bilgi", description: "Bu alanda bir değer yok. Sonucu etkileyip etkilemediğini birlikte değerlendirebilirsiniz." },
    TYPE_MISMATCH: { title: "Beklenmeyen değer", description: "Bu alan çoğunlukla sayı içeriyor; bu satırdaki değer sayı olarak okunamadı." },
    OUTLIER_VALUE: { title: "Alışılmadık değer", description: "Bu değer, aynı alandaki diğer değerlerden belirgin biçimde farklı. Hata mı, önemli bir durum mu inceleyin." },
  };
  return copy[issue.reasonCode] ?? { title: "Kontrol edilmesi gereken bilgi", description: "Bu değer veri setinin geri kalanından farklı görünüyor. İnceleyerek doğru kararı verebilirsiniz." };
}

export function qualityReadinessCopy(status: QualityStatus, snapshot?: QualitySnapshot) {
  if (status === "idle") return { title: "Veri kontrolü bekliyor", detail: "Bir veri seti seçtiğinizde analize hazır olup olmadığını burada göreceksiniz.", tone: "neutral" as const, action: null };
  if (status === "not_applicable") return { title: "Kaynak yapılandırıldı", detail: "Bu görsel veya belge kaynağı satır bazında kalite profili üretmiyor. Yapılandırılmış kayıtları kaynaklarıyla birlikte inceleyebilirsiniz.", tone: "info" as const, action: null };
  if (status === "loading") return { title: "Veri kontrol ediliyor", detail: "Kayıtları değiştirmeden eksik, tekrar eden ve beklenmeyen değerleri tarıyoruz.", tone: "info" as const, action: null };
  if (status === "error") return { title: "Veri kontrolü tamamlanamadı", detail: "Veriniz değişmedi. Kalite kontrolünü tekrar deneyebilirsiniz.", tone: "warning" as const, action: "Tekrar dene" };
  const issues = snapshot?.qualityIssues ?? [];
  const reviewCount = issues.filter((issue) => issue.action === "review").length;
  if (!issues.length) return { title: "Veri analize hazır", detail: "Bu sürümde dikkat gerektiren bir durum bulunmadı.", tone: "success" as const, action: null };
  if (reviewCount) return { title: "Analizden önce karar gerekiyor", detail: `${reviewCount} kayıt veya değer için önce sizin kontrolünüz gerekli. Hiçbir veri onayınız olmadan silinmez ya da değiştirilmez.`, tone: "warning" as const, action: "Kontrolü aç" };
  return { title: "Eksik bilgiler var", detail: "Bu bilgiler korunuyor. Analizden önce sonucu etkileyip etkilemediğini kontrol edebilirsiniz.", tone: "info" as const, action: "Kontrolü aç" };
}

export function qualitySummaryItems(snapshot?: QualitySnapshot) {
  const groups = new Map<string, number>();
  for (const issue of snapshot?.qualityIssues ?? []) groups.set(issue.reasonCode, (groups.get(issue.reasonCode) ?? 0) + 1);
  return Array.from(groups.entries()).sort((left, right) => right[1] - left[1]).slice(0, 3).map(([reasonCode, count]) => ({ title: qualityIssueCopy({ row: null, column: null, type: "", action: "", reasonCode }).title, count }));
}

export function DataReadinessGuide({ status, snapshot, onOpenQuality, onRetry }: { status: QualityStatus; snapshot?: QualitySnapshot; onOpenQuality: () => void; onRetry?: () => void }) {
  const copy = qualityReadinessCopy(status, snapshot);
  const items = qualitySummaryItems(snapshot);
  return <section className={`data-readiness is-${copy.tone}`} aria-live={status === "loading" ? "polite" : undefined} aria-label="Veri hazırlık durumu"><div className="data-readiness-main"><CircleAlert size={20} aria-hidden="true" /><div><h2>{copy.title}</h2><p>{copy.detail}</p>{items.length > 0 && <ul aria-label="Kontrol özeti">{items.map((item) => <li key={item.title}><strong>{item.count}</strong> {item.title.toLocaleLowerCase("tr-TR")}</li>)}</ul>}</div></div>{copy.action === "Kontrolü aç" && <button type="button" className="secondary-action" onClick={onOpenQuality}>Kalite kontrolünü aç</button>}{copy.action === "Tekrar dene" && onRetry && <button type="button" className="secondary-action" onClick={onRetry}>Kalite kontrolünü tekrar dene</button>}</section>;
}

export function QualityPanel({ onOpenReview, status, snapshot, error, onRetry }: { onOpenReview: () => void; status: QualityStatus; snapshot?: QualitySnapshot; error?: string; onRetry?: () => void }) {
  if (status === "idle") return <section className="quality-panel" aria-labelledby="quality-title"><div><h2 id="quality-title">Kalite sorunları</h2><p>Kalıcı kalite kayıtlarını görmek için içe aktarılmış bir veri seti seçin.</p></div></section>;
  if (status === "not_applicable") return <section className="quality-panel" aria-labelledby="quality-title"><div><h2 id="quality-title">Satır bazında kalite kontrolü yok</h2><p>Bu kaynak görsel veya belge olarak işlendi. Yapılandırılmış kayıtları kaynak dosyalarıyla birlikte inceleyebilirsiniz.</p></div></section>;
  if (status === "loading") return <section className="quality-panel" aria-labelledby="quality-title" aria-busy="true"><div><h2 id="quality-title">Kalite sorunları</h2><p>Kalıcı kalite kayıtları yükleniyor.</p></div></section>;
  if (status === "error") return <section className="quality-panel" aria-labelledby="quality-title"><div><h2 id="quality-title">Kalite sorunları</h2><p role="alert">{error}</p><button type="button" className="secondary-action" onClick={onRetry}>Tekrar dene</button></div></section>;
  if (!snapshot?.qualityIssues.length) return <section className="quality-panel" aria-labelledby="quality-title"><div><h2 id="quality-title">Veri kontrolü tamamlandı</h2><p>Bu veri sürümünde dikkat gerektiren bir durum bulunmadı.</p></div></section>;
  const reviewCount = snapshot.qualityIssues.filter((issue) => issue.action === "review").length;
  return <section className="quality-panel" aria-labelledby="quality-title"><div><h2 id="quality-title">Bu veride {snapshot.qualityIssues.length} nokta kontrol edilmeli</h2><p>{reviewCount ? `${reviewCount} nokta için karar vermeniz gerekebilir. Hiçbir değer sizin haberiniz olmadan silinmez veya değiştirilmez.` : "Eksik bilgileri gördük. Veri korunur; analize devam etmeden önce etkisini değerlendirebilirsiniz."}</p></div>{snapshot.qualityIssues.map((issue, index) => { const copy = qualityIssueCopy(issue); return <article className="quality-issue" key={`${issue.reasonCode}-${issue.row ?? "dataset"}-${index}`}><CircleAlert size={20} aria-hidden="true" /><div><strong>{copy.title}</strong><p>{copy.description}</p><small>{issue.row ? `${issue.row}. satır` : "Veri seti geneli"}{issue.column ? ` · ${issue.column} alanı` : ""}</small></div>{issue.action === "review" && <button type="button" className="secondary-action" onClick={onOpenReview}>İncele ve karar ver</button>}</article>; })}</section>;
}

type ReviewFilter = "all" | "table" | "dataset" | "cleaning" | "other";

function reviewKind(item: PendingReview): Exclude<ReviewFilter, "all"> {
  if (item.subjectRef.endsWith(":table-candidate")) return "table";
  if (item.subjectRef.endsWith(":master-dataset-plan")) return "dataset";
  if (item.subjectRef.endsWith(":cleaning-plan")) return "cleaning";
  return "other";
}

function reviewTitle(item: PendingReview) {
  if (item.detail.title) return item.detail.title;
  if (reviewKind(item) === "table") return "Tablo adayını doğrula";
  if (reviewKind(item) === "dataset") return "Ana veri seti planını onayla";
  if (reviewKind(item) === "cleaning") return "Temizleme önerisini onayla";
  return item.subjectRef;
}

function reviewRisk(item: PendingReview) {
  if (item.detail.candidate?.reason) return "Doğrulama gerekli";
  if (item.detail.plan) return "Onay gerekli";
  return "İnceleme gerekli";
}

export function reviewApprovalLabel(item: PendingReview) {
  if (reviewKind(item) === "table") return "Tabloyu onayla ve veri seti oluştur";
  if (reviewKind(item) === "dataset") return "Planı onayla ve ana veri seti oluştur";
  if (reviewKind(item) === "cleaning") return "Onayla ve temiz sürüm oluştur";
  return "Öneriyi onayla";
}

export function reviewDecisionCopy(item: PendingReview, decision: "APPROVE" | "REJECT" | "EDIT") {
  if (decision === "REJECT") return "Öneri reddedildi. Kaynak veri ve mevcut sürüm korunuyor.";
  if (decision === "EDIT") return "Düzenleme kaydedildi. İlgili iş akışı bu kararla devam ediyor.";
  if (reviewKind(item) === "table") return "Tablo doğrulandı. Kaynaktan ayrı bir veri seti oluşturuldu.";
  if (reviewKind(item) === "dataset") return "Plan onaylandı. Kaynak dosyalardan ayrı bir ana veri seti oluşturuldu.";
  if (reviewKind(item) === "cleaning") return "Öneri onaylandı. Kaynak veri korunarak temiz sürüm oluşturuldu.";
  return "Öneri onaylandı. İlgili iş akışı kayıtlı kontrol noktasından devam ediyor.";
}

export function reviewDecisionHelp(item: PendingReview) {
  if (reviewKind(item) === "table") return "Onay verirseniz kaynaktan ayrı bir tablo veri seti oluşturulur.";
  if (reviewKind(item) === "dataset") return "Onay verirseniz kaynak dosyalar değişmeden ayrı bir ana veri seti oluşturulur.";
  if (reviewKind(item) === "cleaning") return "Onay verirseniz kaynak veri korunur ve ayrı bir temiz sürüm oluşturulur.";
  return "Karar yalnızca seçili inceleme öğesine uygulanır.";
}

function reviewAffectedLabel(item: PendingReview) {
  const count = item.detail.candidate?.row_count;
  if (typeof count === "number") return `${count.toLocaleString("tr-TR")} kayıt`;
  const sample = item.detail.preview?.rows?.length;
  if (typeof sample === "number" && sample > 0) return `${sample} örnek kayıt`;
  return "Kapsam kayıtta";
}

function reviewSourceLabel(item: PendingReview) {
  if (item.detail.source_name) return item.detail.source_version ? `${item.detail.source_name} · ${item.detail.source_version}` : item.detail.source_name;
  const lineageName = item.detail.lineage?.find((entry) => entry.source_name)?.source_name;
  return lineageName ?? "Kaynak bu inceleme kaydında belirtilmedi";
}

function reviewFilterLabel(filter: Exclude<ReviewFilter, "all">) {
  return filter === "table" ? "Tablo doğrulaması" : filter === "dataset" ? "Ana veri planı" : "Diğer kararlar";
}

export function ReviewQueue({ onReturnToDataHub, workspaceId, companyName, projectName, projectId }: { onReturnToDataHub: () => void; workspaceId: string; companyName?: string; projectName?: string; projectId?: string }) {
  const [decision, setDecision] = useState<"pending" | "approved" | "rejected" | "editing">("pending");
  const [decimalSeparator, setDecimalSeparator] = useState(",");
  const [items, setItems] = useState<PendingReview[]>([]);
  const [selectedItem, setSelectedItem] = useState<PendingReview>();
  const [status, setStatus] = useState<"loading" | "loaded" | "refreshing" | "error">("loading");
  const [actionState, setActionState] = useState<"idle" | "submitting" | "error">("idle");
  const [actionMessage, setActionMessage] = useState("");
  const [filterOpen, setFilterOpen] = useState(false);
  const [filter, setFilter] = useState<ReviewFilter>("all");
  const [evidenceOpen, setEvidenceOpen] = useState(false);
  const [rejectConfirming, setRejectConfirming] = useState(false);
  // Local development has no login screen.  The API accepts this value only
  // for the localhost workspace while TRUVEN_ENV is development.
  const bearerToken = import.meta.env.VITE_TRUVEN_BEARER_TOKEN ?? "truven-local-review-token";
  const reviewScope = `${workspaceId}:${projectId ?? ""}`;
  const reviewScopeRef = useRef(reviewScope);
  const selectedItemRef = useRef(selectedItem);
  const reviewListRequestRef = useRef(0);
  const reviewRequestControllerRef = useRef<AbortController | undefined>(undefined);
  const reviewDecisionRequestRef = useRef(0);
  reviewScopeRef.current = reviewScope;
  selectedItemRef.current = selectedItem;

  const loadReviews = useCallback(async (preserveDecisionResult = false) => {
    const requestedScope = `${workspaceId}:${projectId ?? ""}`;
    const requestId = ++reviewListRequestRef.current;
    const controller = new AbortController();
    reviewRequestControllerRef.current?.abort();
    reviewRequestControllerRef.current = controller;
    setStatus((current) => current === "loaded" || current === "error" ? "refreshing" : "loading");
    try {
      const result = await (projectId ? listProjectPendingReviews(workspaceId, projectId, fetch, controller.signal) : listPendingReviews(workspaceId, fetch, controller.signal));
      if (controller.signal.aborted || reviewScopeRef.current !== requestedScope || reviewListRequestRef.current !== requestId) return;
      const previousSelection = selectedItemRef.current;
      const nextSelection = result.find((item) => item.id === previousSelection?.id) ?? result[0];
      setItems(result);
      setSelectedItem(nextSelection);
      if (nextSelection?.id !== previousSelection?.id) {
        if (!preserveDecisionResult) {
          reviewDecisionRequestRef.current += 1;
          setActionState("idle");
          setActionMessage("");
        }
        setDecision("pending");
        setEvidenceOpen(false);
        setRejectConfirming(false);
      }
      setStatus("loaded");
    } catch {
      if (!controller.signal.aborted && reviewScopeRef.current === requestedScope && reviewListRequestRef.current === requestId) setStatus("error");
    } finally {
      if (reviewRequestControllerRef.current === controller) reviewRequestControllerRef.current = undefined;
    }
  }, [workspaceId, projectId]);

  useEffect(() => {
    reviewDecisionRequestRef.current += 1;
    setItems([]);
    setSelectedItem(undefined);
    setDecision("pending");
    setActionState("idle");
    setActionMessage("");
    setStatus("loading");
    void loadReviews();
    return () => {
      reviewRequestControllerRef.current?.abort();
      reviewRequestControllerRef.current = undefined;
      reviewListRequestRef.current += 1;
      reviewDecisionRequestRef.current += 1;
    };
  }, [workspaceId, projectId, loadReviews]);

  async function submitDecision(nextDecision: "APPROVE" | "REJECT" | "EDIT") {
    if (!selectedItem) return;
    if (!bearerToken) {
      setActionState("error");
      setActionMessage("Karar vermek için doğrulanmış bir oturum gerekli.");
      return;
    }
    const item = selectedItem;
    const requestedScope = reviewScope;
    const requestId = ++reviewDecisionRequestRef.current;
    setActionState("submitting");
    setActionMessage("");
    try {
      await submitReviewDecision(item.id, nextDecision, nextDecision === "EDIT" ? { decimal_separator: decimalSeparator } : {}, bearerToken);
      if (reviewDecisionRequestRef.current !== requestId || reviewScopeRef.current !== requestedScope || selectedItemRef.current?.id !== item.id) return;
      setActionMessage(reviewDecisionCopy(item, nextDecision));
      setActionState("idle");
      await loadReviews(true);
    } catch (error) {
      if (reviewDecisionRequestRef.current === requestId && reviewScopeRef.current === requestedScope && selectedItemRef.current?.id === item.id) {
        setActionState("error");
        setActionMessage(error instanceof Error ? error.message : "İnceleme kararı kaydedilemedi.");
      }
    }
  }

  const visibleItems = items.filter((item) => filter === "all" || reviewKind(item) === filter);
  const previewColumns = selectedItem?.detail.preview?.columns ?? [];
  const previewRows = selectedItem?.detail.preview?.rows ?? [];
  const selectedKind = selectedItem ? reviewKind(selectedItem) : "other";
  const countCopy = items.length
    ? `${items.length} karar bekliyor${status === "refreshing" ? " · Yenileniyor" : status === "error" ? " · Son başarılı liste" : ""}`
    : status === "loaded" ? "0 karar bekliyor" : status === "error" ? "Kararlar yüklenemedi" : "İncelemeler yükleniyor";
  const showInitialError = status === "error" && items.length === 0;
  const showInitialLoading = (status === "loading" || status === "refreshing") && items.length === 0;

  return <section className="review-queue review-queue-redesign" aria-labelledby="review-queue-title">
    <header className="page-heading review-heading"><div><p className="crumb">{companyName ?? "Şirket seçilmedi"} / {projectName ?? "Proje seçilmedi"} / İnceleme kuyruğu</p><h1 id="review-queue-title">İnceleme kuyruğu</h1><p className="review-count" aria-live="polite">{countCopy}</p></div><div className="review-header-actions"><button type="button" className="secondary-action review-refresh-trigger" aria-label="Kararları yenile" disabled={status === "loading" || status === "refreshing"} onClick={() => void loadReviews()}><RefreshCw size={18} aria-hidden="true" /> {status === "refreshing" ? "Yenileniyor" : "Yenile"}</button><button type="button" className="secondary-action review-filter-trigger" aria-expanded={filterOpen} aria-controls="review-filter-controls" onClick={() => setFilterOpen((open) => !open)}><Filter size={18} aria-hidden="true" /> Filtrele</button><button type="button" className="text-button return-link" onClick={onReturnToDataHub}><ArrowLeft size={16} aria-hidden="true" /> Veri merkezine dön</button></div></header>
    {filterOpen && <div className="review-filter-controls" id="review-filter-controls"><label>Karar türü<select value={filter} onChange={(event) => setFilter(event.target.value as ReviewFilter)}><option value="all">Tüm kararlar</option><option value="table">Tablo doğrulaması</option><option value="dataset">Ana veri planı</option><option value="cleaning">Temizleme önerisi</option><option value="other">Diğer kararlar</option></select></label></div>}
    {status === "error" && items.length > 0 && <section className="review-refresh-warning" role="status"><CircleAlert size={22} aria-hidden="true" /><div><strong>Kararlar yenilenemedi</strong><p>Son başarılı liste ve seçiminiz korunuyor.</p></div><button type="button" className="secondary-action" onClick={() => void loadReviews()}><RefreshCw size={17} aria-hidden="true" /> Tekrar dene</button></section>}
    {showInitialError ? <section className="review-empty-state" role="alert"><CircleAlert size={26} aria-hidden="true" /><h2>İnceleme kuyruğu yüklenemedi</h2><p>Bağlantıyı kontrol edip tekrar deneyin. Kararlarınız kaybolmadı.</p><button type="button" className="ui-button" onClick={() => void loadReviews()}>Tekrar dene</button></section> : status === "loaded" && !items.length ? <section className="review-empty-state"><CheckCircle2 size={28} aria-hidden="true" /><h2>Bu proje için bekleyen karar yok</h2><p>Düşük güvenli veya hassas bir işlem bulunmadı. Yeni bir inceleme gerektiğinde burada görünür.</p><button type="button" className="ui-button" onClick={onReturnToDataHub}>Veri merkezine dön</button>{actionMessage && <p role="status" className="review-result-message">{actionMessage}</p>}</section> : <><div className="review-layout review-layout-redesign">
      <aside className="review-list" aria-label="Bekleyen incelemeler" aria-busy={status === "loading" || status === "refreshing"}>{showInitialLoading ? <><span className="review-skeleton" /><span className="review-skeleton" /><span className="review-skeleton" /></> : visibleItems.length ? visibleItems.map((item) => <button className={selectedItem?.id === item.id ? "review-card is-selected" : "review-card"} type="button" aria-current={selectedItem?.id === item.id ? "true" : undefined} key={item.id} onClick={() => { reviewDecisionRequestRef.current += 1; setSelectedItem(item); setDecision("pending"); setActionState("idle"); setActionMessage(""); setEvidenceOpen(false); setRejectConfirming(false); }}><span className={`review-risk is-${reviewKind(item)}`}>{reviewRisk(item)}</span><strong>{reviewTitle(item)}</strong><small>{reviewAffectedLabel(item)}</small></button>) : <p className="review-filter-empty">Bu filtreye uyan bekleyen karar yok.</p>}</aside>
      <article className="review-detail" aria-live="polite">{selectedItem ? <><div className="review-detail-head"><div><span className={`review-risk is-${selectedKind}`}>{reviewRisk(selectedItem)}</span><h2>{reviewTitle(selectedItem)}</h2><p>{selectedItem.detail.reason ?? selectedItem.detail.recommendation ?? "Bu karar uygulamadan önce kullanıcı onayı bekliyor."}</p></div></div><dl className="review-facts"><div><dt>Etkilenecek kapsam</dt><dd>{reviewAffectedLabel(selectedItem)}</dd></div><div><dt>Kaynak</dt><dd>{reviewSourceLabel(selectedItem)}</dd></div></dl><section className="review-change-preview"><h3>Ne değişecek?</h3>{previewColumns.length && previewRows.length ? <div className="review-before-after" role="table" aria-label="İnceleme kaydındaki örnekler ve önerilen işlem"><div role="row" className="review-before-after-heading"><span role="columnheader">Mevcut örnek</span><ArrowRight size={17} aria-hidden="true" /><span role="columnheader">Önerilen işlem</span></div>{previewRows.slice(0, 3).map((row, index) => { const before = previewColumns.map((column) => String(row[column] ?? "")).filter(Boolean).join(" · "); return <div role="row" key={index}><span role="cell">{before || "Kayıt değeri"}</span><ArrowRight size={17} aria-hidden="true" /><span role="cell">{selectedItem.detail.recommendation ?? "İnceleme kaydında işlem açıklaması yok"}</span></div>; })}</div> : <p className="review-no-preview">Bu karar için örnek satır kaydedilmemiş. Kaynak ve kapsam bilgisi, inceleme kaydından gösteriliyor.</p>}<button type="button" className="text-button review-evidence-toggle" aria-expanded={evidenceOpen} onClick={() => setEvidenceOpen((open) => !open)}>Tüm kanıtı göster <ChevronDown size={17} aria-hidden="true" /></button>{evidenceOpen && <div className="review-evidence"><p><strong>Önerilen işlem:</strong> {selectedItem.detail.recommendation ?? "İnceleme kaydında ayrı bir öneri bulunmuyor."}</p><p><strong>Etki:</strong> {selectedItem.detail.impact ?? "Onay verilmeden kalıcı değişiklik uygulanmaz."}</p>{previewColumns.length > 0 && <p><strong>İncelenen alanlar:</strong> {previewColumns.join(" · ")}</p>}</div>}</section>{decision === "editing" && <fieldset className="edit-controls"><legend>Düzenleme seçenekleri</legend><label htmlFor="decimal-separator">Ondalık ayracı<select id="decimal-separator" value={decimalSeparator} onChange={(event) => setDecimalSeparator(event.target.value)}><option value=",">Virgül (,)</option><option value=".">Nokta (.)</option></select></label><p>Bu değer yalnız düzenle ve onayla seçildiğinde ilgili karara kaydedilir.</p></fieldset>}<div className="review-reversible-note"><ShieldCheck size={25} aria-hidden="true" /><p>Orijinal veri korunur. Karar uygulandığında yeni bir sürüm veya checkpoint üzerinden devam edilir.</p></div></> : <div className="review-detail-head"><h2>İncelenecek bir karar seçin</h2><p>Bekleyen kararlar burada görüntülenir.</p></div>}</article>
    </div>
    <footer className="review-action-bar" aria-label="İnceleme kararları"><p role={actionState === "error" ? "alert" : "status"}>{actionMessage || (rejectConfirming ? "Bu öneri uygulanmayacak. Kaynak veri değişmeden kalır." : selectedItem ? reviewDecisionHelp(selectedItem) : "Karar vermek için bir inceleme seçin.")}</p><div>{rejectConfirming ? <><button className="secondary-action" type="button" disabled={actionState === "submitting"} onClick={() => setRejectConfirming(false)}>Vazgeç</button><button className="danger-action" type="button" disabled={actionState === "submitting"} onClick={() => void submitDecision("REJECT")}>{actionState === "submitting" ? "Kaydediliyor…" : "Öneriyi reddet"}</button></> : <><button className="text-button review-reject" type="button" disabled={actionState === "submitting" || !selectedItem} onClick={() => setRejectConfirming(true)}>Reddet</button><button className="secondary-action" type="button" disabled={actionState === "submitting" || !selectedItem} onClick={() => setDecision("editing")}><PencilLine size={16} aria-hidden="true" /> Seçeneği düzenle</button><button className="ui-button" type="button" disabled={actionState === "submitting" || !selectedItem} onClick={() => void submitDecision(decision === "editing" ? "EDIT" : "APPROVE")}>{actionState === "submitting" ? "Kaydediliyor…" : decision === "editing" ? "Düzenlemeyi onayla" : selectedItem ? reviewApprovalLabel(selectedItem) : "Öneriyi onayla"}</button></>}</div></footer></>}
  </section>;
}
