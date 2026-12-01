import pytest

from app.integrations.google_drive import GoogleDriveAdapter


def test_drive_adapter_accepts_only_user_selected_file_and_minimum_scope():
    adapter = GoogleDriveAdapter()

    selection = adapter.accept_picker_callback("ws_1", {"file_id": "drive-file-1", "name": "sales.csv"})

    assert selection.file_id == "drive-file-1"
    assert adapter.scopes == ("https://www.googleapis.com/auth/drive.file",)
    assert adapter.audit_events[-1]["action"] == "drive.file_selected"


def test_drive_adapter_rejects_unselected_folder_sync_and_missing_file_id():
    adapter = GoogleDriveAdapter()

    with pytest.raises(ValueError):
        adapter.accept_picker_callback("ws_1", {"folder_id": "all-files"})
    with pytest.raises(ValueError):
        adapter.download_selected("ws_1", "unknown")
