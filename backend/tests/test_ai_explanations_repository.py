from app.models.ai_explanations import AIExplanationRepository, NewAIExplanation


def test_ai_explanation_repository_never_returns_another_projects_record():
    repository = AIExplanationRepository()
    created = repository.create(
        NewAIExplanation(
            workspace_id="ws_1",
            project_id="prj_august",
            insight_id="ins_1",
            provider="nvidia",
            model="meta/llama-3.1-8b-instruct",
            prompt_version="INSIGHT_EXPLANATION_V1",
            evidence_hash="evidence-hash",
            state="completed",
            content={"summary": "Kanıtlı açıklama."},
            question="Bu bulgunun sınırı nedir?",
        )
    )

    assert repository.get_for_project("ws_1", "prj_august", created.id) == created
    assert repository.get_for_project("ws_1", "prj_july", created.id) is None
    assert created.question == "Bu bulgunun sınırı nedir?"
