// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { describe, expect, it, vi } from "vitest";
import { renderToString } from "react-dom/server";
import { AskAI, Connections, Insights } from "./InsightWorkspace";

const datasets = [{ id: "ds_sales", name: "Satış" }, { id: "ds_marketing", name: "Pazarlama" }];
const connections = [{ id: "con_1", leftDatasetId: "ds_sales", rightDatasetId: "ds_marketing", result: { status: "AUTO_APPROVED", key: "campaign_id", coverage: 94, cardinality: "ONE_TO_ONE", explanation: "Teknik kanıt.", measures: { semantic: { score: 100 }, type: { left: "TEXT", right: "TEXT", compatible: true }, time_granularity: { status: "MATCHED", left: "DAY", right: "DAY" } } }, createdAt: "2026-08-16T00:00:00Z" }] as unknown as Parameters<typeof Connections>[0]["initialConnections"];
const insights = [{ id: "ins_1", datasetId: "ds_sales", result: { status: "VERIFIED", title: "Satış performans özeti", summary: "10 kayıtta satış toplamı 550 olarak hesaplandı.", confidence: { score: 90, label: "Çok yüksek" }, evidence: { summary: { kind: "metric_breakdown", total: 550, average: 55, sample: 10, top_segment: { value: "Marmara", share: 62.5 } }, limitations: ["Fiyat etkisi dahil edilmedi."], trace: { dataset_version: "dsv_1", filters: [], tool: "metric_breakdown.v2", auto_generated_by: "all-source-analysis.v1" } } }, evidence: { summary: { kind: "metric_breakdown", total: 550, average: 55, sample: 10, top_segment: { value: "Marmara", share: 62.5 } }, limitations: ["Fiyat etkisi dahil edilmedi."], trace: { dataset_version: "dsv_1", filters: [], tool: "metric_breakdown.v2", auto_generated_by: "all-source-analysis.v1" } }, createdAt: "2026-08-16T00:00:00Z" }];

describe("Evidence-led insight workspace", () => {
  it("renders connection confidence as measures rather than causality", () => {
    const html = renderToString(<Connections companyName="DöngürÇingin" projectName="Stok analizi" projectId="prj_1" initialDatasets={datasets} initialConnections={connections} />);
    expect(html).toContain("94");
    expect(html).toContain("kapsama");
    expect(html).toContain("Bire bir");
    expect(html).toContain("Semantik uyum");
    expect(html).toContain("Zaman ayrıntısı");
    expect(html).not.toContain("neden oldu");
    expect(html).toContain("DöngürÇingin");
    expect(html).toContain("Stok analizi");
  });

  it("renders confidence, limitations and a Show Your Work trace", () => {
    const html = renderToString(<Insights initialTrace companyName="DöngürÇingin" projectName="Stok analizi" projectId="prj_1" initialDatasets={datasets} initialInsights={insights} />);
    expect(html).toContain("Kanıt:");
    expect(html).toContain("Karar için yeterli kanıt");
    expect(html).not.toContain("Güven: Çok yüksek · 90");
    expect(html).toContain("Dikkat edilmesi gerekenler:");
    expect(html).toContain("Kanıtı incele");
    expect(html).toContain("Kanıta soru sor");
    expect(html).toContain("Şimdi ne yapmalısınız?");
    expect(html).toContain("Bu öneri neye dayanıyor?");
    expect(html).toContain("Dikkat edilmesi gerekenler:");
    expect(html).toContain("Veri sürümü");
    expect(html).toContain("Kayıt başına ortalama");
    expect(html).toContain("En yüksek katkı");
    expect(html).toContain("Kaynak:");
    expect(html).toContain("Satış");
    expect(html).toContain("DöngürÇingin");
    expect(html).not.toContain("all-source-analysis.v1");
  });

  it("offers a distinct AI explanation action without replacing verified evidence", () => {
    const html = renderToString(<Insights companyName="DöngürÇingin" projectName="Stok analizi" projectId="prj_1" initialDatasets={datasets} initialInsights={insights} />);

    expect(html).toContain("AI ile açıkla");
    expect(html).toContain("Yalnız doğrulanmış kanıt üzerinden açıklama üretir.");
    expect(html).toContain("Kanıtı incele");
    expect(html).toContain("Kanıta soru sor");
  });

  it("keeps the beginner-facing explanation from repeating the same sentence as its evidence", () => {
    const html = renderToString(<Insights companyName="DöngürÇingin" projectName="Stok analizi" projectId="prj_1" initialDatasets={datasets} initialInsights={insights} />);
    expect(html).toContain("AI ile açıkla");
    expect(html).not.toContain("İlgili kırılımları ayrı ayrı kontrol edin");
  });

  it("labels Ask AI as evidence-only", () => {
    expect(renderToString(<AskAI />)).toContain("seçtiğiniz doğrulanmış bulgu hakkında sade bir açıklama");
  });

  it("scopes Ask AI to a selected project's verified insight", () => {
    const html = renderToString(<AskAI companyName="DöngürÇingin" projectName="Stok analizi" projectId="prj_1" initialInsights={insights} initialDatasets={datasets} />);

    expect(html).toContain("Bu yanıtın dayandığı kaynak");
    expect(html).toContain("Satış");
    expect(html).toContain("Satış performans özeti");
    expect(html).toContain("Başka proje, şirket veya ham veri kullanılmaz.");
    expect(html).toContain("Ne sorabileceğinize örnekler");
    expect(html).toContain("Soruyu yanıtla");
  });

  it("renders its summary and findings from the live project endpoints", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      const body = path.endsWith("/datasets")
        ? { items: datasets }
        : {
            summary: { source_count: 5, structured_source_count: 5, structured_record_count: 24, verified_insight_count: 1 },
            items: [{
              id: "ins_live", dataset_id: "ds_sales", result: insights[0].result, evidence: insights[0].evidence,
              created_at: "2026-08-16T00:00:00Z", source: { name: "Satış", type: "TABLE", kind: "CSV" },
              summary_kind: "metric_breakdown", chart: null,
              recommendation: { title: "Sonraki doğrulama", detail: "Dönemleri karşılaştırın.", limitations: ["Fiyat etkisi dahil edilmedi."] },
            }],
          };
      return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
    });
    vi.stubGlobal("fetch", fetcher);
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => {
      root.render(<Insights companyName="DöngürÇingin" projectName="Stok analizi" projectId="prj_live" />);
      await new Promise((resolve) => setTimeout(resolve, 0));
    });

    expect(host.querySelector(".insight-health")?.textContent).toContain("5/5 kaynak yapılandırıldı");
    expect(host.querySelector(".insight-health")?.textContent).toContain("24 kayıt");
    expect(host.textContent).toContain("Satış performans özeti");
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/00000000-0000-0000-0000-000000000001/projects/prj_live/insights/overview");
    await act(async () => root.unmount());
    vi.unstubAllGlobals();
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });

  it("retries only the missing insight section while preserving successful project data", async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    let overviewRequests = 0;
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith("/datasets")) return new Response(JSON.stringify({ items: datasets }), { status: 200 });
      if (path.endsWith("/insights/overview")) {
        overviewRequests += 1;
        if (overviewRequests === 1) return new Response(JSON.stringify({ detail: "temporary" }), { status: 503 });
        return new Response(JSON.stringify({
          summary: { source_count: 2, structured_source_count: 2, structured_record_count: 10, verified_insight_count: 1 },
          items: [{
            id: "ins_recovered", dataset_id: "ds_sales", result: insights[0].result, evidence: insights[0].evidence,
            created_at: "2026-10-17T08:00:00Z", source: { name: "Satış", type: "TABLE", kind: "CSV" },
            summary_kind: "metric_breakdown", chart: null,
            recommendation: { title: "Sonraki doğrulama", detail: "Dönemleri karşılaştırın.", limitations: ["Fiyat etkisi dahil edilmedi."] },
          }],
        }), { status: 200 });
      }
      return new Response(JSON.stringify({ detail: `Unexpected request: ${path}` }), { status: 404 });
    });
    vi.stubGlobal("fetch", fetcher);
    const host = document.createElement("div");
    const root = createRoot(host);

    await act(async () => {
      root.render(<Insights companyName="DöngürÇingin" projectName="Dayanıklı içgörüler" projectId="prj_partial" />);
      await new Promise((resolve) => setTimeout(resolve, 0));
    });

    expect(host.textContent).toContain("Bazı bilgiler yenilenemedi");
    expect(host.textContent).toContain("Geçici olarak alınamayan bölümler: içgörüler");
    expect(host.textContent).toContain("İçgörü bilgisi yüklenemedi");
    expect(host.textContent).not.toContain("Henüz karar vermeye uygun bulgu yok");

    fetcher.mockClear();
    await act(async () => host.querySelector<HTMLButtonElement>(".insight-load-warning .secondary-action")?.click());
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)); });

    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(fetcher).toHaveBeenCalledWith("/api/workspaces/00000000-0000-0000-0000-000000000001/projects/prj_partial/insights/overview");
    expect(host.textContent).toContain("Satış performans özeti");
    expect(host.textContent).not.toContain("Bazı bilgiler yenilenemedi");
    expect(host.textContent).not.toContain("İçgörü bilgisi yüklenemedi");

    await act(async () => root.unmount());
    vi.unstubAllGlobals();
    delete (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT;
  });
});
