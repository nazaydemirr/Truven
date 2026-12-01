"""Plain-language, structural guidance when a dataset cannot support forecasting."""
from app.services.analysis_planning import _semantic_fields


def forecast_guidance(profile: dict) -> dict:
    """Use only the safe schema profile; never inspect or expose source values."""
    fields = _semantic_fields(profile)
    missing = []
    if not fields["dates"]:
        missing.append("DATE")
    if not fields["metrics"]:
        missing.append("METRIC")
    if not missing:
        return {"missing": [], "next_steps": ["Geçmiş dönem sayısı ve veri kalitesi şimdi kontrol edilebilir."]}
    if missing == ["DATE", "METRIC"]:
        message = "Bu veri tahmin için henüz uygun değil: düzenli bir tarih alanı ve sayısal ölçüm bulunamadı."
    elif missing == ["DATE"]:
        message = "Bu veri tahmin için henüz uygun değil: sayısal ölçüm var, ancak zaman içindeki değişimi takip edecek düzenli bir tarih alanı bulunamadı."
    else:
        message = "Bu veri tahmin için henüz uygun değil: tarih alanı var, ancak tahmin edilecek sayısal bir ölçüm bulunamadı."
    next_steps = []
    if "DATE" in missing:
        next_steps.append("Her kayda aynı biçimde tarih veya dönem bilgisi ekleyin (ör. 2026-09-01 ya da 2026-09).")
    if "METRIC" in missing:
        next_steps.append("Tahmin etmek istediğiniz sayısal sonucu ekleyin (ör. satış tutarı, talep adedi veya müşteri sayısı).")
    next_steps.append(_alternative_analysis(fields))
    return {"missing": missing, "next_steps": next_steps, "message": message}


def _alternative_analysis(fields: dict) -> str:
    if fields["metrics"] and fields["categories"]:
        return "Bu veriyle şimdilik kırılımlar arasındaki farkları ve sıra dışı değerleri incelemek daha uygundur."
    if fields["metrics"]:
        return "Bu veriyle şimdilik sayısal dağılımı ve sıra dışı değerleri incelemek daha uygundur."
    if fields["texts"]:
        return "Bu veriyle şimdilik metinlerdeki konu ve tekrar eden ifadeleri incelemek daha uygundur."
    return "Bu veriyle şimdilik veri kalitesini ve alanların anlamını incelemek daha uygundur."
