"""Versioned, scope-checked inputs for resumable background jobs."""
from dataclasses import dataclass
import json
from typing import Any, Optional

from app.services.storage import ObjectStorage


JOB_INPUT_VERSION = 1


class JobInputError(ValueError):
    pass


@dataclass(frozen=True)
class JobInputEnvelope:
    version: int
    job_id: str
    job_type: str
    workspace_id: str
    project_id: str
    payload: dict[str, Any]


def job_input_ref(workspace_id: str, job_id: str, version: int = JOB_INPUT_VERSION) -> str:
    _require_key_part("workspace_id", workspace_id)
    _require_key_part("job_id", job_id)
    return "job-inputs/{0}/{1}/v{2}.json".format(workspace_id, job_id, version)


def save_job_input(
    storage: ObjectStorage,
    *,
    workspace_id: str,
    project_id: str,
    job_id: str,
    job_type: str,
    payload: dict[str, Any],
) -> JobInputEnvelope:
    _require_key_part("project_id", project_id)
    _require_key_part("job_type", job_type)
    if not isinstance(payload, dict):
        raise JobInputError("Job input payload must be an object")
    envelope = JobInputEnvelope(
        version=JOB_INPUT_VERSION,
        job_id=job_id,
        job_type=job_type,
        workspace_id=workspace_id,
        project_id=project_id,
        payload=dict(payload),
    )
    content = json.dumps(envelope.__dict__, sort_keys=True, separators=(",", ":")).encode("utf-8")
    storage.put(job_input_ref(workspace_id, job_id), content)
    return envelope


def load_job_input(
    storage: ObjectStorage,
    *,
    workspace_id: str,
    project_id: str,
    job_id: str,
    expected_job_type: Optional[str] = None,
) -> JobInputEnvelope:
    try:
        decoded = json.loads(storage.get(job_input_ref(workspace_id, job_id)).decode("utf-8"))
    except Exception as exc:
        raise JobInputError("Job input is missing or unreadable") from exc
    if not isinstance(decoded, dict):
        raise JobInputError("Job input envelope must be an object")
    required = {"version", "job_id", "job_type", "workspace_id", "project_id", "payload"}
    if set(decoded) != required:
        raise JobInputError("Job input envelope fields are invalid")
    if type(decoded["version"]) is not int or decoded["version"] != JOB_INPUT_VERSION:
        raise JobInputError("Job input version is unsupported")
    if decoded["workspace_id"] != workspace_id or decoded["project_id"] != project_id or decoded["job_id"] != job_id:
        raise JobInputError("Job input scope does not match the requested job")
    if expected_job_type is not None and decoded["job_type"] != expected_job_type:
        raise JobInputError("Job input type does not match the requested job")
    if not isinstance(decoded["payload"], dict):
        raise JobInputError("Job input payload must be an object")
    for field in ("job_id", "job_type", "workspace_id", "project_id"):
        _require_key_part(field, decoded[field])
    return JobInputEnvelope(
        version=decoded["version"],
        job_id=decoded["job_id"],
        job_type=decoded["job_type"],
        workspace_id=decoded["workspace_id"],
        project_id=decoded["project_id"],
        payload=dict(decoded["payload"]),
    )


def _require_key_part(name: str, value: object) -> None:
    if not isinstance(value, str) or not value or "/" in value or "\\" in value or value in {".", ".."}:
        raise JobInputError("{0} is invalid".format(name))
