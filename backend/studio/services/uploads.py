"""Finished pictures made outside the workbench (by a colleague / another tool) -> candidates of a shot."""
from __future__ import annotations

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from ..models import Candidate, GenerationBatch, NodeShot
from .images import open_image

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}


def add_shot_uploads(shot: NodeShot, files: list[tuple[str, bytes]], *, lock: bool = False, note: str = "") -> GenerationBatch:
    """Store each picture as an OK candidate of `shot` (optionally finalizing them all).

    `files` is [(file name, bytes)]. The batch records where the pictures came from instead of a prompt.
    """
    from . import locking
    from .runner import _finish_targets, _store_candidate

    if not files:
        raise ValidationError("没有收到图片")
    for name, data in files:
        try:
            open_image(data).verify()
        except Exception:
            raise ValidationError(f"不是有效的图片：{name}")
    names = [n for n, _ in files]
    with transaction.atomic():
        batch = GenerationBatch.objects.create(
            kind=GenerationBatch.Kind.UPLOAD, shot=shot, provider="upload",
            prompt=note.strip() or "外部上传的成品画面：" + "、".join(names)[:500],
            params={"_label": str(shot), "files": names}, n=len(files),
            status=GenerationBatch.Status.DONE, progress=len(files), finished_at=timezone.now(),
        )
        for i, (name, data) in enumerate(files):
            cand = Candidate.objects.create(batch=batch, shot=shot, index=i, attempts=1)
            _store_candidate(cand, data, transparent=False)
    _finish_targets(batch)
    if lock:
        for cand in batch.candidates.all():
            locking.set_shot_candidate_locked(cand, True)
    return batch


def game_examples(shot: NodeShot):
    """Existing game pictures for this shot's folder (imported into the library).

    A case built from a case card (e.g. a copy like lmx-liver-demo) has no pictures of its own,
    so fall back to any game picture in the same folder.
    """
    from ..models import LibraryImage

    def pick(qs):
        direct = list(qs.filter(target_dir=shot.target_dir).exclude(tags__icontains="placeholder"))
        # pictures the game reuses from another folder (stored once, folder recorded in also_dirs)
        reused = [lib for lib in qs.exclude(target_dir=shot.target_dir).exclude(also_dirs=[])
                  if shot.target_dir in (lib.also_dirs or []) and "placeholder" not in (lib.tags or [])]
        return sorted(direct + reused, key=lambda lib: lib.id)

    found = pick(LibraryImage.objects.filter(case=shot.case))
    if not found:
        found = pick(LibraryImage.objects.filter(kind=LibraryImage.Kind.EXAMPLE_CG))
    return found


def used_library_ids(shot: NodeShot) -> set[int]:
    ids: set[int] = set()
    for p in shot.batches.filter(kind=GenerationBatch.Kind.UPLOAD).values_list("params", flat=True):
        ids.update((p or {}).get("source_library_ids", []))
    return ids


def add_library_candidates(shot: NodeShot, libs, *, lock: bool = False) -> GenerationBatch | None:
    """Game pictures already in the library -> candidates of `shot` (skips ones added before)."""
    from pathlib import Path

    used = used_library_ids(shot)
    libs = [lib for lib in libs if lib.id not in used]
    if not libs:
        return None
    batch = add_shot_uploads(shot, [(Path(lib.image.name).name, Path(lib.image.path).read_bytes()) for lib in libs],
                             lock=lock, note="healthcaregame 游戏原图：" + "、".join(lib.title for lib in libs)[:500])
    batch.provider = "healthcaregame"
    batch.params = {**batch.params, "source_library_ids": [lib.id for lib in libs]}
    batch.save(update_fields=["provider", "params"])
    return batch
