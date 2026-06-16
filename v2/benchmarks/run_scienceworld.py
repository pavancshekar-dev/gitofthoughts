"""ScienceWorld cross-episode memory experiment.

For each memory backend (arm), process episodes SEQUENTIALLY so memory accumulates.
Per episode: retrieve lessons BEFORE acting (episode N sees only <N), run a full
episode via InteractiveHarness, then distill ONE answer-free lesson and write it.
The per-episode score + running mean give a learning curve; arms are independent.

Honest: gold never in prompt (env supplies score); lessons are generalizable (no
specific objects/rooms). Resumable (skip done arm×problem). Budget-bounded.

  python benchmarks/run_scienceworld.py --task-subset boil,melt --n-test 5 \
     --backends none,markdown,vector,git --step-limit 40 --tag sw1 --budget-hours 9
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

# env for the Java backend + repos on path
os.environ.setdefault("JAVA_HOME", "/workspace/jdk17")
os.environ["PATH"] = "/workspace/jdk17/bin:" + os.environ.get("PATH", "")
V2 = Path(__file__).resolve().parent.parent
for p in (str(V2), "/workspace/retreval_git"):
    if p not in sys.path:
        sys.path.insert(0, p)
os.environ.setdefault("VLLM_BASE_URL", "http://localhost:8000/v1")
os.environ.setdefault("VLLM_MODEL", "Qwen/Qwen3.5-9B")
os.environ.setdefault("TEMPERATURE", "0.3")

from got.harness.scienceworld_env import SWEnv          # noqa: E402
from got.harness.interactive import InteractiveHarness   # noqa: E402
from got.memory import make_memory                       # noqa: E402
from got.schema import NodeTask                          # noqa: E402

RESULTS = V2 / "results"
RESULTS.mkdir(exist_ok=True)
FIELDS = ["bench", "arm", "problem_id", "domain", "expected", "predicted", "passed",
          "k", "wall_s", "tokens", "n_calls", "episode_idx", "task_name", "variation",
          "score", "steps", "cum_mean_score"]
BASE = os.environ["VLLM_BASE_URL"].rstrip("/")
MODEL = os.environ["VLLM_MODEL"]


def vllm_healthy(retries=20, delay=10):
    for _ in range(retries):
        try:
            with urllib.request.urlopen(f"{BASE}/models", timeout=8) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(delay)
    return False


def distill_lesson(task_desc, trajectory, score):
    """One cheap LLM call -> a generalizable, object-free lesson."""
    outcome = "succeeded" if score >= 0.67 else ("made partial progress" if score > 0 else "failed")
    prompt = (f"A text-world science agent attempted this task:\n{task_desc}\n\n"
              f"Trajectory (it {outcome}, score {score:.2f}/1.0):\n{trajectory[:1200]}\n\n"
              "Write ONE generalizable lesson for SIMILAR science tasks: a strategy or a pitfall. "
              "Do NOT mention specific rooms, objects, or numbers from this episode. One sentence, "
              "start with 'INSIGHT:' if it succeeded else 'PITFALL:'.")
    try:
        payload = {"model": MODEL, "messages": [{"role": "user", "content": prompt}],
                   "temperature": 0.3, "max_tokens": 80,
                   "chat_template_kwargs": {"enable_thinking": False}}
        req = urllib.request.Request(f"{BASE}/chat/completions", data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=60) as r:
            t = json.loads(r.read().decode())["choices"][0]["message"]["content"] or ""
        import re
        t = re.sub(r"^(INSIGHT|PITFALL)\s*:\s*", "", t.strip()).split("\n")[0][:300]
        return t
    except Exception:
        return ""


def build_episodes(task_subset, n_test):
    eps = []  # (task, variation)
    per = {}
    for t in task_subset:
        try:
            vs = SWEnv.variations(t, "test")[:n_test]
        except Exception as e:
            print(f"[warn] variations({t}) failed: {e}")
            vs = list(range(n_test))
        per[t] = vs
    # round-robin by position so each task type recurs as episodes progress (learning curve)
    maxlen = max((len(v) for v in per.values()), default=0)
    for i in range(maxlen):
        for t in task_subset:
            if i < len(per[t]):
                eps.append((t, per[t][i]))
    return eps


def _done(csv_path):
    done = set()
    if csv_path.exists():
        for r in csv.DictReader(open(csv_path)):
            done.add((r["arm"], r["problem_id"]))
    return done


def run(task_subset, n_test, backends, step_limit, tag, budget_s, action_cap):
    if not vllm_healthy():
        print("[fatal] vLLM not reachable"); sys.exit(1)
    csv_path = RESULTS / f"{tag}_scienceworld_long.csv"
    new = not csv_path.exists()
    f = open(csv_path, "a", newline="")
    w = csv.DictWriter(f, fieldnames=FIELDS)
    if new:
        w.writeheader(); f.flush()
    done = _done(csv_path)
    episodes = build_episodes(task_subset, n_test)
    print(f"[sw] {len(episodes)} episodes/arm x {len(backends)} backends; tasks={task_subset}")
    start = time.monotonic()

    for backend in backends:
        store = V2 / "runs_sw" / f"mem_{tag}_{backend}"
        mem = make_memory(backend, store, readonly=False)
        cum = []
        for ep_idx, (task, var) in enumerate(episodes):
            pid = f"{task}_v{var}"
            if (backend, pid) in done:
                # keep cum stats roughly consistent on resume
                continue
            if time.monotonic() - start > budget_s:
                print(f"[sw] budget reached during {backend}; stopping"); f.close(); return
            if not vllm_healthy(retries=6, delay=10):
                print("[sw] vLLM down; stopping"); f.close(); return
            t0 = time.time()
            try:
                env = SWEnv(task, var, step_limit=step_limit, simplification="easy")
                task_desc = env.task_description()
                ctx = mem.get_relevant(task_desc, max_entries=3)   # retrieve BEFORE acting
                h = InteractiveHarness(env, max_steps=step_limit, action_cap=action_cap)
                res = h.run(NodeTask(prompt=task_desc, input={"context": ctx}), Path("/tmp"))
                score = res.score
                lesson = distill_lesson(task_desc, res.text, score)
                if lesson:
                    mem.add(lesson, "insight" if score >= 0.5 else "failure", pid, task)
                    mem.save()
            except Exception as e:  # noqa: BLE001
                import traceback; traceback.print_exc()
                score = 0.0
                res = None
            wall = round(time.time() - t0, 1)
            cum.append(score)
            row = {"bench": "scienceworld", "arm": backend, "problem_id": pid, "domain": task,
                   "expected": "1.0", "predicted": round(score, 3), "passed": score >= 1.0,
                   "k": 1, "wall_s": wall,
                   "tokens": (res.raw.get("total_tokens", 0) if res else 0),
                   "n_calls": (res.raw.get("n_calls", 0) if res else 0),
                   "episode_idx": ep_idx, "task_name": task, "variation": var,
                   "score": round(score, 3), "steps": (res.raw.get("steps", 0) if res else 0),
                   "cum_mean_score": round(sum(cum) / len(cum), 3)}
            w.writerow(row); f.flush()
            print(f"  [{backend}/{ep_idx+1}/{len(episodes)}] {task} v{var} "
                  f"score={score:.2f} steps={row['steps']} {wall:.0f}s cum={row['cum_mean_score']}")
        # persist cost report sidecar
        try:
            (store / "cost.json").write_text(json.dumps(mem.cost_report(), indent=2))
        except Exception:
            pass
    f.close()
    print(f"[sw] done -> {csv_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task-subset", default="boil")
    ap.add_argument("--n-test", type=int, default=5)
    ap.add_argument("--backends", default="none,markdown,vector,git")
    ap.add_argument("--step-limit", type=int, default=40)
    ap.add_argument("--action-cap", type=int, default=50)
    ap.add_argument("--tag", default="sw1")
    ap.add_argument("--budget-hours", type=float, default=9.0)
    args = ap.parse_args()
    tasks = [t.strip() for t in args.task_subset.split(",") if t.strip()]
    backends = [b.strip() for b in args.backends.split(",") if b.strip()]
    run(tasks, args.n_test, backends, args.step_limit, args.tag,
        args.budget_hours * 3600, args.action_cap)


if __name__ == "__main__":
    main()
