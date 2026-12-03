"""Procedural stand-ins drawn by the mock provider: people in poses, patients in clinical states,
labelled instruments and simple rooms. They only need to be readable in a collage draft."""
from __future__ import annotations

from PIL import Image, ImageDraw

from .mock import font

SKIN = (226, 190, 160)
GLOVE = (245, 245, 240)
CAP_BLUE = (62, 112, 205)
MASK = (170, 215, 195)


def _outfit(category: str, label: str) -> dict:
    if category == "anesthesiologist":
        return {"body": (30, 96, 70), "cap": CAP_BLUE, "mask": True, "sleeves": "short"}
    if category == "surgeon":
        return {"body": (64, 140, 104), "cap": CAP_BLUE, "mask": True, "sleeves": "long"}
    if category == "nurse":
        if "巡回" in label:
            return {"body": (72, 112, 192), "cap": CAP_BLUE, "mask": True, "sleeves": "short"}
        if "ICU" in label:
            return {"body": (232, 172, 190), "cap": (250, 250, 250), "mask": True, "sleeves": "short"}
        return {"body": (64, 140, 104), "cap": CAP_BLUE, "mask": True, "sleeves": "long"}
    if category == "icu_doctor":
        return {"body": (244, 244, 244), "cap": None, "mask": True, "sleeves": "long", "inner": (150, 190, 230)}
    if category == "patient_gown":
        return {"body": (170, 200, 235), "cap": None, "mask": False, "sleeves": "long"}
    if category == "family":
        return {"body": (92, 82, 104), "cap": None, "mask": False, "sleeves": "long"}
    return {"body": (120, 120, 140), "cap": None, "mask": False, "sleeves": "long"}


def _tag(draw: ImageDraw.ImageDraw, cx: int, y: int, lines: list[str], size: int):
    f = font(size)
    widths = [draw.textlength(t, font=f) for t in lines]
    w = int(max(widths) + size)
    h = int(len(lines) * size * 1.35 + size * 0.4)
    draw.rounded_rectangle([cx - w // 2, y, cx + w // 2, y + h], radius=size // 3, fill=(255, 255, 255), outline=(30, 30, 30), width=2)
    for i, t in enumerate(lines):
        draw.text((cx - widths[i] / 2, y + size * 0.25 + i * size * 1.35), t, font=f, fill=(20, 20, 20))


def draw_person(img: Image.Image, subject: dict):
    W, H = img.size
    d = ImageDraw.Draw(img)
    u = H / 12.0
    cx = W // 2
    o = _outfit(subject.get("category", ""), subject.get("label", ""))
    pose = subject.get("pose") or "standing"
    lean = 0.9 * u if pose == "operating" else 0
    head = (cx + lean, 1.7 * u + (0.6 * u if pose == "operating" else 0))
    seated = pose == "seated"
    hip_y = 7.0 * u if not seated else 7.4 * u

    # legs
    if seated:
        d.rectangle([cx - 1.0 * u, hip_y, cx + 1.9 * u, hip_y + 0.9 * u], fill=(60, 70, 80))  # thighs
        d.rectangle([cx + 1.1 * u, hip_y + 0.6 * u, cx + 1.9 * u, 10.8 * u], fill=(60, 70, 80))  # shins
        d.rectangle([cx - 1.2 * u, hip_y + 1.0 * u, cx + 0.9 * u, hip_y + 1.3 * u], fill=(110, 110, 110))  # stool
        d.rectangle([cx - 0.2 * u, hip_y + 1.3 * u, cx + 0.1 * u, 11.2 * u], fill=(110, 110, 110))
    else:
        d.rectangle([cx - 1.0 * u, hip_y, cx - 0.15 * u, 11.3 * u], fill=o["body"] if o["sleeves"] == "long" else (60, 70, 80))
        d.rectangle([cx + 0.15 * u, hip_y, cx + 1.0 * u, 11.3 * u], fill=o["body"] if o["sleeves"] == "long" else (60, 70, 80))
        d.rectangle([cx - 1.1 * u, 11.2 * u, cx - 0.1 * u, 11.6 * u], fill=(40, 40, 40))
        d.rectangle([cx + 0.1 * u, 11.2 * u, cx + 1.1 * u, 11.6 * u], fill=(40, 40, 40))
    # torso (leans forward when operating)
    top = 2.7 * u + (0.5 * u if pose == "operating" else 0)
    torso = [(cx - 1.4 * u + lean, top), (cx + 1.4 * u + lean, top), (cx + 1.3 * u, hip_y + 0.3 * u), (cx - 1.3 * u, hip_y + 0.3 * u)]
    d.polygon(torso, fill=o["body"])
    if o.get("inner"):
        d.polygon([(cx - 0.4 * u + lean, top), (cx + 0.4 * u + lean, top), (cx, top + 2.0 * u)], fill=o["inner"])
    arm = o["body"] if o["sleeves"] == "long" else SKIN
    sh_y = top + 0.4 * u
    if pose == "operating":
        for dy in (0.0, 0.7 * u):
            d.rectangle([cx + lean, sh_y + 1.2 * u + dy, cx + lean + 3.3 * u, sh_y + 1.7 * u + dy], fill=arm)
            d.ellipse([cx + lean + 3.1 * u, sh_y + 1.05 * u + dy, cx + lean + 3.8 * u, sh_y + 1.85 * u + dy], fill=GLOVE)
    elif pose in ("chart", "seated"):
        board = [cx - 1.0 * u, sh_y + 1.6 * u, cx + 1.0 * u, sh_y + 3.4 * u] if pose == "chart" else [cx + 0.2 * u, hip_y - 0.9 * u, cx + 2.2 * u, hip_y + 0.1 * u]
        d.rectangle(board, fill=(30, 50, 110))
        d.rectangle([board[0] + 0.15 * u, board[1] + 0.2 * u, board[2] - 0.15 * u, board[3] - 0.1 * u], fill=(250, 250, 250))
        for side in (-1, 1):
            d.rectangle([cx + side * 1.4 * u - 0.25 * u, sh_y, cx + side * 1.4 * u + 0.25 * u, sh_y + 2.2 * u], fill=arm)
        d.ellipse([board[0] - 0.3 * u, board[1] + 0.6 * u, board[0] + 0.3 * u, board[1] + 1.2 * u], fill=GLOVE)
        d.ellipse([board[2] - 0.3 * u, board[1] + 0.6 * u, board[2] + 0.3 * u, board[1] + 1.2 * u], fill=GLOVE)
    elif pose == "talking":
        d.rectangle([cx - 1.65 * u, sh_y, cx - 1.15 * u, sh_y + 3.4 * u], fill=arm)
        d.polygon([(cx + 1.2 * u, sh_y), (cx + 1.7 * u, sh_y), (cx + 2.9 * u, sh_y - 1.0 * u), (cx + 2.5 * u, sh_y - 1.3 * u)], fill=arm)
        d.ellipse([cx + 2.4 * u, sh_y - 1.6 * u, cx + 3.1 * u, sh_y - 0.9 * u], fill=GLOVE)
    else:
        for side in (-1, 1):
            d.rectangle([cx + side * 1.45 * u - 0.25 * u, sh_y, cx + side * 1.45 * u + 0.25 * u, sh_y + 3.4 * u], fill=arm)
            d.ellipse([cx + side * 1.45 * u - 0.33 * u, sh_y + 3.3 * u, cx + side * 1.45 * u + 0.33 * u, sh_y + 3.9 * u], fill=GLOVE)
    # head
    hx, hy = head
    r = 0.85 * u
    d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=SKIN)
    if o["cap"]:
        d.chord([hx - r * 1.05, hy - r * 1.2, hx + r * 1.05, hy + r * 0.5], 180, 360, fill=o["cap"])
    else:
        d.chord([hx - r, hy - r * 1.1, hx + r, hy + r * 0.3], 180, 360, fill=(40, 35, 30))
    d.ellipse([hx - 0.35 * u, hy - 0.2 * u, hx - 0.2 * u, hy - 0.05 * u], fill=(30, 30, 30))
    d.ellipse([hx + 0.2 * u, hy - 0.2 * u, hx + 0.35 * u, hy - 0.05 * u], fill=(30, 30, 30))
    if o["mask"]:
        d.rounded_rectangle([hx - 0.7 * u, hy + 0.05 * u, hx + 0.7 * u, hy + 0.75 * u], radius=int(0.2 * u), fill=MASK)
    name = subject.get("label", "").split("（")[0].split(" · ")[0]
    _tag(d, int(cx), int(top + 0.6 * u), [name, subject.get("pose_label") or pose], int(0.42 * u))


def draw_patient(img: Image.Image, subject: dict):
    W, H = img.size
    d = ImageDraw.Draw(img)
    state = subject.get("pose") or ""
    u = W / 12.0
    stripes = [(170, 200, 235), (245, 248, 252)]
    if state in ("", "standing"):  # base: standing in a gown
        draw_person(img, {**subject, "category": "patient_gown", "pose": "standing"})
        return
    bed = state.startswith("ward") or state.startswith("icu")
    y0 = H * 0.55
    if bed:
        d.rectangle([0.4 * u, y0 + 1.2 * u, 11.6 * u, y0 + 1.8 * u], fill=(235, 235, 235))
        d.rectangle([0.4 * u, y0 + 1.8 * u, 0.8 * u, y0 + 3.4 * u], fill=(170, 170, 170))
        d.rectangle([11.2 * u, y0 + 1.8 * u, 11.6 * u, y0 + 3.4 * u], fill=(170, 170, 170))
        d.rectangle([8.5 * u, y0 - 0.2 * u, 11.6 * u, y0 + 0.2 * u], fill=(200, 200, 200))  # rail
    reclined = state == "ward_awake"
    # body
    if state == "or_draped":
        d.rounded_rectangle([2.2 * u, y0 - 0.4 * u, 11.6 * u, y0 + 1.2 * u], radius=int(0.3 * u), fill=(46, 128, 96))
        d.rounded_rectangle([5.0 * u, y0 - 0.3 * u, 6.8 * u, y0 + 0.4 * u], radius=int(0.2 * u), fill=(190, 80, 80))  # RUQ window
    else:
        for i in range(10):
            d.rectangle([2.2 * u + i * 0.94 * u, y0 - 0.3 * u, 2.2 * u + (i + 1) * 0.94 * u, y0 + 1.1 * u], fill=stripes[i % 2])
        d.rectangle([5.5 * u, y0 - 0.25 * u, 11.4 * u, y0 + 1.15 * u], fill=(236, 236, 230))  # sheet over legs
    # head (left), raised when reclined
    hx, hy = 1.3 * u, (y0 - 0.9 * u) if reclined else (y0 + 0.4 * u)
    r = 0.8 * u
    d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=SKIN)
    if state.startswith("or"):
        d.chord([hx - r * 1.05, hy - r * 1.1, hx + r * 0.3, hy + r * 1.1], 90, 270, fill=CAP_BLUE)
    else:
        d.chord([hx - r, hy - r, hx + r * 0.2, hy + r], 90, 270, fill=(150, 150, 150))
    if state in ("or_intubated", "or_draped", "icu_intubated"):
        d.line([hx + 0.5 * u, hy + 0.35 * u, hx + 0.9 * u, hy + 1.3 * u], fill=(235, 245, 250), width=int(0.18 * u))
        d.rectangle([hx + 0.7 * u, hy + 1.2 * u, hx + 1.2 * u, hy + 1.6 * u], fill=(120, 210, 210))  # HME
        d.line([hx - 0.6 * u, hy + 0.3 * u, hx + 0.6 * u, hy + 0.3 * u], fill=(255, 255, 255), width=int(0.12 * u))  # tape
    if state == "or_monitored":
        for i in range(3):
            d.ellipse([3.0 * u + i * 0.7 * u, y0, 3.3 * u + i * 0.7 * u, y0 + 0.3 * u], fill=(255, 255, 255), outline=(200, 60, 60))
    _tag(d, int(W * 0.55), int(y0 - 2.4 * u), [subject.get("label", "患者")], int(0.38 * u))


def draw_item(img: Image.Image, subject: dict):
    W, H = img.size
    d = ImageDraw.Draw(img)
    size = subject.get("size", "medium")
    cat = subject.get("category", "")
    color = {"blood_product": (150, 30, 40), "airway": (90, 200, 210), "monitoring": (200, 205, 215), "anesthesia": (225, 228, 232),
             "infusion": (180, 210, 240), "surgical_instrument": (175, 180, 188), "surgical": (175, 180, 188), "emergency": (200, 50, 50),
             "document": (245, 240, 220), "icu": (220, 225, 230), "surgical_field": (46, 128, 96), "exam": (40, 40, 40)}.get(cat, (180, 180, 200))
    if size == "large":
        box = [W * 0.28, H * 0.08, W * 0.72, H * 0.92]
        d.rounded_rectangle(box, radius=24, fill=color, outline=(80, 80, 90), width=6)
        d.rectangle([W * 0.34, H * 0.14, W * 0.66, H * 0.34], fill=(25, 25, 30))  # dark screen
        for i in range(3):
            d.rectangle([W * 0.34, H * (0.42 + i * 0.14), W * 0.66, H * (0.50 + i * 0.14)], fill=tuple(max(0, c - 30) for c in color))
    elif size == "medium":
        d.rounded_rectangle([W * 0.18, H * 0.30, W * 0.82, H * 0.72], radius=30, fill=color, outline=(80, 80, 90), width=6)
    else:
        d.rounded_rectangle([W * 0.30, H * 0.40, W * 0.70, H * 0.62], radius=20, fill=color, outline=(80, 80, 90), width=5)
    if cat == "surgical_field":
        d.ellipse([W * 0.35, H * 0.40, W * 0.65, H * 0.62], fill=(170, 70, 70) if subject.get("pose") != "oozing" else (140, 20, 30))
    _tag(d, W // 2, int(H * 0.76), [subject.get("label", "")], max(18, W // 26))


def draw_scene(img: Image.Image, subject: dict):
    W, H = img.size
    d = ImageDraw.Draw(img)
    cat = subject.get("category", "")
    wall = {"ward": (214, 228, 238), "icu": (226, 232, 238), "office": (205, 222, 236), "or": (186, 210, 226)}.get(cat, (210, 210, 210))
    d.rectangle([0, 0, W, H * 0.70], fill=wall)
    d.rectangle([0, H * 0.70, W, H], fill=(200, 204, 208))
    d.line([0, H * 0.70, W, H * 0.70], fill=(150, 160, 170), width=4)
    if cat == "ward":
        d.rectangle([W * 0.08, H * 0.12, W * 0.30, H * 0.50], fill=(235, 245, 255), outline=(160, 170, 180), width=6)
        d.rectangle([W * 0.31, H * 0.08, W * 0.36, H * 0.70], fill=(90, 140, 200))
        d.rectangle([W * 0.15, H * 0.55, W * 0.55, H * 0.75], outline=(170, 170, 170), width=6)
    elif cat == "icu":
        d.rectangle([W * 0.05, H * 0.15, W * 0.95, H * 0.22], fill=(150, 160, 175))
        d.rectangle([W * 0.18, H * 0.58, W * 0.62, H * 0.78], outline=(170, 170, 170), width=6)
    elif cat == "office":
        d.rectangle([W * 0.10, H * 0.62, W * 0.62, H * 0.70], fill=(170, 130, 90))
        d.rectangle([W * 0.42, H * 0.40, W * 0.56, H * 0.60], fill=(30, 30, 35))
    elif cat == "or":
        for x in (0.30, 0.52):
            d.ellipse([W * (x - 0.07), H * 0.04, W * (x + 0.07), H * 0.18], fill=(245, 245, 240), outline=(120, 130, 150), width=6)
        d.rectangle([W * 0.25, H * 0.62, W * 0.62, H * 0.72], fill=(46, 128, 96))
    d.text((W * 0.66, H * 0.92), f"占位场景：{subject.get('label', '')}", font=font(max(16, W // 70)), fill=(80, 80, 80))


def draw_subject(subject: dict, width: int, height: int, studio_bg: str | None) -> Image.Image:
    kind = subject.get("kind")
    if kind == "scene":
        img = Image.new("RGB", (width, height), (210, 210, 210))
        draw_scene(img, subject)
        return img
    bg = (128, 128, 128) if studio_bg == "gray" else (255, 255, 255)
    img = Image.new("RGB", (width, height), bg)
    if kind == "patient":
        draw_patient(img, subject)
    elif kind == "person":
        draw_person(img, subject)
    else:
        draw_item(img, subject)
    return img
