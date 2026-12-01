"""Project-level, evidence-led recommendations from structured customer feedback."""
from __future__ import annotations

import re
import unicodedata
from collections import defaultdict


def _normalise(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9 ]+", " ", text)


def _contains(text: str, terms: tuple[str, ...]) -> bool:
    return any(re.search(rf"\b{re.escape(term)}", text) for term in terms)


POSITIVE = ("iyi", "harika", "lezzetli", "guzel", "taze", "basarili", "memnun", "sahane", "mukemmel", "dengeli", "hosuma", "oneririm", "doyurucu", "kivamli")
NEGATIVE = ("fazla buz", "daha uygun", "siki olabilirdi", "sicak olabilirdi", "gecikti", "gec geldi", "yuksek fiyat", "fiyat yuksek", "stres")
THEMES = (
    ("Soğuk içecekler", ("cold brew", "ice latte", "soguk kahve", "bubble tea", "limonata", "milkshake", "detox"), "positive", "Soğuk içecekleri menüde daha görünür yapın; benzer seçenekleri küçük denemelerle test edin."),
    ("Kahve çeşitleri", ("kahve", "latte", "espresso", "cappuccino", "mocha", "flat white", "turk kahvesi"), "positive", "Beğenilen kahveleri menüde öne çıkarın ve benzer profil seçeneklerini sınırlı bir denemeyle test edin."),
    ("Tatlılar", ("cheesecake", "brownie", "cookie", "tiramisu", "waffle", "french toast", "pancake", "kurabiye"), "positive", "Beğenilen tatlıları kahve eşleşmeleriyle görünürleştirin; benzer tatlıları küçük bir menü testiyle deneyin."),
    ("Kahvaltı ve atıştırmalıklar", ("sandvic", "bagel", "wrap", "menemen", "bazlama", "croissant", "granola", "club"), "positive", "Bu kategoriyi özellikle kahve eşleşmeleriyle öne çıkarın; benzer pratik seçenekleri sınırlı bir denemeyle test edin."),
    ("Teslimat ve paketleme", ("teslimat", "kurye", "paketleme", "siparis"), "negative", "Teslimat ve paketleme notlarını vardiya/saat bazında inceleyin; gecikme veya ısı kaybı görülen adımı önce düzeltin."),
    ("Fiyat algısı", ("fiyat", "uygun"), "negative", "Fiyat eleştirilerini ürün ve porsiyonla birlikte gözden geçirin; indirim yerine değer algısını artıracak paketleri test edin."),
)


def _display_term(term: str) -> str:
    labels = {
        "ice latte": "ice latte",
        "cold brew": "cold brew",
        "bubble tea": "bubble tea",
        "soguk kahve": "soğuk kahve",
        "flat white": "flat white",
        "turk kahvesi": "Türk kahvesi",
        "french toast": "french toast",
        "sandvic": "sandviç",
        "kahve": "kahveler",
    }
    return labels.get(term, term)


def _comment_column(rows: list[dict]) -> str | None:
    if not rows:
        return None
    columns = list(rows[0])
    normalized = {_normalise(column): column for column in columns}
    # Field names such as ``yorum_sahibi`` also include the word "yorum".
    # Prefer an actual text field before considering fuzzy matches.
    for name in ("yorum", "comment", "feedback", "review", "metin", "aciklama", "açıklama"):
        if name in normalized:
            return normalized[name]
    candidates = [
        column
        for column in columns
        if any(word in _normalise(column) for word in ("yorum", "comment", "feedback", "review", "metin"))
        and not any(word in _normalise(column) for word in ("sahibi", "yazar", "ad", "isim", "tarih"))
    ]
    return candidates[0] if candidates else None


def build_feedback_recommendations(rows: list[dict]) -> list[dict]:
    """Return only recommendations whose counts and excerpts are traceable to rows."""
    column = _comment_column(rows)
    if not column:
        return []
    comments = [(row, _normalise(row.get(column))) for row in rows if len(_normalise(row.get(column))) >= 12]
    if len(comments) < 3:
        return []
    recommendations = []
    for label, terms, preferred_signal, action in THEMES:
        matches = []
        for row, text in comments:
            if not _contains(text, terms):
                continue
            positive, negative = _contains(text, POSITIVE), _contains(text, NEGATIVE)
            signal = "negative" if negative and not positive else "positive" if positive else "neutral"
            matches.append((row, signal))
        positive_count = sum(signal == "positive" for _, signal in matches)
        negative_count = sum(signal == "negative" for _, signal in matches)
        count = positive_count + negative_count
        if preferred_signal == "negative":
            # Operational themes should be raised only when the data contains
            # repeated negative feedback. A positive packaging comment is not an
            # improvement problem and must not inherit a corrective action.
            if negative_count < 2:
                continue
            is_opportunity = True
            count = negative_count
        else:
            if positive_count < 2:
                continue
            is_opportunity = False
            count = positive_count
        title = f"{label} için iyileştirme fırsatı" if is_opportunity else f"{label} beğeniliyor"
        if is_opportunity:
            summary = f"{count} yorumda {label.lower()} ile ilgili iyileştirme notu bulundu. Bu yorumlar karar vermeden önce ilgili kayıtlarla kontrol edilmelidir."
        else:
            summary = f"{positive_count} yorumda {label.lower()} hakkında olumlu ifade bulundu. Bu, kategorinin öne çıkarılması için kontrol edilebilir bir işaret sunar."
        evidence_rows = [row for row, signal in matches if signal == ("negative" if is_opportunity else "positive")]
        source_names = list(dict.fromkeys(str(row.get("kaynak_dosyası", "Kaynak")) for row in evidence_rows))
        score = min(88, 48 + count * 7 + min(len(source_names), 5) * 3)
        product_mentions = [
            _display_term(term)
            for term in terms
            if term not in {"kahve", "uygun", "siparis"}
            and any(_contains(_normalise(row.get(column)), (term,)) for row in evidence_rows)
        ][:3]
        product_copy = ", ".join(product_mentions)
        if not is_opportunity and product_copy:
            summary = (
                f"{positive_count} yorumda {label.lower()} hakkında olumlu ifade bulundu. "
                f"Öne çıkan ürünler: {product_copy}. Bu, kategorinin öne çıkarılması için kontrol edilebilir bir işaret sunar."
            )
            action = f"Öne çıkan ürünleri ({product_copy}) menüde görünürleştirin; aynı kategoriden benzer bir seçeneği sınırlı bir menü testiyle deneyin."
        recommendations.append({
            "key": _normalise(label), "title": title, "summary": summary, "action": action,
            "confidence": {"score": score, "label": "Güçlü" if score >= 70 else "İnceleme gerekli"},
            "evidence": {
                "summary": {"kind": "project_feedback_theme", "theme": label, "sample": len(comments), "matched_count": count, "positive_count": positive_count, "negative_count": negative_count},
                "limitations": ["Bu sonuç yalnız yapılandırılmış yorum metinlerine dayanır; satış, maliyet veya tekrar satın alma etkisini tek başına göstermez."],
                "trace": {"tool": "project_feedback_recommendations.v1", "comment_field": column, "source_names": source_names, "matched_comment_count": count, "mentioned_products": product_mentions, "matched_examples": [str(row.get(column, ""))[:220] for row in evidence_rows[:3]]},
            },
        })
    return sorted(recommendations, key=lambda item: (item["confidence"]["score"], item["evidence"]["summary"]["matched_count"]), reverse=True)[:4]
