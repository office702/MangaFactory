"""Steps ①②④ of a node: shot spec -> matched assets (via casting) -> checklist.

A spec comes from the case card (preferred) or, for cases without a card, from the surgery
type's step template. Characters are written as roles ("surgeon_main" + pose "operating");
the case's casting decides which actor plays the role, and the pose picks the actor's variant.
"""
from __future__ import annotations

import copy

from ..models import Asset, NodeShot, StylePreset
from .resolver import resolve

PHASE_STYLE = {"术前": "preop_ward", "术中": "intraop_or", "术后": "postop_icu"}

GENERIC_CHECKS = [
    "每个人只有两只手，手腕、手指结构正常，没有多余或悬空的手",
    "头颈与躯干连接自然，患者身体完整、比例正常，没有头身分离",
    "画面中没有可读的文字、数字、波形、水印、标志或游戏界面",
    "人物面容、着装与锁定资产（选角演员）一致",
]


def norm_entry(entry) -> dict:
    """Spec entries may be "code", "code@variant", or dicts with code/role and pose/state."""
    if isinstance(entry, str):
        code, _, variant = entry.partition("@")
        return {"code": code, "pose": variant}
    out = dict(entry)
    if "@" in out.get("code", ""):
        out["code"], _, v = out["code"].partition("@")
        out.setdefault("pose", v)
    if "state" in out and "pose" not in out:
        out["pose"] = out.pop("state")
    return out


def draft_spec(shot: NodeShot) -> dict:
    """Spec from the surgery type's template (used when the case has no card)."""
    case = shot.case
    template = (case.topic_type.step_template if case.topic_type else {}) or {}
    base = copy.deepcopy(template.get("_default", {}))
    base.update(copy.deepcopy(template.get(shot.scene_key, {})))
    spec = {
        "style_preset": base.get("style_preset") or PHASE_STYLE.get(shot.phase, "intraop_or"),
        "location": base.get("location", ""),
        "scene_state": base.get("scene_state", ""),
        "camera": base.get("camera", ""),
        "action": base.get("action", ""),
        "characters": [norm_entry(c) for c in base.get("characters", [])],
        "items": [norm_entry(i) for i in base.get("items", [])],
        "must_show": list(base.get("must_show", [])),
        "must_not": list(base.get("must_not", [])),
        "variants": base.get("variants", 2),
    }
    text = f"{shot.description}\n{shot.question_text}"
    have = {i["code"] for i in spec["items"]}
    for keyword, extra in (template.get("_keywords") or {}).items():
        if keyword in text:
            for item in extra.get("items", []):
                e = norm_entry(item)
                if e["code"] not in have:
                    spec["items"].append(e)
                    have.add(e["code"])
    return spec


def cast_code(case, entry: dict) -> tuple[str, str]:
    """(asset code, problem) for a character entry."""
    if entry.get("code"):
        return entry["code"], ""
    role = entry.get("role", "")
    code = (case.casting or {}).get(role, "")
    return code, "" if code else "uncast"


def resolve_first(code: str, pose: str, case):
    """`pose` may list fallbacks, best first: "coat_talking|talking" = white coat if this actor has it, else scrubs."""
    choices = [p for p in (pose or "").split("|") if p] or [""]
    res = None
    for p in choices:
        res = resolve(code, p, case)
        if res.asset is None or res.exact_variant:
            return res
    return res  # none of the poses exists yet: the base asset stands in


def match_assets(shot: NodeShot, spec: dict, max_refs: int = 8) -> list[dict]:
    """Reference plan: scene, characters, items — numbered in that order for the prompt."""
    case = shot.case
    wanted = []
    if spec.get("location"):
        wanted.append(("scene", {"code": spec["location"], "pose": spec.get("scene_state", "")}))
    for c in spec.get("characters", []):
        wanted.append(("character", norm_entry(c)))
    for i in spec.get("items", []):
        wanted.append(("item", norm_entry(i)))

    plan, index = [], 0
    for role_kind, entry in wanted:
        code, problem = cast_code(case, entry) if role_kind == "character" else (entry["code"], "")
        hands_only = entry.get("visible") == "hands_only"
        res = resolve_first(code, entry.get("pose", ""), case) if code else None
        a = res.asset if res else None
        if problem:
            status = "uncast"
        elif a is None:
            status = "missing"
        elif not res.ready:
            status = "unlocked"
        else:
            status = "ready"
        row = {
            "role": role_kind,
            "cast_role": entry.get("role", ""),
            "code": code,
            "variant": res.variant if res else entry.get("pose", ""),
            "asset_id": a.id if a else None,
            "asset_name": a.name if a else "",
            "asset_scope": a.scope if a else "",
            "asset_version": a.version if a else 0,
            "exact_variant": bool(res and res.exact_variant),
            "status": status,
            "action": entry.get("action", ""),
            "visible": entry.get("visible", ""),
            "index": None,
        }
        # Hands-only roles are drawn from the hand overlays, not sent as a full-body reference.
        if status == "ready" and not hands_only:
            if index < max_refs:
                index += 1
                row["index"] = index
            else:
                row["status"] = "over_limit"
        plan.append(row)
    return plan


def build_checklist(shot: NodeShot, spec: dict, plan: list[dict]) -> list[str]:
    items = list(GENERIC_CHECKS)
    layout = shot.case.layout
    if layout:
        items.append(
            f"左上角约 {int(layout.left_top_clear_w * 100)}%×{int(layout.left_top_clear_h * 100)}% 保持简洁；"
            f"右侧约 {int(layout.right_quiet * 100)}% 相对安静；关键人物和动作在中部"
        )
    items += [f"必须出现：{m}" for m in spec.get("must_show", [])]
    items += [f"不得出现：{m}" for m in spec.get("must_not", [])]
    seen = set()
    for row in plan:
        if not row["asset_id"] or row["asset_id"] in seen:
            continue
        seen.add(row["asset_id"])
        asset = Asset.objects.filter(pk=row["asset_id"]).select_related("parent").first()
        if asset is None:
            continue
        notes = [*asset.base.correctness_notes.splitlines(), *(asset.correctness_notes.splitlines() if asset.parent_id else [])]
        for line in notes:
            line = line.strip(" -•\t")
            if line:
                items.append(f"【{asset.name}】{line}")
    return items


def plan_shot(shot: NodeShot, reset: bool = False, max_refs: int = 8) -> NodeShot:
    if reset and shot.case.card:
        from .cardimport import shot_spec_from_card  # card is the source of truth when present

        spec = shot_spec_from_card(shot.case.card, shot.target_dir) or draft_spec(shot)
    elif reset or not shot.spec:
        spec = draft_spec(shot)
    else:
        spec = shot.spec
    if not StylePreset.objects.filter(code=spec.get("style_preset", "")).exists():
        spec["style_preset"] = PHASE_STYLE.get(shot.phase, "intraop_or")
    plan = match_assets(shot, spec, max_refs=max_refs)
    shot.spec = spec
    shot.reference_plan = plan
    shot.checklist = build_checklist(shot, spec, plan)
    if shot.status == NodeShot.Status.NEW:
        shot.status = NodeShot.Status.PLANNED
    shot.save()
    return shot
