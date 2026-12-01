"""Construct the minimum, PII-safe evidence exposed to an LLM."""
from dataclasses import dataclass
import hashlib
import json
import re

from app.models.analysis import ProjectInsight


_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


class AIEvidenceError(ValueError):
    pass


@dataclass(frozen=True)
class AIEvidencePackage:
    workspace_id: str
    project_id: str
    insight_id: str
    numbers: tuple[str, ...]
    prompt_payload: dict
    evidence_hash: str


def build_ai_evidence(insight: ProjectInsight) -> AIEvidencePackage:
    result = insight.result
    evidence = result.get("evidence") or {}
    if result.get("status") != "VERIFIED" or not evidence:
        raise AIEvidenceError("Yalnız doğrulanmış içgörüler AI ile açıklanabilir.")
    if evidence.get("pii"):
        raise AIEvidenceError("PII içeren kanıt AI sağlayıcısına gönderilemez.")
    summary = evidence.get("summary") or {}
    trace = evidence.get("trace") or {}
    title = result.get("title")
    result_summary = result.get("summary")
    limitations = evidence.get("limitations")
    confidence = result.get("confidence") or {}
    if not isinstance(title, str) or not isinstance(result_summary, str) or not isinstance(limitations, list):
        raise AIEvidenceError("Kanıt paketi eksik veya geçersiz.")
    exposed_strings = [title, result_summary, *[item for item in limitations if isinstance(item, str)]]
    if any(_EMAIL.search(item) for item in exposed_strings):
        raise AIEvidenceError("PII içeren kanıt AI sağlayıcısına gönderilemez.")
    sample = summary.get("sample")
    if not isinstance(sample, (int, float)):
        raise AIEvidenceError("Kanıt paketi örneklem kapsamı içermelidir.")
    numeric_summary = {key: value for key, value in summary.items() if isinstance(value, (int, float))}
    if not numeric_summary:
        raise AIEvidenceError("Kanıt paketi doğrulanabilir kapsam içermelidir.")
    scope = {"sample": sample, "filters": trace.get("filters", [])}
    if "average" not in summary:
        scope = {**numeric_summary, "dataset_version": trace.get("dataset_version"), "filters": trace.get("filters", [])}
    payload = {
        "title": title,
        "summary": result_summary,
        "scope": scope,
        "confidence": {"score": confidence.get("score"), "label": confidence.get("label")},
        "limitations": limitations,
    }
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return AIEvidencePackage(
        workspace_id=insight.workspace_id,
        project_id=insight.project_id,
        insight_id=insight.id,
        # Any number exposed in the prompt is legitimate evidence. Keeping this
        # list derived from the actual payload prevents a model from being
        # rejected merely for restating the visible confidence score, while the
        # validator still blocks numbers not present in the evidence package.
        numbers=tuple(dict.fromkeys(_prompt_numbers({
            "result_summary": result_summary,
            "scope": scope,
            "confidence": payload["confidence"],
            "limitations": limitations,
        }))),
        prompt_payload=payload,
        evidence_hash=hashlib.sha256(encoded).hexdigest(),
    )


def _prompt_numbers(value) -> list[str]:
    if isinstance(value, bool) or value is None:
        return []
    if isinstance(value, (int, float)):
        return [str(value)]
    if isinstance(value, dict):
        return [number for item in value.values() for number in _prompt_numbers(item)]
    if isinstance(value, (list, tuple)):
        return [number for item in value for number in _prompt_numbers(item)]
    if isinstance(value, str):
        return re.findall(r"\d+(?:[.,]\d+)?", value)
    return []
