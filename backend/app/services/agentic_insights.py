"""Turn verified agent-tool output into a bounded, beginner-friendly insight draft."""
from typing import Optional

from app.services.insight_quality import is_decision_ready_text_theme


def build_agentic_insight_draft(dataset_id: str, job_id: str, runs: list[dict]) -> dict:
    """Use one verified calculation as evidence; never add a new calculation or claim."""
    verified = [run for run in runs if _is_verified(run)]
    if not verified:
        raise ValueError("Doğrulanmış bir analiz sonucu bulunmadığı için içgörü taslağı oluşturulamadı.")
    selected = _select_run(verified)
    result, arguments, verifier = selected["result"], selected["arguments"], selected["arguments"]["verifier"]
    fields = arguments.get("fields", [])
    tool = selected["tool_name"]
    sample = verifier["scope_row_count"]
    filters = arguments.get("filters", {})
    source_scope = arguments.get("source_scope", {})
    copy = _copy_for(tool, fields, result)
    confidence = _confidence(sample, tool)
    return {
        "status": "VERIFIED",
        "title": copy["title"],
        "summary": copy["what_we_saw"],
        "plain_language": copy,
        "confidence": confidence,
        "evidence": {
            "summary": {"kind": "agentic_tool_result", "sample": sample, **copy["numbers"]},
            "limitations": ["Bu bulgu yalnız seçili proje ve veri setindeki {0} kayda dayanır.".format(sample), "Araç sonucu ilişki veya dağılım gösterir; tek başına neden-sonuç kanıtlamaz."],
            "trace": {"dataset_version": dataset_id, "analysis_job_id": job_id, "filters": filters, "tool": tool, "source_scope": source_scope},
            "source_scope": source_scope,
            "pii": False,
        },
    }


def _is_verified(run: dict) -> bool:
    verifier = (run.get("arguments") or {}).get("verifier") or {}
    return verifier.get("state") == "VERIFIED" and verifier.get("pii_checked") is True and verifier.get("causality") == "NOT_INFERRED" and isinstance(run.get("result"), dict)


def _select_run(runs: list[dict]) -> dict:
    priority = {"group_mean.v1": 1, "trend.v1": 2, "qualitative.review.v1": 3, "correlation.v1": 4, "outliers.v1": 5, "quality.review.v1": 6, "forecast.eligibility.v1": 7}
    return min(runs, key=lambda run: priority.get(run["tool_name"], 99))


def _copy_for(tool: str, fields: list[str], result: dict) -> dict:
    measure = fields[-1] if fields else "bu veri"
    if tool == "group_mean.v1":
        groups = result.get("groups", {})
        leader, value = max(groups.items(), key=lambda item: item[1]) if groups else ("—", 0)
        return {
            "title": "Kırılımlar arasında fark var",
            "what_we_saw": "{0} alanında en yüksek ortalama {1} kırılımında {2} olarak hesaplandı.".format(measure, leader, _number(value)),
            "why_it_matters": "Bu fark, hangi kırılımın daha yakından incelenebileceğini gösterir.",
            "next_step": "Öne çıkan kırılımın hangi dönem, ürün veya süreçten etkilendiğini ayrı kontrol edin.",
            "numbers": {"average": round(float(value), 6)},
        }
    if tool == "trend.v1":
        direction = result.get("direction")
        change = float(result.get("change", 0))
        direction_copy = {"UP": "arttı", "DOWN": "azaldı", "FLAT": "değişmedi"}.get(direction, "değişimi belirsiz")
        return {
            "title": "Zaman içindeki değişim",
            "what_we_saw": "{0}, seçili kayıtlarda {1}; hesaplanan fark {2}.".format(measure, direction_copy, _number(abs(change))),
            "why_it_matters": "Bu değişim, takip edilmesi gereken bir hareket olduğunu gösterir; tek başına nedenini açıklamaz.",
            "next_step": "Aynı dönemdeki kırılımları karşılaştırarak değişimin nerede yoğunlaştığını kontrol edin.",
            "numbers": {"change": round(change, 6)},
        }
    if tool == "correlation.v1":
        coefficient = float(result.get("coefficient", 0))
        strength = "güçlü" if abs(coefficient) >= 0.7 else "orta" if abs(coefficient) >= 0.4 else "zayıf"
        return {
            "title": "İki ölçüm birlikte değişiyor",
            "what_we_saw": "{0} ile {1} arasında {2} düzeyde birlikte değişim görüldü (katsayı: {3}).".format(fields[0], fields[1], strength, _number(coefficient)),
            "why_it_matters": "Birlikte değişim, incelenmeye değer bir bağlantı olduğunu gösterir; bir alanın diğerine sebep olduğunu göstermez.",
            "next_step": "Bu ilişkiyi dönem ve kırılım bazında tekrar kontrol edin.",
            "numbers": {"coefficient": round(coefficient, 6)},
        }
    if tool == "outliers.v1":
        count = len(result.get("values", []))
        return {
            "title": "Alışılmadık değerler kontrol edilmeli",
            "what_we_saw": "{0} alanında {1} alışılmadık değer bulundu.".format(measure, count),
            "why_it_matters": "Bu değerler veri giriş hatası da olabilir, önemli bir istisna da olabilir.",
            "next_step": "Bu kayıtları kaynak belgeyle karşılaştırıp hata mı gerçek durum mu olduğunu doğrulayın.",
            "numbers": {"outlier_count": count},
        }
    if tool == "quality.review.v1":
        count = int(result.get("issue_count", 0))
        return {
            "title": "Veri kalitesi kontrolü",
            "what_we_saw": "Bu veri setinde {0} kontrol notu bulundu.".format(count),
            "why_it_matters": "Eksik, tekrar eden veya beklenmeyen bilgiler analiz sonucunu etkileyebilir.",
            "next_step": "Önce kalite sorunlarını inceleyin; ardından analizi tekrar çalıştırın.",
            "numbers": {"issue_count": count},
        }
    if tool == "qualitative.review.v1":
        usable = int(result.get("usable_text_count", 0))
        themes = result.get("themes", [])
        leader = themes[0] if themes else {}
        term = str(leader.get("term") or "belirgin ortak ifade")
        count = int(leader.get("count", 0))
        share = leader.get("share", 0)
        if not is_decision_ready_text_theme(term, count, usable):
            raise ValueError("Tekrarlanan metin ifadesi karar vermek için yeterli ve açık bir kanıt oluşturmuyor.")
        return {
            "title": "{0} ile ilgili yorumlar kontrol edilmeli".format(term[:1].upper() + term[1:]),
            "what_we_saw": "Okunabilen {0} metinde {1} ile ilgili sorun ifadesi {2} kayıtta geçti (yaklaşık %{3}).".format(usable, term, count, str(share).replace(".", ",")),
            "why_it_matters": "Aynı sorun birden fazla kayıtta görüldüğü için ilgili sürecin kontrol edilmesi faydalı olabilir; bu bulgu tek başına neden-sonuç kanıtlamaz.",
            "next_step": "Bu kayıtları kaynak dosyada birlikte inceleyin; önce sorunun hangi ürün veya süreçte tekrar ettiğini doğrulayın, ardından sorumlu kişi ve kontrol tarihi belirleyin.",
            "numbers": {"text_count": usable, "theme_count": count, "theme": term},
        }
    eligible = bool(result.get("eligible"))
    return {
        "title": "Tahmin için ilk uygunluk kontrolü",
        "what_we_saw": "Bu veri için tahmin uygunluğu ilk kontrolde {0}.".format("olumlu görünüyor" if eligible else "henüz yeterli görünmüyor"),
        "why_it_matters": result.get("reason", "Tahmin için zaman kapsamı kontrol edilmelidir."),
        "next_step": "Düzenli zaman aralığı ve yeterli geçmiş dönem olduğundan emin olun.",
        "numbers": {"eligible": 1 if eligible else 0},
    }


def _confidence(sample: int, tool: str) -> dict:
    score = min(92, 55 + min(sample, 30))
    if tool in {"quality.review.v1", "forecast.eligibility.v1"}:
        score = min(score, 75)
    return {"score": score, "label": "Yüksek" if score >= 75 else "Orta", "components": {"sample": sample, "verified_tool": tool}}


def _number(value: float) -> str:
    return ("{0:,.2f}".format(value)).replace(",", "_").replace(".", ",").replace("_", ".").rstrip("0").rstrip(",")
