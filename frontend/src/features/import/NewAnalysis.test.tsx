import { describe, expect, it } from "vitest";
import { renderToString } from "react-dom/server";
import { NewAnalysis } from "./NewAnalysis";
import { importStepCopy, toImportFile } from "./importPresentation";

describe("New Analysis import flow", () => {
  it("renders the goal, source choice, limits and an empty file queue", () => {
    const html = renderToString(<NewAnalysis />);

    expect(html).toContain("Analiz hedefi");
    expect(html).toContain("Cihazdan dosya seç");
    expect(html).not.toContain("Google Drive");
    expect(html).toContain("50 MB · 1.000.000 satır");
    expect(html).toContain("CSV, Excel, JSON, PDF ve görsel kaynaklarını yükleyin.");
    expect(html).toContain("önceki kaynaklar silinmez");
    expect(html).toContain("Henüz kaynak eklenmedi");
    expect(html).toContain("desteklenen bir kaynak seçin");
  });

  it("renders a safe rejected-file state with the next action", () => {
    const html = renderToString(
      <NewAnalysis initialFiles={[{ name: "finans_arsivi.xlsm", size: "2,4 MB", state: "rejected", reason: "Makro içeren Excel dosyaları desteklenmez." }]} />,
    );

    expect(html).toContain("İçe aktarılamadı");
    expect(html).toContain("Makro içeren Excel dosyaları desteklenmez.");
    expect(html).toContain("Desteklenen bir kaynak biçimi seçin.");
  });

  it("rejects macro workbooks with a precise safe reason", () => {
    const file = new File(["macro"], "finans_arsivi.xlsm", { type: "application/vnd.ms-excel.sheet.macroEnabled.12" });

    expect(toImportFile(file).reason).toBe("Makro içeren Excel dosyaları desteklenmez.");
  });

  it("accepts an XLSX file after the server-side parser is available", () => {
    const file = new File(["workbook"], "satış.xlsx", { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });

    expect(toImportFile(file).state).toBe("accepted");
  });

  it("accepts PDF documents for local text extraction", () => {
    expect(toImportFile(new File(["pdf"], "ozet.pdf", { type: "application/pdf" })).state).toBe("accepted");
  });

  it("labels document and image sources clearly in the file queue", () => {
    const html = renderToString(<NewAnalysis initialFiles={[
      { name: "kampanya_ozeti.pdf", size: "240 KB", state: "accepted" },
      { name: "mağaza_panosu.png", size: "310 KB", state: "accepted" },
    ]} />);

    expect(html).toContain("Belge kaynağı");
    expect(html).toContain("Görsel kaynak");
  });

  it("renders encoding ambiguity and partial import states with an explicit choice", () => {
    const html = renderToString(<NewAnalysis initialFiles={[
      { name: "müşteri_kaydı.csv", size: "840 KB", state: "encoding_ambiguous", reason: "Dosya encoding’i güvenle belirlenemedi." },
      { name: "satis_raporu.xlsx", size: "1,8 MB", state: "partial_choice", reason: "2 sekme içe aktarmaya hazır; 1 sekme boş." },
    ]} />);

    expect(html).toContain("Encoding seçimi gerekli");
    expect(html).toContain("İçe aktarma kapsamını seçin");
    expect(html).toContain("Sekmeleri incele");
  });

  it("explains each asynchronous import stage in plain language", () => {
    expect(importStepCopy("import-uploaded")).toContain("sırasına alındı");
    expect(importStepCopy("import-validating")).toContain("doğrulanıyor");
    expect(importStepCopy("import-processing")).toContain("proje verisine hazırlanıyor");
    expect(importStepCopy("import-complete")).toContain("kullanıma hazır");
  });
});
