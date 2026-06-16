"""NoneBackend — the no-memory ablation.

Inherits every no-op default from MemoryBackend: all reads return "", all writes
do nothing. This is the control arm: the agent runs with zero cross-problem memory.
"""
from __future__ import annotations

from src.utils.memory_backend import MemoryBackend


class NoneBackend(MemoryBackend):
    def __init__(self):
        super().__init__("none")
