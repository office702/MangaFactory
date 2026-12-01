"""Post-processing: background removal for characters/items, sizing for game CGs."""
from __future__ import annotations

import logging

from PIL import Image, ImageFilter, ImageOps

from .images import open_image, to_bytes

log = logging.getLogger("studio")


def _rembg(data: bytes) -> bytes | None:
    try:
        from rembg import remove  # optional dependency: uv sync --extra matting
    except ImportError:
        return None
    try:
        return remove(data)
    except Exception:  # model download / runtime failure -> fall back
        log.exception("rembg failed, falling back to flat-background keying")
        return None


def _flat_key(img: Image.Image, low: int = 18, high: int = 60) -> Image.Image:
    """Key out a flat studio background sampled from the corners, with a soft edge."""
    rgb = img.convert("RGB")
    w, h = rgb.size
    samples = [rgb.getpixel(p) for p in ((2, 2), (w - 3, 2), (2, h - 3), (w - 3, h - 3))]
    bg = tuple(sorted(s[i] for s in samples)[len(samples) // 2] for i in range(3))
    px = rgb.load()
    alpha = Image.new("L", (w, h))
    ap = alpha.load()
    span = max(1, high - low)
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            d = abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2])
            ap[x, y] = 0 if d <= low else 255 if d >= high else int((d - low) * 255 / span)
    alpha = alpha.filter(ImageFilter.MedianFilter(3))
    out = rgb.convert("RGBA")
    out.putalpha(alpha)
    return out


def remove_background(data: bytes) -> bytes:
    """Return a PNG with alpha. Uses rembg when installed, else flat-background keying."""
    cut = _rembg(data)
    if cut:
        return cut
    img = open_image(data)
    # Keying is O(pixels) in pure Python; work on a reduced copy for big images, then upscale the mask.
    if img.width * img.height > 1_200_000:
        small = img.copy()
        small.thumbnail((1100, 1100))
        mask = _flat_key(small).getchannel("A").resize(img.size, Image.BILINEAR)
        out = img.convert("RGBA")
        out.putalpha(mask)
        return to_bytes(out, "PNG")
    return to_bytes(_flat_key(img), "PNG")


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
