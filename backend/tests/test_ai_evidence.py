import pytest

from app.ai.evidence import AIEvidenceError, build_ai_evidence
from app.models.analysis import ProjectInsight


def verified_insight(*, pii: bool = False) -> ProjectInsight:
    return ProjectInsight(
        id="ins_1",
        workspace_id="ws_1",
        project_id="prj_august",
        dataset_id="ds_sales",
        result={
            "status": "VERIFIED",
            "title": "Sales için doğrulanmış özet",
            "summary": "10 kayıt üzerinde ortalama 55 hesaplandı.",
            "confidence": {"score": 90, "label": "Çok yüksek"},
            "evidence": {
                "summary": {"metric": "Sales", "average": 55, "sample": 10, "customer_email": "customer@example.com"},
                "limitations": ["Fiyat verisi dahil edilmedi."],
                "trace": {"dataset_version": "dsv_1", "filters": [], "tool": "mean.v1"},
                "pii": pii,
            },
        },
        created_at="2026-08-19T00:00:00Z",
    )


def test_evidence_package_keeps_only_allowlisted_verified_fields():
    package = build_ai_evidence(verified_insight())

    assert package.project_id == "prj_august"
    assert package.numbers == ("10", "55", "90")
    assert package.prompt_payload == {
        "title": "Sales için doğrulanmış özet",
        "summary": "10 kayıt üzerinde ortalama 55 hesaplandı.",
        "scope": {"sample": 10, "filters": []},
        "confidence": {"score": 90, "label": "Çok yüksek"},
        "limitations": ["Fiyat verisi dahil edilmedi."],
    }


def test_evidence_package_rejects_pii_before_provider_can_receive_it():
    with pytest.raises(AIEvidenceError, match="PII"):
        build_ai_evidence(verified_insight(pii=True))
