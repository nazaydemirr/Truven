import { useEffect, useRef, useState } from "react";
import { CircleAlert, Clock3, ListChecks, RotateCcw, ShieldCheck, X } from "lucide-react";
import { Status } from "../../components/ui/Status";
import type { ProjectQueueSummary } from "./jobApi";
import { jobAgeLabel, jobFailurePresentation, jobGroupSummary, jobTriggerLabel, orderJobsForAttention } from "./jobPresentation";
import type { VisibleJob } from "./jobPresentation";
import "./JobIndicator.css";

const presentation = {
  QUEUED: { label: "Sırada", tone: "neutral" as const }, RUNNING: { label: "İşleniyor", tone: "info" as const }, WAITING_FOR_REVIEW: { label: "Onay bekliyor", tone: "warning" as const }, PAUSED: { label: "Duraklatıldı", tone: "warning" as const }, FAILED: { label: "Tamamlanamadı", tone: "error" as const }, CANCELLED: { label: "İptal edildi", tone: "neutral" as const }, COMPLETED: { label: "Tamamlandı", tone: "success" as const },
};

function activeJob(jobs: VisibleJob[]): VisibleJob {
  return orderJobsForAttention(jobs)[0];
}

function groupSummaryCopy(summary: ReturnType<typeof jobGroupSummary>) {
  if (!summary.total) return "Kaynak işleri hazırlanıyor";
  const parts = [
    summary.review ? `${summary.review} karar bekliyor` : "",
    summary.failed ? `${summary.failed} hata verdi` : "",
    summary.running ? `${summary.running} çalışıyor` : "",
    summary.queued ? `${summary.queued} sırada` : "",
    summary.completed ? `${summary.completed} tamamlandı` : "",
  ].filter(Boolean);
  return parts.join(" · ");
}

function jobStateClass(job: VisibleJob) {
  if (job.state === "COMPLETED") return "is-completed";
  if (job.state === "FAILED") return "is-failed";
  if (job.state === "WAITING_FOR_REVIEW" || job.state === "PAUSED") return "needs-review";
  if (job.state === "QUEUED") return "is-queued";
  return "is-running";
}

function groupedJobs(jobs: VisibleJob[]) {
  const project = jobs.find((item) => item.scope === "project");
  const sourceJobs = orderJobsForAttention(jobs.filter((item) => item.scope === "source" && (!project || item.parentJobId === project.id || (item.jobGroupId && item.jobGroupId === project.jobGroupId))));
  const groupedIds = new Set([project?.id, ...sourceJobs.map((item) => item.id)].filter(Boolean));
  const otherJobs = orderJobsForAttention(jobs.filter((item) => !groupedIds.has(item.id)));
  return { project, sourceJobs, otherJobs };
}

function queuePresentation(queue: ProjectQueueSummary) {
  const oldestQueuedAt = queue.oldestQueuedAt ? new Date(queue.oldestQueuedAt).getTime() : Number.NaN;
  const waitingMs = Number.isNaN(oldestQueuedAt) ? 0 : Math.max(0, Date.now() - oldestQueuedAt);
  const busy = queue.queuedCount >= 3 || waitingMs >= 120_000;
  const oldestAge = queue.oldestQueuedAt ? jobAgeLabel(queue.oldestQueuedAt) : "";
  return {
    busy,
    title: busy ? "İş yükü arttı" : "Kuyruk ilerliyor",
    counts: `${queue.queuedCount} iş sırada${queue.runningCount ? ` · ${queue.runningCount} işleniyor` : ""}`,
    oldest: oldestAge ? `En eski iş ${oldestAge[0].toLocaleLowerCase("tr-TR")}${oldestAge.slice(1)} sıraya alındı.` : "İşler arka planda sırayla devam ediyor.",
  };
}

type JobAction = { jobId: string; state: "requesting" | "requested" | "error"; message?: string };

const cancellableStates = new Set<VisibleJob["state"]>(["QUEUED", "RUNNING", "WAITING_FOR_REVIEW", "PAUSED"]);

function cancelActionLabel(state: VisibleJob["state"]) {
  if (state === "QUEUED") return "Kuyruktan çıkar";
  if (state === "WAITING_FOR_REVIEW") return "Bekleyen işi iptal et";
  if (state === "PAUSED") return "Duraklatılan işi iptal et";
  return "Güvenli noktada iptal et";
}

function cancelRequestedMessage(state: VisibleJob["state"]) {
  if (state === "RUNNING") return "İptal isteği kaydedildi; iş güvenli noktada duracak.";
  if (state === "QUEUED") return "İptal isteği kaydedildi; iş kuyruktan çıkarılıyor.";
  return "İptal isteği kaydedildi; kaydedilmiş veriler korunacak.";
}

function focusableElements(container: HTMLElement | null) {
  if (!container) return [];
  return Array.from(container.querySelectorAll<HTMLElement>("button:not([disabled]), a[href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex='-1'])"));
}

export function JobIndicator({ job, jobs, queue, initialOpen = false, openRequest = 0, onOpenRequestHandled, onCancel, onRetry }: { job?: VisibleJob; jobs?: VisibleJob[]; queue?: ProjectQueueSummary; initialOpen?: boolean; openRequest?: number; onOpenRequestHandled?: () => void; onCancel?: (jobId: string) => Promise<void>; onRetry?: (jobId: string) => Promise<void> }) {
  const [open, setOpen] = useState(initialOpen);
  const [selectedJobId, setSelectedJobId] = useState<string>();
  const [cancelAction, setCancelAction] = useState<JobAction>();
  const [retryAction, setRetryAction] = useState<JobAction>();
  const allJobs = jobs?.length ? jobs : job ? [job] : [];
  const triggerRef = useRef<HTMLButtonElement>(null);
  const drawerRef = useRef<HTMLElement>(null);
  const openedRef = useRef(false);
  const pendingJobActionsRef = useRef(new Set<string>());
  const jobStateSignature = allJobs.map((item) => `${item.id}:${item.state}`).join("|");

  useEffect(() => {
    if (!openRequest || !allJobs.length) return;
    setOpen(true);
    onOpenRequestHandled?.();
  }, [openRequest, allJobs.length, onOpenRequestHandled]);

  useEffect(() => {
    if (!open) {
      if (openedRef.current) {
        triggerRef.current?.focus();
        openedRef.current = false;
      }
      return;
    }

    openedRef.current = true;
    const drawer = drawerRef.current;
    const firstControl = focusableElements(drawer)[0];
    (firstControl ?? drawer)?.focus();

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        setOpen(false);
        return;
      }
      if (event.key !== "Tab" || !drawer) return;

      const controls = focusableElements(drawer);
      if (!controls.length) {
        event.preventDefault();
        drawer.focus();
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

    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [open]);

  useEffect(() => {
    if (!open || typeof window.matchMedia !== "function") return;

    const mobileViewport = window.matchMedia("(max-width: 767px)");
    let locked = false;
    let previousOverflow = "";

    function unlockPage() {
      if (!locked) return;
      document.body.style.overflow = previousOverflow;
      locked = false;
    }

    function syncPageLock() {
      if (!mobileViewport.matches) {
        unlockPage();
        return;
      }
      if (locked) return;
      previousOverflow = document.body.style.overflow;
      document.body.style.overflow = "hidden";
      locked = true;
    }

    syncPageLock();
    mobileViewport.addEventListener("change", syncPageLock);
    return () => {
      mobileViewport.removeEventListener("change", syncPageLock);
      unlockPage();
    };
  }, [open]);

  useEffect(() => {
    setCancelAction((current) => {
      if (!current || current.state !== "requested") return current;
      return allJobs.find((item) => item.id === current.jobId)?.state === "RUNNING" ? current : undefined;
    });
    setRetryAction((current) => {
      if (!current || current.state !== "requested") return current;
      return allJobs.find((item) => item.id === current.jobId)?.state === "FAILED" ? current : undefined;
    });
  }, [jobStateSignature]);

  if (!allJobs.length) return null;
  const orderedJobs = orderJobsForAttention(allJobs);
  const selected = orderedJobs.find((item) => item.id === selectedJobId) ?? activeJob(orderedJobs);
  const grouped = groupedJobs(orderedJobs);
  const current = presentation[selected.state];
  const visibleAttentionCount = orderedJobs.filter((item) => ["WAITING_FOR_REVIEW", "PAUSED", "FAILED"].includes(item.state)).length;
  const visibleProcessingCount = orderedJobs.filter((item) => item.state === "QUEUED" || item.state === "RUNNING").length;
  const queueProcessingCount = (queue?.queuedCount ?? 0) + (queue?.runningCount ?? 0);
  const queueOnlyState = visibleAttentionCount === 0 && visibleProcessingCount === 0 && queueProcessingCount > 0
    ? queue?.runningCount ? "RUNNING" : "QUEUED"
    : undefined;
  const triggerCurrent = queueOnlyState ? presentation[queueOnlyState] : current;
  const triggerFallback = queueOnlyState
    ? queueOnlyState === "RUNNING" ? "1 iş işleniyor" : "1 iş sırada"
    : selected.stage;
  const triggerLabel = jobTriggerLabel(orderedJobs, triggerFallback, queueProcessingCount);
  const triggerAriaLabel = triggerLabel === selected.stage && triggerCurrent === current
    ? `Arka plan işleri: ${triggerCurrent.label}, ${selected.stage}`
    : `Arka plan işleri: ${triggerCurrent.label}, ${triggerLabel}. Seçili aşama: ${selected.stage}`;
  const selectedCancel = cancelAction?.jobId === selected.id ? cancelAction : undefined;
  const selectedRetry = retryAction?.jobId === selected.id ? retryAction : undefined;
  const selectedFailure = jobFailurePresentation(selected.failureCode, selected.retryable);
  const queueStatus = queue?.queuedCount ? queuePresentation(queue) : undefined;
  async function requestCancel() {
    if (!onCancel || pendingJobActionsRef.current.has(selected.id)) return;
    pendingJobActionsRef.current.add(selected.id);
    setCancelAction({ jobId: selected.id, state: "requesting" });
    try {
      await onCancel(selected.id);
      setCancelAction({ jobId: selected.id, state: "requested" });
    } catch (error) {
      setCancelAction({ jobId: selected.id, state: "error", message: error instanceof Error ? error.message : "İptal isteği kaydedilemedi." });
    } finally {
      pendingJobActionsRef.current.delete(selected.id);
    }
  }
  async function requestRetry() {
    if (!onRetry || !selected.retryable || pendingJobActionsRef.current.has(selected.id)) return;
    pendingJobActionsRef.current.add(selected.id);
    setRetryAction({ jobId: selected.id, state: "requesting" });
    try {
      await onRetry(selected.id);
      setRetryAction({ jobId: selected.id, state: "requested" });
    } catch (error) {
      setRetryAction({ jobId: selected.id, state: "error", message: error instanceof Error ? error.message : "İş yeniden kuyruğa alınamadı." });
    } finally {
      pendingJobActionsRef.current.delete(selected.id);
    }
  }
  return <div className="job-indicator">
    <button ref={triggerRef} type="button" className="job-trigger" onClick={() => setOpen(true)} aria-haspopup="dialog" aria-expanded={open} aria-label={triggerAriaLabel}>
      <span className={`job-trigger-icon ${queueOnlyState ? queueOnlyState === "QUEUED" ? "is-queued" : "is-running" : jobStateClass(selected)}`} aria-hidden="true"><ListChecks size={18} /></span>
      <Status tone={triggerCurrent.tone}>{triggerCurrent.label}</Status>
      <span>{triggerLabel}</span>
    </button>
    <span className="sr-status" aria-live="polite">{triggerCurrent.label}: {triggerLabel}</span>
    {open && <div className="job-drawer-backdrop" aria-hidden="true" onClick={() => setOpen(false)} />}
    {open && <section ref={drawerRef} className="job-drawer" role="dialog" aria-modal="true" aria-label="İş ayrıntıları" tabIndex={-1}>
      <header><div><Status tone={current.tone}>{current.label}</Status><h2>Arka plan işleri</h2></div><button className="icon-action" type="button" onClick={() => setOpen(false)} aria-label="İş ayrıntılarını kapat"><X size={16} /></button></header>
      <div className="job-drawer-body">
        {queueStatus && <div className={`job-queue-status${queueStatus.busy ? " is-busy" : ""}`} aria-label="Proje iş kuyruğu">
          <Clock3 size={18} aria-hidden="true" />
          <div><strong>{queueStatus.title}</strong><p>{queueStatus.counts}</p><span>{queueStatus.oldest}</span></div>
        </div>}
        <dl>
          <div><dt>Seçili aşama</dt><dd>{selected.stage}</dd></div>
          <div><dt>Oluşturuldu</dt><dd><Clock3 size={15} aria-hidden="true" /> {selected.elapsed}</dd></div>
          {selected.checkpointSaved && <div><dt>Devam noktası</dt><dd><ShieldCheck size={15} aria-hidden="true" /> Son güvenli adım kaydedildi</dd></div>}
        </dl>
        {selected.state === "FAILED" && <div className="job-failure-guidance" role="status">
          <CircleAlert size={18} aria-hidden="true" />
          <div><strong>{selectedFailure.title}</strong><p>{selectedFailure.action}</p><span>{selectedFailure.retryHint}</span></div>
        </div>}
        {allJobs.length > 1 && (grouped.project
          ? <div className="job-group-list" aria-label="Proje işleri"><ProjectJobGroup project={grouped.project} sourceJobs={grouped.sourceJobs} selectedJobId={selected.id} onSelect={setSelectedJobId} />{grouped.otherJobs.length > 0 && <JobList jobs={grouped.otherJobs} selectedJobId={selected.id} onSelect={setSelectedJobId} />}</div>
          : <JobList jobs={orderedJobs} selectedJobId={selected.id} onSelect={setSelectedJobId} />)}
      </div>
      <footer className="job-drawer-actions" aria-label="Seçili iş eylemleri">
        {selectedCancel?.state === "requested"
          ? <p className="job-notice"><CircleAlert size={16} aria-hidden="true" /> {cancelRequestedMessage(selected.state)}</p>
          : cancellableStates.has(selected.state) && <button className="secondary-action" type="button" aria-busy={selectedCancel?.state === "requesting"} disabled={!onCancel || selectedCancel?.state === "requesting"} onClick={() => void requestCancel()}>{selectedCancel?.state === "requesting" ? "İptal isteği gönderiliyor…" : cancelActionLabel(selected.state)}</button>}
        {selectedCancel?.state === "error" && <p className="job-action-error" role="alert">{selectedCancel.message}</p>}
        {selectedRetry?.state === "requested" && <p className="job-notice job-notice--success"><ListChecks size={16} aria-hidden="true" /> İş aynı girdilerle yeniden kuyruğa alındı.</p>}
        {selectedRetry?.state === "error" && <p className="job-action-error" role="alert">{selectedRetry.message}</p>}
        {selected.state === "FAILED" && selectedRetry?.state !== "requested" && <button className="ui-button" type="button" aria-busy={selectedRetry?.state === "requesting"} disabled={!selected.retryable || !onRetry || selectedRetry?.state === "requesting"} title={selected.retryable ? undefined : selectedFailure.retryHint} onClick={() => void requestRetry()}><RotateCcw size={16} aria-hidden="true" />{selectedRetry?.state === "requesting" ? "Yeniden kuyruğa alınıyor…" : "Başarısız adımı yeniden dene"}</button>}
      </footer>
    </section>}
  </div>;
}

function ProjectJobGroup({ project, sourceJobs, selectedJobId, onSelect }: { project: VisibleJob; sourceJobs: VisibleJob[]; selectedJobId: string; onSelect: (jobId: string) => void }) {
  const summary = jobGroupSummary(sourceJobs);
  const detail = summary.attention
    ? `${sourceJobs.length} kaynak işi · ${summary.attention} müdahale bekliyor`
    : summary.processing
      ? `${sourceJobs.length} kaynak işi · ${summary.processing} sürüyor`
      : `${sourceJobs.length} kaynak işi · işlemde iş yok`;
  return <section className="job-project-group" aria-label="Proje analizi işleri"><JobRow job={project} selected={project.id === selectedJobId} onSelect={onSelect} icon="project" detail={sourceJobs.length ? detail : "Kaynak işleri hazırlanıyor"} />{sourceJobs.length > 0 && <><div className="job-group-summary" aria-label="Kaynak işi özeti"><strong>{summary.completed}/{summary.total}</strong><span>{groupSummaryCopy(summary)}</span></div><div className="job-child-list">{sourceJobs.map((item) => <JobRow key={item.id} job={item} selected={item.id === selectedJobId} onSelect={onSelect} icon="state" />)}</div></>}</section>;
}

function JobRow({ job, selected, onSelect, icon = "list", detail }: { job: VisibleJob; selected: boolean; onSelect: (jobId: string) => void; icon?: "list" | "project" | "state"; detail?: string }) {
  const state = presentation[job.state];
  const failure = job.state === "FAILED" ? jobFailurePresentation(job.failureCode, job.retryable) : undefined;
  return <button type="button" className={`job-row ${jobStateClass(job)}${selected ? " is-selected" : ""}`} aria-pressed={selected} aria-label={`${job.stage} ayrıntılarını göster`} onClick={() => onSelect(job.id)}>{icon === "state" ? <span className="job-state-dot" aria-hidden="true" /> : <ListChecks size={icon === "project" ? 16 : 15} aria-hidden="true" />}<span className="job-row-copy"><strong>{job.stage}</strong><span>{detail ?? `${job.elapsed}${failure ? ` · ${failure.title}` : ""}`}</span></span><Status tone={state.tone}>{state.label}</Status></button>;
}

function JobList({ jobs, selectedJobId, onSelect }: { jobs: VisibleJob[]; selectedJobId: string; onSelect: (jobId: string) => void }) {
  return <div className="job-list" aria-label="Proje işleri">{jobs.map((item) => <JobRow key={item.id} job={item} selected={item.id === selectedJobId} onSelect={onSelect} />)}</div>;
}
