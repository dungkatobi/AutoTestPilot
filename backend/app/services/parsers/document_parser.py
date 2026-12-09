"""Document parser for PDF, DOCX, Excel, CSV, and plain text requirement files."""

import io
from pathlib import Path
from typing import Literal

import pandas as pd
import pdfplumber
from docx import Document

SourceType = Literal["text", "pdf", "docx", "xlsx", "csv"]


class DocumentParseError(ValueError):
    """Raised when a document cannot be parsed or has an unsupported format."""


def detect_source_type(filename: str) -> SourceType:
    """Infer RequirementSourceType from a filename extension."""
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        return "pdf"
    if ext in {".docx", ".doc"}:
        return "docx"
    if ext in {".xlsx", ".xls"}:
        return "xlsx"
    if ext == ".csv":
        return "csv"
    if ext in {".txt", ".md"}:
        return "text"
    raise DocumentParseError(f"Unsupported file extension: '{ext}'. Supported: .pdf, .docx, .xlsx, .xls, .csv, .txt, .md")


def parse_pdf(content: bytes) -> str:
    """Extract text from PDF bytes using pdfplumber."""
    if not content:
        raise DocumentParseError("Empty PDF file")
    pages_text: list[str] = []
    try:
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            for idx, page in enumerate(pdf.pages, start=1):
                text = (page.extract_text() or "").strip()
                if text:
                    pages_text.append(f"--- Page {idx} ---\n{text}")
    except Exception as exc:
        raise DocumentParseError(f"Failed to parse PDF: {exc}") from exc
    result = "\n\n".join(pages_text).strip()
    if not result:
        raise DocumentParseError("No extractable text found in PDF")
    return result


def parse_docx(content: bytes) -> str:
    """Extract paragraphs and tables from DOCX bytes using python-docx."""
    if not content:
        raise DocumentParseError("Empty DOCX file")
    try:
        doc = Document(io.BytesIO(content))
    except Exception as exc:
        raise DocumentParseError(f"Failed to parse DOCX: {exc}") from exc

    blocks: list[str] = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            blocks.append(text)

    for table in doc.tables:
        for row in table.rows:
            cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
            if any(cells):
                blocks.append(" | ".join(cells))

    result = "\n".join(blocks).strip()
    if not result:
        raise DocumentParseError("No extractable text found in DOCX")
    return result


def parse_excel(content: bytes) -> str:
    """Extract all sheets from Excel (.xlsx/.xls) bytes using pandas/openpyxl."""
    if not content:
        raise DocumentParseError("Empty Excel file")
    try:
        sheets = pd.read_excel(io.BytesIO(content), sheet_name=None, dtype=str)
    except Exception as exc:
        raise DocumentParseError(f"Failed to parse Excel file: {exc}") from exc

    sections: list[str] = []
    for sheet_name, df in sheets.items():
        if df is None or df.empty:
            continue
        cleaned = df.fillna("")
        headers = [str(col) for col in cleaned.columns]
        lines = [f"### Sheet: {sheet_name}", " | ".join(headers)]
        for _, row in cleaned.iterrows():
            values = [str(row[col]).strip() for col in cleaned.columns]
            if any(values):
                lines.append(" | ".join(values))
        sections.append("\n".join(lines))

    result = "\n\n".join(sections).strip()
    if not result:
        raise DocumentParseError("No extractable data found in Excel file")
    return result


def parse_csv(content: bytes) -> str:
    """Extract rows from CSV bytes using pandas."""
    if not content:
        raise DocumentParseError("Empty CSV file")
    try:
        df = pd.read_csv(io.BytesIO(content), dtype=str).fillna("")
    except Exception as exc:
        raise DocumentParseError(f"Failed to parse CSV file: {exc}") from exc
    if df.empty:
        raise DocumentParseError("No rows found in CSV file")
    headers = [str(col) for col in df.columns]
    lines = [" | ".join(headers)]
    for _, row in df.iterrows():
        values = [str(row[col]).strip() for col in df.columns]
        if any(values):
            lines.append(" | ".join(values))
    return "\n".join(lines).strip()


def parse_document(content: bytes, filename: str) -> tuple[SourceType, str]:
    """Parse an uploaded requirement document and return (source_type, extracted_text)."""
    source_type = detect_source_type(filename)
    if source_type == "pdf":
        return source_type, parse_pdf(content)
    if source_type == "docx":
        return source_type, parse_docx(content)
    if source_type == "xlsx":
        return source_type, parse_excel(content)
    if source_type == "csv":
        return source_type, parse_csv(content)

    try:
        text = content.decode("utf-8").strip()
    except UnicodeDecodeError:
        text = content.decode("latin-1").strip()
    if not text:
        raise DocumentParseError("Empty text file")
    return source_type, text
