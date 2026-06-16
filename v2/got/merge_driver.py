"""Custom git merge driver for reasoning result files.

git invokes:  python -m got.merge_driver <base> <ours> <theirs> <resolver>
where <ours> is also the path the merged result must be written back to.
Exit 0 = resolved cleanly, non-zero = leave a conflict.

This is what turns "combine two thoughts" into a *real* git merge: when two
exploration branches both touch ``node/output.json`` / ``node/thought.md``,
git calls this driver to reconcile them instead of producing a textual conflict.

``resolver`` is "module:func" so the reconcile policy is pluggable — the default
is a deterministic union/deep-merge (offline, test-friendly); an LLM-backed
reconciler can be dropped in by pointing the repo's merge driver at it.
"""
from __future__ import annotations

import importlib
import json
import sys
from typing import Callable


def reconcile(base: str, ours: str, theirs: str) -> tuple[str, bool]:
    """Default deterministic reconciler. Returns (merged_text, resolved?)."""
    # JSON result files: deep-merge, averaging numeric fields (e.g. scores).
    try:
        o, t = json.loads(ours or "{}"), json.loads(theirs or "{}")
        if isinstance(o, dict) and isinstance(t, dict):
            return json.dumps(_deep_merge(o, t), indent=2, default=str), True
    except (json.JSONDecodeError, TypeError):
        pass
    # Markdown / free text: union the distinct content.
    return _union_text(ours, theirs), True


def _deep_merge(a: dict, b: dict) -> dict:
    out = dict(a)
    for k, v in b.items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = _deep_merge(out[k], v)
        elif k in out and isinstance(out[k], (int, float)) and isinstance(v, (int, float)):
            out[k] = round((out[k] + v) / 2, 6)          # average competing scores
        elif k in out and isinstance(out[k], list) and isinstance(v, list):
            out[k] = out[k] + [x for x in v if x not in out[k]]
        elif k in out and out[k] != v and isinstance(out[k], str) and isinstance(v, str):
            out[k] = _union_text(out[k], v)
        else:
            out.setdefault(k, v)
    return out


def _union_text(ours: str, theirs: str) -> str:
    ours, theirs = (ours or "").strip(), (theirs or "").strip()
    if not theirs or theirs in ours:
        return ours + "\n"
    if not ours or ours in theirs:
        return theirs + "\n"
    return f"{ours}\n\n<!-- merged with sibling branch -->\n\n{theirs}\n"


def _load_resolver(spec: str) -> Callable[[str, str, str], tuple[str, bool]]:
    if not spec or ":" not in spec:
        return reconcile
    mod, func = spec.split(":", 1)
    try:
        return getattr(importlib.import_module(mod), func)
    except (ImportError, AttributeError):
        return reconcile


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        return 2
    base_p, ours_p, theirs_p = argv[0], argv[1], argv[2]
    resolver_spec = argv[3] if len(argv) > 3 else "got.merge_driver:reconcile"

    def read(p):
        try:
            return open(p, encoding="utf-8").read()
        except OSError:
            return ""

    resolver = _load_resolver(resolver_spec)
    merged, ok = resolver(read(base_p), read(ours_p), read(theirs_p))
    with open(ours_p, "w", encoding="utf-8") as f:
        f.write(merged)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
