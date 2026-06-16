"""TreeSearch — Tree-of-Thoughts as a meta-loop over coding agents.

Per depth level:
  1. expand the current frontier into K child nodes, each a real branch+worktree
     run concurrently by the executor (one coding-agent invocation per child);
  2. score them (the harness self-scores), tag winners/losers;
  3. keep the best (beam width 1) and either go deeper or stop;
finally merge the winning branch into ``main`` as the solution (a real git merge).

This is the git-native generalization of the old in-memory ToT: siblings are now
actual branches explored in parallel worktrees, and "pick + commit the best" is a
real merge to trunk.
"""
from __future__ import annotations

from got.schema import Node, NodeKind, NodeTask
from got.strategy.base import RunContext, StrategyResult


class TreeSearch:
    name = "tree_search"

    def run(self, ctx: RunContext) -> StrategyResult:
        cfg = ctx.config
        problem: str = cfg["problem"]
        k: int = int(cfg.get("k", 4))
        max_depth: int = int(cfg.get("max_depth", 1))
        gold = cfg.get("gold")
        mem_ctx = cfg.get("memory_context")   # cross-problem lessons injected by the runner
        angles: list[str] = cfg.get("angles") or self._default_angles(k, cfg)

        # surface any relevant prior lessons (memory retrieval = git log --grep)
        for hit in ctx.repo.search_memory(problem):
            ctx.emit("log", f"memory: {hit.subject}")

        frontier_sha = ctx.root_sha
        all_nodes: list[Node] = []
        best: Node | None = None
        ndx = 0

        for depth in range(max_depth):
            ctx.emit("phase", f"expand depth {depth} (k={k})")
            children: list[Node] = []
            for i in range(k):
                ndx += 1
                angle = angles[i % len(angles)]
                refine = "" if depth == 0 else (
                    f"\n\nRefine/verify this current best answer: "
                    f"{best.result.structured.get('answer') if best and best.result else ''}"
                )
                children.append(Node(
                    id=f"d{depth}n{i}",
                    kind=NodeKind.explore,
                    parent_ids=[best.id] if best else ["root"],
                    branch=f"explore/d{depth}n{i}",
                    task=NodeTask(
                        prompt=problem + refine,
                        input={"angle": angle, "context": mem_ctx, **({"gold": gold} if gold else {})},
                        extra={"angle": angle, "gold": gold} if gold else {"angle": angle},
                    ),
                ))
            ran = ctx.executor.run_nodes(ctx.repo, frontier_sha, children,
                                         ctx.harness, ctx.on_event)
            all_nodes += ran
            ranked = sorted(ran, key=lambda n: (n.result.score if n.result else -1),
                            reverse=True)
            level_best = ranked[0]
            for n in ranked[1:]:
                if n.commit_sha:
                    ctx.repo.tag(n.commit_sha, f"failed_{n.id}")

            if best is None or (level_best.result and best.result and
                                level_best.result.score > best.result.score):
                best = level_best
                frontier_sha = best.commit_sha or frontier_sha
                ctx.emit("log", f"depth {depth} best={best.id} "
                                f"score={best.result.score:.2f}")
            else:
                ctx.emit("log", f"depth {depth}: no improvement, stopping")
                break

        if best is None or not best.branch:
            return StrategyResult(best_answer="", best_score=0.0,
                                  solution_sha=None, branch=None, nodes=all_nodes)

        # merge the winning branch into main as the solution (real git merge)
        ctx.emit("phase", f"merge winner {best.branch} -> main")
        if best.commit_sha:
            ctx.repo.tag(best.commit_sha, "best")
        mr = ctx.repo.merge("main", [best.branch],
                            f"✅ solution from {best.branch}", at=ctx.root_sha)
        if mr.sha:
            ctx.repo.tag(mr.sha, "solution")
        ctx.emit("merge", f"merged (conflicts auto-resolved: "
                          f"{len(mr.conflicted_files)})", sha=mr.sha,
                 data={"conflicted": mr.conflicted_files,
                       "resolved": mr.driver_resolved})

        answer = best.result.structured.get("answer", best.result.text[:120]) \
            if best.result else ""
        # write a lesson to persistent memory
        ctx.repo.remember("solution", f"{problem[:80]} -> {answer}")

        return StrategyResult(
            best_answer=str(answer),
            best_score=best.result.score if best.result else 0.0,
            solution_sha=mr.sha,
            branch=best.branch,
            nodes=all_nodes,
            extra={"merge": mr.model_dump()},
        )

    @staticmethod
    def _default_angles(k: int, cfg: dict) -> list[str]:
        # If MCQ options are provided, argue one per option (the GPQA-winning trick).
        options = cfg.get("options")
        if options:
            return list(options)
        return [f"approach #{i + 1}" for i in range(k)]
