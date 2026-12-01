from app.services.qualitative_review import review_texts


def test_review_texts_counts_repeated_terms_and_masks_contact_details():
    result = review_texts([
        "Teslimat gecikti, bilgi için ada@example.com adresine yazın.",
        "Teslimat gecikti; destek ekibi yardımcı oldu.",
        "Ürün hızlı geldi, 0555 111 22 33 numarasını arayın.",
    ])

    assert result["analyzed_text_count"] == 3
    assert result["usable_text_count"] == 3
    assert result["masked_record_count"] == 2
    assert {"term": "teslimat gecikmesi", "count": 2, "share": 66.67} in result["themes"]


def test_review_texts_does_not_promote_repeated_names_or_months_to_a_theme():
    result = review_texts([
        "Ağustos ayında Arda ürünü seçti.",
        "Ağustos ayında Arda ürünü yeniden seçti.",
        "Ağustos kaydı tamamlandı.",
    ])

    assert result["usable_text_count"] == 3
    assert result["themes"] == []
