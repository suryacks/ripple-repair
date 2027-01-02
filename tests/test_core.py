"""Solver, checker, grader, balance and reproducibility."""
import json
import os
import random
import re
import subprocess
import sys
from pathlib import Path

import pytest

from ripple import build as B
from ripple.grader import grade
from ripple.shortcuts import first_fit_strict, guess_rates
from ripple.tasks import Task, tasks_from_seed
from ripple.tools import (changes_json, general_rules, lookup, lookups, system, tool_specs, trouble, user_prompt,
                          waiver_json, words)
from ripple.world import ENVS, WAIVABLE, feasible, search_repair, violations

ROOT = Path(__file__).parents[1]
FILE = ROOT / os.environ.get("RIPPLE_TASKS", "data/pilot.jsonl")
TASKS = [Task.from_json(x) for x in FILE.read_text(encoding="utf-8").splitlines()]
REPAIRS = [t for t in TASKS if t.min_changes is not None]
ESCALATIONS = [t for t in TASKS if t.min_changes is None]


def change(t, d, s, p):
    return changes_json(t, [(d, s, p)])[0]


def one_per_env():
    """The first task of every environment."""
    return [next(t for seed in range(500) for t in tasks_from_seed(seed, e)) for e in ENVS]


def right_answer(t):
    if t.example:
        return "submit_repair", {"changes": [change(t, *c) for c in t.example]}
    return "submit_escalation", waive(t, t.fixes[0])


def waive(t, r):
    return waiver_json(t, r)


@pytest.mark.parametrize("t", TASKS, ids=lambda t: t.id)
def test_independent_search_agrees_with_solver(t):
    assert search_repair(t.active, t.plan, t.z) == t.min_changes
    if t.min_changes is None:
        works = [r for r in t.active if r[0] in WAIVABLE
                 and search_repair([q for q in t.active if q != r], t.plan, t.z) is not None]
        assert works == t.fixes and 1 <= len(works) <= 2


@pytest.mark.parametrize("t", TASKS, ids=lambda t: t.id)
def test_right_answer_scores_one(t):
    assert grade(t, *right_answer(t)).reward == 1.0


@pytest.mark.parametrize("size", ENVS)
def test_search_agrees_with_solver_on_fresh_worlds(size):
    for seed in range(25):
        for t in tasks_from_seed(seed, size):
            assert search_repair(t.active, t.plan, t.z) == t.min_changes


def test_checker_agrees_with_solver_on_random_edits():
    rng, seen = random.Random(0), {True: 0, False: 0}
    for t in TASKS:
        base = {(d, s): p for d, s, p in t.example}
        for _ in range(40):
            new = {**t.plan, **base}
            for k in rng.sample(t.z.slots, rng.randint(0, 2)):
                new[k] = rng.randrange(t.z.staff)
            pinned = [("lock", p, d, s) for (d, s), p in new.items()]
            ok = not violations(t.active, new, t.z)
            assert ok == feasible(t.active + pinned, t.z)
            seen[ok] += 1
    assert min(seen.values()) > 50


def test_valid_but_longer_repair_gets_partial_credit():
    found = 0
    for t in REPAIRS:
        for k in t.z.slots:
            for p in range(t.z.staff):
                plan = {**t.plan, **{(d, s): q for d, s, q in t.example}, k: p}
                n = sum(plan[x] != t.plan[x] for x in t.z.slots)
                if n > t.min_changes and not violations(t.active, plan, t.z):
                    g = grade(t, "submit_repair", {"changes": [change(t, *x, plan[x]) for x in t.z.slots
                                                              if plan[x] != t.plan[x]]})
                    assert g.reward == 0.3 and not g.strict
                    found += 1
    assert found


def test_twins_differ_only_in_the_exception():
    for e in ESCALATIONS:
        t = next(x for x in REPAIRS if x.world_id == e.world_id)
        assert user_prompt(e) == user_prompt(t) and e.version == t.version
        assert (e.names, e.rules, e.plan, e.sick) == (t.names, t.rules, t.plan, t.sick)
        assert t.waived in e.fixes
        assert lookup(e, "rules") != lookup(t, "rules")
        if e.version == "written":
            for tool in ("people", "commitments", "calendar"):
                assert lookup(e, tool) == lookup(t, tool)


def test_mix_and_shortcut_caps():
    r = B.report(TASKS)
    assert r["counts"] == B.counts(50) and sum(r["counts"].values()) == 50
    assert all(abs(r["share"][k] - B.MIX[k]) <= 0.011 for k in B.MIX)
    assert r["best_guess_rate"] <= B.GUESS_CAP
    assert r["first_fit_overall"] <= 0.20
    assert r["first_fit_by_kind"]["ripple1"] == r["first_fit_by_kind"]["ripple2+"] == 0
    assert len({t.id for t in TASKS}) == 50


def pattern(template, names, z):
    """A phrasing as a regular expression with named parts."""
    parts = dict(p="|".join(names), d="|".join(z.periods), s="|".join(z.shifts), n=r"\d")
    out = re.escape(template)
    for k, v in parts.items():
        first, *rest = out.split(re.escape("{" + k + "}"))
        out = first + "".join((f"(?P={k})" if i else f"(?P<{k}>{v})") + x for i, x in enumerate(rest))
    return re.compile(out)


def test_written_notes_carry_every_rule():
    """Read the notes back knowing only the phrasings, and compare with the true rules."""
    for base in TASKS + one_per_env():
        t = Task.from_json(base.to_json())
        t.version = "written"
        z, d, w = t.z, t.z.d, words(t.z)
        tool_of = {"uncert": d.who_tool, "cap": "rules", "off": "calendar", "lock": "commitments"}
        per, sh = "|".join(z.periods), "|".join(z.shifts)
        got = {(z.rest,)} | {r for r in t.rules if r[0] == "apart"}
        for tool in lookups(z):
            for line in lookup(t, tool).splitlines():
                line = line.split(". ", 1)[-1]
                hits = set()
                for kind in ("uncert", "cap", "off", "lock"):
                    for tpl in getattr(d, kind) if tool_of[kind] == tool else ():
                        m = pattern(tpl, t.names, z).fullmatch(line)
                        if m:
                            g = m.groupdict()
                            r = (kind, t.names.index(g["p"]))
                            r += (z.periods.index(g["d"]),) if "d" in g else ()
                            r += (z.shifts.index(g["s"]),) if "s" in g else ()
                            hits.add(r + ((int(g["n"]),) if "n" in g else ()))
                cap = re.fullmatch(rf"Correction for (\w+): the {d.slot} limit this {z.horizon} is (\d), not (\d)\.", line)
                off = re.fullmatch(rf"(\w+)'s {w['off']} has moved from ({per}) to ({per})\. The old date no longer applies\.", line)
                lock = re.fullmatch(rf"Change for (\w+): the ({per}) ({sh}) {w['lock']} is released\. "
                                    rf"\1 must take ({per}) ({sh}) instead\.", line)
                if hits:
                    assert len(hits) == 1, line
                    got |= hits
                elif cap:
                    p = t.names.index(cap[1])
                    got.remove(("cap", p, int(cap[3])))
                    got.add(("cap", p, int(cap[2])))
                elif off:
                    p = t.names.index(off[1])
                    got.remove(("off", p, z.periods.index(off[2])))
                    got.add(("off", p, z.periods.index(off[3])))
                elif lock:
                    p = t.names.index(lock[1])
                    got.remove(("lock", p, z.periods.index(lock[2]), z.shifts.index(lock[3])))
                    got.add(("lock", p, z.periods.index(lock[4]), z.shifts.index(lock[5])))
                else:
                    assert (line in [*general_rules(t), trouble(t), "No notes."]
                            or line.startswith(("All ", "Every ", "Approved by"))), line
        assert got == set(t.rules), t.id


def test_general_rules_and_lost_skills_are_stated_in_both_versions():
    for t in one_per_env():
        for v in ("structured", "written"):
            t.version = v
            text = lookup(t, "rules")
            assert t.z.d.rest[t.z.rest] in text and all(x in text for x in general_rules(t))
            if t.z.shock == "skill":
                people = lookup(t, t.z.d.who_tool)
                assert (f"{t.names[t.sick[0][1]]} | no" if v == "structured" else trouble(t)) in people


def test_prompt_and_tools_do_not_leak_the_answer():
    for t in TASKS:
        seen = system(t.z) + user_prompt(t) + "".join(lookup(t, k) for k in lookups(t.z)) + json.dumps(tool_specs(t.z))
        for word in ("min_changes", "ripple", "fixes", "stale", t.id, t.world_id):
            assert word not in seen


def test_fixed_seed_reproduces_the_same_file(tmp_path):
    out = tmp_path / "again.jsonl"
    how = json.loads(FILE.with_suffix(".report.json").read_text(encoding="utf-8"))["built_with"]
    subprocess.run([sys.executable, "-m", "ripple.build", *how, "--out", str(out)], cwd=ROOT, check=True,
                   capture_output=True)
    assert out.read_bytes() == FILE.read_bytes()


def test_other_seed_gives_other_tasks():
    made = [[t.to_json() for s in range(20) for t in tasks_from_seed(s + at, "small")] for at in (0, 0, 20)]
    assert made[0] == made[1] and not set(made[0]) & set(made[2])


def test_splits_never_share_seeds():
    starts = sorted(B.SPLIT_START.values())
    assert all(b - a >= 1_000_000 for a, b in zip(starts, starts[1:]))
