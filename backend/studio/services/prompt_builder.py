"""Deterministic prompt assembly (no LLM). Every prompt is plain text so it can be reviewed and edited."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..models import Asset, NodeShot, StylePreset
from ..seed_data import POSES, ROLE_LABELS

CAMERA_TEXT = {
    "ward_bedside": "病房床旁中景，人眼高度，患者病床位于画面左中部",
    "office_table": "办公室桌边中景，人物集中在画面左侧和中部",
    "or_wide": "从床头麻醉区侧后方拍摄的手术室全景",
    "or_wide_door": "从手术室门口拍摄的全景远景",
    "or_mid": "手术床旁中景，略高机位",
    "or_head_pov": "麻醉医生头端第一视角，从患者头端看向手术床",
    "or_head_side": "从床头侧面拍摄的中景，麻醉医生位于前景",
    "or_head_high": "从患者头端麻醉屏风后方略高处拍摄",
    "closeup_hands": "双手与器械的特写，背景虚化",
    "icu_bedside": "ICU 床旁中景，人眼高度",
}

COLLAGE_PREFACE = (
    "以底图（拼版草图）为构图依据，重绘成一张完整、自然的写实临床纪实照片："
    "保持每个人物、物品在底图中的位置、大小、朝向和遮挡关系不变；"
    "人物的面容、发型、体形和着装严格沿用对应参考图（同一位演员）；器械外观严格沿用对应参考图；"
    "统一光源方向与色温，补全自然的接触阴影、透视和被遮挡的部分，消除拼贴边缘、贴纸感和占位文字。"
)

ASSET_STYLE = "写实临床教学纪实摄影风格，自然肤色，真实布料和材质纹理，柔和均匀的影棚光"
NO_TEXT = "画面中不出现任何可读文字、数字、标志、水印或界面元素"

FULL_BODY = "远景全身照：镜头拉远，人物从头顶到双脚和鞋子完整入镜，头顶上方和脚下各留出约 5% 空白，鞋子清晰可见"
CHARACTER_POSE = FULL_BODY + "；正面或微侧自然站姿，自然平视镜头，双手自然可见且结构正常"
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
    if asset.asset_type == Asset.Type.CHARACTER:
        prompt += FULL_BODY + "。"
    if asset.correctness_notes.strip():
        prompt += "必须准确呈现：" + "；".join(l.strip(" -•") for l in asset.correctness_notes.splitlines() if l.strip()) + "。"
    prompt += NO_TEXT + "。"
    base = _ref_entry(0, "base", f"{parent.name}（定稿 v{parent.version}）", "asset", parent.id, parent.version, parent.anchor_image.path)
    # A variant usually has no photos of its own: keep the parent's (e.g. a real doctor's portraits) for likeness.
    refs = asset_reference_images(asset if asset.references.exists() else parent, start=1)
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
    for row in shot.reference_plan:
        if row["role"] != "character":
            continue
        role = ROLE_LABELS.get(row.get("cast_role"), row.get("cast_role") or "")
        name = row.get("asset_name") or row["code"] or "未选角"
        desc = f"{role}（{name}）" if role and role not in name else name
        if row.get("visible") == "hands_only":
            desc += "：只出现戴手套的双手"
        if row.get("action"):
            desc += "：" + row["action"]
        if row.get("index"):
            desc += f"（见参考图 {row['index']}）"
        who.append(desc)
    if who:
        parts.append("人物：" + "；".join(who))
    things = [(r["asset_name"] or r["code"]) + (f"（见参考图 {r['index']}）" if r.get("index") else "")
              for r in shot.reference_plan if r["role"] == "item"]
    if things:
        parts.append("画面中的器械与物品：" + "、".join(things))
    cam = spec.get("camera") or {}
    if isinstance(cam, str):
        parts.append("机位：" + CAMERA_TEXT.get(cam, cam))
    elif cam:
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
    prompt = "保持画面中其余部分完全不变（人物身份、构图、光线、色调都不变），"
    if lines:
        prompt += "只修改以下区域。" + "；".join(lines) + "。"
        if instruction:
            prompt += "补充要求：" + instruction.rstrip("。") + "。"
    else:
        prompt += "按以下要求修改：" + instruction.rstrip("。") + "。"
    prompt += NO_TEXT + "。"
    return prompt, regions


def build_collage_prompt(shot: NodeShot, draft_path: str) -> BuiltPrompt:
    """Collage-then-refine: the draft is the base image, asset anchors are the identity references."""
    built = build_cg_prompt(shot)
    base = _ref_entry(0, "base", "拼版草图", "draft", shot.id, 0, draft_path)
    built.prompt = COLLAGE_PREFACE + built.prompt
    built.references = [base, *built.references]
    built.params["_collage"] = True
    return built


def subject_hint(asset: Asset) -> dict:
    """What the asset depicts, for providers that need it (the mock draws stand-ins from it)."""
    base = asset.base
    pose = asset.variant_label
    label = asset.name
    if asset.asset_type == Asset.Type.CHARACTER:
        kind = "patient" if base.category == "patient" else "person"
        return {"kind": kind, "category": base.category, "pose": pose, "label": label,
                "pose_label": POSES.get(pose, (pose, ""))[0] if pose else ""}
    if asset.asset_type == Asset.Type.ITEM:
        size = next((t.split(":", 1)[1] for t in base.tags if isinstance(t, str) and t.startswith("size:")), "medium")
        return {"kind": "item", "category": base.category, "label": label, "size": size, "pose": pose}
    return {"kind": "scene", "category": base.category, "label": label, "pose": pose}


# ---------- 从已生成画面提取资产（人物 / 器械 / 空场景） ----------
EXTRACT_CHARACTER = (
    "参考图 0 是一张已经生成好的临床教学场景画面。请只提取其中{where}的{who}，单独生成一张该人物的完整全身立绘："
    "严格保持与参考图中完全相同的面部五官、年龄、发型、手术帽、口罩、眼镜、刷手服或手术衣的颜色款式、体形和肤色；"
    "参考图中被遮挡、被画面边缘截断或看不到的部分（腿、脚、手臂、躯干、手术鞋等）按同一人物、同一服装合理补全，"
    "身体比例真实，双手完整且结构正常"
)
EXTRACT_ITEM = (
    "参考图 0 是一张已经生成好的临床教学场景画面。请只提取其中{where}的{who}，单独生成一张该物品的完整立绘："
    "严格保持与参考图中相同的外形、颜色、材质和结构细节；被遮挡或截断的部分按同一型号合理补全，"
    "不包含人手、患者或其他物品"
)
EXTRACT_SCENE = (
    "参考图 0 是一张已经生成好的临床教学场景画面。请保持完全相同的房间、机位、透视、光线和设备布置，"
    "去掉画面中所有人物（医生、护士、患者），并合理补全被人物挡住的背景、床面和设备，得到一张无人空景"
)


def _box_text(box: dict | None) -> str:
    if not box:
        return "画面中"
    x, y, w, h = (box.get(k, 0) for k in ("x", "y", "w", "h"))
    horiz = "左侧" if x + w / 2 < 0.38 else "右侧" if x + w / 2 > 0.62 else "中间"
    return f"红框标出区域（{horiz}，约占画面横向 {x:.0%}–{x + w:.0%}、纵向 {y:.0%}–{y + h:.0%}）中"


def build_extract_prompt(asset: Asset, lib, box: dict | None = None, note: str = "") -> BuiltPrompt:
    """Ask an edit model to lift one person / item out of an existing game picture into a clean asset sheet."""
    who = note.strip() or asset.base.name
    where = _box_text(box)
    params: dict = {"_extract": {"box": box, "asset_type": asset.asset_type}}
    if asset.asset_type == Asset.Type.CHARACTER:
        parts = [EXTRACT_CHARACTER.format(where=where, who=who)]
        pose = POSES.get(asset.variant_label) if asset.variant_label else None
        parts.append(f"姿态：{pose[1]}" if pose else CHARACTER_POSE)
        # 外貌以来源画面为准，不再拼接资产里预设的外貌描述（两者会冲突）
        parts += [CHARACTER_BG, ASSET_STYLE]
        params.update(aspect_ratio="3:4", width=900, height=1200, studio_background="gray")
    elif asset.asset_type == Asset.Type.ITEM:
        parts = [EXTRACT_ITEM.format(where=where, who=who), ITEM_VIEW, ITEM_BG, ASSET_STYLE]
        params.update(aspect_ratio="1:1", width=1024, height=1024, studio_background="white")
    else:
        parts = [EXTRACT_SCENE]
        params.update(aspect_ratio="16:9", width=1672, height=941)
    if asset.variant_instruction:
        parts.append("状态：" + asset.variant_instruction)
    if asset.correctness_notes.strip():
        parts.append("必须准确呈现：" + "；".join(l.strip(" -•") for l in asset.correctness_notes.splitlines() if l.strip()))
    parts.append(NO_TEXT)
    prompt = "。".join(p.strip("。 ") for p in parts if p and p.strip()) + "。"
    base = _ref_entry(0, "base", f"来源画面：{lib.title}", "library", lib.id, 0, lib.image.path)
    return BuiltPrompt(prompt=prompt, references=[base], params=params)
