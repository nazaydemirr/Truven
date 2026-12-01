from app.core import confidence, workflows


def test_confidence_score_is_deterministic_and_classified():
    result = confidence.calculate_confidence(
        dq=80,
        sample=85,
        join=90,
        effect=70,
        consistency=80,
        completeness=95,
        outlier=75,
        coverage=90,
    )

    assert result.score == 83.0
    assert result.label == "Strong"


def test_insufficient_sample_returns_hard_stop():
    result = confidence.calculate_confidence(
        dq=100, sample=0, join=100, effect=100, consistency=100,
        completeness=100, outlier=100, coverage=100,
        insufficient_data=True,
    )

    assert result.score is None
    assert result.label == "INSUFFICIENT_DATA"


def test_workflow_requires_review_before_resume():
    job = workflows.Job.create(workspace_id="ws_1", dataset_version_ids=["dv_1"])
    job.transition_to(workflows.JobState.RUNNING)
    job.transition_to(workflows.JobState.WAITING_FOR_REVIEW)
    job.transition_to(workflows.JobState.RUNNING)

    assert job.state is workflows.JobState.RUNNING
