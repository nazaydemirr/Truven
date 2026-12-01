from collections import defaultdict
from statistics import mean
from typing import Optional

from app.core.confidence import calculate_confidence
from app.services.data_engine import Dataset, normalized_column_name, parse_numeric_value


METRIC_PRIORITY = (
    "satis", "revenue", "ciro", "gelir", "amount", "tutar",
    "net_kar", "profit", "kar", "maliyet", "cost", "spend",
    "siparis", "order", "musteri", "customer",
)
DIMENSION_PRIORITY = ("bolge", "region", "kanal", "channel", "urun", "product", "segment", "performans", "priority", "durum", "status")


def build_insight(dataset: Dataset, metric: Optional[str] = None) -> dict:
    numeric_column = metric or _select_metric(dataset)
    if not numeric_column:
        return build_qualitative_distribution_insight(dataset)
    adaptive = _profitability_candidate(dataset)
    if adaptive:
        return adaptive
    adaptive = _rate_risk_candidate(dataset)
    if adaptive:
        return adaptive
    values = [value for row in dataset.rows if (value := parse_numeric_value(row.get(numeric_column))) is not None]
    insufficient = len(values) < 10
    confidence = calculate_confidence(
        dq=max(0, 100 - len(dataset.quality_issues)), sample=min(100, len(values) * 4), join=100,
        effect=65, consistency=75, completeness=90, outlier=80, coverage=100,
        insufficient_data=insufficient,
    )
    if insufficient:
        return {"status": confidence.label, "message": "Yeterli veri olmadığı için içgörü yayınlanmadı."}
    total = round(sum(values), 2)
    average = round(mean(values), 2)
    dimension, top_segment = _top_segment(dataset, numeric_column)
    measure = _metric_label(numeric_column)
    breakdown_sentence = ""
    if top_segment:
        breakdown_sentence = f" En yüksek katkı {dimension} kırılımında {top_segment['value']} ile {_format_number(top_segment['total'])} (%{_format_number(top_segment['share'])}) oldu."
    return {
        "status": "VERIFIED", "title": f"{measure} performans özeti",
        "summary": f"{len(values)} kayıtta {measure.lower()} toplamı {_format_number(total)}, kayıt başına ortalama {_format_number(average)} olarak hesaplandı.{breakdown_sentence} Bu bulgu mevcut veri dağılımını gösterir; nedensellik kanıtı değildir.",
        "confidence": {"score": confidence.score, "label": confidence.label, "components": confidence.components},
        "evidence": {"summary": {"kind": "metric_breakdown", "metric": numeric_column, "total": total, "average": average, "sample": len(values), "top_segment": top_segment}, "limitations": ["Bu bulgu yalnız seçili veri setindeki kayıtları kapsar; fiyat, promosyon veya dış faktörlerden kaynaklandığını göstermez."], "trace": {"dataset_version": dataset.id, "filters": [], "tool": "metric_breakdown.v2"}},
    }


def build_qualitative_distribution_insight(dataset: Dataset) -> dict:
    """Return a factual distribution when there is no reliable numeric metric."""
    sample = len(dataset.rows)
    column, leader, count = _top_category(dataset)
    if not column or not leader:
        return {"status": "INSUFFICIENT", "message": "İçgörü için yeterli, tekrarlanan veri bulunamadı."}
    share = round(100 * count / max(1, sample), 2)
    confidence = calculate_confidence(
        dq=max(0, 100 - len(dataset.quality_issues)), sample=min(100, sample * 4), join=100,
        effect=55, consistency=70, completeness=100 if sample else 0, outlier=100, coverage=100,
    )
    return {
        "status": "VERIFIED",
        "title": f"{column} dağılımında öne çıkan değer",
        "summary": f"{sample} kaydın {count} tanesinde {column} alanı “{leader}” olarak görülüyor (%{_format_number(share)}). Bu bulgu kaynak içindeki tekrar eden dağılımı gösterir; neden-sonuç ilişkisi kurmaz.",
        "confidence": {"score": confidence.score, "label": confidence.label, "components": confidence.components},
        "evidence": {
            "summary": {"kind": "qualitative_distribution", "field": column, "value": leader, "count": count, "share": share, "sample": sample},
            "limitations": ["Bu bulgu metinsel/kategorik tekrarları gösterir; ticari sonuç veya nedensellik çıkarmaz."],
            "trace": {"dataset_version": dataset.id, "filters": [], "tool": "categorical_distribution.v2"},
        },
    }


def _select_metric(dataset: Dataset) -> Optional[str]:
    candidates = []
    for column in dataset.columns:
        if normalized_column_name(column).endswith(("_id", "_no")):
            continue
        values = [parse_numeric_value(row.get(column)) for row in dataset.rows]
        numeric_count = sum(value is not None for value in values)
        if numeric_count >= 10 and numeric_count / max(1, len(dataset.rows)) >= 0.85:
            normalized = normalized_column_name(column)
            priority = next((index for index, term in enumerate(METRIC_PRIORITY) if term in normalized), len(METRIC_PRIORITY))
            candidates.append((priority, -numeric_count, column))
    return min(candidates)[2] if candidates else None


def _find_metric_column(dataset: Dataset, terms: tuple[str, ...]) -> Optional[str]:
    for column in dataset.columns:
        normalized = normalized_column_name(column)
        values = [parse_numeric_value(row.get(column)) for row in dataset.rows]
        if any(term in normalized for term in terms) and sum(value is not None for value in values) >= 10:
            return column
    return None


def _profitability_candidate(dataset: Dataset) -> Optional[dict]:
    sales = _find_metric_column(dataset, ("satis", "revenue", "ciro", "gelir"))
    profit = _find_metric_column(dataset, ("net_kar", "profit", "kar"))
    if not sales or not profit:
        return None
    pairs = [(parse_numeric_value(row.get(sales)), parse_numeric_value(row.get(profit))) for row in dataset.rows]
    pairs = [(sale, gain) for sale, gain in pairs if sale is not None and gain is not None and sale > 0]
    if len(pairs) < 10:
        return None
    total_sales, total_profit = sum(sale for sale, _ in pairs), sum(gain for _, gain in pairs)
    margin = round(100 * total_profit / total_sales, 2)
    dimension, weakest = _margin_by_segment(dataset, sales, profit)
    confidence = calculate_confidence(dq=max(0, 100 - len(dataset.quality_issues)), sample=min(100, len(pairs) * 4), join=100, effect=80, consistency=78, completeness=90, outlier=80, coverage=100, insufficient_data=False)
    detail = f" En düşük ağırlıklı marj {dimension} kırılımında {weakest['value']} için %{_format_number(weakest['margin'])} oldu." if weakest else ""
    return {"status": "VERIFIED", "title": "Kârlılık performansı", "summary": f"{len(pairs)} kayıtta toplam satış {_format_number(total_sales)}, net kâr {_format_number(total_profit)} ve ağırlıklı net kâr marjı %{_format_number(margin)} hesaplandı.{detail} Bu bulgu mevcut kayıtlardaki kârlılığı gösterir; nedenini tek başına açıklamaz.", "confidence": {"score": confidence.score, "label": confidence.label, "components": confidence.components}, "evidence": {"summary": {"kind": "profitability", "sales_metric": sales, "profit_metric": profit, "total_sales": round(total_sales, 2), "total_profit": round(total_profit, 2), "margin": margin, "sample": len(pairs), "weakest_segment": weakest}, "limitations": ["Marj; fiyat, indirim, stok, müşteri ve dönem etkilerinin nedenini tek başına göstermez."], "trace": {"dataset_version": dataset.id, "filters": [], "tool": "profitability_breakdown.v1"}}}


def _rate_risk_candidate(dataset: Dataset) -> Optional[dict]:
    column = _find_metric_column(dataset, ("churn", "iade", "iptal", "risk"))
    if not column:
        return None
    values = [value for row in dataset.rows if (value := parse_numeric_value(row.get(column))) is not None]
    if len(values) < 10:
        return None
    average = round(mean(values), 2)
    confidence = calculate_confidence(dq=max(0, 100 - len(dataset.quality_issues)), sample=min(100, len(values) * 4), join=100, effect=72, consistency=72, completeness=90, outlier=80, coverage=100, insufficient_data=False)
    return {"status": "VERIFIED", "title": f"{_metric_label(column)} risk görünümü", "summary": f"{len(values)} kayıtta {_metric_label(column).lower()} ortalaması %{_format_number(average)} olarak hesaplandı. Bu oran, seçili veri setinde izlenmesi gereken bir kalite/risk göstergesidir; nedenini tek başına kanıtlamaz.", "confidence": {"score": confidence.score, "label": confidence.label, "components": confidence.components}, "evidence": {"summary": {"kind": "rate_risk", "metric": column, "average": average, "sample": len(values)}, "limitations": ["Oranın değişim nedeni için dönem, segment ve operasyon verileri birlikte incelenmelidir."], "trace": {"dataset_version": dataset.id, "filters": [], "tool": "rate_profile.v1"}}}


def _margin_by_segment(dataset: Dataset, sales: str, profit: str) -> tuple[Optional[str], Optional[dict]]:
    candidates = []
    for column in dataset.columns:
        if column in {sales, profit} or normalized_column_name(column).endswith(("_id", "_no")):
            continue
        grouped: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
        for row in dataset.rows:
            sale, gain, group = parse_numeric_value(row.get(sales)), parse_numeric_value(row.get(profit)), str(row.get(column, "")).strip()
            if sale is not None and gain is not None and sale > 0 and group:
                grouped[group][0] += sale; grouped[group][1] += gain
        if not 2 <= len(grouped) <= 20:
            continue
        value, totals = min(grouped.items(), key=lambda item: item[1][1] / item[1][0])
        priority = next((index for index, term in enumerate(DIMENSION_PRIORITY) if term in normalized_column_name(column)), len(DIMENSION_PRIORITY))
        candidates.append((priority, column, {"column": column, "value": value, "margin": round(100 * totals[1] / totals[0], 2)}))
    if not candidates:
        return None, None
    _, column, result = min(candidates)
    return column, result


def _top_segment(dataset: Dataset, metric: str) -> tuple[Optional[str], Optional[dict]]:
    candidates = []
    for column in dataset.columns:
        if column == metric or normalized_column_name(column).endswith(("_id", "_no")):
            continue
        values = [str(row.get(column, "")).strip() for row in dataset.rows]
        distinct = {value for value in values if value}
        if not 2 <= len(distinct) <= min(20, max(2, len(dataset.rows) // 2)):
            continue
        grouped: dict[str, float] = defaultdict(float)
        for row in dataset.rows:
            value = parse_numeric_value(row.get(metric))
            group = str(row.get(column, "")).strip()
            if value is not None and group:
                grouped[group] += value
        if not grouped:
            continue
        leader, total = max(grouped.items(), key=lambda item: item[1])
        whole = sum(grouped.values())
        priority = next((index for index, term in enumerate(DIMENSION_PRIORITY) if term in normalized_column_name(column)), len(DIMENSION_PRIORITY))
        candidates.append((priority, -total, column, {"column": column, "value": leader, "total": round(total, 2), "share": round(100 * total / whole, 2)}))
    if not candidates:
        return None, None
    selected = min(candidates)
    return selected[2], selected[3]


def _top_category(dataset: Dataset) -> tuple[Optional[str], Optional[str], int]:
    candidates = []
    for column in dataset.columns:
        values = [str(row.get(column, "")).strip() for row in dataset.rows]
        populated = [value for value in values if value]
        distinct = set(populated)
        if len(populated) < 2 or not 2 <= len(distinct) <= min(20, max(2, len(dataset.rows) // 2)):
            continue
        leader = max(distinct, key=populated.count)
        count = populated.count(leader)
        priority = next((index for index, term in enumerate(DIMENSION_PRIORITY) if term in normalized_column_name(column)), len(DIMENSION_PRIORITY))
        candidates.append((priority, -count, column, leader, count))
    if not candidates:
        return None, None, 0
    _, _, column, leader, count = min(candidates)
    return column, leader, count


def _metric_label(column: str) -> str:
    labels = {"satis": "Satış", "revenue": "Gelir", "ciro": "Ciro", "gelir": "Gelir", "net_kar": "Net kâr", "kar": "Kâr", "maliyet": "Maliyet", "siparis": "Sipariş", "musteri": "Müşteri"}
    normalized = normalized_column_name(column)
    return next((label for key, label in labels.items() if key in normalized), column.replace("_", " ").title())


def _format_number(value: float) -> str:
    rendered = f"{value:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return rendered.rstrip("0").rstrip(",")
