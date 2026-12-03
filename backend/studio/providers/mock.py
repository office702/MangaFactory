"""Mock provider: draws a labelled placeholder so the whole workflow can run without any API.

The picture shows the prompt, the numbered reference thumbnails and the layout safe
zones, which makes it easy to check that prompt assembly and reference selection are
right before paying for real generations.
"""
from __future__ import annotations

import hashlib
import random
import textwrap
import time
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from ..services.images import open_image, to_bytes
from .base import Capabilities, ImageProvider, ImageResult, ProviderError, RefImage, Region

FONT_CANDIDATES = [
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
]


@lru_cache(maxsize=8)
def font(size: int):
    for path in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def _palette(seed_text: str):
    h = hashlib.md5(seed_text.encode("utf-8")).digest()
    base = (60 + h[0] % 120, 70 + h[1] % 120, 90 + h[2] % 120)
    return base, tuple(min(255, c + 60) for c in base)


def _wrap(text: str, width: int) -> list[str]:
    lines = []
    for para in text.splitlines():
        lines.extend(textwrap.wrap(para, width=width) or [""])
    return lines


class MockProvider(ImageProvider):
    name = "mock"
    label = "Mock（本地占位图）"
    external = False
    capabilities = Capabilities(max_references=8, supports_edit=True, supports_mask=True, supports_negative_prompt=True)

    def __init__(self, delay: float = 0.4):
        self.delay = delay

    def _maybe_fail(self, params: dict | None):
        params = params or {}
        index = params.get("_candidate_index")
        attempt = params.get("_attempt", 1)
        if index is not None and index in params.get("mock_fail_indices", []):
            if attempt <= params.get("mock_fail_attempts", 99):
                raise ProviderError(f"mock failure for candidate {index} (attempt {attempt})")

    def generate_image(self, prompt, references, *, width, height, aspect_ratio, negative_prompt="", seed=None, params=None):
        time.sleep(self.delay)
        self._maybe_fail(params)
        params = params or {}
        if params.get("_subject"):
            from .mock_art import draw_subject

            img = draw_subject(params["_subject"], width, height, params.get("studio_background"))
            if not params.get("studio_background"):
                self._badge(img, "MOCK 占位")
            return ImageResult(data=to_bytes(img, "PNG"), meta={"provider": self.name, "seed": seed})
        rnd = random.Random(seed if seed is not None else prompt)
        studio_bg = params.get("studio_background")  # "gray" | "white" for transparent assets
        if studio_bg:
            bg = (128, 128, 128) if studio_bg == "gray" else (255, 255, 255)
            img = Image.new("RGB", (width, height), bg)
        else:
            c1, c2 = _palette(prompt + str(rnd.random()))
            img = Image.new("RGB", (width, height), c1)
            draw = ImageDraw.Draw(img)
            for y in range(height):
                t = y / max(1, height - 1)
                draw.line([(0, y), (width, y)], fill=tuple(int(c1[i] * (1 - t) + c2[i] * t) for i in range(3)))
        draw = ImageDraw.Draw(img)

        if studio_bg:
            # A solid "subject" in the middle so the matting step has something to cut out.
            cx, cy = width // 2, height // 2
            sw, sh = int(width * 0.36), int(height * 0.72)
            subject = tuple(rnd.randint(40, 200) for _ in range(3))
            draw.rounded_rectangle([cx - sw // 2, cy - sh // 2, cx + sw // 2, cy + sh // 2], radius=40, fill=subject)
        else:
            layout = params.get("layout") or {}
            if layout:
                lw, lh = int(width * layout.get("left_top_clear_w", 0)), int(height * layout.get("left_top_clear_h", 0))
                rq = int(width * layout.get("right_quiet", 0))
                draw.rectangle([0, 0, lw, lh], outline=(255, 230, 120), width=3)
                draw.text((10, 8), "监护叠加区（保持简洁）", font=font(18), fill=(255, 230, 120))
                draw.rectangle([width - rq, 0, width - 1, height - 1], outline=(150, 220, 255), width=3)
                draw.text((width - rq + 10, 8), "答题栏遮挡区", font=font(18), fill=(150, 220, 255))

        self._draw_refs(img, references)
        self._draw_caption(img, f"MOCK · {params.get('_label', '')}".strip(" ·"), prompt)
        return ImageResult(data=to_bytes(img, "PNG"), meta={"provider": self.name, "seed": seed})

    def edit_image(self, base, prompt, references, *, regions=None, seed=None, params=None):
        time.sleep(self.delay)
        self._maybe_fail(params)
        params = params or {}
        img = open_image(base.data).convert("RGB")
        if params.get("_extract"):
            return ImageResult(data=to_bytes(self._mock_extract(img, params), "PNG"), meta={"provider": self.name, "seed": seed})
        if params.get("_subject"):  # pose / state variant: draw the variant itself
            from .mock_art import draw_subject

            img = draw_subject(params["_subject"], img.width, img.height, params.get("studio_background"))
            if not params.get("studio_background"):
                self._badge(img, "MOCK 占位")
            return ImageResult(data=to_bytes(img, "PNG"), meta={"provider": self.name, "seed": seed})
        if params.get("_collage") and not regions:
            # Stand-in for "make the collage photographic": soften seams and mark it as mock output.
            from PIL import ImageEnhance, ImageFilter

            img = ImageEnhance.Contrast(img.filter(ImageFilter.GaussianBlur(0.8))).enhance(1.05)
            self._badge(img, "MOCK 重绘：接入真实模型后此处为写实照片")
            return ImageResult(data=to_bytes(img, "PNG"), meta={"provider": self.name, "seed": seed})
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        w, h = img.size
        rnd = random.Random(seed if seed is not None else prompt)
        for r in regions or [Region(0, 0, 1, 1)]:
            box = [int(r.x * w), int(r.y * h), int((r.x + r.w) * w), int((r.y + r.h) * h)]
            tint = (rnd.randint(80, 255), rnd.randint(80, 255), rnd.randint(80, 255), 110)
            draw.rectangle(box, fill=tint, outline=(255, 255, 255, 255), width=4)
            if r.note:
                draw.text((box[0] + 8, box[1] + 6), f"已修改：{r.note}"[:40], font=font(20), fill=(255, 255, 255, 255))
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        self._draw_caption(img, "MOCK EDIT", prompt)
        return ImageResult(data=to_bytes(img, "PNG"), meta={"provider": self.name, "seed": seed})

    def _mock_extract(self, img: Image.Image, params: dict) -> Image.Image:
        """Stand-in for "lift this person / item out of the picture": crop the box onto a studio backdrop.

        A real model redraws the subject whole (legs, hands, hidden torso); the mock can only cut out what is visible.
        """
        ex = params["_extract"]
        box = ex.get("box")
        if ex.get("asset_type") == "scene" or not box:
            out = img.copy()
            self._badge(out, "MOCK：真实模型会去掉人物并补全背景")
            return out
        w, h = img.size
        inset = max(3, w // 300) + 1  # skip the red outline drawn on the source
        crop = img.crop((int(box["x"] * w) + inset, int(box["y"] * h) + inset,
                         int((box["x"] + box["w"]) * w) - inset, int((box["y"] + box["h"]) * h) - inset))
        tw, th = int(params.get("width", 900)), int(params.get("height", 1200))
        bg = (236, 236, 236) if params.get("studio_background") == "white" else (128, 128, 128)
        out = Image.new("RGB", (tw, th), bg)
        scale = min(tw * 0.9 / crop.width, th * 0.86 / crop.height)
        crop = crop.resize((max(1, int(crop.width * scale)), max(1, int(crop.height * scale))), Image.LANCZOS)
        out.paste(crop, ((tw - crop.width) // 2, int(th * 0.06)))
        self._badge(out, "MOCK 提取：真实模型会补全被截断的身体")
        return out

    # --- drawing helpers ---
    def _badge(self, img: Image.Image, text: str):
        w, h = img.size
        draw = ImageDraw.Draw(img)
        f = font(max(14, w // 60))
        tw = draw.textlength(text, font=f)
        draw.rectangle([w - tw - 24, h - f.size - 18, w - 6, h - 6], fill=(0, 0, 0))
        draw.text((w - tw - 15, h - f.size - 13), text, font=f, fill=(255, 220, 90))

    def _draw_refs(self, img: Image.Image, refs: list[RefImage]):
        if not refs:
            return
        w, h = img.size
        size = max(60, min(140, h // 6))
        x = 12
        y = h - size - 12
        draw = ImageDraw.Draw(img)
        for ref in refs[:8]:
            try:
                thumb = open_image(ref.data).convert("RGB")
                thumb.thumbnail((size, size))
            except Exception:
                thumb = Image.new("RGB", (size, size), (90, 90, 90))
            img.paste(thumb, (x, y + (size - thumb.height)))
            draw.rectangle([x, y + (size - thumb.height), x + thumb.width, y + size], outline=(255, 255, 255), width=2)
            draw.text((x + 4, y + (size - thumb.height) + 2), f"#{ref.index}", font=font(16), fill=(255, 255, 0))
            draw.text((x, y - 22), ref.label[:10], font=font(15), fill=(255, 255, 255))
            x += max(thumb.width, size // 2) + 14
            if x > w - size:
                break

    def _draw_caption(self, img: Image.Image, title: str, prompt: str):
        w, h = img.size
        draw = ImageDraw.Draw(img)
        fs = max(14, min(22, w // 70))
        lines = [title] + _wrap(prompt, max(20, int(w / (fs * 1.05))))[:5]
        box_h = int(len(lines) * fs * 1.35) + 16
        top = 10
        left = int(w * 0.18)
        right = int(w * 0.82)
        draw.rectangle([left, top, right, top + box_h], fill=(0, 0, 0))
        y = top + 8
        for i, line in enumerate(lines):
            draw.text((left + 10, y), line, font=font(fs + (4 if i == 0 else 0)), fill=(255, 255, 255) if i else (255, 210, 90))
            y += int(fs * 1.35) + (4 if i == 0 else 0)
