"""Tiny subprocess wrapper around git (keeps the dependency surface at zero)."""
from __future__ import annotations

import subprocess
from pathlib import Path


class GitError(RuntimeError):
    def __init__(self, args, code, out, err):
        self.args_ = args
        self.code = code
        self.out = out
        self.err = err
        super().__init__(f"git {' '.join(args)} -> {code}\n{err or out}")


def git(cwd: Path, *args: str, check: bool = True, env: dict | None = None) -> str:
    """Run a git command in ``cwd`` and return stdout (stripped)."""
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        env=env,
    )
    if check and proc.returncode != 0:
        raise GitError(list(args), proc.returncode, proc.stdout, proc.stderr)
    return proc.stdout.strip()


def git_ok(cwd: Path, *args: str) -> bool:
    """Run a git command, return True on success (no raise)."""
    proc = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True)
    return proc.returncode == 0
