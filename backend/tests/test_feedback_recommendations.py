from app.services.feedback_recommendations import build_feedback_recommendations


def test_feedback_recommendations_turn_structured_comments_into_product_actions():
    rows = [
        {"kaynak_dosyası": "yorum-1.png", "yorum": "Cold brew cok iyiydi, kesinlikle oneririm."},
        {"kaynak_dosyası": "yorum-2.png", "yorum": "Ice latte dengeliydi ve sunumu guzeldi."},
        {"kaynak_dosyası": "yorum-3.png", "yorum": "Bubble tea bekledigimden iyi geldi."},
        {"kaynak_dosyası": "yorum-4.png", "yorum": "Fiyat biraz daha uygun olsa iyi olurdu."},
    ]

    items = build_feedback_recommendations(rows)
    cold_drinks = next(item for item in items if item["key"] == "soguk icecekler")

    assert cold_drinks["title"] == "Soğuk içecekler beğeniliyor"
    assert "cold brew, ice latte, bubble tea" in cold_drinks["action"]
    assert cold_drinks["evidence"]["summary"]["positive_count"] == 3
    assert cold_drinks["evidence"]["trace"]["source_names"] == ["yorum-1.png", "yorum-2.png", "yorum-3.png"]
    assert cold_drinks["evidence"]["trace"]["mentioned_products"] == ["cold brew", "ice latte", "bubble tea"]


def test_feedback_recommendations_do_not_treat_comment_author_as_comment_text():
    rows = [
        {"yorum_sahibi": "Ayça", "yorum": "Cold brew harikaydi ve kesinlikle oneririm.", "kaynak_dosyası": "yorum-1.png"},
        {"yorum_sahibi": "Emre", "yorum": "Ice latte cok lezzetliydi.", "kaynak_dosyası": "yorum-2.png"},
        {"yorum_sahibi": "Buse", "yorum": "Bubble tea sunumu guzeldi.", "kaynak_dosyası": "yorum-3.png"},
    ]

    items = build_feedback_recommendations(rows)

    assert any(item["key"] == "soguk icecekler" for item in items)


def test_operational_opportunities_require_repeated_negative_feedback():
    rows = [
        {"yorum": "Teslimat hizliydi ve paketleme cok basariliydi.", "kaynak_dosyası": "yorum-1.png"},
        {"yorum": "Paketleme temizdi, siparis sorunsuz geldi.", "kaynak_dosyası": "yorum-2.png"},
        {"yorum": "Kurye zamaninda geldi, teslimat iyiydi.", "kaynak_dosyası": "yorum-3.png"},
    ]

    items = build_feedback_recommendations(rows)

    assert not any(item["key"] == "teslimat ve paketleme" for item in items)
