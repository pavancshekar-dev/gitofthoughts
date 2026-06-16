"""InteractiveHarness — drive a multi-turn text env (ScienceWorld) with a vLLM model.

One harness.run() == one full episode:
  reset -> loop[ observe -> prompt(task, obs, inventory, valid actions, memory, recent
  trajectory) -> LLM action -> env.step ] up to max_steps -> NodeResult(score=final/100).

Leak-free: the prompt contains only task description, observation, inventory, valid
actions, retrieved memory, and recent trajectory — never the env's gold solution. The
score is read from the environment, not produced by the model. Token/step counts go in
NodeResult.raw. Memory (cross-episode lessons) is injected via task.input["context"].
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path

from got.schema import NodeResult, NodeTask


class InteractiveHarness:
    name = "interactive_sw"
    auto_commits = False

    def __init__(self, env, max_steps: int = 50, base_url: str | None = None,
                 model: str | None = None, temperature: float | None = None,
                 timeout_s: int = 120, action_cap: int = 50, min_focus_step: int = 4):
        self.env = env
        self.max_steps = max_steps
        # `focus on X` is a one-shot critical action in ScienceWorld; focusing on the
        # wrong object (or before exploring) instantly fails the task. Mask it for the
        # first `min_focus_step` steps so the agent explores first. Applied uniformly
        # to all memory arms (fair scaffolding, not a per-arm advantage).
        self.min_focus_step = min_focus_step
        self.base_url = (base_url or os.getenv("VLLM_BASE_URL", "http://localhost:8000/v1")).rstrip("/")
        self.model = model or os.getenv("VLLM_MODEL", "Qwen/Qwen3.5-9B")
        self.temperature = float(os.getenv("TEMPERATURE", "0.3")) if temperature is None else temperature
        self.timeout_s = timeout_s
        self.action_cap = action_cap

    @property
    def available(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.base_url}/models", timeout=5) as r:
                return r.status == 200
        except Exception:
            return False

    def _llm(self, prompt: str):
        payload = {"model": self.model,
                   "messages": [{"role": "user", "content": prompt}],
                   "temperature": self.temperature, "max_tokens": 120,
                   "chat_template_kwargs": {"enable_thinking": False}}
        req = urllib.request.Request(f"{self.base_url}/chat/completions",
                                     data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout_s) as r:
            b = json.loads(r.read().decode())
        return (b["choices"][0]["message"]["content"] or ""), (b.get("usage", {}) or {})

    @staticmethod
    def _pick_action(text: str, valid: list[str]) -> str:
        """Map free-text model output to a valid action: exact -> contains -> fallback."""
        if not valid:
            return "look around"
        lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
        cand = lines[-1] if lines else ""
        cand = re.sub(r"^(action|next action|answer)\s*[:\-]\s*", "", cand, flags=re.I)
        cand = cand.strip().strip('"').strip("`").strip(".").lower()
        vlow = [v.lower() for v in valid]
        if cand in vlow:
            return valid[vlow.index(cand)]
        for i, v in enumerate(vlow):                 # model text contains a valid action
            if v in cand:
                return valid[i]
        for i, v in enumerate(vlow):                 # a valid action contains the model text
            if cand and cand in v:
                return valid[i]
        return "look around" if "look around" in vlow else valid[0]

    def run(self, task: NodeTask, workdir: Path) -> NodeResult:
        memory_ctx = task.input.get("context") or task.extra.get("context") or ""
        task_desc = task.prompt
        obs, info = self.env.reset()
        inv = info.get("inv", "")
        traj: list[str] = []
        tok = calls = 0
        steps = 0
        score = 0.0
        for step in range(self.max_steps):
            steps = step + 1
            gate_focus = step < self.min_focus_step
            valid = self.env.valid_trimmed(self.action_cap)
            if gate_focus:  # hide focus actions early to force exploration
                valid = [a for a in valid if not a.lower().startswith("focus")]
            prompt = self._build_prompt(task_desc, obs, inv, valid, memory_ctx, traj)
            try:
                out, usage = self._llm(prompt)
                calls += 1
                tok += int(usage.get("total_tokens", 0))
            except Exception as exc:  # noqa: BLE001
                traj.append(f"[llm-error: {str(exc)[:60]}]")
                break
            full = self.env.valid_full()
            if gate_focus:
                full = [a for a in full if not a.lower().startswith("focus")]
            action = self._pick_action(out, full)
            obs, reward, done, info = self.env.step(action)
            inv = info.get("inv", inv)
            score = float(info.get("score", self.env.score()) or 0) / 100.0
            traj.append(f"> {action}\n{obs[:180]}")
            if done:
                break
        score = max(0.0, min(1.0, score))
        return NodeResult(
            ok=True, harness=self.name, text="\n".join(traj)[:4000],
            structured={"final_score": score, "steps": steps},
            score=score, scores={"task_score": score},
            raw={"total_tokens": tok, "n_calls": calls, "steps": steps},
        )

    @staticmethod
    def _build_prompt(task_desc, obs, inv, valid, memory, traj) -> str:
        recent = "\n".join(traj[-4:]) if traj else "(just started)"
        mem = f"\nLessons learned from earlier episodes:\n{memory}\n" if (memory or "").strip() else ""
        actions = "\n".join(f"- {a}" for a in valid)
        return (f"You are an agent in a simulated text science world. Complete this task:\n"
                f"{task_desc}\n{mem}\n"
                f"Recent steps:\n{recent}\n\n"
                f"Current observation:\n{obs[:600]}\n\n"
                f"Inventory:\n{inv[:200]}\n\n"
                f"Rules of thumb: first EXPLORE — open doors and move between rooms (e.g. 'open door "
                f"to kitchen', then 'go to kitchen'), and 'look around' / 'look at X' to find what the "
                f"task needs. Use 'focus on X' ONLY once, and ONLY on the exact thing the task names, "
                f"AFTER you have found it — focusing on the wrong object, or too early, FAILS the task "
                f"immediately. Then perform the required actions (heat/cool/move/mix/read/use).\n\n"
                f"Choose ONE action from this list, copied EXACTLY:\n{actions}\n\n"
                f"Reply with ONLY the single chosen action on the last line.")
