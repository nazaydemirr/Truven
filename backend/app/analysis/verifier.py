from app.analysis.evidence import build_evidence


def verify(measures: dict, max_evidence_bytes: int = 4096) -> dict:
    """Fail-closed verification; confidence is backend-reproducible from deterministic measures."""
    if measures["sample_size"] < 10:
        return {"status": "INSUFFICIENT_DATA", "reason": "Örneklem doğrulama için yeterli değil."}
    confidence = round(
        0.2 + 0.3 * measures["data_quality"] + 0.3 * measures["coverage"] + 0.2 * measures["effect"], 2
    )
    evidence = build_evidence(
        measures,
        {"sample_size": measures["sample_size"]},
        ["Teknik ilişki nedensellik kanıtı değildir."],
        "backend-retained",
        [],
        max_evidence_bytes,
    )
    if evidence is None:
        return {"status": "EVIDENCE_UNAVAILABLE", "reason": "Zorunlu kanıt bütçeye sığmıyor."}
    return {
        "status": "VERIFIED",
        "confidence": confidence,
        "class": "HIGH" if confidence >= 0.85 else "MEDIUM" if confidence >= 0.65 else "LOW",
        "evidence": {**evidence, "trace": "backend-retained"},
    }
