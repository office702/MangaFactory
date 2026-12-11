"""Provider registry. Qianwen providers appear only when QWEN_API_KEY is configured."""
from __future__ import annotations

from django.conf import settings

from .base import ImageProvider
from .mock import MockProvider
from .qwen import QwenImageProvider, WanImageProvider

_FACTORIES = {
    "mock": lambda: MockProvider(delay=0.0 if settings.TASK_RUNNER == "sync" else 0.4),
    "qwen-image": lambda: QwenImageProvider(),
    "wan-image": lambda: WanImageProvider(),
}
_NEEDS_QWEN_KEY = {"qwen-image", "wan-image"}


def _available() -> dict:
    if settings.QWEN_API_KEY:
        return _FACTORIES
    return {k: f for k, f in _FACTORIES.items() if k not in _NEEDS_QWEN_KEY}


def get_provider(name: str | None = None) -> ImageProvider:
    key = (name or settings.DEFAULT_IMAGE_PROVIDER or "mock").strip()
    factories = _available()
    if key not in factories:
        if key in _NEEDS_QWEN_KEY:
            raise KeyError(f"{key} 需要先在 .env.local 配置 QWEN_API_KEY")
        raise KeyError(f"unknown image provider: {key}")
    return factories[key]()


def list_providers() -> list[dict]:
    out = []
    for key, factory in _available().items():
        p = factory()
        caps = p.capabilities
        out.append({
            "name": key,
            "label": p.label,
            "max_references": caps.max_references,
            "supports_edit": caps.supports_edit,
            "supports_mask": caps.supports_mask,
            "external": getattr(p, "external", True),
            "default": key == settings.DEFAULT_IMAGE_PROVIDER,
        })
    return out
