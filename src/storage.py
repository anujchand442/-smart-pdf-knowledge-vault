"""Local file storage helpers for uploaded PDF files."""

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import re
import uuid

from src.config import PROJECT_ROOT


@dataclass(frozen=True)
class StoredFileInfo:
    """Metadata describing a PDF file saved on disk."""

    original_file_name: str
    stored_file_name: str
    relative_path: str
    absolute_path: Path
    file_size_bytes: int
    file_hash: str


def sanitize_filename(filename: str) -> str:
    """Clean an uploaded filename so it is safe to save on disk."""
    # Keep only the final filename component to block path-traversal tricks
    base_name = Path(filename.replace("\\", "/")).name.strip()
    if not base_name:
        base_name = "document.pdf"

    # Replace unsafe characters with underscores while preserving dots, hyphens, and letters
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base_name).strip("._")
    if not cleaned:
        cleaned = "document"

    if not cleaned.lower().endswith(".pdf"):
        cleaned = f"{cleaned}.pdf"

    # Keep filename length reasonable for Windows path limits
    if len(cleaned) > 120:
        stem = Path(cleaned).stem[:110]
        cleaned = f"{stem}.pdf"

    return cleaned


def compute_file_hash(file_bytes: bytes) -> str:
    """Return a SHA-256 fingerprint of the PDF bytes to detect duplicate uploads."""
    return hashlib.sha256(file_bytes).hexdigest()


def resolve_stored_path(file_path: str | Path, upload_dir: Path) -> Path:
    """Resolve a stored file path safely inside upload_dir."""
    base_dir = upload_dir.resolve()
    candidate = Path(file_path)
    if not candidate.is_absolute():
        # Support both project-relative paths (e.g. storage/uploads/x.pdf) and filenames
        project_candidate = (PROJECT_ROOT / candidate).resolve()
        if project_candidate.is_relative_to(base_dir):
            return project_candidate
        candidate = base_dir / candidate.name

    resolved = candidate.resolve()
    if not resolved.is_relative_to(base_dir):
        raise ValueError("Access to files outside the upload directory is not allowed.")
    return resolved


def save_pdf_bytes(
    file_bytes: bytes,
    original_filename: str,
    upload_dir: Path,
) -> StoredFileInfo:
    """Save PDF bytes to upload_dir with a unique safe filename."""
    upload_dir.mkdir(parents=True, exist_ok=True)

    safe_name = sanitize_filename(original_filename)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    unique_tag = uuid.uuid4().hex[:8]
    stored_name = f"{timestamp}_{unique_tag}_{safe_name}"

    destination = (upload_dir / stored_name).resolve()
    destination.write_bytes(file_bytes)

    try:
        relative_path = destination.relative_to(PROJECT_ROOT.resolve()).as_posix()
    except ValueError:
        # When tests pass a temporary directory outside PROJECT_ROOT, store POSIX path
        relative_path = destination.as_posix()

    return StoredFileInfo(
        original_file_name=Path(original_filename.replace("\\", "/")).name or safe_name,
        stored_file_name=stored_name,
        relative_path=relative_path,
        absolute_path=destination,
        file_size_bytes=len(file_bytes),
        file_hash=compute_file_hash(file_bytes),
    )


def read_pdf_bytes(file_path: str | Path, upload_dir: Path) -> bytes:
    """Read stored PDF bytes safely from upload_dir."""
    resolved = resolve_stored_path(file_path, upload_dir)
    if not resolved.is_file():
        raise FileNotFoundError("The original PDF file could not be found on disk.")
    return resolved.read_bytes()


def delete_stored_pdf(file_path: str | Path, upload_dir: Path) -> bool:
    """Delete a stored PDF file if it exists inside upload_dir."""
    resolved = resolve_stored_path(file_path, upload_dir)
    if resolved.is_file():
        resolved.unlink()
        return True
    return False
