"""Evaluate Agent Orchestra on GPQA-Diamond — does composing orchestration patterns
beat a single agent? Three arms, all on the SAME backend/model (fair):

  single      : one Agent (baseline ~ single chain-of-thought)
  sequential  : Sequential(solver, reviser)  -- solve, then a second pass may correct
  iterative   : IterativeRefinement(solver, critic, converge=approved, max_iter=3)

This is also Orchestra's first *real-workload* functional test: typed State/Delta at every
boundary, durable per-problem checkpoints (crash-resume), Composite patterns, async fan-out.

Honest protocol (matches the GitOfThoughts memory eval, so numbers are comparable):
  - gold answer NEVER enters any prompt; scored post-hoc with the shared got_bench extractor
    (parsed JSON answer -> letter-in-text -> regex -> LLM force-extract fallback).
  - paired bootstrap 95% CI vs the `single` baseline; CI crossing 0 => not significant.

  python benchmarks/eval_gpqa.py --n 100 --arms single,sequential,iterative --tag orch_gpqa_q25
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import os
import shutil
import sys
import time
from pathlib import Path

ORCH = Path(__file__).resolve().parent.parent
V2 = Path("/workspace/v2")
for p in (str(ORCH), str(V2), "/workspace/retreval_git", str(V2 / "benchmarks")):
    if p not in sys.path:
        sys.path.insert(0, p)
os.environ.setdefault("HF_HUB_CACHE", "/home/node/.cache/huggingface/hub")
os.environ.setdefault("VLLM_BASE_URL", "http://localhost:8000/v1")
os.environ.setdefault("VLLM_MODEL", "Qwen/Qwen2.5-7B-Instruct")

from orchestra import Agent, Workflow, State, Delta, Sequential, IterativeRefinement  # noqa: E402
from orchestra.patterns import Node  # noqa: F401,E402
from orchestra.runtime import LocalCheckpointRuntime  # noqa: E402
from orchestra.backends.agents import VLLMBackend  # noqa: E402
from benchmarks.bench_common import load_problems  # noqa: E402
from benchmarks.got_bench import predict, is_ok, format_problem  # noqa: E402

MODEL = os.environ["VLLM_MODEL"]
RESULTS = ORCH / "results"; RESULTS.mkdir(exist_ok=True)
FIELDS = ["bench", "arm", "problem_id", "domain", "expected", "predicted",
          "passed", "k", "wall_s", "tokens", "n_calls"]


# ---- typed state + deltas ----
class GPQAState(State):
    question: str
    answer: str = ""
    reasoning: str = ""
    critique: str = ""
    approved: bool = False


class SolveDelta(Delta):
    writes = {"answer", "reasoning"}
    answer: str = ""
    reasoning: str = ""


class CritiqueDelta(Delta):
    writes = {"critique", "approved"}
    critique: str = ""
    approved: bool = False


SOLVE = ("You are solving a hard graduate-level multiple-choice science question. "
         "Reason carefully, then commit to the single best option. Output the `answer` field "
         "FIRST. `answer` MUST be exactly one letter: A, B, C, or D. `reasoning`: <=60 words.")
REVISE = ("A candidate answer is in the state. Double-check it: re-derive the solution "
          "independently. If the candidate is wrong, correct it; if right, keep it. "
          "`answer` MUST be exactly one letter A/B/C/D; `reasoning`: why.")
CRITIC = ("Critically check the candidate `answer`/`reasoning` in the state for errors. "
          "Set `approved`=true ONLY if the answer is correct and the reasoning is sound; "
          "otherwise `approved`=false and put the specific flaw in `critique`.")
REFINE = ("Re-solve the question, taking the latest `critique` into account if present. "
          "`answer` MUST be exactly one letter A/B/C/D; `reasoning`: corrected derivation.")


class RecordingBackend:
    """Wraps a backend and remembers every raw completion, so the eval can fall back to
    force-extracting a letter from the model's ACTUAL output if structured parsing fails
    (honest: we score the model's real text, never a fabricated answer)."""

    def __init__(self, inner):
        self.inner = inner
        self.name = getattr(inner, "name", "rec")
        self.raw: list[str] = []

    @property
    def available(self):
        return self.inner.available

    def invoke(self, prompt, *, output_schema=None, tools=None):
        out = self.inner.invoke(prompt, output_schema=output_schema, tools=tools)
        self.raw.append(out or "")
        return out


def build_workflow(arm: str, be, ckpt: Path):
    rt = LocalCheckpointRuntime(str(ckpt))
    if arm == "single":
        node = Agent("solver", be, input_schema=GPQAState, output_schema=SolveDelta, instruction=SOLVE)
    elif arm == "sequential":
        node = Sequential(
            Agent("solver", be, input_schema=GPQAState, output_schema=SolveDelta, instruction=SOLVE),
            Agent("reviser", be, input_schema=GPQAState, output_schema=SolveDelta, instruction=REVISE))
    elif arm == "iterative":
        node = IterativeRefinement(
            Agent("refiner", be, input_schema=GPQAState, output_schema=SolveDelta, instruction=REFINE),
            Agent("critic", be, input_schema=GPQAState, output_schema=CritiqueDelta, instruction=CRITIC),
            converge=lambda s: bool(s.approved), max_iterations=3)
    else:
        raise ValueError(f"unknown arm {arm}")
    return Workflow(GPQAState, node, runtime=rt)


async def solve_one(arm, p, be, ckpt_dir, sem):
    async with sem:
        t0 = time.time()
        calls = [0]

        def on_event(kind, path, msg):
            if kind == "agent":
                calls[0] += 1

        # Retry on transient errors / empty parse so flakiness can't leave an empty
        # prediction (the artifact our honesty audit forbids). Fresh ckpt each attempt.
        ans, txt = "", ""
        for attempt in range(3):
            ckpt = ckpt_dir / f"{p['id']}.json"
            ckpt.unlink(missing_ok=True)
            rec = RecordingBackend(be)
            wf = build_workflow(arm, rec, ckpt)
            st = GPQAState(question=format_problem(p))
            try:
                final = await wf.run(st, on_event=on_event)
                ans, txt = final.answer, final.reasoning
            except Exception as e:  # noqa: BLE001
                ans, txt = "", f"[error] {e}"
            # Fall back to the model's actual raw output if structured fields were lost
            if not predict(p, {"text": txt, "answer": ans}) and rec.raw:
                txt = (txt or "") + "\n" + "\n".join(rec.raw)
            if predict(p, {"text": txt, "answer": ans}):
                break
            await asyncio.sleep(0.5 * (attempt + 1))
        pred = predict(p, {"text": txt, "answer": ans})
        # Uniform final-letter elicitation (standard MCQ technique, applied to every arm,
        # no gold) for the rare cases where JSON-coercion left the model's choice unstated.
        if not pred:
            try:
                elic = await asyncio.to_thread(
                    be.invoke,
                    format_problem(p) + "\n\nBased on the above, reply with ONLY the single "
                    "letter (A, B, C, or D) of the best answer.")
                calls[0] += 1
                pred = predict(p, {"text": elic, "answer": elic})
            except Exception:  # noqa: BLE001
                pass
        ok = is_ok(p, pred)
        return {"bench": "gpqa", "arm": arm, "problem_id": p["id"], "domain": p.get("domain", ""),
                "expected": p["expected"], "predicted": str(pred)[:80], "passed": ok,
                "k": 1, "wall_s": round(time.time() - t0, 1), "tokens": 0, "n_calls": calls[0]}


def _done(csv_path):
    s = set()
    if csv_path.exists():
        for r in csv.DictReader(open(csv_path)):
            s.add((r["arm"], r["problem_id"]))
    return s


async def run(n, arms, tag, fresh, workers):
    pool = load_problems("gpqa", n)
    problems = pool[:n]
    print(f"[orch_gpqa] model={MODEL} n={len(problems)} arms={arms} workers={workers}")
    be = VLLMBackend(model=MODEL, temperature=0.3, max_tokens=1536)
    if not be.available:
        raise SystemExit(f"vLLM not reachable at {be.base_url}")

    runs_root = ORCH / "runs_q25" / tag
    csv_path = RESULTS / f"{tag}.csv"
    if fresh:
        shutil.rmtree(runs_root, ignore_errors=True)
        csv_path.unlink(missing_ok=True)
    new = not csv_path.exists()
    f = open(csv_path, "a", newline=""); w = csv.DictWriter(f, fieldnames=FIELDS)
    if new:
        w.writeheader(); f.flush()
    done = _done(csv_path)
    sem = asyncio.Semaphore(workers)
    for arm in arms:
        ckpt_dir = runs_root / arm; ckpt_dir.mkdir(parents=True, exist_ok=True)
        todo = [p for p in problems if (arm, p["id"]) not in done]
        print(f"  arm={arm}: {len(todo)} to solve ({len(problems)-len(todo)} cached)")
        tasks = [solve_one(arm, p, be, ckpt_dir, sem) for p in todo]
        n_done = 0
        for fut in asyncio.as_completed(tasks):
            row = await fut; n_done += 1
            w.writerow(row); f.flush()
            print(f"  [{arm} {n_done}/{len(todo)}] {'PASS' if row['passed'] else 'FAIL'} "
                  f"{row['problem_id']} calls={row['n_calls']} {row['wall_s']}s pred={row['predicted']}")
    f.close()
    print(f"[orch_gpqa] done -> {csv_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--arms", default="single,sequential,iterative")
    ap.add_argument("--tag", default="orch_gpqa_q25")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--fresh", action="store_true")
    args = ap.parse_args()
    asyncio.run(run(args.n, [a.strip() for a in args.arms.split(",") if a.strip()],
                    args.tag, args.fresh, args.workers))


if __name__ == "__main__":
    main()
