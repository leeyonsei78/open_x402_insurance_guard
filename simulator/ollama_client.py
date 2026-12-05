"""Small stdlib-only client for a local Ollama server."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


DEFAULT_OLLAMA_TIMEOUT_S = 1_800.0
DEFAULT_OLLAMA_KEEP_ALIVE = "30m"


class OllamaError(RuntimeError):
    """Raised when the local Ollama API cannot produce a response."""


@dataclass(frozen=True)
class OllamaResult:
    """One non-streaming Ollama generation and its measured wall time."""

    text: str
    latency_ms: float
    model: str


class OllamaClient:
    """Call Ollama's local ``/api/generate`` endpoint.

    The client intentionally uses the Python standard library so that the
    experiment remains zero-cost and does not add an SDK-specific dependency.
    """

    def __init__(
        self,
        *,
        model: str = "qwen2.5:14b",
        base_url: str = "http://127.0.0.1:11434",
        timeout_s: float = DEFAULT_OLLAMA_TIMEOUT_S,
        keep_alive: str = DEFAULT_OLLAMA_KEEP_ALIVE,
    ) -> None:
        if not model.strip():
            raise ValueError("model must not be empty")
        if timeout_s <= 0:
            raise ValueError("timeout_s must be positive")
        if not keep_alive.strip():
            raise ValueError("keep_alive must not be empty")
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout_s = timeout_s
        self.keep_alive = keep_alive

    def generate(self, *, system: str, prompt: str) -> OllamaResult:
        """Generate one JSON-constrained response from the local model."""

        body = {
            "model": self.model,
            "system": system,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "keep_alive": self.keep_alive,
            "options": {
                "temperature": 0,
                "seed": 0,
                "num_ctx": 1536,
                "num_predict": 256,
            },
        }
        encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=encoded,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        started = time.perf_counter_ns()
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise OllamaError(f"Ollama HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise OllamaError(
                "Could not reach local Ollama at "
                f"{self.base_url}. Start Ollama and pull {self.model!r}."
            ) from exc

        latency_ms = (time.perf_counter_ns() - started) / 1_000_000
        try:
            payload: dict[str, Any] = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise OllamaError("Ollama returned a non-JSON response") from exc
        if payload.get("error"):
            raise OllamaError(f"Ollama error: {payload['error']}")
        text = payload.get("response")
        if not isinstance(text, str) or not text.strip():
            raise OllamaError("Ollama response did not contain non-empty text")
        return OllamaResult(
            text=text,
            latency_ms=latency_ms,
            model=str(payload.get("model", self.model)),
        )
