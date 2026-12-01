"""Deterministic prompt assembly (no LLM). Every prompt is plain text so it can be reviewed and edited."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..models import Asset, NodeShot, StylePreset

ASSET_STYLE = "写实临床教学纪实摄影风格，自然肤色，真实布料和材质纹理，柔和均匀的影棚光"
NO_TEXT = "画面中不出现任何可读文字、数字、标志、水印或界面元素"

CHARACTER_POSE = "全身正面或微侧站姿，自然平视镜头，主体完整不裁切，双手自然可见且结构正常"
CHARACTER_BG = "纯中性灰无缝摄影棚背景，均匀柔和的影棚布光，无复杂投影"
ITEM_VIEW = "游戏道具标准展示视角（微俯视或正侧面），主体居中、完整、不裁切"
ITEM_BG = "纯白无缝影棚背景，干净的接触阴影，微距产品摄影质感"
SCENE_VIEW = "无人空景，电影级广角构图，真实景深，光源方向明确"
SCENE_NO_PEOPLE = "画面中不出现任何人物"
IDENTITY_KEEP = (
    "严格保持与参考图完全相同的人物/物体：五官结构、发型、年龄、体形、服装、材质、光线、机位和背景都不变。只修改："
)

SCENE_CATEGORY_STYLE = {"ward": "preop_ward", "or": "intraop_or", "icu": "postop_icu", "office": "office_discussion"}


@dataclass
class BuiltPrompt:
    prompt: str
    negative: str = ""
    params: dict = field(default_factory=dict)
    references: list = field(default_factory=list)  # [{index, role, label, kind, id, version, path}]


def _style(code: str) -> StylePreset | None:
    return StylePreset.objects.filter(code=code).first()


def _negatives(preset: StylePreset | None, extra: list[str] | None = None) -> list[str]:
    rules = list(preset.negative_rules) if preset else []
    for r in extra or []:
        if r and r not in rules:
            rules.append(r)
    return rules


def _ref_entry(index, role, label, kind, obj_id, version, path):
    return {"index": index, "role": role, "label": label, "kind": kind, "id": obj_id, "version": version, "path": path}


def asset_reference_images(asset: Asset, start: int = 1) -> list[dict]:
    """Library images attached to an asset (e.g. a real photo of the instrument)."""
    out, i = [], start
    for lib in asset.references.all():
        out.append(_ref_entry(i, "reference", f"{asset.name}参考：{lib.title}", "library", lib.id, 0, lib.image.path))
        i += 1
    return out


def build_asset_prompt(asset: Asset) -> BuiltPrompt:
    """Base character / item / scene (a variant with a locked parent goes through build_variant_prompt)."""
    parts = []
    params: dict = {}
    if asset.asset_type == Asset.Type.SCENE:
        preset = _style(SCENE_CATEGORY_STYLE.get(asset.category, "intraop_or"))
        parts += [preset.prompt_zh if preset else ASSET_STYLE, asset.locked_appearance, SCENE_VIEW, SCENE_NO_PEOPLE]
        params.update(aspect_ratio="16:9", width=1672, height=941)
    else:
        preset = None
        parts += [ASSET_STYLE, asset.locked_appearance]
        if asset.asset_type == Asset.Type.CHARACTER:
            parts += [CHARACTER_POSE, CHARACTER_BG]
            params.update(aspect_ratio="3:4", width=900, height=1200, studio_background="gray")
        else:
            parts += [ITEM_VIEW, ITEM_BG]
            params.update(aspect_ratio="1:1", width=1024, height=1024, studio_background="white")
    if asset.correctness_notes.strip():
        parts.append("必须准确呈现：" + "；".join(l.strip(" -•") for l in asset.correctness_notes.splitlines() if l.strip()))
    negatives = _negatives(preset, [NO_TEXT])
    refs = asset_reference_images(asset)
    if refs:
        parts.append("参考图说明：" + "；".join(f"参考图 {r['index']}：{r['label']}" for r in refs))
    prompt = "。".join(p.strip("。 ") for p in parts if p and p.strip()) + "。"
    if negatives:
        prompt += "注意：" + "；".join(negatives) + "。"
    return BuiltPrompt(prompt=prompt, negative="；".join(negatives), params=params, references=refs)


def build_variant_prompt(asset: Asset) -> BuiltPrompt:
    """Variant of a locked parent: edit the parent's anchor, keep identity."""
    parent = asset.parent
    change = asset.variant_instruction or asset.locked_appearance or asset.variant_label
    prompt = IDENTITY_KEEP + change + "。"
    if asset.correctness_notes.strip():
        prompt += "必须准确呈现：" + "；".join(l.strip(" -•") for l in asset.correctness_notes.splitlines() if l.strip()) + "。"
    prompt += NO_TEXT + "。"
    base = _ref_entry(0, "base", f"{parent.name}（定稿 v{parent.version}）", "asset", parent.id, parent.version, parent.anchor_image.path)
    refs = asset_reference_images(asset, start=1)
    params = {}
    if asset.asset_type == Asset.Type.CHARACTER:
        params["studio_background"] = "gray"
    elif asset.asset_type == Asset.Type.ITEM:
        params["studio_background"] = "white"
    return BuiltPrompt(prompt=prompt, params=params, references=[base, *refs])


def build_cg_prompt(shot: NodeShot) -> BuiltPrompt:
    spec = shot.spec or {}
    preset = _style(spec.get("style_preset", ""))
    layout = shot.case.layout
    refs, ref_lines = [], []
    for row in shot.reference_plan:
        if not row.get("index") or not row.get("asset_id"):
            continue
        asset = Asset.objects.get(pk=row["asset_id"])
        what = {
            "scene": "房间与环境外观、布光",
            "character": "人物的面容、年龄、体形与着装" + (f"（当前状态：{asset.name}）" if asset.parent_id else ""),
            "item": "物品的外观、材质与正确用法",
        }.get(row["role"], "外观")
        label = asset.name
        refs.append(_ref_entry(row["index"], row["role"], label, "asset", asset.id, asset.version, asset.anchor_image.path))
        ref_lines.append(f"参考图 {row['index']}：{label}——严格沿用其{what}")
    for lib in shot.extra_references.all():
        idx = len(refs) + 1
        refs.append(_ref_entry(idx, "reference", lib.title, "library", lib.id, 0, lib.image.path))
        ref_lines.append(f"参考图 {idx}：{lib.title}——仅参考构图与细节")

    parts = [preset.prompt_zh if preset else ASSET_STYLE]
    if ref_lines:
        parts.append("参考图使用说明：" + "；".join(ref_lines))
    if spec.get("action"):
        parts.append("画面内容：" + spec["action"])
    elif shot.description:
        parts.append("画面内容：" + shot.description)
    who = []
    for c in spec.get("characters", []):
        row = next((r for r in shot.reference_plan if r["code"] == c["code"] and r["role"] == "character"), None)
        name = (row or {}).get("asset_name") or c["code"]
        desc = name
        if c.get("visible") == "hands_only":
            desc += "（只出现戴手套的双手）"
        if c.get("action"):
            desc += "：" + c["action"]
        who.append(desc)
    if who:
        parts.append("人物：" + "；".join(who))
    things = [r["asset_name"] or r["code"] for r in shot.reference_plan if r["role"] == "item"]
    if things:
        parts.append("画面中的器械与物品：" + "、".join(things))
    cam = spec.get("camera") or {}
    if cam:
        parts.append("机位：" + "，".join(str(v) for v in cam.values() if v))
    if spec.get("must_show"):
        parts.append("必须清楚呈现：" + "；".join(spec["must_show"]))
    notes = []
    for row in shot.reference_plan:
        if row.get("asset_id"):
            a = Asset.objects.get(pk=row["asset_id"])
            for line in [*a.base.correctness_notes.splitlines(), *(a.correctness_notes.splitlines() if a.parent_id else [])]:
                line = line.strip(" -•\t")
                if line and line not in notes:
                    notes.append(line)
    if notes:
        parts.append("临床细节必须正确：" + "；".join(notes))
    if layout:
        parts.append(
            f"横向 {layout.aspect_ratio}，{layout.width}×{layout.height}。左上角约 {int(layout.left_top_clear_w * 100)}% 宽、"
            f"{int(layout.left_top_clear_h * 100)}% 高保持简洁，右侧约三分之一相对安静，关键人物和动作在画面中部"
        )
    negatives = _negatives(preset, [*spec.get("must_not", []), NO_TEXT])
    prompt = "。".join(p.strip("。 ") for p in parts if p and p.strip()) + "。"
    if negatives:
        prompt += "注意：" + "；".join(negatives) + "。"
    params = {
        "aspect_ratio": layout.aspect_ratio if layout else "16:9",
        "width": layout.width if layout else 1672,
        "height": layout.height if layout else 941,
    }
    if layout:
        params["layout"] = {
            "left_top_clear_w": layout.left_top_clear_w,
            "left_top_clear_h": layout.left_top_clear_h,
            "right_quiet": layout.right_quiet,
        }
    return BuiltPrompt(prompt=prompt, negative="；".join(negatives), params=params, references=refs)


def build_region_edit_prompt(annotations, instruction: str = "") -> tuple[str, list[dict]]:
    regions = []
    lines = []
    for i, a in enumerate(annotations, 1):
        note = a.note or a.get_issue_type_display()
        regions.append({"x": a.x, "y": a.y, "w": a.w, "h": a.h, "note": note})
        lines.append(
            f"区域 {i}（左 {a.x:.0%}、上 {a.y:.0%}、宽 {a.w:.0%}、高 {a.h:.0%}，问题：{a.get_issue_type_display()}）：{note}"
        )
    prompt = "保持画面中其余部分完全不变（人物身份、构图、光线、色调都不变），只修改以下区域。" + "；".join(lines) + "。"
    if instruction:
        prompt += "补充要求：" + instruction + "。"
    prompt += NO_TEXT + "。"
    return prompt, regions
