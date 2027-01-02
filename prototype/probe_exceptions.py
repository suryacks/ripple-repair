"""Can "name the one exception that fixes it" replace the conflict certificate?

For infeasible tasks, find every single negotiable rule whose waiver restores a valid
repair, then measure how well guessing does. Sickness, certification and rest are
treated as non-negotiable; days off, shift caps and locked commitments are negotiable.

Usage: python probe_exceptions.py [instances] [processes]
"""
import random
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from statistics import mean, median

from probe import SETTINGS, feasible, generate

NEGOTIABLE = ("off", "cap", "lock")


def one(seed):
    cfg, rng = SETTINGS["hard"], random.Random(f"exc-{seed}")
    facts, sick, plan = generate(cfg, rng)
    allf = facts + sick
    if feasible(cfg, allf):
        return None
    options = [f for f in allf if f[0] in NEGOTIABLE]
    fixes = [f for f in options if feasible(cfg, [g for g in allf if g != f])]
    broken_days = {d for (d, s), p in plan.items() if ("sick", p, d) in sick}
    informed = [f for f in options if f[0] == "off" and f[2] in broken_days]
    rate = lambda pool: sum(f in fixes for f in pool) / len(pool) if pool else 0.0
    return dict(
        options=len(options), fixes=len(fixes), types=[f[0] for f in fixes],
        any_rule=rate(options),
        cap=rate([f for f in options if f[0] == "cap"]),
        lock=rate([f for f in options if f[0] == "lock"]),
        off_same_day=rate(informed),
    )


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 1500
    procs = int(sys.argv[2]) if len(sys.argv) > 2 else 12
    with ProcessPoolExecutor(procs) as ex:
        rows = [r for r in ex.map(one, range(n), chunksize=20) if r]
    ok = [r for r in rows if r["fixes"]]
    print(f"infeasible {len(rows)} of {n}; with at least one single-rule fix {100 * len(ok) / len(rows):.1f}%")
    print("negotiable rules per task, median", median(r["options"] for r in ok))
    print("working fixes per task:", dict(sorted(Counter(r["fixes"] for r in ok).items())))
    print("fix types:", Counter(t for r in ok for t in r["types"]))
    for key in ("any_rule", "cap", "lock", "off_same_day"):
        print(f"guess success, {key}: {100 * mean(r[key] for r in ok):.1f}%")
    tight = [r for r in ok if r["fixes"] <= 2]
    print(f"tasks with 1-2 working fixes: {100 * len(tight) / len(ok):.1f}%")
    if tight:
        for key in ("any_rule", "cap", "lock", "off_same_day"):
            print(f"  guess success there, {key}: {100 * mean(r[key] for r in tight):.1f}%")
