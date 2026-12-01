import { useEffect, useMemo, useRef, useState, type Ref } from "react";
import { ArrowUpRight, Building2, Check, ChevronDown, ChevronRight, ClipboardCheck, Database, FileBarChart, FolderOpen, House, Lightbulb, LineChart, Moon, Plus, RefreshCw, ShieldCheck, Sparkles, Sun, Trash2, Upload, X } from "lucide-react";
import type { ImportSubmission } from "./features/import/importApi";
import { NewAnalysis } from "./features/import/NewAnalysis";
import { DataHub, ReviewQueue } from "./features/review/DataHubReview";
import { Insights } from "./features/insights/InsightWorkspace";
import { Reports } from "./features/reports/Reports";
import { setActiveReportProject } from "./features/reports/reportApi";
import { CompanyDeletionBlockedError, createCompany, createProject, deleteCompany, deleteProject, listCompanies, listProjects, updateProjectStatus, type BlockingProject, type CompanySummary, type ProjectSummary } from "./features/projects/companyApi";
import { ProjectOverview } from "./features/projects/ProjectOverview";
import { clearProjectContext, loadProjectContext, saveProjectContext } from "./features/projects/projectContext";
import { listProjectInsights, type ProjectInsight } from "./features/insights/insightApi";
import { listProjectPendingReviews, type PendingReview } from "./features/review/reviewApi";
import { JobIndicator } from "./features/jobs/JobIndicator";
import { cancelProjectJob, listProjectJobs, retryProjectJob, type ProjectJob, type ProjectQueueSummary } from "./features/jobs/jobApi";
import { jobAgeLabel, stageLabel, type VisibleJob } from "./features/jobs/jobPresentation";
import { applyTheme, initializeTheme, loadThemePreference, saveThemePreference, type Theme } from "./theme";

const LOCAL_WORKSPACE_ID = "00000000-0000-0000-0000-000000000001";
type ProjectRefreshSection = "insights" | "reviews" | "jobs";
const PROJECT_REFRESH_SECTIONS: ProjectRefreshSection[] = ["insights", "reviews", "jobs"];
const PROJECT_REFRESH_RETRY_DELAY_MS = 1200;
const ACTIVE_JOB_POLL_INTERVAL_MS = 5000;
const JOB_REFRESH_BACKOFF_MS = [1200, 5000, 10000, 20000, 30000] as const;
const EMPTY_PROJECT_QUEUE: ProjectQueueSummary = { queuedCount: 0, runningCount: 0 };
const projectRefreshLabel: Record<ProjectRefreshSection, string> = { insights: "İçgörüler", reviews: "Kararlar", jobs: "İş durumu" };

function jobRefreshDelay(failureCount: number) {
  if (failureCount <= 0) return ACTIVE_JOB_POLL_INTERVAL_MS;
  return JOB_REFRESH_BACKOFF_MS[Math.min(failureCount - 1, JOB_REFRESH_BACKOFF_MS.length - 1)];
}

function hasActiveProjectWork(jobs: ProjectJob[], queue: ProjectQueueSummary) {
  return queue.queuedCount > 0 || queue.runningCount > 0 || jobs.some((job) => job.state === "QUEUED" || job.state === "RUNNING");
}

const navigation = [
  { label: "Ana sayfa", help: "Şirketleri, projeleri ve bekleyen işleri görün.", icon: House },
  { label: "Veri ve analiz", help: "Veri ekleyin, kaliteyi inceleyin ve veri eşleştirmelerini yönetin.", icon: Database },
  { label: "İçgörüler", help: "Doğrulanmış bulguları ve kanıtlarını görün.", icon: Lightbulb },
  { label: "Raporlar", help: "Hazır raporları inceleyin ve dışa aktarın.", icon: FileBarChart },
  { label: "Karar bekleyenler", help: "Sizin onayınızı bekleyen belirsiz veya güvenlik açısından hassas kararları yönetin.", icon: ClipboardCheck },
];
const activityLabel = (value: string) => ({ DATASET_IMPORTED: "Son veri yüklendi", INSIGHT_VERIFIED: "Son içgörü doğrulandı", REPORT_CREATED: "Son rapor üretildi", PROJECT_CREATED: "Proje oluşturuldu" }[value] ?? "Son işlem");
function visibleJob(job: ProjectJob): VisibleJob {
  return {
    id: job.id,
    state: job.state,
    stage: stageLabel(job.currentStep),
    elapsed: jobAgeLabel(job.createdAt),
    scope: job.scope,
    ...(job.parentJobId ? { parentJobId: job.parentJobId } : {}),
    ...(job.jobGroupId ? { jobGroupId: job.jobGroupId } : {}),
    checkpointSaved: job.checkpointSaved,
    ...(job.failureCode ? { failureCode: job.failureCode } : {}),
    retryable: job.retryable,
  };
}
type DeletionTarget = { type: "company"; company: CompanySummary } | { type: "project"; project: ProjectSummary };

function modalFocusableElements(container: HTMLElement | null) {
  if (!container) return [];
  return Array.from(container.querySelectorAll<HTMLElement>("button:not([disabled]), a[href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex='-1'])"));
}

type CompanyPanelProps = {
  companies: CompanySummary[];
  selectedCompanyId?: string;
  companyName: string;
  creatingCompany: boolean;
  creationError: string;
  idSuffix: string;
  className?: string;
  panelRef?: Ref<HTMLElement>;
  onCompanyNameChange: (value: string) => void;
  onSelect: (company: CompanySummary) => void;
  onDelete: (company: CompanySummary, trigger: HTMLButtonElement) => void;
  onSubmit: () => void;
};

function CompanyPanel({ companies, selectedCompanyId, companyName, creatingCompany, creationError, idSuffix, className = "", panelRef, onCompanyNameChange, onSelect, onDelete, onSubmit }: CompanyPanelProps) {
  const inputId = `company-name-${idSuffix}`;
  const titleId = `company-panel-title-${idSuffix}`;
  const errorId = `company-create-error-${idSuffix}`;
  const errorRef = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    const isMobile = typeof window.matchMedia === "function" && window.matchMedia("(max-width: 767px)").matches;
    if (creationError && isMobile === (idSuffix === "mobile")) errorRef.current?.focus();
  }, [creationError, idSuffix]);
  return <section ref={panelRef} id={`company-panel-${idSuffix}`} className={`company-panel ${className}`.trim()} role="dialog" aria-labelledby={titleId}>
    <strong id={titleId}>Şirketler</strong>
    <p>Çalışacağınız şirketi seçin. Farklı bir kurumun verisini analiz etmek için yeni şirket ekleyin.</p>
    <div className="company-options">{companies.map((company) => <div className="company-option" key={company.id}>
      <button type="button" disabled={creatingCompany} className={selectedCompanyId === company.id ? "selected" : ""} onClick={() => onSelect(company)}>{company.name}<small>{company.projectCount} proje</small></button>
      <button className="company-delete-trigger" type="button" disabled={creatingCompany} aria-label={`${company.name} şirketini sil`} title="Şirketi kalıcı olarak sil" onClick={(event) => onDelete(company, event.currentTarget)}><Trash2 size={15} aria-hidden="true" /></button>
    </div>)}</div>
    <form aria-label="Yeni şirket" aria-busy={creatingCompany} aria-describedby={creationError ? errorId : undefined} onSubmit={(event) => { event.preventDefault(); onSubmit(); }}>
      {creationError && <p ref={errorRef} id={errorId} className="company-create-error" role="alert" tabIndex={-1}>{creationError}</p>}
      <label htmlFor={inputId}>Yeni şirket</label>
      <input id={inputId} maxLength={200} required disabled={creatingCompany} value={companyName} onChange={(event) => onCompanyNameChange(event.target.value)} placeholder="Örn. İş Bankası"/>
      <button className="secondary-action" disabled={creatingCompany || !companyName.trim()} type="submit">{creatingCompany ? "Ekleniyor…" : "Şirket ekle"}</button>
    </form>
  </section>;
}

type ProjectListStatus = "idle" | "loading" | "loaded" | "error";

function ProjectListNotice({ status, onRetry, inMenu = false, announce = true }: { status: ProjectListStatus; onRetry: () => void; inMenu?: boolean; announce?: boolean }) {
  if (status === "loading") return <p className="project-list-status" role={announce ? "status" : undefined}>Projeler yükleniyor…</p>;
  if (status !== "error") return null;
  return <div className="project-list-notice"><p role={announce ? "alert" : undefined}>Projeler yüklenemedi. Bağlantınızı kontrol edip tekrar deneyin.</p><button className="text-button" type="button" role={inMenu ? "menuitem" : undefined} onClick={onRetry}>Projeleri yeniden yükle</button></div>;
}

export default function App() {
  const [theme, setTheme] = useState<Theme>(() => initializeTheme());
  const [active, setActive] = useState("Ana sayfa");
  const [activeDatasetId, setActiveDatasetId] = useState<string>();
  const [activeDatasetVersionId, setActiveDatasetVersionId] = useState<string>();
  const [activeDatasetName, setActiveDatasetName] = useState<string>();
  const [companies, setCompanies] = useState<CompanySummary[]>([]);
  const [companiesError, setCompaniesError] = useState("");
  const [companiesLoading, setCompaniesLoading] = useState(true);
  const [selectedCompany, setSelectedCompany] = useState<CompanySummary>();
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [projectListStatus, setProjectListStatus] = useState<ProjectListStatus>("idle");
  const [projectListRevision, setProjectListRevision] = useState(0);
  const [projectStatusPending, setProjectStatusPending] = useState<Set<string>>(() => new Set());
  const [projectStatusErrors, setProjectStatusErrors] = useState<Record<string, string>>({});
  const projectStatusPendingRef = useRef(new Set<string>());
  const [selectedProject, setSelectedProject] = useState<ProjectSummary>();
  const projectInsightsController = useMemo(() => new AbortController(), [selectedProject]);
  const projectReviewsController = useMemo(() => new AbortController(), [selectedProject]);
  const [companyName, setCompanyName] = useState("");
  const [creatingCompany, setCreatingCompany] = useState(false);
  const [companyPanelOpen, setCompanyPanelOpen] = useState(false);
  const [companyCreationError, setCompanyCreationError] = useState("");
  const companyCreationPendingRef = useRef(false);
  const companyCreationContextRef = useRef({ companyId: selectedCompany?.id, panelOpen: companyPanelOpen });
  companyCreationContextRef.current = { companyId: selectedCompany?.id, panelOpen: companyPanelOpen };
  const [projectSelectorOpen, setProjectSelectorOpen] = useState(false);
  const [projectName, setProjectName] = useState("");
  const [projectObjective, setProjectObjective] = useState("");
  const [projectFormOpen, setProjectFormOpen] = useState(false);
  const [creatingProject, setCreatingProject] = useState(false);
  const [projectCreationError, setProjectCreationError] = useState("");
  const projectCreationPendingRef = useRef(false);
  const projectCreationErrorRef = useRef<HTMLParagraphElement>(null);
  const projectCreationContextRef = useRef({ companyId: selectedCompany?.id, formOpen: projectFormOpen });
  projectCreationContextRef.current = { companyId: selectedCompany?.id, formOpen: projectFormOpen };
  const [showArchived, setShowArchived] = useState(false);
  const [projectSearch, setProjectSearch] = useState("");
  const [projectInsights, setProjectInsights] = useState<ProjectInsight[]>([]);
  const [pendingReviews, setPendingReviews] = useState<PendingReview[]>([]);
  const [projectJobs, setProjectJobs] = useState<ProjectJob[]>([]);
  const [projectQueue, setProjectQueue] = useState<ProjectQueueSummary>(EMPTY_PROJECT_QUEUE);
  const [projectRefreshFailures, setProjectRefreshFailures] = useState<ProjectRefreshSection[]>([]);
  const [projectRefreshRetrying, setProjectRefreshRetrying] = useState(false);
  const [jobRefreshFailureCount, setJobRefreshFailureCount] = useState(0);
  const [deletionTarget, setDeletionTarget] = useState<DeletionTarget>();
  const [deletionConfirmation, setDeletionConfirmation] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [deletionError, setDeletionError] = useState("");
  const [deletionBlockingProjects, setDeletionBlockingProjects] = useState<BlockingProject[]>([]);
  const [deletionBlockingProjectCount, setDeletionBlockingProjectCount] = useState(0);
  const [openingBlockingProjectId, setOpeningBlockingProjectId] = useState<string>();
  const [jobDrawerOpenRequest, setJobDrawerOpenRequest] = useState<{ projectId: string; token: number }>();
  const desktopCompanyTriggerRef = useRef<HTMLButtonElement>(null);
  const mobileCompanyTriggerRef = useRef<HTMLButtonElement>(null);
  const sidebarCompanyPanelRef = useRef<HTMLElement>(null);
  const mobileCompanyPanelRef = useRef<HTMLElement>(null);
  const companyPanelReturnRef = useRef<HTMLButtonElement | null>(null);
  const projectSelectorTriggerRef = useRef<HTMLButtonElement>(null);
  const projectSelectorMenuRef = useRef<HTMLElement>(null);
  const projectListTitleRef = useRef<HTMLHeadingElement>(null);
  const deletionDialogRef = useRef<HTMLElement>(null);
  const deletionInputRef = useRef<HTMLInputElement>(null);
  const deletionReturnRef = useRef<{ trigger: HTMLElement | null; targetType: DeletionTarget["type"] } | undefined>(undefined);
  const deletionOpenRef = useRef(false);
  const selectedProjectIdRef = useRef<string | undefined>(undefined);
  const selectedCompanyIdRef = useRef<string | undefined>(undefined);
  const projectRefreshRef = useRef<(sections?: ProjectRefreshSection[], userInitiated?: boolean) => void>(() => undefined);
  const projectJobActionsRef = useRef(new Map<string, Promise<void>>());
  selectedProjectIdRef.current = selectedProject?.id;
  selectedCompanyIdRef.current = selectedCompany?.id;

  useEffect(() => { setProjectCreationError(""); }, [selectedCompany?.id, projectFormOpen]);
  useEffect(() => { setCompanyCreationError(""); }, [selectedCompany?.id, companyPanelOpen]);
  useEffect(() => { setProjectStatusErrors({}); }, [selectedCompany?.id]);
  useEffect(() => { if (projectCreationError) projectCreationErrorRef.current?.focus(); }, [projectCreationError]);

  useEffect(() => {
    applyTheme(theme);
  }, [theme]);

  useEffect(() => {
    if (loadThemePreference() || typeof window.matchMedia !== "function") return;
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const followSystemTheme = (event: MediaQueryListEvent) => setTheme(event.matches ? "dark" : "light");
    media.addEventListener("change", followSystemTheme);
    return () => media.removeEventListener("change", followSystemTheme);
  }, []);

  useEffect(() => {
    if (!deletionTarget) {
      if (!deletionOpenRef.current) return;
      deletionOpenRef.current = false;
      const returnTarget = deletionReturnRef.current;
      const trigger = returnTarget?.trigger;
      if (trigger?.isConnected) {
        trigger.focus();
      } else {
        const isMobile = typeof window.matchMedia === "function" && window.matchMedia("(max-width: 767px)").matches;
        const fallbackSelector = returnTarget?.targetType === "company"
          ? isMobile ? ".mobile-company-trigger" : ".workspace-switch"
          : ".project-selector-trigger";
        document.querySelector<HTMLButtonElement>(fallbackSelector)?.focus();
      }
      deletionReturnRef.current = undefined;
      return;
    }

    deletionOpenRef.current = true;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    (deletionInputRef.current ?? modalFocusableElements(deletionDialogRef.current)[0] ?? deletionDialogRef.current)?.focus();
    return () => {
      document.body.style.overflow = previousOverflow;
    };
  }, [deletionTarget]);

  useEffect(() => {
    if (!deletionTarget) return;
    const dialog = deletionDialogRef.current;

    function handleDeletionKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        closeDeletion();
        return;
      }
      if (event.key !== "Tab" || !dialog) return;

      const controls = modalFocusableElements(dialog);
      if (!controls.length) {
        event.preventDefault();
        dialog.focus();
        return;
      }
      const activeIndex = controls.indexOf(document.activeElement as HTMLElement);
      if (activeIndex === -1) {
        event.preventDefault();
        (event.shiftKey ? controls[controls.length - 1] : controls[0])?.focus();
      } else if (!event.shiftKey && activeIndex === controls.length - 1) {
        event.preventDefault();
        controls[0].focus();
      } else if (event.shiftKey && activeIndex === 0) {
        event.preventDefault();
        controls[controls.length - 1]?.focus();
      }
    }

    document.addEventListener("keydown", handleDeletionKeyDown);
    return () => document.removeEventListener("keydown", handleDeletionKeyDown);
  }, [deletionTarget, deleting, openingBlockingProjectId]);

  useEffect(() => {
    if (!projectSelectorOpen) return;
    const trigger = projectSelectorTriggerRef.current;
    const menu = projectSelectorMenuRef.current;
    const menuItems = () => Array.from(menu?.querySelectorAll<HTMLButtonElement>('[role="menuitem"]:not([disabled])') ?? []);
    menuItems()[0]?.focus();

    function handleProjectMenuKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        setProjectSelectorOpen(false);
        trigger?.focus();
        return;
      }
      if (!menu?.contains(event.target as Node) || !["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) return;

      const items = menuItems();
      if (!items.length) return;
      event.preventDefault();
      const activeIndex = items.indexOf(document.activeElement as HTMLButtonElement);
      if (event.key === "Home") {
        items[0].focus();
      } else if (event.key === "End") {
        items[items.length - 1].focus();
      } else if (event.key === "ArrowDown") {
        items[activeIndex < 0 || activeIndex === items.length - 1 ? 0 : activeIndex + 1].focus();
      } else {
        items[activeIndex <= 0 ? items.length - 1 : activeIndex - 1].focus();
      }
    }

    function handleProjectMenuPointerDown(event: PointerEvent) {
      const target = event.target as Node;
      if (menu?.contains(target) || trigger?.contains(target)) return;
      setProjectSelectorOpen(false);
    }

    document.addEventListener("keydown", handleProjectMenuKeyDown);
    document.addEventListener("pointerdown", handleProjectMenuPointerDown);
    return () => {
      document.removeEventListener("keydown", handleProjectMenuKeyDown);
      document.removeEventListener("pointerdown", handleProjectMenuPointerDown);
    };
  }, [projectSelectorOpen]);

  useEffect(() => {
    if (!companyPanelOpen) return;
    const isMobile = typeof window.matchMedia === "function" && window.matchMedia("(max-width: 767px)").matches;
    const panel = isMobile ? mobileCompanyPanelRef.current : sidebarCompanyPanelRef.current;
    const defaultTrigger = isMobile ? mobileCompanyTriggerRef.current : desktopCompanyTriggerRef.current;
    modalFocusableElements(panel)[0]?.focus();

    function handleCompanyPanelKeyDown(event: KeyboardEvent) {
      if (event.key !== "Escape" || deletionOpenRef.current) return;
      event.preventDefault();
      setCompanyPanelOpen(false);
      const returnTarget = companyPanelReturnRef.current;
      (returnTarget?.isConnected ? returnTarget : defaultTrigger)?.focus();
    }

    function handleCompanyPanelPointerDown(event: PointerEvent) {
      if (deletionOpenRef.current) return;
      const target = event.target as Node;
      if (panel?.contains(target) || desktopCompanyTriggerRef.current?.contains(target) || mobileCompanyTriggerRef.current?.contains(target)) return;
      setCompanyPanelOpen(false);
    }

    document.addEventListener("keydown", handleCompanyPanelKeyDown);
    document.addEventListener("pointerdown", handleCompanyPanelPointerDown);
    return () => {
      document.removeEventListener("keydown", handleCompanyPanelKeyDown);
      document.removeEventListener("pointerdown", handleCompanyPanelPointerDown);
    };
  }, [companyPanelOpen]);

  function toggleCompanyPanel(trigger: HTMLButtonElement) {
    companyPanelReturnRef.current = trigger;
    setProjectSelectorOpen(false);
    setCompanyPanelOpen((open) => !open);
  }

  function openCompanyPanelFromProjectMenu() {
    const isMobile = typeof window.matchMedia === "function" && window.matchMedia("(max-width: 767px)").matches;
    companyPanelReturnRef.current = isMobile ? mobileCompanyTriggerRef.current : desktopCompanyTriggerRef.current;
    setProjectSelectorOpen(false);
    setCompanyPanelOpen(true);
  }

  function toggleTheme() {
    const nextTheme = theme === "dark" ? "light" : "dark";
    setTheme(nextTheme);
    saveThemePreference(nextTheme);
  }

  async function loadCompanies() {
    setCompaniesLoading(true);
    setCompaniesError("");
    try {
      setCompanies(await listCompanies(LOCAL_WORKSPACE_ID));
    } catch {
      setCompaniesError("Şirketler şu anda yüklenemedi. Lütfen bağlantınızı kontrol edip tekrar deneyin.");
    } finally {
      setCompaniesLoading(false);
    }
  }

  useEffect(() => { void loadCompanies(); }, []);

  useEffect(() => {
    const stored = loadProjectContext();
    if (!selectedCompany && stored) setSelectedCompany(companies.find((company) => company.id === stored.companyId));
  }, [companies, selectedCompany]);

  useEffect(() => {
    const controller = new AbortController();
    setProjects([]);
    setProjectListStatus(selectedCompany ? "loading" : "idle");
    if (!selectedCompany) return () => controller.abort();
    listProjects(LOCAL_WORKSPACE_ID, selectedCompany.id, fetch, controller.signal)
      .then((items) => {
        if (!controller.signal.aborted) {
          setProjects(items);
          setProjectListStatus("loaded");
        }
      })
      .catch(() => { if (!controller.signal.aborted) setProjectListStatus("error"); });
    return () => controller.abort();
  }, [selectedCompany, projectListRevision]);

  function retryProjectList(inMenu = false) {
    if (projectListStatus === "loading") return;
    setProjectListRevision((revision) => revision + 1);
    (inMenu ? projectSelectorMenuRef.current : projectListTitleRef.current)?.focus();
  }

  useEffect(() => {
    const stored = loadProjectContext();
    if (!selectedProject && stored && selectedCompany?.id === stored.companyId) setSelectedProject(projects.find((project) => project.id === stored.projectId));
  }, [projects, selectedCompany, selectedProject]);

  useEffect(() => { setActiveReportProject(selectedProject?.id); }, [selectedProject]);
  useEffect(() => { if (selectedCompany && selectedProject) saveProjectContext({ companyId: selectedCompany.id, projectId: selectedProject.id }); }, [selectedCompany, selectedProject]);
  useEffect(() => {
    let cancelled = false;
    const projectJobsController = new AbortController();
    let hadProcessingJobs = false;
    const refreshSequences: Record<ProjectRefreshSection, number> = { insights: 0, reviews: 0, jobs: 0 };
    let silentRetryTimer: number | undefined;
    const pendingFailureSections = new Set<ProjectRefreshSection>();
    const visibleFailureSections = new Set<ProjectRefreshSection>();
    const queuedSilentRetrySections = new Set<ProjectRefreshSection>();
    setProjectRefreshFailures([]);
    setProjectRefreshRetrying(false);
    setJobRefreshFailureCount(0);
    if (!selectedProject) { setProjectInsights([]); setPendingReviews([]); setProjectJobs([]); setProjectQueue(EMPTY_PROJECT_QUEUE); projectRefreshRef.current = () => undefined; return () => { cancelled = true; projectInsightsController.abort(); projectReviewsController.abort(); projectJobsController.abort(); }; }
    setProjectInsights([]);
    setPendingReviews([]);
    setProjectJobs([]);
    setProjectQueue(EMPTY_PROJECT_QUEUE);
    const refresh = (sections: ProjectRefreshSection[] = PROJECT_REFRESH_SECTIONS, userInitiated = false) => {
      if (cancelled) return;
      const requested = new Set(sections);
      const requestSequences: Partial<Record<ProjectRefreshSection, number>> = {};
      requested.forEach((section) => {
        requestSequences[section] = ++refreshSequences[section];
      });
      if (userInitiated) setProjectRefreshRetrying(true);
      void Promise.allSettled([
        requested.has("insights") ? listProjectInsights(LOCAL_WORKSPACE_ID, selectedProject.id, fetch, projectInsightsController.signal) : Promise.resolve(undefined),
        requested.has("reviews") ? listProjectPendingReviews(LOCAL_WORKSPACE_ID, selectedProject.id, fetch, projectReviewsController.signal) : Promise.resolve(undefined),
        requested.has("jobs") ? listProjectJobs(LOCAL_WORKSPACE_ID, selectedProject.id, fetch, projectJobsController.signal) : Promise.resolve(undefined),
      ]).then(([insights, reviews, jobs]) => {
        if (cancelled) return;
        if (userInitiated) setProjectRefreshRetrying(false);
        const currentSections = new Set([...requested].filter((section) => requestSequences[section] === refreshSequences[section]));
        if (currentSections.size === 0) return;
        const results = { insights, reviews, jobs };
        currentSections.forEach((section) => {
          if (results[section].status === "fulfilled") {
            pendingFailureSections.delete(section);
            visibleFailureSections.delete(section);
            queuedSilentRetrySections.delete(section);
          } else if (userInitiated || pendingFailureSections.has(section) || visibleFailureSections.has(section)) {
            pendingFailureSections.delete(section);
            visibleFailureSections.add(section);
            queuedSilentRetrySections.delete(section);
          } else {
            pendingFailureSections.add(section);
            if (section !== "jobs") queuedSilentRetrySections.add(section);
          }
        });
        if (currentSections.has("insights") && insights.status === "fulfilled" && insights.value) setProjectInsights(insights.value);
        if (currentSections.has("reviews") && reviews.status === "fulfilled" && reviews.value) setPendingReviews(reviews.value);
        if (currentSections.has("jobs") && jobs.status === "fulfilled" && jobs.value) {
          const wasProcessing = hadProcessingJobs;
          hadProcessingJobs = hasActiveProjectWork(jobs.value.items, jobs.value.queue);
          setJobRefreshFailureCount(0);
          setProjectJobs(jobs.value.items);
          setProjectQueue(jobs.value.queue);
          if (wasProcessing && !hadProcessingJobs && requested.size === 1) refresh(["insights", "reviews"]);
        } else if (currentSections.has("jobs") && jobs.status === "rejected") {
          setJobRefreshFailureCount((count) => count + 1);
        }
        setProjectRefreshFailures(PROJECT_REFRESH_SECTIONS.filter((section) => visibleFailureSections.has(section)));
        if (queuedSilentRetrySections.size > 0) {
          if (silentRetryTimer !== undefined) window.clearTimeout(silentRetryTimer);
          silentRetryTimer = window.setTimeout(() => {
            silentRetryTimer = undefined;
            const retrySections = PROJECT_REFRESH_SECTIONS.filter((section) => queuedSilentRetrySections.has(section));
            queuedSilentRetrySections.clear();
            if (retrySections.length > 0) refresh(retrySections);
          }, PROJECT_REFRESH_RETRY_DELAY_MS);
        }
      });
    };
    projectRefreshRef.current = refresh;
    refresh();
    const refreshAll = () => refresh();
    window.addEventListener("truven:jobs-updated", refreshAll);
    return () => { cancelled = true; projectInsightsController.abort(); projectReviewsController.abort(); projectJobsController.abort(); if (silentRetryTimer !== undefined) window.clearTimeout(silentRetryTimer); window.removeEventListener("truven:jobs-updated", refreshAll); };
  }, [selectedProject, projectInsightsController, projectReviewsController]);

  useEffect(() => {
    const hasProcessingJobs = hasActiveProjectWork(projectJobs, projectQueue);
    if (!selectedProject || (!hasProcessingJobs && jobRefreshFailureCount === 0)) return;
    let pollTimer: number | undefined;
    const canRefresh = () => document.visibilityState === "visible" && navigator.onLine !== false;
    const clearPoll = () => {
      if (pollTimer !== undefined) window.clearTimeout(pollTimer);
      pollTimer = undefined;
    };
    const refreshJobs = () => {
      clearPoll();
      if (canRefresh()) projectRefreshRef.current(["jobs"]);
    };
    const handleVisibilityChange = () => {
      clearPoll();
      if (canRefresh()) refreshJobs();
    };
    const handleOffline = () => clearPoll();
    if (canRefresh()) pollTimer = window.setTimeout(refreshJobs, jobRefreshDelay(jobRefreshFailureCount));
    document.addEventListener("visibilitychange", handleVisibilityChange);
    window.addEventListener("online", refreshJobs);
    window.addEventListener("offline", handleOffline);
    return () => {
      clearPoll();
      document.removeEventListener("visibilitychange", handleVisibilityChange);
      window.removeEventListener("online", refreshJobs);
      window.removeEventListener("offline", handleOffline);
    };
  }, [selectedProject, projectJobs, projectQueue.queuedCount, projectQueue.runningCount, jobRefreshFailureCount]);

  function retryProjectRefresh(sections: ProjectRefreshSection[]) {
    projectRefreshRef.current(sections, true);
  }

  function registerImportedDataset(result: ImportSubmission) {
    setActiveDatasetId(result.datasetId);
    setActiveDatasetVersionId(result.datasetVersionId);
    setActiveDatasetName(result.datasetName);
  }

  async function runSelectedProjectJobAction(jobId: string, command: (projectId: string) => Promise<unknown>) {
    if (!selectedProject) return;
    const projectId = selectedProject.id;
    const actionKey = `${projectId}:${jobId}`;
    const pendingAction = projectJobActionsRef.current.get(actionKey);
    if (pendingAction) return pendingAction;
    const action = (async () => {
      await command(projectId);
      if (selectedProjectIdRef.current === projectId) projectRefreshRef.current(["jobs"]);
    })();
    projectJobActionsRef.current.set(actionKey, action);
    try {
      await action;
    } finally {
      if (projectJobActionsRef.current.get(actionKey) === action) projectJobActionsRef.current.delete(actionKey);
    }
  }

  async function cancelSelectedProjectJob(jobId: string) {
    await runSelectedProjectJobAction(jobId, (projectId) => cancelProjectJob(LOCAL_WORKSPACE_ID, projectId, jobId));
  }

  async function retrySelectedProjectJob(jobId: string) {
    await runSelectedProjectJobAction(jobId, (projectId) => retryProjectJob(LOCAL_WORKSPACE_ID, projectId, jobId));
  }

  async function addCompany() {
    const name = companyName.trim();
    if (!name || companyCreationPendingRef.current) return;
    const companyId = selectedCompany?.id;
    companyCreationPendingRef.current = true;
    setCompanyCreationError("");
    setCreatingCompany(true);
    try {
      const company = await createCompany(LOCAL_WORKSPACE_ID, name);
      setCompanies((current) => [...current, company]);
      setCompanyName("");
      if (!companyCreationContextRef.current.panelOpen || companyCreationContextRef.current.companyId !== companyId) return;
      setSelectedCompany(company);
      setSelectedProject(undefined);
      clearProjectContext();
      setActiveDatasetId(undefined);
      setActiveDatasetVersionId(undefined);
      setActiveDatasetName(undefined);
      setProjectFormOpen(false);
      setActive("Ana sayfa");
      setCompanyPanelOpen(false);
    } catch {
      if (companyCreationContextRef.current.panelOpen && companyCreationContextRef.current.companyId === companyId) {
        setCompanyCreationError("Şirket eklenemedi. Yazdığınız ad korundu. Lütfen tekrar deneyin.");
      }
    } finally {
      companyCreationPendingRef.current = false;
      setCreatingCompany(false);
    }
  }

  async function addProject() {
    const name = projectName.trim();
    if (!selectedCompany || !name || projectCreationPendingRef.current) return;
    const companyId = selectedCompany.id;
    projectCreationPendingRef.current = true;
    setProjectCreationError("");
    setCreatingProject(true);
    try {
      const project = await createProject(LOCAL_WORKSPACE_ID, companyId, name, projectObjective.trim());
      setCompanies((current) => current.map((company) => company.id === companyId ? { ...company, projectCount: company.projectCount + 1 } : company));
      if (projectCreationContextRef.current.companyId !== companyId) return;
      setProjects((current) => [...current, project]);
      if (!projectCreationContextRef.current.formOpen) return;
      setSelectedProject(project);
      setActiveDatasetId(undefined);
      setActiveDatasetVersionId(undefined);
      setActiveDatasetName(undefined);
      setProjectName("");
      setProjectObjective("");
      setProjectFormOpen(false);
      setActive("Veri ve analiz");
    } catch {
      if (projectCreationContextRef.current.companyId === companyId && projectCreationContextRef.current.formOpen) {
        setProjectCreationError("Proje oluşturulamadı. Bilgileriniz korundu. Lütfen tekrar deneyin.");
      }
    } finally {
      projectCreationPendingRef.current = false;
      setCreatingProject(false);
    }
  }

  function openProjectSetup() {
    if (selectedCompany && !projectCreationPendingRef.current) {
      setProjectFormOpen(true);
      setProjectSelectorOpen(false);
      setActive("Ana sayfa");
    }
  }

  function selectCompany(company: CompanySummary) {
    setSelectedCompany(company);
    setSelectedProject(undefined);
    clearProjectContext();
    setActiveDatasetId(undefined);
    setActiveDatasetVersionId(undefined);
    setActiveDatasetName(undefined);
    setProjectFormOpen(false);
    setCompanyPanelOpen(false);
    setProjectSelectorOpen(false);
  }

  function selectProject(project: ProjectSummary) {
    setSelectedProject(project);
    setActiveDatasetId(undefined);
    setActiveDatasetVersionId(undefined);
    setActiveDatasetName(undefined);
    setProjectFormOpen(false);
    setProjectSelectorOpen(false);
    setActive("Ana sayfa");
  }

  async function archiveProject(project: ProjectSummary) {
    const companyId = selectedCompany?.id;
    if (!companyId || projectStatusPendingRef.current.has(project.id)) return;
    projectStatusPendingRef.current.add(project.id);
    setProjectStatusPending(new Set(projectStatusPendingRef.current));
    setProjectStatusErrors((current) => { const next = { ...current }; delete next[project.id]; return next; });
    try {
      const updated = await updateProjectStatus(LOCAL_WORKSPACE_ID, project.id, project.status === "ARCHIVED" ? "ACTIVE" : "ARCHIVED");
      if (selectedCompanyIdRef.current !== companyId) return;
      setProjects((current) => current.map((item) => item.id === updated.id ? updated : item));
      if (updated.status === "ARCHIVED" && selectedProjectIdRef.current === updated.id) {
        setSelectedProject(undefined);
        setActiveDatasetId(undefined);
        setActiveDatasetVersionId(undefined);
        setActiveDatasetName(undefined);
        clearProjectContext();
        setActive("Ana sayfa");
      }
    } catch {
      if (selectedCompanyIdRef.current === companyId) {
        setProjectStatusErrors((current) => ({ ...current, [project.id]: project.status === "ARCHIVED"
          ? "Proje arşivden çıkarılamadı. “Geri al” düğmesiyle tekrar deneyin."
          : "Proje arşivlenemedi. “Arşivle” düğmesiyle tekrar deneyin." }));
      }
    } finally {
      projectStatusPendingRef.current.delete(project.id);
      setProjectStatusPending(new Set(projectStatusPendingRef.current));
    }
  }

  function openDeletion(target: DeletionTarget, trigger?: HTMLElement) {
    deletionReturnRef.current = { trigger: trigger ?? (document.activeElement instanceof HTMLElement ? document.activeElement : null), targetType: target.type };
    setDeletionTarget(target);
    setDeletionConfirmation("");
    setDeletionError("");
    setDeletionBlockingProjects([]);
    setDeletionBlockingProjectCount(0);
  }

  function closeDeletion() {
    if (deleting || openingBlockingProjectId) return;
    setDeletionTarget(undefined);
    setDeletionConfirmation("");
    setDeletionError("");
    setDeletionBlockingProjects([]);
    setDeletionBlockingProjectCount(0);
  }

  async function openBlockingProject(blockingProject: BlockingProject) {
    if (deletionTarget?.type !== "company" || openingBlockingProjectId) return;
    const company = deletionTarget.company;
    setOpeningBlockingProjectId(blockingProject.id);
    setDeletionError("");
    try {
      const companyProjects = await listProjects(LOCAL_WORKSPACE_ID, company.id);
      const project = companyProjects.find((item) => item.id === blockingProject.id);
      if (!project) throw new Error("Açık işi olan proje artık bulunamıyor. Şirket listesini yenileyip tekrar deneyin.");
      setSelectedCompany(company);
      setProjects(companyProjects);
      selectProject(project);
      setCompanyPanelOpen(false);
      setDeletionTarget(undefined);
      setDeletionConfirmation("");
      setDeletionError("");
      setDeletionBlockingProjects([]);
      setDeletionBlockingProjectCount(0);
      setJobDrawerOpenRequest((current) => ({ projectId: project.id, token: (current?.token ?? 0) + 1 }));
    } catch (reason) {
      setDeletionError(reason instanceof Error ? reason.message : "Proje işleri açılamadı. Lütfen tekrar deneyin.");
    } finally {
      setOpeningBlockingProjectId(undefined);
    }
  }

  async function confirmDeletion() {
    if (!deletionTarget) return;
    const targetName = deletionTarget.type === "company" ? deletionTarget.company.name : deletionTarget.project.name;
    if (deletionConfirmation.trim() !== targetName) return;
    setDeleting(true);
    setDeletionError("");
    try {
      if (deletionTarget.type === "company") {
        const company = deletionTarget.company;
        await deleteCompany(LOCAL_WORKSPACE_ID, company.id);
        setCompanies((current) => current.filter((item) => item.id !== company.id));
        if (selectedCompany?.id === company.id) {
          setSelectedCompany(undefined);
          setSelectedProject(undefined);
          setProjects([]);
          setProjectInsights([]);
          setPendingReviews([]);
          setActiveDatasetId(undefined);
          setActiveDatasetVersionId(undefined);
          setActiveDatasetName(undefined);
          setProjectFormOpen(false);
          clearProjectContext();
          setActive("Ana sayfa");
        }
      } else {
        const project = deletionTarget.project;
        await deleteProject(LOCAL_WORKSPACE_ID, project.id);
        setProjects((current) => current.filter((item) => item.id !== project.id));
        setCompanies((current) => current.map((company) => company.id === selectedCompany?.id ? { ...company, projectCount: Math.max(0, company.projectCount - 1) } : company));
        if (selectedProject?.id === project.id) {
          setSelectedProject(undefined);
          setProjectInsights([]);
          setPendingReviews([]);
          setActiveDatasetId(undefined);
          setActiveDatasetVersionId(undefined);
          setActiveDatasetName(undefined);
          clearProjectContext();
          setActive("Ana sayfa");
        }
      }
      setDeletionTarget(undefined);
      setDeletionConfirmation("");
      setDeletionError("");
      setDeletionBlockingProjects([]);
      setDeletionBlockingProjectCount(0);
    } catch (reason) {
      if (reason instanceof CompanyDeletionBlockedError) {
        setDeletionBlockingProjects(reason.blockingProjects);
        setDeletionBlockingProjectCount(reason.blockingProjectCount);
      } else {
        setDeletionBlockingProjects([]);
        setDeletionBlockingProjectCount(0);
      }
      setDeletionError(reason instanceof Error ? reason.message : "Silme işlemi tamamlanamadı. Lütfen tekrar deneyin.");
    } finally {
      setDeleting(false);
    }
  }

  const topbarProjectRefreshFailures = active === "Ana sayfa" && selectedProject
    ? projectRefreshFailures.filter((section) => section === "jobs")
    : projectRefreshFailures;

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Sparkles size={18} /></div><span>truven</span></div>
      <button ref={desktopCompanyTriggerRef} type="button" className="workspace-switch" aria-haspopup="dialog" aria-expanded={companyPanelOpen} aria-controls={companyPanelOpen ? "company-panel-sidebar" : undefined} onClick={(event) => toggleCompanyPanel(event.currentTarget)}><span className="workspace-dot" /> {selectedCompany?.name ?? "Şirketler"} <ChevronRight size={15}/></button>
      {companyPanelOpen && <CompanyPanel panelRef={sidebarCompanyPanelRef} companies={companies} selectedCompanyId={selectedCompany?.id} companyName={companyName} creatingCompany={creatingCompany} creationError={companyCreationError} idSuffix="sidebar" onCompanyNameChange={setCompanyName} onSelect={selectCompany} onDelete={(company, trigger) => openDeletion({ type: "company", company }, trigger)} onSubmit={() => void addCompany()} />}
      <nav aria-label="Ana navigasyon">{navigation.map(item => { const Icon = item.icon; return <button key={item.label} className={active === item.label ? "nav-item active" : "nav-item"} data-tooltip={item.help} aria-describedby={`tip-${item.label}`} onClick={() => setActive(item.label)}><Icon size={17} aria-hidden="true"/><span>{item.label}</span><span id={`tip-${item.label}`} className="sr-only">{item.help}</span></button>; })}</nav>
      <div className="sidebar-bottom"><ShieldCheck size={16}/><span>Verileriniz koruma altında</span></div>
    </aside>
    <main className="main-content">
      <header className="topbar"><div><p className="crumb">{selectedCompany?.name ?? "Şirket seçin"} <span>/</span> {selectedProject?.name ?? "Proje seçin"}</p>{!(active === "Ana sayfa" && selectedProject) && active !== "Veri ve analiz" && active !== "Raporlar" && <h1>{active === "Ana sayfa" ? "Çalışma alanınız" : active}</h1>}</div><div className="topbar-actions">{selectedProject && topbarProjectRefreshFailures.length > 0 && <button type="button" className="project-refresh-warning" disabled={projectRefreshRetrying} title={topbarProjectRefreshFailures.map((section) => projectRefreshLabel[section]).join(", ")} aria-label={`Güncellenemeyen proje bilgilerini yeniden dene: ${topbarProjectRefreshFailures.map((section) => projectRefreshLabel[section]).join(", ")}`} onClick={() => retryProjectRefresh(topbarProjectRefreshFailures)}><RefreshCw size={15} aria-hidden="true"/><span>{projectRefreshRetrying ? "Yenileniyor…" : topbarProjectRefreshFailures.length === 1 ? `${projectRefreshLabel[topbarProjectRefreshFailures[0]]} güncel değil` : `${topbarProjectRefreshFailures.length} bilgi güncel değil`}</span></button>}{selectedProject && <JobIndicator key={selectedProject.id} jobs={projectJobs.map(visibleJob)} queue={projectQueue} openRequest={jobDrawerOpenRequest?.projectId === selectedProject.id ? jobDrawerOpenRequest.token : 0} onOpenRequestHandled={() => setJobDrawerOpenRequest((current) => current?.projectId === selectedProject.id ? undefined : current)} onCancel={cancelSelectedProjectJob} onRetry={retrySelectedProjectJob} />}<div className="mobile-company-selector"><button ref={mobileCompanyTriggerRef} type="button" className="mobile-company-trigger" aria-haspopup="dialog" aria-expanded={companyPanelOpen} aria-controls={companyPanelOpen ? "company-panel-mobile" : undefined} aria-label="Şirket seç veya ekle" title={selectedCompany?.name ?? "Şirket seç veya ekle"} onClick={(event) => toggleCompanyPanel(event.currentTarget)}><Building2 size={18} aria-hidden="true" /></button>{companyPanelOpen && <CompanyPanel panelRef={mobileCompanyPanelRef} companies={companies} selectedCompanyId={selectedCompany?.id} companyName={companyName} creatingCompany={creatingCompany} creationError={companyCreationError} idSuffix="mobile" className="company-panel-mobile" onCompanyNameChange={setCompanyName} onSelect={selectCompany} onDelete={(company, trigger) => openDeletion({ type: "company", company }, trigger)} onSubmit={() => void addCompany()} />}</div><div className="project-selector"><button ref={projectSelectorTriggerRef} className="project-selector-trigger" type="button" aria-haspopup="menu" aria-expanded={projectSelectorOpen} aria-controls={projectSelectorOpen ? "project-selector-menu" : undefined} onClick={() => { setCompanyPanelOpen(false); setProjectSelectorOpen((open) => !open); }}><span>Proje</span><strong>{selectedProject?.name ?? "Proje seçin"}</strong><ChevronDown size={16} aria-hidden="true" /></button>{projectSelectorOpen && <section ref={projectSelectorMenuRef} id="project-selector-menu" className="project-selector-menu" role="menu" tabIndex={-1} aria-label="Proje seçici"><div className="project-selector-menu-head"><div><strong>{selectedCompany?.name ?? "Önce şirket seçin"}</strong><span>{selectedCompany ? "Bu şirkete ait projeler" : "Proje listesi şirket seçildiğinde görünür"}</span></div></div>{selectedCompany ? <><div className="project-selector-list"><ProjectListNotice status={projectListStatus} inMenu onRetry={() => retryProjectList(true)} />{projects.filter((project) => project.status !== "ARCHIVED").map((project) => <button key={project.id} type="button" role="menuitem" className={selectedProject?.id === project.id ? "selected" : ""} onClick={() => selectProject(project)}><span><strong>{project.name}</strong><small>{project.datasetCount} veri seti · {project.insightCount} içgörü</small></span>{selectedProject?.id === project.id && <Check size={16} aria-label="Seçili" />}</button>)}{projectListStatus === "loaded" && !projects.filter((project) => project.status !== "ARCHIVED").length && <p className="project-selector-empty">Henüz aktif proje yok.</p>}</div><button className="project-selector-create" type="button" role="menuitem" onClick={openProjectSetup}><Plus size={16} aria-hidden="true" /> Yeni proje oluştur</button></> : <button className="project-selector-create" type="button" role="menuitem" onClick={openCompanyPanelFromProjectMenu}><Building2 size={16} aria-hidden="true" /> Şirket seç veya ekle</button>}</section>}</div>{selectedProject && <button className="ui-button topbar-upload" type="button" onClick={() => setActive("Yeni analiz")}><Upload size={16} aria-hidden="true"/> Veri ekle</button>}<button type="button" className="theme-toggle" aria-pressed={theme === "dark"} aria-label={theme === "dark" ? "Açık moda geç" : "Koyu moda geç"} title={theme === "dark" ? "Açık moda geç" : "Koyu moda geç"} onClick={toggleTheme}>{theme === "dark" ? <Sun size={18} aria-hidden="true" /> : <Moon size={18} aria-hidden="true" />}</button><button className="profile" aria-label="Profil">NA</button></div></header>
      {!(active === "Ana sayfa" && selectedProject) && active !== "Veri ve analiz" && <section className="active-project-context" aria-live="polite" aria-label="Aktif çalışma bağlamı">
        <Building2 size={20} aria-hidden="true"/>
        <div><strong>{selectedCompany?.name ?? "Şirket seçilmedi"}</strong><span>{selectedProject ? `${selectedProject.name} seçili — bu ekrandaki tüm içerik yalnızca bu projeye aittir.` : "Bir proje seçtiğinizde tüm ekranlar yalnızca o projenin verileriyle güncellenir."}</span></div>
      </section>}
      {active === "Ana sayfa" && selectedProject && <ProjectOverview workspaceId={LOCAL_WORKSPACE_ID} projectId={selectedProject.id} projectName={selectedProject.name} insightsSignal={projectInsightsController.signal} reviewsSignal={projectReviewsController.signal} onOpenData={() => setActive("Veri ve analiz")} onOpenInsights={() => setActive("İçgörüler")} onOpenReviews={() => setActive("Karar bekleyenler")} />}{active === "Yeni analiz" ? <NewAnalysis companyName={selectedCompany?.name} projectName={selectedProject?.name} workspaceId={LOCAL_WORKSPACE_ID} projectId={selectedProject?.id} onImported={(result) => { registerImportedDataset(result); setActive("Veri ve analiz"); }} /> : active === "Veri ve analiz" ? <DataHub onOpenReview={() => setActive("Karar bekleyenler")} onOpenInsights={() => setActive("İçgörüler")} onAddDataset={() => setActive("Yeni analiz")} datasetId={activeDatasetId} datasetVersionId={activeDatasetVersionId} datasetName={activeDatasetName} companyName={selectedCompany?.name} projectName={selectedProject?.name} workspaceId={LOCAL_WORKSPACE_ID} projectId={selectedProject?.id} projectJobs={projectJobs} /> : active === "Karar bekleyenler" ? <ReviewQueue onReturnToDataHub={() => setActive("Veri ve analiz")} workspaceId={LOCAL_WORKSPACE_ID} companyName={selectedCompany?.name} projectName={selectedProject?.name} projectId={selectedProject?.id} /> : active === "İçgörüler" ? <Insights companyName={selectedCompany?.name} projectName={selectedProject?.name} workspaceId={LOCAL_WORKSPACE_ID} projectId={selectedProject?.id} /> : active === "Raporlar" ? <Reports companyName={selectedCompany?.name} projectName={selectedProject?.name} workspaceId={LOCAL_WORKSPACE_ID} projectId={selectedProject?.id} /> : active === "Ana sayfa" && (!selectedProject || projectFormOpen) ? <>
      <section className="hero-panel">
        <div className="hero-copy"><h2>{selectedCompany ? `${selectedCompany.name} için çalışmaya devam edin.` : "Şirket seçin, proje oluşturun, veriyi analiz edin."}</h2><p>{selectedProject ? `${selectedProject.name} seçili. Veriler, içgörüler, raporlar ve kararlar yalnızca bu projeye aittir.` : "Sol üstteki Şirketler alanından çalışacağınız şirketi seçin."}</p>{selectedProject && <div className="hero-actions"><button className="primary" onClick={() => setActive("Veri ve analiz")}>Veri ve analizi aç <ArrowUpRight size={16}/></button></div>}</div>
        <div className="hero-context"><Building2 size={28} aria-hidden="true"/><strong>{selectedCompany?.name ?? "Başlamak için şirketinizi ekleyin"}</strong><span>{selectedProject?.name ?? "Ardından bir proje oluşturup verinizi ekleyin."}</span></div>
      </section>
      <section className="overview-grid">
        <article className="panel datasets"><div className="panel-head"><div><h3 ref={projectListTitleRef} id="project-list-title" tabIndex={-1}>{selectedCompany ? `${selectedCompany.name} projeleri` : "Projeler"}</h3><p>{selectedCompany ? "Bir proje seçtiğinizde uygulamanın tüm alanları yalnızca bu proje için güncellenir." : "Projeleri görmek için sol üstten bir şirket seçin."}</p></div><button className="primary create-project-button" disabled={!selectedCompany} title={selectedCompany ? `${selectedCompany.name} için yeni proje oluştur` : "Önce şirket seçin"} onClick={openProjectSetup}>+ Yeni proje oluştur</button></div>
          {!selectedCompany && <p className="project-guidance">Önce şirket seçin. Farklı bir kurum için çalışacaksanız Şirketler menüsünden yeni şirket ekleyin.</p>}{projectFormOpen && selectedCompany && <form className="project-create-inline" aria-label="Yeni proje" aria-busy={creatingProject} aria-describedby={projectCreationError ? "project-create-error" : undefined} onSubmit={(event) => { event.preventDefault(); void addProject(); }}><p><strong>{selectedCompany.name}</strong> için yeni proje oluşturuyorsunuz.</p>{projectCreationError && <p ref={projectCreationErrorRef} id="project-create-error" className="project-create-error" role="alert" tabIndex={-1}>{projectCreationError}</p>}<label htmlFor="project-name-home">Proje adı</label><input id="project-name-home" maxLength={200} disabled={creatingProject} value={projectName} onChange={(event) => setProjectName(event.target.value)} placeholder="Örn. Ağustos satış analizi" required/><label htmlFor="project-objective-home">Analiz amacı <span>(isteğe bağlı)</span></label><input id="project-objective-home" maxLength={2000} disabled={creatingProject} value={projectObjective} onChange={(event) => setProjectObjective(event.target.value)} placeholder="Örn. Ağustos kampanya verilerini incele"/><div><button className="secondary-action" type="button" disabled={creatingProject} onClick={() => setProjectFormOpen(false)}>Vazgeç</button><button className="primary" disabled={creatingProject || !projectName.trim()} type="submit">{creatingProject ? "Oluşturuluyor…" : "Projeyi oluştur"}</button></div></form>}
          {selectedCompany && <div className="project-filter"><input aria-label="Proje ara" value={projectSearch} onChange={(event) => setProjectSearch(event.target.value)} placeholder="Projelerde ara"/><button className={!showArchived ? "selected" : ""} onClick={() => setShowArchived(false)}>Aktif projeler</button><button className={showArchived ? "selected" : ""} onClick={() => setShowArchived(true)}>Arşivlenmiş</button></div>}<div className="dataset-list">{selectedCompany && <ProjectListNotice status={projectListStatus} announce={!projectSelectorOpen} onRetry={() => retryProjectList()} />}{selectedCompany && projects.filter((project) => (showArchived ? project.status === "ARCHIVED" : project.status !== "ARCHIVED") && `${project.name} ${project.objective ?? ""}`.toLocaleLowerCase("tr-TR").includes(projectSearch.toLocaleLowerCase("tr-TR"))).map((project) => <div className={selectedProject?.id === project.id ? "dataset-row project-history-row selected-project" : "dataset-row project-history-row"} key={project.id} aria-busy={projectStatusPending.has(project.id)}><button type="button" disabled={projectStatusPending.has(project.id)} onClick={() => selectProject(project)}><div className="file-icon"><FolderOpen size={19}/></div><div className="dataset-name"><strong>{project.name}</strong><span>{project.objective ?? "Analiz amacı eklenmedi"}</span><small>{project.datasetCount} veri seti · {project.insightCount} içgörü · {project.reportCount} rapor</small><small>{activityLabel(project.lastActivityType)} · {new Intl.DateTimeFormat("tr-TR", { dateStyle: "medium" }).format(new Date(project.lastActivityAt))}</small></div><span className={project.status === "ARCHIVED" ? "tag" : "tag success"}>{project.status === "ARCHIVED" ? "Arşivlendi" : project.workspaceStatus.split("_").join(" ")}</span></button><div className="project-row-actions"><button className="text-button archive-button" type="button" disabled={projectStatusPending.has(project.id)} aria-describedby={projectStatusErrors[project.id] ? `project-status-error-${project.id}` : undefined} onClick={() => void archiveProject(project)}>{projectStatusPending.has(project.id) ? project.status === "ARCHIVED" ? "Geri alınıyor…" : "Arşivleniyor…" : project.status === "ARCHIVED" ? "Geri al" : "Arşivle"}</button><button className="text-button project-delete-trigger" type="button" disabled={projectStatusPending.has(project.id)} onClick={(event) => openDeletion({ type: "project", project }, event.currentTarget)}><Trash2 size={15} aria-hidden="true" /> Sil</button></div>{projectStatusErrors[project.id] && <p className="project-status-error" id={`project-status-error-${project.id}`} role="alert">{projectStatusErrors[project.id]}</p>}</div>)}{selectedCompany && projectListStatus === "loaded" && !projects.filter((project) => (showArchived ? project.status === "ARCHIVED" : project.status !== "ARCHIVED") && `${project.name} ${project.objective ?? ""}`.toLocaleLowerCase("tr-TR").includes(projectSearch.toLocaleLowerCase("tr-TR"))).length && <p>Bu filtreye uyan proje yok.</p>}{!selectedCompany && !companiesLoading && <p>Sol üstteki Şirketler menüsünden bir şirket seçin.</p>}{companiesLoading && <p>Şirketler yükleniyor…</p>}{companiesError && <div className="connection-error" role="alert"><p>{companiesError}</p><button className="text-button" onClick={() => void loadCompanies()}>Tekrar dene</button></div>}</div>
        </article>
        <article className="panel insight-panel"><div className="panel-head"><div><h3>Doğrulanmış içgörüler</h3><p>{selectedProject ? `${selectedProject.name} projesinin kanıtlı bulguları.` : "Bir proje seçtiğinizde kanıtlı bulgular burada görünür."}</p></div></div><div className="insight-icon"><LineChart size={23}/></div>{projectInsights.length ? projectInsights.slice(0, 3).map((insight) => <article className="home-insight" key={insight.id} title={insight.result.summary}><strong>{insight.result.title}</strong><span>Güven: {insight.result.confidence.label} · {insight.result.confidence.score}</span></article>) : <><h4>Henüz doğrulanmış içgörü yok</h4><p className="insight-text">{selectedProject ? `${selectedProject.name} için veri ekleyip analizi tamamladığınızda, kanıtı ve hesap izi bulunan bulgular burada listelenir.` : "Bir proje seçtiğinizde o projenin kanıtlı bulguları burada listelenir."}</p></>}<button className="show-work" onClick={() => setActive("İçgörüler")}>İçgörüleri görüntüle <ChevronRight size={16}/></button></article>
      </section>
      <section className="lower-grid"><article className="panel review-panel"><div className="panel-head"><div><h3>Karar bekleyenler</h3><p>{selectedProject ? pendingReviews.length ? `${pendingReviews.length} karar bu proje için onay bekliyor.` : "Bu proje için bekleyen karar yok." : "Bir proje seçtiğinizde açık kararlar burada görünür."}</p></div></div>{pendingReviews.slice(0, 2).map((review) => <p key={review.id}>{review.subjectRef}</p>)}<button className="show-work" onClick={() => setActive("Karar bekleyenler")}>Kararları aç <ChevronRight size={16}/></button></article><article className="memory-card"><div className="memory-icon"><FolderOpen size={20}/></div><div><strong>Seçili proje</strong><p>{selectedProject ? `${selectedCompany?.name} / ${selectedProject.name}` : "Bir proje seçtiğinizde tüm ekranlar o projeye göre güncellenir."}</p></div></article></section>
      </> : null}
    </main>
    <nav className="mobile-nav" aria-label="Mobil navigasyon">{navigation.map((item) => <button key={item.label} type="button" className={active === item.label ? "active" : ""} aria-current={active === item.label ? "page" : undefined} onClick={() => setActive(item.label)}>{item.label}</button>)}</nav>
    {deletionTarget && <section className="deletion-dialog-backdrop" role="presentation" onClick={(event) => { if (event.target === event.currentTarget) closeDeletion(); }}><section ref={deletionDialogRef} className="deletion-dialog" role="dialog" aria-modal="true" aria-labelledby="deletion-title" aria-describedby="deletion-description deletion-note" tabIndex={-1}><header><div><p>Kalıcı silme</p><h2 id="deletion-title">{deletionTarget.type === "company" ? "Şirketi sil" : "Projeyi sil"}</h2></div><button className="icon-action" type="button" aria-label="Silme penceresini kapat" disabled={deleting || Boolean(openingBlockingProjectId)} onClick={closeDeletion}><X size={18} aria-hidden="true" /></button></header><p id="deletion-description" className="deletion-dialog-copy"><strong>{deletionTarget.type === "company" ? deletionTarget.company.name : deletionTarget.project.name}</strong> {deletionTarget.type === "company" ? `şirketi ve altındaki ${deletionTarget.company.projectCount} proje kalıcı olarak silinecek.` : `projesi; ${deletionTarget.project.datasetCount} veri seti, ${deletionTarget.project.insightCount} içgörü, ${deletionTarget.project.reportCount} rapor ve ${deletionTarget.project.reviewCount} karar kaydıyla birlikte kalıcı olarak silinecek.`}</p><p id="deletion-note" className="deletion-dialog-note">Bu işlem geri alınamaz. Devam etmek için aşağıya adı birebir yazın.</p><label htmlFor="delete-confirmation">{deletionTarget.type === "company" ? deletionTarget.company.name : deletionTarget.project.name}</label><input ref={deletionInputRef} id="delete-confirmation" autoComplete="off" value={deletionConfirmation} onChange={(event) => setDeletionConfirmation(event.target.value)} placeholder="Adı buraya yazın" disabled={deleting || Boolean(openingBlockingProjectId)}/>{deletionError && <p className="deletion-dialog-error" role="alert">{deletionError}</p>}{deletionBlockingProjects.length > 0 && <section className="deletion-blocking-projects" aria-label="Açık işi olan projeler"><strong>Açık işleri yönetin</strong><div>{deletionBlockingProjects.slice(0, 3).map((project) => <button key={project.id} className="secondary-action deletion-blocking-project" type="button" disabled={Boolean(openingBlockingProjectId)} aria-label={`${project.name} projesinin işlerini aç`} onClick={() => void openBlockingProject(project)}><span><FolderOpen size={16} aria-hidden="true" />{project.name}</span><small>{openingBlockingProjectId === project.id ? "Açılıyor…" : "İşleri aç"}</small></button>)}</div>{deletionBlockingProjectCount > 3 && <small>İlk 3 proje gösteriliyor. {deletionBlockingProjectCount - 3} proje daha açık iş taşıyor.</small>}</section>}<footer><button className="secondary-action" type="button" disabled={deleting || Boolean(openingBlockingProjectId)} onClick={closeDeletion}>Vazgeç</button><button className="danger-action" type="button" disabled={deleting || Boolean(openingBlockingProjectId) || deletionConfirmation.trim() !== (deletionTarget.type === "company" ? deletionTarget.company.name : deletionTarget.project.name)} onClick={() => void confirmDeletion()}>{deleting ? "Siliniyor…" : "Kalıcı olarak sil"}</button></footer></section></section>}
  </div>;
}
