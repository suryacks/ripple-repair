"""Plans, rules, the exact solver and a solver-free checker.

Names follow the staff roster: people work shifts on days. Other domains in envs.py reuse
the same structure with their own words. A rule is a tuple of indices.
  ("rest",)            no day/evening shift the day after a night   never waivable
  ("gap",)             nobody works two days in a row           never waivable
  ("rotate",)          no same shift type two days in a row     never waivable
  ("apart", p, q)      p and q never work on the same day       never waivable
  ("uncert", p)        p may not work nights                        never waivable
  ("sick", p, d)       p is sick on day d                           never waivable
  ("off", p, d)        p has day d off                              waivable
  ("cap", p, n)        p works at most n shifts this week           waivable
  ("lock", p, d, s)    p must work shift (d, s)                     waivable
A plan maps (day, shift) to a person. The last shift of a day is always the night shift.
"""
from .envs import ENVS  # noqa: F401  (re-exported)

try:
    from ortools.sat.python import cp_model
except ImportError:  # the Harbor grader only needs violations()
    cp_model = None

WAIVABLE = ("off", "cap", "lock")


def build_model(rules, z):
    m = cp_model.CpModel()
    P, D, S, night = range(z.staff), range(z.days), range(len(z.shifts)), z.night
    x = {(p, d, s): m.new_bool_var(f"x{p}_{d}_{s}") for p in P for d, s in z.slots}
    for d, s in z.slots:
        m.add_exactly_one(x[p, d, s] for p in P)
    for p in P:
        for d in D:
            m.add_at_most_one(x[p, d, s] for s in S)
    for r in rules:
        if r[0] in ("off", "sick"):
            m.add(sum(x[r[1], r[2], s] for s in S) == 0)
        elif r[0] == "cap":
            m.add(sum(x[r[1], d, s] for d, s in z.slots) <= r[2])
        elif r[0] == "uncert":
            m.add(sum(x[r[1], d, night] for d in D) == 0)
        elif r[0] == "rest":
            for p in P:
                for d in range(z.days - 1):
                    m.add(x[p, d, night] + sum(x[p, d + 1, s] for s in range(night)) <= 1)
        elif r[0] == "gap":
            for p in P:
                for d in range(z.days - 1):
                    m.add(sum(x[p, e, s] for e in (d, d + 1) for s in S) <= 1)
        elif r[0] == "rotate":
            for p in P:
                for d in range(z.days - 1):
                    for s in S:
                        m.add(x[p, d, s] + x[p, d + 1, s] <= 1)
        elif r[0] == "apart":
            for d in D:
                m.add(sum(x[p, d, s] for p in r[1:] for s in S) <= 1)
        elif r[0] == "lock":
            m.add(x[r[1], r[2], r[3]] == 1)
        else:
            raise ValueError(r)
    return m, x


def solve(m):
    """Single-threaded and seeded, so results repeat. Returns (status, solver)."""
    sv = cp_model.CpSolver()
    sv.parameters.num_workers = 1
    sv.parameters.random_seed = 0
    sv.parameters.max_deterministic_time = 20
    st = sv.solve(m)
    if st not in (cp_model.OPTIMAL, cp_model.INFEASIBLE):
        raise RuntimeError(f"solver did not finish: {sv.status_name(st)}")
    return st, sv


def feasible(rules, z):
    return solve(build_model(rules, z)[0])[0] == cp_model.OPTIMAL


def best_repair(rules, plan, z):
    """(fewest changes, one plan achieving it), or (None, None) if proven impossible."""
    m, x = build_model(rules, z)
    m.minimize(sum(1 - x[p, d, s] for (d, s), p in plan.items()))
    st, sv = solve(m)
    if st == cp_model.INFEASIBLE:
        return None, None
    return round(sv.objective_value), {(d, s): p for (p, d, s), v in x.items() if sv.value(v)}


def violations(rules, plan, z):
    """Every broken rule, found by plain counting. Shares no code with the solver."""
    bad = []
    if set(plan) != set(z.slots):
        bad.append(("coverage",))
    work = {}
    for (d, s), p in plan.items():
        if (p, d) in work:
            bad.append(("double", p, d))
        work[p, d] = s
    held = list(plan.items())
    for r in rules:
        if r[0] in ("off", "sick"):
            broken = any(p == r[1] and d == r[2] for (d, _), p in held)
        elif r[0] == "cap":
            broken = sum(p == r[1] for _, p in held) > r[2]
        elif r[0] == "uncert":
            broken = any(p == r[1] and s == z.night for (_, s), p in held)
        elif r[0] == "rest":
            broken = any(s == z.night and plan.get((d + 1, t)) == p
                         for (d, s), p in held for t in range(z.night))
        elif r[0] == "gap":
            broken = any((p, d + 1) in work for p, d in work)
        elif r[0] == "rotate":
            broken = any(work.get((p, d + 1)) == s for (d, s), p in held)
        elif r[0] == "apart":
            broken = any((r[1], d) in work and (r[2], d) in work for d in range(z.days))
        else:
            broken = plan.get((r[2], r[3])) != r[1]
        if broken:
            bad.append(r)
    return bad


def search_repair(rules, plan, z):
    """Fewest changes by depth-first search, without CP-SAT. None if impossible.

    Slow but independent: used to cross-check the solver.
    """
    staff, slots = z.staff, z.slots
    fixed = {(r[2], r[3]): r[1] for r in rules if r[0] == "lock"}
    if len({(d, p) for (d, _), p in fixed.items()}) < len(fixed):
        return None
    away = {(r[1], r[2]) for r in rules if r[0] in ("off", "sick")}
    uncert = {r[1] for r in rules if r[0] == "uncert"}
    caps = {p: min([r[2] for r in rules if r[0] == "cap" and r[1] == p], default=99)
            for p in range(staff)}
    rest, gap, rotate = (k in rules for k in (("rest",), ("gap",), ("rotate",)))
    foes = {(a, b) for r in rules if r[0] == "apart" for a, b in (r[1:], r[:0:-1])}
    best = [None]

    def go(i, cur, load, cost):
        if best[0] is not None and cost >= best[0]:
            return
        if i == len(slots):
            best[0] = cost
            return
        d, s = slots[i]
        options = [fixed[d, s]] if (d, s) in fixed else range(staff)
        for p in sorted(options, key=lambda q: q != plan[d, s]):
            if (p, d) in away or load[p] >= caps[p] or (s == z.night and p in uncert):
                continue
            if any(cur.get((d, t)) == p for t in range(s)):
                continue
            if rest and s < z.night and d and cur.get((d - 1, z.night)) == p:
                continue
            if rotate and d and cur.get((d - 1, s)) == p:
                continue
            if gap and d and any(cur.get((d - 1, t)) == p for t in range(z.night + 1)):
                continue
            if any((p, cur.get((d, t))) in foes for t in range(s)):
                continue
            cur[d, s] = p
            load[p] += 1
            go(i + 1, cur, load, cost + (p != plan[d, s]))
            load[p] -= 1
            del cur[d, s]

    go(0, {}, [0] * staff, 0)
    return best[0]


def hurt_slots(sick, plan, z):
    """Slots the disruption breaks: the disrupted person holds them and no longer can."""
    out = []
    for (d, s), p in sorted(plan.items()):
        if any(r[1] == p and (r[0] == "sick" and r[2] == d or r[0] == "uncert" and s == z.night) for r in sick):
            out.append((d, s))
    return out


def random_world(rng, z):
    """A valid plan plus a disruption. The plan satisfies every rule before the disruption."""
    P, D = range(z.staff), range(z.days)
    while True:
        rules = [(z.rest,)]
        rules += [("apart", *sorted(rng.sample(P, 2))) for _ in range(z.apart)]
        rules += [("uncert", p) for p in P if rng.random() > z.p_cert]
        rules += [("off", p, d) for p in P for d in D if rng.random() < z.p_off]
        rules += [("cap", p, rng.randint(*z.cap)) for p in P]
        m, x = build_model(rules, z)
        m.maximize(sum(rng.randint(0, 20) * v for v in x.values()))
        st, sv = solve(m)
        if st != cp_model.OPTIMAL:
            continue
        plan = {(d, s): p for (p, d, s), v in x.items() if sv.value(v)}
        if z.shock == "skill":
            sick = rng.choice(sorted({p for (_, s), p in plan.items() if s == z.night}))
            out = [("uncert", sick)]
        else:
            sick = rng.choice(sorted(set(plan.values())))
            first = rng.choice([d for (d, s), p in sorted(plan.items()) if p == sick])
            out = [("sick", sick, d) for d in range(first, min(first + z.out, z.days))]
        others = [k for k, p in sorted(plan.items()) if p != sick]
        rules += [("lock", plan[k], *k) for k in sorted(rng.sample(others, z.locks))]
        assert not violations(rules, plan, z)
        names = rng.sample(z.d.names, z.staff)
        return dict(names=names, rules=rules, sick=out, plan=plan)
