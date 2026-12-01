"""Non-destructive cleaning-plan proposals derived from safe schema understanding."""
from app.services.data_understanding import DataUnderstandingService


def build_cleaning_plan(dataset, objective="", understanding_service=None):
    understanding = (understanding_service or DataUnderstandingService()).understand(dataset, objective)
    steps = []
    for field in understanding["fields"]:
        if field["pii_risk"]:
            steps.append({"field": field["name"], "action": "protect_pii", "risk": "HIGH", "approval_required": True, "reason": "PII riski taşıyan alan otomatik dönüştürülmez."})
        elif field["semantic_type"] == "date":
            steps.append({"field": field["name"], "action": "normalize_date", "risk": "LOW", "approval_required": False, "reason": "Açık tarih biçimleri ISO standardına alınabilir."})
        elif field["semantic_type"] == "metric":
            steps.append({"field": field["name"], "action": "normalize_metric", "risk": "LOW", "approval_required": False, "reason": "Sayısal biçim hesaplanabilir standartta tutulabilir."})
        elif field["confidence"] < 75:
            steps.append({"field": field["name"], "action": "confirm_semantic_type", "risk": "MEDIUM", "approval_required": True, "reason": "Alan anlamı düşük güvenle önerildi; kullanıcı onayı gerekir."})
    return {"state": "READY_FOR_REVIEW" if any(step["approval_required"] for step in steps) else "READY", "understanding_state": understanding["state"], "steps": steps}
