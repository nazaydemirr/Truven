from pathlib import Path


def test_release_gate_lists_uat_flow_and_blocking_open_decisions():
    release_gate = Path("docs/RELEASE_GATE.md").read_text(encoding="utf-8")

    assert "Upload → Review → Clean Dataset → Connection → Verified Insight → Export" in release_gate
    assert "Bloklayan Açık Kararlar" in release_gate
    assert "OAuth" in release_gate
