"""Video clips: submit to the provider, poll until done, keep the MP4 (provider URLs expire in 24 h).

The task id is stored as soon as the provider accepts the job, so `run_clip` can be called again
after a restart and resumes polling instead of submitting (and paying for) a second video.
"""
from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import close_old_connections, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from ..models import Candidate, NodeShot, VideoClip
from ..providers.base import ProviderError
from ..providers.video import QWEN_VIDEO_MODELS, RATIOS, RESOLUTIONS, get_video_provider, video_available

log = logging.getLogger("studio")
_pool: ThreadPoolExecutor | None = None
_pool_lock = threading.Lock()
_running: set[int] = set()

POLL_INTERVAL = 10
TIMEOUT = 30 * 60

DEFAULT_MOTION = (
    "保持画面构图、机位、人物外貌和场景布置与首帧一致；镜头稳定或极缓慢推近；"
    "人物做自然、克制的小幅动作（呼吸、眨眼、视线移动、手部轻微操作），监护仪等设备正常工作；"
    "写实临床纪实风格，光线不变，画面中不出现文字、字幕或水印"
)


def _executor() -> ThreadPoolExecutor:
    global _pool
    with _pool_lock:
        if _pool is None:
            _pool = ThreadPoolExecutor(max_workers=settings.VIDEO_THREADS, thread_name_prefix="video")
        return _pool


def start_clip(shot: NodeShot, *, candidate_id=None, prompt: str = "", model: str = "", duration=5,
               resolution: str = "720P", ratio: str = "adaptive", audio: bool = False) -> VideoClip:
    if not video_available():
        raise ValidationError("未配置 QWEN_API_KEY，无法生成视频")
    model = model or settings.QWEN_VIDEO_MODEL
    if model not in QWEN_VIDEO_MODELS:
        raise ValidationError({"model": f"未知视频模型：{model}"})
    if resolution not in RESOLUTIONS:
        raise ValidationError({"resolution": f"分辨率只能是 {'/'.join(RESOLUTIONS)}"})
    if ratio not in RATIOS:
        raise ValidationError({"ratio": "不支持的画幅"})
    try:
        duration = int(duration)
    except (TypeError, ValueError):
        raise ValidationError({"duration": "时长必须是整数秒"})
    max_d = QWEN_VIDEO_MODELS[model][1]
    if not 2 <= duration <= max_d:
        raise ValidationError({"duration": f"{model} 时长为 2–{max_d} 秒"})

    cands = Candidate.objects.filter(shot=shot, status=Candidate.Status.OK)
    if candidate_id:
        cand = cands.filter(pk=candidate_id).first()
        if cand is None:
            raise ValidationError({"candidate_id": "该画面下没有这张成功的候选图"})
    else:
        cand = cands.filter(locked=True).order_by("-created_at").first()
        if cand is None:
            raise ValidationError("请先定稿一张画面，或指定一张候选图作为首帧")
    clip = VideoClip.objects.create(
        shot=shot, source_candidate=cand, provider="qwen-video", model=model,
        prompt=(prompt or "").strip() or DEFAULT_MOTION,
        params={"duration": duration, "resolution": resolution, "ratio": ratio, "audio": bool(audio)},
    )
    dispatch_clip(clip.id)
    return clip


def dispatch_clip(clip_id: int):
    mode = settings.TASK_RUNNER
    if mode == "sync":
        run_clip(clip_id)
    elif mode == "celery":
        from ..tasks import run_clip_task

        transaction.on_commit(lambda: run_clip_task.delay(clip_id))
    else:
        transaction.on_commit(lambda: _executor().submit(_run_in_thread, clip_id))


def _run_in_thread(clip_id: int):
    close_old_connections()
    try:
        run_clip(clip_id)
    except Exception:
        log.exception("video clip %s crashed", clip_id)
        _fail(clip_id, "内部错误，详见日志")
    finally:
        close_old_connections()


def _fail(clip_id: int, error: str):
    VideoClip.objects.filter(pk=clip_id).update(status=VideoClip.Status.FAILED, error=error[:2000], finished_at=timezone.now())


def run_clip(clip_id: int, *, poll_interval: float | None = None, timeout: float = TIMEOUT):
    if clip_id in _running:
        return
    _running.add(clip_id)
    try:
        _run_clip(clip_id, POLL_INTERVAL if poll_interval is None else poll_interval, timeout)
    finally:
        _running.discard(clip_id)


def _run_clip(clip_id: int, poll_interval: float, timeout: float):
    clip = VideoClip.objects.select_related("source_candidate").get(pk=clip_id)
    if clip.status == VideoClip.Status.DONE:
        return
    try:
        provider = get_video_provider()
    except ProviderError as exc:
        _fail(clip_id, str(exc))
        return
    p = clip.params
    if not clip.task_id:
        cand = clip.source_candidate
        if cand is None or not cand.image:
            _fail(clip_id, "首帧图片已不存在")
            return
        try:
            first = Path(cand.image.path).read_bytes()
            task_id = provider.submit(clip.model, clip.prompt, first, duration=p.get("duration", 5),
                                      resolution=p.get("resolution", "720P"), ratio=p.get("ratio", "adaptive"),
                                      audio=p.get("audio", False))
        except (OSError, ProviderError) as exc:
            _fail(clip_id, str(exc))
            return
        clip.task_id = task_id
        clip.status = VideoClip.Status.RUNNING
        clip.error = ""
        clip.save(update_fields=["task_id", "status", "error"])
    else:
        VideoClip.objects.filter(pk=clip_id).update(status=VideoClip.Status.RUNNING, error="")

    deadline = time.time() + timeout
    misses = 0
    while True:
        res = None
        try:
            res = provider.poll(clip.task_id)
            misses = 0
        except ProviderError as exc:
            misses += 1
            if not exc.retryable or misses >= 5:
                _fail(clip_id, f"查询失败：{exc}")
                return
        if res and res.status == "SUCCEEDED":
            try:
                data = provider.download(res.video_url)
            except ProviderError as exc:
                _fail(clip_id, str(exc))
                return
            clip.video.save(f"v{clip.id}-{clip.model}.mp4", ContentFile(data), save=False)
            clip.status = VideoClip.Status.DONE
            clip.usage = res.usage
            clip.duration = float(res.usage.get("output_video_duration") or res.usage.get("duration") or p.get("duration", 0))
            clip.finished_at = timezone.now()
            clip.error = ""
            clip.save(update_fields=["video", "status", "usage", "duration", "finished_at", "error"])
            return
        if res and res.status in ("FAILED", "CANCELED", "UNKNOWN"):
            _fail(clip_id, f"视频生成{res.status}：{res.error}")
            return
        if time.time() > deadline:
            # Leave it RUNNING with its task id: "继续查询" picks it up later.
            VideoClip.objects.filter(pk=clip_id).update(error=f"超过 {int(timeout // 60)} 分钟仍未完成，可稍后点「继续查询」")
            return
        time.sleep(poll_interval)


def resume_clip(clip: VideoClip):
    """Poll again (after a restart or a timeout). Never resubmits a job that already has a task id."""
    if clip.status == VideoClip.Status.DONE:
        raise ValidationError("该视频已完成")
    if clip.id in _running:
        return
    if not clip.task_id and clip.status == VideoClip.Status.FAILED:
        raise ValidationError("任务提交前就失败了，请重新生成")
    VideoClip.objects.filter(pk=clip.id).update(status=VideoClip.Status.RUNNING, error="", finished_at=None)
    dispatch_clip(clip.id)
