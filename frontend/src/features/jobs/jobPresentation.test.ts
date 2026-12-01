import { describe, expect, it } from "vitest";

import { jobAgeLabel, jobFailurePresentation, jobTriggerLabel, orderJobsForAttention, stageLabel } from "./jobPresentation";

describe("job stage presentation", () => {
  it("does not expose an unknown backend step identifier", () => {
    expect(stageLabel("future-worker-technical-step")).toBe("İşlem ilerliyor");
  });

  it("keeps durable worker steps user-facing", () => {
    expect(stageLabel("source-group-export-rendering")).toBe("Kaynak grubu dosyası oluşturuluyor");
    expect(stageLabel("combined-manager-report-rendering")).toBe("Birleşik PDF raporu oluşturuluyor");
  });

  it("turns a backend failure code into actionable copy", () => {
    expect(jobFailurePresentation("CSV_PARSE_ERROR", true)).toEqual({
      title: "CSV dosyası okunamadı",
      action: "Başlık içeren, UTF-8 kodlu CSV dosyasını yeniden yükleyin.",
      retryHint: "Girdiler korunuyor; bu adımı güvenle yeniden deneyebilirsiniz.",
    });
  });

  it("does not expose an unknown failure code", () => {
    expect(jobFailurePresentation("INTERNAL_WORKER_FAILURE", false)).toEqual({
      title: "İşlem tamamlanamadı",
      action: "Kaynakları ve işlem ayarlarını gözden geçirin.",
      retryHint: "Bu iş aynı girdilerle yeniden denemeye uygun değil; işlemi yeniden başlatın.",
    });
  });

  it("presents creation time as an honest relative age", () => {
    const now = Date.parse("2026-10-20T12:00:00Z");

    expect(jobAgeLabel(undefined, now)).toBe("Yeni");
    expect(jobAgeLabel("not-a-date", now)).toBe("Yeni");
    expect(jobAgeLabel("2026-10-20T11:59:30Z", now)).toBe("Az önce");
    expect(jobAgeLabel("2026-10-20T11:45:00Z", now)).toBe("15 dk önce");
    expect(jobAgeLabel("2026-10-20T09:00:00Z", now)).toBe("3 sa önce");
    expect(jobAgeLabel("2026-10-17T12:00:00Z", now)).toBe("3 gün önce");
    expect(jobAgeLabel("2026-10-10T12:00:00Z", now)).toBe("10 Eki 2026");
  });

  it("orders jobs by the action the user needs to take", () => {
    const ordered = orderJobsForAttention([
      { id: "done", state: "COMPLETED", stage: "Tamamlandı", elapsed: "1 gün önce" },
      { id: "running", state: "RUNNING", stage: "Çalışıyor", elapsed: "2 dk önce" },
      { id: "failed", state: "FAILED", stage: "Hata", elapsed: "3 dk önce" },
      { id: "queued", state: "QUEUED", stage: "Sırada", elapsed: "Az önce" },
      { id: "retryable", state: "FAILED", stage: "Yeniden denenebilir", elapsed: "4 dk önce", retryable: true },
      { id: "review", state: "WAITING_FOR_REVIEW", stage: "Karar bekliyor", elapsed: "5 dk önce" },
      { id: "cancelled", state: "CANCELLED", stage: "İptal", elapsed: "1 gün önce" },
    ]);

    expect(ordered.map((job) => job.id)).toEqual(["review", "retryable", "failed", "running", "queued", "done", "cancelled"]);
    expect(jobTriggerLabel(ordered, ordered[0].stage)).toBe("3 iş müdahale bekliyor");
    expect(jobTriggerLabel([{ id: "done", state: "COMPLETED", stage: "Tamamlandı", elapsed: "1 dk" }], "Tamamlandı", 5)).toBe("5 iş sürüyor");
  });
});
