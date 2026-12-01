"""Evidence serialization remains backend-owned and trace-preserving."""

import json


def _size(value: dict) -> int:
    return len(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def build_evidence(summary: dict, scope: dict, limitations: list, trace_ref: str, slices: list, max_bytes: int):
    evidence = {"summary": summary, "scope": scope, "limitations": limitations, "trace_ref": trace_ref, "slices": []}
    if _size(evidence) > max_bytes:
        return None
    for slice_item in slices:
        candidate = {**evidence, "slices": evidence["slices"] + [slice_item]}
        if _size(candidate) > max_bytes:
            break
        evidence = candidate
    return evidence
