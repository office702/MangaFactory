"""Text LLM (DeepSeek, OpenAI-compatible chat API) for planning and prompt wording.

Only ever used for wording and choices inside a fixed frame: callers validate everything that comes back
against the library and the scene templates, and work without it (deterministic fallback) when no key is set.
"""
from __future__ import annotations

import json
import logging
import time

import requests
from django.conf import settings

log = logging.getLogger("studio")


class LLMError(Exception):
    pass


def available() -> bool:
    return bool(settings.DEEPSEEK_API_KEY)


def chat_json(system: str, user: str, *, temperature: float = 0.3, max_tokens: int = 6000, retries: int = 2) -> dict:
    """One JSON-mode chat completion; returns the parsed object."""
    if not available():
        raise LLMError("未配置 DEEPSEEK_API_KEY（写在仓库根目录的 .env.local）")
    url = settings.DEEPSEEK_BASE_URL.rstrip("/") + "/chat/completions"
    body = {
        "model": settings.DEEPSEEK_MODEL,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "response_format": {"type": "json_object"},
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    last = ""
    for attempt in range(retries + 1):
        try:
            resp = requests.post(url, json=body, timeout=180,
                                 headers={"Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}"})
        except requests.RequestException as exc:
            last = f"网络错误：{exc}"
        else:
            if resp.status_code == 200:
                data = resp.json()
                text = data["choices"][0]["message"]["content"] or ""
                try:
                    out = json.loads(text)
                except json.JSONDecodeError:
                    last = "返回的不是合法 JSON：" + text[:200]
                else:
                    log.info("deepseek usage %s", data.get("usage"))
                    return out
            elif resp.status_code in (429, 500, 502, 503):
                last = f"DeepSeek 暂时不可用（HTTP {resp.status_code}）"
            else:
                raise LLMError(f"DeepSeek 接口错误 HTTP {resp.status_code}：{resp.text[:300]}")
        if attempt < retries:
            time.sleep(3 * (attempt + 1))
    raise LLMError(last)
