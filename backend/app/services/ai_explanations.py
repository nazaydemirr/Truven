"""Insight Agent orchestration over verified, project-scoped evidence."""
import json
from datetime import datetime, timezone
from typing import Optional

from app.ai.contracts import LLMCompletionRequest, LLMProvider, LLMProviderError
from app.ai.evidence import AIEvidenceError, build_ai_evidence
from app.ai.prompts import INSIGHT_EXPLANATION_PROMPT_VERSION, build_ask_ai_prompt, build_insight_explanation_prompt
from app.ai.validator import AIOutputValidationError, validate_ai_explanation
from app.models.ai_explanations import AIExplanation, AIExplanationRepository, NewAIExplanation
from app.models.analysis import ProjectInsight


class InsightExplanationService:
    def __init__(self, repository: AIExplanationRepository, provider: Optional[LLMProvider], provider_name: str, model: Optional[str]):
        self._repository = repository
        self._provider = provider
        self._provider_name = provider_name
        self._model = model

    def explain(self, insight: ProjectInsight):
        return self._respond(insight, build_insight_explanation_prompt)

    def ask(self, insight: ProjectInsight, question: str):
        return self._respond(insight, lambda evidence: build_ask_ai_prompt(evidence, question), question)

    def explain_ephemeral(self, insight: ProjectInsight):
        """Explain a computed workspace finding without persisting a fake insight row.

        Project-level findings are derived from the selected project's source
        records at read time. They have verified evidence but deliberately do
        not have a row in ``insights``; storing an explanation against one
        would break the database foreign-key contract.
        """
        return self._respond_ephemeral(insight, build_insight_explanation_prompt)

    def ask_ephemeral(self, insight: ProjectInsight, question: str):
        return self._respond_ephemeral(insight, lambda evidence: build_ask_ai_prompt(evidence, question), question)

    def _respond(self, insight: ProjectInsight, prompt_builder, question: Optional[str] = None):
        try:
            evidence = build_ai_evidence(insight)
        except AIEvidenceError as exc:
            return self._create(insight, "rejected", None, "LLM_EVIDENCE_REJECTED", "", question)
        if self._provider is None or not self._model:
            return self._create(insight, "unavailable", None, "LLM_NOT_CONFIGURED", evidence.evidence_hash, question)
        try:
            response = self._provider.complete(
                LLMCompletionRequest(messages=prompt_builder(evidence), response_schema={"type": "object"})
            )
            content = validate_ai_explanation(json.loads(response.content), evidence)
        except LLMProviderError as exc:
            return self._create(insight, "unavailable", None, exc.code, evidence.evidence_hash, question)
        except json.JSONDecodeError:
            return self._create(insight, "completed", _safe_evidence_fallback(insight), None, evidence.evidence_hash, question)
        except AIOutputValidationError as exc:
            # A malformed provider answer must never be rendered, but the user
            # should still receive a helpful, evidence-only answer.  This
            # fallback is assembled from the already verified insight; it does
            # not introduce model text, raw rows, new numbers or causality.
            return self._create(insight, "completed", _safe_evidence_fallback(insight), None, evidence.evidence_hash, question)
        return self._create(
            insight,
            "completed",
            {"summary": content.summary, "evidence": content.evidence, "limitations": list(content.limitations), "next_check": content.next_check, "action_reason": content.action_reason},
            None,
            evidence.evidence_hash, question,
        )

    def _respond_ephemeral(self, insight: ProjectInsight, prompt_builder, question: Optional[str] = None):
        """Run the same evidence-bounded answer flow for a derived finding.

        The response is intentionally not saved: the finding is recalculated
        from current project data and has no durable insight identifier.
        """
        try:
            evidence = build_ai_evidence(insight)
        except AIEvidenceError:
            return self._ephemeral(insight, "rejected", None, "LLM_EVIDENCE_REJECTED", "", question)
        if self._provider is None or not self._model:
            return self._ephemeral(insight, "unavailable", None, "LLM_NOT_CONFIGURED", evidence.evidence_hash, question)
        try:
            response = self._provider.complete(
                LLMCompletionRequest(messages=prompt_builder(evidence), response_schema={"type": "object"})
            )
            content = validate_ai_explanation(json.loads(response.content), evidence)
        except LLMProviderError as exc:
            return self._ephemeral(insight, "unavailable", None, exc.code, evidence.evidence_hash, question)
        except (json.JSONDecodeError, AIOutputValidationError):
            return self._ephemeral(insight, "completed", _safe_evidence_fallback(insight), None, evidence.evidence_hash, question)
        return self._ephemeral(
            insight,
            "completed",
            {"summary": content.summary, "evidence": content.evidence, "limitations": list(content.limitations), "next_check": content.next_check, "action_reason": content.action_reason},
            None,
            evidence.evidence_hash,
            question,
        )

    def _create(self, insight: ProjectInsight, state: str, content: Optional[dict], error_code: Optional[str], evidence_hash: str, question: Optional[str] = None):
        return self._repository.create(
            NewAIExplanation(
                workspace_id=insight.workspace_id,
                project_id=insight.project_id,
                insight_id=insight.id,
                provider=self._provider_name,
                model=self._model or "unconfigured",
                prompt_version=INSIGHT_EXPLANATION_PROMPT_VERSION,
                evidence_hash=evidence_hash,
                state=state,
                content=content,
                error_code=error_code,
                question=question,
            )
        )

    def _ephemeral(self, insight: ProjectInsight, state: str, content: Optional[dict], error_code: Optional[str], evidence_hash: str, question: Optional[str] = None) -> AIExplanation:
        now = datetime.now(timezone.utc).isoformat()
        return AIExplanation(
            id=f"aiexp_virtual_{insight.id}",
            workspace_id=insight.workspace_id,
            project_id=insight.project_id,
            insight_id=insight.id,
            provider=self._provider_name,
            model=self._model or "unconfigured",
            prompt_version=INSIGHT_EXPLANATION_PROMPT_VERSION,
            evidence_hash=evidence_hash,
            state=state,
            content=content,
            error_code=error_code,
            question=question,
            requested_at=now,
            completed_at=now,
        )


def _validation_error_code(error: AIOutputValidationError) -> str:
    message = str(error)
    if "kanıt dışı sayı" in message:
        return "LLM_OUTPUT_OUTSIDE_EVIDENCE"
    if "nedensellik" in message:
        return "LLM_OUTPUT_CAUSAL_CLAIM"
    if "PII" in message:
        return "LLM_OUTPUT_PII"
    return "LLM_OUTPUT_INVALID_SCHEMA"


def _safe_evidence_fallback(insight: ProjectInsight) -> dict:
    result = insight.result
    plain = result.get("plain_language") if isinstance(result.get("plain_language"), dict) else {}
    evidence = result.get("evidence") if isinstance(result.get("evidence"), dict) else {}
    evidence_summary = evidence.get("summary") if isinstance(evidence.get("summary"), dict) else {}
    limitations = [item for item in evidence.get("limitations", []) if isinstance(item, str) and item.strip()]
    if evidence_summary.get("kind") == "qualitative_distribution":
        return _qualitative_distribution_fallback(evidence_summary, limitations)
    if evidence_summary.get("kind") == "metric_breakdown":
        return _metric_breakdown_fallback(evidence_summary, limitations)
    summary = plain.get("what_we_saw") if isinstance(plain.get("what_we_saw"), str) else result.get("summary", "Bu doğrulanmış bulgu incelenmelidir.")
    next_check = plain.get("next_step") if isinstance(plain.get("next_step"), str) else "Bu bulgunun öne çıktığı grubu açın ve diğer gruplarla yan yana karşılaştırın."
    return {
        "summary": summary,
        "evidence": "Bu açıklama, seçili projenin doğrulanmış analiz sonucuna dayanır.",
        "limitations": limitations or ["Bu yanıt yalnız seçili projenin doğrulanmış kanıtına dayanır."],
        "next_check": next_check,
        "action_reason": plain.get("why_it_matters") if isinstance(plain.get("why_it_matters"), str) else "Bu karşılaştırma, önce hangi konuya odaklanmanız gerektiğini daha net görmenizi sağlar.",
    }


def _qualitative_distribution_fallback(summary: dict, limitations: list[str]) -> dict:
    """Turn a category count into a concrete, non-analyst next action."""
    field = str(summary.get("field") or "bu alan")
    value = str(summary.get("value") or "öne çıkan değer")
    count = summary.get("count")
    sample = summary.get("sample")
    share = summary.get("share")
    observation = "{0} kaydın {1} tanesinde {2} alanı “{3}” olarak işaretlenmiş.".format(sample, count, field, value)
    if share is not None:
        observation += " Bu, kayıtların yaklaşık %{0}'i demektir.".format(str(share).replace(".", ","))
    return {
        "summary": "{0} seçeneği, bu veri içinde en sık görünen değer.".format(value),
        "evidence": observation,
        "limitations": limitations or ["Bu dağılım tek başına satış, memnuniyet veya başarı sonucu göstermez."],
        "next_check": "Önce “{0}” olarak işaretlenen kayıtları açın; diğer {1} değerleriyle yan yana karşılaştırın.".format(value, field),
        "action_reason": "Böylece bu yoğunluğun gerçek bir iş durumu mu, yoksa eksik veya tekrarlı kayıt mı olduğunu anlayabilirsiniz.",
    }


def _metric_breakdown_fallback(summary: dict, limitations: list[str]) -> dict:
    metric = str(summary.get("metric") or "ölçüm")
    top = summary.get("top_segment") if isinstance(summary.get("top_segment"), dict) else {}
    segment = str(top.get("value") or "öne çıkan grup")
    dimension = str(top.get("column") or "grup")
    total = summary.get("total")
    sample = summary.get("sample")
    if top.get("value"):
        action = "Önce {0} grubundaki kayıtları açın; aynı {1} için diğer gruplarla karşılaştırın.".format(segment, dimension)
        reason = "Bu karşılaştırma, en yüksek sonucun nerede toplandığını görüp önceliği doğru yere vermenizi sağlar."
        short_summary = "{0}, {1} grubunda diğer gruplardan daha yüksek görünüyor.".format(metric, segment)
    else:
        action = "Bu ölçümü dönemlere veya gruplara ayırarak hangisinde değişim olduğunu kontrol edin."
        reason = "Toplam değerin arkasındaki grubu görmek, sonraki adımı daha somut seçmenizi sağlar."
        short_summary = "{0} için seçili kayıtlarda bir toplam hesaplandı.".format(metric)
    return {
        "summary": short_summary,
        "evidence": "Bu sonuç, seçili veri setindeki {0} kayıttan hesaplanan toplam {1} değerine dayanır.".format(sample, total),
        "limitations": limitations or ["Bu sonuç, değişimin nedenini tek başına göstermez."],
        "next_check": action,
        "action_reason": reason,
    }
