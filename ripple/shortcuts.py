"""Scripts that avoid planning. Their scores are the bar a trained model must beat.

Each guess function returns every rule the script might name; picking one at random
gives the success rate, computed exactly instead of sampled.
"""
from .world import violations


def first_fit(task, use_rules=True):
    """Fill each broken shift with the first acceptable person. None if stuck."""
    new = dict(task.plan)
    for k in task.hurt:
        del new[k]
    for d, s in task.hurt:
        for q in range(task.z.staff):
            if any(new.get((d, t)) == q for t in range(len(task.z.shifts))):
                continue
            trial = {**new, (d, s): q}
            known = task.active if use_rules else task.sick
            if any(v != ("coverage",) for v in violations(known, trial, task.z)):
                continue
            new = trial
            break
        else:
            return None
    return new


def first_fit_strict(task, use_rules=True):
    new = first_fit(task, use_rules)
    if new is None or violations(task.active, new, task.z) or task.min_changes is None:
        return False
    return sum(new[k] != task.plan[k] for k in task.z.slots) == task.min_changes


def _hurt_days(task):
    return {d for d, _ in task.hurt}


def _rules(task, kind):
    return [r for r in task.active if r[0] == kind]


def _off_near(task):
    days = {e for d in _hurt_days(task) for e in (d - 1, d, d + 1)}
    return [r for r in _rules(task, "off") if r[2] in days]


def _lock_hurt(task):
    return [r for r in _rules(task, "lock") if r[2] in _hurt_days(task)]


def _lock_near(task):
    days = {e for d in _hurt_days(task) for e in (d - 1, d, d + 1)}
    return [r for r in _rules(task, "lock") if r[2] in days]


def _cap_full(task):
    load = {p: sum(q == p for q in task.plan.values()) for p in range(task.z.staff)}
    sick = task.sick[0][1]
    return [r for r in _rules(task, "cap") if load[r[1]] >= r[2] and r[1] != sick]


GUESSES = {
    "any rule": lambda t: [r for k in ("off", "cap", "lock") for r in _rules(t, k)],
    "any day off": lambda t: _rules(t, "off"),
    "day off on the affected day": lambda t: [r for r in _rules(t, "off") if r[2] in _hurt_days(t)],
    "day off on or next to the affected day": _off_near,
    "any shift cap": lambda t: _rules(t, "cap"),
    "cap of someone already at their cap": _cap_full,
    "any commitment": lambda t: _rules(t, "lock"),
    "commitment on the affected day": _lock_hurt,
    "commitment on or next to the affected day": _lock_near,
    "first day off listed on the affected day": lambda t: [r for r in _rules(t, "off") if r[2] in _hurt_days(t)][:1],
    "first cap listed": lambda t: _rules(t, "cap")[:1],
    "first commitment listed": lambda t: _rules(t, "lock")[:1],
}


def guess_rates(task):
    """Chance each guessing script names a working exception (0 on repairable tasks)."""
    out = {}
    for name, f in GUESSES.items():
        pool = f(task)
        out[name] = sum(r in task.fixes for r in pool) / len(pool) if pool else 0.0
    return out
