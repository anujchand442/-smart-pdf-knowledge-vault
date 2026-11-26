"""Stage 2 tests for PDF validation, extraction, and local file storage."""

from pathlib import Path
import pymupdf
import pytest

from src.pdf_processor import PDFValidationError, extract_pdf_content
from src.storage import (
    compute_file_hash,
    delete_stored_pdf,
    read_pdf_bytes,
    sanitize_filename,
    save_pdf_bytes,
)

MAX_TEST_SIZE = 5 * 1024 * 1024  # 5 MB


def _make_pdf_bytes(
    pages: list[str],
    password: str | None = None,
    title: str | None = None,
) -> bytes:
    """Helper to generate a real in-memory PDF for testing."""
    doc = pymupdf.open()
    if title:
        doc.set_metadata({"title": title, "author": "Test Student"})
    for text in pages:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)

    if password:
        data = doc.tobytes(
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            user_pw=password,
            owner_pw="owner-secret",
        )
    else:
        data = doc.tobytes()
    doc.close()
    return data


def test_extract_normal_pdf():
    pdf_bytes = _make_pdf_bytes(
        pages=[
            "Database normalization organizes relational tables to reduce redundancy.",
            "Third normal form removes transitive dependencies between columns.",
        ],
        title="Normalization Notes",
    )
    result = extract_pdf_content("notes.pdf", pdf_bytes, MAX_TEST_SIZE)

    assert result.file_name == "notes.pdf"
    assert result.page_count == 2
    assert result.has_sufficient_text is True
    assert "Database normalization" in result.extracted_text
    assert "Third normal form" in result.extracted_text
    assert result.word_count >= 15
    assert result.pdf_metadata.get("title") == "Normalization Notes"


def test_extract_low_text_pdf():
    pdf_bytes = _make_pdf_bytes(pages=[""])
    result = extract_pdf_content("scanned_blank.pdf", pdf_bytes, MAX_TEST_SIZE)

    assert result.page_count == 1
    assert result.extracted_text == ""
    assert result.has_sufficient_text is False


def test_reject_invalid_extension_and_fake_pdf():
    with pytest.raises(PDFValidationError, match="not a PDF file"):
        extract_pdf_content("notes.txt", b"Hello world", MAX_TEST_SIZE)

    with pytest.raises(PDFValidationError, match="does not appear to be a valid PDF"):
        extract_pdf_content("fake.pdf", b"Not actually a PDF document", MAX_TEST_SIZE)


def test_reject_empty_and_oversized_pdf():
    with pytest.raises(PDFValidationError, match="empty"):
        extract_pdf_content("empty.pdf", b"", MAX_TEST_SIZE)

    small_pdf = _make_pdf_bytes(["Sample content"])
    with pytest.raises(PDFValidationError, match="exceeds"):
        extract_pdf_content("big.pdf", small_pdf, max_size_bytes=10)


def test_reject_password_protected_pdf():
    locked_pdf = _make_pdf_bytes(["Secret exam answers"], password="mypassword")
    with pytest.raises(PDFValidationError, match="password-protected"):
        extract_pdf_content("locked.pdf", locked_pdf, MAX_TEST_SIZE)


def test_storage_save_read_delete_and_sanitize(tmp_path: Path):
    upload_dir = tmp_path / "uploads"
    pdf_bytes = _make_pdf_bytes(["Stored knowledge vault test content."])

    assert sanitize_filename("../../evil/my notes?.pdf") == "my_notes_.pdf"

    saved_one = save_pdf_bytes(pdf_bytes, "lecture 1.pdf", upload_dir)
    saved_two = save_pdf_bytes(pdf_bytes, "lecture 1.pdf", upload_dir)

    assert saved_one.absolute_path.is_file()
    assert saved_one.stored_file_name != saved_two.stored_file_name
    assert saved_one.file_hash == saved_two.file_hash == compute_file_hash(pdf_bytes)

    loaded = read_pdf_bytes(saved_one.relative_path, upload_dir)
    assert loaded == pdf_bytes

    assert delete_stored_pdf(saved_one.relative_path, upload_dir) is True
    assert delete_stored_pdf(saved_one.relative_path, upload_dir) is False
    assert not saved_one.absolute_path.exists()
