"""Read the persisted profile and reviewable quality issues for a dataset version."""


class QualityQueryService:
    def __init__(self, repository):
        self._repository = repository

    def get(self, dataset_version_id: str) -> dict:
        return self._repository.profile_and_issues_for_version(dataset_version_id)
