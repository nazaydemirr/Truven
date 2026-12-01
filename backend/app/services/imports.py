import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.config import Settings
from app.core.errors import ErrorCode, TruvenError


@dataclass(frozen=True)
class ImportRecord:
    id: str
    workspace_id: str
    filename: str
    sha256: str
    byte_size: int
    storage_ref: str
    created_at: str


def validate_upload(filename: str, content: bytes, settings: Settings = None) -> None:
    suffix = Path(filename).suffix.lower()
    if suffix == ".xlsm":
        raise TruvenError(ErrorCode.MACRO_FILE_UNSUPPORTED, "Makro içeren Excel dosyaları desteklenmez.")
    if suffix not in {".csv", ".xlsx", ".json", ".pdf", ".png", ".jpg", ".jpeg"}:
        raise TruvenError(ErrorCode.UNSUPPORTED_FILE, "Dosya biçimi desteklenmiyor.")
    max_file_bytes = settings.max_file_bytes if settings else 50 * 1024 * 1024
    if len(content) > max_file_bytes:
        raise TruvenError(ErrorCode.FILE_TOO_LARGE, "Dosya 50 MB varsayılan sınırını aşıyor.")


def create_import_record(filename: str, content: bytes, workspace_id: str, settings: Settings = None) -> ImportRecord:
    validate_upload(filename, content, settings)
    identifier = str(uuid4())
    return ImportRecord(
        id=identifier,
        workspace_id=workspace_id,
        filename=Path(filename).name,
        sha256=hashlib.sha256(content).hexdigest(),
        byte_size=len(content),
        storage_ref="raw/{0}/{1}/{2}".format(workspace_id, identifier, Path(filename).name),
        created_at=datetime.now(timezone.utc).isoformat(),
    )
