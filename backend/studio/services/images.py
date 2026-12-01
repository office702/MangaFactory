"""Image file helpers shared by importers, providers and post-processing."""
from __future__ import annotations

import hashlib
import io
from pathlib import Path

from django.core.files.base import ContentFile
from PIL import Image, ImageOps

THUMB_SIZE = (480, 480)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def open_image(data: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(data))
    img.load()
    return ImageOps.exif_transpose(img)


def to_bytes(img: Image.Image, fmt: str = "PNG", **kwargs) -> bytes:
    buf = io.BytesIO()
    if fmt.upper() in ("JPEG", "JPG") and img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    img.save(buf, format=fmt, **kwargs)
    return buf.getvalue()


def make_thumbnail(data: bytes) -> bytes:
    img = open_image(data)
    img.thumbnail(THUMB_SIZE)
    if img.mode in ("RGBA", "LA", "P"):
        return to_bytes(img.convert("RGBA"), "WEBP", quality=80)
    return to_bytes(img.convert("RGB"), "WEBP", quality=80)


def save_image_field(field, data: bytes, name: str) -> None:
    """Save raw bytes into a FieldFile without saving the model."""
    field.save(name, ContentFile(data), save=False)


def read_field(field) -> bytes | None:
    if not field:
        return None
    field.open("rb")
    try:
        return field.read()
    finally:
        field.close()


def field_path(field) -> str:
    try:
        return field.path if field else ""
    except (ValueError, NotImplementedError):
        return ""


def safe_stem(text: str, limit: int = 40) -> str:
    keep = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in text)
    return keep.strip("-")[:limit] or "img"


def suffix_of(path: str | Path) -> str:
    return Path(path).suffix.lower() or ".png"
