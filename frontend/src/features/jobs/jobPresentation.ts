import jobFailureMessages from "./jobFailureMessages.json";
import jobStageLabels from "./jobStageLabels.json";

export type VisibleJob = { id: string; state: "QUEUED" | "RUNNING" | "WAITING_FOR_REVIEW" | "PAUSED" | "FAILED" | "CANCELLED" | "COMPLETED"; stage: string; elapsed: string; scope?: "project" | "source" | "other"; parentJobId?: string; jobGroupId?: string; checkpointSaved?: boolean; failureCode?: string; retryable?: boolean };

export function jobGroupSummary(sourceJobs: VisibleJob[]) {
  const completed = sourceJobs.filter((item) => item.state === "COMPLETED").length;
  const failed = sourceJobs.filter((item) => item.state === "FAILED").length;
  const review = sourceJobs.filter((item) => item.state === "WAITING_FOR_REVIEW" || item.state === "PAUSED").length;
  const running = sourceJobs.filter((item) => item.state === "RUNNING").length;
  const queued = sourceJobs.filter((item) => item.state === "QUEUED").length;
  return { completed, failed, review, running, queued, attention: failed + review, processing: running + queued, total: sourceJobs.length };
}

function jobAttentionRank(job: VisibleJob) {
  if (job.state === "WAITING_FOR_REVIEW" || job.state === "PAUSED") return 0;
  if (job.state === "FAILED" && job.retryable) return 1;
  if (job.state === "FAILED") return 2;
  if (job.state === "RUNNING") return 3;
  if (job.state === "QUEUED") return 4;
  if (job.state === "COMPLETED") return 5;
  return 6;
}

export function orderJobsForAttention(jobs: VisibleJob[]) {
  return jobs
    .map((job, index) => ({ job, index }))
    .sort((left, right) => jobAttentionRank(left.job) - jobAttentionRank(right.job) || left.index - right.index)
    .map(({ job }) => job);
}

export function jobTriggerLabel(jobs: VisibleJob[], fallback: string, processingOverride = 0) {
  const attention = jobs.filter((item) => ["WAITING_FOR_REVIEW", "PAUSED", "FAILED"].includes(item.state)).length;
  const processing = Math.max(processingOverride, jobs.filter((item) => item.state === "RUNNING" || item.state === "QUEUED").length);
  if (attention > 1 || (attention === 1 && processing > 0)) return `${attention} iş müdahale bekliyor`;
  if (processing > 1) return `${processing} iş sürüyor`;
  return fallback;
}

const stageLabels: Record<string, string> = jobStageLabels;
const failureMessages: Record<string, { title: string; action: string }> = jobFailureMessages;

export const stageLabel = (value: string) => stageLabels[value] ?? "İşlem ilerliyor";

export function jobAgeLabel(createdAt?: string, now = Date.now()) {
  if (!createdAt) return "Yeni";
  const created = new Date(createdAt);
  if (Number.isNaN(created.getTime())) return "Yeni";
  const seconds = Math.max(0, Math.floor((now - created.getTime()) / 1000));
  if (seconds < 60) return "Az önce";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes} dk önce`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} sa önce`;
  const days = Math.floor(hours / 24);
  if (days < 7) return `${days} gün önce`;
  return new Intl.DateTimeFormat("tr-TR", { day: "numeric", month: "short", year: "numeric" }).format(created);
}

export function jobFailurePresentation(failureCode?: string, retryable = false) {
  const known = failureCode ? failureMessages[failureCode] : undefined;
  return {
    title: known?.title ?? "İşlem tamamlanamadı",
    action: known?.action ?? "Kaynakları ve işlem ayarlarını gözden geçirin.",
    retryHint: retryable
      ? "Girdiler korunuyor; bu adımı güvenle yeniden deneyebilirsiniz."
      : "Bu iş aynı girdilerle yeniden denemeye uygun değil; işlemi yeniden başlatın.",
  };
}
