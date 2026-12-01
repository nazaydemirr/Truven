import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.errors import ErrorCode, recovery_action
from app.main import app


client = TestClient(app)


def test_error_contract_is_safe_and_includes_recovery_action_and_correlation_id():
    response = client.post(
        "/api/imports",
        headers={"X-Correlation-ID": "req_import_001"},
        files={"file": ("unsafe.xlsm", b"payload", "application/octet-stream")},
    )

    assert response.status_code == 400
    assert response.headers["X-Correlation-ID"] == "req_import_001"
    assert response.json() == {
        "error": {
            "code": "MACRO_FILE_UNSUPPORTED",
            "message": "Makro içeren Excel dosyaları MVP kapsamında desteklenmez.",
            "action": "Makrosuz .xlsx veya UTF-8 CSV dosyası yükleyin.",
        }
    }


def test_safe_error_contract_uses_recovery_copy_for_csv_parse_errors():
    response = client.post(
        "/api/imports",
        files={"file": ("empty.csv", b"", "text/csv")},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "CSV_PARSE_ERROR"
    assert response.json()["error"]["action"] == "Başlık içeren, UTF-8 kodlu CSV dosyasını yeniden yükleyin."


def test_every_backend_error_code_has_matching_frontend_recovery_copy():
    messages_path = Path(__file__).parents[2] / "frontend" / "src" / "features" / "jobs" / "jobFailureMessages.json"
    messages = json.loads(messages_path.read_text(encoding="utf-8"))

    assert set(messages) == {code.value for code in ErrorCode}
    assert all(messages[code.value]["title"].strip() for code in ErrorCode)
    assert all(messages[code.value]["action"] == recovery_action(code) for code in ErrorCode)
