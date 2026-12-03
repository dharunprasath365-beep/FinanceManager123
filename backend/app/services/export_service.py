"""PDF + XLSX export. No floats in cells; money/strings/ints only."""

from __future__ import annotations

import io

from openpyxl import Workbook
from openpyxl.styles import Font
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

XLSX_MEDIA = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PDF_MEDIA = "application/pdf"


def to_xlsx(
    *, sheet_name: str, headers: list[str], rows: list[list], title: str | None = None
) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name[:31]
    start = 1
    if title:
        ws.cell(row=1, column=1, value=title).font = Font(bold=True, size=13)
        start = 3
    for col, h in enumerate(headers, start=1):
        cell = ws.cell(row=start, column=col, value=h)
        cell.font = Font(bold=True)
    for r, row in enumerate(rows, start=start + 1):
        for c, value in enumerate(row, start=1):
            ws.cell(row=r, column=c, value=_cell(value))
    # auto-ish column widths
    for col, h in enumerate(headers, start=1):
        width = max(len(str(h)), *(len(str(row[col - 1])) for row in rows)) if rows else len(str(h))
        ws.column_dimensions[ws.cell(row=start, column=col).column_letter].width = min(
            max(width + 2, 10), 48
        )
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def to_pdf(*, title: str, headers: list[str], rows: list[list]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=28, bottomMargin=28
    )
    styles = getSampleStyleSheet()
    table_data = [[str(h) for h in headers]] + [[str(_cell(v)) for v in row] for row in rows]
    table = Table(table_data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d1d5db")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f4f6")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    doc.build([Paragraph(title, styles["Title"]), Spacer(1, 10), table])
    return buf.getvalue()


def _cell(value):
    if value is None:
        return ""
    # never emit floats in financial exports
    if isinstance(value, float):  # pragma: no cover - defensive
        raise TypeError("floats are not permitted in financial exports")
    return value
