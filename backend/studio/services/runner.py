"""Generation batches: create (snapshot prompt + references), dispatch, run with per-image isolation."""
from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from django.conf import settings
from django.db import close_old_connections, transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from ..models import Asset, Candidate, GenerationBatch, LibraryImage, NodeShot, ReviewAnnotation
from ..providers import ProviderError, RefImage, get_provider
from ..providers.base import Region
from . import prompt_builder
from .images import make_thumbnail, read_field, save_image_field
from .postprocess import remove_background

log = logging.getLogger("studio")
_pool: ThreadPoolExecutor | None = None
_pool_lock = threading.Lock()

MAX_N = 8


def _executor() -> ThreadPoolExecutor:
    global _pool
    with _pool_lock:
        if _pool is None:
            _pool = ThreadPoolExecutor(max_workers=settings.TASK_THREADS, thread_name_prefix="gen")
        return _pool


def _check_privacy(provider, refs: list[dict]):
    """Never send unreviewed library images (possibly real patient photos) to an external API."""
    if not getattr(provider, "external", True):
        return
    lib_ids = [r["id"] for r in refs if r["kind"] == "library"]
    blocked = LibraryImage.objects.filter(id__in=lib_ids).exclude(
        privacy_status__in=[LibraryImage.Privacy.CLEAN, LibraryImage.Privacy.DEIDENTIFIED]
    )
    if blocked.exists():
        names = "、".join(blocked.values_list("title", flat=True)[:5])
        raise ValidationError(f"以下素材未通过隐私审核，不能发送给外部模型：{names}")


def _make_batch(kind, built, *, n, provider_name, asset=None, shot=None, base_candidate=None, extra_params=None):
    try:
        provider = get_provider(provider_name)
    except KeyError as exc:
        raise ValidationError(str(exc.args[0]))
    n = max(1, min(int(n or 1), MAX_N))
    refs = built.references
    caps = provider.capabilities
    non_base = [r for r in refs if r["role"] != "base"]
    if len(non_base) > caps.max_references:
        raise ValidationError(f"参考图 {len(non_base)} 张，超过 {provider.name} 的上限 {caps.max_references} 张")
    _check_privacy(provider, refs)
    params = {**built.params, **(extra_params or {})}
    with transaction.atomic():
        batch = GenerationBatch.objects.create(
            kind=kind, asset=asset, shot=shot, base_candidate=base_candidate, provider=provider.name,
            prompt=built.prompt, negative_prompt=built.negative, references=refs, params=params, n=n,
        )
        Candidate.objects.bulk_create(
            [Candidate(batch=batch, asset=asset, shot=shot, index=i) for i in range(n)]
        )
        if asset is not None:
            Asset.objects.filter(pk=asset.pk).exclude(status=Asset.Status.LOCKED).update(status=Asset.Status.GENERATING)
        if shot is not None:
            NodeShot.objects.filter(pk=shot.pk).exclude(status=NodeShot.Status.LOCKED).update(
                status=NodeShot.Status.GENERATING, prompt=built.prompt
            )
    dispatch(batch.id)
    return batch


def start_asset_generation(asset: Asset, n=2, provider=None, prompt_override: str = "") -> GenerationBatch:
    if asset.parent_id:
        parent = asset.parent
        if parent.status != Asset.Status.LOCKED or not parent.anchor_image:
            raise ValidationError(f"差分需要先定稿主资产「{parent.name}」")
        built = prompt_builder.build_variant_prompt(asset)
        kind = GenerationBatch.Kind.VARIANT
    else:
        built = prompt_builder.build_asset_prompt(asset)
        kind = GenerationBatch.Kind.ASSET
    if prompt_override.strip():
        built.prompt = prompt_override.strip()
    return _make_batch(kind, built, n=n, provider_name=provider, asset=asset,
                       extra_params={"_label": asset.name, "_subject": prompt_builder.subject_hint(asset)})


def _boxed_copy(lib: LibraryImage, box: dict | None) -> str:
    """Source picture with the target outlined in red (the prompt refers to "the red box")."""
    from PIL import ImageDraw

    from .images import open_image

    img = open_image(Path(lib.image.path).read_bytes()).convert("RGB")
    if box:
        w, h = img.size
        lw = max(3, w // 300)
        rect = [int(box["x"] * w), int(box["y"] * h), int((box["x"] + box["w"]) * w), int((box["y"] + box["h"]) * h)]
        ImageDraw.Draw(img).rectangle(rect, outline=(230, 20, 20), width=lw)
    out_dir = Path(settings.MEDIA_ROOT) / "extract"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"lib{lib.id}-{int(time.time() * 1000)}.png"
    img.save(path)
    return str(path)


def _clean_box(box) -> dict | None:
    if not box:
        return None
    try:
        x, y, w, h = (float(box[k]) for k in ("x", "y", "w", "h"))
    except (KeyError, TypeError, ValueError):
        raise ValidationError({"box": "框选区域格式错误"})
    x, y = min(max(x, 0.0), 1.0), min(max(y, 0.0), 1.0)
    w, h = min(max(w, 0.0), 1.0 - x), min(max(h, 0.0), 1.0 - y)
    if w < 0.02 or h < 0.02:
        raise ValidationError({"box": "框选区域太小"})
    return {"x": round(x, 4), "y": round(y, 4), "w": round(w, 4), "h": round(h, 4)}


def start_extraction(asset: Asset, lib: LibraryImage, box=None, note: str = "", n=2, provider=None, prompt_override: str = "") -> GenerationBatch:
    """Lift a person / item out of an existing generated picture into this asset (completing hidden parts)."""
    box = _clean_box(box)
    built = prompt_builder.build_extract_prompt(asset, lib, box, note)
    if prompt_override.strip():
        built.prompt = prompt_override.strip()
    # The model sees the outlined copy; the record keeps pointing at the library image for privacy checks.
    built.references[0]["path"] = _boxed_copy(lib, box) if box else lib.image.path
    return _make_batch(
        GenerationBatch.Kind.EXTRACT, built, n=n, provider_name=provider, asset=asset,
        extra_params={"_label": f"{asset.name} ← {lib.title}", "source_library_id": lib.id, "box": box},
    )


def start_cg_generation(shot: NodeShot, n=None, provider=None, prompt_override: str = "", mode: str | None = None) -> GenerationBatch:
    if not shot.spec:
        raise ValidationError("请先规划该画面（步骤 ①②④）")
    missing = [r["code"] + (f"@{r['variant']}" if r["variant"] else "") for r in shot.reference_plan if r["status"] in ("missing", "unlocked", "uncast")]
    mode = mode or shot.mode
    if mode == NodeShot.Mode.COLLAGE:
        from .compose import compose_shot

        compose_shot(shot)  # re-render with the current layout and anchors
        built = prompt_builder.build_collage_prompt(shot, shot.draft_image.path)
    else:
        built = prompt_builder.build_cg_prompt(shot)
    if prompt_override.strip():
        built.prompt = prompt_override.strip()
    n = n or shot.spec.get("variants", 2)
    return _make_batch(
        GenerationBatch.Kind.CG, built, n=n, provider_name=provider, shot=shot,
        extra_params={"_label": str(shot), "missing_assets": missing, "mode": mode},
    )


def start_region_edit(candidate: Candidate, annotation_ids=None, instruction="", n=1, provider=None) -> GenerationBatch:
    if candidate.status != Candidate.Status.OK or not candidate.image:
        raise ValidationError("只能修改生成成功的候选图")
    anns = candidate.annotations.filter(resolved=False)
    if annotation_ids:
        anns = anns.filter(id__in=annotation_ids)
    anns = list(anns)
    if not anns and not instruction.strip():
        raise ValidationError("请先框选要修改的区域，或填写修改说明")
    prompt, regions = prompt_builder.build_region_edit_prompt(anns, instruction)
    base_ref = {"index": 0, "role": "base", "label": "待修改的原图", "kind": "candidate", "id": candidate.id,
                "version": 0, "path": candidate.image.path}
    # Keep the same asset references the original batch used, so fixes follow the locked look.
    refs = [base_ref] + [r for r in candidate.batch.references if r["role"] != "base"]
    built = prompt_builder.BuiltPrompt(prompt=prompt, references=refs, params={"regions": regions, "annotation_ids": [a.id for a in anns]})
    return _make_batch(
        GenerationBatch.Kind.EDIT, built, n=n, provider_name=provider,
        asset=candidate.asset, shot=candidate.shot, base_candidate=candidate,
        extra_params={"_label": "局部修改"},
    )


def dispatch(batch_id: int):
    mode = settings.TASK_RUNNER
    if mode == "sync":
        run_batch(batch_id)
    elif mode == "celery":
        from ..tasks import run_batch_task

        transaction.on_commit(lambda: run_batch_task.delay(batch_id))
    else:
        transaction.on_commit(lambda: _executor().submit(_run_in_thread, batch_id))


def _run_in_thread(batch_id: int):
    close_old_connections()
    try:
        run_batch(batch_id)
    except Exception:
        log.exception("batch %s crashed", batch_id)
        GenerationBatch.objects.filter(pk=batch_id).update(status=GenerationBatch.Status.FAILED, error="内部错误，详见日志", finished_at=timezone.now())
    finally:
        close_old_connections()


def _load_refs(batch: GenerationBatch) -> tuple[RefImage | None, list[RefImage]]:
    base, refs = None, []
    for r in batch.references:
        data = Path(r["path"]).read_bytes()
        img = RefImage(index=r["index"], role=r["role"], label=r["label"], data=data)
        if r["role"] == "base":
            base = img
        else:
            refs.append(img)
    return base, refs


def run_batch(batch_id: int):
    batch = GenerationBatch.objects.select_related("asset", "shot").get(pk=batch_id)
    GenerationBatch.objects.filter(pk=batch_id).update(status=GenerationBatch.Status.RUNNING)
    provider = get_provider(batch.provider)
    try:
        base, refs = _load_refs(batch)
    except OSError as exc:
        GenerationBatch.objects.filter(pk=batch_id).update(status=GenerationBatch.Status.FAILED, error=f"参考图读取失败：{exc}", finished_at=timezone.now())
        Candidate.objects.filter(batch_id=batch_id).update(status=Candidate.Status.FAILED, error=str(exc))
        _finish_targets(batch)
        return
    p = batch.params
    transparent = bool(batch.asset and batch.asset.transparent)
    for cand in batch.candidates.order_by("index"):
        seed = int(time.time() * 1000) % 2_000_000_000 + cand.index
        last_error = ""
        for attempt in range(1, settings.GENERATION_MAX_RETRIES + 2):
            Candidate.objects.filter(pk=cand.pk).update(attempts=attempt)
            call_params = {**p, "_candidate_index": cand.index, "_attempt": attempt}
            try:
                if base is not None:
                    regions = [Region(**r) for r in p.get("regions", [])] or None
                    result = provider.edit_image(base, batch.prompt, refs, regions=regions, seed=seed, params=call_params)
                else:
                    result = provider.generate_image(
                        batch.prompt, refs, width=p.get("width", 1024), height=p.get("height", 1024),
                        aspect_ratio=p.get("aspect_ratio", "1:1"), negative_prompt=batch.negative_prompt,
                        seed=seed, params=call_params,
                    )
                _store_candidate(cand, result.data, transparent)
                last_error = ""
                break
            except ProviderError as exc:
                last_error = str(exc)
                if not exc.retryable:
                    break
            except Exception as exc:  # isolate: one bad image never kills the batch
                log.exception("candidate %s attempt %s failed", cand.pk, attempt)
                last_error = f"{type(exc).__name__}: {exc}"
            time.sleep(_retry_delay(attempt, last_error))
        if last_error:
            Candidate.objects.filter(pk=cand.pk).update(status=Candidate.Status.FAILED, error=last_error)
        GenerationBatch.objects.filter(pk=batch_id).update(progress=F("progress") + 1)

    ok = batch.candidates.filter(status=Candidate.Status.OK).count()
    status = (
        GenerationBatch.Status.DONE if ok == batch.n
        else GenerationBatch.Status.PARTIAL if ok
        else GenerationBatch.Status.FAILED
    )
    errors = "；".join(batch.candidates.exclude(error="").values_list("error", flat=True)[:3])
    GenerationBatch.objects.filter(pk=batch_id).update(status=status, error=errors, finished_at=timezone.now())
    if ok and batch.kind == GenerationBatch.Kind.EDIT and batch.params.get("annotation_ids"):
        ReviewAnnotation.objects.filter(id__in=batch.params["annotation_ids"]).update(resolved=True)
    _finish_targets(batch)


def _retry_delay(attempt: int, error: str) -> float:
    """Back off before a retry; rate limits (429 / Throttling) need a longer pause than a flaky call."""
    if settings.TESTING:
        return 0
    if "Throttling" in error or "rate limit" in error.lower() or "429" in error:
        return 15 * attempt
    return min(2 ** attempt, 8)


def _store_candidate(cand: Candidate, data: bytes, transparent: bool):
    from .images import open_image

    img = open_image(data)
    save_image_field(cand.image, data, f"c{cand.batch_id}-{cand.index}.png")
    if transparent:
        save_image_field(cand.transparent_image, remove_background(data), f"c{cand.batch_id}-{cand.index}-alpha.png")
    save_image_field(cand.thumbnail, make_thumbnail(read_field(cand.transparent_image) or data), f"c{cand.batch_id}-{cand.index}.webp")
    cand.width, cand.height = img.size
    cand.status = Candidate.Status.OK
    cand.error = ""
    cand.save(update_fields=["image", "transparent_image", "thumbnail", "width", "height", "status", "error"])


def _finish_targets(batch: GenerationBatch):
    if batch.asset_id:
        a = Asset.objects.get(pk=batch.asset_id)
        if a.status != Asset.Status.LOCKED:
            a.status = Asset.Status.CANDIDATE if a.candidates.filter(status=Candidate.Status.OK).exists() else Asset.Status.DRAFT
            a.save(update_fields=["status"])
    if batch.shot_id:
        s = NodeShot.objects.get(pk=batch.shot_id)
        if s.status != NodeShot.Status.LOCKED:
            s.status = NodeShot.Status.REVIEWING if s.candidates.filter(status=Candidate.Status.OK).exists() else NodeShot.Status.PLANNED
            s.save(update_fields=["status"])
