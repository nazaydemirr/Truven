from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
from uuid import uuid4


class JobState(str, Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    WAITING_FOR_REVIEW = "WAITING_FOR_REVIEW"
    PAUSED = "PAUSED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"


ALLOWED_TRANSITIONS = {
    JobState.QUEUED: {JobState.RUNNING, JobState.FAILED, JobState.CANCELLED},
    JobState.RUNNING: {JobState.WAITING_FOR_REVIEW, JobState.PAUSED, JobState.FAILED, JobState.CANCELLED, JobState.COMPLETED},
    JobState.WAITING_FOR_REVIEW: {JobState.RUNNING, JobState.CANCELLED},
    JobState.PAUSED: {JobState.RUNNING, JobState.CANCELLED},
    JobState.FAILED: {JobState.QUEUED, JobState.CANCELLED},
    JobState.CANCELLED: set(),
    JobState.COMPLETED: set(),
}


@dataclass
class Job:
    job_id: str
    workspace_id: str
    dataset_version_ids: list[str]
    state: JobState = JobState.QUEUED
    current_step: str = "import"
    checkpoint_ref: Optional[str] = None
    retry_count: int = 0
    cancel_requested: bool = False
    events: list[dict] = field(default_factory=list)

    @classmethod
    def create(cls, workspace_id: str, dataset_version_ids: list[str]) -> "Job":
        return cls(job_id=f"job_{uuid4().hex[:12]}", workspace_id=workspace_id, dataset_version_ids=dataset_version_ids)

    def transition_to(self, next_state: JobState) -> None:
        if next_state not in ALLOWED_TRANSITIONS[self.state]:
            raise ValueError(f"Invalid workflow transition: {self.state} -> {next_state}")
        self.events.append({"from": self.state.value, "to": next_state.value})
        self.state = next_state


def review_required(confidence: float) -> bool:
    return confidence < 0.85
