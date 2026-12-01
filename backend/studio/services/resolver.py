"""Find the asset a shot needs, walking case -> topic type -> global."""
from __future__ import annotations

from dataclasses import dataclass

from django.db.models import Q

from ..models import Asset, Case


@dataclass
class Resolution:
    code: str
    variant: str
    asset: Asset | None
    exact_variant: bool  # False when we fell back to the base asset

    @property
    def found(self) -> bool:
        return self.asset is not None

    @property
    def ready(self) -> bool:
        return self.found and self.asset.status == Asset.Status.LOCKED and bool(self.asset.anchor_image)


def tiers(case: Case | None):
    out = []
    if case is not None:
        out.append(Q(scope=Asset.Scope.CASE, case=case))
        if case.topic_type_id:
            out.append(Q(scope=Asset.Scope.TOPIC, topic_type_id=case.topic_type_id))
    out.append(Q(scope=Asset.Scope.GLOBAL))
    return out


def resolve(code: str, variant: str = "", case: Case | None = None) -> Resolution:
    qs = Asset.objects.filter(code=code)
    if variant:
        for tier in tiers(case):
            hit = qs.filter(tier, variant_label=variant).first()
            if hit:
                return Resolution(code, variant, hit, True)
    for tier in tiers(case):
        hit = qs.filter(tier, variant_label="").first()
        if hit:
            return Resolution(code, variant, hit, not variant)
    return Resolution(code, variant, None, False)


def visible_assets(case: Case | None):
    """All assets usable from a case, with the case/topic ones shadowing global ones of the same code+variant."""
    seen, out = set(), []
    for tier in tiers(case):
        for a in Asset.objects.filter(tier).select_related("parent"):
            key = (a.code, a.variant_label)
            if key not in seen:
                seen.add(key)
                out.append(a)
    return out
