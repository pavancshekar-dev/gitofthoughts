"""Shared setup for examples. Default backend is Mock (offline, deterministic);
set ORCHESTRA_BACKEND=vllm to run against a local vLLM server (e.g. Qwen3.5-9B :8000)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from orchestra.backends.agents import MockBackend, VLLMBackend  # noqa: E402


def pick_backend():
    if os.getenv("ORCHESTRA_BACKEND", "mock") == "vllm":
        b = VLLMBackend()
        print(f"[backend] vllm @ {b.base_url} ({b.model}) available={b.available}")
        return b
    print("[backend] mock (offline). Set ORCHESTRA_BACKEND=vllm for the real model.")
    return MockBackend()


def log(kind, path, msg):
    print(f"  · {kind:10s} {msg}")
