import { describe, expect, it } from "vitest";
import { renderToString } from "react-dom/server";
import { Button } from "./Button";
import { Status } from "./Status";
import { EmptyState } from "./EmptyState";
import { Tabs } from "./Tabs";

describe("shared Truven UI primitives", () => {
  it("renders an accessible primary action with a stable loading label", () => {
    const html = renderToString(<Button loading>Veriyi kaydet</Button>);

    expect(html).toContain("Veriyi kaydet");
    expect(html).toContain('aria-busy="true"');
    expect(html).toContain("disabled");
  });

  it("renders status with visible text rather than color alone", () => {
    const html = renderToString(<Status tone="warning">Onay bekliyor</Status>);

    expect(html).toContain("Onay bekliyor");
    expect(html).toContain("status--warning");
  });

  it("renders an operational empty state with one next action", () => {
    const html = renderToString(<EmptyState title="Henüz veri seti yok" description="İlk analizinizi başlatmak için dosya ekleyin." action={<Button>Dosya seç</Button>} />);

    expect(html).toContain("Henüz veri seti yok");
    expect(html).toContain("Dosya seç");
  });

  it("renders selected tabs with accessible tab semantics", () => {
    const html = renderToString(<Tabs tabs={[{id:"original", label:"Original Data"},{id:"clean", label:"Cleaned Data"}]} activeId="clean" onChange={() => undefined} />);
    expect(html).toContain('role="tablist"');
    expect(html).toContain('aria-selected="true"');
  });
});
