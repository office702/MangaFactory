"""Idempotent seeding: creates what is missing, never overwrites edits."""
from __future__ import annotations

from django.db import transaction

from .. import seed_data as D
from ..models import Asset, LayoutProfile, StylePreset, TopicType


def _asset(spec: dict, scope: str, topic_type=None, case=None) -> int:
    variants = list(spec.get("variants", []))
    fields = {k: v for k, v in spec.items() if k not in ("code", "variants")}
    fields.setdefault("transparent", spec["asset_type"] in ("character", "item"))
    base, created = Asset.objects.get_or_create(
        code=spec["code"], variant_label="", scope=scope, topic_type=topic_type, case=case, defaults=fields
    )
    made = int(created)
    # Actors (non-patient characters) get the standard pose set.
    if spec["asset_type"] == "character" and spec.get("category") != "patient" and "tags" in spec and "actor" in spec["tags"]:
        variants += [{"label": k, "name": f"{base.name.split('（')[0]} · {label}", "instruction": instr}
                     for k, (label, instr) in D.POSES.items()]
    for v in variants:
        _, vc = Asset.objects.get_or_create(
            code=spec["code"], variant_label=v["label"], scope=scope, topic_type=topic_type, case=case,
            defaults=dict(name=v["name"], asset_type=base.asset_type, category=base.category, parent=base,
                          variant_instruction=v.get("instruction", ""), correctness_notes=v.get("correctness_notes", ""),
                          tags=list(spec.get("tags", [])), transparent=base.transparent),
        )
        made += vc
    return made


@transaction.atomic
def seed_defaults() -> dict:
    stats = {"style_presets": 0, "layouts": 0, "topic_types": 0, "assets": 0}
    for p in D.STYLE_PRESETS:
        _, c = StylePreset.objects.get_or_create(code=p["code"], defaults={**p, "negative_rules": list(D.NEGATIVE_COMMON)})
        stats["style_presets"] += c
    _, c = LayoutProfile.objects.get_or_create(code=D.LAYOUT["code"], defaults=D.LAYOUT)
    stats["layouts"] += c
    topic, c = TopicType.objects.get_or_create(
        code=D.TOPIC_TYPE["code"], defaults={**D.TOPIC_TYPE, "step_template": D.STEP_TEMPLATE, "kit": D.TOPIC_KIT}
    )
    stats["topic_types"] += c
    for spec in D.GLOBAL_ASSETS:
        stats["assets"] += _asset(spec, Asset.Scope.GLOBAL)
    for spec in D.TOPIC_ASSETS:
        stats["assets"] += _asset(spec, Asset.Scope.TOPIC, topic)
    return stats
