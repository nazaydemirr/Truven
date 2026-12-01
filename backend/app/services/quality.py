import re
from typing import Dict, List, Optional


def assess_quality_issues(
    rows: List[Dict[str, object]], columns: List[str], expected_types: Optional[Dict[str, str]] = None
) -> List[Dict[str, object]]:
    """Returns reason-coded quality findings without changing the raw records."""
    issues = []
    seen = set()
    for index, row in enumerate(rows, start=1):
        fingerprint = tuple(row.get(column, "") for column in columns)
        if fingerprint in seen:
            issues.append({"row": index, "reason_code": "DUPLICATE_RECORD", "proposed_action": "review"})
        seen.add(fingerprint)
        for column in columns:
            if row.get(column, "") in (None, ""):
                issues.append({"row": index, "column": column, "reason_code": "MISSING_VALUE", "proposed_action": "keep_as_is"})
            elif expected_types and expected_types.get(column) == "metric" and not re.match(r"^[-+]?\d+(?:[.,]\d+)?$", str(row[column]).strip()):
                issues.append({"row": index, "column": column, "reason_code": "INVALID_METRIC", "proposed_action": "review"})
    return issues
