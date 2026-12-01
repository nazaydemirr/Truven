// @vitest-environment jsdom
import { describe, expect, it, vi } from "vitest";
import { act } from "react";
import { createRoot } from "react-dom/client";
import { renderToString } from "react-dom/server";
import { JobIndicator } from "./JobIndicator";
import { jobGroupSummary } from "./jobPresentation";

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((done, fail) => { resolve = done; reject = fail; });
  return { promise, resolve, reject };
}

describe("Global job indicator", () => {
  it("shows the actual workflow state and opens accessible job detail", () => {
    const html = renderToString(<JobIndicator initialOpen job={{ id: "job_1", state: "WAITING_FOR_REVIEW", stage: "Sayı biçimini inceliyoruz", elapsed: "12 dk önce", checkpointSaved: true }} />);

    expect(html).toContain("Onay bekliyor");
    expect(html).toContain("Sayı biçimini inceliyoruz");
    expect(html).toContain("Oluşturuldu");
    expect(html).toContain("12 dk önce");
    expect(html).toContain("Devam noktası");
    expect(html).toContain("Son güvenli adım kaydedildi");
    expect(html).not.toContain("checkpoint://");
    expect(html).toContain('aria-label="Arka plan işleri: Onay bekliyor, Sayı biçimini inceliyoruz"');
    expect(html).toContain("job-trigger-icon needs-review");
    expect(html).not.toContain("%" );
  });

  it("renders a safe cancel action and an aria-live status message", () => {
    const html = renderToString(<JobIndicator initialOpen onCancel={async () => {}} job={{ id: "job_2", state: "RUNNING", stage: "Kaynak doğrulanıyor", elapsed: "24 sn" }} />);

    expect(html).toContain("Güvenli noktada iptal et");
    expect(html).toContain('aria-live="polite"');
    expect(html).not.toContain("disabled");
  });

  it("offers state-specific cancellation for every resumable non-running job", () => {
    const cases = [
      { state: "QUEUED" as const, label: "Kuyruktan çıkar" },
      { state: "WAITING_FOR_REVIEW" as const, label: "Bekleyen işi iptal et" },
      { state: "PAUSED" as const, label: "Duraklatılan işi iptal et" },
    ];

    for (const { state, label } of cases) {
      const html = renderToString(<JobIndicator initialOpen onCancel={async () => {}} job={{ id: `job_${state}`, state, stage: "İşlem bekliyor", elapsed: "1 dk" }} />);
      expect(html).toContain(label);
      expect(html).not.toContain("disabled");
    }
  });

  it("does not enable cancellation without a backend command", () => {
    const html = renderToString(<JobIndicator initialOpen job={{ id: "job_2", state: "RUNNING", stage: "Kaynak doğrulanıyor", elapsed: "24 sn" }} />);

    expect(html).toContain("disabled");
  });

  it("keeps retry unavailable until a real retry command exists", () => {
    const html = renderToString(<JobIndicator initialOpen job={{ id: "job_failed", state: "FAILED", stage: "Analiz tamamlanamadı", elapsed: "1 dk" }} />);

    expect(html).toContain("Başarısız adımı yeniden dene");
    expect(html).toContain("disabled");
  });

  it("enables retry only for a job with durable inputs", () => {
    const html = renderToString(<JobIndicator initialOpen onRetry={async () => {}} job={{ id: "job_failed", state: "FAILED", stage: "Kaynak işlenemedi", elapsed: "1 dk", failureCode: "CSV_PARSE_ERROR", retryable: true }} />);

    expect(html).toContain("Başarısız adımı yeniden dene");
    expect(html).toContain("CSV dosyası okunamadı");
    expect(html).toContain("Başlık içeren, UTF-8 kodlu CSV dosyasını yeniden yükleyin.");
    expect(html).toContain("Girdiler korunuyor; bu adımı güvenle yeniden deneyebilirsiniz.");
    expect(html).not.toContain("CSV_PARSE_ERROR");
    expect(html).not.toContain("disabled");
  });

  it("locks retry immediately, releases it after an error, and prevents a second accepted retry", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const firstAttempt = deferred<void>();
    let attempts = 0;
    const onRetry = vi.fn(() => {
      attempts += 1;
      return attempts === 1 ? firstAttempt.promise : Promise.resolve();
    });
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => {
      root.render(<JobIndicator initialOpen onRetry={onRetry} job={{ id: "job_retry_lock", state: "FAILED", stage: "Kaynak işlenemedi", elapsed: "1 dk", retryable: true }} />);
    });

    const firstButton = host.querySelector<HTMLButtonElement>(".job-drawer-actions > .ui-button");
    await act(async () => {
      firstButton?.click();
      firstButton?.click();
    });
    expect(onRetry).toHaveBeenCalledTimes(1);
    expect(firstButton?.disabled).toBe(true);
    expect(firstButton?.getAttribute("aria-busy")).toBe("true");
    expect(firstButton?.textContent).toContain("Yeniden kuyruğa alınıyor");

    await act(async () => firstAttempt.reject(new Error("Bağlantı kesildi.")));
    const retryButton = host.querySelector<HTMLButtonElement>(".job-drawer-actions > .ui-button");
    expect(host.querySelector(".job-action-error")?.textContent).toBe("Bağlantı kesildi.");
    expect(retryButton?.disabled).toBe(false);

    await act(async () => retryButton?.click());
    expect(onRetry).toHaveBeenCalledTimes(2);
    expect(host.textContent).toContain("İş aynı girdilerle yeniden kuyruğa alındı.");
    expect(host.querySelector(".job-drawer-actions > .ui-button")).toBeNull();

    await act(async () => root.unmount());
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("sends only one cancel command while the first request is pending", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const pendingCancel = deferred<void>();
    const onCancel = vi.fn(() => pendingCancel.promise);
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => {
      root.render(<JobIndicator initialOpen onCancel={onCancel} job={{ id: "job_cancel_lock", state: "RUNNING", stage: "Kaynak doğrulanıyor", elapsed: "12 sn" }} />);
    });

    const cancelButton = host.querySelector<HTMLButtonElement>(".job-drawer-actions > .secondary-action");
    await act(async () => {
      cancelButton?.click();
      cancelButton?.click();
    });
    expect(onCancel).toHaveBeenCalledTimes(1);
    expect(cancelButton?.disabled).toBe(true);
    expect(cancelButton?.getAttribute("aria-busy")).toBe("true");

    await act(async () => pendingCancel.resolve(undefined));
    expect(host.textContent).toContain("İptal isteği kaydedildi");
    expect(host.querySelector(".job-drawer-actions > .secondary-action")).toBeNull();

    await act(async () => root.unmount());
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("offers retry again if the same accepted job later fails again", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const onRetry = vi.fn(async () => {});
    const host = document.createElement("div");
    const root = createRoot(host);
    const renderJob = (state: "FAILED" | "QUEUED") => root.render(<JobIndicator initialOpen onRetry={onRetry} job={{
      id: "job_retry_cycle", state, stage: state === "FAILED" ? "Kaynak işlenemedi" : "Yeniden sıraya alındı", elapsed: "1 dk", retryable: true,
    }} />);

    await act(async () => renderJob("FAILED"));
    await act(async () => host.querySelector<HTMLButtonElement>(".job-drawer-actions > .ui-button")?.click());
    expect(host.querySelector(".job-drawer-actions > .ui-button")).toBeNull();

    await act(async () => renderJob("QUEUED"));
    await act(async () => renderJob("FAILED"));
    expect(host.querySelector<HTMLButtonElement>(".job-drawer-actions > .ui-button")?.disabled).toBe(false);

    await act(async () => root.unmount());
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("summarizes multiple project jobs in one drawer", () => {
    const html = renderToString(<JobIndicator initialOpen jobs={[
      { id: "job_1", state: "QUEUED", stage: "Kaynak içe aktarılıyor", elapsed: "2 dk" },
      { id: "job_2", state: "RUNNING", stage: "Analiz adımları çalışıyor", elapsed: "8 sn" },
    ]} />);

    expect(html).toContain("Arka plan işleri");
    expect(html).toContain("Analiz adımları çalışıyor");
    expect(html).toContain("2 iş sürüyor");
    expect(html).toContain("Arka plan işleri: İşleniyor, 2 iş sürüyor. Seçili aşama: Analiz adımları çalışıyor");
  });

  it("shows project-scoped queue pressure without exposing a global queue size", () => {
    const html = renderToString(<JobIndicator initialOpen queue={{ queuedCount: 4, runningCount: 1, oldestQueuedAt: "2020-01-01T00:00:00Z" }} jobs={[
      { id: "job_running", state: "RUNNING", stage: "Analiz çalışıyor", elapsed: "Az önce" },
      { id: "job_queued", state: "QUEUED", stage: "Sırada bekliyor", elapsed: "Az önce" },
    ]} />);

    expect(html).toContain("Proje iş kuyruğu");
    expect(html).toContain("İş yükü arttı");
    expect(html).toContain("4 iş sırada · 1 işleniyor");
    expect(html).toContain("5 iş sürüyor");
    expect(html).toContain("Arka plan işleri: İşleniyor, 5 iş sürüyor. Seçili aşama: Analiz çalışıyor");
    expect(html).toContain("En eski iş");
    expect(html).not.toContain("En eski iş Az önce");
    expect(html).not.toContain("Redis");
  });

  it("does not add queue chrome when no work is waiting", () => {
    const html = renderToString(<JobIndicator initialOpen queue={{ queuedCount: 0, runningCount: 1 }} job={{ id: "job_running", state: "RUNNING", stage: "Analiz çalışıyor", elapsed: "Az önce" }} />);

    expect(html).not.toContain("Proje iş kuyruğu");
    expect(html).not.toContain("Kuyruk ilerliyor");
  });

  it("keeps a fresh queue age natural inside the sentence", () => {
    const html = renderToString(<JobIndicator initialOpen queue={{ queuedCount: 1, runningCount: 0, oldestQueuedAt: new Date().toISOString() }} job={{ id: "job_queued", state: "QUEUED", stage: "Dosya yüklendi", elapsed: "Az önce" }} />);

    expect(html).toContain("Kuyruk ilerliyor");
    expect(html).toContain("En eski iş az önce sıraya alındı.");
  });

  it("does not report completion while active work sits outside visible history", () => {
    const html = renderToString(<JobIndicator initialOpen queue={{ queuedCount: 1, runningCount: 0, oldestQueuedAt: new Date().toISOString() }} job={{ id: "job_history", state: "COMPLETED", stage: "Analiz tamamlandı", elapsed: "1 dk önce" }} />);

    expect(html).toContain('aria-label="Arka plan işleri: Sırada, 1 iş sırada. Seçili aşama: Analiz tamamlandı"');
    expect(html).toContain("job-trigger-icon is-queued");
    expect(html).toContain("Sırada");
    expect(html).toContain("Analiz tamamlandı");
  });

  it("reports processing when only the project summary can see a running job", () => {
    const html = renderToString(<JobIndicator queue={{ queuedCount: 0, runningCount: 1 }} job={{ id: "job_history", state: "COMPLETED", stage: "Rapor hazır", elapsed: "2 dk önce" }} />);

    expect(html).toContain('aria-label="Arka plan işleri: İşleniyor, 1 iş işleniyor. Seçili aşama: Rapor hazır"');
    expect(html).toContain("job-trigger-icon is-running");
  });

  it("groups project-wide analysis with its source-level analysis jobs", () => {
    const html = renderToString(<JobIndicator initialOpen jobs={[
      { id: "job_project", state: "RUNNING", stage: "Kaynaklar tek tek analiz ediliyor", elapsed: "12 sn", scope: "project", jobGroupId: "job_project" },
      { id: "job_source_1", state: "COMPLETED", stage: "Analiz tamamlandı", elapsed: "8 sn", scope: "source", parentJobId: "job_project", jobGroupId: "job_project" },
      { id: "job_source_2", state: "RUNNING", stage: "Kontroller çalışıyor", elapsed: "4 sn", scope: "source", parentJobId: "job_project", jobGroupId: "job_project" },
    ]} />);

    expect(html).toContain("Kaynaklar tek tek analiz ediliyor");
    expect(html).toContain("2 kaynak işi · 1 sürüyor");
    expect(html).toContain("job-group-summary");
    expect(html).toContain("1 çalışıyor · 1 tamamlandı");
    expect(html).toContain("Kontroller çalışıyor");
  });

  it("summarizes source job outcomes without hiding review or failure states", () => {
    const summary = jobGroupSummary([
      { id: "done", state: "COMPLETED", stage: "Analiz tamamlandı", elapsed: "10 sn" },
      { id: "running", state: "RUNNING", stage: "Kontroller çalışıyor", elapsed: "4 sn" },
      { id: "review", state: "WAITING_FOR_REVIEW", stage: "Temizleme onayı bekliyor", elapsed: "1 dk" },
      { id: "failed", state: "FAILED", stage: "Kanıt kaydedilemedi", elapsed: "2 dk" },
    ]);

    expect(summary).toEqual({ completed: 1, failed: 1, review: 1, running: 1, queued: 0, attention: 2, processing: 1, total: 4 });
  });

  it("does not fold unrelated source jobs into the project analysis group", () => {
    const html = renderToString(<JobIndicator initialOpen jobs={[
      { id: "job_project", state: "RUNNING", stage: "Kaynaklar tek tek analiz ediliyor", elapsed: "12 sn", scope: "project", jobGroupId: "job_project" },
      { id: "job_source_1", state: "RUNNING", stage: "Kontroller çalışıyor", elapsed: "4 sn", scope: "source", parentJobId: "job_project", jobGroupId: "job_project" },
      { id: "job_source_other", state: "RUNNING", stage: "Ayrı analiz çalışıyor", elapsed: "2 sn", scope: "source", jobGroupId: "other_group" },
    ]} />);

    expect(html).toContain("1 kaynak işi · 1 sürüyor");
    expect(html).toContain("Ayrı analiz çalışıyor");
  });

  it("selects a retryable failure ahead of running work", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => {
      root.render(<JobIndicator initialOpen onRetry={async () => {}} jobs={[
        { id: "job_running", state: "RUNNING", stage: "Analiz çalışıyor", elapsed: "8 sn" },
        { id: "job_failed", state: "FAILED", stage: "Dışa aktarım tamamlanamadı", elapsed: "1 dk", failureCode: "EXPORT_WRITE_FAILED", retryable: true },
      ]} />);
    });

    const failedJob = host.querySelector<HTMLButtonElement>('button[aria-label="Dışa aktarım tamamlanamadı ayrıntılarını göster"]');
    expect(failedJob?.getAttribute("aria-pressed")).toBe("true");
    expect(host.querySelector<HTMLButtonElement>('button[aria-label="Analiz çalışıyor ayrıntılarını göster"]')?.getAttribute("aria-pressed")).toBe("false");
    expect(host.textContent).toContain("1 iş müdahale bekliyor");
    expect(host.textContent).toContain("İşlem tamamlanamadı");
    expect(host.textContent).not.toContain("EXPORT_WRITE_FAILED");
    expect(host.textContent).toContain("Başarısız adımı yeniden dene");
    expect(host.querySelector<HTMLButtonElement>(".job-drawer-actions > .ui-button")?.disabled).toBe(false);

    await act(async () => root.unmount());
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("keeps dense job history scrollable while selected failure actions stay reachable", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const host = document.createElement("div");
    const root = createRoot(host);
    const sourceJobs = Array.from({ length: 10 }, (_, index) => ({
      id: `job_source_${index}`,
      state: index === 9 ? "FAILED" as const : "COMPLETED" as const,
      stage: index === 9 ? "Yoğun veri kaynağı işlenemedi" : `Veri kaynağı ${index + 1} tamamlandı`,
      elapsed: `${index + 4} sn`,
      scope: "source" as const,
      parentJobId: "job_project",
      jobGroupId: "job_project",
      failureCode: index === 9 ? "SOURCE_PARSE_FAILED" : undefined,
      retryable: index === 9,
    }));

    await act(async () => {
      root.render(<JobIndicator initialOpen onRetry={async () => {}} jobs={[
        { id: "job_project", state: "RUNNING", stage: "Kaynaklar tek tek analiz ediliyor", elapsed: "1 dk", scope: "project", jobGroupId: "job_project" },
        ...sourceJobs,
      ]} />);
    });

    const failedJob = host.querySelector<HTMLButtonElement>('button[aria-label="Yoğun veri kaynağı işlenemedi ayrıntılarını göster"]');
    await act(async () => failedJob?.click());

    const body = host.querySelector(".job-drawer-body");
    const actions = host.querySelector(".job-drawer-actions");
    expect(body?.querySelectorAll(".job-row")).toHaveLength(11);
    expect(body?.textContent).toContain("İşlem tamamlanamadı");
    expect(body?.textContent).not.toContain("SOURCE_PARSE_FAILED");
    expect(body?.querySelector(".ui-button")).toBeNull();
    expect(actions?.querySelector<HTMLButtonElement>(".ui-button")?.disabled).toBe(false);

    await act(async () => root.unmount());
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("keeps keyboard focus inside the drawer and restores it after Escape", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const host = document.createElement("div");
    document.body.appendChild(host);
    const root = createRoot(host);

    await act(async () => {
      root.render(<JobIndicator onRetry={async () => {}} job={{ id: "job_failed", state: "FAILED", stage: "Kaynak işlenemedi", elapsed: "1 dk", retryable: true }} />);
    });

    const trigger = host.querySelector<HTMLButtonElement>(".job-trigger");
    await act(async () => trigger?.click());

    const closeButton = host.querySelector<HTMLButtonElement>('[aria-label="İş ayrıntılarını kapat"]');
    const retryButton = host.querySelector<HTMLButtonElement>(".job-drawer-actions > .ui-button");
    expect(document.activeElement).toBe(closeButton);
    expect(trigger?.getAttribute("aria-expanded")).toBe("true");

    await act(async () => {
      retryButton?.focus();
      document.dispatchEvent(new KeyboardEvent("keydown", { key: "Tab", bubbles: true }));
    });
    expect(document.activeElement).toBe(closeButton);

    await act(async () => {
      closeButton?.focus();
      document.dispatchEvent(new KeyboardEvent("keydown", { key: "Tab", shiftKey: true, bubbles: true }));
    });
    expect(document.activeElement).toBe(retryButton);

    await act(async () => document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })));
    expect(host.querySelector(".job-drawer")).toBeNull();
    expect(trigger?.getAttribute("aria-expanded")).toBe("false");
    expect(document.activeElement).toBe(trigger);

    await act(async () => root.unmount());
    host.remove();
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("locks mobile page scroll and closes from the backdrop without losing the trigger", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    vi.stubGlobal("matchMedia", vi.fn(() => ({
      matches: true,
      media: "(max-width: 767px)",
      onchange: null,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })));
    document.body.style.overflow = "auto";
    const host = document.createElement("div");
    document.body.appendChild(host);
    const root = createRoot(host);

    await act(async () => {
      root.render(<JobIndicator job={{ id: "job_running", state: "RUNNING", stage: "Kaynak doğrulanıyor", elapsed: "12 sn" }} />);
    });

    const trigger = host.querySelector<HTMLButtonElement>(".job-trigger");
    await act(async () => trigger?.click());
    expect(host.querySelector(".job-drawer-backdrop")).not.toBeNull();
    expect(document.body.style.overflow).toBe("hidden");

    await act(async () => host.querySelector<HTMLElement>(".job-drawer-backdrop")?.click());
    expect(host.querySelector(".job-drawer")).toBeNull();
    expect(document.body.style.overflow).toBe("auto");
    expect(document.activeElement).toBe(trigger);

    await act(async () => root.unmount());
    host.remove();
    document.body.style.overflow = "";
    vi.unstubAllGlobals();
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });
});
