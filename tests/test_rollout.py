"""Prompts, parsing, spending limits and training data, all offline with the fake model."""
import json
import subprocess
import sys
from types import SimpleNamespace

import pytest

from ripple.evaluate import summarize, verdict
from ripple.rollout import (BudgetExceeded, Codec, CostMeter, FakeBackend, Sample, TinkerBackend, right_answer,
                            rollout)
from ripple.train import advantages, make_datums, schedule, stage_mix, train_step

from test_core import ROOT, TASKS


@pytest.fixture(scope="module")
def codec():
    return Codec()


def test_perfect_fake_model_scores_one(codec):
    for t in TASKS:
        ro = next(r for r in (rollout(t, codec, FakeBackend(codec, 1.0), 2048, s) for s in range(9)) if r.episode.lookups)
        assert ro.episode.grade.reward == 1.0, (t.id, ro.episode.grade)


def test_tool_calls_survive_the_token_round_trip(codec):
    for t in TASKS:
        call = right_answer(t)
        thinking, text, calls = codec.parse(codec.encode_turn("Because.", [call]))
        assert (thinking, text.strip(), calls) == ("", "Because.", [call])


def test_broken_tool_calls_do_not_crash(codec):
    for text in ("<tool_call>", "<tool_call>\n<function=submit_repair>\n</tool_call>", "</think>", "",
                 "<tool_call>\n<function=submit_repair>\n<parameter=changes>\n[{]\n</parameter>\n</function>\n</tool_call>"):
        class Says:
            def sample(self, prompt, n, seed, ep):
                toks = codec.tok.encode(text + "<|im_end|>", add_special_tokens=False)
                return Sample(toks, [-1.0] * len(toks), False)
        assert rollout(TASKS[0], codec, Says(), 100).episode.grade.reward == 0


def test_cut_off_answer_scores_zero(codec):
    ro = rollout(TASKS[0], codec, FakeBackend(codec, 1.0), 5)
    assert ro.episode.grade.reward == 0 and "cut off" in ro.episode.grade.reason
    assert len(ro.turns) == 2 and ro.episode.last_call


def test_last_call_can_still_earn_the_reward(codec):
    t = TASKS[0]

    class Rambles:
        limits = []

        def sample(self, prompt, n, seed, ep):
            self.limits.append(n)
            toks = (codec.encode_turn("", [right_answer(t)]) if ep.last_call
                    else codec.tok.encode("Wait, let me check again. " * 500, add_special_tokens=False))
            return Sample(toks[:n], [-1.0] * len(toks[:n]), len(toks) > n)
    ro = rollout(t, codec, Rambles(), 2048)
    assert ro.episode.grade.reward == 1.0 and Rambles.limits == [2048, 600]
    assert make_datums([[ro, rollout(t, codec, FakeBackend(codec, 0.0), 2048, 3)]])


def test_budget_cap_blocks_the_next_call(codec):
    calls = []

    class Client:
        def sample(self, **kw):
            calls.append(kw)
            seq = SimpleNamespace(tokens=codec.encode_turn("hm", []), logprobs=[-1.0] * 2, stop_reason="stop")
            return SimpleNamespace(result=lambda: SimpleNamespace(sequences=[seq], prompt_cache_hit_tokens=0))
    b = TinkerBackend(Client(), codec, CostMeter(cap=0.002))
    with pytest.raises(BudgetExceeded):
        for s in range(100):
            rollout(TASKS[0], codec, b, 1000, s)
    assert calls and b.meter.usd <= 0.002
    used = len(calls)
    with pytest.raises(BudgetExceeded):
        rollout(TASKS[0], codec, b, 1000)
    assert len(calls) == used


def test_cost_meter_matches_the_price_list():
    m = CostMeter()
    m.add(prefill=1_000_000, cached=1_000_000, sample=1_000_000, train=1_000_000)
    assert m.usd == pytest.approx(0.10 + 0.02 + 0.50 + 0.737)


def test_paid_runs_refuse_without_permission(tmp_path):
    for mod in ("evaluate", "train"):
        for extra in ([], ["--live"], ["--live", "--max-usd", "1"]):
            env = {k: v for k, v in __import__("os").environ.items() if k != "TINKER_API_KEY"}
            p = subprocess.run([sys.executable, "-m", f"ripple.{mod}", "--backend", "tinker", "--out",
                                str(tmp_path / "x"), *extra], cwd=ROOT, env=env, capture_output=True, text=True)
            assert p.returncode != 0 and not (tmp_path / "x").exists()


def test_training_data_lines_up(codec):
    args = SimpleNamespace(group=4, groups=3, max_tokens=2048, workers=2)
    played, kept = train_step(TASKS[:12], FakeBackend(codec, 0.5), codec, args, 0)
    assert 0 < len(kept) <= 3 and len(played) >= len(kept)
    datums = make_datums(kept)
    assert len(datums) == sum(len(ro.turns) for g in kept for ro in g)
    i = 0
    for g in kept:
        for ro, adv in zip(g, advantages([ro.episode.grade.reward for ro in g])):
            for t in ro.turns:
                d, n = datums[i], len(t.sample.tokens)
                i += 1
                y, a = d.loss_fn_inputs["target_tokens"].data, d.loss_fn_inputs["advantages"].data
                assert len(y) == len(a) == d.model_input.length
                # Shifted by one: the target at each place is the next input token.
                assert list(y[-n:]) == t.sample.tokens and d.model_input.to_ints()[len(t.prompt):] == t.sample.tokens[:-1]
                assert not any(a[:-n]) and all((x > 0) == (adv > 0) for x in a[-n:])


def test_advantages_sum_to_zero():
    assert sum(advantages([1, 0, 0.3, 0])) == pytest.approx(0)


def test_schedule_repeats_and_covers_the_mix():
    a, b = (schedule(TASKS, 6, 24, 1) for _ in range(2))
    assert [[t.to_json() for t in r] for r in a] == [[t.to_json() for t in r] for r in b]
    assert all(sum(stage_mix(s, 75).values()) == 16 for s in range(75))


def test_verdict_follows_idea_md():
    def s(mean, r0, r1, mixed):
        return dict(strict=dict(mean=mean), mixed_tasks=mixed, attempts=400, tasks=50,
                    by_kind={"ripple0": dict(mean=r0), "ripple1": dict(mean=r1)})
    assert verdict(s(0.3, 0.5, 0.2, 0.6)) == "GO"
    assert "mixed" in verdict(s(0.3, 1, 0.2, 0.2))
    assert "several tries" in verdict({**s(0.3, 1, 0.2, 0), "attempts": 50})
    assert verdict(s(0.1, 0.5, 0.0, 0.2)).startswith("Ripple 0 works")
    assert verdict(s(0.01, 0.02, 0, 0.1)).startswith("Near zero")
    assert verdict(s(0.6, 1, 0.6, 0.6)).startswith("Above 50%")


def test_summary_counts_twins_as_one_cluster():
    rows = [dict(task=f"a-{i}", world="a", kind="ripple1", version="written", strict=bool(i % 2), reward=i % 2,
                 action="repair", lookups=[], reason="x", turns=1, last_call=False, tokens_out=1, tokens_in=1) for i in range(10)]
    assert summarize(rows)["strict"]["ci95"] is None


def test_training_and_pilot_tasks_never_overlap():
    def starts(name):
        f = ROOT / "data" / name
        return {json.dumps([d["names"], d["plan"], d["sick"]]) for d in map(json.loads, f.read_text().splitlines())}
    sets = [starts(f"{n}.jsonl") for n in ("pilot", "dev", "train")]
    assert not (sets[0] & sets[1] or sets[0] & sets[2] or sets[1] & sets[2])
