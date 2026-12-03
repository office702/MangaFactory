"""Build a complete test example for a case with the mock provider.

1. import the case card and the game's existing pictures (library)
2. lock scene anchors from existing empty-room pictures where the game has them
3. generate (mock) and lock every asset the shots need: actors in their poses, the patient's
   clinical states, extra characters, instruments, remaining scenes — tagged 临时锚点
4. for every shot: auto layout -> collage draft -> collage-refine generation (left for review)

Real portraits / photos replace the temporary anchors later through the normal lock flow.
"""
from __future__ import annotations

from pathlib import Path

from django.conf import settings

from ..models import Asset, Candidate, LibraryImage, NodeShot
from . import locking, runner
from .cardimport import import_case_card, load_card
from .compose import compose_shot
from .importer import import_game_images
from .planner import plan_shot
from .seed import seed_defaults

TEMP_TAG = "临时锚点"

# Existing pictures in the game that show empty rooms (no people) -> scene anchors.
SCENE_FROM_LIBRARY = {
    ("or_standard", ""): "1-术前/2-麻醉前准备/空手术室.webp",
    ("or_standard", "empty"): "1-术前/2-麻醉前准备/node-02-empty-or-v3.png",
    ("or_standard", "ready"): "1-术前/2-麻醉前准备/node-02-empty-or-alt.png",
    ("or_standard", "in_surgery"): "1-术前/2-麻醉前准备/node-02-empty-or-v3.png",
}


def _tag(asset: Asset):
    if TEMP_TAG not in asset.tags:
        asset.tags = [*asset.tags, TEMP_TAG]
        asset.save(update_fields=["tags"])


def _ensure_locked(asset: Asset, log) -> bool:
    asset.refresh_from_db()
    if asset.status == Asset.Status.LOCKED and asset.anchor_image:
        return True
    if asset.parent_id:
        if not _ensure_locked(Asset.objects.get(pk=asset.parent_id), log):
            return False
        asset = Asset.objects.select_related("parent").get(pk=asset.pk)  # parent is locked now
    batch = runner.start_asset_generation(asset, n=1, provider="mock")
    cand = batch.candidates.filter(status=Candidate.Status.OK).first()
    if cand is None:
        log(f"  ! 生成失败：{asset}")
        return False
    locking.lock_asset_candidate(cand)
    _tag(asset)
    return True


def build_demo(card_path: Path, game_dir: Path | None, with_cg: bool = True, log=print) -> dict:
    previous_runner = settings.TASK_RUNNER
    settings.TASK_RUNNER = "sync"  # run every generation inline, in order
    try:
        seed_defaults()
        case, stats = import_case_card(load_card(card_path))
        log(f"病例卡导入：{stats}")
        if game_dir and Path(game_dir).exists():
            log(f"素材库导入：{import_game_images(Path(game_dir), case.code)}")

        for (code, variant), title in SCENE_FROM_LIBRARY.items():
            asset = Asset.objects.filter(code=code, variant_label=variant, scope=Asset.Scope.GLOBAL).first()
            lib = LibraryImage.objects.filter(title=title).first()
            if asset and lib and asset.status != Asset.Status.LOCKED:
                locking.lock_asset_from_library(asset, lib)
                _tag(asset)
                log(f"场景锚点（现有游戏图）：{asset.name} ← {title}")

        needed = set()
        for shot in case.shots.all():
            for row in shot.reference_plan:
                if row["asset_id"] and row["status"] in ("unlocked", "missing", "ready", "over_limit"):
                    needed.add(row["asset_id"])
        made = 0
        for asset in Asset.objects.filter(id__in=needed).select_related("parent").order_by("parent_id", "id"):
            if asset.status != Asset.Status.LOCKED:
                if _ensure_locked(asset, log):
                    made += 1
        log(f"临时资产生成并定稿：{made} 个")

        drafts = cgs = 0
        for shot in case.shots.order_by("node_order", "question_number"):
            plan_shot(shot)
            compose_shot(shot, relayout=True)
            drafts += 1
            if with_cg:
                runner.start_cg_generation(shot, n=1, provider="mock", mode=NodeShot.Mode.COLLAGE)
                cgs += 1
        log(f"拼版草图：{drafts} 张；拼版重绘候选：{cgs} 张")
        uncast = sorted({r["cast_role"] for s in case.shots.all() for r in s.reference_plan if r["status"] == "uncast"})
        return {"case": case.code, "assets_made": made, "drafts": drafts, "cg": cgs, "uncast_roles": uncast}
    finally:
        settings.TASK_RUNNER = previous_runner
