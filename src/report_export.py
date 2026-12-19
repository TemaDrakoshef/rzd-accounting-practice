import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    LongTable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)

from .reports import ReportData


def register_fonts():
    if "RzdRegular" in pdfmetrics.getRegisteredFontNames():
        return
    windows = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    candidates = [
        (windows / "arial.ttf", windows / "arialbd.ttf"),
        (
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ),
    ]
    for regular, bold in candidates:
        if regular.is_file() and bold.is_file():
            pdfmetrics.registerFont(TTFont("RzdRegular", str(regular)))
            pdfmetrics.registerFont(TTFont("RzdBold", str(bold)))
            return
    raise ValueError("Не найден шрифт с поддержкой кириллицы для отчета.")


def paragraph(value, style):
    return Paragraph(escape(str(value)).replace("\n", "<br/>"), style)


def page_number(canvas, document):
    canvas.setFont("RzdRegular", 9)
    canvas.setFillColor(colors.HexColor("#637080"))
    canvas.drawRightString(
        document.pagesize[0] - 14 * mm,
        9 * mm,
        f"Страница {document.page}",
    )


def write_report_pdf(report: ReportData, path: Path) -> None:
    register_fonts()
    title = ParagraphStyle(
        "Title",
        fontName="RzdBold",
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#202832"),
        spaceAfter=8,
    )
    meta = ParagraphStyle(
        "Metadata",
        fontName="RzdRegular",
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#465565"),
    )
    normal = ParagraphStyle(
        "Cell",
        fontName="RzdRegular",
        fontSize=9,
        leading=11,
        alignment=TA_LEFT,
    )
    number = ParagraphStyle("Number", parent=normal, alignment=TA_RIGHT)
    total = ParagraphStyle("Total", parent=normal, fontName="RzdBold")
    total_number = ParagraphStyle(
        "TotalNumber", parent=total, alignment=TA_RIGHT
    )
    header = ParagraphStyle(
        "Header",
        parent=normal,
        fontName="RzdBold",
        textColor=colors.white,
    )
    header_number = ParagraphStyle(
        "HeaderNumber",
        parent=header,
        alignment=TA_RIGHT,
    )

    destination = Path(path)
    with NamedTemporaryFile(
        dir=destination.parent, suffix=".pdf", delete=False
    ) as temporary:
        temporary_path = Path(temporary.name)
    try:
        document = SimpleDocTemplate(
            str(temporary_path),
            pagesize=landscape(A4),
            leftMargin=14 * mm,
            rightMargin=14 * mm,
            topMargin=14 * mm,
            bottomMargin=16 * mm,
            title=report.title,
            author="РЖД Учет",
        )
        story = [
            paragraph("РЖД Учет", meta),
            paragraph(report.title, title),
            paragraph(f"Период: {report.filters.period}", meta),
            paragraph(
                f"Подразделение: {report.filters.department_name}", meta
            ),
            Spacer(1, 8),
            paragraph(report.summary, meta),
            Spacer(1, 12),
        ]
        if report.rows:
            table_rows = [
                [
                    paragraph(
                        column.title,
                        header_number if column.numeric else header,
                    )
                    for column in report.columns
                ]
            ]
            for row in report.rows:
                is_total = "Итого" in row[:2]
                text_style = total if is_total else normal
                number_style = total_number if is_total else number
                table_rows.append(
                    [
                        paragraph(
                            value,
                            number_style if column.numeric else text_style,
                        )
                        for column, value in zip(report.columns, row)
                    ]
                )
            usable_width = document.width - 12
            total_width = sum(column.width for column in report.columns)
            table = LongTable(
                table_rows,
                repeatRows=1,
                hAlign="LEFT",
                colWidths=[
                    usable_width * column.width / total_width
                    for column in report.columns
                ],
            )
            table.setStyle(
                TableStyle(
                    [
                        (
                            "BACKGROUND",
                            (0, 0),
                            (-1, 0),
                            colors.HexColor("#465565"),
                        ),
                        (
                            "ROWBACKGROUNDS",
                            (0, 1),
                            (-1, -1),
                            [colors.white, colors.HexColor("#f4f5f7")],
                        ),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        (
                            "LINEBELOW",
                            (0, 0),
                            (-1, -1),
                            0.3,
                            colors.HexColor("#dce1e6"),
                        ),
                    ]
                )
            )
            story.append(table)
        else:
            story.append(paragraph("За выбранный период записей нет.", meta))
        document.build(
            story, onFirstPage=page_number, onLaterPages=page_number
        )
        os.replace(temporary_path, destination)
    finally:
        temporary_path.unlink(missing_ok=True)
