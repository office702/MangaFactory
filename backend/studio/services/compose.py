"""Collage composer (拼版): scene anchor + transparent cast / patient / instruments -> draft image.

The draft fixes who stands where and which instrument is where; an image-edit model then only
has to make it photographic (see prompt_builder.build_collage_prompt). Layout entries are
fractions of the frame: x = centre, y = bottom line (feet / base), h = height.
"""
from __future__ import annotations

from PIL import Image, ImageDraw, ImageOps

from ..models import Asset, LibraryImage, NodeShot
from .images import open_image, read_field, save_image_field, to_bytes

# Per camera: where the patient goes, the slots for standing people, and the item rows.
# people: list of x centres (avoid the right third, the answer panel); y/h shared.
CAMERA_PRESETS = {
    "ward_bedside": {"patient": (0.34, 0.97, 0.50), "people": [0.56, 0.47, 0.62], "people_y": 0.99, "people_h": 0.80,
                     "items_y": 0.97, "items_h": 0.14, "large": [(0.10, 0.92, 0.55)]},
    "office_table": {"patient": None, "people": [0.20, 0.38, 0.55], "people_y": 0.99, "people_h": 0.86,
                     "items_y": 0.83, "items_h": 0.20, "large": []},
    "or_wide": {"patient": (0.44, 0.90, 0.26), "people": [0.32, 0.47, 0.58, 0.18], "people_y": 0.80, "people_h": 0.56,
                "items_y": 0.88, "items_h": 0.10, "large": [(0.10, 0.84, 0.50)]},
    "or_wide_door": {"patient": (0.42, 0.88, 0.22), "people": [0.28, 0.44, 0.57, 0.18], "people_y": 0.82, "people_h": 0.50,
                     "items_y": 0.86, "items_h": 0.10, "large": [(0.10, 0.80, 0.45)]},
    "or_mid": {"patient": (0.40, 1.00, 0.28), "people": [0.36, 0.55, 0.22], "people_y": 0.99, "people_h": 0.82,
               "items_y": 0.97, "items_h": 0.16, "large": [(0.10, 0.95, 0.60), (0.62, 0.95, 0.55)]},
    "or_head_pov": {"patient": (0.40, 0.97, 0.36), "people": [0.30, 0.50, 0.60, 0.20], "people_y": 0.66, "people_h": 0.50,
                    "items_y": 0.92, "items_h": 0.14, "large": [(0.10, 0.85, 0.50)], "hands": (0.52, 1.03, 0.28)},
    "or_head_side": {"patient": (0.42, 1.00, 0.30), "people": [0.28, 0.52], "people_y": 0.99, "people_h": 0.84,
                     "items_y": 0.95, "items_h": 0.16, "large": [(0.62, 0.92, 0.55)]},
    "or_head_high": {"patient": (0.38, 0.99, 0.36), "people": [0.32, 0.52, 0.62], "people_y": 0.70, "people_h": 0.52,
                     "items_y": 0.90, "items_h": 0.13, "large": [], "hands": (0.60, 1.03, 0.26)},
    "closeup_hands": {"patient": (0.45, 0.55, 0.18), "people": [], "people_y": 0.99, "people_h": 0.8,
                      "items_y": 0.90, "items_h": 0.30, "large": [(0.12, 0.90, 0.60)], "hands": (0.40, 1.0, 0.45)},
    "icu_bedside": {"patient": (0.38, 0.92, 0.34), "people": [0.58, 0.22], "people_y": 0.99, "people_h": 0.80,
                    "items_y": 0.95, "items_h": 0.14, "large": [(0.10, 0.90, 0.58), (0.63, 0.90, 0.55)]},
}
DEFAULT_PRESET = "or_mid"
HAND_GESTURE_BY_SCENE = {"entry": "entry", "induction": "induction", "bloodloss": "decision", "shock": "decision"}


def _anchor(asset: Asset) -> bytes | None:
    return read_field(asset.anchor_transparent) or read_field(asset.anchor_image)


def _size(asset: Asset) -> str:
    return next((t.split(":", 1)[1] for t in asset.base.tags if isinstance(t, str) and t.startswith("size:")), "medium")


def auto_layout(shot: NodeShot) -> list[dict]:
    """Place every ready, non-scene asset of the reference plan according to the camera preset."""
    cam = (shot.spec or {}).get("camera")
    preset = CAMERA_PRESETS.get(cam if isinstance(cam, str) else "", CAMERA_PRESETS[DEFAULT_PRESET])
    layout, people_i, item_i, large_i = [], 0, 0, 0
    items = [r for r in shot.reference_plan if r["role"] == "item" and r["status"] in ("ready", "over_limit")]
    small_items = []
    for row in shot.reference_plan:
        if row["status"] not in ("ready", "over_limit") or not row["asset_id"] or row["role"] == "scene":
            continue
        asset = Asset.objects.select_related("parent").get(pk=row["asset_id"])
        label = row["asset_name"]
        if row["role"] == "character":
            if row.get("visible") == "hands_only":
                continue
            if row.get("cast_role") == "patient" or asset.base.category == "patient":
                if preset["patient"]:
                    x, y, h = preset["patient"]
                    layout.append({"ref": "patient", "kind": "asset", "id": asset.id, "label": label, "x": x, "y": y, "h": h, "z": 1, "flip": False})
                continue
            if not preset["people"]:
                continue
            x = preset["people"][people_i % len(preset["people"])]
            people_i += 1
            seated = (row["variant"] or "").endswith("seated")
            layout.append({"ref": f"role:{row.get('cast_role') or row['code']}", "kind": "asset", "id": asset.id, "label": label,
                           "x": x, "y": preset["people_y"], "h": round(preset["people_h"] * (0.78 if seated else 1.0), 3),
                           "z": 2, "flip": False})
        elif row in items:
            if _size(asset) == "large" and large_i < len(preset["large"]):
                x, y, h = preset["large"][large_i]
                large_i += 1
                layout.append({"ref": f"item:{row['code']}", "kind": "asset", "id": asset.id, "label": label, "x": x, "y": y, "h": h, "z": 0, "flip": False})
            else:
                small_items.append((row, asset))
    # Small and medium items in a row along the bottom, inside the usable band.
    n = len(small_items)
    for row, asset in small_items:
        x = 0.08 + (0.56 * (item_i + 0.5) / max(n, 1))
        item_i += 1
        h = preset["items_h"] * (1.4 if _size(asset) == "medium" else 1.0)
        layout.append({"ref": f"item:{row['code']}", "kind": "asset", "id": asset.id, "label": row["asset_name"],
                       "x": round(x, 3), "y": preset["items_y"], "h": round(h, 3), "z": 3, "flip": False})
    # Hands-only roles: the game's own first-person hand overlays.
    if "hands" in preset and any(r.get("visible") == "hands_only" for r in shot.reference_plan):
        gesture = HAND_GESTURE_BY_SCENE.get(shot.scene_key, "decision")
        x, y, h = preset["hands"]
        for side, dx in (("left", -0.12), ("right", 0.12)):
            lib = LibraryImage.objects.filter(kind=LibraryImage.Kind.OVERLAY, title=f"hands/{gesture}-{side}.webp").first()
            if lib:
                layout.append({"ref": f"hands:{side}", "kind": "library", "id": lib.id, "label": f"第一视角手部（{side}）",
                               "x": round(x + dx, 3), "y": y, "h": h, "z": 4, "flip": False})
    return layout


def _scene_background(shot: NodeShot, width: int, height: int) -> tuple[Image.Image, str]:
    row = next((r for r in shot.reference_plan if r["role"] == "scene"), None)
    if row and row["asset_id"]:
        asset = Asset.objects.get(pk=row["asset_id"])
        data = read_field(asset.anchor_image)
        if data:
            bg = ImageOps.fit(open_image(data).convert("RGB"), (width, height), Image.LANCZOS)
            return bg, asset.name
    bg = Image.new("RGB", (width, height), (176, 190, 200))
    ImageDraw.Draw(bg).text((20, height // 2), "（场景资产未定稿：灰色占位背景）", fill=(60, 60, 60))
    return bg, ""


def render_draft(shot: NodeShot) -> bytes:
    layout_profile = shot.case.layout
    width, height = (layout_profile.width, layout_profile.height) if layout_profile else (1672, 941)
    canvas, _ = _scene_background(shot, width, height)
    canvas = canvas.convert("RGBA")
    for entry in sorted(shot.layout or [], key=lambda e: e.get("z", 0)):
        if entry.get("kind") == "library":
            lib = LibraryImage.objects.filter(pk=entry["id"]).first()
            data = read_field(lib.image) if lib else None
        else:
            asset = Asset.objects.filter(pk=entry["id"]).select_related("parent").first()
            data = _anchor(asset) if asset else None
        if not data:
            continue
        sprite = open_image(data).convert("RGBA")
        bbox = sprite.getchannel("A").getbbox()
        if bbox:
            sprite = sprite.crop(bbox)
        target_h = max(8, int(entry.get("h", 0.3) * height))
        target_w = max(8, int(sprite.width * target_h / max(1, sprite.height)))
        sprite = sprite.resize((target_w, target_h), Image.LANCZOS)
        if entry.get("flip"):
            sprite = ImageOps.mirror(sprite)
        left = int(entry.get("x", 0.5) * width - target_w / 2)
        top = int(entry.get("y", 1.0) * height - target_h)
        canvas.alpha_composite(sprite, (max(-target_w + 1, left), max(-target_h + 1, top)))
    return to_bytes(canvas.convert("RGB"), "PNG")


def compose_shot(shot: NodeShot, relayout: bool = False) -> NodeShot:
    if relayout or not shot.layout:
        shot.layout = auto_layout(shot)
    old = shot.draft_image.name if shot.draft_image else ""
    save_image_field(shot.draft_image, render_draft(shot), f"draft-{shot.id}.png")
    shot.save(update_fields=["layout", "draft_image"])
    if old and old != shot.draft_image.name:
        # media is kept in git: don't leave the replaced draft behind as an orphan file
        try:
            shot.draft_image.storage.delete(old)
        except OSError:
            pass
    return shot
