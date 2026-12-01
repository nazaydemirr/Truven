from dataclasses import dataclass


@dataclass(frozen=True)
class DriveSelection:
    workspace_id: str
    file_id: str
    name: str


class GoogleDriveAdapter:
    """Provider-neutral Drive boundary: only picker-selected files may cross it."""

    scopes = ("https://www.googleapis.com/auth/drive.file",)

    def __init__(self):
        self._selections: dict[tuple[str, str], DriveSelection] = {}
        self.audit_events: list[dict] = []

    def accept_picker_callback(self, workspace_id: str, payload: dict) -> DriveSelection:
        if set(payload) != {"file_id", "name"} or not payload["file_id"]:
            raise ValueError("Yalnızca picker ile açıkça seçilmiş tek dosya kabul edilir.")
        selection = DriveSelection(workspace_id, payload["file_id"], payload["name"])
        self._selections[(workspace_id, selection.file_id)] = selection
        self.audit_events.append({"action": "drive.file_selected", "workspace_id": workspace_id, "resource_id": selection.file_id})
        return selection

    def download_selected(self, workspace_id: str, file_id: str) -> DriveSelection:
        try:
            return self._selections[(workspace_id, file_id)]
        except KeyError as exc:
            raise ValueError("Drive dosyası kullanıcı tarafından seçilmedi.") from exc
