"""Unit tests for the vLLM harness — no server needed (monkeypatched HTTP)."""
from __future__ import annotations

import io
import json
from pathlib import Path

from got.harness.vllm_openai import VLLMHarness
from got.harness import get_harness
from got.schema import NodeTask


class _FakeResp(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _fake_urlopen_factory(content: str, usage: dict):
    body = {"choices": [{"message": {"content": content}}], "usage": usage}

    def _fake(req, timeout=None):
        return _FakeResp(json.dumps(body).encode("utf-8"))

    return _fake


def test_vllm_registered():
    h = get_harness("vllm")
    assert h.name == "vllm"


def test_vllm_parses_got_result(monkeypatch, tmp_path):
    content = ('Reasoning about the problem...\n'
               'GOT_RESULT: {"answer": "42", "confidence": 0.9}')
    monkeypatch.setattr("urllib.request.urlopen",
                        _fake_urlopen_factory(content, {"prompt_tokens": 10,
                                                        "completion_tokens": 5,
                                                        "total_tokens": 15}))
    h = VLLMHarness(base_url="http://x/v1", model="m")
    res = h.run(NodeTask(prompt="what is 6*7?"), Path(tmp_path))
    assert res.ok
    assert res.structured["answer"] == "42"
    assert abs(res.score - 0.9) < 1e-6
    assert res.raw["total_tokens"] == 15
    assert res.harness == "vllm"


def test_vllm_fallback_last_line(monkeypatch, tmp_path):
    monkeypatch.setattr("urllib.request.urlopen",
                        _fake_urlopen_factory("no marker here\nfinal answer line",
                                              {"total_tokens": 3}))
    h = VLLMHarness()
    res = h.run(NodeTask(prompt="q"), Path(tmp_path))
    assert res.ok and res.structured["answer"] == "final answer line"


def test_vllm_error_on_exception(monkeypatch, tmp_path):
    def _boom(req, timeout=None):
        raise OSError("connection refused")
    monkeypatch.setattr("urllib.request.urlopen", _boom)
    res = VLLMHarness().run(NodeTask(prompt="q"), Path(tmp_path))
    assert not res.ok and "vllm call failed" in (res.error or "")
