"""ImageProviderAdapter contract.

A provider generates or edits images one call at a time; the runner calls it once per
candidate so a single failure never loses the rest of a batch. Providers raise
ProviderError for expected failures (bad response, rate limit, content filter) and the
runner retries them; anything else is treated the same way but logged with a traceback.
"""
from __future__ import annotations

from dataclasses import dataclass, field


class ProviderError(Exception):
    def __init__(self, message: str, retryable: bool = True):
        super().__init__(message)
        self.retryable = retryable


@dataclass
class RefImage:
    """A reference image with the role it plays in the prompt ("参考图 2：手术室")."""

    index: int
    role: str  # scene / character / item / field / style / base
    label: str
    data: bytes
    mime: str = "image/png"


@dataclass
class Region:
    """Area to change in an edit, in fractions of the image (0..1)."""

    x: float
    y: float
    w: float
    h: float
    note: str = ""


@dataclass
class ImageResult:
    data: bytes
    mime: str = "image/png"
    meta: dict = field(default_factory=dict)


@dataclass
class Capabilities:
    max_references: int = 4
    supports_edit: bool = True
    supports_mask: bool = False  # region edits fall back to instruction edits when False
    supports_negative_prompt: bool = False
    supports_transparent_output: bool = False
    aspect_ratios: tuple = ("1:1", "3:4", "4:3", "16:9", "9:16")


class ImageProvider:
    name = "base"
    label = "base"
    capabilities = Capabilities()
    # True when images leave this machine; unreviewed library images are then refused.
    external = True

    def generate_image(
        self,
        prompt: str,
        references: list[RefImage],
        *,
        width: int,
        height: int,
        aspect_ratio: str,
        negative_prompt: str = "",
        seed: int | None = None,
        params: dict | None = None,
    ) -> ImageResult:
        raise NotImplementedError

    def edit_image(
        self,
        base: RefImage,
        prompt: str,
        references: list[RefImage],
        *,
        regions: list[Region] | None = None,
        seed: int | None = None,
        params: dict | None = None,
    ) -> ImageResult:
        raise NotImplementedError
