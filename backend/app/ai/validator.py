import re
from dataclasses import dataclass

from app.ai.evidence import AIEvidencePackage


class AIOutputValidationError(ValueError):
    pass


@dataclass(frozen=True)
class AIExplanationContent:
    summary: str
    evidence: str
    limitations: tuple[str, ...]
    next_check: str
    action_reason: str


def validate_ai_explanation(payload: dict, evidence: AIEvidencePackage) -> AIExplanationContent:
    if not isinstance(payload, dict):
        raise AIOutputValidationError("AI yanıtı JSON nesnesi olmalıdır.")
    summary = payload.get("summary")
    evidence_text = payload.get("evidence")
    limitations = payload.get("limitations")
    next_check = payload.get("next_check")
    action_reason = payload.get("action_reason")
    # Some OpenAI-compatible models return the only limitation as a JSON string
    # despite the schema instruction. It is semantically unambiguous, so turn it
    # into the canonical list form before applying the same evidence checks.
    if isinstance(limitations, str) and limitations.strip():
        limitations = [limitations]
    if not isinstance(summary, str) or not isinstance(limitations, list) or not limitations or not isinstance(next_check, str):
        raise AIOutputValidationError("AI yanıtında özet, sınırlılıklar ve sonraki kontrol zorunludur.")
    if not all(isinstance(item, str) and item.strip() for item in limitations):
        raise AIOutputValidationError("AI yanıtındaki sınırlılıklar geçersizdir.")
    # V2 kayıtlarıyla uyum için yeni öğretici alanlar gelmezse mevcut güvenli
    # özet ve öneriden türetilir. V3 istemi bunları modelden açıkça ister.
    evidence_text = evidence_text.strip() if isinstance(evidence_text, str) and evidence_text.strip() else summary
    action_reason = action_reason.strip() if isinstance(action_reason, str) and action_reason.strip() else "Bu adım, görülen farkın nereden kaynaklandığını daha iyi anlamaya yardımcı olur."
    values = (summary, evidence_text, *limitations, next_check, action_reason)
    if any(_contains_unexpected_script(value) for value in values):
        raise AIOutputValidationError("AI yanıtı kullanıcı diline uygun olmayan karakter içeriyor.")
    if any(_contains_pii(value) for value in values):
        raise AIOutputValidationError("PII içeren AI yanıtı yayınlanamaz.")
    if any(re.search(r"neden oldu|sebep oldu|caused", value, re.IGNORECASE) for value in values):
        raise AIOutputValidationError("Deneysel kanıt olmadan nedensellik iddiası yayınlanamaz.")
    # The response is Turkish, so a model may write a verified decimal with a
    # comma ("122,5") while the calculation trace stores the same value with a
    # dot ("122.5"). Compare numeric values rather than their presentation;
    # this remains evidence-bound and avoids rejecting an otherwise valid answer.
    allowed_numbers = {_canonical_number(value) for value in evidence.numbers}
    used_numbers = {_canonical_number(value) for value in re.findall(r"\d+(?:[.,]\d+)?", " ".join(values))}
    if not used_numbers.issubset(allowed_numbers):
        raise AIOutputValidationError("AI yanıtı kanıt dışı sayı içeremez.")
    return AIExplanationContent(summary=summary.strip(), evidence=evidence_text, limitations=tuple(item.strip() for item in limitations), next_check=next_check.strip(), action_reason=action_reason)


def _contains_pii(value: str) -> bool:
    return bool(re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", value))


def _contains_unexpected_script(value: str) -> bool:
    """Keep Turkish answers readable when a provider mixes unrelated scripts."""
    return bool(re.search(r"[^\u0000-\u024F\u2000-\u206F\u20A0-\u20CF]", value))


def _canonical_number(value: str) -> str:
    normalized = value.strip().replace(",", ".")
    if "." not in normalized:
        return f"{normalized.lstrip('0') or '0'}.0"
    whole, fractional = normalized.split(".", 1)
    return f"{whole.lstrip('0') or '0'}.{fractional.rstrip('0') or '0'}"


def validate_insight(text: str, evidence: dict) -> str:
    if evidence.get("pii") or re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", text):
        raise ValueError("PII içeren insight yayınlanamaz.")
    if re.search(r"neden oldu|sebep oldu|caused", text, re.IGNORECASE):
        raise ValueError("Deneysel kanıt olmadan nedensellik iddiası yayınlanamaz.")
    allowed = set(re.findall(r"\d+(?:[.,]\d+)?", " ".join(evidence.get("numbers", []))))
    used = set(re.findall(r"\d+(?:[.,]\d+)?", text))
    if not used.issubset(allowed):
        raise ValueError("Evidence dışında sayısal bulgu eklenemez.")
    return text
