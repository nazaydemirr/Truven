"""Local PDF extraction with a safe OCR fallback for scanned pages."""
from io import BytesIO
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from pypdf import PdfReader

from app.core.errors import ErrorCode, TruvenError
from app.parsers.image_parser import extract_image_text


def extract_pdf_text(content: bytes) -> list[dict[str, str]]:
    try:
        reader = PdfReader(BytesIO(content))
        if reader.is_encrypted:
            raise TruvenError(ErrorCode.PASSWORD_PROTECTED, "Parola korumalı PDF dosyaları desteklenmez.")
        extracted = [{"page": str(index), "text": (page.extract_text() or "").strip()} for index, page in enumerate(reader.pages, start=1)]
        empty_pages = [int(row["page"]) for row in extracted if not row["text"]]
        if not empty_pages:
            return extracted
        ocr_text = _ocr_empty_pages(content, empty_pages)
        return [{**row, "text": ocr_text.get(int(row["page"]), row["text"])} for row in extracted]
    except TruvenError:
        raise
    except Exception as exc:
        raise TruvenError(ErrorCode.CSV_PARSE_ERROR, "PDF dosyası güvenle okunamadı.") from exc


def _ocr_empty_pages(content: bytes, page_numbers: list[int]) -> dict[int, str]:
    """Rasterize only textless PDF pages and OCR them in-memory thereafter.

    `pdftoppm` is a local Poppler utility installed with the API image.  A
    missing renderer or a failed OCR does not make a readable PDF fail: the
    relevant page stays empty and later appears as unavailable for analysis.
    """
    results: dict[int, str] = {}
    with TemporaryDirectory(prefix="truven-pdf-") as directory:
        directory_path = Path(directory)
        source = directory_path / "source.pdf"
        source.write_bytes(content)
        for page_number in page_numbers:
            prefix = directory_path / f"page-{page_number}"
            try:
                subprocess.run(
                    ["pdftoppm", "-f", str(page_number), "-l", str(page_number), "-r", "180", "-png", str(source), str(prefix)],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=20,
                )
                image = next(directory_path.glob(f"page-{page_number}-*.png"), None)
                if image is not None:
                    results[page_number] = extract_image_text(image.read_bytes())["text"].strip()
            except (OSError, subprocess.SubprocessError, TruvenError):
                continue
    return results
