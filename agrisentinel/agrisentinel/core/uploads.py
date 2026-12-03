"""Secure image-upload validation (never trust the client's content-type)."""
from __future__ import annotations
import uuid

MAX_BYTES = 5 * 1024 * 1024
ALLOWED = {"image/jpeg": (".jpg", b"\xff\xd8\xff"),
           "image/png": (".png", b"\x89PNG\r\n\x1a\n")}


class UploadError(ValueError):
    pass


def validate_image(data: bytes, declared_type: str, max_bytes: int = MAX_BYTES) -> str:
    """Return a server-generated safe filename or raise UploadError."""
    if not data:
        raise UploadError("empty file")
    if len(data) > max_bytes:
        raise UploadError("file too large")
    if declared_type not in ALLOWED:
        raise UploadError("unsupported type")
    ext, magic = ALLOWED[declared_type]
    if not data.startswith(magic):
        raise UploadError("content does not match declared type")
    return f"{uuid.uuid4().hex}{ext}"      # original filename is never used
