"""Real coding-agent harness backed by the Claude Code CLI in headless mode.

Runs ``claude -p`` with cwd=worktree so the agent reads/edits files right in the
node's isolated worktree. We ask it to finish with a parseable GOT_RESULT line so
we get a typed answer + self-assessed confidence back. The framework commits.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from got.harness.command import parse_result
from got.schema import NodeResult, NodeTask

_WRAPPER = """You are solving one node of a tree-of-thoughts reasoning process.

TASK:
{prompt}

{angle_block}{context_block}
Work in the current directory. You may create or edit files to support your
reasoning (e.g. scratch notes, code you run to check your answer).

When done, output your conclusion as the LAST line, exactly:
GOT_RESULT: {{"answer": "<your final answer>", "confidence": <0..1>}}
"""


class ClaudeCLIHarness:
    name = "claude_cli"
    auto_commits = False

    def __init__(self, model: str | None = None, timeout_s: int = 240,
                 permission_mode: str = "acceptEdits",
                 allowed_tools: str = "Read,Write,Edit,Bash,Glob,Grep"):
        self.model = model
        self.timeout_s = timeout_s
        self.permission_mode = permission_mode
        self.allowed_tools = allowed_tools

    @property
    def available(self) -> bool:
        return shutil.which("claude") is not None

    def run(self, task: NodeTask, workdir: Path) -> NodeResult:
        if not self.available:
            return NodeResult(ok=False, harness=self.name,
                              error="claude CLI not found on PATH")
        angle = task.extra.get("angle") or task.input.get("angle")
        ctx = task.input.get("context")
        prompt = _WRAPPER.format(
            prompt=task.prompt,
            angle_block=f"ANGLE TO ARGUE: {angle}\n\n" if angle else "",
            context_block=f"CONTEXT:\n{ctx}\n\n" if ctx else "",
        )
        cmd = ["claude", "-p", prompt, "--output-format", "json",
               "--permission-mode", self.permission_mode,
               "--allowedTools", self.allowed_tools]
        if self.model:
            cmd += ["--model", self.model]
        try:
            proc = subprocess.run(cmd, cwd=str(workdir), capture_output=True,
                                  text=True, timeout=task.timeout_s or self.timeout_s)
        except subprocess.TimeoutExpired:
            return NodeResult(ok=False, harness=self.name, score=0.0,
                              error=f"timeout after {task.timeout_s or self.timeout_s}s")
        if proc.returncode != 0:
            return NodeResult(ok=False, harness=self.name, score=0.0,
                              error=(proc.stderr or proc.stdout)[:500])
        return parse_result(proc.stdout, self.name)
