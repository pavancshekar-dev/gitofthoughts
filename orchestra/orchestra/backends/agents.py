"""Concrete agent backends.

- MockBackend   : deterministic, no network — fills the output schema with placeholders
                  (or a user responder). Used by tests and offline composition.
- VLLMBackend   : OpenAI-compatible local server (e.g. the project's Qwen3.5-9B on :8000).
- ClaudeCodeBackend / AnthropicBackend : real adapters, available only if the CLI / API
                  key is present (kept thin; demonstrate the abstraction).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import urllib.request
from typing import Callable, Optional


def _wants_thinking_kwarg(model: str) -> bool:
    """`chat_template_kwargs={"enable_thinking": ...}` is a Qwen3-only template variable.
    Qwen2.5 (and most other models) don't define it, so only send it for qwen3* models."""
    return "qwen3" in (model or "").lower()


def _schema_fields(output_schema) -> dict:
    """Map a Delta subclass's written fields to their annotated types."""
    if output_schema is None:
        return {}
    writes = getattr(output_schema, "writes", set()) or set()
    ann = getattr(output_schema, "model_fields", {})
    return {k: (ann[k].annotation if k in ann else str) for k in writes}


def _placeholder(t):
    try:
        if t in (int,):
            return 0
        if t in (float,):
            return 0.0
        if t in (bool,):
            return True
        if t in (list,):
            return []
        if t in (dict,):
            return {}
    except Exception:
        pass
    return "mock"


class MockBackend:
    name = "mock"
    available = True

    def __init__(self, responder: Optional[Callable[[str, type], dict]] = None):
        self.responder = responder

    def invoke(self, prompt: str, *, output_schema=None, tools=None) -> str:
        if self.responder:
            return json.dumps(self.responder(prompt, output_schema))
        fields = _schema_fields(output_schema)
        return json.dumps({k: _placeholder(t) for k, t in fields.items()})


class VLLMBackend:
    name = "vllm"

    def __init__(self, base_url: str | None = None, model: str | None = None,
                 temperature: float = 0.3, max_tokens: int = 1024, timeout_s: int = 180):
        self.base_url = (base_url or os.getenv("VLLM_BASE_URL", "http://localhost:8000/v1")).rstrip("/")
        self.model = model or os.getenv("VLLM_MODEL", "Qwen/Qwen3.5-9B")
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout_s = timeout_s

    @property
    def available(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.base_url}/models", timeout=5) as r:
                return r.status == 200
        except Exception:
            return False

    def invoke(self, prompt: str, *, output_schema=None, tools=None) -> str:
        sch = _schema_fields(output_schema)
        if sch:
            prompt += ("\n\nReturn ONLY a JSON object with these keys: "
                       + ", ".join(sch) + ". No prose, no code fence.")
        payload = {"model": self.model, "messages": [{"role": "user", "content": prompt}],
                   "temperature": self.temperature, "max_tokens": self.max_tokens}
        if _wants_thinking_kwarg(self.model):
            payload["chat_template_kwargs"] = {"enable_thinking": False}
        req = urllib.request.Request(f"{self.base_url}/chat/completions",
                                     data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout_s) as r:
            b = json.loads(r.read().decode())
        return b["choices"][0]["message"]["content"] or ""


class ClaudeCodeBackend:
    name = "claude_code"

    def __init__(self, timeout_s: int = 300, argv: list[str] | None = None):
        self.timeout_s = timeout_s
        self.argv = argv or ["claude", "-p", "{prompt}"]

    @property
    def available(self) -> bool:
        return bool(shutil.which(self.argv[0]))

    def invoke(self, prompt: str, *, output_schema=None, tools=None) -> str:
        if not self.available:
            raise RuntimeError("claude CLI not on PATH")
        sch = _schema_fields(output_schema)
        if sch:
            prompt += "\n\nReturn ONLY a JSON object with keys: " + ", ".join(sch) + "."
        cmd = [a.format(prompt=prompt) for a in self.argv]
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=self.timeout_s)
        return p.stdout


class AnthropicBackend:
    name = "anthropic"

    def __init__(self, model: str = "claude-opus-4-8"):
        self.model = model

    @property
    def available(self) -> bool:
        return bool(os.getenv("ANTHROPIC_API_KEY"))

    def invoke(self, prompt: str, *, output_schema=None, tools=None) -> str:
        if not self.available:
            raise RuntimeError("ANTHROPIC_API_KEY not set")
        from anthropic import Anthropic  # lazy
        sch = _schema_fields(output_schema)
        if sch:
            prompt += "\n\nReturn ONLY a JSON object with keys: " + ", ".join(sch) + "."
        msg = Anthropic().messages.create(
            model=self.model, max_tokens=1024,
            messages=[{"role": "user", "content": prompt}])
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
