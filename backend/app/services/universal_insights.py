"""Evidence-led, plain-language insights for arbitrary structured project data.

The service deliberately chooses its analysis from the supplied schema instead
of assuming an industry, a product catalogue, or a feedback format.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from statistics import median

from app.services.data_engine import normalized_column_name, parse_numeric_value


POSITIVE = ("harika", "guzel", "iyi", "memnun", "basarili", "lezzetli", "oneririm", "taze")
NEGATIVE = ("gecikti", "gecikme", "sorun", "sorunu", "kotu", "yuksek", "eksik", "sikayet", "hata", "iptal", "iade", "memnun degil", "fazla buz", "siki olabilirdi")
STOPWORDS = {"ve", "ile", "bir", "bu", "icin", "gibi", "daha", "ama", "cok", "olan", "olarak", "da", "de", "mi", "mu", "iyi", "guzel", "hizmet", "urun", "yorum", "var", "yok", "geldi", "oldu", "biraz", "sonra", "kadar", "olabilirdi", "gerekiyor"}
TOPIC_LABELS = {"kapagi": "kapak", "siki": "kapak sıkılığı", "soguk": "ısı", "buz": "fazla buz", "gecikme": "gecikme", "fiyat": "fiyat", "paketleme": "paketleme", "teslimat": "teslimat"}
TOPIC_ACTIONS = {
    "kapak": "Paketleme adımında kapak kapanışını kontrol edin ve aynı ambalajla kısa bir kontrol testi yapın.",
    "kapanış kontrolü": "İlgili kapanış/kontrol adımını gözden geçirin ve sorunun oluştuğu noktada kısa bir kontrol testi yapın.",
    "fazla buz": "Hazırlama ölçüsünü ve uygulanan standardı kontrol edin; güncel standardı ilgili ekiple netleştirin.",
    "teslimat": "Teslimat akışındaki süreleri kontrol edin; gecikmenin yoğunlaştığı adım için sorumlu ve kontrol tarihi belirleyin.",
    "gecikme": "İş akışındaki bekleme sürelerini kaydedin; gecikmenin tekrar ettiği adım için sorumlu ve kontrol tarihi belirleyin.",
    "fiyat": "İlgili kayıtları fiyat ve sunulan değerle birlikte inceleyin; değişiklik yapmadan önce aynı kapsamda karşılaştırma yapın.",
    "paketleme": "Paketleme adımını kaynak kayıtlarla kontrol edin; uygulanacak düzeltmeyi sorumlu ve tarih atayarak takip edin.",
    "iade": "İade gerekçelerini ayrı inceleyin; tekrar eden süreci belirleyip düzeltme için sorumlu ve tarih atayın.",
    "iptal": "İptal kayıtlarını aynı aşamaya göre gruplandırın; tekrar eden adımı doğrulayıp sorumlu ve kontrol tarihi belirleyin.",
}


def _normalise(value: object) -> str:
    return normalized_column_name(str(value or "")).replace("_", " ")


def _date(value: object) -> datetime | None:
    for pattern in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(str(value).strip(), pattern)
        except ValueError:
            pass
    return None


def _confidence(sample: int, strength: int = 0) -> dict:
    score = min(88, 48 + min(sample, 30) + strength)
    return {"score": score, "label": "Güçlü" if score >= 70 else "İnceleme gerekli"}


def _has_signal(text: str, terms: tuple[str, ...]) -> bool:
    padded = f" {text} "
    return any(f" {term} " in padded for term in terms)


def _feedback_topics(texts: list[str]) -> list[str]:
    """Name the issue attached to a negative statement, not nearby product words.

    OCR'd text often combines a problem sentence with praise for a product in
    the same review. A simple word-frequency window then incorrectly turns
    the product name into the problem. The explicit patterns below only name
    a topic when the negative wording itself supports it. Unknown wording is
    deliberately left for source review instead of becoming a false insight.
    """
    labels: list[str] = []

    def add(label: str) -> None:
        if label not in labels and len(labels) < 2:
            labels.append(label)

    for text in texts:
        tokens = set(text.split())
        if "siki olabilirdi" in text:
            add("kapak" if {"kapak", "kapagi"} & tokens else "kapanış kontrolü")
        if "fazla buz" in text:
            add("fazla buz")
        if "teslimat" in tokens and ("gecikti" in tokens or "gecikme" in tokens):
            add("teslimat")
        elif "gecikti" in tokens or "gecikme" in tokens:
            add("gecikme")
        if "fiyat" in tokens and "yuksek" in tokens:
            add("fiyat")
        if "paketleme" in tokens and any(term in tokens for term in ("sorun", "sorunu", "eksik", "hata")):
            add("paketleme")
        if "iade" in tokens:
            add("iade")
        if "iptal" in tokens:
            add("iptal")

    return labels


def _feedback_action(topics: list[str], topic_copy: str) -> str:
    direct_actions = [TOPIC_ACTIONS[topic] for topic in topics if topic in TOPIC_ACTIONS]
    if direct_actions:
        return f"{' '.join(direct_actions[:2])} Her düzeltme için sorumlu kişiyi ve kontrol tarihini belirleyin. Ardından yeni yorumlarda aynı başlığın azalıp azalmadığını takip edin."
    return f"Önce {topic_copy} geçen yorumları ayrı bir listede toplayın. Her başlık için sorumlu kişiyi ve kontrol tarihini belirleyin; ilk düzeltmeden sonra yeni yorumlarda aynı başlığın azalıp azalmadığını takip edin."


def _success_measure(kind: str, trace: dict) -> str:
    if kind == "text_feedback":
        topics = trace.get("topics") or ["bu başlık"]
        return f"Sonraki yorumlarda {', '.join(topics)} ile ilgili olumsuz kayıt sayısının azalıp azalmadığını izleyin."
    if kind == "group_comparison":
        return f"{trace.get('metric', 'Bu ölçüm')} değerini {trace.get('leading_group', 'öne çıkan grup')} ve diğer gruplarda aynı dönem için yeniden karşılaştırın."
    if kind == "time_change":
        return f"{trace.get('metric', 'Bu ölçüm')} değerini bir sonraki dönemle karşılaştırın; değişimin yönünü ve büyüklüğünü kaydedin."
    if kind == "category_concentration":
        return f"{trace.get('field', 'Bu alan')} içinde “{trace.get('value', 'öne çıkan değer')}” oranının sonraki yüklemede değişip değişmediğini kontrol edin."
    return "İlgili ölçümü bir sonraki veri güncellemesinde aynı kapsamla tekrar kontrol edin."


def _outlier_count(values: list[float]) -> int:
    if len(values) < 8:
        return 0
    ordered = sorted(values)
    def percentile(fraction: float) -> float:
        position = (len(ordered) - 1) * fraction
        lower = int(position)
        upper = min(lower + 1, len(ordered) - 1)
        return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)
    first, third = percentile(.25), percentile(.75)
    spread = third - first
    if spread == 0:
        return sum(value != first for value in values)
    return sum(value < first - 1.5 * spread or value > third + 1.5 * spread for value in values)


def _trend_context(rows: list[dict], metric: str, date_column: str, categories: list[str], numeric: list[str]) -> dict | None:
    """Find an observed companion to a time change without claiming causality.

    We compare the earlier and later halves of the available period ourselves.
    This makes the insight useful to a non-technical reader: it names the
    group that changed most, or the other measured value that moved alongside
    the metric.  It remains evidence-led by labelling every relation as an
    observed pattern, never a cause.
    """
    dated = [(point, row) for row in rows if (point := _date(row.get(date_column)))]
    ordered_dates = sorted({point for point, _ in dated})
    if len(ordered_dates) < 3:
        return None
    boundary = ordered_dates[(len(ordered_dates) - 1) // 2]
    earlier = [row for point, row in dated if point <= boundary]
    later = [row for point, row in dated if point > boundary]
    if not earlier or not later:
        return None

    group_candidates: list[dict] = []
    for category in categories[:6]:
        values = {str(row.get(category, "")).strip() for _, row in dated if str(row.get(category, "")).strip()}
        for value in values:
            before = [parse_numeric_value(row.get(metric)) for row in earlier if str(row.get(category, "")).strip() == value]
            after = [parse_numeric_value(row.get(metric)) for row in later if str(row.get(category, "")).strip() == value]
            before = [number for number in before if number is not None]
            after = [number for number in after if number is not None]
            if not before or not after or len(before) + len(after) < 3:
                continue
            start, end = sum(before) / len(before), sum(after) / len(after)
            if start == 0:
                continue
            change = (end - start) / abs(start)
            if abs(change) < .15:
                continue
            group_candidates.append({
                "type": "group",
                "field": category,
                "value": value,
                "start": start,
                "end": end,
                "change": change,
                "early_count": len(before),
                "late_count": len(after),
            })
    if group_candidates:
        return max(group_candidates, key=lambda item: abs(item["change"]))

    companion_candidates: list[dict] = []
    for companion in numeric:
        if companion == metric:
            continue
        before = [parse_numeric_value(row.get(companion)) for row in earlier]
        after = [parse_numeric_value(row.get(companion)) for row in later]
        before = [number for number in before if number is not None]
        after = [number for number in after if number is not None]
        if not before or not after:
            continue
        start, end = sum(before) / len(before), sum(after) / len(after)
        if start == 0:
            continue
        change = (end - start) / abs(start)
        if abs(change) >= .15:
            companion_candidates.append({"type": "metric", "metric": companion, "start": start, "end": end, "change": change})
    if companion_candidates:
        return max(companion_candidates, key=lambda item: abs(item["change"]))
    return None


def _trend_action(metric: str, context: dict | None) -> str:
    if context and context["type"] == "group":
        direction = "düşüş" if context["change"] < 0 else "artış"
        possessive_direction = "düşüşün" if context["change"] < 0 else "artışın"
        return (
            f"{metric} değişimi {context['field']} “{context['value']}” grubunda daha belirgin: "
            f"erken dönemde ortalama {_format(context['start'])}, sonraki dönemde {_format(context['end'])}. "
            f"Önce bu gruptaki {context['early_count'] + context['late_count']} kaydı inceleyin; {possessive_direction} tekrar ettiği işlem veya koşulu sorumlu kişi ve kontrol tarihiyle takip edin."
        )
    if context and context["type"] == "metric":
        direction = "azaldı" if context["change"] < 0 else "arttı"
        return (
            f"Aynı dönemde {context['metric']} ortalaması da {_format(context['start'])} seviyesinden {_format(context['end'])} seviyesine {direction}. "
            f"Bu tek başına nedeni kanıtlamaz; ancak {metric} ile birlikte bu alanın değiştiği kayıtları önce inceleyin ve doğrulama için sorumlu kişi atayın."
        )
    return (
        f"{metric} değişimi veri içinde doğrulandı. Açıklayabilecek bir kategori veya ikinci ölçüm bulunmadığı için, "
        "önce bu tarih aralığındaki kayıtların eksik alanlarını tamamlayın; sonraki yüklemede aynı değişimi tekrar kontrol edin."
    )


def _record(key: str, title: str, summary: str, action: str, *, sample: int, kind: str, trace: dict, strength: int = 0) -> dict:
    return {
        "key": key,
        "title": title,
        "summary": summary,
        "action": action,
        "success_measure": _success_measure(kind, trace),
        "confidence": _confidence(sample, strength),
        "evidence": {
            "summary": {"kind": kind, "sample": sample, **trace},
            "limitations": ["Bu bulgu yalnızca bu projedeki yapılandırılmış kayıtları gösterir; tek başına neden-sonuç kanıtlamaz."],
            "trace": {"tool": "universal_project_insights.v1", **trace},
        },
    }


def build_universal_insights(rows: list[dict]) -> list[dict]:
    """Return a small set of decision-ready observations supported by rows."""
    if len(rows) < 3:
        return []
    columns = list(rows[0])
    numeric = [
        column for column in columns
        if not normalized_column_name(column).endswith(("_id", "_no", "sirasi", "sira"))
        and sum(parse_numeric_value(row.get(column)) is not None for row in rows) / len(rows) >= .85
    ]
    dates = [column for column in columns if sum(_date(row.get(column)) is not None for row in rows) / len(rows) >= .85]
    categories = [
        column for column in columns
        if column not in numeric + dates
        and not any(token in normalized_column_name(column) for token in ("kaynak", "dosya", "source", "file"))
        and 2 <= len({str(row.get(column, "")).strip() for row in rows if str(row.get(column, "")).strip()}) <= min(20, len(rows) // 2)
    ]
    text_columns = [
        column for column in columns
        if column not in numeric + dates
        and not any(token in normalized_column_name(column) for token in ("kaynak", "dosya", "tarih", "sahip", "yazar", "isim", "ad"))
        and sum(len(str(row.get(column, "")).strip()) >= 12 for row in rows) >= 3
    ]
    text_columns.sort(key=lambda column: 0 if any(token in normalized_column_name(column) for token in ("yorum", "not", "aciklama", "comment", "feedback", "metin")) else 1)
    findings: list[dict] = []

    for metric in numeric[:3]:
        values = [parse_numeric_value(row.get(metric)) for row in rows]
        numbers = [value for value in values if value is not None]
        unusual = _outlier_count(numbers)
        if unusual:
            findings.append(_record(
                f"outlier-{normalized_column_name(metric)}",
                f"{metric} alanında alışılmadık kayıtlar var",
                f"{len(numbers)} kaydın {unusual} tanesi {metric} için normal aralığın dışında görünüyor.",
                f"Önce {unusual} kaydı kaynak belgesiyle kontrol edin. Veri giriş hatasıysa düzeltin; gerçek bir durumsa bu kayıtları ayrı bir olay olarak takip edin.",
                sample=len(numbers), kind="outlier", trace={"metric": metric, "outlier_count": unusual}, strength=9,
            ))

    # A concentration is useful in every domain: a branch, status, product,
    # channel, owner or any other category may dominate the incoming records.
    for column in categories:
        values = [str(row.get(column, "")).strip() for row in rows if str(row.get(column, "")).strip()]
        value, count = Counter(values).most_common(1)[0]
        share = round(count / len(values) * 100, 1)
        if share >= 55:
            findings.append(_record(
                f"concentration-{normalized_column_name(column)}-{normalized_column_name(value)}",
                f"{column} alanında tek bir değer öne çıkıyor",
                f"{len(values)} kaydın %{str(share).replace('.', ',')}’inde {column} “{value}” olarak yer alıyor.",
                f"“{value}” grubunu ayrı inceleyin; bu yoğunluğun beklenen bir durum mu yoksa takip edilmesi gereken bir dengesizlik mi olduğunu doğrulayın.",
                sample=len(values), kind="category_concentration", trace={"field": column, "value": value, "count": count, "share": share}, strength=8,
            ))

    # Compare averages only when enough observations exist in each group.
    for metric in numeric[:3]:
        for category in categories[:4]:
            grouped: dict[str, list[float]] = defaultdict(list)
            for row in rows:
                value, group = parse_numeric_value(row.get(metric)), str(row.get(category, "")).strip()
                if value is not None and group:
                    grouped[group].append(value)
            eligible = {group: values for group, values in grouped.items() if len(values) >= 2}
            if len(eligible) < 2:
                continue
            averages = {group: sum(values) / len(values) for group, values in eligible.items()}
            leader, leader_value = max(averages.items(), key=lambda item: item[1])
            baseline = median(averages.values())
            if baseline == 0 or abs(leader_value - baseline) / abs(baseline) < .2:
                continue
            findings.append(_record(
                f"comparison-{normalized_column_name(metric)}-{normalized_column_name(category)}",
                f"{metric} değeri {category} gruplarında farklılaşıyor",
                f"{category} “{leader}” grubunda {metric} ortalaması {_format(leader_value)}. Bu, diğer grupların ortancasından belirgin biçimde yüksek.",
                f"“{leader}” grubundaki kayıtları diğer gruplarla karşılaştırın; farkın dönem, süreç veya kayıt biçiminden kaynaklanıp kaynaklanmadığını kontrol edin.",
                sample=sum(len(values) for values in eligible.values()), kind="group_comparison", trace={"metric": metric, "group_field": category, "leading_group": leader, "average": round(leader_value, 4)}, strength=10,
            ))
            break

    # Date + number creates a plain change observation without asserting cause.
    for metric in numeric[:2]:
        for date_column in dates[:2]:
            series: dict[datetime, list[float]] = defaultdict(list)
            for row in rows:
                point, value = _date(row.get(date_column)), parse_numeric_value(row.get(metric))
                if point and value is not None:
                    series[point].append(value)
            if len(series) < 3:
                continue
            ordered = sorted((point, sum(values) / len(values)) for point, values in series.items())
            start, end = ordered[0][1], ordered[-1][1]
            if start == 0 or abs(end - start) / abs(start) < .15:
                continue
            direction = "arttı" if end > start else "azaldı"
            context = _trend_context(rows, metric, date_column, categories, numeric)
            context_summary = ""
            if context and context["type"] == "group":
                context_summary = (
                    f" Aynı karşılaştırmada {context['field']} “{context['value']}” grubunda ortalama "
                    f"{_format(context['start'])} seviyesinden {_format(context['end'])} seviyesine {'azaldı' if context['change'] < 0 else 'arttı'}; "
                    "bu bir neden iddiası değil, kontrol edilmesi gereken eşzamanlı bir değişimdir."
                )
            elif context and context["type"] == "metric":
                context_summary = (
                    f" Aynı dönemde {context['metric']} ortalaması da {_format(context['start'])} seviyesinden {_format(context['end'])} seviyesine "
                    f"{'azaldı' if context['change'] < 0 else 'arttı'}; bu bir neden iddiası değil, kontrol edilmesi gereken eşzamanlı bir değişimdir."
                )
            findings.append(_record(
                f"trend-{normalized_column_name(metric)}-{normalized_column_name(date_column)}",
                f"{metric} zaman içinde {direction}",
                f"{date_column} alanındaki ilk ve son kayıt karşılaştırıldığında {metric} ortalaması {_format(start)} seviyesinden {_format(end)} seviyesine {direction}.{context_summary}",
                _trend_action(metric, context),
                sample=sum(len(values) for values in series.values()), kind="time_change", trace={"metric": metric, "date_field": date_column, "start": round(start, 4), "end": round(end, 4), "direction": direction, "observed_context": context}, strength=10,
            ))
            break

    # Free text gets a sentiment pulse, never a bare repeated-word card.
    for column in text_columns[:2]:
        texts = [_normalise(row.get(column)) for row in rows if len(str(row.get(column, "")).strip()) >= 12]
        negative_texts = [text for text in texts if _has_signal(text, NEGATIVE)]
        negative = len(negative_texts)
        positive = sum(_has_signal(text, POSITIVE) for text in texts)
        topics = _feedback_topics(negative_texts) if negative >= 2 else []
        if topics:
            topic_copy = ", ".join(f"“{topic}”" for topic in topics) or "bu yorumlarda geçen başlıklar"
            findings.append(_record(
                f"feedback-risk-{normalized_column_name(column)}",
                f"{topic_copy} ile ilgili yorumlar öncelikli ele alınmalı",
                f"{len(texts)} okunabilir metnin {negative} tanesinde olumsuz bir ifade var. Bu yorumlarda en sık öne çıkan başlıklar: {topic_copy}.",
                _feedback_action(topics, topic_copy),
                sample=len(texts), kind="text_feedback", trace={"field": column, "negative_count": negative, "positive_count": positive, "topics": topics}, strength=8,
            ))
        elif positive >= 3:
            findings.append(_record(
                f"feedback-positive-{normalized_column_name(column)}",
                "Yorumlarda olumlu geri bildirim öne çıkıyor",
                f"{len(texts)} okunabilir metnin {positive} tanesinde olumlu bir ifade görüldü.",
                "Olumlu yorumları kaynak kayıtlarla inceleyin; hangi hizmet, ürün veya süreçle ilişkilendiğini etiketleyerek tekrarlanabilir bir uygulama olup olmadığını kontrol edin.",
                sample=len(texts), kind="text_feedback", trace={"field": column, "negative_count": negative, "positive_count": positive}, strength=6,
            ))
    source_names = list(dict.fromkeys(str(row.get("kaynak_dosyası", "Kaynak")) for row in rows))
    for finding in findings:
        finding["evidence"]["trace"]["source_names"] = source_names
    return sorted(findings, key=lambda item: item["confidence"]["score"], reverse=True)[:5]


def _format(value: float) -> str:
    return (f"{value:,.2f}").replace(",", "_").replace(".", ",").replace("_", ".").rstrip("0").rstrip(",")
