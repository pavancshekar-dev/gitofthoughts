"""MATH-500 cross-problem memory — does retrieving worked solutions of SIMILAR problems
help, where (unlike GPQA) solution *methods* transfer? Baselines + other methods + memory
substrates + root-cause logging.

Test = MATH-500 rows 0-499. Memory corpus = rows 500-1499 (1000 disjoint problems with the
dataset's GOLD worked solutions — no leakage, study != test). Retrieval = top-k; we log how
many retrieved exemplars share the test problem's subject/level (retrieval-relevance diagnostic).

Arms (--arms): none | static_fewshot | sc5 | markdown | vector | git | graph
  + ablation flags: --content {full,lesson,answeronly}  --subject-filter
Scored with the shared extractor + a uniform sympy-equivalence fallback (reduces false negatives,
applied to every arm). gold answers/solutions appear only for STUDY problems, never for a test one.

  python benchmarks/run_math_memory.py --arms none,static_fewshot,sc5,markdown,vector,git \
     --n-test 500 --n-study 1000 --tag math_mem_q25
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

V2 = Path(__file__).resolve().parent.parent
for p in (str(V2), "/workspace/retreval_git", str(V2 / "benchmarks")):
    if p not in sys.path:
        sys.path.insert(0, p)
os.environ.setdefault("VLLM_BASE_URL", "http://localhost:8000/v1")
os.environ.setdefault("VLLM_MODEL", "Qwen/Qwen2.5-7B-Instruct")
os.environ.setdefault("HF_DATASETS_CACHE", "/workspace/.cache/hf_datasets")
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

import urllib.request                                              # noqa: E402
from got.memory import make_memory                                # noqa: E402
from benchmarks.bench_common import math_extract, math_match, math_normalize  # noqa: E402

MATH_CSV = Path("/workspace/retreval/data/math/math_500_test_with_answers.csv")
RESULTS = V2 / "results"; RESULTS.mkdir(exist_ok=True)
BASE = os.environ["VLLM_BASE_URL"].rstrip("/"); MODEL = os.environ["VLLM_MODEL"]
FIELDS = ["bench", "arm", "problem_id", "domain", "level", "expected", "predicted",
          "passed", "k", "wall_s", "tokens", "n_calls", "ret_subj_match", "ret_lvl_match"]


# ---------- data ----------
def load_rows():
    rows = []
    with open(MATH_CSV, newline="", encoding="utf-8") as f:
        for i, r in enumerate(csv.DictReader(f)):
            rows.append({"id": f"math500_{i}", "question": r["Question"], "expected": r["Answer"],
                         "solution": r.get("Solution", ""), "subject": (r.get("Subject") or "math").strip(),
                         "domain": (r.get("Subject") or "math").strip(), "level": (r.get("Level") or "").strip(),
                         "is_mcq": False})
    return rows


def _normq(q):
    return re.sub(r"[^a-z0-9]", "", (q or "").lower())[:300]


def load_study_corpus(test, n_study):
    """Disjoint MATH-train corpus (gold solutions) for cross-problem memory. Excludes any
    problem whose text matches a MATH-500 test question (leakage guard). Cached to JSON,
    subject-stratified (round-robin) so all 7 subjects are represented."""
    cache = RESULTS / "math_study_corpus.json"
    if cache.exists():
        pool = json.loads(cache.read_text())
    else:
        from datasets import load_dataset
        d = load_dataset("nlile/hendrycks-MATH-benchmark", split="train")
        testq = {_normq(p["question"]) for p in test}
        by = {}
        for r in d:
            if _normq(r["problem"]) in testq:
                continue
            rec = {"id": "study_" + str(r["unique_id"]).replace("/", "_"), "question": r["problem"],
                   "expected": str(r["answer"]), "solution": r["solution"],
                   "subject": (r["subject"] or "math"), "level": str(r["level"] or "")}
            by.setdefault(rec["subject"], []).append(rec)
        pool = []  # round-robin across subjects for balanced coverage
        i = 0
        while any(i < len(v) for v in by.values()):
            for v in by.values():
                if i < len(v):
                    pool.append(v[i])
            i += 1
        cache.write_text(json.dumps(pool))
    return pool[:n_study]


# ---------- scoring (shared extractor + uniform sympy-equivalence fallback) ----------
def _sympy_equiv(a, b):
    try:
        import sympy
        from sympy.parsing.sympy_parser import parse_expr
        ea = parse_expr(a.replace("^", "**"), evaluate=True)
        eb = parse_expr(b.replace("^", "**"), evaluate=True)
        return bool(sympy.simplify(ea - eb) == 0)
    except Exception:
        return False


def math_ok(pred_raw, expected):
    ok, pred = math_match(str(pred_raw), expected)
    if ok:
        return True, pred
    pn, en = math_normalize(pred), math_normalize(expected)
    if pn and en and pn == en:
        return True, pred
    if pn and en and _sympy_equiv(pn, en):
        return True, pred
    return False, pred


# ---------- model ----------
def _vllm(prompt, max_tokens=1024, temperature=0.3, n=1):
    payload = {"model": MODEL, "messages": [{"role": "user", "content": prompt}],
               "temperature": temperature, "max_tokens": max_tokens, "n": n}
    if "qwen3" in MODEL.lower():
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    req = urllib.request.Request(f"{BASE}/chat/completions", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=240) as r:
        b = json.loads(r.read().decode())
    outs = [c["message"]["content"] or "" for c in b["choices"]]
    return outs, (b.get("usage", {}) or {}).get("total_tokens", 0)


SOLVE_TAIL = ("\n\nSolve step by step, then give the final answer on the last line as "
              "'Answer: \\boxed{...}'.")


def solve_prompt(p, context):
    examples = (f"Worked solutions to SIMILAR (different) problems — learn the METHOD, do not "
                f"copy their numbers:\n\n{context}\n\n---\n\nNow solve THIS problem:\n") if context else ""
    return examples + p["question"] + SOLVE_TAIL


def predict_text(p, text):
    pred = math_extract(text) or (text or "").strip()[:80]
    ok, _ = math_ok(text, p["expected"])
    return pred, ok


# ---------- memory entries ----------
def entry_text(rec, content):
    tag = f"[SUBJECT={rec['subject']} LEVEL={rec['level']}]"
    if content == "answeronly":
        return f"{tag} Problem: {rec['question'][:500]}\nAnswer: {rec['expected']}"
    if content == "lesson":  # answer-free distilled method
        try:
            outs, _ = _vllm(f"Worked solution:\n{rec['solution'][:1200]}\n\nIn ONE sentence, state the "
                            f"general method/technique (no numbers, no final answer).", max_tokens=80)
            les = outs[0].strip().split("\n")[0][:300]
        except Exception:
            les = ""
        return f"{tag} Method for a {rec['subject']} problem: {les}"
    # full gold worked solution (default)
    sol = rec["solution"][:900] or f"Answer: {rec['expected']}"
    return f"{tag} Problem: {rec['question'][:500]}\nWorked solution: {sol}\nAnswer: {rec['expected']}"


_RET = re.compile(r"SUBJECT=([^\s\]]+)\s+LEVEL=([^\s\]]*)")


def relevance(ctx, p):
    """Count retrieved exemplars sharing the test problem's subject / level."""
    sm = lm = 0
    for s, l in _RET.findall(ctx or ""):
        if s == p["subject"]:
            sm += 1
        if l == p["level"]:
            lm += 1
    return sm, lm


# ---------- arms ----------
def run_arm(arm, test, corpus, tag, content, subject_filter, static_ex, kret, workers):
    csv_path = RESULTS / f"{tag}_long.csv"
    new = not csv_path.exists()
    f = open(csv_path, "a", newline=""); w = csv.DictWriter(f, fieldnames=FIELDS)
    if new:
        w.writeheader(); f.flush()
    done = set()
    if csv_path.exists():
        for r in csv.DictReader(open(csv_path)):
            done.add((r["arm"], r["problem_id"]))

    # build / load memory store for retrieval arms
    ro = None
    backend = arm.split("_")[0]  # vector_subject -> vector
    if backend in ("markdown", "vector", "git", "graph"):
        store = V2 / "runs_memg" / f"store_{tag}_{arm}_{content}"
        import shutil; shutil.rmtree(store, ignore_errors=True)
        mem = make_memory(backend, store, readonly=False)
        for rec in corpus:
            mem.add(entry_text(rec, content), "success", rec["id"], rec["subject"])
        mem.save()
        ro = make_memory(backend, store, readonly=True)

    todo = [p for p in test if (arm, p["id"]) not in done]
    print(f"[{arm}] content={content} subj_filter={subject_filter} todo={len(todo)}")

    def _one(p):
        t0 = time.time(); ncall = 1; sm = lm = -1
        if arm == "sc5":
            outs, tok = _vllm(p["question"] + SOLVE_TAIL, max_tokens=1024, temperature=0.8, n=5)
            ncall = 5
            cand = [math_normalize(math_extract(o)) for o in outs]
            cand = [c for c in cand if c]
            win = Counter(cand).most_common(1)[0][0] if cand else ""
            # pick the sample whose normalized answer == winner, score its raw text
            text = next((o for o in outs if math_normalize(math_extract(o)) == win), outs[0])
            pred, ok = predict_text(p, text)
        else:
            ctx = ""
            if ro is not None:
                df = p["subject"] if subject_filter else None
                try:
                    ctx = ro._b.get_relevant(p["question"], max_entries=kret, domain_filter=df) or ""
                except TypeError:
                    ctx = ro.get_relevant(p["question"], max_entries=kret) or ""
                sm, lm = relevance(ctx, p)
            elif arm == "static_fewshot":
                ctx = static_ex
            outs, tok = _vllm(solve_prompt(p, ctx), max_tokens=1024)
            text = outs[0]; pred, ok = predict_text(p, text)
            if not pred or not math_extract(text):  # elicitation fallback (uniform, no gold)
                try:
                    e, _ = _vllm(p["question"] + "\n\nWhat is the final answer? Reply with ONLY "
                                 "'\\boxed{...}'.", max_tokens=120)
                    ncall += 1; pred2, ok2 = predict_text(p, e[0])
                    if pred2:
                        pred, ok = pred2, ok2
                except Exception:
                    pass
        return {"bench": "math500", "arm": arm, "problem_id": p["id"], "domain": p["subject"],
                "level": p["level"], "expected": p["expected"], "predicted": str(pred)[:80],
                "passed": ok, "k": kret, "wall_s": round(time.time() - t0, 1), "tokens": tok,
                "n_calls": ncall, "ret_subj_match": sm, "ret_lvl_match": lm}

    n_done = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_one, p): p for p in todo}
        for fut in as_completed(futs):
            row = fut.result(); n_done += 1
            w.writerow(row); f.flush()
            if n_done % 25 == 0 or n_done == len(todo):
                print(f"  [{arm} {n_done}/{len(todo)}] last={row['problem_id']} "
                      f"pass={row['passed']} pred={row['predicted'][:20]}")
    f.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", default="none,static_fewshot,sc5,markdown,vector,git")
    ap.add_argument("--n-test", type=int, default=500)
    ap.add_argument("--n-study", type=int, default=1000)
    ap.add_argument("--tag", default="math_mem_q25")
    ap.add_argument("--content", default="full", choices=["full", "lesson", "answeronly"])
    ap.add_argument("--subject-filter", action="store_true")
    ap.add_argument("--k", type=int, default=3)
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    rows = load_rows()
    test = rows[:args.n_test]
    corpus = load_study_corpus(test, args.n_study)
    tq = {_normq(p["question"]) for p in test}
    assert not any(_normq(c["question"]) in tq for c in corpus), "study/test overlap (leakage)!"
    # 3 fixed exemplars (distinct subjects) for the static_fewshot control
    seen, static = set(), []
    for rec in corpus:
        if rec["subject"] not in seen and rec["solution"]:
            seen.add(rec["subject"]); static.append(entry_text(rec, "full"))
        if len(static) == 3:
            break
    static_ex = "\n\n".join(static)
    print(f"[math_mem] model={MODEL} test={len(test)} corpus={len(corpus)} arms={args.arms}")

    for arm in [a.strip() for a in args.arms.split(",") if a.strip()]:
        run_arm(arm, test, corpus, args.tag, args.content, args.subject_filter,
                static_ex, args.k, args.workers)
    print(f"[math_mem] done -> {RESULTS / (args.tag + '_long.csv')}")


if __name__ == "__main__":
    main()
