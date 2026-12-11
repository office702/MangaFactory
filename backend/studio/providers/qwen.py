"""Qianwen / DashScope-compatible platform (maas.qianwenaiapi.com): image and video models.

Two image providers share one HTTP client:

- ``qwen-image``  Qwen-Image (default qwen-image-2.1-pro). Synchronous, up to 10 input images,
  no mask: region edits rely on the region text the prompt builder already writes.
- ``wan-image``   Wan 2.7 Image (default wan2.7-image-pro). Asynchronous task, up to 9 input
  images, and real region edits through ``bbox_list`` (at most 2 boxes on the base image).

Video lives in ``video.py`` and uses the same client.

Images are sent inline as ``data:image/jpeg;base64,...`` URLs, so nothing has to be hosted.
Result URLs expire after 24 hours, so every result is downloaded right away.
"""
from __future__ import annotations

import base64
import io
import logging
import time

import requests
from django.conf import settings
from PIL import Image

from .base import Capabilities, ImageProvider, ImageResult, ProviderError, RefImage, Region

log = logging.getLogger("studio")

DONE_STATES = {"SUCCEEDED", "FAILED", "CANCELED", "UNKNOWN"}
# Errors that will fail the same way on retry.
FATAL_CODES = ("InvalidParameter", "InvalidApiKey", "AccessDenied", "DataInspection", "Arrearage", "ModelNotFound")


class QwenClient:
    def __init__(self, api_key: str | None = None, base_url: str | None = None, timeout: int = 180):
        self.api_key = (api_key if api_key is not None else settings.QWEN_API_KEY).strip()
        self.base_url = (base_url or settings.QWEN_BASE_URL).rstrip("/")
        self.timeout = timeout
        if not self.api_key:
            raise ProviderError("未配置 QWEN_API_KEY（写在仓库根目录的 .env.local）", retryable=False)

    def _headers(self, async_: bool = False) -> dict:
        h = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        if async_:
            h["X-DashScope-Async"] = "enable"
        return h

    def _check(self, resp: requests.Response) -> dict:
        try:
            data = resp.json()
        except ValueError:
            data = {}
        if resp.status_code >= 400:
            code = data.get("code") or f"HTTP {resp.status_code}"
            msg = data.get("message") or resp.text[:300]
            retryable = resp.status_code == 429 or resp.status_code >= 500
            if any(code.startswith(c) for c in FATAL_CODES):
                retryable = False
            raise ProviderError(f"千问接口错误 {code}：{msg}", retryable=retryable)
        return data

    def post(self, path: str, body: dict, *, async_: bool = False) -> dict:
        try:
            resp = requests.post(f"{self.base_url}/{path.lstrip('/')}", json=body,
                                 headers=self._headers(async_), timeout=self.timeout)
        except requests.RequestException as exc:
            raise ProviderError(f"千问接口连接失败：{exc}") from exc
        return self._check(resp)

    def task(self, task_id: str) -> dict:
        try:
            resp = requests.get(f"{self.base_url}/tasks/{task_id}", headers=self._headers(), timeout=60)
        except requests.RequestException as exc:
            raise ProviderError(f"千问任务查询失败：{exc}") from exc
        return self._check(resp)

    def wait_task(self, task_id: str, *, interval: float = 5, timeout: float = 600) -> dict:
        """Poll until the task finishes; returns its ``output``. Raises ProviderError on failure."""
        deadline = time.time() + timeout
        while True:
            data = self.task(task_id)
            out = data.get("output") or {}
            status = out.get("task_status", "")
            if status == "SUCCEEDED":
                return {**out, "_usage": data.get("usage") or {}}
            if status in DONE_STATES:
                raise ProviderError(f"千问任务{status}：{out.get('code', '')} {out.get('message', '')}".strip(),
                                    retryable=not str(out.get("code", "")).startswith(FATAL_CODES))
            if time.time() > deadline:
                raise ProviderError(f"千问任务超时（{int(timeout)} 秒），task_id={task_id}")
            time.sleep(interval)

    @staticmethod
    def download(url: str) -> bytes:
        try:
            resp = requests.get(url, timeout=300)
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise ProviderError(f"结果下载失败：{exc}") from exc
        return resp.content


def data_url(data: bytes, max_side: int = 2048, quality: int = 92) -> str:
    """Re-encode an image as a JPEG data URL (transparent pixels go onto white), longest side ≤ max_side."""
    img = Image.open(io.BytesIO(data))
    img.load()
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[-1])
        img = bg
    else:
        img = img.convert("RGB")
    if max(img.size) > max_side:
        img.thumbnail((max_side, max_side), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def fit_size(width: int, height: int, lo: int, hi: int, max_ratio: float = 8.0) -> tuple[int, int]:
    """Scale (w, h) so w*h lies in [lo², hi²] and the aspect ratio stays within 1:max_ratio."""
    w, h = max(1, int(width)), max(1, int(height))
    if w / h > max_ratio:
        w = int(h * max_ratio)
    elif h / w > max_ratio:
        h = int(w * max_ratio)
    area = w * h
    scale = 1.0
    if area > hi * hi:
        scale = (hi * hi / area) ** 0.5
    elif area < lo * lo:
        scale = (lo * lo / area) ** 0.5
    w, h = int(w * scale) // 8 * 8, int(h * scale) // 8 * 8
    # rounding down can drop just below the floor
    while w * h < lo * lo:
        w, h = w + 8, h + 8
    return w, h


def image_order_note(images: list[RefImage]) -> str:
    """The prompt calls images "参考图 N"; the model numbers its inputs 图1, 图2 … in array order."""
    if not images:
        return ""
    pairs = "；".join(f"图{i} 即参考图 {img.index}（{img.label}）" for i, img in enumerate(images, 1))
    return f"输入图片顺序：{pairs}。"


def first_image_url(output: dict) -> str:
    for choice in output.get("choices") or []:
        for item in (choice.get("message") or {}).get("content") or []:
            if isinstance(item, dict) and item.get("image"):
                return item["image"]
    for r in output.get("results") or []:  # older Wan image task shape
        if r.get("url"):
            return r["url"]
    raise ProviderError(f"千问返回中没有图片：{str(output)[:300]}")


def _seed(seed: int | None) -> dict:
    return {} if seed is None else {"seed": int(seed) % 2_147_483_647}


class _QwenBase(ImageProvider):
    external = True
    model = ""

    def __init__(self, model: str | None = None, client: QwenClient | None = None):
        self.model = model or self.model
        self._client = client

    @property
    def client(self) -> QwenClient:
        if self._client is None:
            self._client = QwenClient()
        return self._client

    def _content(self, prompt: str, images: list[RefImage]) -> list[dict]:
        content = [{"image": data_url(img.data)} for img in images]
        content.append({"text": image_order_note(images) + prompt})
        return content

    def generate_image(self, prompt, references, *, width, height, aspect_ratio, negative_prompt="", seed=None, params=None):
        return self._call(prompt, list(references), width=width, height=height,
                          negative_prompt=negative_prompt, seed=seed, params=params or {})

    def edit_image(self, base, prompt, references, *, regions=None, seed=None, params=None):
        params = params or {}
        w, h = Image.open(io.BytesIO(base.data)).size
        return self._call(prompt, [base, *references], width=params.get("width", w), height=params.get("height", h),
                          seed=seed, params=params, regions=regions, base_size=(w, h))

    def _call(self, prompt, images, *, width, height, negative_prompt="", seed=None, params=None, regions=None, base_size=None):
        raise NotImplementedError


class QwenImageProvider(_QwenBase):
    """Qwen-Image via the synchronous multimodal-generation endpoint."""

    name = "qwen-image"
    model = "qwen-image-2.1-pro"
    path = "services/aigc/multimodal-generation/generation"

    def __init__(self, model=None, client=None):
        super().__init__(model or settings.QWEN_IMAGE_MODEL, client)
        many = self.model.startswith("qwen-image-2.1")
        # 2.1 takes up to 10 input images, 2.0 / 3.0 up to 3; one slot is kept for the base image in edits.
        self.capabilities = Capabilities(
            max_references=9 if many else 2, supports_edit=True, supports_mask=False,
            supports_negative_prompt=not many,
        )
        self.label = f"千问 {self.model}（同步，参考图≤{self.capabilities.max_references}）"

    def _call(self, prompt, images, *, width, height, negative_prompt="", seed=None, params=None, regions=None, base_size=None):
        params = params or {}
        if negative_prompt and not self.capabilities.supports_negative_prompt:
            prompt = f"{prompt}\n画面避免：{negative_prompt}"
        w, h = fit_size(width, height, 512, 2048)
        p = {"n": 1, "size": f"{w}*{h}", "watermark": False,
             "prompt_extend": bool(params.get("prompt_extend", False)), **_seed(seed)}
        if negative_prompt and self.capabilities.supports_negative_prompt:
            p["negative_prompt"] = negative_prompt[:500]
        body = {"model": self.model,
                "input": {"messages": [{"role": "user", "content": self._content(prompt, images)}]},
                "parameters": p}
        data = self.client.post(self.path, body)
        url = first_image_url(data.get("output") or {})
        return ImageResult(data=self.client.download(url), meta={
            "provider": self.name, "model": self.model, "seed": seed, "size": p["size"],
            "request_id": data.get("request_id"), "usage": data.get("usage"),
        })


class WanImageProvider(_QwenBase):
    """Wan 2.7 Image via the async image-generation task API; region edits use bbox_list."""

    name = "wan-image"
    model = "wan2.7-image-pro"
    path = "services/aigc/image-generation/generation"
    capabilities = Capabilities(max_references=8, supports_edit=True, supports_mask=True, supports_negative_prompt=False)

    def __init__(self, model=None, client=None, poll_interval: float = 4):
        super().__init__(model or settings.QWEN_WAN_IMAGE_MODEL, client)
        self.poll_interval = poll_interval
        self.label = f"万相 {self.model}（异步，支持框选局部修改）"

    @staticmethod
    def _bbox(regions: list[Region] | None, base_size, n_images: int):
        if not regions or not base_size or len(regions) > 2:
            return None  # more than 2 boxes: the region text in the prompt has to do
        w, h = base_size
        boxes = [[int(r.x * w), int(r.y * h), int((r.x + r.w) * w), int((r.y + r.h) * h)] for r in regions]
        return [boxes] + [[] for _ in range(n_images - 1)]

    def _call(self, prompt, images, *, width, height, negative_prompt="", seed=None, params=None, regions=None, base_size=None):
        if negative_prompt:
            prompt = f"{prompt}\n画面避免：{negative_prompt}"
        w, h = fit_size(width, height, 768, 2048)
        p = {"n": 1, "size": f"{w}*{h}", "watermark": False, **_seed(seed)}
        bbox = self._bbox(regions, base_size, len(images))
        if bbox:
            p["bbox_list"] = bbox
        body = {"model": self.model,
                "input": {"messages": [{"role": "user", "content": self._content(prompt[:5000], images)}]},
                "parameters": p}
        data = self.client.post(self.path, body, async_=True)
        task_id = (data.get("output") or {}).get("task_id")
        if not task_id:
            raise ProviderError(f"万相未返回 task_id：{str(data)[:300]}")
        out = self.client.wait_task(task_id, interval=self.poll_interval, timeout=600)
        url = first_image_url(out)
        return ImageResult(data=self.client.download(url), meta={
            "provider": self.name, "model": self.model, "seed": seed, "size": p["size"],
            "task_id": task_id, "usage": out.get("_usage"), "bbox": bbox,
        })
