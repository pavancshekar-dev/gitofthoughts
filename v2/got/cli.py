"""Headless runner:  python -m got.cli "your problem" [opts]

    python -m got.cli "What is 17*3?" --gold 51 --k 4 --depth 2
    python -m got.cli "Fix the bug in utils.py" --harness claude_cli
    python -m got.cli "Build a parser" --strategy workflow_dag --subtask "lexer" --subtask "grammar"
"""
from __future__ import annotations

import argparse
import sys

from got.engine import Engine
from got.gitcmd import git
from got.repo import ThoughtRepo


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="got", description="git-native reasoning")
    p.add_argument("problem")
    p.add_argument("--strategy", default="tree_search",
                   choices=["tree_search", "workflow_dag"])
    p.add_argument("--harness", default="mock")
    p.add_argument("--k", type=int, default=4)
    p.add_argument("--depth", type=int, default=1)
    p.add_argument("--gold", default=None)
    p.add_argument("--subtask", action="append", default=[], dest="subtasks")
    p.add_argument("--root", default="runs")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--resume", action="store_true",
                   help="reuse already-committed nodes from a prior (crashed) run")
    p.add_argument("--id", default=None, help="fixed problem id (for resume)")
    args = p.parse_args(argv)

    from got.executor.local import LocalThreadExecutor
    eng = Engine(root_dir=args.root, harness=args.harness, strategy=args.strategy,
                 executor=LocalThreadExecutor(max_workers=args.workers))
    cfg = {"k": args.k, "max_depth": args.depth}
    if args.gold:
        cfg["gold"] = args.gold
    if args.subtasks:
        cfg["subtasks"] = args.subtasks

    def ev(e):
        print(f"  [{e.kind:5}] {e.message}")

    out = eng.run(args.problem, config=cfg, problem_id=args.id,
                  resume=args.resume, on_event=ev)
    print("\n" + "=" * 60)
    print(f"ANSWER : {out['best_answer']}")
    print(f"SCORE  : {out['best_score']:.2f}   nodes={out['n_nodes']}   "
          f"harness={out['harness']}   strategy={out['strategy']}")
    print(f"REPO   : {out['repo_path']}")
    print("=" * 60)
    print("Reasoning DAG (git):")
    repo = ThoughtRepo(args.root, out["problem_id"])
    print(git(repo.root, "log", "--exclude=refs/notes/*", "--all", "--graph",
              "--oneline", "--decorate", check=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
