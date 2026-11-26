"""MongoDB Atlas connectivity, indexing, search, and CRUD operations."""

from datetime import datetime, timezone
import re
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
import certifi
from pymongo import ASCENDING, DESCENDING, MongoClient, TEXT
from pymongo.collection import Collection
from pymongo.errors import ConfigurationError, PyMongoError

from src.config import Settings, get_settings

ALLOWED_UPDATE_FIELDS = frozenset(
    {"summary", "keywords", "topics", "status", "notes", "last_analyzed_at"}
)


class DatabaseError(Exception):
    """Safe database exception that never exposes connection secrets."""


def _validate_mongodb_uri(uri: str) -> None:
    """Ensure MONGODB_URI is present and not still an unedited template placeholder."""
    cleaned = (uri or "").strip()
    if not cleaned:
        raise DatabaseError(
            "MongoDB is not configured yet. Please add your MONGODB_URI to the .env file."
        )
    if "<username>" in cleaned or "<password>" in cleaned or "<cluster-url>" in cleaned:
        raise DatabaseError(
            "Your .env file still has template placeholders (<username>/<password>). "
            "Please replace them with your real MongoDB Atlas connection string."
        )
    if not (cleaned.startswith("mongodb://") or cleaned.startswith("mongodb+srv://")):
        raise DatabaseError(
            "MONGODB_URI must start with 'mongodb://' or 'mongodb+srv://'."
        )


def create_mongo_client(settings: Settings) -> MongoClient:
    """Create a configured PyMongo client using settings from .env."""
    _validate_mongodb_uri(settings.mongodb_uri)
    uri = settings.mongodb_uri
    client_kwargs: dict[str, Any] = {
        "serverSelectionTimeoutMS": 8000,
        "connectTimeoutMS": 8000,
    }
    if uri.startswith("mongodb+srv://") or "tls=true" in uri.lower() or "ssl=true" in uri.lower():
        client_kwargs["tlsCAFile"] = certifi.where()

    try:
        return MongoClient(uri, **client_kwargs)
    except ConfigurationError as exc:
        err_text = str(exc).lower()
        if "nameserver" in err_text or "dns" in err_text or "timed out" in err_text:
            raise DatabaseError(
                "Could not reach MongoDB Atlas (DNS/network lookup failed). "
                "Please check your internet connection and try again."
            ) from exc
        raise DatabaseError(
            "The MongoDB connection string format looks invalid. "
            "Please double-check MONGODB_URI in your .env file."
        ) from exc
    except Exception as exc:
        raise DatabaseError("Unable to initialize the MongoDB client.") from exc


def build_document_record(
    file_name: str,
    stored_file_name: str,
    file_path: str,
    file_size_bytes: int,
    file_hash: str,
    page_count: int,
    char_count: int,
    word_count: int,
    extracted_text: str,
    summary: str,
    keywords: list[str],
    topics: list[str],
    status: str,
    pdf_metadata: dict[str, str] | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Build a clean MongoDB document dictionary matching the vault schema."""
    now = datetime.now(timezone.utc)
    return {
        "file_name": file_name,
        "stored_file_name": stored_file_name,
        "file_path": file_path,
        "file_size_bytes": file_size_bytes,
        "file_hash": file_hash,
        "upload_date": now,
        "last_analyzed_at": now,
        "page_count": page_count,
        "char_count": char_count,
        "word_count": word_count,
        "extracted_text": extracted_text,
        "summary": summary,
        "keywords": list(keywords),
        "topics": list(topics),
        "status": status,
        "pdf_metadata": dict(pdf_metadata or {}),
        "notes": notes,
    }


def ensure_indexes(collection: Collection) -> None:
    """Create text and field indexes on the documents collection for fast search."""
    collection.create_index(
        [
            ("file_name", TEXT),
            ("summary", TEXT),
            ("keywords", TEXT),
            ("topics", TEXT),
            ("extracted_text", TEXT),
        ],
        name="documents_text_search",
        default_language="english",
    )
    collection.create_index([("upload_date", DESCENDING)], name="idx_upload_date_desc")
    collection.create_index([("keywords", ASCENDING)], name="idx_keywords")
    collection.create_index([("topics", ASCENDING)], name="idx_topics")
    collection.create_index([("file_hash", ASCENDING)], name="idx_file_hash")


class DocumentRepository:
    """Handles all Create, Read, Update, Delete, and Search operations."""

    def __init__(self, collection: Collection):
        self.collection = collection

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> "DocumentRepository":
        """Connect to MongoDB Atlas using .env settings and ensure indexes exist."""
        active_settings = settings or get_settings()
        client = create_mongo_client(active_settings)
        try:
            client.admin.command("ping")
            db = client[active_settings.mongodb_db_name]
            collection = db[active_settings.mongodb_collection_name]
            ensure_indexes(collection)
            return cls(collection)
        except PyMongoError as exc:
            client.close()
            err_text = str(exc).lower()
            if "bad auth" in err_text or "authentication failed" in err_text:
                raise DatabaseError(
                    "MongoDB Atlas authentication failed. Check the Database User username "
                    "and password in .env (make sure there are no < > brackets around the "
                    "password, and use a simple letters-and-numbers password)."
                ) from exc
            if "tlsv1_alert_internal_error" in err_text or "ssl handshake failed" in err_text:
                raise DatabaseError(
                    "MongoDB Atlas rejected the secure connection. Most often this means "
                    "your current IP address is not allowed under Atlas → Security → Network Access "
                    "(add 0.0.0.0/0) or the free cluster is paused."
                ) from exc
            raise DatabaseError(
                "Could not reach MongoDB Atlas. Check your internet connection, "
                "database username/password, and Network Access IP whitelist."
            ) from exc

    @staticmethod
    def _parse_object_id(doc_id: str) -> ObjectId | None:
        try:
            return ObjectId(doc_id)
        except (InvalidId, TypeError):
            return None

    def find_by_hash(self, file_hash: str) -> dict[str, Any] | None:
        """Find an existing document with the same SHA-256 file fingerprint."""
        try:
            return self.collection.find_one({"file_hash": file_hash})
        except PyMongoError as exc:
            raise DatabaseError("Failed to check for duplicate documents in MongoDB.") from exc

    def create_document(self, record: dict[str, Any]) -> str:
        """Insert a new analyzed PDF document and return its string ID."""
        try:
            result = self.collection.insert_one(record)
            return str(result.inserted_id)
        except PyMongoError as exc:
            raise DatabaseError("Failed to save the document to MongoDB.") from exc

    def get_document(self, doc_id: str) -> dict[str, Any] | None:
        """Fetch one document by its string ObjectId."""
        oid = self._parse_object_id(doc_id)
        if oid is None:
            return None
        try:
            return self.collection.find_one({"_id": oid})
        except PyMongoError as exc:
            raise DatabaseError("Failed to load document details from MongoDB.") from exc

    def list_documents(self, limit: int = 200) -> list[dict[str, Any]]:
        """List stored documents sorted from newest upload to oldest."""
        try:
            cursor = self.collection.find().sort("upload_date", DESCENDING).limit(limit)
            return list(cursor)
        except PyMongoError as exc:
            raise DatabaseError("Failed to load the document collection from MongoDB.") from exc

    def update_document(self, doc_id: str, updates: dict[str, Any]) -> bool:
        """Update editable analysis or status fields on an existing document."""
        oid = self._parse_object_id(doc_id)
        if oid is None:
            return False

        clean_updates = {k: v for k, v in updates.items() if k in ALLOWED_UPDATE_FIELDS}
        if not clean_updates:
            return False

        try:
            result = self.collection.update_one({"_id": oid}, {"$set": clean_updates})
            return result.matched_count > 0
        except PyMongoError as exc:
            raise DatabaseError("Failed to update the document in MongoDB.") from exc

    def delete_document(self, doc_id: str) -> bool:
        """Delete a document record from MongoDB by its string ID."""
        oid = self._parse_object_id(doc_id)
        if oid is None:
            return False
        try:
            result = self.collection.delete_one({"_id": oid})
            return result.deleted_count > 0
        except PyMongoError as exc:
            raise DatabaseError("Failed to delete the document from MongoDB.") from exc

    def search_documents(
        self,
        query: str = "",
        topic: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Search across keywords, topics, filenames, summaries, and extracted text."""
        terms = [t for t in re.split(r"\s+", (query or "").strip()) if t]
        mongo_filter: dict[str, Any] = {}

        conditions: list[dict[str, Any]] = []
        if topic and topic != "All Topics":
            conditions.append({"topics": topic})

        for term in terms:
            escaped = re.escape(term)
            regex_filter = {"$regex": escaped, "$options": "i"}
            conditions.append(
                {
                    "$or": [
                        {"file_name": regex_filter},
                        {"keywords": regex_filter},
                        {"topics": regex_filter},
                        {"summary": regex_filter},
                        {"extracted_text": regex_filter},
                    ]
                }
            )

        if len(conditions) == 1:
            mongo_filter = conditions[0]
        elif len(conditions) > 1:
            mongo_filter = {"$and": conditions}

        try:
            matches = list(
                self.collection.find(mongo_filter).sort("upload_date", DESCENDING).limit(limit)
            )
        except PyMongoError as exc:
            raise DatabaseError("Search query failed while talking to MongoDB.") from exc

        if not terms:
            return matches

        # Rank matches so hits in title, topics, and keywords appear before body-only hits
        def _relevance_score(doc: dict[str, Any]) -> tuple[int, Any]:
            score = 0
            title = (doc.get("file_name") or "").lower()
            keywords_text = " ".join(doc.get("keywords") or []).lower()
            topics_text = " ".join(doc.get("topics") or []).lower()
            summary_text = (doc.get("summary") or "").lower()

            for term in terms:
                low = term.lower()
                if low in topics_text:
                    score += 5
                if low in keywords_text:
                    score += 4
                if low in title:
                    score += 3
                if low in summary_text:
                    score += 2
            return (score, doc.get("upload_date") or datetime.min.replace(tzinfo=timezone.utc))

        matches.sort(key=_relevance_score, reverse=True)
        return matches

    def get_all_topics(self) -> list[str]:
        """Return a sorted list of all unique topics across stored documents."""
        docs = self.list_documents(limit=500)
        topic_set: set[str] = set()
        for doc in docs:
            for topic in doc.get("topics") or []:
                if isinstance(topic, str) and topic.strip():
                    topic_set.add(topic.strip())
        return sorted(topic_set)

    def get_stats(self) -> dict[str, int]:
        """Compute simple dashboard statistics across the collection."""
        docs = self.list_documents(limit=1000)
        total_pages = sum(int(doc.get("page_count") or 0) for doc in docs)
        processed_count = sum(1 for doc in docs if doc.get("status") == "processed")
        low_text_count = sum(1 for doc in docs if doc.get("status") == "low_text")
        return {
            "total_documents": len(docs),
            "total_pages": total_pages,
            "processed_count": processed_count,
            "low_text_count": low_text_count,
        }
