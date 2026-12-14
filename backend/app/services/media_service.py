from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Tuple

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings

# Mapping from canonical lower-case extension to standard MIME type
ALLOWED_IMAGE_TYPES: dict[str, str] = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

# Accepted Content-Type headers
ALLOWED_MIME_TYPES: set[str] = {
    "image/jpeg",
    "image/jpg",
    "image/pjpeg",
    "image/png",
    "image/x-png",
    "image/webp",
}


def _validate_magic_bytes(content: bytes) -> str:
    """Validate image magic bytes/binary headers to ensure file is a valid image.

    Returns the canonical extension (e.g. '.jpg', '.png', '.webp').
    Raises HTTPException(400) if bytes do not match a supported image format.
    """
    if len(content) < 12:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image file: File is empty or too small to be a valid image",
        )

    # 1. JPEG: Starts with 0xFF 0xD8 0xFF
    if content.startswith(b"\xff\xd8\xff"):
        # Valid JPEGs must conclude with the EOI marker 0xFF 0xD9
        # Allow trailing whitespace/padding bytes if present
        trimmed = content.rstrip(b"\x00\r\n ")
        if not trimmed.endswith(b"\xff\xd9"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or corrupted JPEG image: Missing end-of-image marker",
            )
        return ".jpg"

    # 2. PNG: 8-byte signature: 0x89 'P' 'N' 'G' 0x0D 0x0A 0x1A 0x0A
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        # Basic structural check: first chunk must be IHDR (starts at byte 12)
        if len(content) < 24 or content[12:16] != b"IHDR":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or corrupted PNG image: Missing IHDR chunk header",
            )
        return ".png"

    # 3. WEBP: RIFF....WEBP
    if content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        # Check standard VP8/VP8L/VP8X chunk header at offset 12..16
        if len(content) < 16 or content[12:16] not in (b"VP8 ", b"VP8L", b"VP8X"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or corrupted WEBP image: Missing VP8 chunk header",
            )
        return ".webp"

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Invalid or corrupted image: File binary header does not match JPEG, PNG, or WEBP",
    )


def validate_image_upload(file: UploadFile, content: bytes) -> tuple[str, str]:
    """Perform comprehensive image validation:
    1. Size limit check (<= 5 MB)
    2. Extension check
    3. Content-Type header check
    4. Binary signature/magic bytes check

    Returns tuple of (canonical_extension, canonical_mime_type).
    """
    # 1. Enforce size limit
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty",
        )

    if len(content) > settings.MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)} MB",
        )

    # 2. Extension check from original filename
    filename = file.filename or ""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension '{ext}'. Allowed extensions: .jpg, .jpeg, .png, .webp",
        )

    # 3. MIME type header check
    content_type = (file.content_type or "").lower()
    if content_type and content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported Content-Type '{content_type}'. Allowed types: image/jpeg, image/png, image/webp",
        )

    # 4. Binary magic bytes & integrity check
    detected_ext = _validate_magic_bytes(content)

    # Ensure declared extension is compatible with binary content
    if detected_ext == ".jpg" and ext not in (".jpg", ".jpeg"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File extension '{ext}' does not match detected image format (JPEG)",
        )
    if detected_ext == ".png" and ext != ".png":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File extension '{ext}' does not match detected image format (PNG)",
        )
    if detected_ext == ".webp" and ext != ".webp":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File extension '{ext}' does not match detected image format (WEBP)",
        )

    canonical_mime = ALLOWED_IMAGE_TYPES[ext]
    return ext, canonical_mime


def get_incidents_upload_dir() -> Path:
    """Resolve and ensure the dedicated incidents upload directory exists."""
    upload_root = Path(settings.UPLOAD_DIR).resolve()
    incidents_dir = upload_root / "incidents"
    incidents_dir.mkdir(parents=True, exist_ok=True)
    return incidents_dir


def save_media_file(content: bytes, extension: str) -> tuple[str, Path]:
    """Store image bytes with a safe randomized UUID filename on the filesystem.

    Returns:
        (file_url, absolute_filesystem_path)
    """
    target_dir = get_incidents_upload_dir()
    unique_filename = f"{uuid.uuid4().hex}{extension}"
    target_path = target_dir / unique_filename

    try:
        with open(target_path, "wb") as f:
            f.write(content)
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to persist file to storage: {str(exc)}",
        ) from exc

    file_url = f"{settings.UPLOAD_URL_PREFIX}/incidents/{unique_filename}"
    return file_url, target_path


def remove_media_file(path: Path) -> None:
    """Best-effort cleanup of an uploaded file if a downstream error occurs."""
    try:
        if path.exists() and path.is_file():
            path.unlink()
    except Exception:
        pass
