"""Build a beginner-friendly management report from one verified insight only."""
import json
import re
from typing import Optional

from app.ai.contracts import ChatMessage, LLMCompletionRequest, LLMProvider, LLMProviderError


_SENSITIVE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+|(?:\+?\d[\d ()-]{8,}\d)")
_NUMBER = re.compile(r"\d")


def build_manager_report_draft(project_name: str, insight: dict, provider: Optional[LLMProvider] = None) -> dict:
    """Use approved insight language as the report's only evidence source."""
    if insight.get("status") != "VERIFIED":
        raise ValueError("Yalnız doğrulanmış içgörüden yönetici özeti hazırlanabilir.")
    plain = _report_plain_language(insight)
    evidence = insight.get("evidence") or {}
    limitations = [item for item in evidence.get("limitations", []) if isinstance(item, str) and item.strip()]
    summary = _fallback_summary(plain)
    state, error_code = "FALLBACK", "LLM_NOT_CONFIGURED"
    if provider is not None:
        try:
            summary = _validated_summary(json.loads(provider.complete(LLMCompletionRequest(messages=_prompt(project_name, plain), response_schema={"type": "object"})).content))
            state, error_code = "COMPLETED", None
        except (LLMProviderError, ValueError, TypeError, json.JSONDecodeError):
            error_code = "LLM_OUTPUT_REJECTED"
    return {
        "state": state,
        "error_code": error_code,
        "title": "{0} için yönetici özeti".format(project_name),
        "executive_summary": summary,
        "sections": [
            {"heading": "Ne gördük?", "body": plain["what_we_saw"]},
            {"heading": "Neden önemli?", "body": plain["why_it_matters"]},
            {"heading": "Önerilen ilk adım", "body": plain["next_step"]},
        ],
        "limitations": limitations or ["Bu özet yalnız seçili projenin doğrulanmış içgörüsüne dayanır."],
        "evidence": {"analysis_job_id": evidence.get("trace", {}).get("analysis_job_id"), "dataset_version": evidence.get("trace", {}).get("dataset_version"), "confidence": insight.get("confidence", {})},
    }


def build_combined_manager_report_draft(project_name: str, insights: list[dict]) -> dict:
    """Combine existing verified plain-language evidence without inventing a synthesis."""
    if not 1 <= len(insights) <= 5:
        raise ValueError("Yönetici raporu için bir ile beş arasında doğrulanmış içgörü seçin.")
    drafts = [build_manager_report_draft(project_name, insight) for insight in insights]
    limitations = list(dict.fromkeys(item for draft in drafts for item in draft["limitations"]))
    return {
        "state": "FALLBACK",
        "title": f"{project_name} için birleşik yönetici özeti",
        "executive_summary": " ".join(draft["executive_summary"] for draft in drafts),
        # Each section must identify its source insight. Reusing the project-level
        # draft title made multi-insight reports look like duplicated sections.
        "sections": [
            {"heading": insight["title"], "body": _report_section_body(insight)}
            for insight, draft in zip(insights, drafts)
        ],
        "limitations": limitations,
        "evidence": {
            "insight_count": len(insights),
            "analysis_job_ids": [draft["evidence"]["analysis_job_id"] for draft in drafts],
        },
    }


def _prompt(project_name: str, plain: dict) -> tuple[ChatMessage, ChatMessage]:
    safe_context = {"project": project_name, "what_we_saw": plain["what_we_saw"], "why_it_matters": plain["why_it_matters"], "next_step": plain["next_step"]}
    return (
        ChatMessage("system", "Write one plain Turkish executive-summary sentence for a beginner. Use only the supplied wording. Do not add numbers, names, causes, personal data, or facts. Return JSON only: {executive_summary:string}. 20-280 chars."),
        ChatMessage("user", json.dumps({"safe_context": safe_context}, ensure_ascii=False)),
    )


def _validated_summary(payload: dict) -> str:
    summary = payload.get("executive_summary")
    if not isinstance(summary, str) or not 20 <= len(summary.strip()) <= 280 or _SENSITIVE.search(summary) or _NUMBER.search(summary):
        raise ValueError("Geçersiz yönetici özeti")
    return summary.strip()


def _fallback_summary(plain: dict) -> str:
    return "{0} Neden önemli? {1} İlk adım: {2}".format(plain["what_we_saw"], plain["why_it_matters"], plain["next_step"])


def _report_plain_language(insight: dict) -> dict:
    """Use saved explanatory copy when present; otherwise create only bounded report framing from the verified finding."""
    existing = insight.get("plain_language") or {}
    summary = insight.get("summary")
    title = insight.get("title")
    if not isinstance(summary, str) or not summary.strip() or not isinstance(title, str) or not title.strip():
        raise ValueError("İçgörü rapor için yeterli açıklamayı içermiyor.")
    return {
        "what_we_saw": existing.get("what_we_saw") if isinstance(existing.get("what_we_saw"), str) and existing["what_we_saw"].strip() else summary.strip(),
        "why_it_matters": existing.get("why_it_matters") if isinstance(existing.get("why_it_matters"), str) and existing["why_it_matters"].strip() else f"{title.strip()} bulgusu, kaydedilmiş veri kapsamında öncelikli incelenmesi gereken alanı gösterir.",
        "next_step": existing.get("next_step") if isinstance(existing.get("next_step"), str) and existing["next_step"].strip() else "Kanıt kapsamını ve kayıtlı sınırlılıkları inceleyerek bulguyu ilgili kırılımda doğrulayın.",
    }


def _report_section_body(insight: dict) -> str:
    plain = _report_plain_language(insight)
    return "Ne gördük? {0}\n\nNeden önemli? {1}\n\nİlk adım: {2}".format(
        plain["what_we_saw"], plain["why_it_matters"], plain["next_step"]
    )
