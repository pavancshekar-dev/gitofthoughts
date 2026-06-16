"""Experiment A1 — functional/distributed phase of mergeable multi-agent memory.

Pre-registered in preregistrations/expA_merge_memory.md (commit b2de6811a).

Two worker PROCESSES each clone a central BARE repo, accumulate lessons on their own
memory branch (agent1-memory / agent2-memory), and push. An orchestrator fetches both
and performs a real three-way `git merge`. Deliverables (logged + JSON summary):

  (i)   end-to-end merge succeeds across processes via the bare repo;
  (ii)  conflict count + classification for disjoint-domain lessons
        (expected 0 — the store uses content-hashed filenames, so distinct lessons
        can never collide on path; VERIFIED, not assumed);
  (iii) 5 deliberately conflicting KEYED lessons (same path, contradictory content)
        on both branches -> git surfaces every one as a merge conflict, while
        `cat a/* b/* > merged` silently keeps both contradictions.

Honest structural note (this IS a finding): with content-addressed filenames
(the GitMemory default), merge is conflict-free by construction *and* contradictions
coexist silently — the same failure mode as naive concat. Conflict-surfacing requires
a keyed layout (one file per topic/key). git supports both and makes the contradiction
visible exactly when the layout encodes "same slot"; concat never can.

  --mode stub : deterministic placeholder lessons (plumbing test, no model tokens)
  --mode real : lessons distilled by the live model over stratified MATH study sets
                (S1=Algebra+Number Theory, S2=Geometry+Precalculus) — feeds A2.

  python benchmarks/run_merge_a1.py --mode stub --n-lessons 20
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

V2 = Path(__file__).resolve().parent.parent
ROOT = V2 / "runs_memg" / "expA_a1"
RESULTS = V2 / "results"

S1_DOMAINS = ["Algebra", "Number Theory"]
S2_DOMAINS = ["Geometry", "Precalculus"]

STUB_LESSONS = {
    "agent1": [
        ("Algebra", "STUB: For quadratic ax^2+bx+c, sum of roots is -b/a and product c/a (Vieta)."),
        ("Algebra", "STUB: Completing the square turns x^2+bx into (x+b/2)^2-(b/2)^2."),
        ("Number Theory", "STUB: gcd(a,b)*lcm(a,b)=a*b for positive integers."),
        ("Number Theory", "STUB: A number is divisible by 9 iff its digit sum is divisible by 9."),
        ("Algebra", "STUB: For geometric series with |r|<1, the sum is a/(1-r)."),
    ],
    "agent2": [
        ("Geometry", "STUB: The area of a triangle is rs where r is inradius and s semi-perimeter."),
        ("Geometry", "STUB: Inscribed angle is half the central angle subtending the same arc."),
        ("Precalculus", "STUB: sin^2 x + cos^2 x = 1; divide by cos^2 x to get tan/sec identity."),
        ("Precalculus", "STUB: De Moivre: (cos t + i sin t)^n = cos nt + i sin nt."),
        ("Geometry", "STUB: Heron's formula: area = sqrt(s(s-a)(s-b)(s-c))."),
    ],
}

# Same KEY (file path), contradictory content — modeling a keyed lesson store where
# two agents learned incompatible rules for the same slot.
CONFLICT_KEYS = [
    ("keyed_zero_power", "0^0 should be treated as 1 in combinatorial identities.",
                          "0^0 should be treated as undefined; split the cases."),
    ("keyed_modular_div", "You may divide both sides of a congruence by any nonzero k.",
                           "Divide a congruence by k only when gcd(k, m) = 1."),
    ("keyed_sqrt_branch", "sqrt(x^2) simplifies to x.",
                           "sqrt(x^2) simplifies to |x|; sign analysis required."),
    ("keyed_log_domain", "log(ab) = log a + log b unconditionally.",
                          "log(ab) = log a + log b only for a,b > 0."),
    ("keyed_series_swap", "You can always swap the order of double summations.",
                           "Swap summation order only with absolute convergence."),
]


def sh(args, cwd=None, check=True):
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"{' '.join(args)} failed in {cwd}:\n{r.stdout}\n{r.stderr}")
    return r


GIT_ENV_ID = ["-c", "user.name=maintainer", "-c", "user.email=dev@local"]


def git(repo, *args, check=True):
    return sh(["git", *GIT_ENV_ID, "-C", str(repo), *args], check=check)


def write_lesson(clone: Path, text: str, domain: str, problem_id: str,
                 keyed: str | None = None) -> str:
    """Write one lesson file in the EXACT GitMemory layout and commit it."""
    mem = clone / "memory"
    mem.mkdir(exist_ok=True)
    if keyed:
        fname = f"{keyed}.md"            # keyed layout: same key -> same path
    else:
        h = hashlib.sha256(text.encode()).hexdigest()[:8]
        fname = f"insight_{h}.md"        # GitMemory content-addressed default
    (mem / fname).write_text(
        f"# [INSIGHT]\n\n{text}\n\n---\nProblemId: {problem_id}\n"
        f"Category: {domain}\nCreatedAt: {datetime.now().isoformat()}\n",
        encoding="utf-8")
    git(clone, "add", f"memory/{fname}")
    git(clone, "commit", "-q", "-m", f"[MEMORY:INSIGHT] {text[:60]}\n\nDomain: {domain}")
    return fname


def agent_worker(agent: str, central: Path, workdir: Path, lessons: list,
                 keyed_pairs=None, log=print) -> dict:
    """One worker process body: clone central, write lessons on own branch, push."""
    clone = workdir / agent
    sh(["git", "clone", "-q", str(central), str(clone)])
    branch = f"{agent}-memory"
    git(clone, "checkout", "-q", "-b", branch)
    files = [write_lesson(clone, text, dom, f"{agent}_study_{i}")
             for i, (dom, text) in enumerate(lessons)]
    if keyed_pairs:
        for key, text in keyed_pairs:
            files.append(write_lesson(clone, text, "injected", f"{agent}_conflict",
                                      keyed=key))
    git(clone, "push", "-q", "origin", branch)
    log(f"  [{agent}] wrote {len(files)} lessons on {branch}, pushed to central")
    return {"agent": agent, "branch": branch, "files": files}


def merge_branches(central: Path, workdir: Path, tag: str, log=print) -> dict:
    """Orchestrator: fresh clone, fetch both branches, three-way merge."""
    orch = workdir / f"orchestrator_{tag}"
    sh(["git", "clone", "-q", str(central), str(orch)])
    git(orch, "fetch", "-q", "origin", "agent1-memory", "agent2-memory")
    git(orch, "checkout", "-q", "-b", f"merged-{tag}", "origin/agent1-memory")
    m = git(orch, "merge", "--no-edit", "origin/agent2-memory", check=False)
    conflicts = []
    if m.returncode != 0:
        u = git(orch, "diff", "--name-only", "--diff-filter=U")
        conflicts = [l for l in u.stdout.splitlines() if l.strip()]
    markers = {}
    for cf in conflicts:
        body = (orch / cf).read_text(encoding="utf-8")
        markers[cf] = ("<<<<<<<" in body and "=======" in body and ">>>>>>>" in body)
    n_files = len(list((orch / "memory").glob("*.md"))) if (orch / "memory").exists() else 0
    log(f"  [merge:{tag}] rc={m.returncode} conflicts={len(conflicts)} "
        f"merged_files={n_files} markers_ok={all(markers.values()) if markers else 'n/a'}")
    return {"tag": tag, "returncode": m.returncode, "n_conflicts": len(conflicts),
            "conflict_files": conflicts, "conflict_markers_present": markers,
            "merged_file_count": n_files, "orch_dir": str(orch)}


def concat_control(workdir: Path, log=print) -> dict:
    """`cat a/* b/* > merged` control: contradictions silently coexist."""
    out = workdir / "concat_merged"
    out.mkdir(exist_ok=True)
    kept, dupes = 0, 0
    for agent in ("agent1", "agent2"):
        src = workdir / agent / "memory"
        for f in sorted(src.glob("*.md")):
            dst = out / f"{agent}__{f.name}"
            dst.write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
            kept += 1
    keys = {}
    for f in out.glob("*__keyed_*.md"):
        k = f.name.split("__", 1)[1]
        keys.setdefault(k, []).append(f.name)
    contradictions = {k: v for k, v in keys.items() if len(v) > 1}
    dupes = len(contradictions)
    log(f"  [concat] kept {kept} files; {dupes} contradictory key(s) silently "
        f"coexist with NO error signal")
    return {"files_kept": kept, "silently_coexisting_contradictions": dupes,
            "contradiction_keys": sorted(contradictions)}


def run(mode: str, n_lessons: int) -> dict:
    assert mode == "stub", "real mode requires the model+study sets (GPU); use --mode stub"
    ts = time.strftime("%Y%m%d_%H%M%S")
    workdir = ROOT / f"{mode}_{ts}"
    workdir.mkdir(parents=True)
    logf = open(workdir / "transcript.log", "w")

    def log(msg):
        print(msg)
        logf.write(msg + "\n")
        logf.flush()

    log(f"=== A1 functional phase (mode={mode}) {ts} ===")
    central = workdir / "central.git"
    sh(["git", "init", "-q", "--bare", str(central)])
    # seed an initial commit so clones have a common ancestor (true 3-way merge)
    seed = workdir / "_seed"
    sh(["git", "clone", "-q", str(central), str(seed)])
    (seed / "problem.md").write_text("expA shared memory root\n")
    git(seed, "add", "problem.md")
    git(seed, "commit", "-q", "-m", "root: shared memory ancestor")
    git(seed, "push", "-q", "origin", "master")
    log(f"  central bare repo at {central} (seeded common ancestor)")

    # --- Phase 1: disjoint-domain lessons, two separate worker PROCESSES ---
    procs = []
    for agent in ("agent1", "agent2"):
        cmd = [sys.executable, __file__, "--agent-worker", agent,
               "--central", str(central), "--workdir", str(workdir),
               "--n-lessons", str(n_lessons)]
        procs.append((agent, subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                              stderr=subprocess.STDOUT, text=True)))
    for agent, p in procs:
        out, _ = p.communicate(timeout=300)
        log(out.rstrip())
        if p.returncode != 0:
            raise RuntimeError(f"{agent} worker failed")
    log("  two worker processes pushed disjoint-domain memory branches")

    disjoint = merge_branches(central, workdir, "disjoint", log)

    # --- Phase 2: inject 5 keyed conflicts on BOTH branches, re-merge ---
    for agent, idx in (("agent1", 1), ("agent2", 2)):
        clone = workdir / agent
        git(clone, "checkout", "-q", f"{agent}-memory")
        for key, c1, c2 in CONFLICT_KEYS:
            write_lesson(clone, c1 if idx == 1 else c2, "injected",
                         f"{agent}_conflict", keyed=key)
        git(clone, "push", "-q", "origin", f"{agent}-memory")
    log(f"  injected {len(CONFLICT_KEYS)} keyed contradictory lessons on each branch")

    conflict = merge_branches(central, workdir, "injected", log)
    concat = concat_control(workdir, log)

    summary = {
        "mode": mode, "ts": ts, "workdir": str(workdir),
        "preregistration": "preregistrations/expA_merge_memory.md @ b2de6811a",
        "phase1_disjoint_merge": disjoint,
        "phase2_injected_merge": conflict,
        "concat_control": concat,
        "deliverables": {
            "i_end_to_end_merge_succeeds": disjoint["returncode"] == 0,
            "ii_disjoint_conflicts_expected_0": disjoint["n_conflicts"],
            "iii_injected_conflicts_surfaced": conflict["n_conflicts"],
            "iii_expected": len(CONFLICT_KEYS),
            "concat_silent_contradictions": concat["silently_coexisting_contradictions"],
        },
    }
    RESULTS.mkdir(exist_ok=True)
    out_json = RESULTS / f"expA_a1_{mode}_{ts}.json"
    out_json.write_text(json.dumps(summary, indent=2))
    log(f"  summary -> {out_json}")
    logf.close()
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["stub", "real"], default="stub")
    ap.add_argument("--n-lessons", type=int, default=5)
    ap.add_argument("--agent-worker", default=None, help="(internal) run as worker process")
    ap.add_argument("--central", default=None)
    ap.add_argument("--workdir", default=None)
    args = ap.parse_args()

    if args.agent_worker:
        lessons = STUB_LESSONS[args.agent_worker][: args.n_lessons]
        agent_worker(args.agent_worker, Path(args.central), Path(args.workdir), lessons)
        return

    s = run(args.mode, args.n_lessons)
    d = s["deliverables"]
    print("\n=== A1 DELIVERABLES ===")
    print(f"(i)   merge end-to-end OK : {d['i_end_to_end_merge_succeeds']}")
    print(f"(ii)  disjoint conflicts  : {d['ii_disjoint_conflicts_expected_0']} (expected 0)")
    print(f"(iii) injected surfaced   : {d['iii_injected_conflicts_surfaced']}/{d['iii_expected']}"
          f" vs concat silent: {d['concat_silent_contradictions']}")


if __name__ == "__main__":
    main()
