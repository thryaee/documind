"""Local filesystem storage service.

Kept deliberately behind a small interface so it can later be swapped for S3
or another object store. Stored filenames are server generated (uuid4 hex)
which removes any path traversal surface; original filenames are only ever
kept as metadata.
"""

import os
import re
import uuid

from fastapi import HTTPException, status

from app.core.config import settings

_SAFE_NAME = re.compile(r"^[0-9a-f]{32}\.pdf$")


def storage_root() -> str:
    return os.path.abspath(settings.STORAGE_DIR)


def ensure_storage_dir() -> None:
    os.makedirs(storage_root(), exist_ok=True)


def validate_pdf(data: bytes) -> None:
    # Content based validation: a real PDF starts with %PDF-
    if not data or not data[:5] == b"%PDF-":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "File is not a valid PDF")
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            f"File exceeds the {settings.MAX_UPLOAD_MB} MB limit",
        )
    if len(data) < 50:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "File is not a valid PDF")


def save_bytes(data: bytes) -> str:
    ensure_storage_dir()
    stored_name = f"{uuid.uuid4().hex}.pdf"
    with open(os.path.join(storage_root(), stored_name), "wb") as fh:
        fh.write(data)
    return stored_name


def stored_path(stored_filename: str) -> str:
    if not _SAFE_NAME.match(stored_filename or ""):
        raise ValueError("Invalid stored filename")
    return os.path.join(storage_root(), stored_filename)


def remove_stored(stored_filename: str) -> None:
    try:
        path = stored_path(stored_filename)
    except ValueError:
        return
    try:
        os.remove(path)
    except OSError:
        pass
