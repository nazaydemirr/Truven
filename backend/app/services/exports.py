import csv
from html import escape
from io import BytesIO, StringIO
from os.path import exists
from typing import Optional

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


def export_clean_csv(dataset_version: dict) -> bytes:
    if dataset_version.get("version_type") != "CLEAN":
        raise ValueError("Yalnızca clean dataset version export edilebilir.")
    rows = dataset_version.get("rows", [])
    if not rows:
        return b""
    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")


def export_clean_xlsx(
    dataset_version: dict,
    *,
    metadata: Optional[dict] = None,
    transformations: Optional[dict] = None,
    dataset_name: str = "",
) -> bytes:
    """Create a readable, project-scoped clean-data package.

    The package never contains raw records.  Its extra sheets describe only
    observed schema metadata and the recorded transformations for this clean
    version, so a non-technical recipient can audit how the clean table arose.
    """
    if dataset_version.get("version_type") != "CLEAN":
        raise ValueError("Yalnızca clean dataset version export edilebilir.")
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Temiz Veri"
    rows = dataset_version.get("rows", [])
    if rows:
        columns = list(rows[0])
        sheet.append(columns)
        for row in rows:
            sheet.append([row.get(column) for column in columns])
        _style_table(sheet, len(columns), len(rows))
    else:
        sheet.append(["Temiz veri kaydı bulunamadı"])
        _style_table(sheet, 1, 0)
    _append_data_dictionary(workbook, metadata or {}, dataset_name, len(rows))
    _append_transformation_history(workbook, metadata or {}, transformations or {}, dataset_name, len(rows))
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def export_source_clean_csv(columns: list[str], rows: list[dict]) -> bytes:
    """Export an extracted visual/PDF text table without pretending it is raw data."""
    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=columns)
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")


def export_source_clean_xlsx(columns: list[str], rows: list[dict], history: dict) -> bytes:
    """Create a beginner-friendly package for an extracted source output."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Temiz Çıktı"
    sheet.append(columns)
    for row in rows:
        sheet.append([row.get(column, "") for column in columns])
    _style_table(sheet, len(columns), len(rows))

    lineage = workbook.create_sheet("Nasıl oluşturuldu")
    lineage.sheet_view.showGridLines = False
    lineage.append(["Bu dosya hakkında"])
    lineage.merge_cells("A1:B1")
    lineage["A1"].font = Font(size=15, bold=True, color="173236")
    lineage["A1"].fill = PatternFill("solid", fgColor=_PALE_TEAL)
    lineage.append(["Kaynak dosya", history.get("source_name", "Belirtilmedi")])
    lineage.append(["Kaynak türü", "Görsel" if history.get("source_type") == "IMAGE" else "Belge"])
    lineage.append(["Çıktı türü", history.get("output_kind_label", "Okunan metin")])
    lineage.append(["Okunan kayıt", history.get("clean_row_count", len(rows))])
    changes = history.get("changes", [])
    lineage.append(["Düzenleme", "Gereksiz boşluklar düzenlendi" if changes else "Kayıtlı otomatik düzenleme yok"])
    _style_info_row(lineage, 2)
    for row in lineage.iter_rows(min_row=2, max_row=lineage.max_row):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = _THIN_BORDER
    lineage.column_dimensions["A"].width = 24
    lineage.column_dimensions["B"].width = 72
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


_TEAL = "0F7D76"
_PALE_TEAL = "EAF5F3"
_BORDER = "C9DAD7"
_THIN_BORDER = Border(bottom=Side(style="thin", color=_BORDER))


def _style_table(sheet, column_count: int, row_count: int) -> None:
    sheet.freeze_panes = "A2"
    sheet.sheet_view.showGridLines = False
    for cell in sheet[1]:
        cell.fill = PatternFill("solid", fgColor=_TEAL)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.alignment = Alignment(vertical="center")
    sheet.row_dimensions[1].height = 24
    for column_index in range(1, column_count + 1):
        values = [sheet.cell(row=row_index, column=column_index).value for row_index in range(1, min(row_count + 2, 101))]
        width = max([12] + [min(42, len(str(value or "")) + 2) for value in values])
        sheet.column_dimensions[get_column_letter(column_index)].width = width
    sheet.auto_filter.ref = sheet.dimensions


def _append_data_dictionary(workbook, metadata: dict, dataset_name: str, row_count: int) -> None:
    sheet = workbook.create_sheet("Veri Sözlüğü")
    sheet.sheet_view.showGridLines = False
    sheet.append(["Veri sözlüğü"])
    sheet.merge_cells("A1:E1")
    sheet["A1"].font = Font(size=15, bold=True, color="173236")
    sheet["A1"].fill = PatternFill("solid", fgColor=_PALE_TEAL)
    sheet.append(["Kaynak", dataset_name or "Seçili temiz veri sürümü", "Kayıt", row_count, ""])
    sheet.append([])
    sheet.append(["Sütun", "Gözlenen tür", "Eksik değer", "Kişisel veri riski", "Bu ne demek?"])
    profile = metadata.get("profile", {}) if isinstance(metadata, dict) else {}
    pii_columns = set(profile.get("pii_columns", []) or [])
    for column in profile.get("columns", []) or []:
        name = str(column.get("name", "Belirtilmedi"))
        semantic_type = str(column.get("semantic_type", "Belirtilmedi"))
        sheet.append([name, _human_type(semantic_type), column.get("missing", "Belirtilmedi"), "Evet — ham içerik pakette yer almaz" if name in pii_columns else "Hayır", _dictionary_note(semantic_type)])
    if sheet.max_row == 4:
        sheet.append(["Profil bilgisi", "—", "—", "—", "Bu sürüm için veri sözlüğü bilgisi kaydedilmemiş."])
    _style_info_row(sheet, 2)
    _style_section(sheet, header_row=4, widths=(26, 20, 16, 30, 58))


def _append_transformation_history(workbook, metadata: dict, transformations: dict, dataset_name: str, row_count: int) -> None:
    sheet = workbook.create_sheet("Temizleme Geçmişi")
    sheet.sheet_view.showGridLines = False
    sheet.append(["Temizleme geçmişi"])
    sheet.merge_cells("A1:D1")
    sheet["A1"].font = Font(size=15, bold=True, color="173236")
    sheet["A1"].fill = PatternFill("solid", fgColor=_PALE_TEAL)
    cleaning = metadata.get("cleaning", {}) if isinstance(metadata, dict) else {}
    raw_count = cleaning.get("raw_row_count", "Belirtilmedi")
    sheet.append(["Kaynak", dataset_name or "Seçili temiz veri sürümü", "Temiz kayıt", row_count])
    sheet.append(["Başlangıç kayıt", raw_count, "Durum", _history_status(cleaning.get("state", "COMPLETED"))])
    sheet.append([])
    sheet.append(["Yapılan işlem", "Etkilenen kayıt", "Neden", "Kullanıcıya açıklama"])
    changes = transformations.get("changes", []) or cleaning.get("changes", []) or []
    for change in changes:
        reason_code = str(change.get("reason_code", "BELİRTİLMEDİ"))
        count = change.get("count", change.get("affected_count", 0))
        sheet.append([_change_label(change), count, reason_code, _change_explanation(reason_code)])
    if not changes:
        sheet.append(["Kayıtlı otomatik değişiklik yok", 0, "—", "Bu clean sürüm için kaydedilmiş satır değişikliği bulunmuyor."])
    _style_info_row(sheet, 2)
    _style_info_row(sheet, 3)
    _style_section(sheet, header_row=5, widths=(32, 20, 24, 66))


def _style_section(sheet, *, header_row: int, widths: tuple[int, ...]) -> None:
    for cell in sheet[header_row]:
        cell.fill = PatternFill("solid", fgColor=_TEAL)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    sheet.row_dimensions[header_row].height = 28
    for row in sheet.iter_rows(min_row=header_row + 1, max_row=sheet.max_row):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = _THIN_BORDER
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    sheet.freeze_panes = "A6" if header_row == 5 else "A5"
    sheet.auto_filter.ref = f"A{header_row}:{get_column_letter(len(widths))}{sheet.max_row}"


def _style_info_row(sheet, row_index: int) -> None:
    for cell in sheet[row_index]:
        cell.alignment = Alignment(vertical="center")
    for column_index in range(1, sheet.max_column + 1, 2):
        sheet.cell(row=row_index, column=column_index).font = Font(bold=True, color="566A6D")


def _history_status(value: object) -> str:
    return {"COMPLETED": "Tamamlandı", "PENDING": "Bekliyor", "SKIPPED": "Atlandı"}.get(str(value), str(value))


def _human_type(semantic_type: str) -> str:
    return {"metric": "Sayı / ölçüm", "date": "Tarih", "category": "Kategori", "identifier": "Kimlik", "text": "Metin"}.get(semantic_type, semantic_type)


def _dictionary_note(semantic_type: str) -> str:
    return {"metric": "Hesaplama veya karşılaştırmada kullanılabilecek sayısal alan.", "date": "Zaman içindeki değişimi incelemeye yardımcı tarih alanı.", "category": "Kayıtları gruplamak ve karşılaştırmak için kullanılan alan.", "identifier": "Kayıtları ayırt etmek için kullanılır; toplam/ortalama hesabında ölçüm değildir.", "text": "Açıklama içeren metin alanı."}.get(semantic_type, "Alan türü bu sürümde kesin olarak sınıflandırılamadı.")


def _change_label(change: dict) -> str:
    return {"duplicate_removed": "Tekrarlayan kayıtlar çıkarıldı", "metric_normalized": "Sayı biçimi standartlaştırıldı", "date_normalized": "Tarih biçimi standartlaştırıldı", "whitespace_normalized": "Gereksiz boşluklar düzenlendi"}.get(str(change.get("type", "")), str(change.get("operation_id", "Kaydedilmiş dönüşüm")))


def _change_explanation(reason_code: str) -> str:
    return {"DUPLICATE_RECORD": "Aynı bilgiyi tekrar eden kayıtlar temiz tablodan çıkarıldı; ham kaynak değişmedi.", "METRIC_NORMALIZED": "Sayılar aynı biçimde okunabilsin diye biçim standardı uygulandı.", "DATE_NORMALIZED": "Tarihler karşılaştırılabilir tek bir biçime getirildi.", "WHITESPACE_NORMALIZED": "Başta veya sonda bulunan gereksiz boşluklar kaldırıldı."}.get(reason_code, "Bu değişiklik, kayıtlı temizleme planına göre oluşturuldu.")


def render_evidence_pdf(evidence: dict) -> bytes:
    required = ("source", "scope", "confidence", "limitations")
    if any(not evidence.get(name) for name in required):
        raise ValueError("Kanıt raporu kaynak, kapsam, güven ve sınırlılık içermelidir.")
    output = BytesIO()
    report = canvas.Canvas(output)
    report.setTitle("Truven Evidence Report")
    report.drawString(72, 760, "Truven - Evidence Report")
    for index, name in enumerate(required):
        report.drawString(72, 720 - index * 28, "{0}: {1}".format(name.title(), evidence[name]))
    report.showPage()
    report.save()
    return output.getvalue()


def render_manager_report_pdf(draft: dict) -> bytes:
    """Render only the previously verified management-report draft into a readable PDF."""
    required = ("title", "executive_summary", "sections", "limitations", "evidence")
    if any(not draft.get(key) for key in required):
        raise ValueError("Yönetici raporu için doğrulanmış taslak eksik.")
    output = BytesIO()
    document = SimpleDocTemplate(output, pagesize=A4, rightMargin=20 * mm, leftMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm)
    styles = getSampleStyleSheet()
    regular_font, bold_font = _unicode_fonts()
    title = ParagraphStyle("TruvenTitle", parent=styles["Title"], fontName=bold_font, fontSize=20, leading=25, textColor=colors.HexColor("#173236"), spaceAfter=8 * mm)
    heading = ParagraphStyle("TruvenHeading", parent=styles["Heading2"], fontName=bold_font, fontSize=13, leading=18, textColor=colors.HexColor("#0F7D76"), spaceBefore=4 * mm, spaceAfter=2 * mm)
    body = ParagraphStyle("TruvenBody", parent=styles["BodyText"], fontName=regular_font, fontSize=10.5, leading=16, textColor=colors.HexColor("#253B3E"))
    note = ParagraphStyle("TruvenNote", parent=body, fontSize=9, leading=13, textColor=colors.HexColor("#566A6D"))
    story = [Paragraph(_safe(draft["title"]), title), Paragraph("<b>Kısa özet</b>", heading), Paragraph(_safe(draft["executive_summary"]), body), Spacer(1, 4 * mm)]
    for section in draft["sections"]:
        story.extend([Paragraph(_safe(section["heading"]), heading), Paragraph(_safe(section["body"]), body)])
    story.extend([Paragraph("Sınırlar", heading), Paragraph(_safe(" ".join(draft["limitations"])), note), Spacer(1, 5 * mm)])
    confidence = (draft.get("evidence") or {}).get("confidence") or {}
    confidence_text = "{0} · {1}".format(confidence.get("label", "Belirtilmedi"), confidence.get("score", "—"))
    metadata = [["Kaynak", "Doğrulanmış proje içgörüsü"], ["Güven", confidence_text], ["Kapsam", "Yalnız bu projenin seçili analizi"]]
    table = Table([[Paragraph(_safe(left), note), Paragraph(_safe(right), note)] for left, right in metadata], colWidths=[42 * mm, 118 * mm])
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EDF6F5")), ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#B8D4D0")), ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#D8E6E4")), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    story.append(table)
    document.build(story)
    return output.getvalue()


def _safe(value: object) -> str:
    return escape(str(value)).replace("\n", "<br/>")


def _unicode_fonts() -> tuple[str, str]:
    """Embed a font with Turkish glyphs; Docker provides DejaVu, macOS uses Arial."""
    candidates = (
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    )
    for regular_path, bold_path in candidates:
        if exists(regular_path) and exists(bold_path):
            if "TruvenUnicode" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("TruvenUnicode", regular_path))
                pdfmetrics.registerFont(TTFont("TruvenUnicodeBold", bold_path))
            return "TruvenUnicode", "TruvenUnicodeBold"
    return "Helvetica", "Helvetica-Bold"
