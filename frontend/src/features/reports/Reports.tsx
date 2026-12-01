import {
  Archive,
  Check,
  ChevronRight,
  Download,
  FileSpreadsheet,
  FileText,
  Globe2,
  LoaderCircle,
  Search,
  ShieldCheck,
  Star,
  TriangleAlert,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { apiPath } from "../../api";
import {
  getCleanVersionExportJob,
  getCombinedManagerReportDraftJob,
  getCombinedManagerReportPdfJob,
  getEvidencePdfExportJob,
  getProjectExportPackageJob,
  getActiveReportProject,
  listProjectCleanVersions,
  listProjectExports,
  listProjectReportInsights,
  startCleanVersionExportJob,
  startCombinedManagerReportDraftJob,
  startCombinedManagerReportPdfJob,
  startEvidencePdfExportJob,
  startProjectExportPackageJob,
  type CleanDatasetVersion,
  type CombinedManagerReportDraft,
  type ProjectExport,
  type ReportInsight,
} from "./reportApi";

const reportPollDelay = 900;

function wait(ms: number) {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

type ManagerCreationState = "idle" | "creating" | "error";
type ManagerPdfState = ManagerCreationState | "completed";
type ReportFlowStep = {
  key: "selection" | "preview" | "pdf";
  label: string;
  detail: string;
  state: "pending" | "active" | "complete" | "error";
  busy?: boolean;
};

export function managerReportFlow(
  selectionCount: number,
  hasPreview: boolean,
  managerState: ManagerCreationState,
  managerPdfState: ManagerPdfState,
): ReportFlowStep[] {
  return [
    {
      key: "selection",
      label: "İçgörü seçimi",
      detail: selectionCount ? `${selectionCount} içgörü seçildi` : "En az bir içgörü seçin",
      state: selectionCount ? "complete" : "active",
    },
    {
      key: "preview",
      label: "Önizleme",
      detail:
        managerState === "creating"
          ? "Taslak hazırlanıyor"
          : managerState === "error"
            ? "Tekrar deneyin"
            : hasPreview
              ? "Kontrol için hazır"
              : selectionCount
                ? "Hazırlamaya hazır"
                : "Seçim bekleniyor",
      state:
        managerState === "error"
          ? "error"
          : hasPreview
            ? "complete"
            : selectionCount
              ? "active"
              : "pending",
      busy: managerState === "creating",
    },
    {
      key: "pdf",
      label: "PDF rapor",
      detail:
        managerPdfState === "creating"
          ? "PDF oluşturuluyor"
          : managerPdfState === "error"
            ? "Tekrar deneyin"
            : managerPdfState === "completed"
              ? "Kütüphaneye eklendi"
              : hasPreview
                ? "Oluşturmaya hazır"
                : "Önizleme bekleniyor",
      state:
        managerPdfState === "error"
          ? "error"
          : managerPdfState === "completed"
            ? "complete"
            : hasPreview
              ? "active"
              : "pending",
      busy: managerPdfState === "creating",
    },
  ];
}

type ReportsProps = {
  companyName?: string;
  projectName?: string;
  workspaceId?: string;
  projectId?: string;
  initialCleanVersions?: CleanDatasetVersion[];
  initialInsights?: ReportInsight[];
};

export function exportRecordCopy(
  record: Pick<ProjectExport, "name" | "exportType">,
  projectName?: string,
) {
  if (record.exportType === "ZIP")
    return {
      label: "Proje paketi",
      description:
        "Bu projedeki indirilebilir dosyaları ve içerik listesini tek ZIP dosyasında toplar.",
    };
  if (record.exportType === "PDF")
    return {
      label: "Kanıt ve yönetici raporu",
      description: `${projectName ?? "Seçili proje"} için doğrulanmış bulgu ve kanıtlardan hazırlandı.`,
    };
  if (record.name.includes("— temiz metin"))
    return {
      label: "Görsel veya belgeden okunan metin",
      description:
        "Metin satırları, kaynak dosya ve sıra bilgisiyle birlikte bulunur.",
    };
  if (record.name.includes("— temiz veri"))
    return {
      label: "Temizlenmiş tablo verisi",
      description: "Kaynak dosya korunur; bu dosya temizlenmiş kopyayı içerir.",
    };
  return {
    label: "Proje çıktısı",
    description: `${projectName ?? "Seçili proje"} kapsamında hazırlandı.`,
  };
}

export function exportFormatLabel(exportType: string) {
  return exportType === "XLSX" ? "Excel" : exportType.toUpperCase();
}

export function filterReportRecords(
  records: ProjectExport[],
  query: string,
  exportType: string,
) {
  const normalizedQuery = query.trim().toLocaleLowerCase("tr-TR");
  return records.filter((record) => {
    if (exportType !== "ALL" && record.exportType !== exportType) return false;
    if (!normalizedQuery) return true;
    const copy = exportRecordCopy(record);
    return [record.name, record.exportType, copy.label, copy.description]
      .join(" ")
      .toLocaleLowerCase("tr-TR")
      .includes(normalizedQuery);
  });
}

function reportDate(value?: string) {
  if (!value) return "henüz yok";
  const date = new Date(value);
  const today = new Date();
  return date.toDateString() === today.toDateString()
    ? `bugün · ${date.toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" })}`
    : date.toLocaleString("tr-TR", {
        day: "numeric",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
      });
}
function confidenceClass(label: string) {
  const normalized = label.toLocaleLowerCase("tr-TR");
  return normalized.includes("yüksek") || normalized.includes("strong")
    ? "is-high"
    : normalized.includes("orta") || normalized.includes("medium")
      ? "is-medium"
      : "is-low";
}

export function managerReportSelectionCopy(count: number, hasPreview: boolean) {
  if (count === 0)
    return "Rapora eklemek istediğiniz en fazla 5 doğrulanmış içgörüyü seçin.";
  if (hasPreview)
    return `${count} içgörü seçildi. Önizleme bu seçimle hazırlandı.`;
  return `${count} içgörü seçildi. Önce önizlemeyi hazırlayın.`;
}

export function Reports({
  companyName,
  projectName,
  workspaceId,
  projectId,
  initialCleanVersions = [],
  initialInsights = [],
}: ReportsProps) {
  const resolvedProjectId = projectId ?? getActiveReportProject();
  const hasProject = Boolean(projectName || resolvedProjectId);
  const resolvedWorkspaceId =
    workspaceId ?? "00000000-0000-0000-0000-000000000001";
  const reportDataScope = `${resolvedWorkspaceId}:${resolvedProjectId ?? ""}`;
  const reportDataScopeRef = useRef(reportDataScope);
  const reportDataRequestRef = useRef(0);
  const reportDataControllerRef = useRef<AbortController | undefined>(undefined);
  reportDataScopeRef.current = reportDataScope;
  const [records, setRecords] = useState<ProjectExport[]>([]);
  const [cleanVersions, setCleanVersions] =
    useState<CleanDatasetVersion[]>(initialCleanVersions);
  const [selectedVersionId, setSelectedVersionId] = useState(
    initialCleanVersions[0]?.id ?? "",
  );
  const [insights, setInsights] = useState<ReportInsight[]>(initialInsights);
  const [selectedManagerInsightIds, setSelectedManagerInsightIds] = useState<
    string[]
  >([]);
  const [preview, setPreview] = useState<CombinedManagerReportDraft>();
  const [exportState, setExportState] = useState<"idle" | "creating" | "error">(
    "idle",
  );
  const [exportError, setExportError] = useState("");
  const [latestCleanExport, setLatestCleanExport] = useState<ProjectExport>();
  const cleanExportScope = `${reportDataScope}:${selectedVersionId}`;
  const cleanExportScopeRef = useRef(cleanExportScope);
  const cleanExportRequestRef = useRef(0);
  const cleanExportControllerRef = useRef<AbortController | undefined>(undefined);
  cleanExportScopeRef.current = cleanExportScope;
  const [evidenceState, setEvidenceState] = useState<
    "idle" | "creating" | "error"
  >("idle");
  const [evidenceError, setEvidenceError] = useState("");
  const [managerState, setManagerState] = useState<ManagerCreationState>("idle");
  const [managerError, setManagerError] = useState("");
  const [managerPdfState, setManagerPdfState] = useState<ManagerPdfState>("idle");
  const [packageState, setPackageState] = useState<
    "idle" | "creating" | "error"
  >("idle");
  const [packageMessage, setPackageMessage] = useState("");
  const packageRequestRef = useRef(0);
  const packageControllerRef = useRef<AbortController | undefined>(undefined);
  const [activeTab, setActiveTab] = useState<"create" | "library">("create");
  const [libraryQuery, setLibraryQuery] = useState("");
  const [libraryType, setLibraryType] = useState("ALL");
  const selectedCleanVersion = cleanVersions.find(
    (version) => version.id === selectedVersionId,
  );
  const selectedManagerInsights = insights.filter((insight) =>
    selectedManagerInsightIds.includes(insight.id),
  );
  const managerSelectionScope = `${reportDataScope}:${[...selectedManagerInsightIds].sort().join(",")}`;
  const managerDraftScopeRef = useRef(managerSelectionScope);
  const managerDraftRequestRef = useRef(0);
  const managerDraftControllerRef = useRef<AbortController | undefined>(undefined);
  managerDraftScopeRef.current = managerSelectionScope;
  const managerPdfScope = `${managerSelectionScope}:${preview ? JSON.stringify(preview) : ""}`;
  const managerPdfScopeRef = useRef(managerPdfScope);
  const managerPdfRequestRef = useRef(0);
  const managerPdfControllerRef = useRef<AbortController | undefined>(undefined);
  managerPdfScopeRef.current = managerPdfScope;
  const reportFlow = managerReportFlow(
    selectedManagerInsightIds.length,
    Boolean(preview),
    managerState,
    managerPdfState,
  );
  const selectedEvidenceInsight =
    selectedManagerInsights.length === 1
      ? selectedManagerInsights[0]
      : undefined;
  const evidenceScope = `${reportDataScope}:${selectedEvidenceInsight?.id ?? ""}`;
  const evidenceScopeRef = useRef(evidenceScope);
  const evidenceRequestRef = useRef(0);
  const evidenceControllerRef = useRef<AbortController | undefined>(undefined);
  evidenceScopeRef.current = evidenceScope;
  const completedRecords = records.filter(
    (record) => record.state === "COMPLETED",
  );
  const libraryTypes = Array.from(
    new Set(records.map((record) => record.exportType)),
  );
  const filteredLibraryRecords = filterReportRecords(
    records,
    libraryQuery,
    libraryType,
  );
  const zipRecord = completedRecords.find(
    (record) => record.exportType === "ZIP",
  );
  useEffect(() => {
    const requestedScope = reportDataScope;
    const requestId = ++reportDataRequestRef.current;
    reportDataControllerRef.current?.abort();
    reportDataControllerRef.current = undefined;
    setRecords([]);
    setLibraryQuery("");
    setLibraryType("ALL");
    setInsights(initialInsights);
    setSelectedManagerInsightIds([]);
    setPreview(undefined);
    setCleanVersions(initialCleanVersions);
    setSelectedVersionId(initialCleanVersions[0]?.id ?? "");
    setLatestCleanExport(undefined);
    if (!resolvedProjectId) return () => { reportDataRequestRef.current += 1; };
    const controller = new AbortController();
    reportDataControllerRef.current = controller;
    void Promise.allSettled([
      listProjectExports(resolvedWorkspaceId, resolvedProjectId, fetch, controller.signal),
      listProjectReportInsights(resolvedWorkspaceId, resolvedProjectId, fetch, controller.signal),
      listProjectCleanVersions(resolvedWorkspaceId, resolvedProjectId, fetch, controller.signal),
    ]).then(([exportsResult, insightsResult, versionsResult]) => {
      if (controller.signal.aborted || reportDataScopeRef.current !== requestedScope || reportDataRequestRef.current !== requestId) return;
      setRecords(exportsResult.status === "fulfilled" ? exportsResult.value : []);
      setInsights(insightsResult.status === "fulfilled" ? insightsResult.value : []);
      if (versionsResult.status === "fulfilled") {
        setCleanVersions(versionsResult.value);
        setSelectedVersionId(versionsResult.value[0]?.id ?? "");
      } else {
        setCleanVersions([]);
        setSelectedVersionId("");
      }
    }).finally(() => {
      if (reportDataControllerRef.current === controller) reportDataControllerRef.current = undefined;
    });
    return () => {
      controller.abort();
      if (reportDataControllerRef.current === controller) reportDataControllerRef.current = undefined;
      reportDataRequestRef.current += 1;
    };
  }, [resolvedWorkspaceId, resolvedProjectId]);
  useEffect(() => {
    setExportState("idle");
    setExportError("");
    setLatestCleanExport(undefined);
    return () => {
      cleanExportControllerRef.current?.abort();
      cleanExportControllerRef.current = undefined;
      cleanExportRequestRef.current += 1;
    };
  }, [cleanExportScope]);
  useEffect(() => {
    setPackageState("idle");
    setPackageMessage("");
    return () => {
      packageControllerRef.current?.abort();
      packageControllerRef.current = undefined;
      packageRequestRef.current += 1;
    };
  }, [reportDataScope]);
  useEffect(() => {
    setEvidenceState("idle");
    setEvidenceError("");
    return () => {
      evidenceControllerRef.current?.abort();
      evidenceControllerRef.current = undefined;
      evidenceRequestRef.current += 1;
    };
  }, [evidenceScope]);
  useEffect(() => {
    setManagerState("idle");
    setManagerPdfState("idle");
    setManagerError("");
    setPreview(undefined);
    return () => {
      managerDraftControllerRef.current?.abort();
      managerDraftControllerRef.current = undefined;
      managerDraftRequestRef.current += 1;
    };
  }, [managerSelectionScope]);
  useEffect(() => {
    setManagerPdfState("idle");
    return () => {
      managerPdfControllerRef.current?.abort();
      managerPdfControllerRef.current = undefined;
      managerPdfRequestRef.current += 1;
    };
  }, [managerPdfScope]);
  async function createExport(exportType: "CSV" | "XLSX") {
    if (!resolvedProjectId || !selectedVersionId) return;
    const requestedWorkspaceId = resolvedWorkspaceId;
    const requestedProjectId = resolvedProjectId;
    const versionId = selectedVersionId;
    const requestedScope = cleanExportScope;
    const requestId = ++cleanExportRequestRef.current;
    cleanExportControllerRef.current?.abort();
    const controller = new AbortController();
    cleanExportControllerRef.current = controller;
    const isCurrent = () =>
      !controller.signal.aborted &&
      cleanExportControllerRef.current === controller &&
      cleanExportRequestRef.current === requestId &&
      cleanExportScopeRef.current === requestedScope;
    setExportState("creating");
    setExportError("");
    try {
      const started = await startCleanVersionExportJob(
        requestedWorkspaceId,
        requestedProjectId,
        versionId,
        exportType,
        `${selectedCleanVersion?.datasetName ?? projectName ?? "Proje"} — temiz veri`,
      );
      if (!isCurrent()) return;
      window.dispatchEvent(new Event("truven:jobs-updated"));
      const record = await waitForCleanVersionExport(
        requestedWorkspaceId,
        requestedProjectId,
        started.jobId,
        versionId,
        exportType,
        controller.signal,
        isCurrent,
      );
      if (!isCurrent()) return;
      setLatestCleanExport(record);
      const refreshedRecords = await listProjectExports(
        requestedWorkspaceId,
        requestedProjectId,
        fetch,
        controller.signal,
      );
      if (!isCurrent()) return;
      setRecords(refreshedRecords);
      setExportState("idle");
    } catch (error) {
      if (!isCurrent()) return;
      setExportState("error");
      setExportError(
        error instanceof Error ? error.message : "Dışa aktarım oluşturulamadı.",
      );
    } finally {
      if (cleanExportControllerRef.current === controller)
        cleanExportControllerRef.current = undefined;
    }
  }
  async function waitForCleanVersionExport(workspaceId: string, projectId: string, jobId: string, versionId: string, exportType: "CSV" | "XLSX", signal: AbortSignal, isCurrent: () => boolean): Promise<ProjectExport> {
    for (let attempt = 0; attempt < 45; attempt += 1) {
      await wait(reportPollDelay);
      if (!isCurrent()) throw new DOMException("Aborted", "AbortError");
      const current = await getCleanVersionExportJob(workspaceId, projectId, versionId, exportType, jobId, fetch, signal);
      if (!isCurrent()) throw new DOMException("Aborted", "AbortError");
      window.dispatchEvent(new Event("truven:jobs-updated"));
      if (current.state === "FAILED") throw new Error("Temiz veri dışa aktarımı tamamlanamadı. Arka plan işleri panelinden hata kodunu kontrol edin.");
      if (current.state === "COMPLETED" && current.result) return current.result;
    }
    throw new Error("Temiz veri dışa aktarımı arka planda devam ediyor. Sonucu üst çubuktaki arka plan işleri panelinden izleyebilirsiniz.");
  }
  async function createPackage() {
    if (
      !resolvedProjectId ||
      !completedRecords.some((record) => record.exportType !== "ZIP")
    )
      return;
    const requestedWorkspaceId = resolvedWorkspaceId;
    const requestedProjectId = resolvedProjectId;
    const requestedScope = reportDataScope;
    const requestId = ++packageRequestRef.current;
    packageControllerRef.current?.abort();
    const controller = new AbortController();
    packageControllerRef.current = controller;
    const isCurrent = () =>
      !controller.signal.aborted &&
      packageControllerRef.current === controller &&
      packageRequestRef.current === requestId &&
      reportDataScopeRef.current === requestedScope;
    setPackageState("creating");
    setPackageMessage("");
    try {
      const started = await startProjectExportPackageJob(
        requestedWorkspaceId,
        requestedProjectId,
        `${projectName ?? "Proje"} — çıktı paketi`,
      );
      if (!isCurrent()) return;
      setPackageMessage("Proje paketi arka planda hazırlanıyor.");
      window.dispatchEvent(new Event("truven:jobs-updated"));
      await waitForProjectPackage(
        requestedWorkspaceId,
        requestedProjectId,
        started.jobId,
        controller.signal,
        isCurrent,
      );
      if (!isCurrent()) return;
      const refreshedRecords = await listProjectExports(
        requestedWorkspaceId,
        requestedProjectId,
        fetch,
        controller.signal,
      );
      if (!isCurrent()) return;
      setRecords(refreshedRecords);
      setPackageState("idle");
      setPackageMessage("Proje paketi hazırlandı.");
    } catch (error) {
      if (!isCurrent()) return;
      setPackageState("error");
      setPackageMessage(
        error instanceof Error ? error.message : "Proje paketi oluşturulamadı.",
      );
    } finally {
      if (packageControllerRef.current === controller)
        packageControllerRef.current = undefined;
    }
  }
  async function waitForProjectPackage(workspaceId: string, projectId: string, jobId: string, signal: AbortSignal, isCurrent: () => boolean): Promise<ProjectExport> {
    for (let attempt = 0; attempt < 45; attempt += 1) {
      await wait(reportPollDelay);
      if (!isCurrent()) throw new DOMException("Aborted", "AbortError");
      const current = await getProjectExportPackageJob(workspaceId, projectId, jobId, fetch, signal);
      if (!isCurrent()) throw new DOMException("Aborted", "AbortError");
      window.dispatchEvent(new Event("truven:jobs-updated"));
      if (current.state === "FAILED") throw new Error("Proje paketi tamamlanamadı. Arka plan işleri panelinden hata kodunu kontrol edin.");
      if (current.state === "COMPLETED" && current.result) return current.result;
    }
    throw new Error("Proje paketi arka planda devam ediyor. Sonucu üst çubuktaki arka plan işleri panelinden izleyebilirsiniz.");
  }
  async function createEvidenceReport() {
    if (!resolvedProjectId || !selectedEvidenceInsight) return;
    const requestedWorkspaceId = resolvedWorkspaceId;
    const requestedProjectId = resolvedProjectId;
    const requestedInsight = selectedEvidenceInsight;
    const requestedScope = evidenceScope;
    const requestId = ++evidenceRequestRef.current;
    evidenceControllerRef.current?.abort();
    const controller = new AbortController();
    evidenceControllerRef.current = controller;
    const isCurrent = () =>
      !controller.signal.aborted &&
      evidenceControllerRef.current === controller &&
      evidenceRequestRef.current === requestId &&
      evidenceScopeRef.current === requestedScope;
    setEvidenceState("creating");
    setEvidenceError("");
    try {
      const started = await startEvidencePdfExportJob(
        requestedWorkspaceId,
        requestedProjectId,
        `${projectName ?? "Proje"} kanıt raporu`,
        {
          source: requestedInsight.title,
          scope: requestedInsight.summary,
          confidence: `${requestedInsight.confidence.label} · ${requestedInsight.confidence.score}`,
          limitations: requestedInsight.limitations.join(" "),
        },
      );
      if (!isCurrent()) return;
      window.dispatchEvent(new Event("truven:jobs-updated"));
      await waitForEvidencePdf(
        requestedWorkspaceId,
        requestedProjectId,
        started.jobId,
        controller.signal,
        isCurrent,
      );
      if (!isCurrent()) return;
      const refreshedRecords = await listProjectExports(
        requestedWorkspaceId,
        requestedProjectId,
        fetch,
        controller.signal,
      );
      if (!isCurrent()) return;
      setRecords(refreshedRecords);
      setEvidenceState("idle");
    } catch (error) {
      if (!isCurrent()) return;
      setEvidenceState("error");
      setEvidenceError(
        error instanceof Error ? error.message : "Kanıt raporu oluşturulamadı.",
      );
    } finally {
      if (evidenceControllerRef.current === controller)
        evidenceControllerRef.current = undefined;
    }
  }
  async function waitForEvidencePdf(workspaceId: string, projectId: string, jobId: string, signal: AbortSignal, isCurrent: () => boolean): Promise<ProjectExport> {
    for (let attempt = 0; attempt < 45; attempt += 1) {
      await wait(reportPollDelay);
      if (!isCurrent()) throw new DOMException("Aborted", "AbortError");
      const current = await getEvidencePdfExportJob(workspaceId, projectId, jobId, fetch, signal);
      if (!isCurrent()) throw new DOMException("Aborted", "AbortError");
      window.dispatchEvent(new Event("truven:jobs-updated"));
      if (current.state === "FAILED") throw new Error("Kanıt raporu tamamlanamadı. Arka plan işleri panelinden hata kodunu kontrol edin.");
      if (current.state === "COMPLETED" && current.result) return current.result;
    }
    throw new Error("Kanıt raporu arka planda devam ediyor. Sonucu üst çubuktaki arka plan işleri panelinden izleyebilirsiniz.");
  }
  async function createCombinedDraft() {
    if (!resolvedProjectId || selectedManagerInsightIds.length === 0) return;
    const requestedWorkspaceId = resolvedWorkspaceId;
    const requestedProjectId = resolvedProjectId;
    const requestedInsightIds = [...selectedManagerInsightIds];
    const requestedScope = managerSelectionScope;
    const requestId = ++managerDraftRequestRef.current;
    managerDraftControllerRef.current?.abort();
    const controller = new AbortController();
    managerDraftControllerRef.current = controller;
    const isCurrent = () =>
      !controller.signal.aborted &&
      managerDraftControllerRef.current === controller &&
      managerDraftRequestRef.current === requestId &&
      managerDraftScopeRef.current === requestedScope;
    setManagerState("creating");
    setManagerPdfState("idle");
    setManagerError("");
    setPreview(undefined);
    try {
      const started = await startCombinedManagerReportDraftJob(
        requestedWorkspaceId,
        requestedProjectId,
        requestedInsightIds,
      );
      if (!isCurrent()) return;
      window.dispatchEvent(new Event("truven:jobs-updated"));
      const nextPreview = await waitForCombinedManagerReportDraft(
        requestedWorkspaceId,
        requestedProjectId,
        started.jobId,
        controller.signal,
        isCurrent,
      );
      if (!isCurrent()) return;
      setPreview(nextPreview);
      setManagerState("idle");
    } catch (error) {
      if (!isCurrent()) return;
      setManagerState("error");
      setManagerError(
        error instanceof Error ? error.message : "Birleşik özet hazırlanamadı.",
      );
    } finally {
      if (managerDraftControllerRef.current === controller)
        managerDraftControllerRef.current = undefined;
    }
  }
  async function waitForCombinedManagerReportDraft(workspaceId: string, projectId: string, jobId: string, signal: AbortSignal, isCurrent: () => boolean): Promise<CombinedManagerReportDraft> {
    for (let attempt = 0; attempt < 45; attempt += 1) {
      await wait(reportPollDelay);
      if (!isCurrent()) throw new DOMException("Aborted", "AbortError");
      const current = await getCombinedManagerReportDraftJob(workspaceId, projectId, jobId, fetch, signal);
      if (!isCurrent()) throw new DOMException("Aborted", "AbortError");
      window.dispatchEvent(new Event("truven:jobs-updated"));
      if (current.state === "FAILED") throw new Error("Birleşik özet tamamlanamadı. Arka plan işleri panelinden hata kodunu kontrol edin.");
      if (current.state === "COMPLETED" && current.result) return current.result;
    }
    throw new Error("Birleşik özet arka planda devam ediyor. Sonucu üst çubuktaki arka plan işleri panelinden izleyebilirsiniz.");
  }
  async function createCombinedPdf() {
    if (!resolvedProjectId || selectedManagerInsightIds.length === 0 || !preview) return;
    const requestedWorkspaceId = resolvedWorkspaceId;
    const requestedProjectId = resolvedProjectId;
    const requestedInsightIds = [...selectedManagerInsightIds];
    const requestedScope = managerPdfScope;
    const requestId = ++managerPdfRequestRef.current;
    managerPdfControllerRef.current?.abort();
    const controller = new AbortController();
    managerPdfControllerRef.current = controller;
    const isCurrent = () =>
      !controller.signal.aborted &&
      managerPdfControllerRef.current === controller &&
      managerPdfRequestRef.current === requestId &&
      managerPdfScopeRef.current === requestedScope;
    setManagerPdfState("creating");
    setManagerError("");
    try {
      const started = await startCombinedManagerReportPdfJob(
        requestedWorkspaceId,
        requestedProjectId,
        requestedInsightIds,
        `${projectName ?? "Proje"} birleşik yönetici raporu`,
      );
      if (!isCurrent()) return;
      window.dispatchEvent(new Event("truven:jobs-updated"));
      await waitForManagerReportPdf(
        requestedWorkspaceId,
        requestedProjectId,
        started.jobId,
        controller.signal,
        isCurrent,
      );
      if (!isCurrent()) return;
      const refreshedRecords = await listProjectExports(
        requestedWorkspaceId,
        requestedProjectId,
        fetch,
        controller.signal,
      );
      if (!isCurrent()) return;
      setRecords(refreshedRecords);
      setManagerPdfState("completed");
    } catch (error) {
      if (!isCurrent()) return;
      setManagerPdfState("error");
      setManagerError(
        error instanceof Error ? error.message : "Birleşik PDF oluşturulamadı.",
      );
    } finally {
      if (managerPdfControllerRef.current === controller)
        managerPdfControllerRef.current = undefined;
    }
  }
  async function waitForManagerReportPdf(workspaceId: string, projectId: string, jobId: string, signal: AbortSignal, isCurrent: () => boolean): Promise<ProjectExport> {
    for (let attempt = 0; attempt < 45; attempt += 1) {
      await wait(reportPollDelay);
      if (!isCurrent()) throw new DOMException("Aborted", "AbortError");
      const current = await getCombinedManagerReportPdfJob(workspaceId, projectId, jobId, fetch, signal);
      if (!isCurrent()) throw new DOMException("Aborted", "AbortError");
      window.dispatchEvent(new Event("truven:jobs-updated"));
      if (current.state === "FAILED") throw new Error("Birleşik PDF tamamlanamadı. Arka plan işleri panelinden hata kodunu kontrol edin.");
      if (current.state === "COMPLETED" && current.result) return current.result;
    }
    throw new Error("Birleşik PDF arka planda devam ediyor. Sonucu üst çubuktaki arka plan işleri panelinden izleyebilirsiniz.");
  }
  function toggleManagerInsight(id: string) {
    setSelectedManagerInsightIds((current) =>
      current.includes(id)
        ? current.filter((item) => item !== id)
        : current.length < 5
          ? [...current, id]
          : current,
    );
    setPreview(undefined);
    setManagerState("idle");
    setManagerPdfState("idle");
    setManagerError("");
  }
  const downloadHref = (record: ProjectExport) =>
    resolvedProjectId
      ? apiPath(
          `/workspaces/${resolvedWorkspaceId}/projects/${resolvedProjectId}/exports/${record.id}/download`,
        )
      : undefined;
  return (
    <section className="reports reports-hub" aria-labelledby="reports-title">
      <header className="reports-heading">
        <h1 id="reports-title">Raporlar</h1>
        <p className="reports-summary">
          <span aria-hidden="true" />
          {completedRecords.length} hazır çıktı <b>·</b> Son güncelleme{" "}
          {reportDate(records[0]?.createdAt)}
        </p>
      </header>
      <div
        className="reports-tabs"
        role="tablist"
        aria-label="Raporlar görünümü"
      >
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "create"}
          className={activeTab === "create" ? "is-selected" : ""}
          onClick={() => setActiveTab("create")}
        >
          Rapor oluştur
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "library"}
          className={activeTab === "library" ? "is-selected" : ""}
          onClick={() => setActiveTab("library")}
        >
          Rapor kütüphanesi
        </button>
      </div>
      {activeTab === "create" ? (
        <>
          {!hasProject && (
            <p className="reports-context-note">
              Raporları görmek için bir proje seçin.
            </p>
          )}
          {hasProject && records.length === 0 && (
            <p className="reports-context-note">
              Bu proje için henüz indirilebilir çıktı yok. İlk raporu aşağıdaki
              doğrulanmış içgörülerden oluşturabilirsiniz.
            </p>
          )}
          <div className="reports-reference-layout">
            <div className="reports-main-stack">
              <div className="reports-workspace">
                <ol
                  className="report-flow"
                  aria-label="Yönetici raporu oluşturma aşamaları"
                  aria-live="polite"
                >
                  {reportFlow.map((step, index) => {
                    const StepIcon = [ShieldCheck, FileText, Download][index];
                    return (
                      <li key={step.key} className={`is-${step.state}`}>
                        <span className="report-flow-marker" aria-hidden="true">
                          {step.state === "complete" ? (
                            <Check />
                          ) : step.busy ? (
                            <LoaderCircle className="is-spinning" />
                          ) : (
                            <StepIcon />
                          )}
                        </span>
                        <span>
                          <strong>{step.label}</strong>
                          <small>{step.detail}</small>
                        </span>
                      </li>
                    );
                  })}
                </ol>
                <section
                  className="report-builder"
                  aria-labelledby="manager-report-title"
                >
                  <h2 id="manager-report-title">Yönetici raporu hazırla</h2>
                  <p>Doğrulanmış içgörülerden seçerek raporunu oluşturun.</p>
                  {insights.length ? (
                    <>
                      <fieldset className="manager-insight-selection">
                        <legend className="sr-only">
                          Rapora eklenecek içgörüler
                        </legend>
                        {insights.map((insight) => (
                          <label
                            key={insight.id}
                            className={
                              selectedManagerInsightIds.includes(insight.id)
                                ? "is-selected"
                                : ""
                            }
                          >
                            <input
                              type="checkbox"
                              checked={selectedManagerInsightIds.includes(
                                insight.id,
                              )}
                              disabled={
                                managerState === "creating" ||
                                (!selectedManagerInsightIds.includes(
                                  insight.id,
                                ) && selectedManagerInsightIds.length === 5)
                              }
                              onChange={() => toggleManagerInsight(insight.id)}
                            />
                            <ShieldCheck aria-hidden="true" />
                            <span>
                              <strong>{insight.title}</strong>
                              <small>{insight.summary}</small>
                            </span>
                            <em
                              className={confidenceClass(
                                insight.confidence.label,
                              )}
                            >
                              {insight.confidence.label}
                            </em>
                            <ChevronRight aria-hidden="true" />
                          </label>
                        ))}
                      </fieldset>
                      <div className="report-builder-footer">
                        <button
                          className="ui-button report-pdf-action"
                          type="button"
                          disabled={
                            selectedManagerInsightIds.length === 0 ||
                            (!preview
                              ? managerState === "creating"
                              : managerPdfState === "creating")
                          }
                          onClick={() =>
                            void (preview
                              ? createCombinedPdf()
                              : createCombinedDraft())
                          }
                        >
                          {managerState === "creating" || managerPdfState === "creating" ? (
                            <LoaderCircle className="is-spinning" size={21} aria-hidden="true" />
                          ) : preview ? (
                            <Download size={21} aria-hidden="true" />
                          ) : (
                            <FileText size={21} aria-hidden="true" />
                          )}{" "}
                          {!preview
                            ? managerState === "creating"
                              ? "Önizleme hazırlanıyor…"
                              : "Önizlemeyi hazırla"
                            : managerPdfState === "creating"
                              ? "PDF hazırlanıyor…"
                              : "PDF rapor oluştur"}
                        </button>
                        <p>
                          <ShieldCheck size={20} aria-hidden="true" />
                          {managerReportSelectionCopy(
                            selectedManagerInsightIds.length,
                            Boolean(preview),
                          )}
                        </p>
                      </div>
                      <div className="report-secondary-actions">
                        {preview && (
                          <button
                            className="quiet"
                            type="button"
                            disabled={managerState === "creating"}
                            onClick={() => void createCombinedDraft()}
                          >
                            {managerState === "creating"
                              ? "Önizleme hazırlanıyor…"
                              : "Önizlemeyi yenile"}
                          </button>
                        )}
                        <button
                          className="quiet"
                          type="button"
                          disabled={
                            evidenceState === "creating" ||
                            selectedManagerInsightIds.length !== 1 ||
                            !selectedEvidenceInsight
                          }
                          onClick={() => void createEvidenceReport()}
                        >
                          {evidenceState === "creating"
                            ? "Kanıt hazırlanıyor…"
                            : "Kanıt raporu oluştur"}
                        </button>
                      </div>
                      {evidenceError && (
                        <p className="report-error" role="alert">
                          {evidenceError}
                        </p>
                      )}
                      {managerError && (
                        <p className="report-error" role="alert">
                          {managerError}
                        </p>
                      )}
                    </>
                  ) : (
                    <p className="report-empty-copy">
                      Yönetici raporu için önce bu projede doğrulanmış bir
                      içgörü oluşturun.
                    </p>
                  )}
                </section>
                <section className="report-live-preview" aria-live="polite">
                  <header>
                    <h2>Rapor önizlemesi</h2>
                    <span
                      className={
                        managerState === "error"
                          ? "is-error"
                          : managerState === "creating"
                            ? "is-active"
                            : ""
                      }
                    >
                      {managerState === "creating"
                        ? "Hazırlanıyor"
                        : managerState === "error"
                          ? "Tamamlanamadı"
                          : preview
                            ? "Hazır"
                            : "Bekliyor"}
                    </span>
                  </header>
                  <p>
                    Önizleme, seçtiğiniz doğrulanmış içgörülerden hazırlanır.
                  </p>
                  {preview ? (
                    <div className="preview-document">
                      <div className="preview-finding">
                        <Star aria-hidden="true" />
                        <div>
                          <span>Temel bulgu</span>
                          <h3>{preview.title}</h3>
                          <p>{preview.executiveSummary}</p>
                        </div>
                      </div>
                      <dl>
                        <div>
                          <Globe2 aria-hidden="true" />
                          <div>
                            <dt>Kapsam</dt>
                            <dd>
                              {selectedManagerInsights.length} doğrulanmış
                              içgörü · {projectName ?? "Proje"}
                            </dd>
                          </div>
                        </div>
                        <div>
                          <ShieldCheck aria-hidden="true" />
                          <div>
                            <dt>Güven düzeyi</dt>
                            <dd>
                              {selectedManagerInsights
                                .map(
                                  (insight) =>
                                    `${insight.confidence.label} · ${insight.confidence.score}`,
                                )
                                .join(" · ")}
                            </dd>
                          </div>
                        </div>
                        <div>
                          <TriangleAlert aria-hidden="true" />
                          <div>
                            <dt>Sınırlılık</dt>
                            <dd>
                              {preview.limitations[0] ??
                                "Kaydedilmiş sınırlılık yok."}
                            </dd>
                          </div>
                        </div>
                      </dl>
                    </div>
                  ) : (
                    <div className="preview-document preview-empty">
                      <FileText aria-hidden="true" />
                      <p>
                        Raporun içeriğini görmek için önce en az bir içgörü
                        seçip “Önizlemeyi hazırla” düğmesini kullanın.
                      </p>
                    </div>
                  )}
                </section>
              </div>
              <section
                className="report-recent"
                aria-labelledby="recent-reports-title"
              >
                <h2 id="recent-reports-title">Son oluşturulanlar</h2>
                {records.length ? (
                  <div className="report-table-scroll">
                    <table>
                      <thead>
                        <tr>
                          <th>Rapor adı</th>
                          <th>Tür</th>
                          <th>Kapsam</th>
                          <th>Durum</th>
                          <th>Oluşturulma</th>
                          <th>İşlemler</th>
                        </tr>
                      </thead>
                      <tbody>
                        {records.slice(0, 3).map((record) => {
                          const copy = exportRecordCopy(record, projectName);
                          return (
                            <tr key={record.id}>
                              <td>
                                <FileText size={18} aria-hidden="true" />
                                {record.name}
                              </td>
                              <td>{copy.label}</td>
                              <td>{projectName ?? "Proje seçilmedi"}</td>
                              <td>
                                <span
                                  className={`report-state is-${record.state.toLowerCase()}`}
                                >
                                  {record.state === "COMPLETED"
                                    ? "Hazır"
                                    : record.state === "FAILED"
                                      ? "Başarısız"
                                      : "Hazırlanıyor"}
                                </span>
                              </td>
                              <td>{reportDate(record.createdAt)}</td>
                              <td>
                                {record.state === "COMPLETED" &&
                                downloadHref(record) ? (
                                  <a href={downloadHref(record)}>
                                    <Download size={17} aria-hidden="true" />{" "}
                                    İndir
                                  </a>
                                ) : (
                                  "—"
                                )}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="report-recent-empty">
                    Henüz oluşturulmuş rapor yok.
                  </p>
                )}
                {records.length > 3 && (
                  <button
                    type="button"
                    className="report-library-link"
                    onClick={() => setActiveTab("library")}
                  >
                    Tüm raporları görüntüle <ChevronRight aria-hidden="true" />
                  </button>
                )}
              </section>
            </div>
            <aside className="reports-delivery">
              <section>
                <FileSpreadsheet aria-hidden="true" />
                <h2>Temiz veri</h2>
                <p>
                  Önce dosyayı hazırlayın; hazır olduğunda buradan doğrudan
                  indirebilirsiniz.
                </p>
                {cleanVersions.length ? (
                  <>
                    <select
                      aria-label="Temiz veri sürümü"
                      value={selectedVersionId}
                      onChange={(event) =>
                        setSelectedVersionId(event.target.value)
                      }
                    >
                      {cleanVersions.map((version) => (
                        <option key={version.id} value={version.id}>
                          {version.datasetName} · {version.rowCount} kayıt
                        </option>
                      ))}
                    </select>
                    <button
                      className="secondary-action"
                      type="button"
                      disabled={exportState === "creating"}
                      onClick={() => void createExport("CSV")}
                    >
                      <FileText size={20} aria-hidden="true" /> CSV hazırla
                    </button>
                    <button
                      className="secondary-action"
                      type="button"
                      disabled={exportState === "creating"}
                      onClick={() => void createExport("XLSX")}
                    >
                      <FileSpreadsheet size={20} aria-hidden="true" /> Excel
                      hazırla
                    </button>
                    {latestCleanExport && downloadHref(latestCleanExport) && (
                      <a
                        className="secondary-action report-download-ready"
                        href={downloadHref(latestCleanExport)}
                      >
                        <Download size={20} aria-hidden="true" />{" "}
                        {latestCleanExport.exportType === "CSV"
                          ? "CSV indir"
                          : "Excel indir"}
                      </a>
                    )}
                  </>
                ) : (
                  <p>İndirilebilir temiz veri henüz hazır değil.</p>
                )}
                {exportError && (
                  <p className="report-error" role="alert">
                    {exportError}
                  </p>
                )}
                <small>
                  Güncellendi: {reportDate(selectedCleanVersion?.createdAt)}
                </small>
              </section>
              <section>
                <Archive aria-hidden="true" />
                <h2>Tüm proje çıktıları</h2>
                <p>
                  Raporlar, görseller, tablolar ve diğer tüm çıktıları tek
                  dosada indirin.
                </p>
                {zipRecord && downloadHref(zipRecord) ? (
                  <a
                    className="secondary-action"
                    href={downloadHref(zipRecord)}
                  >
                    <Archive size={20} aria-hidden="true" /> ZIP indir
                  </a>
                ) : (
                  <button
                    className="secondary-action"
                    type="button"
                    disabled={
                      packageState === "creating" ||
                      !completedRecords.some(
                        (record) => record.exportType !== "ZIP",
                      )
                    }
                    onClick={() => void createPackage()}
                  >
                    <Archive size={20} aria-hidden="true" />{" "}
                    {packageState === "creating"
                      ? "Paket hazırlanıyor…"
                      : "ZIP paketi oluştur"}
                  </button>
                )}
                {packageMessage && (
                  <p
                    className={
                      packageState === "error"
                        ? "report-error"
                        : "report-success"
                    }
                    role={packageState === "error" ? "alert" : "status"}
                  >
                    {packageMessage}
                  </p>
                )}
                <small>
                  Güncellendi:{" "}
                  {reportDate(zipRecord?.createdAt ?? records[0]?.createdAt)}
                </small>
              </section>
            </aside>
          </div>
        </>
      ) : (
        <section className="report-library" aria-label="Rapor kütüphanesi">
          <header>
            <div>
              <h2>Rapor kütüphanesi</h2>
              <p>Yalnız seçili projede oluşturulan çıktılar burada görünür.</p>
            </div>
            <span>
              {filteredLibraryRecords.length === records.length
                ? `${records.length} çıktı`
                : `${filteredLibraryRecords.length} / ${records.length} çıktı`}
            </span>
          </header>
          {records.length ? (
            <>
              <div className="report-library-tools">
                <label className="report-library-search">
                  <Search size={18} aria-hidden="true" />
                  <span className="sr-only">Raporlarda ara</span>
                  <input
                    type="search"
                    value={libraryQuery}
                    placeholder="Raporlarda ara"
                    onChange={(event) => setLibraryQuery(event.target.value)}
                  />
                </label>
                <label className="report-library-filter">
                  <span>Dosya türü</span>
                  <select
                    value={libraryType}
                    onChange={(event) => setLibraryType(event.target.value)}
                  >
                    <option value="ALL">Tüm türler</option>
                    {libraryTypes.map((type) => (
                      <option key={type} value={type}>
                        {exportFormatLabel(type)}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              {filteredLibraryRecords.length ? (
                <div className="ui-table-scroll">
                  <table className="ui-table">
                    <thead>
                      <tr>
                        <th>Çıktı</th>
                        <th>Biçim</th>
                        <th>Durum</th>
                        <th>Oluşturulma</th>
                        <th>İşlem</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filteredLibraryRecords.map((record) => {
                        const copy = exportRecordCopy(record, projectName);
                        const RecordIcon =
                          record.exportType === "ZIP"
                            ? Archive
                            : record.exportType === "CSV" || record.exportType === "XLSX"
                              ? FileSpreadsheet
                              : FileText;
                        return (
                          <tr key={record.id}>
                            <td className="report-library-name">
                              <RecordIcon size={20} aria-hidden="true" />
                              <span>
                                <strong>{record.name}</strong>
                                <small>{copy.description}</small>
                              </span>
                            </td>
                            <td>
                              <span className="report-format">
                                {exportFormatLabel(record.exportType)}
                              </span>
                            </td>
                            <td>
                              <span
                                className={`report-state is-${record.state.toLowerCase()}`}
                              >
                                {record.state === "COMPLETED"
                                  ? "Hazır"
                                  : record.state === "FAILED"
                                    ? "Başarısız"
                                    : "Hazırlanıyor"}
                              </span>
                            </td>
                            <td>{reportDate(record.createdAt)}</td>
                            <td>
                              {record.state === "COMPLETED" && downloadHref(record) ? (
                                <a
                                  className="report-download-action"
                                  href={downloadHref(record)}
                                  aria-label={`${record.name} çıktısını indir`}
                                >
                                  <Download size={17} aria-hidden="true" /> İndir
                                </a>
                              ) : (
                                <small className="report-download-pending">
                                  Hazır olunca indirilebilir
                                </small>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="report-library-filter-empty">
                  <Search size={22} aria-hidden="true" />
                  <h3>Eşleşen çıktı bulunamadı</h3>
                  <p>Arama ifadesini veya dosya türü filtresini değiştirin.</p>
                  <button
                    type="button"
                    className="secondary-action"
                    onClick={() => {
                      setLibraryQuery("");
                      setLibraryType("ALL");
                    }}
                  >
                    Filtreleri temizle
                  </button>
                </div>
              )}
            </>
          ) : (
            <div className="report-library-empty">
              <FileText size={22} aria-hidden="true" />
              <h2>
                {hasProject
                  ? "Bu proje için henüz indirilebilir çıktı yok"
                  : "Raporları görmek için bir proje seçin"}
              </h2>
              <p>
                {hasProject
                  ? "Rapor oluştur sekmesinden oluşturduğunuz raporlar burada listelenir."
                  : "Şirket seçip bir proje açtıktan sonra o projenin raporları burada görünür."}
              </p>
            </div>
          )}
        </section>
      )}
    </section>
  );
}
