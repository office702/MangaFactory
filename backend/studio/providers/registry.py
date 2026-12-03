"""Provider registry. Real providers (Gemini / Seedream / FLUX Kontext …) register here later."""
from __future__ import annotations

from django.conf import settings

from .base import ImageProvider
from .mock import MockProvider

_FACTORIES = {
    "mock": lambda: MockProvider(delay=0.0 if settings.TASK_RUNNER == "sync" else 0.4),
}


def get_provider(name: str | None = None) -> ImageProvider:
    key = (name or settings.DEFAULT_IMAGE_PROVIDER or "mock").strip()
    if key not in _FACTORIES:
        raise KeyError(f"unknown image provider: {key}")
    return _FACTORIES[key]()


def list_providers() -> list[dict]:
    out = []
    for key, factory in _FACTORIES.items():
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
