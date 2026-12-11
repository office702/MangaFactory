"""Post-processing: background removal for characters/items, sizing for game CGs."""
from __future__ import annotations

import logging
import threading

from PIL import Image, ImageChops, ImageFilter, ImageOps

from .images import open_image, to_bytes

log = logging.getLogger("studio")


_SESSION = None
_LOCK = threading.Lock()  # generation runs on several threads; load the model once and run one cut at a time


def _rembg_session():
    """One cached model session. The model is pinned: rembg's own default (bria-rmbg) is 1 GB and non-commercial."""
    global _SESSION
    if _SESSION is None:
        from django.conf import settings
        from rembg import new_session

        _SESSION = new_session(getattr(settings, "REMBG_MODEL", "isnet-general-use"))
    return _SESSION


def _rembg(data: bytes) -> bytes | None:
    from django.conf import settings

    if getattr(settings, "TESTING", False):  # tests use flat mock pictures; keep them off the 170 MB model
        return None
    try:
        from rembg import remove  # optional dependency: uv sync --extra matting
    except ImportError:
        return None
    try:
        with _LOCK:
            return remove(data, session=_rembg_session())
    except Exception:  # model download / runtime failure -> fall back
        log.exception("rembg failed, falling back to flat-background keying")
        return None


def _flat_key(img: Image.Image, low: int = 18, high: int = 60) -> Image.Image:
    """Key out a flat studio background sampled from the corners, with a soft edge (vectorised)."""
    rgb = img.convert("RGB")
    w, h = rgb.size
    samples = [rgb.getpixel(p) for p in ((2, 2), (w - 3, 2), (2, h - 3), (w - 3, h - 3))]
    bg = tuple(sorted(s[i] for s in samples)[len(samples) // 2] for i in range(3))
    diff = ImageChops.difference(rgb, Image.new("RGB", rgb.size, bg))
    r, g, b = diff.split()
    total = ImageChops.add(ImageChops.add(r, g), b)  # saturates at 255, far above `high`
    span = max(1, high - low)
    alpha = total.point(lambda v: 0 if v <= low else 255 if v >= high else int((v - low) * 255 / span))
    alpha = alpha.filter(ImageFilter.MedianFilter(3))
    out = rgb.convert("RGBA")
    out.putalpha(alpha)
    return out


def remove_background(data: bytes) -> bytes:
    """Return a PNG with alpha. Uses rembg when installed, else flat-background keying.

    A picture that already has real transparency (e.g. a cut-out delivered by an artist / another tool) is kept as is.
    """
    src = open_image(data)
    if src.mode in ("RGBA", "LA") or "transparency" in src.info:
        alpha = src.convert("RGBA").getchannel("A")
        if alpha.getextrema()[0] < 250:
            return to_bytes(src.convert("RGBA"), "PNG")
    cut = _rembg(data)
    if cut:
        return cut
    return to_bytes(_flat_key(open_image(data)), "PNG")


def fit_to_layout(data: bytes, width: int, height: int, fmt: str = "webp", mirror: bool = False) -> bytes:
    """Cover-crop to the game size and encode for shipping."""
    img = open_image(data).convert("RGB")
    img = ImageOps.fit(img, (width, height), Image.LANCZOS, centering=(0.5, 0.5))
    if mirror:
        img = ImageOps.mirror(img)
    if fmt.lower() == "webp":
        return to_bytes(img, "WEBP", quality=88, method=6)
    if fmt.lower() in ("jpg", "jpeg"):
        return to_bytes(img, "JPEG", quality=92)
    return to_bytes(img, "PNG")
