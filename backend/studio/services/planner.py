"""Step ①②④ of a node: turn the node description into a shot spec, match assets, build the checklist.

The planner is rule-based for now: the topic type's step template gives the defaults for a
scene_key, and keyword rules add items mentioned in the description. An LLM planner can
replace `draft_spec` later; everything downstream works on the same JSON.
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
    "人物面容、着装与锁定资产一致",
]


def _norm_entry(entry) -> dict:
    """Template entries may be "code" or "code@variant" strings, or dicts."""
    if isinstance(entry, str):
        code, _, variant = entry.partition("@")
        return {"code": code, "state": variant}
    out = dict(entry)
    if "@" in out.get("code", "") and not out.get("state"):
        out["code"], _, out["state"] = out["code"].partition("@")
    return out


def draft_spec(shot: NodeShot) -> dict:
    case = shot.case
    template = (case.topic_type.step_template if case.topic_type else {}) or {}
    base = copy.deepcopy(template.get("_default", {}))
    base.update(copy.deepcopy(template.get(shot.scene_key, {})))
    spec = {
        "phase": shot.phase,
        "scene_key": shot.scene_key,
        "style_preset": base.get("style_preset") or PHASE_STYLE.get(shot.phase, "intraop_or"),
        "location": base.get("location", ""),
        "scene_state": base.get("scene_state", ""),
        "camera": base.get("camera", {}),
        "action": base.get("action", ""),
        "characters": [_norm_entry(c) for c in base.get("characters", [])],
        "items": [_norm_entry(i) for i in base.get("items", [])],
        "must_show": list(base.get("must_show", [])),
        "must_not": list(base.get("must_not", [])),
        "variants": base.get("variants", 2),
        "notes": shot.description,
    }
    # Question-specific keyword rules (e.g. 血气 -> blood gas analyser, 输血 -> blood bags).
    text = f"{shot.description}\n{shot.question_text}"
    have = {i["code"] for i in spec["items"]}
    for keyword, extra in (template.get("_keywords") or {}).items():
        if keyword in text:
            for item in extra.get("items", []):
                e = _norm_entry(item)
                if e["code"] not in have:
                    spec["items"].append(e)
                    have.add(e["code"])
            spec["must_show"] += [m for m in extra.get("must_show", []) if m not in spec["must_show"]]
            if extra.get("style_preset"):
                spec["style_preset"] = extra["style_preset"]
    return spec


def match_assets(shot: NodeShot, spec: dict, max_refs: int = 8) -> list[dict]:
    """Reference plan: scene first, then characters, then items/fields, numbered in order."""
    case = shot.case
    wanted = []
    if spec.get("location"):
        wanted.append(("scene", {"code": spec["location"], "state": spec.get("scene_state", "")}))
    for c in spec.get("characters", []):
        if c.get("visible") != "hands_only" or c.get("reference", False):
            wanted.append(("character", c))
    for i in spec.get("items", []):
        wanted.append(("item", i))

    plan, index = [], 0
    for role, entry in wanted:
        res = resolve(entry["code"], entry.get("state", ""), case)
        a = res.asset
        row = {
            "role": role,
            "code": entry["code"],
            "variant": entry.get("state", ""),
            "asset_id": a.id if a else None,
            "asset_name": a.name if a else "",
            "asset_scope": a.scope if a else "",
            "asset_version": a.version if a else 0,
            "exact_variant": res.exact_variant,
            "status": "ready" if res.ready else ("unlocked" if a else "missing"),
            "action": entry.get("action", ""),
            "index": None,
        }
        if res.ready and index < max_refs:
            index += 1
            row["index"] = index
        elif res.ready:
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
        asset = Asset.objects.filter(pk=row["asset_id"]).first()
        notes = [] if asset is None else [*asset.base.correctness_notes.splitlines(), *(asset.correctness_notes.splitlines() if asset.parent_id else [])]
        for line in notes:
            line = line.strip(" -•\t")
            if line:
                items.append(f"【{asset.name}】{line}")
    return items


def plan_shot(shot: NodeShot, reset: bool = False, max_refs: int = 8) -> NodeShot:
    if reset or not shot.spec:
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
