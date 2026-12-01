from app.services.import_dispatch import ImportJobDispatcher, PersistentImportWorkflow


def test_import_dispatcher_creates_durable_job_and_enqueues_its_id():
    class Workflows:
        def __init__(self):
            self.created = None

        def create_job(self, workspace_id, dataset_version_ids, idempotency_key):
            self.created = (workspace_id, dataset_version_ids, idempotency_key)
            return type("Job", (), {"id": "job_123", "state": "QUEUED"})()

    class Queue:
        def __init__(self):
            self.job_ids = []

        def enqueue(self, job_id):
            self.job_ids.append(job_id)

    workflows = Workflows()
    queue = Queue()
    dispatcher = ImportJobDispatcher(workflows, queue)

    job = dispatcher.dispatch("ws_123", "dataset_123", "import_123")

    assert workflows.created == ("ws_123", ["dataset_123"], "import_123")
    assert queue.job_ids == ["job_123"]
    assert job.id == "job_123"


def test_persistent_import_workflow_ensures_workspace_before_dispatching():
    class Workspaces:
        def __init__(self):
            self.calls = []

        def ensure_workspace(self, workspace_id, name):
            self.calls.append((workspace_id, name))

    class Workflows:
        def create_job(self, *_):
            return type("Job", (), {"id": "job_456", "state": "QUEUED"})()

    class Queue:
        def __init__(self):
            self.job_ids = []

        def enqueue(self, job_id):
            self.job_ids.append(job_id)

    workspaces = Workspaces()
    queue = Queue()
    workflow = PersistentImportWorkflow(workspaces, Workflows(), queue)

    workflow.dispatch("00000000-0000-0000-0000-000000000001", "ds_456", "imp_456")

    assert workspaces.calls == [("00000000-0000-0000-0000-000000000001", "Local workspace")]
    assert queue.job_ids == ["job_456"]


def test_persistent_import_workflow_records_immutable_raw_version_before_dispatch():
    class Workspaces:
        def ensure_workspace(self, *_):
            return None

    class Datasets:
        def __init__(self):
            self.created = []

        def create_dataset(self, workspace_id, name):
            self.created.append((workspace_id, name))
            return type("Dataset", (), {"id": "dataset_persisted"})()

        def create_raw_version(self, dataset_id, storage_ref, row_count, source_file_id=None):
            self.created.append((dataset_id, storage_ref, row_count))
            return type("Version", (), {"id": "version_raw"})()

    class Workflows:
        def create_job(self, _, dataset_version_ids, __):
            return type("Job", (), {"id": "job_raw", "state": "QUEUED", "dataset_version_ids": dataset_version_ids})()

    class Queue:
        def enqueue(self, _):
            return None

    datasets = Datasets()
    workflow = PersistentImportWorkflow(Workspaces(), Workflows(), Queue(), datasets)

    job, dataset = workflow.record_and_dispatch("ws_1", "Sales", "raw/ws_1/import.csv", 2, "import_1")

    assert datasets.created == [("ws_1", "Sales"), ("dataset_persisted", "raw/ws_1/import.csv", 2)]
    assert dataset.id == "dataset_persisted"
    assert job.dataset_version_ids == ["version_raw"]


def test_persistent_import_workflow_links_raw_version_to_persisted_source_file():
    class Workspaces:
        def ensure_workspace(self, *_):
            return None

    class Metadata:
        def record(self, *_):
            return type("SourceFile", (), {"id": "source_file_1"})()

    class Datasets:
        def create_dataset(self, *_):
            return type("Dataset", (), {"id": "dataset_1"})()

        def create_raw_version(self, _, __, ___, source_file_id=None):
            assert source_file_id == "source_file_1"
            return type("Version", (), {"id": "version_1"})()

    class Workflows:
        def create_job(self, *_):
            return type("Job", (), {"id": "job_1", "state": "QUEUED"})()

    class Queue:
        def enqueue(self, *_):
            return None

    workflow = PersistentImportWorkflow(Workspaces(), Workflows(), Queue(), Datasets(), Metadata())

    import_record = type("ImportRecord", (), {"id": "import_1", "workspace_id": "ws_1", "storage_ref": "raw/ws_1/source.csv", "sha256": "hash", "byte_size": 2})()
    workflow.record_and_dispatch("ws_1", "Sales", "raw/ws_1/source.csv", 2, "import_1", import_record)


def test_persistent_import_workflow_records_dataset_under_selected_project():
    class Workspaces:
        def ensure_workspace(self, *_):
            return None

    class Workflows:
        def create_job(self, workspace_id, dataset_version_ids, idempotency_key):
            return type("Job", (), {"id": "job_project"})()

    class Queue:
        def enqueue(self, _):
            return None

    class Datasets:
        def __init__(self):
            self.project_id = None

        def create_dataset(self, workspace_id, name, project_id=None):
            self.project_id = project_id
            return type("Dataset", (), {"id": "dataset_project"})()

        def create_raw_version(self, *_args, **_kwargs):
            return type("Version", (), {"id": "version_project"})()

    datasets = Datasets()
    workflow = PersistentImportWorkflow(Workspaces(), Workflows(), Queue(), datasets)

    workflow.record_and_dispatch("ws_1", "sales.csv", "raw/ws_1/sales.csv", 2, "import_project", project_id="prj_1")

    assert datasets.project_id == "prj_1"
