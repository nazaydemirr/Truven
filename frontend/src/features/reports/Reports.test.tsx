import { describe, expect, it } from "vitest";
import { renderToString } from "react-dom/server";
import {
  exportRecordCopy,
  exportFormatLabel,
  filterReportRecords,
  managerReportFlow,
  managerReportSelectionCopy,
  Reports,
} from "./Reports";

describe("Reports", () => {
  it("keeps an empty report list explicitly scoped to the selected project", () => {
    const html = renderToString(
      <Reports companyName="Kuzey Yıldızı" projectName="Yaz kampanyası" />,
    );
    expect(html).toContain("Bu proje için henüz indirilebilir çıktı yok");
  });

  it("does not show another project's demo report when no project is selected", () => {
    expect(renderToString(<Reports />)).toContain(
      "Raporları görmek için bir proje seçin",
    );
  });

  it("explains downloaded clean text and clean table outputs in everyday language", () => {
    expect(
      exportRecordCopy({
        name: "Mağaza yorumları — temiz metin",
        exportType: "XLSX",
      }).label,
    ).toBe("Görsel veya belgeden okunan metin");
    expect(
      exportRecordCopy({
        name: "Eylül satışları — temiz veri",
        exportType: "CSV",
      }).description,
    ).toContain("temizlenmiş kopyayı");
    expect(exportFormatLabel("XLSX")).toBe("Excel");
  });

  it("filters the report library by name, meaning, and file format", () => {
    const records = [
      { id: "pdf_1", name: "Eylül yönetici raporu", exportType: "PDF", state: "COMPLETED", createdAt: "2026-09-12T10:00:00Z" },
      { id: "csv_1", name: "Satışlar — temiz veri", exportType: "CSV", state: "COMPLETED", createdAt: "2026-09-12T11:00:00Z" },
    ];

    expect(filterReportRecords(records, "yönetici", "ALL").map((record) => record.id)).toEqual(["pdf_1"]);
    expect(filterReportRecords(records, "temizlenmiş", "ALL").map((record) => record.id)).toEqual(["csv_1"]);
    expect(filterReportRecords(records, "", "CSV").map((record) => record.id)).toEqual(["csv_1"]);
  });

  it("offers a project package only as an explicit selected-project action", () => {
    const html = renderToString(<Reports projectName="Yaz kampanyası" />);
    expect(html).toContain("Tüm proje çıktıları");
    expect(html).toContain("ZIP paketi oluştur");
  });

  it("offers CSV and Excel exports only for an available clean version", () => {
    const html = renderToString(
      <Reports
        companyName="Kuzey Yıldızı"
        projectName="Yaz kampanyası"
        initialCleanVersions={[
          {
            id: "dsv_clean",
            datasetId: "ds_1",
            datasetName: "Yaz satışları",
            rowCount: 120,
            createdAt: "2026-08-16T10:00:00Z",
          },
        ]}
      />,
    );

    expect(html).toContain("Temiz veri");
    expect(html).toContain("kayıt");
    expect(html).toContain("CSV hazırla");
    expect(html).toContain("Excel hazırla");
    expect(html).toContain("Yaz satışları");
  });

  it("builds reports only from selected project insights", () => {
    const html = renderToString(
      <Reports
        companyName="Kuzey Yıldızı"
        projectName="Yaz kampanyası"
        initialInsights={[
          {
            id: "ins_1",
            title: "Nitel kaynak kapsam özeti",
            summary: "2 kayıt bulundu.",
            confidence: { score: 72, label: "Strong" },
            limitations: ["Nedensellik çıkarmaz"],
          },
        ]}
      />,
    );

    expect(html).toContain("Kanıt raporu oluştur");
    expect(html).toContain("Nitel kaynak kapsam özeti");
    expect(html).toContain("Önizlemeyi hazırla");
    expect(html).toContain("Rapor kütüphanesi");
  });

  it("makes the report flow explicit before a PDF is created", () => {
    expect(managerReportSelectionCopy(0, false)).toContain("en fazla 5");
    expect(managerReportSelectionCopy(2, false)).toContain(
      "Önce önizlemeyi hazırlayın",
    );
    expect(managerReportSelectionCopy(2, true)).toContain(
      "Önizleme bu seçimle hazırlandı",
    );
  });

  it("shows one consistent selection, preview, and PDF progress path", () => {
    expect(managerReportFlow(0, false, "idle", "idle").map((step) => step.state)).toEqual([
      "active",
      "pending",
      "pending",
    ]);
    expect(managerReportFlow(2, false, "creating", "idle")[1]).toMatchObject({
      state: "active",
      detail: "Taslak hazırlanıyor",
      busy: true,
    });
    expect(managerReportFlow(2, true, "idle", "completed").map((step) => step.state)).toEqual([
      "complete",
      "complete",
      "complete",
    ]);
  });

  it("explains why evidence PDF creation is unavailable without a verified insight", () => {
    expect(renderToString(<Reports projectName="Yaz kampanyası" />)).toContain(
      "Yönetici raporu için önce bu projede doğrulanmış bir içgörü oluşturun",
    );
  });
});
