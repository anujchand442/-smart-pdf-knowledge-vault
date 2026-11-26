"""Application configuration loaded safely from environment variables."""

from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv

# Base directory of the project (one level above src/)
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Load variables from .env if the file exists (without overwriting system env vars)
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    """Typed container for application settings."""

    mongodb_uri: str
    mongodb_db_name: str
    mongodb_collection_name: str
    max_pdf_size_mb: int
    upload_dir: Path

    @property
    def max_pdf_size_bytes(self) -> int:
        """Return the maximum upload size converted to bytes."""
        return self.max_pdf_size_mb * 1024 * 1024


def _parse_positive_int(raw_value: str | None, default: int) -> int:
    """Safely parse a positive integer from text, falling back to default."""
    if raw_value is None:
        return default
    try:
        parsed = int(raw_value.strip())
        return parsed if parsed > 0 else default
    except ValueError:
        return default


def get_settings() -> Settings:
    """Read current environment variables and return a Settings object."""
    raw_upload_dir = os.getenv("UPLOAD_DIR", "storage/uploads").strip() or "storage/uploads"
    upload_path = Path(raw_upload_dir)
    if not upload_path.is_absolute():
        upload_path = PROJECT_ROOT / upload_path

    return Settings(
        mongodb_uri=os.getenv("MONGODB_URI", "").strip(),
        mongodb_db_name=os.getenv("MONGODB_DB_NAME", "smart_pdf_vault").strip() or "smart_pdf_vault",
        mongodb_collection_name=(
            os.getenv("MONGODB_COLLECTION_NAME", "documents").strip() or "documents"
        ),
        max_pdf_size_mb=_parse_positive_int(os.getenv("MAX_PDF_SIZE_MB"), default=20),
        upload_dir=upload_path,
    )
