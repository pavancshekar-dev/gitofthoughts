"""WorkflowDAG — task decomposition as feature branches, composed by merge.

Each subtask becomes a ``feat/<id>`` branch worked in its own worktree (in
parallel where independent), then all leaves are merged into ``main``. Overlapping
result files are reconciled by the git merge driver — i.e. the subtask results
are *merged*, not concatenated by an LLM.
"""
from __future__ import annotations

from got.schema import Node, NodeKind, NodeTask
from got.strategy.base import RunContext, StrategyResult


class WorkflowDAG:
    name = "workflow_dag"

    def run(self, ctx: RunContext) -> StrategyResult:
        cfg = ctx.config
        problem: str = cfg["problem"]
        subtasks: list = cfg.get("subtasks") or self._auto_decompose(problem, cfg)

        ctx.emit("phase", f"decompose into {len(subtasks)} feat-branches")
        nodes: list[Node] = []
        for i, st in enumerate(subtasks):
            prompt = st if isinstance(st, str) else st.get("prompt", "")
            sid = st.get("id") if isinstance(st, dict) else f"s{i}"
            nodes.append(Node(
                id=sid,
                kind=NodeKind.feat,
                parent_ids=["root"],
                branch=f"feat/{sid}",
                task=NodeTask(prompt=prompt, input={"subtask_of": problem},
                              extra={"angle": prompt}),
            ))

        ran = ctx.executor.run_nodes(ctx.repo, ctx.root_sha, nodes,
                                     ctx.harness, ctx.on_event)
        done = [n for n in ran if n.commit_sha]

        ctx.emit("phase", f"merge {len(done)} feat-branches -> main")
        mr = ctx.repo.merge("main", [n.branch for n in done],
                            "🔀 integrate subtasks", at=ctx.root_sha)
        if mr.sha:
            ctx.repo.tag(mr.sha, "solution")
        ctx.emit("merge",
                 f"integrated {len(done)} branches "
                 f"(reconciled: {len(mr.conflicted_files)})",
                 sha=mr.sha,
                 data={"conflicted": mr.conflicted_files})

        answers = [n.result.structured.get("answer", "") for n in done if n.result]
        return StrategyResult(
            best_answer=" | ".join(a for a in answers if a),
            best_score=sum(n.result.score for n in done if n.result) / max(1, len(done)),
            solution_sha=mr.sha,
            branch="main",
            nodes=ran,
            extra={"merge": mr.model_dump(), "subtasks": len(subtasks)},
        )

    @staticmethod
    def _auto_decompose(problem: str, cfg: dict) -> list[str]:
        n = int(cfg.get("k", 3))
        return [f"Subtask {i + 1} of: {problem}" for i in range(n)]
