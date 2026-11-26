"""PDF validation and text/metadata extraction using PyMuPDF."""

from dataclasses import dataclass
from pathlib import Path
import re

import pymupdf

MIN_EXTRACTABLE_TEXT_CHARS = 40


class PDFValidationError(Exception):
    """Raised when an uploaded file fails validation or cannot be safely read."""


@dataclass(frozen=True)
class PDFExtractionResult:
    """Structured output returned after validating and reading a PDF."""

    file_name: str
    page_count: int
    file_size_bytes: int
    extracted_text: str
    char_count: int
    word_count: int
    has_sufficient_text: bool
    pdf_metadata: dict[str, str]


def _clean_extracted_text(raw_text: str) -> str:
    """Normalize line breaks and repeated whitespace while keeping paragraphs readable."""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    # Collapse spaces/tabs within each line
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    cleaned = "\n".join(lines)
    # Collapse 3+ consecutive newlines down to 2
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def validate_pdf_upload(
    file_name: str,
    file_bytes: bytes,
    max_size_bytes: int,
) -> None:
    """Validate file extension, size, and PDF header before opening."""
    clean_name = Path(file_name.replace("\\", "/")).name.strip()
    if not clean_name:
        raise PDFValidationError("The uploaded file has an empty filename.")

    if not clean_name.lower().endswith(".pdf"):
        raise PDFValidationError(
            f"'{clean_name}' is not a PDF file. Please upload files ending in .pdf."
        )

    if not file_bytes:
        raise PDFValidationError(
            f"'{clean_name}' is empty (0 bytes). Please upload a valid PDF file."
        )

    if len(file_bytes) > max_size_bytes:
        limit_mb = max_size_bytes / (1024 * 1024)
        actual_mb = len(file_bytes) / (1024 * 1024)
        raise PDFValidationError(
            f"'{clean_name}' is {actual_mb:.1f} MB, which exceeds the {limit_mb:.0f} MB limit."
        )

    # PDF files begin with '%PDF-' (possibly preceded by a few whitespace/BOM bytes)
    if b"%PDF-" not in file_bytes[:1024]:
        raise PDFValidationError(
            f"'{clean_name}' does not appear to be a valid PDF file."
        )


def extract_pdf_content(
    file_name: str,
    file_bytes: bytes,
    max_size_bytes: int,
) -> PDFExtractionResult:
    """Validate a PDF and extract its text, page count, and clean metadata."""
    validate_pdf_upload(file_name=file_name, file_bytes=file_bytes, max_size_bytes=max_size_bytes)

    clean_name = Path(file_name.replace("\\", "/")).name.strip()

    try:
        doc = pymupdf.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        raise PDFValidationError(
            f"Could not open '{clean_name}'. The file may be corrupted or not a real PDF."
        ) from exc

    try:
        if doc.needs_pass:
            raise PDFValidationError(
                f"'{clean_name}' is password-protected. Please unlock it before uploading."
            )

        page_count = doc.page_count
        if page_count <= 0:
            raise PDFValidationError(
                f"'{clean_name}' contains 0 pages and cannot be processed."
            )

        page_texts: list[str] = []
        for page in doc:
            page_text = page.get_text("text") or ""
            if page_text.strip():
                page_texts.append(page_text)

        cleaned_text = _clean_extracted_text("\n\n".join(page_texts))
        words = re.findall(r"\b\w+\b", cleaned_text)

        raw_meta = doc.metadata or {}
        pdf_metadata = {
            key: str(raw_meta[key]).strip()
            for key in ("title", "author", "subject")
            if raw_meta.get(key) and str(raw_meta[key]).strip()
        }

        return PDFExtractionResult(
            file_name=clean_name,
            page_count=page_count,
            file_size_bytes=len(file_bytes),
            extracted_text=cleaned_text,
            char_count=len(cleaned_text),
            word_count=len(words),
            has_sufficient_text=len(cleaned_text) >= MIN_EXTRACTABLE_TEXT_CHARS,
            pdf_metadata=pdf_metadata,
        )
    finally:
        doc.close()
