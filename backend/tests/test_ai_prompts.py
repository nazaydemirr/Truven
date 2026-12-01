from app.ai.prompts import build_ask_ai_prompt
from app.ai.evidence import build_ai_evidence
from tests.test_ai_evidence import verified_insight


def test_ask_ai_prompt_requires_plain_language_and_hides_technical_trace_details():
    prompt = build_ask_ai_prompt(build_ai_evidence(verified_insight()), "Ne yapmalıyım?")

    assert "sade Türkçe" in prompt[0].content
    assert "hiçbir sayı" in prompt[0].content
    assert "ilk cümlede doğrudan cevap ver" in prompt[0].content
    assert "dsv_1" not in prompt[1].content
    assert "mean.v1" not in prompt[1].content
