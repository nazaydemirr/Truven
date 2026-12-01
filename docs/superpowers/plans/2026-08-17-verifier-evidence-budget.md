# Verifier Evidence Budget Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build bounded, publish-safe evidence packages without changing the current deterministic confidence formula.

**Architecture:** `evidence.py` builds required evidence first, then retains optional slices in stable order within a byte budget. `verifier.py` converts a required-evidence overflow into an `EVIDENCE_UNAVAILABLE` hard-stop with no confidence/class.

**Tech Stack:** Python 3.9-compatible typing, pytest.

## Global Constraints

- Required summary, scope, limitations, and trace reference are never truncated.
- Evidence overflow cannot be published as an insight.
- Existing sample-size hard-stop and confidence formula remain deterministic.

---

### Task 1: Bounded evidence builder

**Files:**
- Modify: `backend/app/analysis/evidence.py`
- Modify: `backend/tests/test_verifier.py`

**Interfaces:**
- Produces: `build_evidence(summary, scope, limitations, trace_ref, slices, max_bytes) -> dict | None`.

- [ ] **Step 1: Write the failing tests**

```python
def test_evidence_keeps_required_fields_and_stable_slices_within_budget():
    evidence = build_evidence({"sample_size": 20}, {"rows": 20}, ["No causal claim"], "trace://1", [{"id": "a"}, {"id": "b"}], 150)
    assert evidence["trace_ref"] == "trace://1"
    assert evidence["slices"] == [{"id": "a"}]

def test_evidence_returns_none_when_required_fields_exceed_budget():
    assert build_evidence({"sample_size": 20}, {"rows": 20}, ["x" * 100], "trace://1", [], 20) is None
```

- [ ] **Step 2: Run tests to verify failure**

Run: `PYTHONPATH=backend python3 -m pytest backend/tests/test_verifier.py -q`

Expected: FAIL because `build_evidence` is not defined.

- [ ] **Step 3: Write minimal implementation**

Serialize with canonical compact JSON. Construct required fields first; return `None` if their byte length exceeds `max_bytes`. Append each slice only if the complete candidate remains within the budget.

- [ ] **Step 4: Run tests to verify pass**

Run: `PYTHONPATH=backend python3 -m pytest backend/tests/test_verifier.py -q`

Expected: PASS.

### Task 2: Verifier hard-stop and publication guard

**Files:**
- Modify: `backend/app/analysis/verifier.py`
- Modify: `backend/tests/test_verifier.py`

**Interfaces:**
- Consumes: `build_evidence` from Task 1.
- Produces: `{"status": "EVIDENCE_UNAVAILABLE", "reason": ...}` without `confidence` or `class` on required-evidence overflow.

- [ ] **Step 1: Write the failing test**

```python
def test_verifier_hard_stops_without_confidence_when_required_evidence_exceeds_budget():
    result = verify({"sample_size": 20, "data_quality": .9, "coverage": .9, "effect": .9}, max_evidence_bytes=1)
    assert result["status"] == "EVIDENCE_UNAVAILABLE"
    assert "confidence" not in result and "class" not in result
```

- [ ] **Step 2: Run test to verify failure**

Run: `PYTHONPATH=backend python3 -m pytest backend/tests/test_verifier.py::test_verifier_hard_stops_without_confidence_when_required_evidence_exceeds_budget -q`

Expected: FAIL because `verify` has no budget argument.

- [ ] **Step 3: Write minimal implementation**

Add optional `max_evidence_bytes=4096` to `verify`; call `build_evidence` with measures as summary, `{"sample_size": measures["sample_size"]}` as scope, one limitation, and `"backend-retained"` trace reference. Return the hard-stop object when builder returns `None`.

- [ ] **Step 4: Run full backend regression**

Run: `PYTHONPATH=backend python3 -m pytest backend/tests -q`

Expected: zero failures; environment-gated tests may be skipped.
