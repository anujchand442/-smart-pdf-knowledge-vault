"""Orchestration helpers connecting PDF extraction, NLP analysis, storage, and MongoDB."""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from src.config import Settings
from src.db import DocumentRepository, build_document_record
from src.nlp_analyzer import analyze_text
from src.pdf_processor import PDFValidationError, extract_pdf_content
from src.storage import compute_file_hash, delete_stored_pdf, save_pdf_bytes


@dataclass(frozen=True)
class UploadOutcome:
    """Result summary for a single uploaded file."""

    file_name: str
    outcome: str  # "created", "duplicate", "low_text", or "error"
    message: str
    document_id: str | None = None


def process_and_store_pdf(
    file_name: str,
    file_bytes: bytes,
    repo: DocumentRepository,
    settings: Settings,
) -> UploadOutcome:
    """Validate, check duplicates, extract, analyze, store PDF, and save to MongoDB."""
    try:
        extraction = extract_pdf_content(
            file_name=file_name,
            file_bytes=file_bytes,
            max_size_bytes=settings.max_pdf_size_bytes,
        )
    except PDFValidationError as exc:
        return UploadOutcome(
            file_name=file_name,
            outcome="error",
            message=str(exc),
        )

    file_hash = compute_file_hash(file_bytes)
    existing = repo.find_by_hash(file_hash)
    if existing:
        existing_id = str(existing["_id"])
        existing_name = existing.get("file_name", file_name)
        return UploadOutcome(
            file_name=extraction.file_name,
            outcome="duplicate",
            message=(
                f"'{extraction.file_name}' matches already-stored '{existing_name}'. "
                "Reusing saved analysis without processing again."
            ),
            document_id=existing_id,
        )

    analysis = analyze_text(extraction.extracted_text, file_name=extraction.file_name)
    stored_file = save_pdf_bytes(
        file_bytes=file_bytes,
        original_filename=extraction.file_name,
        upload_dir=settings.upload_dir,
    )

    record = build_document_record(
        file_name=extraction.file_name,
        stored_file_name=stored_file.stored_file_name,
        file_path=stored_file.relative_path,
        file_size_bytes=stored_file.file_size_bytes,
        file_hash=stored_file.file_hash,
        page_count=extraction.page_count,
        char_count=extraction.char_count,
        word_count=extraction.word_count,
        extracted_text=extraction.extracted_text,
        summary=analysis.summary,
        keywords=analysis.keywords,
        topics=analysis.topics,
        status=analysis.status,
        pdf_metadata=extraction.pdf_metadata,
    )

    try:
        doc_id = repo.create_document(record)
    except Exception:
        # Avoid leaving an orphaned file on disk if MongoDB write fails
        delete_stored_pdf(stored_file.relative_path, settings.upload_dir)
        raise

    if analysis.status == "low_text":
        return UploadOutcome(
            file_name=extraction.file_name,
            outcome="low_text",
            message=(
                f"Saved '{extraction.file_name}' ({extraction.page_count} page(s)), "
                "but very little extractable text was found (it may be scanned images)."
            ),
            document_id=doc_id,
        )

    return UploadOutcome(
        file_name=extraction.file_name,
        outcome="created",
        message=(
            f"Processed '{extraction.file_name}' ({extraction.page_count} page(s)) "
            "and saved its analysis to MongoDB."
        ),
        document_id=doc_id,
    )


def regenerate_document_analysis(
    doc_id: str,
    repo: DocumentRepository,
) -> dict[str, Any] | None:
    """Re-run NLP summary, keyword, and topic extraction on stored document text."""
    doc = repo.get_document(doc_id)
    if not doc:
        return None

    analysis = analyze_text(
        text=doc.get("extracted_text", ""),
        file_name=doc.get("file_name", ""),
    )
    updates = {
        "summary": analysis.summary,
        "keywords": analysis.keywords,
        "topics": analysis.topics,
        "status": analysis.status,
        "last_analyzed_at": datetime.now(timezone.utc),
    }
    repo.update_document(doc_id, updates)
    return repo.get_document(doc_id)


def delete_document_and_file(
    doc_id: str,
    repo: DocumentRepository,
    settings: Settings,
) -> bool:
    """Delete both the MongoDB document record and its stored PDF file."""
    doc = repo.get_document(doc_id)
    if not doc:
        return False

    deleted_from_db = repo.delete_document(doc_id)
    if deleted_from_db and doc.get("file_path"):
        try:
            delete_stored_pdf(doc["file_path"], settings.upload_dir)
        except ValueError:
            pass
    return deleted_from_db
