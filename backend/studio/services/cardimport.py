"""Case card (病例卡, JSON) -> Case, case-scoped characters, NodeShots with specs.

The card is the single input a case provides: patient profile and clinical states, casting
(role -> actor), instrument kit changes, and per node / question what is on stage. See
docs/病例卡格式.md. Re-importing a card refreshes specs from the card (manual spec edits are
replaced) but never touches generated candidates or locked anchors.
"""
from __future__ import annotations

import json
from pathlib import Path

from django.db import transaction
from rest_framework.exceptions import ValidationError

from .. import seed_data as D
from ..models import Asset, Case, LayoutProfile, NodeShot, TopicType
from .planner import norm_entry, plan_shot

SCHEMA = "manga-factory/case-card@1"
INHERITED = ("style", "location", "scene_state", "camera", "must_not")


def load_card(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate_card(card: dict) -> None:
    problems = []
    if card.get("schema") != SCHEMA:
        problems.append(f"schema 应为 {SCHEMA}")
    for key in ("case_code", "surgery_type", "patient", "casting", "nodes"):
        if key not in card:
            problems.append(f"缺少字段 {key}")
    dirs = []
    for n in card.get("nodes", []):
        for k in ("key", "phase", "name", "target_dir", "shot"):
            if k not in n:
                problems.append(f"节点 {n.get('key') or n.get('name')} 缺少 {k}")
        dirs.append(n.get("target_dir"))
        for q in n.get("questions", []):
            if "target_dir" not in q:
                problems.append(f"考题 {q.get('number')} 缺少 target_dir")
            dirs.append(q.get("target_dir"))
    dup = {d for d in dirs if dirs.count(d) > 1}
    if dup:
        problems.append(f"target_dir 重复：{', '.join(sorted(dup))}")
    if problems:
        raise ValidationError({"card": problems})


def spec_from_shot(shot: dict) -> dict:
    return {
        "style_preset": shot.get("style", ""),
        "location": shot.get("location", ""),
        "scene_state": shot.get("scene_state", ""),
        "camera": shot.get("camera", ""),
        "action": shot.get("action", ""),
        "characters": [norm_entry(c) for c in shot.get("cast", [])],
        "items": [norm_entry(i) for i in shot.get("items", [])],
        "must_show": list(shot.get("must_show", [])),
        "must_not": list(shot.get("must_not", [])),
        "variants": shot.get("variants", 2),
        **({"alternatives": shot["alternatives"]} if shot.get("alternatives") else {}),
        **({"monitor": shot["monitor"]} if shot.get("monitor") else {}),
        **({"template": shot["template"]} if shot.get("template") else {}),
    }


def _merged(node_shot: dict, q_shot: dict | None) -> dict:
    if not q_shot:
        return dict(node_shot)
    merged = {k: node_shot[k] for k in INHERITED if k in node_shot}
    merged.update(q_shot)
    return merged


def iter_card_shots(card: dict):
    """Yield (node, question|None, merged shot dict) in game order."""
    for node in card.get("nodes", []):
        yield node, None, node["shot"]
        for q in node.get("questions", []):
            yield node, q, _merged(node["shot"], q.get("shot"))


def shot_spec_from_card(card: dict, target_dir: str) -> dict | None:
    for node, q, shot in iter_card_shots(card):
        if (q or node)["target_dir"] == target_dir:
            return spec_from_shot(shot)
    return None


def _patient_appearance(p: dict) -> str:
    parts = [p.get("appearance", "")]
    body = "，".join(x for x in [
        f"身高 {p['height_cm']} cm" if p.get("height_cm") else "",
        f"体重 {p['weight_kg']} kg" if p.get("weight_kg") else "",
        p.get("build", ""),
    ] if x)
    if body:
        parts.append(body)
    if p.get("visible_history"):
        parts.append(p["visible_history"])
    return "；".join(x for x in parts if x)


def _upsert_case_character(case, code, name, category, appearance, notes="", variants=()):
    base, created = Asset.objects.get_or_create(
        code=code, variant_label="", scope=Asset.Scope.CASE, case=case,
        defaults=dict(name=name, asset_type=Asset.Type.CHARACTER, category=category, transparent=True,
                      locked_appearance=appearance, correctness_notes=notes),
    )
    if not created:
        base.name, base.category, base.locked_appearance, base.correctness_notes = name, category, appearance, notes
        base.save(update_fields=["name", "category", "locked_appearance", "correctness_notes"])
    made = int(created)
    for label, vname, instruction, vnotes in variants:
        v, vc = Asset.objects.get_or_create(
            code=code, variant_label=label, scope=Asset.Scope.CASE, case=case,
            defaults=dict(name=vname, asset_type=Asset.Type.CHARACTER, category=category, parent=base,
                          transparent=True, variant_instruction=instruction, correctness_notes=vnotes),
        )
        if not vc:
            v.name, v.variant_instruction, v.correctness_notes = vname, instruction, vnotes
            v.save(update_fields=["name", "variant_instruction", "correctness_notes"])
        made += vc
    return made


def _ensure_pool_states(pool: str, states: list[dict]) -> int:
    """A pool patient (global, fictional) gets each clinical state as a global variant, shared by all cases."""
    base = Asset.objects.filter(code=pool, parent=None, scope=Asset.Scope.GLOBAL).first()
    if base is None:
        raise ValidationError({"patient": f"患者库里没有 {pool}"})
    made = 0
    for st in states:
        _, created = Asset.objects.get_or_create(
            code=pool, variant_label=st["key"], scope=Asset.Scope.GLOBAL,
            defaults=dict(name=f"{base.name} · {st.get('name', st['key'])}", asset_type=Asset.Type.CHARACTER,
                          category="patient", parent=base, transparent=True,
                          variant_instruction=st.get("description", ""), correctness_notes=st.get("correctness_notes", "")),
        )
        made += created
    return made


@transaction.atomic
def import_case_card(card: dict) -> tuple[Case, dict]:
    validate_card(card)
    topic = TopicType.objects.filter(code=card["surgery_type"]).first()
    if topic is None:
        raise ValidationError({"surgery_type": f"未知的题目类型（手术类型）：{card['surgery_type']}"})
    kit_spec = card.get("kit") or {}
    kit = [c for c in topic.kit if c not in kit_spec.get("remove", [])]
    kit += [c for c in kit_spec.get("add", []) if c not in kit]
    p = card["patient"]
    summary = "，".join(x for x in [
        f"{p.get('sex', '')}性" if p.get("sex") in ("男", "女") else p.get("sex", ""),
        f"{p['age']} 岁" if p.get("age") else "",
        f"{p['height_cm']} cm / {p['weight_kg']} kg" if p.get("height_cm") and p.get("weight_kg") else "",
        p.get("build", ""), f"手术部位：{p['surgical_site']}" if p.get("surgical_site") else "",
    ] if x)
    case, _ = Case.objects.update_or_create(
        code=card["case_code"],
        defaults=dict(
            title=card.get("title") or card["case_code"], surgery=card.get("surgery", ""), topic_type=topic,
            casting=card["casting"], kit=kit, card=card, patient_summary=summary,
            reference_prompt=(card.get("style") or {}).get("common_reference_prompt", ""),
        ),
    )
    if case.layout is None:
        case.layout = LayoutProfile.objects.filter(is_default=True).first()
        case.save(update_fields=["layout"])

    if p.get("pool"):
        made = _ensure_pool_states(p["pool"], p.get("states", []))
    else:
        made = _upsert_case_character(
            case, p.get("code", "patient"), p.get("name", "患者"), "patient", _patient_appearance(p), p.get("correctness_notes", ""),
            [(s["key"], f"患者 · {s.get('name', s['key'])}", s.get("description", ""), s.get("correctness_notes", ""))
             for s in p.get("states", [])],
        )
    poses = [(k, f"{{name}} · {label}", instr, "") for k, (label, instr) in D.POSES.items()]
    for ch in card.get("extra_characters", []):
        made += _upsert_case_character(
            case, ch["code"], ch["name"], ch.get("category", "other"), ch.get("appearance", ""), ch.get("correctness_notes", ""),
            [(k, n.format(name=ch["name"].split("（")[0]), i, x) for k, n, i, x in poses],
        )

    order, seen = 0, set()
    created = updated = 0
    for node, q, shot in iter_card_shots(card):
        order += 1 if q is None else 0
        target = (q or node)["target_dir"]
        seen.add(target)
        fields = dict(
            phase=node["phase"], node_key=node["key"], node_name=node["name"], node_order=order * 10,
            scene_key=node.get("scene_key", ""), question_number=q.get("number") if q else None,
            question_text=q.get("text", "") if q else "", mirror=bool(node.get("mirror")),
            description="\n".join(x for x in [node.get("description", ""), (q or {}).get("context", "")] if x),
            reference_prompt=shot.get("reference_prompt", ""), spec=spec_from_shot(shot),
        )
        obj, was_created = NodeShot.objects.update_or_create(case=case, target_dir=target, defaults=fields)
        created += was_created
        updated += not was_created
        plan_shot(obj)
    orphans = list(case.shots.exclude(target_dir__in=seen).values_list("target_dir", flat=True))
    return case, {"shots_created": created, "shots_updated": updated, "case_assets_created": made,
                  "kit_size": len(kit), "shots_not_in_card": orphans}
