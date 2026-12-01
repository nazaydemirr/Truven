import pytest

from app.core.errors import ErrorCode, TruvenError
from app.services.pii import prepare_external_payload
from app.services.extraction import ExtractionResult, route_extraction_result


def test_external_payload_masks_detected_email_before_egress():
    payload = prepare_external_payload(
        [{"customer": "Aylin", "email": "aylin@example.com", "sales": 120}],
        ["customer", "email", "sales"],
    )

    assert payload["rows"][0]["email"] == "[PII:EMAIL]"
    assert "aylin@example.com" not in str(payload)


def test_ambiguous_sensitive_column_fails_closed():
    with pytest.raises(TruvenError) as error:
        prepare_external_payload([{"kimlik_bilgisi": "123"}], ["kimlik_bilgisi"])

    assert error.value.code is ErrorCode.PII_DETECTION_UNCERTAIN


def test_low_confidence_extraction_is_routed_to_review():
    result = route_extraction_result(ExtractionResult(rows=[], confidence=0.40))

    assert result == "WAITING_FOR_REVIEW"
