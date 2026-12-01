import { ChangeEvent, DragEvent, useEffect, useRef, useState } from "react";
import { FileSpreadsheet, FileText, Image, LoaderCircle, Upload, X } from "lucide-react";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { Status } from "../../components/ui/Status";
import { getImportJob, startImportJob } from "./importApi";
import type { ImportJobResult, ImportSubmission } from "./importApi";
import { importStepCopy, sourceTypeLabel, toImportFile } from "./importPresentation";
import type { ImportFile } from "./importPresentation";
import "./NewAnalysis.css";

type NewAnalysisProps = { initialFiles?: ImportFile[]; onImported?: (submission: ImportSubmission) => void; workspaceId?: string; projectId?: string; projectName?: string; companyName?: string };

const localWorkspaceId = "00000000-0000-0000-0000-000000000001";
const importPollDelay = 700;

function wait(ms: number) {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

async function pollImportJob(workspaceId: string, projectId: string, jobId: string, signal: AbortSignal, isCurrent: () => boolean, onProgress: (job: ImportJobResult) => void) {
  if (signal.aborted || !isCurrent()) throw new DOMException("Aborted", "AbortError");
  let current = await getImportJob(workspaceId, projectId, jobId, fetch, signal);
  if (signal.aborted || !isCurrent()) throw new DOMException("Aborted", "AbortError");
  onProgress(current);
  while (!['COMPLETED', 'FAILED', 'CANCELLED'].includes(current.state)) {
    await wait(importPollDelay);
    if (signal.aborted || !isCurrent()) throw new DOMException("Aborted", "AbortError");
    current = await getImportJob(workspaceId, projectId, jobId, fetch, signal);
    if (signal.aborted || !isCurrent()) throw new DOMException("Aborted", "AbortError");
    onProgress(current);
  }
  return current;
}

export function NewAnalysis({ initialFiles = [], onImported, workspaceId = localWorkspaceId, projectId, projectName, companyName }: NewAnalysisProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState(initialFiles);
  const [dragging, setDragging] = useState(false);
  const [goal, setGoal] = useState("");
  const importScope = `${workspaceId}:${projectId ?? ""}`;
  const importScopeRef = useRef(importScope);
  const importControllersRef = useRef(new Map<string, AbortController>());
  importScopeRef.current = importScope;
  useEffect(() => {
    setFiles(initialFiles);
    return () => {
      importControllersRef.current.forEach((controller) => controller.abort());
      importControllersRef.current.clear();
    };
  }, [importScope]);

  async function addFiles(fileList: FileList | null) {
    if (!fileList) return;
    const sourceFiles = Array.from(fileList);
    const additions = sourceFiles.map((file, index) => ({ ...toImportFile(file), queueId: `${Date.now()}-${index}-${file.name}`, state: "uploading" as const }));
    setFiles((current) => [...current, ...additions]);
    await Promise.all(sourceFiles.map(async (file, index) => {
      const queueId = additions[index].queueId;
      const candidate = { ...toImportFile(file), queueId };
      if (candidate.state === "rejected") {
        setFiles((current) => current.map((item) => item.queueId === queueId ? candidate : item));
        return;
      }
      if (!projectId) {
        setFiles((current) => current.map((item) => item.queueId === queueId ? { ...candidate, state: "rejected", reason: "Dosyayı eklemeden önce bir proje seçin." } : item));
        return;
      }
      const requestedScope = importScope;
      const controller = new AbortController();
      importControllersRef.current.get(queueId)?.abort();
      importControllersRef.current.set(queueId, controller);
      const isCurrent = () => !controller.signal.aborted && importScopeRef.current === requestedScope && importControllersRef.current.get(queueId) === controller;
      try {
        const started = await startImportJob(workspaceId, projectId, file);
        if (!isCurrent()) return;
        window.dispatchEvent(new Event("truven:jobs-updated"));
        setFiles((current) => current.map((item) => item.queueId === queueId ? { ...candidate, state: "uploading", reason: importStepCopy(started.currentStep) } : item));
        const completed = await pollImportJob(workspaceId, projectId, started.jobId, controller.signal, isCurrent, (job) => {
          setFiles((current) => current.map((item) => item.queueId === queueId ? { ...item, state: "uploading", reason: importStepCopy(job.currentStep) } : item));
        });
        if (!isCurrent()) return;
        if (completed.state !== "COMPLETED") throw new Error(completed.error ?? "İçe aktarma işi tamamlanamadı.");
        const results = completed.result?.submissions ?? [];
        if (!results.length) throw new Error("İçe aktarma tamamlandı ancak kullanılabilir bir kaynak oluşturulamadı.");
        setFiles((current) => current.map((item) => item.queueId === queueId ? { ...candidate, state: "accepted", reason: undefined } : item));
        window.dispatchEvent(new Event("truven:jobs-updated"));
        results.forEach((result) => onImported?.(result));
      } catch (error) {
        if (isCurrent()) {
          const reason = error instanceof Error ? error.message : "İçe aktarma tamamlanamadı.";
          setFiles((current) => current.map((item) => item.queueId === queueId ? { ...candidate, state: "rejected", reason } : item));
          window.dispatchEvent(new Event("truven:jobs-updated"));
        }
      } finally {
        if (importControllersRef.current.get(queueId) === controller) importControllersRef.current.delete(queueId);
      }
    }));
  }

  function onDrop(event: DragEvent<HTMLButtonElement>) {
    event.preventDefault();
    setDragging(false);
    addFiles(event.dataTransfer.files);
  }

  function onFileChange(event: ChangeEvent<HTMLInputElement>) {
    addFiles(event.target.files);
    event.target.value = "";
  }

  return (
    <section className="new-analysis" aria-labelledby="new-analysis-title">
      <header className="page-heading">
        <p className="crumb">{companyName ?? "Şirket seçilmedi"} / {projectName ?? "Yeni proje"}</p>
        <h1 id="new-analysis-title">Yeni analiz başlat</h1>
        <p>Kaynakları ekleyin; yeni dosyalar bu projenin mevcut verilerine eklenir, önceki kaynaklar silinmez.</p>
      </header>

      <ol className="analysis-stepper" aria-label="Analiz aşamaları">
        <li className="is-current"><span>1</span> Kaynak</li>
        <li><span>2</span> Anlama</li>
        <li><span>3</span> İnceleme</li>
        <li><span>4</span> İçgörü</li>
      </ol>

      <div className="import-layout">
        <div className="import-main">
          <section className="import-section" aria-labelledby="goal-title">
            <h2 id="goal-title">Analiz hedefi <span>İsteğe bağlı</span></h2>
            <label htmlFor="analysis-goal">Bu verilerle hangi soruyu incelemek istiyorsunuz?</label>
            <textarea id="analysis-goal" value={goal} onChange={(event) => setGoal(event.target.value)} placeholder="Örn. Satış ve kampanya harcaması birlikte nasıl değişti?" rows={3} />
          </section>

          <section className="import-section" aria-labelledby="source-title">
            <h2 id="source-title">Kaynak seçin</h2>
            <div className="source-actions"><Button type="button" onClick={() => inputRef.current?.click()}><Upload size={16} aria-hidden="true" /> Cihazdan dosya seç</Button></div>
            <p className="field-help">CSV, Excel, JSON, PDF ve görsel kaynaklarını yükleyin. Her dosya ayrı bir arka plan işinde hazırlanır; 50 MB · 1.000.000 satır</p>
            <input ref={inputRef} type="file" multiple hidden accept=".csv,.xlsx,.json,.pdf,.png,.jpg,.jpeg,text/csv,application/json,application/pdf,image/png,image/jpeg,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" onChange={onFileChange} />
          </section>

          <section className="import-section" aria-labelledby="queue-title">
            <div className="section-heading"><div><h2 id="queue-title">Dosya kuyruğu</h2><p>Her kaynak yüklendikten sonra ayrı ayrı doğrulanır ve hazırlanır.</p></div>{files.length > 0 && <Status tone="info">{files.length} kaynak</Status>}</div>
            {files.length === 0 ? (
              <button className={`import-dropzone ${dragging ? "is-dragging" : ""}`} type="button" onClick={() => inputRef.current?.click()} onDragOver={(event) => { event.preventDefault(); setDragging(true); }} onDragLeave={() => setDragging(false)} onDrop={onDrop}>
                <Upload size={20} aria-hidden="true" />
                <strong>Dosyaları buraya bırakın</strong>
                <span>veya cihazınızdan seçin</span>
              </button>
            ) : <FileQueue files={files} onRemove={(index) => setFiles((current) => current.filter((_, currentIndex) => currentIndex !== index))} />}
            {files.length === 0 && <EmptyState title="Henüz kaynak eklenmedi" description="Analize başlamak için cihazınızdan desteklenen bir kaynak seçin." action={<Button type="button" onClick={() => inputRef.current?.click()}>Dosya seç</Button>} />}
          </section>
        </div>
        <aside className="import-aside" aria-label="İçe aktarma güvenlik bilgisi">
          <h2>İçe aktarma kontrolü</h2>
          <p>Dosya değişmeden saklanır. Belirsiz encoding, hassas veri veya desteklenmeyen yapı güvenli biçimde durdurulur.</p>
          <dl><div><dt>Desteklenen</dt><dd>CSV · XLSX · JSON · PDF · PNG/JPG</dd></div><div><dt>Varsayılan sınırlar</dt><dd>50 MB · 1 milyon satır</dd></div><div><dt>Koruma</dt><dd>Makrolar ve desteklenmeyen biçimler işlenmez</dd></div></dl>
        </aside>
      </div>
    </section>
  );
}

function FileQueue({ files, onRemove }: { files: ImportFile[]; onRemove: (index: number) => void }) {
  return <div className="file-queue" role="list" aria-label="Seçilen kaynaklar" aria-live="polite">{files.map((file, index) => { const presentation = filePresentation(file); return <article className={`file-row file-row--${file.state}`} role="listitem" key={file.queueId ?? `${file.name}-${index}`}>
    {file.state === "uploading" ? <LoaderCircle className="file-progress-icon" size={20} aria-hidden="true" /> : <SourceIcon filename={file.name} />}<div className="file-detail"><strong>{file.name}</strong><span>{sourceTypeLabel(file.name)} · {file.size}</span>{file.reason && <p><strong>{presentation.prefix}:</strong> {file.reason} <span>{presentation.nextAction}</span></p>}{file.state === "partial_choice" && <button type="button" className="text-button">Sekmeleri incele</button>}</div>
    <Status tone={presentation.tone}>{presentation.label}</Status>
    <button className="icon-action" type="button" aria-label={`${file.name} dosyasını kaldır`} disabled={file.state === "uploading"} onClick={() => onRemove(index)}><X size={16} aria-hidden="true" /></button>
  </article>})}</div>;
}

function filePresentation(file: ImportFile) {
  const presentations = {
    accepted: { tone: "success" as const, label: "Hazır", prefix: "İçe aktarıldı", nextAction: "" },
    uploading: { tone: "info" as const, label: "İşleniyor", prefix: "Geçerli aşama", nextAction: "Bu sırada diğer dosyaları ekleyebilirsiniz." },
    rejected: { tone: "error" as const, label: "Reddedildi", prefix: "İçe aktarılamadı", nextAction: "Desteklenen bir kaynak biçimi seçin." },
    duplicate: { tone: "warning" as const, label: "Yinelenen kaynak", prefix: "Bu dosya daha önce eklendi", nextAction: "Mevcut kaynağı kullanın veya yeni sürümü seçin." },
    limit_exceeded: { tone: "error" as const, label: "Limit aşıldı", prefix: "İçe aktarılamadı", nextAction: "Dosyayı küçültün veya bölün." },
    password_protected: { tone: "error" as const, label: "Parola korumalı", prefix: "İçe aktarılamadı", nextAction: "Parolasız bir kopya yükleyin." },
    encoding_ambiguous: { tone: "warning" as const, label: "Encoding seçimi gerekli", prefix: "Güvenli karar bekleniyor", nextAction: "Encoding seçimini inceleyin." },
    partial_choice: { tone: "warning" as const, label: "İçe aktarma kapsamını seçin", prefix: "Kısmi içe aktarma", nextAction: "Sekmeleri inceleyin ve kapsamı seçin." },
  };
  return presentations[file.state];
}

function SourceIcon({ filename }: { filename: string }) {
  const label = sourceTypeLabel(filename);
  if (label === "Belge kaynağı") return <FileText size={20} aria-hidden="true" />;
  if (label === "Görsel kaynak") return <Image size={20} aria-hidden="true" />;
  return <FileSpreadsheet size={20} aria-hidden="true" />;
}
