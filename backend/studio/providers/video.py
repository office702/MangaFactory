"""Video providers. Generation takes minutes, so the contract is submit → poll, and the caller keeps
the task id (a restart can resume polling instead of paying for a second video)."""
from __future__ import annotations

from dataclasses import dataclass, field

from django.conf import settings

from .base import ProviderError
from .qwen import QwenClient, data_url

# model -> (label, max duration seconds)
QWEN_VIDEO_MODELS = {
    "happywan-prime": ("HappyWan Prime（快）", 45),
    "happywan": ("HappyWan（标准）", 45),
    "wan3.0-video": ("Wan 3.0", 30),
    "wan3.0-video-prime": ("Wan 3.0 Prime", 30),
}
RESOLUTIONS = ("480P", "720P", "1080P")
RATIOS = ("adaptive", "16:9", "9:16", "4:3", "3:4", "1:1", "21:9")


@dataclass
class VideoPoll:
    status: str  # PENDING / RUNNING / SUCCEEDED / FAILED / CANCELED / UNKNOWN
    video_url: str = ""
    error: str = ""
    usage: dict = field(default_factory=dict)


class QwenVideoProvider:
    name = "qwen-video"
    label = "千问视频"
    path = "services/aigc/video-generation/video-synthesis"

    def __init__(self, client: QwenClient | None = None):
        self._client = client

    @property
    def client(self) -> QwenClient:
        if self._client is None:
            self._client = QwenClient()
        return self._client

    @staticmethod
    def models() -> list[dict]:
        return [{"name": k, "label": v[0], "max_duration": v[1], "default": k == settings.QWEN_VIDEO_MODEL}
                for k, v in QWEN_VIDEO_MODELS.items()]

    def submit(self, model: str, prompt: str, first_frame: bytes | None = None, *, duration: int = 5,
               resolution: str = "720P", ratio: str = "adaptive", audio: bool = False, seed: int | None = None) -> str:
        if model not in QWEN_VIDEO_MODELS:
            raise ProviderError(f"未知视频模型：{model}", retryable=False)
        inp: dict = {"prompt": prompt}
        if first_frame:
            # 1920 px keeps a 1080P first frame sharp while staying well under the inline size limit.
            inp["media"] = [{"type": "first_frame", "url": data_url(first_frame, max_side=1920)}]
        params = {"resolution": resolution, "ratio": ratio, "duration": int(duration), "audio": bool(audio),
                  "watermark": False}
        if model.startswith("happywan"):
            params["reference_task_type"] = "auto"
        elif seed is not None:
            params["seed"] = int(seed) % 2_147_483_647
        data = self.client.post(self.path, {"model": model, "input": inp, "parameters": params}, async_=True)
        task_id = (data.get("output") or {}).get("task_id")
        if not task_id:
            raise ProviderError(f"视频任务提交后未返回 task_id：{str(data)[:300]}")
        return task_id

    def poll(self, task_id: str) -> VideoPoll:
        data = self.client.task(task_id)
        out = data.get("output") or {}
        status = out.get("task_status", "UNKNOWN")
        err = f"{out.get('code', '')} {out.get('message', '')}".strip() if status != "SUCCEEDED" else ""
        return VideoPoll(status=status, video_url=out.get("video_url", ""), error=err, usage=data.get("usage") or {})

    def download(self, url: str) -> bytes:
        return self.client.download(url)


def video_available() -> bool:
    return bool(settings.QWEN_API_KEY)


def get_video_provider() -> QwenVideoProvider:
    if not video_available():
        raise ProviderError("未配置 QWEN_API_KEY，无法生成视频", retryable=False)
    return QwenVideoProvider()
