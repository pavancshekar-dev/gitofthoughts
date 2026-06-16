"""Executors run nodes. Same interface, two backends:
  - LocalThreadExecutor : real concurrent worktrees (default, no infra).
  - HatchetExecutor      : durable execution (optional; survives crashes).
"""
from got.executor.base import Executor
from got.executor.local import LocalThreadExecutor

__all__ = ["Executor", "LocalThreadExecutor"]
