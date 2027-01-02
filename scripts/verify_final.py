"""Check the final result from the published raw answers, with no model calls.

  python scripts/verify_final.py

Reads runs/paid/final/{base,trained}/attempts.jsonl.gz, which are every graded answer of the
final evaluation. For each attempt it finds the answer the model submitted, grades it again with
ripple.grader against data/eval.jsonl, and stops if any stored score differs. Then it recomputes
the headline gain and its interval with ripple.compare. A third run, if present (the untrained
Qwen3.6-35B-A3B reference), is regraded the same way.
"""
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ripple.compare import compare, line  # noqa: E402
from ripple.evaluate import load  # noqa: E402
from ripple.grader import grade  # noqa: E402
from ripple.tools import SUBMITS  # noqa: E402

FINAL = ROOT / "runs" / "paid" / "final"


def read(name):
    path = FINAL / name / "attempts.jsonl.gz"
    if not path.exists():
        return None
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [json.loads(x) for x in f]


def submission(r):
    """The first submit call in the transcript: the episode ends there."""
    for m in r["messages"]:
        for c in m.get("tool_calls") or []:
            if c["name"] in SUBMITS:
                return c["name"], c["arguments"]
    return None


def regrade(name, rows, tasks):
    seen, bad = set(), []
    for r in rows:
        key = (r["task"], r["try"])
        if key in seen:
            bad.append((key, "duplicate attempt"))
        seen.add(key)
        sub = submission(r)
        if sub is None:  # no answer: must have scored nothing
            if r["strict"] or r["reward"]:
                bad.append((key, "scored without a submission"))
            continue
        g = grade(tasks[r["task"]], *sub)
        if (g.reward, g.strict) != (r["reward"], r["strict"]):
            bad.append((key, f"stored {r['reward']}/{r['strict']}, regraded {g.reward}/{g.strict}"))
    missing = {(t, i) for t in tasks for i in range(4)} - seen
    print(f"{name:8s} {len(rows)} attempts regraded, {len(bad)} mismatches, {len(missing)} missing, "
          f"strict {sum(r['strict'] for r in rows) / len(rows):.1%}")
    for key, why in bad[:10]:
        print("   ", key, why)
    return not bad and not missing


def main():
    tasks = {t.id: t for t in load(ROOT / "data" / "eval.jsonl")}
    runs = {n: read(n) for n in ("base", "trained", "big35b")}
    if runs["base"] is None or runs["trained"] is None:
        raise SystemExit("raw answers not found under runs/paid/final/")
    ok = all(regrade(n, rows, tasks) for n, rows in runs.items() if rows is not None)
    c = compare(runs["base"], runs["trained"])
    print(line("4B untrained -> 4B trained", c["overall"]))
    if runs["big35b"] is not None:
        print(line("35B untrained -> 4B trained", compare(runs["big35b"], runs["trained"])["overall"]))
    stored = json.loads((FINAL / "comparison.json").read_text(encoding="utf-8"))
    same = abs(stored["overall"]["gain"] - c["overall"]["gain"]) < 1e-12
    print("matches comparison.json:", "yes" if same else "NO")
    if not (ok and same):
        raise SystemExit(1)
    print("verified")


if __name__ == "__main__":
    main()
