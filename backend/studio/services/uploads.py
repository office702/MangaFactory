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
