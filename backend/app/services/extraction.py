from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class ExtractionResult:
    rows: List[Dict[str, object]]
    confidence: float


def route_extraction_result(result: ExtractionResult, review_threshold: float = 0.85) -> str:
    """Extraction providers return confidence; uncertain table structure never auto-progresses."""
    return "READY_FOR_PII_GATEWAY" if result.confidence >= review_threshold else "WAITING_FOR_REVIEW"
