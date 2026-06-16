"""Thin ScienceWorld wrapper normalizing the API the InteractiveHarness expects.

ScienceWorld (pip `scienceworld`, Java backend via py4j) exposes a large action
space (~hundreds of valid actions/step, dominated by combinatorial connect/disconnect
noise). We expose: reset()->(obs,info), step(a)->(obs,reward,done,info), a trimmed
valid-action list for the LLM prompt (full list kept for fuzzy matching), score 0-100,
task description, and train/test variation lists.
"""
from __future__ import annotations

# verbs that carry task signal; the combinatorial connect/disconnect/mix-everything
# actions are dropped from what we SHOW the model (still matchable via the full list).
_DROP_PREFIX = ("connect ", "disconnect")


def _trim_actions(valid, cap: int = 50):
    keep, seen = [], set()
    for a in valid:
        if a.startswith(_DROP_PREFIX):
            continue
        if a in seen:
            continue
        seen.add(a)
        keep.append(a)
    return keep[:cap]


class SWEnv:
    def __init__(self, task_name: str, variation: int, step_limit: int = 50,
                 simplification: str = "easy"):
        from scienceworld import ScienceWorldEnv
        self._env = ScienceWorldEnv("", envStepLimit=step_limit)
        self.task_name = task_name
        self.variation = variation
        self._env.load(task_name, variation, simplification)
        self._valid_full: list[str] = []

    def reset(self):
        obs, info = self._env.reset()
        self._valid_full = info.get("valid", []) or []
        return obs, info

    def step(self, action: str):
        obs, reward, done, info = self._env.step(action)
        self._valid_full = info.get("valid", self._valid_full) or self._valid_full
        return obs, reward, bool(done), info

    def valid_full(self) -> list[str]:
        return self._valid_full or self._env.get_valid_action_object_combinations()

    def valid_trimmed(self, cap: int = 50) -> list[str]:
        return _trim_actions(self.valid_full(), cap)

    def score(self) -> float:
        return float(getattr(self._env, "lastStepScore", 0) or 0)

    def task_description(self) -> str:
        return self._env.get_task_description()

    # ---- static helpers for the runner ----
    @staticmethod
    def task_names() -> list[str]:
        from scienceworld import ScienceWorldEnv
        return ScienceWorldEnv("", envStepLimit=1).get_task_names()

    @staticmethod
    def variations(task_name: str, split: str = "test") -> list[int]:
        from scienceworld import ScienceWorldEnv
        e = ScienceWorldEnv("", envStepLimit=1)
        e.load(task_name, 0, "easy")
        if split == "train":
            return list(e.get_variations_train())
        if split == "dev":
            return list(e.get_variations_dev())
        return list(e.get_variations_test())
