"""Stage 4 tests for MongoDB repository, schema, search, CRUD, and error safety."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
from types import SimpleNamespace

from bson import ObjectId
import pytest

from src.config import Settings
from src.db import (
    DatabaseError,
    DocumentRepository,
    build_document_record,
    create_mongo_client,
)


class _FakeCursor:
    """Minimal cursor mimicking PyMongo sort().limit() for offline tests."""

    def __init__(self, items: list[dict]):
        self._items = list(items)

    def sort(self, field: str, direction: int) -> "_FakeCursor":
        self._items.sort(
            key=lambda d: d.get(field) or datetime.min.replace(tzinfo=timezone.utc),
            reverse=(direction < 0),
        )
        return self

    def limit(self, count: int) -> list[dict]:
        return self._items[:count]

    def __iter__(self):
        return iter(self._items)


class _FakeCollection:
    """Lightweight in-memory stand-in for a PyMongo collection."""

    def __init__(self):
        self.rows: list[dict] = []

    def _matches(self, doc: dict, flt: dict) -> bool:
        if not flt:
            return True
        if "$and" in flt:
            return all(self._matches(doc, sub) for sub in flt["$and"])
        if "$or" in flt:
            return any(self._matches(doc, sub) for sub in flt["$or"])
        for key, cond in flt.items():
            val = doc.get(key)
            if isinstance(cond, dict) and "$regex" in cond:
                pattern = re.compile(cond["$regex"], re.IGNORECASE)
                if isinstance(val, list):
                    if not any(pattern.search(str(item)) for item in val):
                        return False
                elif not pattern.search(str(val or "")):
                    return False
            else:
                if isinstance(val, list):
                    if cond not in val:
                        return False
                elif val != cond:
                    return False
        return True

    def insert_one(self, doc: dict):
        copy = dict(doc)
        copy.setdefault("_id", ObjectId())
        self.rows.append(copy)
        return SimpleNamespace(inserted_id=copy["_id"])

    def find_one(self, flt: dict):
        for doc in self.rows:
            if self._matches(doc, flt):
                return dict(doc)
        return None

    def find(self, flt: dict | None = None):
        matched = [dict(d) for d in self.rows if self._matches(d, flt or {})]
        return _FakeCursor(matched)

    def update_one(self, flt: dict, update: dict):
        for doc in self.rows:
            if self._matches(doc, flt):
                doc.update(update.get("$set", {}))
                return SimpleNamespace(matched_count=1)
        return SimpleNamespace(matched_count=0)

    def delete_one(self, flt: dict):
        for idx, doc in enumerate(self.rows):
            if self._matches(doc, flt):
                self.rows.pop(idx)
                return SimpleNamespace(deleted_count=1)
        return SimpleNamespace(deleted_count=0)


def test_crud_search_and_duplicate_detection():
    repo = DocumentRepository(_FakeCollection())

    rec1 = build_document_record(
        file_name="normalization.pdf",
        stored_file_name="2026_norm.pdf",
        file_path="storage/uploads/2026_norm.pdf",
        file_size_bytes=1200,
        file_hash="hash_1",
        page_count=5,
        char_count=300,
        word_count=50,
        extracted_text="Database normalization removes duplicate anomalies in relational schemas.",
        summary="Normalization organizes relational tables cleanly.",
        keywords=["normalization", "relational", "schema"],
        topics=["Databases & NoSQL"],
        status="processed",
    )
    rec2 = build_document_record(
        file_name="neural_nets.pdf",
        stored_file_name="2026_nn.pdf",
        file_path="storage/uploads/2026_nn.pdf",
        file_size_bytes=2400,
        file_hash="hash_2",
        page_count=10,
        char_count=500,
        word_count=80,
        extracted_text="Deep neural networks learn representations from large datasets.",
        summary="Overview of deep learning models.",
        keywords=["neural", "deep learning"],
        topics=["Machine Learning & AI"],
        status="processed",
    )
    # Make rec2 slightly newer for deterministic sort testing
    rec2["upload_date"] = rec1["upload_date"] + timedelta(seconds=5)

    id1 = repo.create_document(rec1)
    id2 = repo.create_document(rec2)

    # Read & duplicate hash lookup
    assert repo.find_by_hash("hash_1")["file_name"] == "normalization.pdf"
    assert repo.find_by_hash("missing") is None
    assert repo.get_document(id1)["summary"] == "Normalization organizes relational tables cleanly."
    assert repo.get_document("not-an-object-id") is None

    # List sorted newest first
    all_docs = repo.list_documents()
    assert [d["file_name"] for d in all_docs] == ["neural_nets.pdf", "normalization.pdf"]

    # Search with results vs no results
    hits = repo.search_documents(query="normalization")
    assert len(hits) == 1 and hits[0]["file_name"] == "normalization.pdf"

    topic_hits = repo.search_documents(topic="Machine Learning & AI")
    assert len(topic_hits) == 1 and topic_hits[0]["file_name"] == "neural_nets.pdf"

    assert repo.search_documents(query="quantum_teleportation_xyz") == []

    # Update & Delete
    assert repo.update_document(id1, {"summary": "Updated summary.", "notes": "Exam unit 2"}) is True
    assert repo.get_document(id1)["summary"] == "Updated summary."
    assert repo.update_document(id1, {"_id": "ignored"}) is False

    stats = repo.get_stats()
    assert stats["total_documents"] == 2
    assert stats["total_pages"] == 15

    assert repo.delete_document(id2) is True
    assert repo.get_document(id2) is None
    assert len(repo.list_documents()) == 1


def test_missing_or_placeholder_uri_raises_safe_error():
    empty_settings = Settings(
        mongodb_uri="",
        mongodb_db_name="smart_pdf_vault",
        mongodb_collection_name="documents",
        max_pdf_size_mb=20,
        upload_dir=Path("storage/uploads"),
    )
    with pytest.raises(DatabaseError, match="not configured"):
        create_mongo_client(empty_settings)

    placeholder_settings = Settings(
        mongodb_uri="mongodb+srv://<username>:<password>@<cluster-url>/",
        mongodb_db_name="smart_pdf_vault",
        mongodb_collection_name="documents",
        max_pdf_size_mb=20,
        upload_dir=Path("storage/uploads"),
    )
    with pytest.raises(DatabaseError, match="template placeholders"):
        create_mongo_client(placeholder_settings)
