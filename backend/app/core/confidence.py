from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class ConfidenceResult:
    score: Optional[float]
    label: str
    components: dict[str, float]


WEIGHTS = {
    "dq": 0.15, "sample": 0.15, "join": 0.15, "effect": 0.15,
    "consistency": 0.15, "completeness": 0.10, "outlier": 0.05,
    "coverage": 0.10,
}


def calculate_confidence(*, insufficient_data: bool = False, **components: float) -> ConfidenceResult:
    """Implement the deterministic PRD confidence formula; LLMs never score insights."""
    normalized = {name: max(0.0, min(100.0, float(components.get(name, 0)))) for name in WEIGHTS}
    if insufficient_data:
        return ConfidenceResult(None, "INSUFFICIENT_DATA", normalized)
    score = round(sum(normalized[name] * weight for name, weight in WEIGHTS.items()), 2)
    label = "Low" if score < 50 else "Medium" if score < 70 else "Strong" if score < 85 else "Very Strong"
    return ConfidenceResult(score, label, normalized)
