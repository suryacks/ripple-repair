"""GRPO training for Ripple Repair.

  python -m ripple.train --backend fake --steps 4 --out runs/dry      free dry run
  python -m ripple.train --backend tinker --steps 75 --out runs/main --live --max-usd 160

Each step plays groups of 8 attempts at the same task. A group whose attempts all score the
same teaches nothing and is dropped. The rest are trained on with advantage = reward minus
group mean. Rerunning with the same --out resumes from the last checkpoint.
"""
import argparse
import json
import random
import time
from collections import defaultdict
from pathlib import Path
from statistics import mean

from .evaluate import load, summarize
from .rollout import (MODEL, BudgetExceeded, Codec, CostMeter, FakeBackend, TinkerBackend,
                      need_permission_to_spend, run_many)
from .tasks import KINDS, Task

# Groups per 16, by stage: (start of stage as a share of the run, mix).
CURRICULUM = [(0.0, dict(zip(KINDS, (5, 7, 1, 3)))),
              (0.2, dict(zip(KINDS, (3, 7, 2, 4)))),
              (0.5, dict(zip(KINDS, (2, 6, 4, 4))))]


def stage_mix(step, steps):
    return [m for at, m in CURRICULUM if step / steps >= at][-1]


def schedule(tasks, steps, max_groups, seed):
    """Fixed list of tasks per step, so a resumed run continues on the same tasks.

    Walks each kind's tasks in shuffled order; every second pass flips the note style.
    """
    rng = random.Random(f"schedule-{seed}")
    pools = defaultdict(list)
    for t in tasks:
        pools[t.kind].append(t)
    for p in pools.values():
        rng.shuffle(p)
    at = dict.fromkeys(KINDS, 0)
    plan = []
    for step in range(steps):
        kinds = [k for k, n in stage_mix(step, steps).items() for _ in range(n)]
        rng.shuffle(kinds)
        row = []
        for i in range(max_groups):
            k = kinds[i % len(kinds)]
            turn, j = divmod(at[k], len(pools[k]))
            at[k] += 1
            t = pools[k][j]
            if turn % 2:
                t = Task.from_json(t.to_json())
                t.version = "written" if t.version == "structured" else "structured"
            row.append(t)
        plan.append(row)
    return plan


PREMATURE = "escalated although a repair exists"


def train_reward(grade, escalate_penalty=0.0):
    """Reward used for learning. Scoring is unchanged: --escalate-penalty only makes giving up on a
    repairable plan worse than a wrong repair attempt, so the two no longer tie at 0."""
    return -escalate_penalty if grade.reason == PREMATURE else grade.reward


def advantages(rewards):
    m = mean(rewards)
    return [r - m for r in rewards]


def make_datums(groups, escalate_penalty=0.0):
    """One training example per turn. Prompt tokens carry zero weight."""
    from tinker import types
    total = sum(len(t.sample.tokens) for g in groups for ro in g for t in ro.turns)
    out = []
    for g in groups:
        for ro, adv in zip(g, advantages([train_reward(ro.episode.grade, escalate_penalty) for ro in g])):
            for t in ro.turns:
                y, lp = t.sample.tokens, t.sample.logprobs
                assert len(y) == len(lp) and y, "sampled tokens and logprobs must line up"
                pad = [0.0] * (len(t.prompt) - 1)
                fields = dict(target_tokens=([0] * len(pad) + y, "int64"),
                              logprobs=(pad + lp, "float32"),
                              advantages=(pad + [adv / total] * len(y), "float32"))
                out.append(types.Datum(
                    model_input=types.ModelInput.from_ints(t.prompt + y[:-1]),
                    loss_fn_inputs={k: types.TensorData(data=v, dtype=d, shape=[len(v)])
                                    for k, (v, d) in fields.items()}))
    return out


class FakeTrainer:
    """Checks the data and pretends to learn."""

    def __init__(self, codec, meter, a, resume):
        self.codec, self.meter = codec, meter
        self.skill = json.loads(resume.split("fake://", 1)[1]) if resume else 0.3

    def sampler(self):
        return FakeBackend(self.codec, self.skill)

    def update(self, datums):
        for d in datums:
            assert all(len(v.data) == d.model_input.length for v in d.loss_fn_inputs.values())
        self.skill = min(0.9, round(self.skill + 0.02, 4))
        return {}

    def save(self, name):
        return dict(state=f"fake://{self.skill}", sampler=f"fake://{self.skill}")


class TinkerTrainer:
    def __init__(self, codec, meter, a, resume):
        import tinker
        self.codec, self.meter, self.a = codec, meter, a
        service = tinker.ServiceClient()
        self.client = (service.create_training_client_from_state_with_optimizer(resume) if resume
                       else service.create_lora_training_client(base_model=a.model, rank=a.rank, seed=a.seed))
        if hasattr(self.client, "result"):
            self.client = self.client.result()

    def sampler(self):
        c = self.client.save_weights_and_get_sampling_client()
        return TinkerBackend(c.result() if hasattr(c, "result") else c, self.codec, self.meter)

    def update(self, datums):
        from tinker import types
        n = sum(d.model_input.length for d in datums)
        self.meter.check(n * self.meter.prices["train"] / 1e6)
        fb = self.client.forward_backward(datums, loss_fn="cispo")
        op = self.client.optim_step(types.AdamParams(learning_rate=self.a.lr, beta1=0.9, beta2=0.95,
                                                     grad_clip_norm=1.0))
        fb.result()
        self.meter.add(train=n)
        return dict(op.result().metrics or {})

    def save(self, name):
        return dict(state=self.client.save_state(name, overwrite=True).result().path,
                    sampler=self.client.save_weights_for_sampler(name).result().path)


def play(tasks, sampler, codec, a, step):
    jobs = [(t, 1_000_000 * (step + 1) + i) for t in tasks for i in range(a.group)]
    ros = run_many(jobs, codec, sampler, a.max_tokens, a.workers)
    return [ros[i:i + a.group] for i in range(0, len(ros), a.group)]


def train_step(tasks, sampler, codec, a, step):
    """Play 16 groups, then replace dropped ones until 16 are kept or the limit is hit."""
    played, kept, at = [], [], 0
    while len(kept) < a.groups and at < len(tasks):
        batch = tasks[at: at + a.groups - len(kept)]
        at += len(batch)
        new = play(batch, sampler, codec, a, step)
        played += new
        pen = getattr(a, "escalate_penalty", 0.0)
        kept += [g for g in new if len({train_reward(ro.episode.grade, pen) for ro in g}) > 1]
    return played, kept


def should_stop(checkpoints, base, patience=2, floor=0.05, from_step=20):
    """Early stop on the held-out dev score. Returns a reason, or None to keep going.

    Stops when the last `patience` scored checkpoints all fail to beat the best one before them,
    or when a checkpoint from `from_step` on is not at least `floor` above the untrained score.
    """
    scored = [c for c in sorted(checkpoints, key=lambda c: c["step"]) if c["dev"] is not None]
    if not scored:
        return None
    last = scored[-1]
    if base is not None and last["step"] >= from_step and last["dev"] < base + floor:
        return f"dev {last['dev']:.1%} at step {last['step']} is not {floor:.0%} above the untrained {base:.1%}"
    if len(scored) > patience:
        before = max(c["dev"] for c in scored[:-patience])
        if all(c["dev"] <= before for c in scored[-patience:]):
            return f"no dev gain over {before:.1%} in the last {patience} checkpoints"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=("fake", "tinker"), default="fake")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--train", default="data/train.jsonl")
    ap.add_argument("--dev", default="data/dev.jsonl")
    ap.add_argument("--steps", type=int, default=75)
    ap.add_argument("--stop-after", type=int, help="end early at this step; the curriculum still spans --steps")
    ap.add_argument("--groups", type=int, default=16)
    ap.add_argument("--max-groups", type=int, default=24, help="groups played per step, including dropped ones")
    ap.add_argument("--group", type=int, default=8, help="attempts per group")
    ap.add_argument("--lr", type=float, default=4e-5)
    ap.add_argument("--rank", type=int, default=32)
    ap.add_argument("--max-tokens", type=int, default=4096, help="per turn")
    ap.add_argument("--think", action="store_true")
    ap.add_argument("--save-every", type=int, default=10)
    ap.add_argument("--dev-tries", type=int, default=2)
    ap.add_argument("--patience", type=int, default=2, help="checkpoints without a dev gain before stopping")
    ap.add_argument("--workers", type=int, default=64)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--escalate-penalty", type=float, default=0.0,
                    help="training reward for escalating when a repair exists is minus this (scores unchanged)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--max-usd", type=float)
    a = ap.parse_args()
    if a.backend == "tinker":
        need_permission_to_spend(a)

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    state_path = out / "state.json"
    st = json.loads(state_path.read_text()) if state_path.exists() else dict(step=0, resume=None, checkpoints=[])
    same = ("backend", "model", "train", "dev", "steps", "groups", "max_groups", "group", "lr", "rank",
            "max_tokens", "think", "seed", "escalate_penalty")
    now = {k: getattr(a, k) for k in same}
    if {"escalate_penalty": 0.0, **st.get("config", now)} != now:  # runs before Dec 28 had no penalty
        raise SystemExit(f"{out} holds a run with other settings; use a new --out")
    st["config"] = now
    st.pop("stopped", None)  # a rerun continues; it stops again only for a new reason
    spend_path = out / "spend.json"
    spent = json.loads(spend_path.read_text())["usd"] if spend_path.exists() else 0.0
    meter = CostMeter(a.model, a.max_usd, spent)

    def save_spend():
        spend_path.write_text(json.dumps(dict(usd=meter.usd, tokens_this_session=meter.tokens)))

    def log(name, row):
        with (out / name).open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")

    codec = Codec(a.model, a.think)
    trainer = (FakeTrainer if a.backend == "fake" else TinkerTrainer)(codec, meter, a, st["resume"])
    plan = schedule(load(a.train), a.steps, a.max_groups, a.seed)
    dev = load(a.dev)
    if a.backend == "fake":
        print("FAKE MODEL dry run - numbers mean nothing, nothing is spent")

    def dev_eval(step, sampler):
        ros = run_many([(t, i) for i in range(a.dev_tries) for t in dev], codec, sampler, a.max_tokens, a.workers)
        s = summarize([ro.record() for ro in ros])
        log("dev.jsonl", dict(step=step, **s))
        print(f"  dev after step {step}: strict {s['strict']['mean']:.1%} "
              + " ".join(f"{k} {v['mean']:.0%}" for k, v in s["by_kind"].items() if v), flush=True)
        return s["strict"]["mean"]

    def base_dev():
        p = out / "dev.jsonl"
        rows = [json.loads(l) for l in p.read_text().splitlines()] if p.exists() else []
        return next((r["strict"]["mean"] for r in rows if r["step"] == 0), None)

    def checkpoint(step, sampler):
        paths = trainer.save(f"step{step:03d}")
        # Record the weights before the dev check, so a budget stop cannot lose them.
        st["checkpoints"] = [c for c in st["checkpoints"] if c["step"] != step] + [dict(step=step, dev=None, **paths)]
        st.update(step=step, resume=paths["state"])
        state_path.write_text(json.dumps(st, indent=1))
        st["checkpoints"][-1]["dev"] = dev_eval(step, sampler)
        state_path.write_text(json.dumps(st, indent=1))
        save_spend()

    step = st["step"]
    last_cost = 0.0
    end = min(a.steps, a.stop_after or a.steps)
    try:
        sampler = trainer.sampler()
        if step == 0 and not (out / "dev.jsonl").exists():
            dev_eval(0, sampler)
        while step < end:
            meter.check(last_cost * 1.3)
            t0, before = time.time(), meter.usd
            played, kept = train_step(plan[step], sampler, codec, a, step)
            save_spend()
            metrics = trainer.update(make_datums(kept, a.escalate_penalty)) if kept else {}
            save_spend()
            step += 1
            rows = [ro.record(step=step, kept=any(g is k for k in kept)) for g in played for ro in g]
            for r in rows:
                log("rollouts.jsonl", r)
            s = summarize(rows)
            last_cost = meter.usd - before
            log("metrics.jsonl", dict(step=step, played=len(played), kept=len(kept), usd=meter.usd,
                                      step_usd=last_cost, seconds=time.time() - t0, optim=metrics, **s))
            print(f"step {step}/{a.steps} reward {s['reward']:.3f} strict {s['strict']['mean']:.1%} "
                  f"kept {len(kept)}/{len(played)} cut off {s['truncated']:.1%} "
                  f"early escalation {s['premature_escalation'] or 0:.1%} ${meter.usd:.2f}", flush=True)
            sampler = trainer.sampler()
            if step % a.save_every == 0 or step == end:
                checkpoint(step, sampler)
                why = should_stop(st["checkpoints"], base_dev(), a.patience)
                if why:
                    print("STOPPED early:", why, flush=True)
                    st["stopped"] = why
                    break
    except BudgetExceeded as e:
        print("STOPPED by the spending cap:", e)
        st["stopped"] = f"spending cap: {e}"
        if step > st["step"]:  # keep steps since the last checkpoint; saving weights costs no tokens
            paths = trainer.save(f"step{step:03d}")
            st["checkpoints"].append(dict(step=step, dev=None, **paths))
            st.update(step=step, resume=paths["state"])
    finally:
        save_spend()
    scored = [c for c in st["checkpoints"] if c["dev"] is not None]
    if scored:
        st["best"] = max(scored, key=lambda c: (c["dev"], -c["step"]))
        print(f"best checkpoint on dev tasks: step {st['best']['step']} ({st['best']['dev']:.1%}) {st['best']['sampler']}")
    state_path.write_text(json.dumps(st, indent=1))


if __name__ == "__main__":
    main()
