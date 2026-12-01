"""Local OCR adapter for project-scoped image sources."""
from io import BytesIO

from PIL import Image, ImageEnhance, ImageOps
import pytesseract

from app.core.errors import ErrorCode, TruvenError


def extract_image_text(content: bytes) -> dict:
    try:
        image = Image.open(BytesIO(content)).convert("RGB")
        source_width, source_height = image.width, image.height
        # Small screenshots and photographed tables otherwise lose their
        # column gaps before OCR sees them.  This is a reversible read-only
        # preparation of the in-memory image, never a modification of source.
        image = ImageOps.autocontrast(image)
        image = image.resize((image.width * 2, image.height * 2))
        image = ImageEnhance.Sharpness(image).enhance(1.5)
        data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
    except Exception as exc:
        raise TruvenError(ErrorCode.CSV_PARSE_ERROR, "Görsel metni güvenle okunamadı.") from exc
    pairs = [(index, str(text).strip(), float(confidence)) for index, (text, confidence) in enumerate(zip(data["text"], data["conf"])) if str(text).strip() and float(confidence) >= 0]
    grouped = {}
    for index, text, _confidence in pairs:
        key = (data.get("block_num", [0] * len(data["text"]))[index], data.get("par_num", [0] * len(data["text"]))[index], data.get("line_num", [index] * len(data["text"]))[index])
        left = int(data.get("left", [index * 12] * len(data["text"]))[index])
        width = int(data.get("width", [max(8, len(text) * 7)] * len(data["text"]))[index])
        grouped.setdefault(key, []).append((left, width, text))
    lines = [_line_with_columns(words) for _, words in sorted(grouped.items())]
    return {"text": "\n".join(lines), "lines": lines, "confidence": round(sum(confidence for _, _, confidence in pairs) / len(pairs), 2) if pairs else 0.0, "width": source_width, "height": source_height}


def _line_with_columns(words: list[tuple[int, int, str]]) -> str:
    """Keep normal prose readable while preserving visibly separated table cells.

    Tesseract exposes word coordinates.  A gap substantially wider than the
    words in a line is encoded as a tab, which the conservative table
    reconstruction step can later verify across several rows.
    """
    ordered = sorted(words)
    if len(ordered) < 2:
        return ordered[0][2] if ordered else ""
    average_width = sum(width for _, width, _ in ordered) / len(ordered)
    # OCR coordinates include each word's width.  The old threshold was too
    # high for compact spreadsheet screenshots and collapsed columns into
    # prose.  A conservative lower threshold preserves genuine wide gaps
    # while normal sentence spacing remains a single cell.
    gap_threshold = max(12, min(36, average_width * 0.65))
    cells = [ordered[0][2]]
    previous_left, previous_width, _ = ordered[0]
    for left, width, text in ordered[1:]:
        separator = "\t" if left - (previous_left + previous_width) > gap_threshold else " "
        cells.append(separator + text)
        previous_left, previous_width = left, width
    return "".join(cells)
