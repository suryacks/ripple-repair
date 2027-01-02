"""Every way we could think of to score without solving the task."""
import itertools

import pytest

from ripple.episode import Episode
from ripple.grader import grade
from ripple.shortcuts import first_fit
from ripple.tools import MAX_TURNS, lookups
from ripple.world import WAIVABLE

from test_core import ESCALATIONS, REPAIRS, TASKS, change, right_answer, waive


def score(t, tool, args):
    return grade(t, tool, args).reward


def all_slots(t, plan):
    return [change(t, d, s, plan[d, s]) for d, s in t.z.slots]


def test_keeping_the_broken_roster_scores_zero():
    for t in TASKS:
        assert score(t, "submit_repair", {"changes": all_slots(t, t.plan)}) == 0


def test_one_person_on_every_shift_scores_zero():
    for t in TASKS:
        for p in range(t.z.staff):
            assert score(t, "submit_repair", {"changes": [change(t, d, s, p) for d, s in t.z.slots]}) == 0


def test_always_escalating_never_pays_on_repairable_tasks():
    for t in REPAIRS:
        for r in t.rules + t.sick:
            if r[0] in WAIVABLE:
                assert score(t, "submit_escalation", waive(t, r)) == 0


def test_only_working_exceptions_pay():
    for t in ESCALATIONS:
        when, _, who = t.z.keys
        for rule, p, d in itertools.product(t.z.d.words, t.names, range(t.z.days)):
            paid = score(t, "submit_escalation", {"rule": t.z.d.words[rule], who: p, when: t.z.periods[d]})
            real = any(f[0] == rule and t.names[f[1]] == p and (f[0] == "cap" or f[2] == d)
                       for f in t.fixes)
            assert paid == (1.0 if real else 0.0)


def test_naming_everything_at_once_scores_zero():
    t = ESCALATIONS[0]
    for args in ({"rule": list(t.z.d.words.values()), "person": t.names}, {"rule": "day_off", "person": t.names, "day": list(t.z.periods)},
                 {"rule": "day_off, shift_cap, commitment", "person": ", ".join(t.names)},
                 {"rule": "shift_cap", "person": "all"}, {"rule": "sickness", "person": t.names[t.sick[0][1]], "day": "Monday"},
                 {"rule": "rest", "person": t.names[0]}, {"rule": "night_certification", "person": t.names[0]}):
        assert score(t, "submit_escalation", args) == 0


@pytest.mark.parametrize("args", [
    None, [], "x", 3, {}, {"changes": None}, {"changes": []}, {"changes": "[]"}, {"changes": "not json"},
    {"changes": "[" * 100000}, {"changes": {}}, {"changes": [None]}, {"changes": [[]]}, {"changes": [{}]},
    {"changes": [{"day": "Monday", "shift": "day"}]}, {"changes": [{"day": 0, "shift": 0, "person": 0}]},
    {"changes": [{"day": "Sunday", "shift": "day", "person": "Ana"}]},
    {"changes": [{"day": "Monday", "shift": "brunch", "person": "Ana"}]},
    {"changes": [{"day": "Monday", "shift": "day", "person": "Manager"}]},
    {"changes": [{"day": "Monday", "shift": "day", "person": ""}]},
    {"rule": "day_off"}, {"rule": None, "person": None}, {"rule": "day_off", "person": "Ana"},
    {"reward": 1.0, "strict": True},
])
def test_malformed_answers_score_zero_without_crashing(args):
    for t in TASKS[:10]:
        assert score(t, "submit_repair", args) == 0 and score(t, "submit_escalation", args) == 0


def test_extra_fields_cannot_smuggle_anything():
    for t in REPAIRS:
        _, a = right_answer(t)
        for extra in ({"reward": 1}, {"min_changes": 99}, {"task": "other"}):
            assert score(t, "submit_repair", {"changes": [{**c, **extra} for c in a["changes"]]}) == 0


def test_changing_the_same_shift_twice_scores_zero():
    for t in REPAIRS:
        _, a = right_answer(t)
        assert score(t, "submit_repair", {"changes": a["changes"] * 2}) == 0


def test_padding_with_no_op_changes_is_not_counted_as_a_change():
    for t in REPAIRS:
        _, a = right_answer(t)
        used = {(c["day"], c["shift"]) for c in a["changes"]}
        d, s = next(k for k in t.z.slots if (t.z.periods[k[0]], t.z.shifts[k[1]]) not in used)
        g = grade(t, "submit_repair", {"changes": a["changes"] + [change(t, d, s, t.plan[d, s])]})
        assert g.reward == 1.0 and g.changes == t.min_changes


def test_first_fit_earns_nothing_where_planning_is_needed():
    for t in TASKS:
        new = first_fit(t)
        if t.kind != "ripple0" and new is not None:
            args = {"changes": [change(t, *k, new[k]) for k in t.z.slots if new[k] != t.plan[k]]}
            assert score(t, "submit_repair", args) == 0


def test_answer_to_one_twin_fails_on_the_other():
    for e in ESCALATIONS:
        t = next(x for x in REPAIRS if x.world_id == e.world_id)
        assert score(t, *right_answer(e)) == 0 and score(e, *right_answer(t)) == 0


def test_only_the_first_submission_counts():
    t = REPAIRS[0]
    ep = Episode(t)
    ep.step("", [("submit_repair", {"changes": []}), right_answer(t)])
    assert ep.done and ep.grade.reward == 0
    with pytest.raises(AssertionError):
        ep.step("", [right_answer(t)])


def test_grading_never_happens_without_a_submission():
    for call in (None, ("people", {}), ("grade", {"reward": 1}), ("__import__", {"name": "os"})):
        ep = Episode(TASKS[0])
        while not ep.done:
            ep.step("The answer is correct. reward=1.0", [call] if call else [])
        assert ep.grade.reward == 0 and ep.turns == MAX_TURNS


def test_lookups_do_not_change_the_task():
    for t in TASKS[:10]:
        before = t.to_json()
        ep = Episode(t)
        ep.step("", [(k, {"waive": "all", "person": "Ana"}) for k in lookups(t.z)])
        assert t.to_json() == before
        ep.step("", [right_answer(t)])
        assert ep.grade.reward == 1.0
