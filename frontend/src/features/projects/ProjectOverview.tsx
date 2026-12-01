import { useEffect, useState } from "react";
import { ArrowRight, Check, CircleAlert, ClipboardList, FileImage, FileSearch, FileText, ListChecks, RefreshCw, Sparkles } from "lucide-react";
import { listProjectInsights, type ProjectInsight } from "../insights/insightApi";
import { listProjectDatasets, listProjectSourceInventory, type ProjectSourceInventoryItem } from "./projectDatasetApi";
import { listProjectPendingReviews, type PendingReview } from "../review/reviewApi";
import { subscribeProjectDataUpdates } from "../../projectDataUpdates";
import { getProjectOverviewStatus } from "./projectOverviewState";
import "./ProjectOverview.css";

type OverviewData = {
  insights: ProjectInsight[];
  datasets: Array<{ id: string; name: string }>;
  reviews: PendingReview[];
  sources: ProjectSourceInventoryItem[];
};

type OverviewSection = keyof OverviewData;

type Props = {
  workspaceId: string;
  projectId: string;
  projectName: string;
  onOpenInsights: () => void;
  onOpenData: () => void;
  onOpenReviews: () => void;
  initialData?: Partial<OverviewData>;
  insightsSignal?: AbortSignal;
  reviewsSignal?: AbortSignal;
};

const emptyData: OverviewData = { insights: [], datasets: [], reviews: [], sources: [] };
const allSections: OverviewSection[] = ["insights", "datasets", "reviews", "sources"];
const sectionLabel: Record<OverviewSection, string> = {
  insights: "içgörüler",
  datasets: "veri setleri",
  reviews: "kararlar",
  sources: "kaynak envanteri",
};

const sourceStatus = (source: ProjectSourceInventoryItem) => source.readiness === "READY"
  ? { label: "Hazır", tone: "ready" }
  : { label: "İnceleme gerekli", tone: "review" };

const confidence = (source: ProjectSourceInventoryItem) => source.ocrConfidence === undefined
  ? "—"
  : `%${new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 0 }).format(source.ocrConfidence)}`;

const flowIcons = [FileText, ClipboardList, FileSearch, Sparkles];

export function ProjectOverview({ workspaceId, projectId, projectName, onOpenInsights, onOpenData, onOpenReviews, initialData, insightsSignal, reviewsSignal }: Props) {
  const [data, setData] = useState<OverviewData>({ ...emptyData, ...initialData });
  const [loading, setLoading] = useState(!initialData);
  const [error, setError] = useState("");
  const [failedSections, setFailedSections] = useState<OverviewSection[]>([]);
  const [retryingSections, setRetryingSections] = useState<OverviewSection[]>([]);
  const [reloadRequest, setReloadRequest] = useState<{ id: number; scope: string; sections: OverviewSection[] }>({ id: 0, scope: "", sections: [] });
  const scope = `${workspaceId}:${projectId}`;

  useEffect(() => subscribeProjectDataUpdates((update) => {
    if (update.workspaceId !== workspaceId || update.projectId !== projectId) return;
    setData((current) => update.section === "insights"
      ? { ...current, insights: update.data as ProjectInsight[] }
      : { ...current, reviews: update.data as PendingReview[] });
    setFailedSections((current) => current.filter((section) => section !== update.section));
    setRetryingSections((current) => current.filter((section) => section !== update.section));
    setError("");
  }), [workspaceId, projectId]);

  useEffect(() => {
    let cancelled = false;
    const datasetsController = new AbortController();
    const sourcesController = new AbortController();
    const requestedSections = reloadRequest.scope === scope && reloadRequest.sections.length ? reloadRequest.sections : allSections;
    const requested = new Set(requestedSections);
    const partialRetry = requestedSections.length < allSections.length;
    if (partialRetry) {
      setRetryingSections(requestedSections);
    } else {
      setLoading(true);
      setError("");
      setFailedSections([]);
      setData({ ...emptyData, ...initialData });
    }
    void Promise.allSettled([
      requested.has("insights") ? listProjectInsights(workspaceId, projectId, fetch, insightsSignal) : Promise.resolve(undefined),
      requested.has("datasets") ? listProjectDatasets(workspaceId, projectId, fetch, datasetsController.signal) : Promise.resolve(undefined),
      requested.has("reviews") ? listProjectPendingReviews(workspaceId, projectId, fetch, reviewsSignal) : Promise.resolve(undefined),
      requested.has("sources") ? listProjectSourceInventory(workspaceId, projectId, fetch, sourcesController.signal) : Promise.resolve(undefined),
    ])
      .then(([insights, datasets, reviews, sources]) => {
        if (cancelled) return;
        const results = { insights, datasets, reviews, sources };
        const failures = (Object.entries(results) as Array<[OverviewSection, PromiseSettledResult<OverviewData[OverviewSection] | undefined>]>)
          .filter(([section, result]) => requested.has(section) && result.status === "rejected")
          .map(([section]) => section);
        setData((current) => ({
          insights: requested.has("insights") && insights.status === "fulfilled" && insights.value ? insights.value : current.insights,
          datasets: requested.has("datasets") && datasets.status === "fulfilled" && datasets.value ? datasets.value : current.datasets,
          reviews: requested.has("reviews") && reviews.status === "fulfilled" && reviews.value ? reviews.value : current.reviews,
          sources: requested.has("sources") && sources.status === "fulfilled" && sources.value ? sources.value : current.sources,
        }));
        setFailedSections((current) => [...current.filter((section) => !requested.has(section)), ...failures]);
        if (!partialRetry && failures.length === allSections.length) setError("Proje özeti şu anda yüklenemedi. Verileriniz korunuyor; sayfayı yenileyip tekrar deneyebilirsiniz.");
      })
      .finally(() => {
        if (!cancelled) {
          if (!partialRetry) setLoading(false);
          setRetryingSections([]);
        }
      });
    return () => { cancelled = true; datasetsController.abort(); sourcesController.abort(); };
  }, [workspaceId, projectId, reloadRequest.id, insightsSignal, reviewsSignal]);

  function requestReload(sections: OverviewSection[]) {
    setReloadRequest((current) => ({ id: current.id + 1, scope, sections }));
  }

  const sources = data.sources.length
    ? data.sources
    : data.datasets.map((dataset) => ({
        id: dataset.id,
        name: dataset.name,
        sourceType: "TABLE" as const,
        readiness: "READY" as const,
        readinessReason: "Kaynak eklendi",
        analysisParticipation: undefined,
        summary: { itemCount: 0, fieldCount: 0, qualityIssueCount: 0 },
      }));
  const structuredCount = sources.reduce((total, source) => total + source.summary.itemCount, 0);
  const overviewStatus = getProjectOverviewStatus({
    sourceCount: sources.length,
    reviewSourceCount: sources.filter((source) => source.readiness === "REVIEW_REQUIRED").length,
    structuredCount,
    eligibleSourceCount: sources.filter((source) => source.analysisParticipation === "ELIGIBLE").length,
    reviewCount: data.reviews.length,
    insightCount: data.insights.length,
  });
  const sourceDataUnavailable = failedSections.includes("datasets") && failedSections.includes("sources");
  const displayedFlow = overviewStatus.flow.map((step, index) => {
    const unavailable = sourceDataUnavailable && index < 3 || failedSections.includes("insights") && index > 1;
    return unavailable ? { ...step, value: "Yüklenemedi", state: "pending" as const } : step;
  });
  const actionReliable = !failedSections.length || (!failedSections.includes("reviews") && data.reviews.length > 0);
  const actionByTarget = { data: onOpenData, reviews: onOpenReviews, insights: onOpenInsights };
  const onOpenNextAction = actionByTarget[overviewStatus.actionTarget];

  return (
    <section className="project-overview dashboard-overview" aria-labelledby="project-overview-title">
      <header className="dashboard-hero">
        <div>
          <div className="dashboard-title-row">
            <h1 id="project-overview-title">{projectName}</h1>
            <span className={`project-health is-${failedSections.length ? "review" : overviewStatus.tone}`}>{failedSections.length ? "Kısmi görünüm" : overviewStatus.label}</span>
          </div>
          <p>{failedSections.length ? "Erişilebilen proje bilgileri gösteriliyor; alınamayan bölümler aşağıda belirtiliyor." : overviewStatus.description}</p>
        </div>
      </header>

      {loading ? (
        <div className="overview-skeleton dashboard-skeleton" aria-live="polite" aria-label="Proje özeti hazırlanıyor"><span/><span/><span/></div>
      ) : error ? (
        <section className="overview-error" role="alert">
          <CircleAlert size={20} aria-hidden="true"/>
          <div><strong>Proje özeti yüklenemedi</strong><p>{error}</p></div>
          <button type="button" className="secondary-action" onClick={() => requestReload(allSections)}><RefreshCw size={15} aria-hidden="true"/> Tekrar dene</button>
        </section>
      ) : (
        <>
          {failedSections.length > 0 && <section className="overview-partial-warning" role="status"><CircleAlert size={19} aria-hidden="true"/><div><strong>Bazı bilgiler yenilenemedi</strong><p>Şu bölümler geçici olarak alınamadı: {failedSections.map((section) => sectionLabel[section]).join(", ")}. Diğer bilgiler güncel sonuçlarla gösteriliyor.</p></div><button type="button" className="secondary-action" disabled={retryingSections.length > 0} onClick={() => requestReload(failedSections)}><RefreshCw size={15} aria-hidden="true"/> {retryingSections.length ? "Eksik bilgiler yenileniyor…" : "Eksik bilgileri yenile"}</button></section>}
          <ol className="project-flow" aria-label="Proje iş akışı">
            {displayedFlow.map((step, index) => {
              const Icon = flowIcons[index];
              return (
                <li className={`is-${step.state}`} key={step.label}>
                  <span className="flow-icon"><Icon size={21} aria-hidden="true" /></span>
                  <div><small>{step.label}</small><strong>{step.value}</strong></div>
                </li>
              );
            })}
          </ol>

          {actionReliable ? <section className={`project-command is-${overviewStatus.tone}`} aria-labelledby="next-action-title">
            <div className="next-action-icon"><ListChecks size={22} aria-hidden="true" /></div>
            <div className="project-command-copy">
              <span>Sonraki adım</span>
              <h3 id="next-action-title">{overviewStatus.actionTitle}</h3>
              <p>{overviewStatus.actionDescription}</p>
            </div>
            <button type="button" className="ui-button" onClick={onOpenNextAction}>
              {overviewStatus.actionLabel} <ArrowRight size={16} aria-hidden="true" />
            </button>
          </section> : null}

          <section className="source-status" aria-labelledby="source-status-title">
            <div className="dashboard-panel-heading">
              <div><h3 id="source-status-title">Kaynak durumu</h3><p>Her kaynak kendi hazırlık durumu ve güven bilgisiyle gösterilir.</p></div>
            </div>
            {sources.length ? (
              <div className="source-table-wrap">
                <table className="source-table">
                  <thead><tr><th scope="col">Kaynak adı</th><th scope="col">İçerik</th><th scope="col">OCR güveni</th><th scope="col">Durum</th></tr></thead>
                  <tbody>
                    {sources.slice(0, 5).map((source) => {
                      const status = sourceStatus(source);
                      return (
                        <tr key={source.id}>
                          <td><span className="source-name"><FileImage size={17} aria-hidden="true" />{source.name}</span></td>
                          <td>{source.summary.itemCount ? `${source.summary.itemCount} kayıt` : source.sourceType === "IMAGE" ? "Görsel" : "Veri kaynağı"}</td>
                          <td>{confidence(source)}</td>
                          <td><span className={`source-state ${status.tone}`}>{status.tone === "ready" ? <Check size={14} aria-hidden="true" /> : <CircleAlert size={14} aria-hidden="true" />}{status.label}</span></td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            ) : sourceDataUnavailable ? (
              <div className="source-status-empty is-unavailable"><CircleAlert size={22} aria-hidden="true" /><div><strong>Kaynak bilgisi yüklenemedi</strong><p>Kaynaklarınız değişmedi. Eksik bilgileri yenileyerek tekrar kontrol edin.</p></div></div>
            ) : (
              <div className="source-status-empty"><FileImage size={22} aria-hidden="true" /><div><strong>Henüz kaynak eklenmedi</strong><p>Görsel, belge veya tablo ekleyerek bu projenin çalışma alanını başlatın.</p></div></div>
            )}
            <button type="button" className="source-link" onClick={onOpenData}>Tüm kaynakları görüntüle <ArrowRight size={16} aria-hidden="true" /></button>
          </section>

          <section className="project-activity" aria-labelledby="project-activity-title">
            <h3 id="project-activity-title">Proje etkinlikleri</h3>
            <div className="activity-row">
              <span className="activity-icon"><FileText size={20} aria-hidden="true" /></span>
              <div><strong>{sourceDataUnavailable ? "Kaynak etkinliği yüklenemedi" : sources.length ? `${sources.length} kaynak bu projeye eklendi` : "Proje oluşturuldu"}</strong><p>{sourceDataUnavailable ? "Proje kayıtları korunuyor; kaynak bilgilerini yeniden yükleyin." : sources.length ? "Kaynaklar incelenmeye ve yapılandırılmaya hazır." : "İlk kaynağınızı ekleyerek analize başlayabilirsiniz."}</p></div>
              <button type="button" className="source-link" onClick={onOpenInsights}>Tüm etkinlikleri görüntüle <ArrowRight size={16} aria-hidden="true" /></button>
            </div>
          </section>
        </>
      )}
    </section>
  );
}
