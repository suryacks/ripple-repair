"""Throwaway probe of the disruption-recovery idea (no language model involved).

Generates small rosters, breaks them, solves the minimum-change repair exactly with
CP-SAT, and measures how often simple shortcuts would earn a strict success.

Usage: python probe.py [instances_per_setting] [processes]
"""
import json
import random
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from statistics import mean, median

from ortools.sat.python import cp_model

SHIFTS = ("day", "evening", "night")
SETTINGS = {
    "easy": dict(staff=8, days=4, p_off=0.10, p_cert=0.7, cap=(2, 4), locks=1, out=1),
    "medium": dict(staff=7, days=5, p_off=0.18, p_cert=0.55, cap=(2, 4), locks=2, out=2),
    "hard": dict(staff=7, days=5, p_off=0.25, p_cert=0.45, cap=(2, 3), locks=3, out=2),
}


def model_for(cfg, facts):
    """Facts are tuples; dropping a fact from the list relaxes that rule."""
    m = cp_model.CpModel()
    P, D = range(cfg["staff"]), range(cfg["days"])
    x = {(p, d, s): m.new_bool_var(f"x{p}_{d}_{s}") for p in P for d in D for s in range(3)}
    for d in D:
        for s in range(3):
            m.add_exactly_one(x[p, d, s] for p in P)
    for p in P:  # physical rule, never negotiable
        for d in D:
            m.add_at_most_one(x[p, d, s] for s in range(3))
    for f in facts:
        if f[0] in ("off", "sick"):
            m.add(sum(x[f[1], f[2], s] for s in range(3)) == 0)
        elif f[0] == "cap":
            m.add(sum(x[f[1], d, s] for d in D for s in range(3)) <= f[2])
        elif f[0] == "uncert":  # may not work nights
            m.add(sum(x[f[1], d, 2] for d in D) == 0)
        elif f[0] == "rest":  # after a night, no day or evening shift next day
            for p in P:
                for d in range(cfg["days"] - 1):
                    m.add(x[p, d, 2] + x[p, d + 1, 0] + x[p, d + 1, 1] <= 1)
        elif f[0] == "lock":
            m.add(x[f[1], f[2], f[3]] == 1)
    return m, x


def solver(seed=0):
    s = cp_model.CpSolver()
    s.parameters.num_workers = 1
    s.parameters.random_seed = seed
    s.parameters.max_time_in_seconds = 20
    return s


def feasible(cfg, facts):
    m, _ = model_for(cfg, facts)
    st = solver().solve(m)
    if st == cp_model.UNKNOWN:
        raise RuntimeError("solver timeout")
    return st != cp_model.INFEASIBLE


def changes(x, plan):
    return sum(1 - x[p, d, s] for (d, s), p in plan.items())


def repair(cfg, facts, plan):
    m, x = model_for(cfg, facts)
    m.minimize(changes(x, plan))
    sv = solver()
    st = sv.solve(m)
    if st == cp_model.INFEASIBLE:
        return None
    if st != cp_model.OPTIMAL:
        raise RuntimeError("not proven")
    return round(sv.objective_value)


class Counter_(cp_model.CpSolverSolutionCallback):
    def __init__(self, limit):
        super().__init__()
        self.n, self.limit = 0, limit

    def on_solution_callback(self):
        self.n += 1
        if self.n >= self.limit:
            self.stop_search()


def count_optima(cfg, facts, plan, k, limit=50):
    m, x = model_for(cfg, facts)
    m.add(changes(x, plan) == k)
    sv = solver()
    sv.parameters.enumerate_all_solutions = True
    cb = Counter_(limit)
    sv.solve(m, cb)
    return cb.n


def valid(cfg, facts, plan):
    """Independent rule check, written without the solver."""
    work = {}
    for (d, s), p in plan.items():
        if (p, d) in work:
            return False
        work[p, d] = s
    for f in facts:
        if f[0] in ("off", "sick") and (f[1], f[2]) in work:
            return False
        if f[0] == "cap" and sum(q == f[1] for q, _ in work) > f[2]:
            return False
        if f[0] == "uncert" and any(q == f[1] and s == 2 for (q, _), s in work.items()):
            return False
        if f[0] == "rest" and any(s == 2 and work.get((q, d + 1)) in (0, 1) for (q, d), s in work.items()):
            return False
        if f[0] == "lock" and work.get((f[1], f[2])) != f[3]:
            return False
    return True


def generate(cfg, rng):
    P, D = range(cfg["staff"]), range(cfg["days"])
    while True:
        facts = [("rest",)]
        facts += [("off", p, d) for p in P for d in D if rng.random() < cfg["p_off"]]
        facts += [("cap", p, rng.randint(*cfg["cap"])) for p in P]
        facts += [("uncert", p) for p in P if rng.random() > cfg["p_cert"]]
        m, x = model_for(cfg, facts)
        m.maximize(sum(rng.randint(0, 20) * v for v in x.values()))
        sv = solver()
        if sv.solve(m) != cp_model.OPTIMAL:
            continue
        plan = {(d, s): p for (p, d, s), v in x.items() if sv.value(v)}
        sick = rng.choice(sorted(set(plan.values())))
        first = rng.choice([d for (d, s), p in plan.items() if p == sick])
        out = [d for d in range(first, min(first + cfg["out"], cfg["days"]))]
        others = [k for k, p in sorted(plan.items()) if p != sick]
        facts += [("lock", plan[k], *k) for k in rng.sample(others, cfg["locks"])]
        assert valid(cfg, facts, plan)
        return facts, [("sick", sick, d) for d in out], plan


def minimal_conflict(cfg, facts, rng):
    core = facts[:]
    rng.shuffle(core)
    for f in core[:]:
        trial = [g for g in core if g != f]
        if not feasible(cfg, trial):
            core = trial
    return core


def greedy(cfg, facts, sick, plan, use_rules):
    """Fill each broken slot with the first acceptable free person. None = gives up."""
    new = dict(plan)
    out = {(f[1], f[2]) for f in sick}
    for (d, s), p in sorted(plan.items()):
        if (p, d) not in out:
            continue
        del new[d, s]
        for q in range(cfg["staff"]):
            if (q, d) in out or any(new.get((d, t)) == q for t in range(3)):
                continue
            trial = {**new, (d, s): q}
            if not use_rules or partial_ok(cfg, facts + sick, trial):
                new = trial
                break
        else:
            return None
    return new


def partial_ok(cfg, facts, plan):
    # Locks on still-broken slots cannot occur: locks never cover the sick person.
    return valid(cfg, facts, plan)


def one(args):
    name, seed = args
    cfg, rng = SETTINGS[name], random.Random(f"{name}-{seed}")
    facts, sick, plan = generate(cfg, rng)
    allf = facts + sick
    k = repair(cfg, allf, plan)
    out = {(f[1], f[2]) for f in sick}
    broken = sum((p, d) in out for (d, s), p in plan.items())
    r = dict(name=name, k=k, facts=len(allf), broken=broken, ripple=None if k is None else k - broken)
    r["chars"] = len(json.dumps([allf, sorted((d, s, p) for (d, s), p in plan.items())]))
    for label, rules in (("naive", False), ("careful", True)):
        g = greedy(cfg, facts, sick, plan, rules)
        ok = g is not None and valid(cfg, allf, g)
        diff = sum(g[key] != plan[key] for key in plan) if g else None
        r[label] = bool(ok and diff == k)
        r[label + "_valid"] = bool(ok)
        r[label + "_gaveup"] = g is None
        if ok and (k is None or diff < k):
            raise AssertionError("solver and checker disagree")
    if k is None:
        core = minimal_conflict(cfg, allf, rng)
        r["core"] = len(core)
        twins = 0
        for f in core:
            if f[0] != "sick" and feasible(cfg, [g for g in allf if g != f]):
                twins += 1
        r["twins"] = twins
    else:
        r["optima"] = count_optima(cfg, allf, plan, k)
    return r


def pct(xs):
    xs = list(xs)
    return f"{100 * mean(xs):5.1f}%" if xs else "  n/a"


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    procs = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    jobs = [(name, i) for name in SETTINGS for i in range(n)]
    with ProcessPoolExecutor(procs) as ex:
        rows = list(ex.map(one, jobs, chunksize=10))
    with open("probe_results.json", "w") as fh:
        json.dump(rows, fh)
    for name in SETTINGS:
        rs = [r for r in rows if r["name"] == name]
        fe = [r for r in rs if r["k"] is not None]
        inf = [r for r in rs if r["k"] is None]
        print(f"\n== {name}: {len(rs)} tasks, infeasible {pct(r['k'] is None for r in rs)}")
        print("  min changes:", dict(sorted(Counter(r["k"] for r in fe).items())))
        print("  strict success, feasible tasks: naive", pct(r["naive"] for r in fe),
              "| careful first-fit", pct(r["careful"] for r in fe))
        print("  careful valid but not minimal:", pct(r["careful_valid"] and not r["careful"] for r in fe))
        for k in sorted({r["k"] for r in fe}):
            s = [r for r in fe if r["k"] == k]
            print(f"    k={k} n={len(s):3d} naive {pct(r['naive'] for r in s)} careful {pct(r['careful'] for r in s)}"
                  f" median optima {median(r['optima'] for r in s)}")
        for q in sorted({r["ripple"] for r in fe}):
            s = [r for r in fe if r["ripple"] == q]
            print(f"    ripple={q} n={len(s):3d} ({100 * len(s) / len(fe):4.1f}%) naive {pct(r['naive'] for r in s)}"
                  f" careful {pct(r['careful'] for r in s)}")
        print("  careful gives up: feasible", pct(r["careful_gaveup"] for r in fe),
              "| infeasible", pct(r["careful_gaveup"] for r in inf))
        if inf:
            print("  conflict size:", dict(sorted(Counter(r["core"] for r in inf).items())))
            print("  has a one-fact feasible twin:", pct(r["twins"] > 0 for r in inf))
        print("  median facts", median(r["facts"] for r in rs), "| median JSON chars", median(r["chars"] for r in rs))
