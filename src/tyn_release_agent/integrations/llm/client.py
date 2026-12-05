"""Model client (OpenRouter's OpenAI-compatible API) with pacing for free-tier limits."""
from __future__ import annotations

import threading
import time

from langchain_openai import ChatOpenAI

from ...core.config import Settings
from .usage import Usage


class PacedModel:
    """Wraps a tool-bound chat model; enforces a minimum gap between calls
    (free models allow ~20 requests/minute) and records token usage."""

    def __init__(self, settings: Settings, tools: list):
        if not settings.llm_api_key or not settings.llm_model:
            raise RuntimeError("LLM_API_KEY and LLM_MODEL must be set in .env")
        base = ChatOpenAI(model=settings.llm_model, base_url=settings.llm_base_url,
                          api_key=settings.llm_api_key.get_secret_value(), temperature=0,
                          timeout=120, max_retries=2)
        self.model_name = settings.llm_model
        self.llm = base.bind_tools(tools)
        self.gap = settings.min_seconds_between_llm_calls
        self.usage = Usage()
        self._last = 0.0
        self._lock = threading.Lock()

    def invoke(self, messages):
        with self._lock:
            wait = self._last + self.gap - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            try:
                reply = self.llm.invoke(messages)
            except Exception:
                self.usage.failures += 1
                raise
            finally:
                self._last = time.monotonic()
        self.usage.add(reply)
        return reply
