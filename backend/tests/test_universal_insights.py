from app.services.universal_insights import build_universal_insights


def test_universal_insights_uses_schema_not_industry_specific_product_rules():
    rows = [
        {"kaynak_dosyası": "ocak.csv", "tarih": "2026-01-01", "bolge": "Kuzey", "gelir": "100", "not": "Hizmet guzeldi."},
        {"kaynak_dosyası": "ocak.csv", "tarih": "2026-01-02", "bolge": "Kuzey", "gelir": "130", "not": "Hizmet basariliydi."},
        {"kaynak_dosyası": "subat.csv", "tarih": "2026-01-03", "bolge": "Guney", "gelir": "70", "not": "Gecikme sorunu var."},
        {"kaynak_dosyası": "subat.csv", "tarih": "2026-01-04", "bolge": "Guney", "gelir": "80", "not": "Hata tekrarlandi."},
        {"kaynak_dosyası": "subat.csv", "tarih": "2026-01-05", "bolge": "Kuzey", "gelir": "180", "not": "Memnun kaldim."},
        {"kaynak_dosyası": "subat.csv", "tarih": "2026-01-06", "bolge": "Kuzey", "gelir": "190", "not": "Hizmet guzeldi."},
    ]

    insights = build_universal_insights(rows)
    titles = [item["title"] for item in insights]

    assert any("gelir değeri bolge gruplarında farklılaşıyor" in title for title in titles)
    feedback = next(item for item in insights if item["evidence"]["summary"]["kind"] == "text_feedback")
    assert "öncelikli ele alınmalı" in feedback["title"]
    assert "sorumlu kişiyi" in feedback["action"]
    assert all("kahve" not in item["summary"].lower() for item in insights)
    assert all(item["evidence"]["trace"]["source_names"] for item in insights)


def test_universal_insights_turns_an_unusual_numeric_value_into_a_checkable_action():
    rows = [{"kaynak_dosyası": "operasyon.csv", "teslim_suresi": str(value)} for value in (8, 9, 10, 9, 11, 8, 10, 9, 47)]

    insight = next(item for item in build_universal_insights(rows) if item["evidence"]["summary"]["kind"] == "outlier")

    assert insight["evidence"]["summary"]["outlier_count"] == 1
    assert "kaynak belgesiyle kontrol edin" in insight["action"]
    assert "Sonucu nasıl" not in insight["action"]
    assert "sonraki veri güncellemesinde" in insight["success_measure"]


def test_feedback_insight_uses_the_negative_context_not_a_nearby_product_name():
    rows = [
        {"kaynak_dosyası": "yorum-1.png", "yorum": "Cold brew guzeldi ama kapagi biraz daha siki olabilirdi."},
        {"kaynak_dosyası": "yorum-2.png", "yorum": "Kapagi siki olabilirdi; kahve lezzetliydi."},
        {"kaynak_dosyası": "yorum-3.png", "yorum": "Kapagi biraz daha siki olabilirdi, tekrar kontrol edilmeli."},
    ]

    insight = next(item for item in build_universal_insights(rows) if item["evidence"]["summary"]["kind"] == "text_feedback")

    assert insight["evidence"]["summary"]["topics"] == ["kapak"]
    assert "kapak kapanışını kontrol edin" in insight["action"]
    assert "cold" not in " ".join((insight["title"], insight["action"], insight["success_measure"])).lower()


def test_feedback_does_not_turn_an_unknown_nearby_word_into_a_problem_label():
    rows = [
        {"kaynak_dosyası": "yorum-1.csv", "yorum": "Arda ürünü kötü buldu."},
        {"kaynak_dosyası": "yorum-2.csv", "yorum": "Arda ürünü kötü buldu."},
        {"kaynak_dosyası": "yorum-3.csv", "yorum": "Ağustos kaydı tamamlandı."},
    ]

    assert not any(item["evidence"]["summary"]["kind"] == "text_feedback" for item in build_universal_insights(rows))


def test_time_change_explains_the_group_that_changed_instead_of_asking_the_user_to_filter():
    rows = [
        {"kaynak_dosyası": "satis.csv", "date": "2026-01-01", "channel": "Magaza", "revenue": "200"},
        {"kaynak_dosyası": "satis.csv", "date": "2026-01-02", "channel": "Online", "revenue": "190"},
        {"kaynak_dosyası": "satis.csv", "date": "2026-01-03", "channel": "Online", "revenue": "180"},
        {"kaynak_dosyası": "satis.csv", "date": "2026-01-04", "channel": "Magaza", "revenue": "195"},
        {"kaynak_dosyası": "satis.csv", "date": "2026-01-05", "channel": "Online", "revenue": "110"},
        {"kaynak_dosyası": "satis.csv", "date": "2026-01-06", "channel": "Online", "revenue": "100"},
        {"kaynak_dosyası": "satis.csv", "date": "2026-01-07", "channel": "Magaza", "revenue": "185"},
        {"kaynak_dosyası": "satis.csv", "date": "2026-01-08", "channel": "Magaza", "revenue": "120"},
    ]

    insight = next(item for item in build_universal_insights(rows) if item["evidence"]["summary"]["kind"] == "time_change")

    assert "channel “Online” grubunda daha belirgin" in insight["action"]
    assert "filtreleyin" not in insight["action"]
    assert insight["evidence"]["summary"]["observed_context"]["value"] == "Online"
