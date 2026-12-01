from dataclasses import replace
from uuid import uuid4

from fastapi.testclient import TestClient

import app.main as main_module
from app.ai.contracts import LLMCompletionResponse
from app.config import LLMSettings


class FakeNvidiaProvider:
    requests: list = []

    def __init__(self, _settings):
        pass

    def complete(self, request):
        self.requests.append(request)
        return LLMCompletionResponse(
            '{"summary":"10 kayıt üzerinde ortalama 55 ile ilişkili görünüyor.","limitations":["Fiyat verisi yok."],"next_check":"Fiyat verisini ekleyerek sonucu yeniden kontrol edin."}'
        )


def test_project_scoped_agentic_flow_uses_safe_evidence_without_real_nvidia_key(monkeypatch):
    FakeNvidiaProvider.requests = []
    monkeypatch.setattr(main_module, "NvidiaLLMProvider", FakeNvidiaProvider)
    monkeypatch.setattr(
        main_module,
        "SETTINGS",
        replace(main_module.SETTINGS, llm=LLMSettings("nvidia", "test-only-key", "https://example.invalid/v1", "fake-model", 45, 900)),
    )
    client = TestClient(main_module.app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Turkcell"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ağustos analizi"}).json()
    dataset_id = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("sales.csv", b"sales\n55\n", "text/csv")}).json()["dataset"]["id"]
    insight = main_module.project_insight_repository().publish(
        workspace_id, project["id"], dataset_id,
        {"status": "VERIFIED", "title": "Sales için doğrulanmış özet", "summary": "10 kayıt üzerinde ortalama 55 hesaplandı.", "confidence": {"score": 90, "label": "Çok yüksek"}, "evidence": {"summary": {"metric": "Sales", "average": 55, "sample": 10, "customer_email": "must-not-leak@example.com"}, "limitations": ["Fiyat verisi dahil edilmedi."], "trace": {"dataset_version": "dsv_1", "filters": [], "tool": "mean.v1"}}},
    )

    explanation = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights/{insight.id}/ai-explanations")
    answer = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/ask-ai", json={"question": "Bu bulgunun sınırı nedir?", "insight_ids": [insight.id]})

    assert explanation.status_code == 200
    assert explanation.json()["state"] == "completed"
    assert answer.status_code == 200
    assert answer.json()["state"] == "completed"
    assert len(FakeNvidiaProvider.requests) == 2
    provider_text = " ".join(message.content for request in FakeNvidiaProvider.requests for message in request.messages)
    assert "must-not-leak@example.com" not in provider_text
    assert "10 kayıt üzerinde ortalama 55 hesaplandı." in provider_text
