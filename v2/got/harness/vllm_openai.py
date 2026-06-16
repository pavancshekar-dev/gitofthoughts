"""VLLMHarness — solve a node with a local vLLM OpenAI-compatible server.

This is the benchmark workhorse: each node is solved by one chat-completion call
to a locally served open model (default the Qwen3.5-9B already running on :8000).
It reuses the shared ``parse_result`` GOT_RESULT convention, threads the node's
``angle`` (so tree_search siblings argue different approaches), and records token
usage in ``NodeResult.raw`` so the benchmark layer can report a cost per accuracy
point. The framework owns committing; this harness only edits nothing and returns
the answer (reasoning tasks) — file edits, when present, are still captured.
"""
from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

from got.harness.command import _ASK_FOR_RESULT, parse_result
from got.schema import NodeResult, NodeTask


class VLLMHarness:
    name = "vllm"
    auto_commits = False

    def __init__(self, base_url: str | None = None, model: str | None = None,
                 timeout_s: int = 240, temperature: float | None = None,
                 max_tokens: int | None = None, ask_for_result: bool = True,
                 system_prompt: str | None = None):
        self.base_url = (base_url or os.getenv("VLLM_BASE_URL", "http://localhost:8000/v1")).rstrip("/")
        self.model = model or os.getenv("VLLM_MODEL", "Qwen/Qwen3.5-9B")
        self.timeout_s = timeout_s
        self.temperature = float(os.getenv("TEMPERATURE", "0.7")) if temperature is None else temperature
        self.max_tokens = int(os.getenv("MAX_OUTPUT_TOKENS", "1024")) if max_tokens is None else max_tokens
        self.ask_for_result = ask_for_result
        self.system_prompt = system_prompt
        self.enable_thinking = os.getenv("VLLM_ENABLE_THINKING", "0").lower() in ("1", "true", "yes")

    @property
    def available(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.base_url}/models", timeout=5) as r:
                return r.status == 200
        except Exception:
            return False

    def _call(self, prompt: str, timeout_s: int) -> tuple[str, dict]:
        messages = []
        if self.system_prompt:
            messages.append({"role": "system", "content": self.system_prompt})
        messages.append({"role": "user", "content": prompt})
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        # `enable_thinking` is a Qwen3-only chat-template variable; Qwen2.5 etc. don't define it.
        if not self.enable_thinking and "qwen3" in (self.model or "").lower():
            payload["chat_template_kwargs"] = {"enable_thinking": False}
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions", data=data,
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        text = body["choices"][0]["message"]["content"] or ""
        usage = body.get("usage", {}) or {}
        return text, usage

    def run(self, task: NodeTask, workdir: Path) -> NodeResult:
        prompt = task.prompt
        angle = task.extra.get("angle") or task.input.get("angle")
        if angle:
            prompt += f"\n\nApproach to take: {angle}"
        ctx = task.extra.get("context") or task.input.get("context")
        if ctx:
            prompt += f"\n\nRelevant prior lessons:\n{ctx}"
        if self.ask_for_result:
            prompt += _ASK_FOR_RESULT
        timeout_s = task.timeout_s or self.timeout_s
        try:
            text, usage = self._call(prompt, timeout_s)
        except Exception as exc:  # noqa: BLE001
            return NodeResult(ok=False, harness=self.name, error=f"vllm call failed: {str(exc)[:200]}")
        res = parse_result(text, self.name)
        res.raw = {
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "completion_tokens": usage.get("completion_tokens", 0),
            "total_tokens": usage.get("total_tokens", 0),
        }
        return res


def vllm_harness(**kw) -> VLLMHarness:
    return VLLMHarness(**kw)
