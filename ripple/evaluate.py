"""Evaluate a model on a task file.

  python -m ripple.evaluate --backend fake
  python -m ripple.evaluate --backend ollama --tries 2
  python -m ripple.evaluate --backend tinker --tries 8 --live --max-usd 5
"""
import os
import argparse
import json
import random
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from .rollout import (MODEL, BudgetExceeded, Codec, CostMeter, FakeBackend, OllamaBackend, TinkerBackend,
                      need_permission_to_spend, run_many)
from .tasks import KINDS, Task

LABEL = {"fake": "FAKE MODEL - numbers mean nothing",
         "ollama": "LOCAL TRIAL - 4-bit model, not the Tinker baseline",
         "tinker": "Tinker"}


def load(path):
    return [Task.from_json(x) for x in Path(path).read_text(encoding="utf-8").splitlines()]


def interval(rows, value, draws=4000, seed=0):
    """95% interval from resampling whole environments, or whole worlds if there are too few.

    Twins, retries and tasks that share rules stay together.
    """
    unit = "env" if len({r.get("env") for r in rows}) >= 8 else "world"
    by = defaultdict(list)
    for r in rows:
        by[r[unit]].append(value(r))
    worlds, rng = [(sum(v), len(v)) for _, v in sorted(by.items())], random.Random(seed)
    if len(worlds) < 2:
        return None
    means = []
    for _ in range(draws):
        pick = rng.choices(worlds, k=len(worlds))
        means.append(sum(a for a, _ in pick) / sum(b for _, b in pick))
    means.sort()
    return [means[int(0.025 * draws)], means[int(0.975 * draws) - 1]]


def rate(rows, value=lambda r: float(r["strict"])):
    return dict(mean=mean(map(value, rows)), ci95=interval(rows, value), n=len(rows)) if rows else None


def summarize(rows):
    per_task = defaultdict(list)
    for r in rows:
        per_task[r["task"]].append(r["strict"])
    feasible = [r for r in rows if r["kind"] != "escalate"]
    return dict(
        attempts=len(rows), tasks=len(per_task), strict=rate(rows), reward=mean(r["reward"] for r in rows),
        by_kind={k: rate([r for r in rows if r["kind"] == k]) for k in KINDS},
        by_version={v: rate([r for r in rows if r["version"] == v]) for v in ("structured", "written")},
        by_env={e: rate([r for r in rows if r.get("env") == e]) for e in sorted({r.get("env", "small") for r in rows})},
        mixed_tasks=mean(0 < sum(v) < len(v) for v in per_task.values()),
        premature_escalation=mean(r["action"] == "escalate" for r in feasible) if feasible else None,
        read_all_four=mean(len(set(r["lookups"])) == 4 for r in rows),
        malformed=mean(r["reason"].startswith("malformed") for r in rows),
        no_submission=mean(r["reason"] in ("ran out of turns", "cut off at the token limit") for r in rows),
        needed_last_call=mean(r["last_call"] for r in rows),
        truncated=mean(r["reason"] == "cut off at the token limit" for r in rows),
        turns=mean(r["turns"] for r in rows), tokens_out=mean(r["tokens_out"] for r in rows),
        tokens_in=mean(r["tokens_in"] for r in rows),
        reasons=dict(Counter(r["reason"].split(",")[0].split(":")[0] for r in rows).most_common(8)),
    )


def verdict(s):
    """The go/no-go table in IDEA.md."""
    m, k = s["strict"]["mean"], s["by_kind"]
    r0, r1 = (k[x]["mean"] if k[x] else 0 for x in ("ripple0", "ripple1"))
    if m > 0.50:
        return "Above 50%: move weight to ripple 2+ and written rules"
    if m >= 0.15 and s["attempts"] < 2 * s["tasks"]:
        return "Average is in range; the mixed-task check needs several tries per task"
    if m >= 0.15:
        return ("GO" if s["mixed_tasks"] >= 0.5 else
                f"In range, but only {s['mixed_tasks']:.0%} of tasks are mixed (need 50%): adjust difficulty")
    if r0 >= 0.15 and r1 < 0.05:
        return "Ripple 0 works, ripple 1 near zero: start training at ripple 0-1 with smaller rosters"
    return "Near zero: smaller rosters, structured version only"


def show(s):
    def f(r):
        if not r:
            return "n/a"
        ci = f" [{r['ci95'][0]:.1%}, {r['ci95'][1]:.1%}]" if r["ci95"] else ""
        return f"{r['mean']:6.1%}{ci}  n={r['n']}"
    print(f"strict success     {f(s['strict'])}   mean reward {s['reward']:.3f}")
    for k in KINDS:
        print(f"  {k:16s} {f(s['by_kind'][k])}")
    for v, r in s["by_version"].items():
        print(f"  {v:16s} {f(r)}")
    for k in ("mixed_tasks", "premature_escalation", "read_all_four", "malformed", "no_submission", "needed_last_call", "truncated"):
        print(f"{k:22s} {s[k]:.1%}" if s[k] is not None else f"{k:22s} n/a")
    print(f"turns {s['turns']:.1f}, tokens out {s['tokens_out']:.0f}, tokens in {s['tokens_in']:.0f} per attempt")
    print("reasons", s["reasons"])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=LABEL, default="fake")
    ap.add_argument("--tasks", default="data/pilot.jsonl")
    ap.add_argument("--tries", type=int, default=2)
    ap.add_argument("--limit", type=int, help="only the first N tasks")
    ap.add_argument("--version", choices=("assigned", "structured", "written"), default="assigned")
    ap.add_argument("--think", action="store_true")
    ap.add_argument("--max-tokens", type=int, default=4096, help="per turn")
    ap.add_argument("--workers", type=int)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--checkpoint", help="tinker:// sampler weights of a trained model")
    ap.add_argument("--out", help="folder; rerunning with the same folder resumes")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--max-usd", type=float)
    a = ap.parse_args(argv)
    if a.backend == "tinker":
        need_permission_to_spend(a)
    tasks = load(a.tasks)[: a.limit]
    if a.version != "assigned":
        for t in tasks:
            t.version = a.version
    out = Path(a.out or f"runs/eval-{a.backend}-{time.strftime('%m%d-%H%M%S')}")
    out.mkdir(parents=True, exist_ok=True)
    config = dict(vars(a), label=LABEL[a.backend])
    log, conf = out / "attempts.jsonl", out / "config.json"
    same = ("backend", "tasks", "version", "think", "max_tokens", "model", "checkpoint")
    if conf.exists():
        old = json.loads(conf.read_text())
        if any(old.get(k) != config[k] for k in same):
            raise SystemExit(f"{out} holds a run with other settings; use a new --out")
    rows = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []
    spend = out / "spend.json"
    spent = json.loads(spend.read_text())["usd"] if spend.exists() else 0.0
    conf.write_text(json.dumps(config, indent=1))
    have = {(r["task"], r["try"]) for r in rows}
    jobs = [(t, i) for i in range(a.tries) for t in tasks if (t.id, i) not in have]

    codec, meter = Codec(a.model, a.think), None
    if a.backend == "fake":
        backend = FakeBackend(codec, float((a.checkpoint or "fake://0.3").split("//")[1]))
    elif a.backend == "ollama":
        backend = OllamaBackend(codec, ctx=int(os.environ.get("RIPPLE_CTX", 8192)))
    else:
        import tinker
        meter = CostMeter(a.model, a.max_usd, spent)
        service = tinker.ServiceClient()
        client = (service.create_sampling_client(model_path=a.checkpoint) if a.checkpoint
                  else service.create_sampling_client(base_model=a.model))
        backend = TinkerBackend(client, codec, meter)
    workers = a.workers or {"fake": 8, "ollama": 1, "tinker": 64}[a.backend]
    lock, t0 = threading.Lock(), time.time()

    def save(i, ro):
        with lock:
            row = ro.record(**{"try": jobs[i][1]})
            rows.append(row)
            with log.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
            if meter:  # saved per attempt, so a crash cannot reset the cap
                spend.write_text(json.dumps(dict(usd=meter.usd, tokens=meter.tokens)))
            if len(rows) % 25 == 0:
                print(f"{len(rows)} done, strict {mean(r['strict'] for r in rows):.1%}, {time.time() - t0:.0f}s", flush=True)

    print(LABEL[a.backend], f"| {len(tasks)} tasks x {a.tries} tries, {len(jobs)} to run", flush=True)
    stopped = None
    try:
        run_many(jobs, codec, backend, a.max_tokens, workers, save)
    except BudgetExceeded as e:
        stopped = str(e)
        print("STOPPED:", e)
    s = dict(label=LABEL[a.backend], stopped=stopped, **(summarize(rows) if rows else {}))
    if meter:
        s.update(usd=meter.usd, tokens=meter.tokens)
    (out / "summary.json").write_text(json.dumps(s, indent=1))
    if rows:
        show(s)
        if a.backend != "fake":
            print("go/no-go:", verdict(s), "" if a.backend == "tinker" else "(trial only)")
    print("wrote", out)


if __name__ == "__main__":
    main()
