import json

import pytest

from app.services.job_inputs import JobInputError, job_input_ref, load_job_input, save_job_input
from app.services.storage import InMemoryObjectStorage


def test_job_input_round_trip_preserves_versioned_scoped_payload():
    storage = InMemoryObjectStorage()

    saved = save_job_input(
        storage,
        workspace_id="workspace-1",
        project_id="project-1",
        job_id="job-1",
        job_type="ai-explanation",
        payload={"insight_id": "insight-1"},
    )
    loaded = load_job_input(
        storage,
        workspace_id="workspace-1",
        project_id="project-1",
        job_id="job-1",
        expected_job_type="ai-explanation",
    )

    assert loaded == saved
    assert loaded.version == 1


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"version": 2}, "version is unsupported"),
        ({"project_id": "project-2"}, "scope does not match"),
        ({"job_type": "ask-ai"}, "type does not match"),
        ({"payload": ["insight-1"]}, "payload must be an object"),
    ],
)
def test_job_input_rejects_unsupported_or_mismatched_envelopes(change, message):
    storage = InMemoryObjectStorage()
    envelope = {
        "version": 1,
        "job_id": "job-1",
        "job_type": "ai-explanation",
        "workspace_id": "workspace-1",
        "project_id": "project-1",
        "payload": {"insight_id": "insight-1"},
    }
    envelope.update(change)
    storage.put(job_input_ref("workspace-1", "job-1"), json.dumps(envelope).encode("utf-8"))

    with pytest.raises(JobInputError, match=message):
        load_job_input(
            storage,
            workspace_id="workspace-1",
            project_id="project-1",
            job_id="job-1",
            expected_job_type="ai-explanation",
        )


def test_job_input_rejects_unexpected_fields():
    storage = InMemoryObjectStorage()
    save_job_input(
        storage,
        workspace_id="workspace-1",
        project_id="project-1",
        job_id="job-1",
        job_type="ai-explanation",
        payload={"insight_id": "insight-1"},
    )
    decoded = json.loads(storage.get(job_input_ref("workspace-1", "job-1")))
    decoded["question"] = "unbounded input"
    storage.put(job_input_ref("workspace-1", "job-1"), json.dumps(decoded).encode("utf-8"))

    with pytest.raises(JobInputError, match="fields are invalid"):
        load_job_input(
            storage,
            workspace_id="workspace-1",
            project_id="project-1",
            job_id="job-1",
            expected_job_type="ai-explanation",
        )
