from app.services.quality_query import QualityQueryService


class QualityRepository:
    def profile_and_issues_for_version(self, dataset_version_id):
        assert dataset_version_id == "version_123"
        return {
            "profile": {"row_count": 2, "columns": ["customer_id", "sales"]},
            "quality_issues": [
                {
                    "row": 2,
                    "column": None,
                    "type": "duplicate",
                    "action": "review",
                    "reason_code": "DUPLICATE_RECORD",
                }
            ],
        }


def test_quality_query_returns_persisted_profile_and_reason_coded_issues():
    result = QualityQueryService(QualityRepository()).get("version_123")

    assert result["profile"]["row_count"] == 2
    assert result["quality_issues"][0]["reason_code"] == "DUPLICATE_RECORD"


def test_quality_endpoint_reads_the_requested_persistent_dataset_version(monkeypatch):
    from fastapi.testclient import TestClient
    import app.main as main

    monkeypatch.setattr(main, "PERSISTENT_IMPORT_REPOSITORY", QualityRepository(), raising=False)
    response = TestClient(main.app).get("/api/dataset-versions/version_123/quality")

    assert response.status_code == 200
    assert response.json()["profile"]["columns"] == ["customer_id", "sales"]
