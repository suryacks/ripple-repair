"""The training, development, go/no-go and evaluation sets."""
import hashlib
import json
from collections import Counter

import pytest

import go
from ripple import build as B
from ripple.compare import compare
from ripple.envs import ENVS, EVAL_ENVS, TRAIN_ENVS
from ripple.evaluate import load
from ripple.grader import grade
from ripple.rollout import right_answer
from ripple.tasks import KINDS, tasks_from_seed
from ripple.world import search_repair
from test_core import ROOT

SETS = {n: load(ROOT / f"data/{n}.jsonl") for n in ("pilot", "dev", "train", "gonogo", "eval", "tune")}
BIG = {"train": (480, TRAIN_ENVS), "dev": (50, TRAIN_ENVS), "gonogo": (50, TRAIN_ENVS), "eval": (320, EVAL_ENVS)}


def content(t):
    """The puzzle without names, wording or ids."""
    return json.dumps([t.z.days, len(t.z.shifts), sorted(t.plan.items()), sorted(t.rules), t.sick, t.waived])


def test_twelve_training_and_sixteen_evaluation_environments():
    assert len(set(TRAIN_ENVS)) == 12 and len(set(EVAL_ENVS)) == 16
    train, held = ({ENVS[e].pack for e in es} for es in (TRAIN_ENVS, EVAL_ENVS))
    assert not train & held, "evaluation must use rule packs training never sees"
    new = {ENVS[e].domain for e in EVAL_ENVS} - {ENVS[e].domain for e in TRAIN_ENVS}
    assert new == {"booking", "supply"}
    assert Counter(ENVS[e].domain in new for e in EVAL_ENVS) == {True: 8, False: 8}


def test_no_task_appears_in_two_sets():
    for key in (lambda t: t.id, lambda t: t.world_id, content):
        owner = {}
        for name, tasks in SETS.items():
            for t in tasks:
                assert owner.setdefault(key(t), name) == name
    for tasks in SETS.values():
        assert len({t.id for t in tasks}) == len({content(t) for t in tasks}) == len(tasks)


@pytest.mark.parametrize("name", BIG)
def test_mix_caps_and_coverage(name):
    n, envs = BIG[name]
    r = B.report(SETS[name])
    assert r["counts"] == B.counts(n) and set(r["by_env"]) == set(envs)
    assert r["best_guess_rate"] <= B.GUESS_CAP and r["first_fit_overall"] <= 0.20
    assert r["first_fit_by_kind"]["ripple1"] == r["first_fit_by_kind"]["ripple2+"] == 0
    assert r["correction_changes_answer"] == 1
    sizes = [x["tasks"] for x in r["by_env"].values()]
    assert max(sizes) - min(sizes) <= (0 if name in ("train", "eval") else 2)
    assert all(x["counts"]["escalate"] == r["counts"]["escalate"] // len(envs) for x in r["by_env"].values())


@pytest.mark.parametrize("name", BIG)
def test_every_answer_is_proven_twice_and_gradeable(name):
    for t in SETS[name]:
        assert search_repair(t.active, t.plan, t.z) == t.min_changes
        assert grade(t, *right_answer(t)).reward == 1.0


@pytest.mark.parametrize("name", BIG)
def test_every_task_rebuilds_from_its_seed(name):
    """Each world regenerates from its recorded seed, inside this set's own seed range."""
    start, cache = B.SPLIT_START[name], {}
    for t in SETS[name]:
        seed = int(t.world_id.removeprefix(t.size))
        assert start <= seed < start + 1_000_000
        if t.world_id not in cache:
            cache[t.world_id] = {x.id: x for x in tasks_from_seed(seed, t.size)}
        again = cache[t.world_id][t.id]
        again.version = t.version
        assert again.to_json() == t.to_json()


@pytest.mark.parametrize("name", BIG)
def test_files_match_their_reports(name):
    path = ROOT / f"data/{name}.jsonl"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == json.loads(path.with_suffix(".report.json").read_text())["sha256"]


def test_comparison_reports_a_known_gain():
    rows = [[dict(env=t.size, task=t.id, kind=t.kind, version=t.version, strict=i < k, **{"try": i})
             for t in SETS["eval"] for i in range(4)] for k in (1, 2)]
    c = compare(*rows)
    assert c["overall"]["gain"] == pytest.approx(0.25) and c["overall"]["environments"] == 16
    assert c["overall"]["ci95"] == pytest.approx([0.25, 0.25])
    assert c["new_domains"]["environments"] == c["familiar_domains"]["environments"] == 8
    assert set(c["by_kind"]) == set(KINDS)
    with pytest.raises(SystemExit):
        compare(rows[0], rows[1][:-1])


def test_every_paid_command_carries_its_cap_and_the_right_tasks():
    """Reads the commands; runs none of them."""
    for name, cap in go.CAPS.items():
        paid = [c for c in go.stages(name, "runs/paid", False) if c[0] != "ripple.compare"]
        assert sum(float(c[c.index("--max-usd") + 1]) for c in paid) == cap
        for c in go.stages(name, "runs/x", True):
            assert "--live" not in c and "tinker" not in c
    used = {n: " ".join(sum(go.stages(n, "r", False), [])) for n in go.CAPS}
    assert "data/gonogo.jsonl" in used["baseline"] and "data/eval.jsonl" in used["final"]
    assert not any("eval.jsonl" in used[n] for n in ("baseline", "test10", "main"))
