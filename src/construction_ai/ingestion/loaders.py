"""Extract evidence units without changing their technical meaning."""

from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path
import unicodedata

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from pypdf import PdfReader


@dataclass(frozen=True)
class SourceUnit:
    """Unchunked source text and its location in the original document."""

    key: str
    kind: str
    locator: str
    text: str


def normalize_text(text: str) -> str:
    """Normalize line endings and Unicode; retain line breaks and dimensions."""
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return "\n".join(line.rstrip() for line in text.split("\n")).strip()


def load_pdf(path: Path) -> list[SourceUnit]:
    units = []
    with path.open("rb") as file:
        reader = PdfReader(file)
        for number, page in enumerate(reader.pages, 1):
            text = normalize_text(page.extract_text() or "")
            if not text:
                raise ValueError(f"No extractable text on page {number}; OCR is not supported")
            units.append(SourceUnit(f"page-{number}", "pdf_page", f"page {number}", text))
    return units


def load_docx(path: Path) -> list[SourceUnit]:
    """Read main-body paragraphs and tables in their original XML order."""
    units = []
    document = Document(path)
    paragraph_number = table_number = 0
    for element in document.element.body.iterchildren():
        if element.tag.endswith("}p"):
            paragraph_number += 1
            paragraph = Paragraph(element, document)
            text = normalize_text(paragraph.text)
            if text:
                units.append(SourceUnit(
                    f"paragraph-{paragraph_number}", "word_paragraph",
                    f"paragraph {paragraph_number}", text
                ))
        elif element.tag.endswith("}tbl"):
            table_number += 1
            table = Table(element, document)
            # Keep row boundaries so quantities remain associated with their headers.
            text = normalize_text("\n".join(
                " | ".join(normalize_text(cell.text).replace("\n", " / ") for cell in row.cells)
                for row in table.rows
            ))
            if text:
                units.append(SourceUnit(
                    f"table-{table_number}", "word_table", f"table {table_number}", text
                ))
    return units


def cell_text(value: object) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat() if value.time() == time.min else value.isoformat()
    if isinstance(value, (date, time)):
        return value.isoformat()
    return normalize_text(str(value))


def load_xlsx(path: Path) -> list[SourceUnit]:
    """Read nonempty rows, preserving cell addresses and formula provenance."""
    units = []
    # One workbook contains formulas, the other their saved results. No recalculation.
    raw = load_workbook(path, read_only=True, data_only=False)
    try:
        cached = load_workbook(path, read_only=True, data_only=True)
        try:
            for sheet_number, sheet in enumerate(raw.worksheets, 1):
                if sheet.sheet_state != "visible":
                    continue
                value_sheet = cached[sheet.title]
                for row_number, (formula_row, value_row) in enumerate(
                    zip(sheet.iter_rows(), value_sheet.iter_rows()), 1
                ):
                    cells = []
                    for column, (cell, saved) in enumerate(zip(formula_row, value_row), 1):
                        if cell.value is None:
                            continue
                        address = f"{get_column_letter(column)}{row_number}"
                        if cell.data_type == "f":
                            formula = cell_text(cell.value)
                            result = ("not available" if saved.value is None
                                      else cell_text(saved.value))
                            text = f"formula {formula} [cached value: {result}]"
                        else:
                            text = cell_text(cell.value)
                        if text:
                            cells.append(f"{address}: {text}")
                    if cells:
                        units.append(SourceUnit(
                            f"sheet-{sheet_number}-row-{row_number}", "excel_row",
                            f"sheet {sheet.title!r}, row {row_number}", " | ".join(cells)
                        ))
        finally:
            cached.close()
    finally:
        raw.close()
    return units


def load_document(path: Path) -> list[SourceUnit]:
    """Dispatch supported formats and reject silent empty extractions."""
    loaders = {".pdf": load_pdf, ".docx": load_docx, ".xlsx": load_xlsx}
    loader = loaders.get(path.suffix.lower())
    if loader is None:
        raise ValueError(f"Unsupported format: {path.suffix}")
    units = loader(path)
    if not units:
        raise ValueError(f"No extractable content: {path.name}")
    return units
