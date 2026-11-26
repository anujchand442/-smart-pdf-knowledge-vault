"""Stage 1 verification tests for configuration and installed libraries."""

import importlib
from src.config import PROJECT_ROOT, get_settings


def test_settings_defaults_load():
    settings = get_settings()
    assert settings.mongodb_db_name == "smart_pdf_vault"
    assert settings.mongodb_collection_name == "documents"
    assert settings.max_pdf_size_mb == 20
    assert settings.max_pdf_size_bytes == 20 * 1024 * 1024
    assert settings.upload_dir == PROJECT_ROOT / "storage" / "uploads"


def test_required_packages_importable():
    for pkg in ("streamlit", "pymupdf", "pymongo", "dotenv", "certifi"):
        importlib.import_module(pkg)
