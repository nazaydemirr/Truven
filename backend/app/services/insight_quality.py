"""Conservative quality gates for text-derived decision insights.

The product must not turn a repeated name, month or product label into a
management recommendation.  These helpers only recognise explicit,
operationally meaningful problem wording and require it to repeat across
records.  Unknown wording remains available in the source data, but is not
promoted as a decision insight.
"""
from __future__ import annotations

import re
from typing import Any

from app.services.data_engine import normalized_column_name


_PHRASE_LABELS = (
    ("fazla buz", "fazla buz"),
    ("siki olabilirdi", "kapak kapanışı"),
    ("teslimat gecikmesi", "teslimat gecikmesi"),
    ("teslimat gecikti", "teslimat gecikmesi"),
    ("gecikme", "gecikme"),
    ("gecikti", "gecikme"),
    ("fiyat yuksek", "fiyat algısı"),
    ("cok pahali", "fiyat algısı"),
    ("eksik geldi", "eksik teslim"),
    ("yanlis geldi", "hatalı teslim"),
    ("paketleme sorunu", "paketleme"),
    ("iade", "iade"),
    ("iptal", "iptal"),
)


def normalise_text(value: object) -> str:
    return normalized_column_name(str(value or "")).replace("_", " ")


def actionable_feedback_label(value: object) -> str | None:
    """Return a user-facing issue label only when the wording supports one."""
    text = normalise_text(value)
    padded = f" {text} "
    for phrase, label in _PHRASE_LABELS:
        if f" {phrase} " in padded:
            return label
    return None


def is_decision_ready_text_theme(theme: object, count: object, sample: object) -> bool:
    """A text theme needs an explicit issue, three readable texts and repetition."""
    try:
        return actionable_feedback_label(theme) is not None and int(count) >= 2 and int(sample) >= 3
    except (TypeError, ValueError):
        return False


def is_decision_ready_insight(result: dict[str, Any]) -> bool:
    """Keep older low-value keyword insights out of workspaces and reports too."""
    trace = ((result.get("evidence") or {}).get("trace") or {}) if isinstance(result, dict) else {}
    if trace.get("tool") != "qualitative.review.v1":
        return True
    summary = ((result.get("evidence") or {}).get("summary") or {})
    sample = summary.get("text_count") or summary.get("sample")
    count = summary.get("theme_count")
    theme = summary.get("theme")
    if not theme:
        match = re.search(r"“([^”]+)”", str(result.get("summary") or ""))
        theme = match.group(1) if match else None
    return is_decision_ready_text_theme(theme, count, sample)
