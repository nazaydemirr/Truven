"""Maps a validated import to a durable workflow record and queue message."""


class ImportJobDispatcher:
    def __init__(self, workflows, queue):
        self._workflows = workflows
        self._queue = queue

    def dispatch(self, workspace_id: str, dataset_version_id: str, idempotency_key: str):
        job = self._workflows.create_job(workspace_id, [dataset_version_id], idempotency_key)
        self._queue.enqueue(job.id)
        return job


class PersistentImportWorkflow:
    """Ensures the local workspace exists before emitting a durable import job."""

    def __init__(self, workspaces, workflows, queue, datasets=None, imports=None):
        self._workspaces = workspaces
        self._workflows = workflows
        self._dispatcher = ImportJobDispatcher(workflows, queue)
        self._datasets = datasets
        self._imports = imports

    def dispatch(self, workspace_id: str, dataset_version_id: str, idempotency_key: str):
        self._workspaces.ensure_workspace(workspace_id, "Local workspace")
        return self._dispatcher.dispatch(workspace_id, dataset_version_id, idempotency_key)

    def record_and_dispatch(self, workspace_id: str, name: str, storage_ref: str, row_count: int, idempotency_key: str, import_record=None, project_id=None):
        if self._datasets is None:
            raise RuntimeError("Persistent dataset repository is required for raw dataset recording.")
        self._workspaces.ensure_workspace(workspace_id, "Local workspace")
        dataset = self._datasets.create_dataset(workspace_id, name, project_id=project_id) if project_id else self._datasets.create_dataset(workspace_id, name)
        source_file = self._imports.record(import_record, {"row_count": row_count}) if self._imports and import_record else None
        raw_version = self._datasets.create_raw_version(dataset.id, storage_ref, row_count, source_file_id=source_file.id if source_file else None)
        job = self._dispatcher.dispatch(workspace_id, raw_version.id, idempotency_key)
        return job, dataset
