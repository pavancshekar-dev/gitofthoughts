"""CommandHarness — drive ANY CLI coding agent through one configurable adapter.

A harness is just: substitute the node's prompt into an argv template, run it in
the node's worktree, and parse a result. Concrete agents (Aider, OpenHands, Codex,
Goose, Cline, …) are thin configs of this. The framework owns committing, so an
agent that only edits files and one that self-commits are handled the same way.

Parsing: we look for a trailing ``GOT_RESULT: {"answer":..,"confidence":..}`` line
(agents we control are asked to emit it); otherwise we fall back to the last
non-empty stdout line as the answer with a neutral score — the file changes the
agent made are still captured by the framework's commit either way.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from got.schema import NodeResult, NodeTask

# per-line (NOT dotall): an agent often echoes the prompt — which contains the
# instruction template — so we scan lines from the end for a *parseable* result.
_RESULT_RE = re.compile(r"GOT_RESULT:\s*(\{.*\})\s*$")

_ASK_FOR_RESULT = (
    "\n\nWhen done, output as the LAST line exactly:\n"
    'GOT_RESULT: {"answer": "<final answer>", "confidence": <0..1>}'
)


class CommandHarness:
    def __init__(self, name: str, argv: list[str], *, timeout_s: int = 240,
                 auto_commits: bool = False, ask_for_result: bool = True,
                 env: dict | None = None):
        self.name = name
        self.argv = argv
        self.timeout_s = timeout_s
        self.auto_commits = auto_commits
        self.ask_for_result = ask_for_result
        self.env = env

    @property
    def available(self) -> bool:
        exe = self.argv[0] if self.argv else ""
        return bool(shutil.which(exe) or (Path(exe).is_file() and
                                          __import__("os").access(exe, 1)))

    def run(self, task: NodeTask, workdir: Path) -> NodeResult:
        if not self.available:
            return NodeResult(ok=False, harness=self.name,
                              error=f"{self.argv[0]!r} not found on PATH")
        prompt = task.prompt
        angle = task.extra.get("angle") or task.input.get("angle")
        if angle:
            prompt += f"\n\nAngle to argue: {angle}"
        if self.ask_for_result:
            prompt += _ASK_FOR_RESULT
        cmd = [a.format(prompt=prompt) for a in self.argv]
        import os
        run_env = {**os.environ, **(self.env or {})}
        try:
            proc = subprocess.run(cmd, cwd=str(workdir), capture_output=True,
                                  text=True, timeout=task.timeout_s or self.timeout_s,
                                  env=run_env)
        except subprocess.TimeoutExpired:
            return NodeResult(ok=False, harness=self.name,
                              error=f"timeout after {task.timeout_s or self.timeout_s}s")
        if proc.returncode != 0:
            return NodeResult(ok=False, harness=self.name, score=0.0,
                              error=(proc.stderr or proc.stdout)[:500])
        return parse_result(proc.stdout, self.name)


def parse_result(stdout: str, harness_name: str) -> NodeResult:
    """Extract answer + confidence from agent stdout (shared by CLI harnesses)."""
    text = stdout
    cost = None
    # some agents wrap output in a JSON envelope with a `.result`/`.total_cost_usd`
    try:
        env = json.loads(stdout)
        if isinstance(env, dict) and "result" in env:
            text = env["result"]
            cost = env.get("total_cost_usd")
    except json.JSONDecodeError:
        pass
    answer, conf, found = "", 0.5, False
    for ln in reversed(text.splitlines()):
        m = _RESULT_RE.search(ln.strip())
        if not m:
            continue
        try:
            parsed = json.loads(m.group(1))
        except json.JSONDecodeError:
            continue                          # e.g. the echoed "<final answer>" template
        answer = str(parsed.get("answer", "")).strip()
        conf = float(parsed.get("confidence", 0.5))
        found = True
        break
    if not found:                             # no result marker -> last real line
        lines = [ln for ln in text.strip().splitlines() if ln.strip()]
        answer = lines[-1].strip() if lines else ""
    conf = max(0.0, min(1.0, conf))
    return NodeResult(ok=True, text=text.strip(), structured={"answer": answer},
                      score=conf, scores={"confidence": conf}, harness=harness_name,
                      cost_usd=cost)


# ---- concrete agents (verified invocations) -------------------------------
def aider_harness() -> CommandHarness:
    # Aider auto-commits; --yes-always for full automation.
    return CommandHarness("aider", ["aider", "--message", "{prompt}", "--yes-always"],
                          auto_commits=True)


def openhands_harness() -> CommandHarness:
    return CommandHarness("openhands", ["openhands", "--headless", "-t", "{prompt}"])


def codex_harness() -> CommandHarness:
    return CommandHarness("codex",
                          ["codex", "exec", "--json", "--sandbox", "workspace-write",
                           "{prompt}"])


def goose_harness() -> CommandHarness:
    return CommandHarness("goose", ["goose", "run", "-t", "{prompt}",
                                    "--output-format", "json"])
