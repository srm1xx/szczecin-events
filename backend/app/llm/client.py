"""Optional OpenAI-compatible chat client (OpenAI, Gemini OpenAI mode, Ollama, …)."""

from __future__ import annotations

import logging

import httpx

from app.core.config import get_settings

log = logging.getLogger(__name__)


def llm_enabled() -> bool:
    settings = get_settings()
    return bool(settings.llm_api_key or settings.llm_base_url)


def chat(system: str, user: str, *, temperature: float = 0.3, max_tokens: int = 700) -> str | None:
    settings = get_settings()
    if not llm_enabled():
        return None
    base = (settings.llm_base_url or "https://api.openai.com/v1").rstrip("/")
    headers = {"Content-Type": "application/json"}
    if settings.llm_api_key:
        headers["Authorization"] = f"Bearer {settings.llm_api_key}"
    payload = {
        "model": settings.llm_model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    try:
        with httpx.Client(timeout=60.0) as client:
            response = client.post(f"{base}/chat/completions", headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"].strip()
    except Exception:
        log.exception("LLM request failed")
        return None
