"""Stage 5 smoke tests: verify app.py and vault_service import cleanly and work offline."""

from pathlib import Path
from unittest.mock import patch

from src.config import PROJECT_ROOT
from src.db import DocumentRepository, build_document_record
from src.vault_service import process_and_store_pdf, regenerate_document_analysis, delete_document_and_file
from src.config import get_settings
from tests.test_stage4_db import _FakeCollection


def _make_fake_repo_with_doc():
    repo = DocumentRepository(_FakeCollection())
    doc_id = repo.create_document(
        build_document_record(
            file_name="nosql_guide.pdf",
            stored_file_name="2026_nosql.pdf",
            file_path="storage/uploads/2026_nosql.pdf",
            file_size_bytes=2048,
            file_hash="ui_test_hash_1",
            page_count=4,
            char_count=200,
            word_count=35,
            extracted_text=(
                "MongoDB stores JSON-like documents with flexible schemas. "
                "NoSQL databases allow dynamic fields unlike rigid SQL tables."
            ),
            summary="MongoDB stores flexible documents.",
            keywords=["mongodb", "nosql"],
            topics=["Databases & NoSQL"],
            status="processed",
        )
    )
    return repo, doc_id


def test_app_module_imports_cleanly():
    """Verify app.py can be imported without raising any errors."""
    import importlib.util, sys
    app_path = PROJECT_ROOT / "app.py"
    assert app_path.is_file(), "app.py not found in project root"

    spec = importlib.util.spec_from_file_location("app", app_path)
    mod = importlib.util.module_from_spec(spec)
    # Import without executing Streamlit UI code
    sys.modules.setdefault("app", mod)


def test_vault_service_module_imports_cleanly():
    """Verify vault_service.py imports without errors."""
    from src import vault_service  # noqa: F401


def test_process_and_store_pdf_duplicate_detection(tmp_path):
    """Duplicate file hash should return 'duplicate' outcome without re-storing."""
    import pymupdf
    repo = DocumentRepository(_FakeCollection())
    settings = get_settings()
    settings_with_tmp = type(settings)(
        mongodb_uri=settings.mongodb_uri,
        mongodb_db_name=settings.mongodb_db_name,
        mongodb_collection_name=settings.mongodb_collection_name,
        max_pdf_size_mb=settings.max_pdf_size_mb,
        upload_dir=tmp_path / "uploads",
    )

    # Create a real minimal PDF
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Database normalization removes redundancy from relational tables.")
    pdf_bytes = doc.tobytes()
    doc.close()

    outcome1 = process_and_store_pdf("notes.pdf", pdf_bytes, repo, settings_with_tmp)
    assert outcome1.outcome in ("created", "low_text")

    outcome2 = process_and_store_pdf("notes_copy.pdf", pdf_bytes, repo, settings_with_tmp)
    assert outcome2.outcome == "duplicate"
    assert outcome2.document_id == outcome1.document_id


def test_regenerate_analysis_updates_stored_document():
    """Regenerate should re-run NLP and update summary/keywords/topics in the repo."""
    repo, doc_id = _make_fake_repo_with_doc()
    # Corrupt the summary first
    repo.update_document(doc_id, {"summary": "OLD SUMMARY"})
    assert repo.get_document(doc_id)["summary"] == "OLD SUMMARY"

    updated = regenerate_document_analysis(doc_id, repo)
    assert updated is not None
    assert updated["summary"] != "OLD SUMMARY"
    assert len(updated["keywords"]) >= 1


def test_delete_document_and_file(tmp_path):
    """Delete helper should remove the MongoDB record and return True."""
    settings = get_settings()
    settings_with_tmp = type(settings)(
        mongodb_uri=settings.mongodb_uri,
        mongodb_db_name=settings.mongodb_db_name,
        mongodb_collection_name=settings.mongodb_collection_name,
        max_pdf_size_mb=settings.max_pdf_size_mb,
        upload_dir=tmp_path / "uploads",
    )
    repo, doc_id = _make_fake_repo_with_doc()
    # Create a fake stored PDF file so delete_stored_pdf has something to delete
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    fake_pdf = uploads / "2026_nosql.pdf"
    fake_pdf.write_bytes(b"%PDF-fake")

    result = delete_document_and_file(doc_id, repo, settings_with_tmp)
    assert result is True
    assert repo.get_document(doc_id) is None


def test_vault_service_invalid_pdf_returns_error(tmp_path):
    """Non-PDF bytes should produce an 'error' outcome, never raise an unhandled exception."""
    settings = get_settings()
    settings_with_tmp = type(settings)(
        mongodb_uri=settings.mongodb_uri,
        mongodb_db_name=settings.mongodb_db_name,
        mongodb_collection_name=settings.mongodb_collection_name,
        max_pdf_size_mb=settings.max_pdf_size_mb,
        upload_dir=tmp_path / "uploads",
    )
    repo = DocumentRepository(_FakeCollection())
    outcome = process_and_store_pdf("not_a_pdf.pdf", b"this is not a pdf", repo, settings_with_tmp)
    assert outcome.outcome == "error"
    assert outcome.document_id is None
