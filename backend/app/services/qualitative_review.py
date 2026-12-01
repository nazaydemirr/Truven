"""Small, reproducible first-pass review for project-scoped text sources.

The AI planner decides that a text field is worth reviewing.  This verifier
then counts only PII-masked, repeated terms so an insight can state exactly
what was observed without pretending to understand intent or sentiment that
is not evidenced by the source.
"""
import re
from collections import Counter

from app.services.insight_quality import actionable_feedback_label
from app.services.pii import mask_text


_TOKEN = re.compile(r"[a-zçğıöşü]{3,}", re.IGNORECASE)
_STOPWORDS = {
    "ama", "bir", "bile", "bize", "bu", "çok", "daha", "değil", "gibi", "için", "ile", "kadar", "olarak", "olan", "oldu", "olanlar", "sonra", "şey", "tüm", "ve", "veya", "ya", "yani",
}


def review_texts(texts: list[object]) -> dict:
    """Return aggregate, non-identifying signals from text records only."""
    per_record = []
    masked_count = 0
    for value in texts:
        text = mask_text(str(value or ""))
        if "[PII:" in text:
            masked_count += 1
        # A repeated token is not automatically a decision signal: names,
        # months and product labels are common false positives.  We only keep
        # an explicit operational issue supported by the actual text.
        label = actionable_feedback_label(text)
        terms = {token.casefold() for token in _TOKEN.findall(text) if token.casefold() not in _STOPWORDS}
        if terms:
            per_record.append({label} if label else set())
    counts = Counter(term for record in per_record for term in record)
    ranked_terms = sorted(((term, count) for term, count in counts.items() if count >= 2), key=lambda item: (-item[1], item[0]))[:5]
    themes = [
        {"term": term, "count": count, "share": round(100 * count / max(1, len(per_record)), 2)}
        for term, count in ranked_terms
    ]
    return {
        "analyzed_text_count": len(texts),
        "usable_text_count": len(per_record),
        "masked_record_count": masked_count,
        "themes": themes,
    }
