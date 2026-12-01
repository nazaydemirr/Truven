"""Build a project-scoped ZIP without silently mixing or omitting exports."""
from hashlib import sha256
from io import BytesIO
import json
import re
from zipfile import ZIP_DEFLATED, ZipFile


def build_project_export_package(records, storage) -> bytes:
    """Bundle completed non-ZIP artifacts with a small, auditable manifest.

    The caller must already list records through the selected project's scope.
    Existing ZIP packages are deliberately excluded, avoiding recursive bundles.
    """
    selected = [record for record in records if record.state == "COMPLETED" and record.export_type != "ZIP"]
    if not selected:
        raise ValueError("Bu proje için pakete eklenecek indirilebilir çıktı bulunmuyor.")

    manifest = {"format": "truven-project-export-package.v1", "files": []}
    output = BytesIO()
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for record in selected:
            if not record.storage_ref:
                raise ValueError(f"{record.name} için indirilebilir dosya bulunamadı.")
            content = storage.get(record.storage_ref)
            filename = _package_filename(record)
            archive.writestr(filename, content)
            manifest["files"].append({
                "name": record.name,
                "file": filename,
                "type": record.export_type,
                "created_at": record.created_at,
                "size_bytes": len(content),
                "sha256": sha256(content).hexdigest(),
            })
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    return output.getvalue()


def _package_filename(record) -> str:
    base = re.sub(r"[^0-9A-Za-zçğıöşüÇĞİÖŞÜ _.-]+", "-", record.name).strip(" .-") or "çıktı"
    return f"çıktılar/{record.id}-{base}.{record.export_type.lower()}"
