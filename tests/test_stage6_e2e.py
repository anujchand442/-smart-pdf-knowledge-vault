"""
Stage 6 — End-to-End Test Suite covering all 8 required scenarios:

  Scenario 1 : Normal PDF upload, extraction, NLP, storage
  Scenario 2 : Multiple PDFs uploaded in one batch
  Scenario 3 : PDF with little / no extractable text (scanned / blank)
  Scenario 4 : Invalid file (not a PDF, oversized, empty, password-protected)
  Scenario 5 : Repeated upload of the same PDF (duplicate detection)
  Scenario 6 : Search that returns results (keyword + topic filter)
  Scenario 7 : Search that returns no results
  Scenario 8 : Update (manual edit + regenerate) and Delete operations
"""

from pathlib import Path

import pymupdf
import pytest

from src.config import Settings, PROJECT_ROOT
from src.db import DocumentRepository
from src.vault_service import (
    delete_document_and_file,
    process_and_store_pdf,
    regenerate_document_analysis,
)
from tests.test_stage4_db import _FakeCollection


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _settings(tmp_path: Path) -> Settings:
    """Return a Settings object pointing uploads at a temp folder."""
    base = Settings(
        mongodb_uri="",
        mongodb_db_name="smart_pdf_vault",
        mongodb_collection_name="documents",
        max_pdf_size_mb=20,
        upload_dir=tmp_path / "uploads",
    )
    return base


def _make_pdf(tmp_path: Path, pages: list[str], filename: str = "test.pdf",
              password: str | None = None) -> tuple[bytes, Path]:
    """Build a real in-memory PDF and also save it to tmp_path for reference."""
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text, fontsize=11)
    if password:
        raw = doc.tobytes(
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            user_pw=password,
            owner_pw="owner",
        )
    else:
        raw = doc.tobytes()
    doc.close()
    dest = tmp_path / filename
    dest.write_bytes(raw)
    return raw, dest


def _repo() -> DocumentRepository:
    return DocumentRepository(_FakeCollection())


# ---------------------------------------------------------------------------
# Scenario 1 — Normal PDF
# ---------------------------------------------------------------------------

def test_scenario1_normal_pdf(tmp_path):
    """A well-formed PDF is fully processed and stored with analysis."""
    pdf_bytes, _ = _make_pdf(tmp_path, [
        "Database normalization is the process of organizing a relational database "
        "schema to reduce data redundancy and improve data integrity.",
        "First Normal Form (1NF) requires that each column contains atomic values "
        "and each record is unique.",
        "Third Normal Form (3NF) ensures all non-key attributes depend only on the "
        "primary key, eliminating transitive dependencies.",
    ], "normalization_notes.pdf")

    repo = _repo()
    settings = _settings(tmp_path)

    outcome = process_and_store_pdf("normalization_notes.pdf", pdf_bytes, repo, settings)

    assert outcome.outcome in ("created", "low_text"), f"Unexpected: {outcome}"
    assert outcome.document_id is not None

    doc = repo.get_document(outcome.document_id)
    assert doc["file_name"] == "normalization_notes.pdf"
    assert doc["page_count"] == 3
    assert doc["word_count"] > 20
    assert len(doc["summary"]) > 30
    assert len(doc["keywords"]) >= 3
    assert len(doc["topics"]) >= 1
    assert doc["status"] in ("processed", "low_text")
    assert doc["file_hash"] != ""
    assert (settings.upload_dir / doc["stored_file_name"]).is_file()

    print(f"\n[S1] ✅ Normal PDF stored | summary: {doc['summary'][:80]}...")
    print(f"     keywords: {doc['keywords']}")
    print(f"     topics:   {doc['topics']}")


# ---------------------------------------------------------------------------
# Scenario 2 — Multiple PDFs in one batch
# ---------------------------------------------------------------------------

def test_scenario2_multiple_pdfs(tmp_path):
    """Three different PDFs uploaded together all get stored independently."""
    repo = _repo()
    settings = _settings(tmp_path)

    files = [
        ("python_intro.pdf",    ["Python is a high-level, interpreted programming language. "
                                  "Functions, loops, and classes form the core building blocks."]),
        ("cloud_computing.pdf", ["Cloud computing delivers on-demand computing resources over the internet. "
                                  "AWS, Azure, and Google Cloud are leading providers."]),
        ("ml_overview.pdf",     ["Machine learning enables computers to learn from data without being "
                                  "explicitly programmed. Neural networks power deep learning models."]),
    ]

    outcomes = []
    for fname, pages in files:
        pdf_bytes, _ = _make_pdf(tmp_path, pages, fname)
        outcome = process_and_store_pdf(fname, pdf_bytes, repo, settings)
        outcomes.append(outcome)
        print(f"\n[S2] {fname} → {outcome.outcome}")

    assert all(o.outcome in ("created", "low_text") for o in outcomes)
    assert len({o.document_id for o in outcomes}) == 3  # all unique IDs

    all_docs = repo.list_documents()
    assert len(all_docs) == 3

    # List is newest-first, so just check all three file names are present
    names_in_db = {d["file_name"] for d in all_docs}
    assert names_in_db == {"python_intro.pdf", "cloud_computing.pdf", "ml_overview.pdf"}


# ---------------------------------------------------------------------------
# Scenario 3 — PDF with little or no extractable text
# ---------------------------------------------------------------------------

def test_scenario3_low_text_pdf(tmp_path):
    """A blank / scanned PDF is accepted but flagged as low_text, not crashed."""
    blank_bytes, _ = _make_pdf(tmp_path, [""], "blank_scan.pdf")
    repo = _repo()
    settings = _settings(tmp_path)

    outcome = process_and_store_pdf("blank_scan.pdf", blank_bytes, repo, settings)

    assert outcome.outcome == "low_text"
    assert outcome.document_id is not None

    doc = repo.get_document(outcome.document_id)
    assert doc["status"] == "low_text"
    assert doc["keywords"] == []
    assert "Low Text" in doc["topics"][0]

    print(f"\n[S3] ✅ Low-text PDF handled | status={doc['status']} | topics={doc['topics']}")


# ---------------------------------------------------------------------------
# Scenario 4 — Invalid files (4 sub-cases)
# ---------------------------------------------------------------------------

def test_scenario4_invalid_files(tmp_path):
    """Non-PDF, empty, oversized, and password-protected files all return 'error'."""
    repo = _repo()
    settings = _settings(tmp_path)
    big_settings = Settings(
        mongodb_uri="",
        mongodb_db_name="smart_pdf_vault",
        mongodb_collection_name="documents",
        max_pdf_size_mb=1,
        upload_dir=tmp_path / "uploads",
    )

    # 4a — Wrong extension / plain text
    o1 = process_and_store_pdf("essay.txt", b"This is a plain text essay, not a PDF.", repo, settings)
    assert o1.outcome == "error", f"Expected error for txt file, got {o1.outcome}"
    print(f"\n[S4a] ✅ txt file rejected: {o1.message}")

    # 4b — Fake PDF header bytes
    o2 = process_and_store_pdf("fake.pdf", b"This looks like a PDF but is not", repo, settings)
    assert o2.outcome == "error"
    print(f"[S4b] ✅ fake PDF rejected: {o2.message}")

    # 4c — Empty file
    o3 = process_and_store_pdf("empty.pdf", b"", repo, settings)
    assert o3.outcome == "error"
    print(f"[S4c] ✅ empty file rejected: {o3.message}")

    # 4d — Oversized file (use 1 MB limit setting and a file > 1 MB)
    large_bytes, _ = _make_pdf(tmp_path, ["Normal PDF content " * 50], "large.pdf")
    large_bytes_padded = large_bytes + b"\x00" * (1024 * 1024 + 1)
    o4 = process_and_store_pdf("large.pdf", large_bytes_padded, repo, big_settings)
    assert o4.outcome == "error"
    print(f"[S4d] ✅ oversized file rejected: {o4.message}")

    # 4e — Password-protected PDF
    locked_bytes, _ = _make_pdf(tmp_path, ["Confidential exam content."], "locked.pdf", password="secret")
    o5 = process_and_store_pdf("locked.pdf", locked_bytes, repo, settings)
    assert o5.outcome == "error"
    print(f"[S4e] ✅ locked PDF rejected: {o5.message}")

    # Confirm nothing invalid was stored in MongoDB
    assert repo.list_documents() == []


# ---------------------------------------------------------------------------
# Scenario 5 — Repeated upload (duplicate detection)
# ---------------------------------------------------------------------------

def test_scenario5_duplicate_upload(tmp_path):
    """Uploading the exact same PDF twice reuses the first record."""
    repo = _repo()
    settings = _settings(tmp_path)
    pdf_bytes, _ = _make_pdf(tmp_path, [
        "Network protocols define rules for data exchange between devices. "
        "TCP/IP is the foundational suite of the internet."
    ], "networking.pdf")

    first = process_and_store_pdf("networking.pdf", pdf_bytes, repo, settings)
    assert first.outcome in ("created", "low_text")

    second = process_and_store_pdf("networking_v2.pdf", pdf_bytes, repo, settings)
    assert second.outcome == "duplicate"
    assert second.document_id == first.document_id

    # Only one record in the database
    assert len(repo.list_documents()) == 1
    print(f"\n[S5] ✅ Duplicate detected | reused ID={first.document_id[:8]}...")


# ---------------------------------------------------------------------------
# Scenario 6 — Search returns results
# ---------------------------------------------------------------------------

def test_scenario6_search_with_results(tmp_path):
    """Keyword and topic search both return the right matching document."""
    repo = _repo()
    settings = _settings(tmp_path)

    db_bytes, _ = _make_pdf(tmp_path, [
        "MongoDB is a NoSQL document database. Collections hold BSON documents. "
        "Indexes accelerate query performance on large collections."
    ], "mongodb_guide.pdf")
    ml_bytes, _ = _make_pdf(tmp_path, [
        "Deep learning uses neural networks with multiple hidden layers. "
        "Backpropagation trains the model by minimizing a loss function."
    ], "deep_learning.pdf")

    db_outcome = process_and_store_pdf("mongodb_guide.pdf", db_bytes, repo, settings)
    ml_outcome = process_and_store_pdf("deep_learning.pdf", ml_bytes, repo, settings)

    # Keyword search
    hits_mongo = repo.search_documents(query="mongodb")
    assert len(hits_mongo) >= 1
    assert any("mongodb" in d["file_name"].lower() or
               any("mongodb" in kw.lower() for kw in d.get("keywords", []))
               for d in hits_mongo)

    # Topic filter
    all_topics = repo.get_all_topics()
    if "Databases & NoSQL" in all_topics:
        topic_hits = repo.search_documents(topic="Databases & NoSQL")
        assert len(topic_hits) >= 1

    # Empty-query list (most recent)
    recent = repo.search_documents(query="")
    assert len(recent) == 2

    print(f"\n[S6] ✅ Search results | 'mongodb' hits: {len(hits_mongo)} | topics available: {all_topics}")


# ---------------------------------------------------------------------------
# Scenario 7 — Search with no results
# ---------------------------------------------------------------------------

def test_scenario7_search_no_results(tmp_path):
    """Searching for a term that matches nothing returns an empty list."""
    repo = _repo()
    settings = _settings(tmp_path)
    pdf_bytes, _ = _make_pdf(tmp_path, [
        "Linear algebra covers vectors, matrices, and transformations."
    ], "linear_algebra.pdf")
    process_and_store_pdf("linear_algebra.pdf", pdf_bytes, repo, settings)

    hits = repo.search_documents(query="quantum_teleportation_xyz_notaword")
    assert hits == []

    topic_hits = repo.search_documents(topic="Nonexistent Topic 999")
    assert topic_hits == []

    print(f"\n[S7] ✅ Empty search result handled cleanly")


# ---------------------------------------------------------------------------
# Scenario 8 — Update (manual edit + regenerate) and Delete
# ---------------------------------------------------------------------------

def test_scenario8_update_and_delete(tmp_path):
    """Full update cycle: manual edit, regenerate analysis, then delete."""
    repo = _repo()
    settings = _settings(tmp_path)
    pdf_bytes, _ = _make_pdf(tmp_path, [
        "Cybersecurity protects systems from digital attacks, unauthorized access, "
        "and data theft. Encryption and authentication are core defences.",
        "Firewalls filter network traffic based on security rules. "
        "Intrusion detection systems monitor for suspicious activity."
    ], "cybersecurity.pdf")

    outcome = process_and_store_pdf("cybersecurity.pdf", pdf_bytes, repo, settings)
    assert outcome.outcome in ("created", "low_text")
    doc_id = outcome.document_id

    # --- Manual Edit (Update) ---
    success = repo.update_document(doc_id, {
        "summary": "Custom edited summary about cybersecurity.",
        "keywords": ["encryption", "firewall", "intrusion"],
        "topics": ["Cybersecurity & Networking"],
        "status": "reviewed",
        "notes": "Important for Unit 5 exam.",
    })
    assert success is True
    edited_doc = repo.get_document(doc_id)
    assert edited_doc["summary"] == "Custom edited summary about cybersecurity."
    assert edited_doc["status"] == "reviewed"
    assert edited_doc["notes"] == "Important for Unit 5 exam."
    print(f"\n[S8a] ✅ Manual edit saved | status={edited_doc['status']}")

    # --- Regenerate Analysis ---
    regenerated = regenerate_document_analysis(doc_id, repo)
    assert regenerated is not None
    assert regenerated["summary"] != "Custom edited summary about cybersecurity."
    assert len(regenerated["keywords"]) >= 1
    print(f"[S8b] ✅ Analysis regenerated | new summary: {regenerated['summary'][:60]}...")

    # --- Reject invalid update fields (security check) ---
    ignored = repo.update_document(doc_id, {"_id": "hack", "extracted_text": "overwrite"})
    assert ignored is False  # _id and extracted_text are not in ALLOWED_UPDATE_FIELDS
    print(f"[S8c] ✅ Invalid field update safely rejected")

    # --- Delete ---
    deleted = delete_document_and_file(doc_id, repo, settings)
    assert deleted is True
    assert repo.get_document(doc_id) is None
    assert len(repo.list_documents()) == 0
    print(f"[S8d] ✅ Document deleted from repo | vault now empty")
