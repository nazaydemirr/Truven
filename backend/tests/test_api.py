from fastapi.testclient import TestClient

from app.main import PERSISTENT_IMPORT_WORKFLOW, PERSISTENT_JOB_QUEUE, app


client = TestClient(app)


def test_csv_import_creates_profile_and_queued_processing_job():
    response = client.post(
        "/api/imports",
        files={"file": ("sales.csv", b"product_id,sales\na,120\na,120\nb,80\n", "text/csv")},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["dataset"]["profile"]["row_count"] == 3
    # Kalıcı akış worker için kuyruğa alınır; bellek içi geliştirme akışı
    # aynı istekte kalite inceleme adımına kadar ilerler.
    expected_state = "QUEUED" if PERSISTENT_IMPORT_WORKFLOW is not None else "WAITING_FOR_REVIEW"
    assert payload["job"]["state"] == expected_state
    assert len(payload["import"]["sha256"]) == 64
    assert payload["import"]["byte_size"] == len(b"product_id,sales\na,120\na,120\nb,80\n")


def test_project_jobs_expose_import_workflow_state():
    company = client.post("/api/workspaces/00000000-0000-0000-0000-000000000001/companies", json={"name": "JobCo"}).json()
    project = client.post(
        f"/api/workspaces/00000000-0000-0000-0000-000000000001/companies/{company['id']}/projects",
        json={"name": "Async redesign"},
    ).json()
    imported = client.post(
        f"/api/imports?workspace_id=00000000-0000-0000-0000-000000000001&project_id={project['id']}",
        files={"file": ("sales.csv", b"product_id,sales\na,120\nb,80\n", "text/csv")},
    ).json()

    response = client.get(f"/api/workspaces/00000000-0000-0000-0000-000000000001/projects/{project['id']}/jobs")

    assert response.status_code == 200
    payload = response.json()
    job = payload["items"][0]
    assert job["id"] == imported["job"]["job_id"]
    assert job["state"] == imported["job"]["state"]
    assert job["current_step"]
    assert imported["dataset_version_id"] in job["dataset_version_ids"]
    assert isinstance(job["has_checkpoint"], bool)
    assert "checkpoint_ref" not in job
    assert payload["queue"]["queued_count"] == (1 if job["state"] == "QUEUED" else 0)
    assert payload["queue"]["running_count"] == (1 if job["state"] == "RUNNING" else 0)
    assert payload["queue"]["oldest_queued_at"] == (job["created_at"] if job["state"] == "QUEUED" else None)

    if PERSISTENT_IMPORT_WORKFLOW is None:
        return

    retry_imported = client.post(
        f"/api/imports?workspace_id=00000000-0000-0000-0000-000000000001&project_id={project['id']}",
        files={"file": ("retry-sales.csv", b"product_id,sales\nretry,5\n", "text/csv")},
    ).json()
    retry_job_id = retry_imported["job"]["job_id"]
    queue = PERSISTENT_JOB_QUEUE
    assert queue is not None
    consumed_job_ids = [queue.dequeue() for _ in range(queue.size)]
    assert imported["job"]["job_id"] in consumed_job_ids
    assert retry_job_id in consumed_job_ids
    assert queue.size == 0
    queue.enqueue(imported["job"]["job_id"])

    workflows = PERSISTENT_IMPORT_WORKFLOW._workflows
    workflows.transition(retry_job_id, "RUNNING")
    workflows.fail(retry_job_id, "WORKFLOW_TIMEOUT")

    for index in range(12):
        client.post(
            f"/api/imports?workspace_id=00000000-0000-0000-0000-000000000001&project_id={project['id']}",
            files={"file": (f"sales-{index}.csv", f"product_id,sales\nitem-{index},{index}\n".encode(), "text/csv")},
        )

    bounded = client.get(f"/api/workspaces/00000000-0000-0000-0000-000000000001/projects/{project['id']}/jobs").json()
    bounded_job_ids = {item["id"] for item in bounded["items"]}
    assert imported["job"]["job_id"] not in bounded_job_ids
    assert retry_job_id not in bounded_job_ids
    blocked_deletion = client.delete(
        f"/api/workspaces/00000000-0000-0000-0000-000000000001/projects/{project['id']}"
    )
    assert blocked_deletion.status_code == 409

    foreign_project = client.post(
        f"/api/workspaces/00000000-0000-0000-0000-000000000001/companies/{company['id']}/projects",
        json={"name": "Foreign async project"},
    ).json()
    foreign_cancel = client.post(
        f"/api/workspaces/00000000-0000-0000-0000-000000000001/projects/{foreign_project['id']}/jobs/{imported['job']['job_id']}/cancel"
    )
    assert foreign_cancel.status_code == 404
    foreign_retry = client.post(
        f"/api/workspaces/00000000-0000-0000-0000-000000000001/projects/{foreign_project['id']}/jobs/{retry_job_id}/retry"
    )
    assert foreign_retry.status_code == 404

    cancelled = client.post(
        f"/api/workspaces/00000000-0000-0000-0000-000000000001/projects/{project['id']}/jobs/{imported['job']['job_id']}/cancel"
    )
    assert cancelled.status_code == 202
    assert cancelled.json()["state"] == "CANCELLED"

    retried = client.post(
        f"/api/workspaces/00000000-0000-0000-0000-000000000001/projects/{project['id']}/jobs/{retry_job_id}/retry"
    )
    assert retried.status_code == 202
    assert retried.json()["state"] == "QUEUED"
    assert retried.json()["retry_count"] == 1
    queued_after_retry = [queue.dequeue() for _ in range(queue.size)]
    assert len(queued_after_retry) == 13
    assert imported["job"]["job_id"] not in queued_after_retry
    assert queued_after_retry[-1] == retry_job_id


def test_review_waiting_job_blocks_persistent_deletion_without_inflating_queue_summary():
    if PERSISTENT_IMPORT_WORKFLOW is None:
        return
    workspace_id = "00000000-0000-0000-0000-000000000001"
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Review guard company"}).json()
    project = client.post(
        f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects",
        json={"name": "Review guard project"},
    ).json()
    imported = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("review.csv", b"product_id,sales\na,10\n", "text/csv")},
    ).json()
    job_id = imported["job"]["job_id"]
    assert PERSISTENT_JOB_QUEUE is not None
    PERSISTENT_JOB_QUEUE.discard(job_id)

    workflows = PERSISTENT_IMPORT_WORKFLOW._workflows
    workflows.transition(job_id, "RUNNING")
    workflows.transition(job_id, "WAITING_FOR_REVIEW")

    jobs = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs")
    blocked = client.delete(f"/api/workspaces/{workspace_id}/projects/{project['id']}")
    assert jobs.status_code == 200
    assert jobs.json()["queue"] == {"queued_count": 0, "running_count": 0, "oldest_queued_at": None}
    assert blocked.status_code == 409

    cancelled = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/cancel")
    deleted_project = client.delete(f"/api/workspaces/{workspace_id}/projects/{project['id']}")
    deleted_company = client.delete(f"/api/workspaces/{workspace_id}/companies/{company['id']}")
    assert cancelled.status_code == 202
    assert cancelled.json()["state"] == "CANCELLED"
    assert deleted_project.status_code == 200
    assert deleted_company.status_code == 200


def test_import_exposes_a_distinct_dataset_version_reference_for_persistent_quality_queries():
    response = client.post(
        "/api/imports",
        files={"file": ("sales.csv", b"customer_id,sales\nc1,10\n", "text/csv")},
    )

    assert response.status_code == 200
    assert response.json()["dataset_version_id"]
    if PERSISTENT_IMPORT_WORKFLOW is not None:
        assert response.json()["dataset_version_id"] != response.json()["dataset"]["id"]
    else:
        assert response.json()["dataset_version_id"] == response.json()["dataset"]["id"]


def test_macro_files_are_rejected_without_processing():
    response = client.post("/api/imports", files={"file": ("unsafe.xlsm", b"not-a-workbook", "application/octet-stream")})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "MACRO_FILE_UNSUPPORTED"


def test_insight_exposes_evidence_trace_for_sufficient_dataset():
    content = "sales\n" + "\n".join(str(value) for value in range(10, 30))
    imported = client.post("/api/imports", files={"file": ("sales.csv", content.encode(), "text/csv")}).json()

    response = client.get(f"/api/datasets/{imported['dataset']['id']}/insight")

    assert response.status_code == 200
    assert response.json()["evidence"]["trace"]["dataset_version"] == imported["dataset"]["id"]


def test_connection_api_returns_deterministic_coverage_and_non_causal_explanation():
    left = client.post(
        "/api/imports", files={"file": ("left.csv", b"customer_id,sales\nc1,10\nc2,20\n", "text/csv")}
    ).json()
    right = client.post(
        "/api/imports", files={"file": ("right.csv", b"customer_id,segment\nc1,A\nc2,B\n", "text/csv")}
    ).json()

    response = client.post("/api/connections", json={"left_dataset_id": left["dataset"]["id"], "right_dataset_id": right["dataset"]["id"]})

    assert response.status_code == 200
    assert response.json()["coverage"] == 100.0
    assert response.json()["status"] == "AUTO_APPROVED"
    assert "nedensellik" not in response.json()["explanation"].lower()
