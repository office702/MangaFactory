"""Locking (定稿) assets and shots, and tracking what became stale."""
from __future__ import annotations

from django.db import transaction
from rest_framework.exceptions import ValidationError

from ..models import Asset, Candidate, LibraryImage, NodeShot
from .images import read_field, save_image_field, suffix_of
from .postprocess import remove_background


def _clear_redraw_tag(asset: Asset):
    """A new anchor picture answers the 需重新出图 flag set by sync_seed_assets."""
    if "需重新出图" in (asset.tags or []):
        asset.tags = [t for t in asset.tags if t != "需重新出图"]
        asset.save(update_fields=["tags"])


def _refresh_plans(asset: Asset):
    """Shots keep a snapshot of their asset match; re-match the ones that use this asset so statuses stay current."""
    from .planner import plan_shot

    shots = NodeShot.objects.filter(case=asset.case) if asset.case_id else NodeShot.objects.all()
    for shot in shots.select_related("case"):
        if any(r.get("code") == asset.code for r in (shot.reference_plan or [])):
            plan_shot(shot)


def _mark_dependents_stale(asset: Asset):
    """Shots with locked candidates generated from an older version of this asset become stale."""
    for shot in NodeShot.objects.filter(candidates__locked=True).distinct():
        for cand in shot.candidates.filter(locked=True).select_related("batch"):
            for ref in cand.batch.references:
                if ref["kind"] == "asset" and ref["id"] == asset.id and ref["version"] < asset.version:
                    if not shot.stale:
                        shot.stale = True
                        shot.save(update_fields=["stale"])
                    break


@transaction.atomic
def lock_asset_candidate(candidate: Candidate) -> Asset:
    if candidate.asset_id is None or candidate.status != Candidate.Status.OK:
        raise ValidationError("该候选图不属于资产或未生成成功")
    asset = candidate.asset
    data = read_field(candidate.image)
    save_image_field(asset.anchor_image, data, f"{asset.code}-{asset.variant_label or 'base'}-v{asset.version + 1}.png")
    alpha = read_field(candidate.transparent_image)
    if alpha:
        save_image_field(asset.anchor_transparent, alpha, f"{asset.code}-{asset.variant_label or 'base'}-v{asset.version + 1}-alpha.png")
    asset.version += 1
    asset.status = Asset.Status.LOCKED
    asset.locked_candidate = candidate
    asset.save()
    asset.candidates.exclude(pk=candidate.pk).update(locked=False)
    Candidate.objects.filter(pk=candidate.pk).update(locked=True)
    _clear_redraw_tag(asset)
    _mark_dependents_stale(asset)
    _refresh_plans(asset)
    return asset


@transaction.atomic
def lock_asset_from_library(asset: Asset, lib: LibraryImage) -> Asset:
    data = read_field(lib.image)
    save_image_field(asset.anchor_image, data, f"{asset.code}-{asset.variant_label or 'base'}-v{asset.version + 1}{suffix_of(lib.image.name)}")
    if asset.transparent:
        save_image_field(asset.anchor_transparent, remove_background(data), f"{asset.code}-v{asset.version + 1}-alpha.png")
    asset.version += 1
    asset.status = Asset.Status.LOCKED
    asset.locked_candidate = None
    asset.source = lib.source
    asset.privacy_status = lib.privacy_status
    asset.save()
    asset.references.add(lib)
    asset.candidates.update(locked=False)
    _clear_redraw_tag(asset)
    _mark_dependents_stale(asset)
    _refresh_plans(asset)
    return asset


@transaction.atomic
def set_shot_candidate_locked(candidate: Candidate, locked: bool) -> NodeShot:
    if candidate.shot_id is None or candidate.status != Candidate.Status.OK:
        raise ValidationError("该候选图不属于画面或未生成成功")
    Candidate.objects.filter(pk=candidate.pk).update(locked=locked, rejected=False if locked else candidate.rejected)
    shot = candidate.shot
    if shot.candidates.filter(locked=True).exists():
        shot.status = NodeShot.Status.LOCKED
        if locked:
            shot.stale = False
    else:
        shot.status = NodeShot.Status.REVIEWING
        shot.stale = False
    shot.save(update_fields=["status", "stale"])
    return shot
