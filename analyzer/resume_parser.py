"""Secure resume parsing for PDF (PyMuPDF) and DOCX (python-docx) files."""

from __future__ import annotations

import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import docx
import pymupdf


class ResumeParserError(Exception):
    """Base exception for resume validation and extraction errors."""


class ResumeValidationError(ResumeParserError):
    """Raised when a file fails extension, size, or magic-byte validation."""


class EmptyResumeError(ResumeParserError):
    """Raised when a valid document yields no extractable text."""


@dataclass
class ParsedResume:
    """Extracted text and metadata from a validated resume upload."""

    text: str
    file_type: str
    page_count: int
    char_count: int
    warnings: list[str] = field(default_factory=list)


MAX_DOCX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024  # Zip-bomb guard (50 MB)


def get_allowed_extension(filename: str) -> str:
    """Validate and return lowercase file extension ('pdf' or 'docx')."""
    if not filename or "." not in filename:
        raise ResumeValidationError("Uploaded file must have a .pdf or .docx extension.")
    ext = filename.rsplit(".", 1)[1].strip().lower()
    if ext not in {"pdf", "docx"}:
        raise ResumeValidationError(f"Unsupported file format '.{ext}'. Only PDF and DOCX files are allowed.")
    return ext


def validate_file_signature(file_path: Path, expected_ext: str) -> None:
    """Verify file magic bytes and structural integrity match the declared extension."""
    if not file_path.exists() or not file_path.is_file():
        raise ResumeValidationError("Uploaded file could not be located on disk.")
    if file_path.stat().st_size == 0:
        raise EmptyResumeError("The uploaded file is empty (0 bytes).")

    with file_path.open("rb") as fh:
        header = fh.read(1024)

    if expected_ext == "pdf":
        # Some PDFs have leading whitespace or BOM before %PDF-
        if b"%PDF-" not in header[:64]:
            raise ResumeValidationError("Invalid PDF signature. The file does not appear to be a real PDF document.")
    elif expected_ext == "docx":
        if not header.startswith((b"PK\x03\x04", b"PK\x05\x06")):
            raise ResumeValidationError("Invalid DOCX signature. The file does not appear to be a valid Word document.")
        if not zipfile.is_zipfile(file_path):
            raise ResumeValidationError("Corrupted DOCX container.")
        try:
            with zipfile.ZipFile(file_path, "r") as zf:
                names = set(zf.namelist())
                if "word/document.xml" not in names:
                    raise ResumeValidationError("Invalid DOCX structure: missing 'word/document.xml'.")
                total_uncompressed = sum(info.file_size for info in zf.infolist())
                if total_uncompressed > MAX_DOCX_UNCOMPRESSED_BYTES:
                    raise ResumeValidationError("DOCX file uncompressed size exceeds safety limits.")
        except zipfile.BadZipFile as exc:
            raise ResumeValidationError("Corrupted DOCX archive.") from exc


def extract_text_from_pdf(file_path: Path) -> tuple[str, int, list[str]]:
    """Extract text page-by-page from a PDF using PyMuPDF."""
    warnings: list[str] = []
    pages_text: list[str] = []

    try:
        doc = pymupdf.open(str(file_path))
    except Exception as exc:
        raise ResumeValidationError("Unable to open PDF document. The file may be corrupted or malformed.") from exc

    try:
        if doc.needs_pass:
            raise ResumeValidationError("Password-protected PDFs cannot be analyzed. Please upload an unlocked PDF.")
        page_count = len(doc)
        if page_count == 0:
            raise EmptyResumeError("The PDF contains zero pages.")

        for page in doc:
            page_txt = page.get_text("text") or ""
            if page_txt.strip():
                pages_text.append(page_txt)
    finally:
        doc.close()

    combined = "\n".join(pages_text).strip()
    if not combined:
        raise EmptyResumeError(
            "No extractable text found in this PDF. If it is a scanned image PDF, please export a text-based PDF or DOCX."
        )
    if page_count > 4:
        warnings.append(f"Resume spans {page_count} pages; most ATS-friendly resumes are 1–2 pages.")
    return combined, page_count, warnings


def extract_text_from_docx(file_path: Path) -> tuple[str, int, list[str]]:
    """Extract paragraphs and table cells from a DOCX file using python-docx."""
    warnings: list[str] = []
    try:
        document = docx.Document(str(file_path))
    except Exception as exc:
        raise ResumeValidationError(f"Unable to parse DOCX document: {exc}") from exc

    chunks: list[str] = []
    seen_table_lines: set[str] = set()

    for para in document.paragraphs:
        txt = para.text.strip()
        if txt:
            chunks.append(txt)

    # Extract text from tables (very common in two-column resume templates)
    for table in document.tables:
        for row in table.rows:
            row_cells: list[str] = []
            for cell in row.cells:
                cell_txt = " ".join(p.text.strip() for p in cell.paragraphs if p.text.strip())
                if cell_txt and cell_txt not in row_cells:
                    row_cells.append(cell_txt)
            joined_row = " | ".join(row_cells).strip()
            if joined_row and joined_row not in seen_table_lines:
                seen_table_lines.add(joined_row)
                chunks.append(joined_row)

    combined = "\n".join(chunks).strip()
    if not combined:
        raise EmptyResumeError("The DOCX document contains no readable text.")

    # Approximate page count from word count (~450 words per page)
    approx_pages = max(1, (len(combined.split()) + 449) // 450)
    if len(document.tables) > 3:
        warnings.append("Heavy table layout detected in DOCX; simpler single-column formatting parses more reliably in ATS.")
    return combined, approx_pages, warnings


def parse_resume(
    file_path: Path | str,
    original_filename: str,
    min_chars: int = 30,
    max_chars: int = 200_000,
) -> ParsedResume:
    """Validate and extract resume text safely from a PDF or DOCX path."""
    path = Path(file_path)
    ext = get_allowed_extension(original_filename)
    validate_file_signature(path, ext)

    if ext == "pdf":
        text, page_count, warnings = extract_text_from_pdf(path)
    else:
        text, page_count, warnings = extract_text_from_docx(path)

    cleaned = text.replace("\x00", " ").strip()
    if len(cleaned) < min_chars or len(cleaned.split()) < 5:
        raise EmptyResumeError(
            "Extracted text is too short to represent a resume. Please upload a complete PDF or DOCX resume."
        )

    if len(cleaned) > max_chars:
        cleaned = cleaned[:max_chars]
        warnings.append(f"Resume text exceeded {max_chars:,} characters and was truncated for analysis.")

    return ParsedResume(
        text=cleaned,
        file_type=ext.upper(),
        page_count=page_count,
        char_count=len(cleaned),
        warnings=warnings,
    )
