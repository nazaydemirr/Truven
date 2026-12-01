import { useEffect, useState } from "react";
import { CircleAlert, Database, FileSearch, MessageCircle, RefreshCw, Search, ShieldCheck } from "lucide-react";
import { Status } from "../../components/ui/Status";
import { createProjectConnection, getAIExplanationJob, getAskAIJob, getProjectInsightWorkspaceOverview, listProjectConnections, listProjectDatasets, listProjectInsights, startAIExplanationJob, startAskAIJob, type AIExplanation, type ConnectionRecord, type InsightWorkspaceItem, type InsightWorkspaceOverview, type ProjectDataset, type ProjectInsight } from "./insightApi";

type ContextProps = { companyName?: string; projectName?: string; workspaceId?: string; projectId?: string };
const contextCrumb = ({ companyName, projectName }: ContextProps, screen: string) => `${companyName ?? "Şirket seçilmedi"} / ${projectName ?? "Proje seçilmedi"} / ${screen}`;
const workspace = (value?: string) => value ?? "00000000-0000-0000-0000-000000000001";
const formatDataset = (datasets: ProjectDataset[], id: string) => datasets.find((dataset) => dataset.id === id)?.name ?? "Veri seti";
const traceLabel = (key: string) => ({ dataset_version: "Veri sürümü", filters: "Filtreler", tool: "Hesaplama aracı", source_scope: "Kaynak kapsamı" }[key] ?? key);
const formatMetric = (value: unknown) => typeof value === "number" ? new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 2 }).format(value) : "—";
type EvidenceStrength = { label: string; help: string; tone: "success" | "warning" | "info" };
const evidenceStrength = (insight: InsightWorkspaceItem): EvidenceStrength => {
  const summary = insight.evidence.summary as { sample?: unknown; text_count?: unknown } | undefined;
  const sample = Number(summary?.sample ?? summary?.text_count ?? 0);
  const score = insight.result.confidence.score;
  if (sample >= 10 && score >= 70) return { label: "Karar için yeterli kanıt", help: "Birden fazla kayıtta doğrulanmış bulgu.", tone: "success" };
  if (sample >= 3 && score >= 50) return { label: "Kontrol ederek kullanın", help: "İlk yönü gösterir; kaynak kayıtlarla birlikte değerlendirin.", tone: "info" };
  return { label: "Ek kontrol gerekli", help: "Karara geçmeden önce daha fazla kayıt veya doğrulama gerekir.", tone: "warning" };
};
const aiUnavailableMessage = (errorCode: string | null) => {
  if (errorCode === "LLM_NOT_CONFIGURED") return "Yapay zekâ bağlantısı henüz yapılandırılmadı. Uygulama ayarlarını tamamladığınızda bu içgörüyü açıklayabilirsiniz.";
  if (errorCode === "LLM_TEMPORARILY_UNAVAILABLE") return "Yapay zekâ servisine şu anda ulaşılamıyor. Bağlantıyı ve model erişimini kontrol edip yeniden deneyin.";
  return "Yapay zekâ yanıtı şu anda kullanılamıyor. Kanıtı ve hesabı inceleyip daha sonra yeniden deneyin.";
};
const aiRejectedMessage = (errorCode: string | null) => {
  if (errorCode === "LLM_OUTPUT_OUTSIDE_EVIDENCE") return "Yapay zekâ yanıtı kanıtta bulunmayan bir sayı içerdiği için yayınlanmadı.";
  if (errorCode === "LLM_OUTPUT_CAUSAL_CLAIM") return "Yapay zekâ yanıtı kanıtlanmamış bir nedensellik iddiası içerdiği için yayınlanmadı.";
  if (errorCode === "LLM_OUTPUT_PII") return "Yapay zekâ yanıtı kişisel veri içerdiği için yayınlanmadı.";
  return "Yapay zekâ yanıtı gerekli yapı ve kanıt kurallarını karşılamadığı için yayınlanmadı.";
};
const concise = (value: string, limit: number) => value.length <= limit ? value : `${value.slice(0, limit).replace(/\s+\S*$/, "")}…`;
type InsightDataSection = "datasets" | "overview";
const allInsightDataSections: InsightDataSection[] = ["datasets", "overview"];
const insightDataSectionLabel: Record<InsightDataSection, string> = { datasets: "veri setleri", overview: "içgörüler" };
const insightPollDelay = 900;
const wait = (ms: number) => new Promise((resolve) => window.setTimeout(resolve, ms));
async function waitForAskAIAnswer(workspaceId: string, projectId: string, jobId: string): Promise<AIExplanation> {
  for (let attempt = 0; attempt < 45; attempt += 1) {
    await wait(insightPollDelay);
    const current = await getAskAIJob(workspaceId, projectId, jobId);
    window.dispatchEvent(new Event("truven:jobs-updated"));
    if (current.state === "FAILED") throw new Error("Kanıta dayalı yanıt hazırlanamadı. Arka plan işleri panelinden hata kodunu kontrol edin.");
    if (current.state === "COMPLETED" && current.result) return current.result;
  }
  throw new Error("Yanıt arka planda hazırlanıyor. Sonucu üst çubuktaki arka plan işleri panelinden izleyebilirsiniz.");
}

function AIAnswer({ answer }: { answer: AIExplanation }) {
  if (answer.state !== "completed" || !answer.content) return <p>{answer.state === "unavailable" ? aiUnavailableMessage(answer.errorCode) : aiRejectedMessage(answer.errorCode)}</p>;
  const evidence = answer.content.evidence ?? answer.content.summary;
  const actionReason = answer.content.action_reason ?? "Bu adım, gördüğünüz farkın nedenini daha iyi anlamanıza yardımcı olur.";
  const hasDistinctEvidence = evidence.trim().replace(/\s+/g, " ") !== answer.content.summary.trim().replace(/\s+/g, " ");
  return <div className="ai-answer"><section><h2>İlk olarak ne yapmalısınız?</h2><p>{concise(answer.content.next_check, 180)}</p><p className="ai-answer-reason"><strong>Neden?</strong> {concise(actionReason, 180)}</p></section><section><h2>Ne gördük?</h2><p>{concise(answer.content.summary, 220)}</p></section>{hasDistinctEvidence && <section><h2>Bunu neye dayanarak söylüyoruz?</h2><p>{concise(evidence, 220)}</p></section>}<details><summary>Bu sonucu kullanırken dikkat edin</summary><p>{answer.content.limitations.join(" ")}</p></details></div>;
}

function InsightMeasureSummary({ insight }: { insight: ProjectInsight }) {
  const summary = insight.evidence.summary;
  if (summary?.kind !== "metric_breakdown") return null;
  const topSegment = summary.top_segment as { column?: string; value?: string; total?: number; share?: number } | null | undefined;
  return <dl className="insight-measures" aria-label="İçgörüde kullanılan temel ölçüler">
    <div><dt>Toplam</dt><dd>{formatMetric(summary.total)}</dd></div>
    <div><dt>Kayıt başına ortalama</dt><dd>{formatMetric(summary.average)}</dd></div>
    <div><dt>Örneklem</dt><dd>{formatMetric(summary.sample)} kayıt</dd></div>
    {topSegment?.value && <div><dt>En yüksek katkı</dt><dd>{topSegment.value} · %{formatMetric(topSegment.share)}</dd></div>}
  </dl>;
}

export function Connections({ initialConnections = [], initialDatasets = [], ...props }: ContextProps & { initialConnections?: ConnectionRecord[]; initialDatasets?: ProjectDataset[] }) {
  const [datasets, setDatasets] = useState(initialDatasets); const [records, setRecords] = useState(initialConnections);
  const [left, setLeft] = useState(initialDatasets[0]?.id ?? ""); const [right, setRight] = useState(initialDatasets[1]?.id ?? ""); const [error, setError] = useState(""); const [creating, setCreating] = useState(false);
  useEffect(() => { let cancelled = false; setDatasets([]); setRecords([]); setLeft(""); setRight(""); if (!props.projectId) return () => { cancelled = true; }; void Promise.all([listProjectDatasets(workspace(props.workspaceId), props.projectId), listProjectConnections(workspace(props.workspaceId), props.projectId)]).then(([nextDatasets, nextRecords]) => { if (!cancelled) { setDatasets(nextDatasets); setRecords(nextRecords); setLeft(nextDatasets[0]?.id || ""); setRight(nextDatasets[1]?.id || ""); } }).catch((reason: Error) => { if (!cancelled) setError(reason.message); }); return () => { cancelled = true; }; }, [props.workspaceId, props.projectId]);
  async function create() { if (!props.projectId || !left || !right || left === right) return; setCreating(true); setError(""); try { const record = await createProjectConnection(workspace(props.workspaceId), props.projectId, left, right); setRecords((items) => [record, ...items]); } catch (reason) { setError(reason instanceof Error ? reason.message : "Bağlantı oluşturulamadı."); } finally { setCreating(false); } }
  return <section className="insight-workspace"><header className="page-heading"><p className="crumb">{contextCrumb(props, "Bağlantılar")}</p><h1>Veri seti bağlantıları</h1><p>Teknik uyumluluk test edilir; bağlantı nedensellik anlamına gelmez.</p></header>{props.projectId ? <><div className="connection-controls"><label>Sol veri seti<select value={left} onChange={(event) => setLeft(event.target.value)}>{datasets.map((dataset) => <option key={dataset.id} value={dataset.id}>{dataset.name}</option>)}</select></label><label>Sağ veri seti<select value={right} onChange={(event) => setRight(event.target.value)}>{datasets.map((dataset) => <option key={dataset.id} value={dataset.id}>{dataset.name}</option>)}</select></label><button className="ui-button" type="button" disabled={creating || datasets.length < 2 || left === right} onClick={() => void create()}>{creating ? "Test ediliyor…" : "Teknik bağlantıyı test et"}</button></div>{error && <p role="alert">{error}</p>}</> : <p>Bağlantıları görmek için bir proje seçin.</p>}{records.length ? records.map((record) => <article className="evidence-card" key={record.id}><Status tone={record.result.status === "AUTO_APPROVED" ? "success" : "warning"}>{record.result.status === "AUTO_APPROVED" ? "Otomatik onay" : "İnceleme gerekli"}</Status><h2>{formatDataset(datasets, record.leftDatasetId)} ↔ {formatDataset(datasets, record.rightDatasetId)}</h2><dl><div><dt>Anahtar</dt><dd>{record.result.key ?? "Uygun anahtar yok"}</dd></div><div><dt>Kapsam</dt><dd>%{record.result.coverage} kapsama</dd></div><div><dt>İlişki türü</dt><dd>{record.result.cardinality === "ONE_TO_ONE" ? "Bire bir" : record.result.cardinality}</dd></div>{record.result.measures && <><div><dt>Semantik uyum</dt><dd>%{record.result.measures.semantic.score}</dd></div><div><dt>Tür uyumu</dt><dd>{record.result.measures.type.compatible ? "Uyumlu" : "Uyumsuz"} ({record.result.measures.type.left} / {record.result.measures.type.right})</dd></div><div><dt>Zaman ayrıntısı</dt><dd>{record.result.measures.time_granularity.status === "MATCHED" ? "Uyumlu" : record.result.measures.time_granularity.status === "MISMATCH" ? "Uyumsuz" : "Uygulanamaz"}</dd></div></>}</dl><p>{record.result.explanation}</p></article>) : props.projectId && !error && <p>Bu proje için henüz teknik bağlantı kaydı yok.</p>}</section>;
}

export function Insights({ initialInsights = [], initialDatasets = [], initialTrace = false, companyName, projectName, workspaceId, projectId }: ContextProps & { initialInsights?: ProjectInsight[]; initialDatasets?: ProjectDataset[]; initialTrace?: boolean }) {
  const fallbackItems: InsightWorkspaceItem[] = initialInsights.map((item) => ({ ...item, source: { name: formatDataset(initialDatasets, item.datasetId), type: null, kind: null }, summaryKind: (item.evidence.summary as { kind?: string } | undefined)?.kind ?? null, chart: null, recommendation: { title: "Sonraki doğrulama", detail: "Bulguyu kaynak kapsamı ve hesap iziyle inceleyin.", measure: "Aynı kapsamda yeni veriyi kontrol ederek bulgunun sürüp sürmediğini izleyin.", limitations: item.evidence.limitations } }));
  const [datasets, setDatasets] = useState(initialDatasets);
  const [overview, setOverview] = useState<InsightWorkspaceOverview>({ summary: { sourceCount: 0, structuredSourceCount: 0, structuredRecordCount: 0, verifiedInsightCount: fallbackItems.length }, items: fallbackItems });
  const [datasetId, setDatasetId] = useState(initialDatasets[0]?.id ?? "");
  const [selectedId, setSelectedId] = useState<string | null>(initialInsights[0]?.id ?? null);
  const [traceId, setTraceId] = useState<string | null>(initialTrace ? (initialInsights[0]?.id ?? null) : null);
  const [query, setQuery] = useState("");
  const [sourceFilter, setSourceFilter] = useState("all");
  const [confidenceFilter, setConfidenceFilter] = useState("all");
  const [loading, setLoading] = useState(Boolean(projectId) && !initialInsights.length && !initialDatasets.length);
  const [failedSections, setFailedSections] = useState<InsightDataSection[]>([]);
  const [retryingSections, setRetryingSections] = useState<InsightDataSection[]>([]);
  const [reloadRequest, setReloadRequest] = useState<{ id: number; scope: string; sections: InsightDataSection[] }>({ id: 0, scope: "", sections: [] });
  const [error, setError] = useState("");
  const [creating, setCreating] = useState(false);
  const [explainingId, setExplainingId] = useState<string | null>(null);
  const [explanations, setExplanations] = useState<Record<string, AIExplanation>>({});
  const [questionOpen, setQuestionOpen] = useState(false);
  const [question, setQuestion] = useState("");
  const [questionAnswer, setQuestionAnswer] = useState<AIExplanation | null>(null);
  const [asking, setAsking] = useState(false);
  const scope = `${workspace(workspaceId)}:${projectId ?? ""}`;
  useEffect(() => {
    let cancelled = false;
    const initialLoad = reloadRequest.scope !== scope;
    const requestedSections = initialLoad ? allInsightDataSections : reloadRequest.sections;
    const requested = new Set(requestedSections);
    if (initialLoad) {
      setDatasets([]);
      setOverview({ summary: { sourceCount: 0, structuredSourceCount: 0, structuredRecordCount: 0, verifiedInsightCount: 0 }, items: [] });
      setSelectedId(null);
      setExplanations({});
      setFailedSections([]);
      setLoading(Boolean(projectId));
    } else {
      setCreating(true);
      setRetryingSections(requestedSections);
    }
    if (!projectId) {
      setLoading(false);
      setCreating(false);
      setRetryingSections([]);
      return () => { cancelled = true; };
    }
    void Promise.allSettled([
      requested.has("datasets") ? listProjectDatasets(workspace(workspaceId), projectId) : Promise.resolve(undefined),
      requested.has("overview") ? getProjectInsightWorkspaceOverview(workspace(workspaceId), projectId) : Promise.resolve(undefined),
    ]).then(([nextDatasets, nextOverview]) => {
      if (cancelled) return;
      const failures: InsightDataSection[] = [];
      if (requested.has("datasets") && nextDatasets.status === "rejected") failures.push("datasets");
      if (requested.has("overview") && nextOverview.status === "rejected") failures.push("overview");
      if (requested.has("datasets") && nextDatasets.status === "fulfilled" && nextDatasets.value) {
        setDatasets(nextDatasets.value);
        setDatasetId((current) => current || nextDatasets.value?.[0]?.id || "");
      }
      if (requested.has("overview") && nextOverview.status === "fulfilled" && nextOverview.value) {
        setOverview(nextOverview.value);
        setSelectedId((current) => current && nextOverview.value?.items.some((item) => item.id === current) ? current : nextOverview.value?.items[0]?.id ?? null);
      }
      setFailedSections((current) => [...current.filter((section) => !requested.has(section)), ...failures]);
    }).finally(() => {
      if (!cancelled) {
        setLoading(false);
        setCreating(false);
        setRetryingSections([]);
      }
    });
    return () => { cancelled = true; };
  }, [workspaceId, projectId, reloadRequest.id]);
  function requestReload(sections: InsightDataSection[]) {
    setError("");
    setReloadRequest((current) => ({ id: current.id + 1, scope, sections }));
  }
  async function explain(insightId: string) { if (!projectId) return; setExplainingId(insightId); setError(""); try { const started = await startAIExplanationJob(workspace(workspaceId), projectId, insightId); window.dispatchEvent(new Event("truven:jobs-updated")); const item = await waitForExplanation(insightId, started.jobId); setExplanations((items) => ({ ...items, [insightId]: item })); } catch (reason) { setError(reason instanceof Error ? reason.message : "AI açıklaması oluşturulamadı."); } finally { setExplainingId(null); } }
  async function waitForExplanation(insightId: string, jobId: string): Promise<AIExplanation> {
    if (!projectId) throw new Error("Proje seçimi bulunamadı.");
    for (let attempt = 0; attempt < 45; attempt += 1) {
      await wait(insightPollDelay);
      const current = await getAIExplanationJob(workspace(workspaceId), projectId, insightId, jobId);
      window.dispatchEvent(new Event("truven:jobs-updated"));
      if (current.state === "FAILED") throw new Error("AI açıklaması hazırlanamadı. Arka plan işleri panelinden hata kodunu kontrol edin.");
      if (current.state === "COMPLETED" && current.result) return current.result;
    }
    throw new Error("AI açıklaması arka planda devam ediyor. Sonucu üst çubuktaki arka plan işleri panelinden izleyebilirsiniz.");
  }
  async function askSelectedInsight() { if (!projectId || !selected || !question.trim()) return; setAsking(true); setError(""); setQuestionAnswer(null); try { const started = await startAskAIJob(workspace(workspaceId), projectId, question.trim(), selected.id); window.dispatchEvent(new Event("truven:jobs-updated")); setQuestionAnswer(await waitForAskAIAnswer(workspace(workspaceId), projectId, started.jobId)); } catch (reason) { setError(reason instanceof Error ? reason.message : "Sorunuz kanıtla karşılaştırılamadı."); } finally { setAsking(false); } }
  const sourceOptions = Array.from(new Set(overview.items.map((item) => item.source.name))).sort((left, right) => left.localeCompare(right, "tr"));
  const confidenceOptions = Array.from(new Set(overview.items.map((item) => evidenceStrength(item).label))).sort((left, right) => left.localeCompare(right, "tr"));
  const visibleItems = overview.items.filter((item) => item.result.title.toLocaleLowerCase("tr").includes(query.toLocaleLowerCase("tr")) && (sourceFilter === "all" || item.source.name === sourceFilter) && (confidenceFilter === "all" || evidenceStrength(item).label === confidenceFilter)).sort((left, right) => right.result.confidence.score - left.result.confidence.score || right.createdAt.localeCompare(left.createdAt));
  const selected = visibleItems.find((item) => item.id === selectedId) ?? visibleItems[0];
  const selectedExplanation = selected ? explanations[selected.id] : undefined;
  const selectedIsAggregate = Boolean(selected?.source.count && selected.source.count > 1);
  const decisionReadyCount = overview.items.filter((item) => evidenceStrength(item).label === "Karar için yeterli kanıt").length;
  const insightDates = overview.items.map((item) => item.createdAt).sort();
  const latestInsight = insightDates[insightDates.length - 1];
  const coverage = overview.summary.sourceCount ? `${overview.summary.structuredSourceCount}/${overview.summary.sourceCount} kaynak yapılandırıldı` : "Kaynak bekleniyor";
  return <section className="insight-workspace insight-board" aria-labelledby="insights-title">
    <header className="page-heading insight-board-heading"><div><p className="crumb">{contextCrumb({ companyName, projectName }, "İçgörüler")}</p><h1 id="insights-title">İçgörüler</h1><p>Bu projedeki verilerden çıkan, karar vermeye yardımcı bulguları ve sonraki adımları birlikte inceleyin.</p></div><button className="ui-button" type="button" disabled={creating || loading} onClick={() => requestReload(allInsightDataSections)}>{creating ? "Yenileniyor…" : "İçgörüleri yenile"}</button></header>
    {!projectId ? <p>İçgörüleri görmek için bir proje seçin.</p> : loading ? <section className="insight-empty" aria-live="polite"><h2>İçgörüler hazırlanıyor</h2><p>Proje kapsamı ve doğrulanmış bulgular yükleniyor.</p></section> : <>{failedSections.length > 0 && <section className="insight-load-warning" role={failedSections.length === allInsightDataSections.length ? "alert" : "status"}><CircleAlert size={19} aria-hidden="true"/><div><strong>{failedSections.length === allInsightDataSections.length ? "İçgörü alanı yüklenemedi" : "Bazı bilgiler yenilenemedi"}</strong><p>Geçici olarak alınamayan bölümler: {failedSections.map((section) => insightDataSectionLabel[section]).join(", ")}. Başarılı bilgiler korunuyor.</p></div><button type="button" className="secondary-action" disabled={retryingSections.length > 0} onClick={() => requestReload(failedSections)}><RefreshCw size={15} aria-hidden="true"/> {retryingSections.length ? "Eksik bilgiler yenileniyor…" : "Eksik bilgileri yenile"}</button></section>}<section className="insight-health insight-context-strip" aria-label="Proje içgörü özeti"><div><Database aria-hidden="true" /><span><b>Proje kapsamı</b><strong>{failedSections.includes("overview") ? "Yüklenemedi" : coverage}</strong></span></div><div><FileSearch aria-hidden="true" /><span><b>Yapılandırılmış veri</b><strong>{failedSections.includes("overview") ? "Yüklenemedi" : `${formatMetric(overview.summary.structuredRecordCount)} kayıt`}</strong></span></div><div><ShieldCheck aria-hidden="true" /><span><b>Karar için uygun bulgular</b><strong>{failedSections.includes("overview") ? "Yüklenemedi" : decisionReadyCount ? `${decisionReadyCount} bulgu` : "Henüz yok"}</strong></span></div><div><MessageCircle aria-hidden="true" /><span><b>İçgörü güncelliği</b><strong>{failedSections.includes("overview") ? "Yüklenemedi" : latestInsight ? new Date(latestInsight).toLocaleDateString("tr-TR") : "Henüz içgörü yok"}</strong></span></div></section>
    <section className="insight-filters" aria-label="İçgörü filtreleri"><label><Search aria-hidden="true" /><span className="sr-only">İçgörü ara</span><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="İçgörü ara…" /></label><select aria-label="Kaynağa göre filtrele" value={sourceFilter} onChange={(event) => setSourceFilter(event.target.value)}><option value="all">Kaynak: Tümü</option>{sourceOptions.map((source) => <option key={source} value={source}>{source}</option>)}</select><select aria-label="Kanıt durumuna göre filtrele" value={confidenceFilter} onChange={(event) => setConfidenceFilter(event.target.value)}><option value="all">Kanıt durumu: Tümü</option>{confidenceOptions.map((confidence) => <option key={confidence} value={confidence}>{confidence}</option>)}</select></section>
    {error && <p role="alert" className="insight-error">{error}</p>}
    {visibleItems.length ? <div className="insight-board-grid"><aside className="insight-priority-list" aria-labelledby="priority-insights-title"><header><h2 id="priority-insights-title">Öne çıkan konular</h2><p>Karar vermeye en uygun bulgular önce gösterilir.</p></header><ul>{visibleItems.map((item, index) => <li key={item.id}><button type="button" className={selected?.id === item.id ? "is-selected" : ""} onClick={() => { setSelectedId(item.id); setTraceId(null); setQuestionOpen(false); setQuestionAnswer(null); }}><span>{index + 1}</span><div><strong>{item.result.title}</strong><small>{item.source.name}</small></div><em>{evidenceStrength(item).label}</em></button></li>)}</ul><footer>{visibleItems.length} doğrulanmış bulgu gösteriliyor</footer></aside>
    {selected && <article className="selected-insight" aria-live="polite"><header><div><Status tone={evidenceStrength(selected).tone}>Kanıt: {evidenceStrength(selected).label}</Status><h2>{selected.result.title}</h2><p>{selected.result.summary}</p></div><button type="button" className="icon-action" aria-label="Kanıt izini aç" onClick={() => setTraceId(traceId === selected.id ? null : selected.id)}><FileSearch size={19} aria-hidden="true" /></button></header>
      {selected.chart ? <section className="insight-evidence-visual" aria-label="Kanıt özeti"><h3>{selected.chart.label}</h3><div><i style={{ width: `${Math.min(100, Number(selected.chart.share ?? selected.chart.value / selected.chart.total * 100))}%` }} /><strong>%{formatMetric(selected.chart.share ?? selected.chart.value / selected.chart.total * 100)}</strong></div><p>{formatMetric(selected.chart.value)} / {formatMetric(selected.chart.total)} kayıt bu değeri içeriyor.</p></section> : <InsightMeasureSummary insight={selected} />}
      <section className="insight-recommendation" aria-labelledby="next-step-title"><h3 id="next-step-title">Şimdi ne yapmalısınız?</h3><p>{selected.recommendation.detail}</p>{selected.recommendation.measure && <p className="insight-success-measure"><strong>Sonucu nasıl izleyeceksiniz?</strong> {selected.recommendation.measure}</p>}</section>
      <section className="insight-evidence-summary" aria-labelledby="evidence-summary-title"><h3 id="evidence-summary-title">Bu öneri neye dayanıyor?</h3><dl className="insight-scope"><div><dt>Kaynak</dt><dd>{selected.source.name}</dd></div><div><dt>Kayıt kapsamı</dt><dd>{formatMetric((selected.evidence.summary as { sample?: number } | undefined)?.sample)} kayıt</dd></div><div><dt>Üretildi</dt><dd>{new Date(selected.createdAt).toLocaleDateString("tr-TR")}</dd></div></dl>{selected.recommendation.limitations.length > 0 && <p className="insight-limitation"><strong>Dikkat edilmesi gerekenler:</strong> {selected.recommendation.limitations.join(" ")}</p>}</section>
      <div className="insight-actions" aria-label="Bulgu araçları"><button className="ui-button" type="button" onClick={() => setTraceId(traceId === selected.id ? null : selected.id)}><FileSearch size={16} aria-hidden="true" /> Kanıtı incele</button><button className="secondary-action" type="button" aria-expanded={questionOpen} aria-controls="insight-question-panel" onClick={() => { setQuestionOpen((open) => !open); setQuestionAnswer(null); }}><MessageCircle size={16} aria-hidden="true" /> Kanıta soru sor</button><button className="text-action" type="button" title="Yalnız doğrulanmış kanıt üzerinden açıklama üretir." disabled={explainingId === selected.id} onClick={() => void explain(selected.id)}>{explainingId === selected.id ? "Açıklama hazırlanıyor…" : "AI ile açıkla"}</button>{selectedIsAggregate && <span className="insight-aggregate-note">Birleşik bulguda yanıt, kaydedilmiş ortak kanıt ve sınırlılıklarla sınırlandırılır.</span>}</div>
      {questionOpen && <section id="insight-question-panel" className="insight-question" aria-label="Seçili içgörü hakkında kanıta soru sor"><div><h3>Kanıta soru sor</h3><p>Yanıt yalnız bu içgörünün doğrulanmış kanıtı, kapsamı ve sınırlılıklarına dayanır.</p></div><label htmlFor="selected-insight-question">Sorunuz</label><textarea id="selected-insight-question" value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Örn. Bu bulgunun arkasındaki kanıtı nasıl yorumlamalıyım?" rows={3} maxLength={1000}/><button className="ui-button" type="button" disabled={asking || !question.trim()} onClick={() => void askSelectedInsight()}>{asking ? "Kanıtla karşılaştırılıyor…" : "Soruyu yanıtla"}</button>{questionAnswer && <section className="ask-answer" aria-live="polite"><p className="ai-provenance">Yanıt, seçili içgörünün doğrulanmış kanıtından üretildi</p><AIAnswer answer={questionAnswer}/></section>}</section>}
      {selectedExplanation && <section className="ai-explanation" aria-live="polite"><p className="ai-provenance">Doğrulanmış kanıttan üretilen açıklama</p><AIAnswer answer={selectedExplanation}/></section>}
      {traceId === selected.id && <details className="insight-trace" open><summary>Kaynak ve hesap izi</summary><dl className="trace-list">{Object.entries(selected.evidence.trace).filter(([key]) => key !== "auto_generated_by").map(([key, value]) => <div key={key}><dt>{traceLabel(key)}</dt><dd>{Array.isArray(value) ? value.join(", ") : typeof value === "object" ? "Kaynak kapsamı kayıtlı" : String(value)}</dd></div>)}</dl></details>}
    </article>}</div> : <section className="insight-empty"><h2>{failedSections.includes("overview") ? "İçgörü bilgisi yüklenemedi" : overview.summary.verifiedInsightCount ? "Bu filtrelerle eşleşen içgörü yok" : "Henüz karar vermeye uygun bulgu yok"}</h2><p>{failedSections.includes("overview") ? "Doğrulanmış bulgularınız değişmedi. Eksik bilgileri yenileyerek tekrar kontrol edin." : overview.summary.verifiedInsightCount ? "Arama veya filtreleri değiştirerek tekrar deneyin." : "Tekil veya belirsiz metin ifadelerini bulgu olarak göstermiyoruz. Yeni veri ekleyebilir ya da daha fazla kayıt topladıktan sonra içgörüleri yenileyebilirsiniz."}</p></section>}</>}
  </section>;
}

export function AskAI({ initialInsights = [], initialDatasets = [], ...props }: ContextProps & { initialInsights?: ProjectInsight[]; initialDatasets?: ProjectDataset[] }) {
  const [insights, setInsights] = useState(initialInsights);
  const [datasets, setDatasets] = useState<ProjectDataset[]>(initialDatasets);
  const [insightId, setInsightId] = useState(initialInsights[0]?.id ?? "");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<AIExplanation | null>(null);
  const [error, setError] = useState("");
  const [asking, setAsking] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setInsights([]); setDatasets([]); setInsightId(""); setAnswer(null); setError("");
    if (!props.projectId) return () => { cancelled = true; };
    void Promise.all([listProjectInsights(workspace(props.workspaceId), props.projectId), listProjectDatasets(workspace(props.workspaceId), props.projectId)])
      .then(([nextInsights, nextDatasets]) => { if (!cancelled) { setInsights(nextInsights); setDatasets(nextDatasets); setInsightId(nextInsights[0]?.id ?? ""); } })
      .catch((reason: Error) => { if (!cancelled) setError(reason.message); });
    return () => { cancelled = true; };
  }, [props.workspaceId, props.projectId]);
  useEffect(() => { setAnswer(null); }, [insightId]);

  async function submit() {
    if (!props.projectId || !insightId || !question.trim()) return;
    setAsking(true); setError(""); setAnswer(null);
    try { const started = await startAskAIJob(workspace(props.workspaceId), props.projectId, question.trim(), insightId); window.dispatchEvent(new Event("truven:jobs-updated")); setAnswer(await waitForAskAIAnswer(workspace(props.workspaceId), props.projectId, started.jobId)); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Kanıta soru sorulamadı."); }
    finally { setAsking(false); }
  }

  const selectedInsight = insights.find((insight) => insight.id === insightId);
  const suggestions = [
    "Bu bulgunun benim için en önemli anlamı nedir?",
    "İlk olarak neyi kontrol etmeliyim?",
    "Bu sonucu kullanırken nelere dikkat etmeliyim?",
  ];

  return <section className="insight-workspace"><header className="page-heading"><p className="crumb">{contextCrumb(props, "Kanıta sor")}</p><h1>Kanıta soru sorun</h1><p>Bu alan, seçtiğiniz doğrulanmış bulgu hakkında sade bir açıklama almanız içindir.</p></header>{props.projectId && insights.length ? <><div className="ask-panel"><div className="ask-evidence-context"><strong>Bu yanıtın dayandığı kaynak</strong><p><b>{formatDataset(datasets, selectedInsight?.datasetId ?? "")}</b> dosyasındaki <b>{selectedInsight?.result.title ?? "seçili içgörü"}</b> bulgusu kullanılır.</p><span>Başka proje, şirket veya ham veri kullanılmaz.</span></div><label>Hangi bulgu hakkında soru soruyorsunuz?<select value={insightId} onChange={(event) => setInsightId(event.target.value)}>{insights.map((insight) => <option key={insight.id} value={insight.id}>{insight.result.title}</option>)}</select></label><div className="ask-suggestions" aria-label="Örnek sorular"><strong>Ne sorabileceğinize örnekler</strong><div>{suggestions.map((suggestion) => <button type="button" key={suggestion} className="secondary-action" onClick={() => setQuestion(suggestion)}>{suggestion}</button>)}</div></div><label className="ask-field" htmlFor="ask-ai">Sorunuz<textarea id="ask-ai" value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Örn. Bu bulgudan yola çıkarak ilk olarak neye bakmalıyım?" rows={4} maxLength={1000}/></label><button className="ui-button" type="button" disabled={asking || !question.trim()} onClick={() => void submit()}>{asking ? "Sorunuz kanıtla karşılaştırılıyor…" : "Soruyu yanıtla"}</button></div>{answer && <section className="ask-answer" aria-live="polite"><p className="ai-provenance">Yanıt, seçili kaynağın doğrulanmış kanıtından üretildi</p><p className="ask-answer-context"><strong>Kaynak:</strong> {formatDataset(datasets, selectedInsight?.datasetId ?? "")} · <strong>Bulgu:</strong> {selectedInsight?.result.title}</p><AIAnswer answer={answer}/></section>}</> : <p>{props.projectId ? `${props.projectName ?? "Bu proje"} için soru sorulabilecek doğrulanmış içgörü yok.` : "Kanıta soru sormak için bir proje seçin."}</p>}{error && <p role="alert">{error}</p>}</section>;
}
