"""Build a balanced task set.

  python -m ripple.build --size small --out data/pilot.jsonl           one environment
  python -m ripple.build --split eval --envs eval --n 320 --pool 800   many environments
"""
import argparse
import hashlib
import json
import os
import random
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
from statistics import mean

from .shortcuts import GUESSES, first_fit_strict, guess_rates
from .tasks import KINDS, tasks_from_seed
from .envs import ENVS, EVAL_ENVS, TRAIN_ENVS

MIX = {"ripple0": 0.20, "ripple1": 0.35, "ripple2+": 0.20, "escalate": 0.25}
GUESS_CAP = 0.20
# Seeds never overlap between splits.
SPLIT_START = {"pilot": 1_000_000, "dev": 2_000_000, "eval": 3_000_000, "gonogo": 4_000_000, "tune": 6_000_000, "train": 10_000_000}


def counts(n):
    """Whole numbers closest to MIX that add up to n (largest remainder)."""
    raw = {k: n * v for k, v in MIX.items()}
    out = {k: int(v) for k, v in raw.items()}
    for k in sorted(raw, key=lambda k: (out[k] - raw[k], KINDS.index(k)))[: n - sum(out.values())]:
        out[k] += 1
    return out


def generate(seeds, size, procs=None):
    procs = procs or max(1, min(int(os.environ.get("RIPPLE_PROCS", 4)), (os.cpu_count() or 2) // 2))
    with ProcessPoolExecutor(procs) as ex:
        return [ts for ts in ex.map(partial(tasks_from_seed, size=size), seeds, chunksize=16) if ts]


def pick_escalations(pairs, n, room, rng, restarts=20):
    """Choose n twin pairs so no guessing script beats GUESS_CAP and twins fit the mix."""
    if len(pairs) < n:
        raise RuntimeError(f"only {len(pairs)} twin pairs for {n} places; widen the pool")
    rates, kinds = [guess_rates(p[0]) for p in pairs], [p[1].kind for p in pairs]
    excess = []
    for _ in range(restarts):
        ids, left = _swap_search(rates, kinds, n, room, rng)
        if left <= 0:
            return [pairs[i] for i in ids]
        excess.append(left)
    raise RuntimeError(f"no balanced set found in {len(pairs)} pairs (excess {min(excess):.2f}); widen the pool")


def _swap_search(rates, kinds, n, room, rng, steps=20000, envs=None, ids=None):
    """Swap pairs in and out while that lowers the excess over the caps.

    With envs, a pair is only swapped for one from the same environment.
    """
    ids = ids or rng.sample(range(len(rates)), n)
    rest = sorted(set(range(len(rates))) - set(ids))
    limit = GUESS_CAP * 0.95 * n
    total = {g: sum(rates[i][g] for i in ids) for g in GUESSES}
    twins = Counter(kinds[i] for i in ids)

    def excess(total, twins):
        return sum(max(0.0, v - limit) for v in total.values()) + sum(max(0, twins[k] - room[k]) for k in twins)

    now = excess(total, twins)
    for _ in range(steps):
        if now <= 0 or not rest:
            break
        a, b = rng.randrange(n), rng.randrange(len(rest))
        i, j = ids[a], rest[b]
        if envs and envs[i] != envs[j]:
            continue
        new = {g: total[g] - rates[i][g] + rates[j][g] for g in GUESSES}
        tw = twins.copy()
        tw[kinds[i]] -= 1
        tw[kinds[j]] += 1
        e = excess(new, tw)
        if e <= now:
            ids[a], rest[b], total, twins, now = j, i, new, tw, e
    return ids, now


def build(n, seed, split="pilot", pool=None, procs=None, size="large"):
    rng = random.Random(f"build-{size}-{split}-{seed}")
    want = counts(n)
    start = SPLIT_START[split] + seed * 100_000
    worlds = generate(range(start, start + (pool or max(1500, n * 12))), size, procs)
    worlds = [w for w in worlds if w[0].meta["stale_matters"]]
    pairs = [w for w in worlds if len(w) == 2]
    singles = defaultdict(list)
    for w in worlds:
        if len(w) == 1:
            singles[w[0].kind].append(w[0])
    chosen_pairs = pick_escalations(pairs, want["escalate"], want, rng)
    left = Counter(want)
    groups = [list(p) for p in chosen_pairs]
    for p in chosen_pairs:
        left.subtract(t.kind for t in p)
    for kind in KINDS[:3]:
        if len(singles[kind]) < left[kind]:
            raise RuntimeError(f"not enough {kind} tasks; widen the pool")
        groups += [[t] for t in rng.sample(singles[kind], left[kind])]
    return assign_versions(groups, rng)


def build_set(n, seed, split, envs, pool, procs=None):
    """A balanced set over many environments: same number of escalations in each, and every
    kind spread as evenly as whole numbers allow. Shortcut caps hold for the whole set."""
    rng = random.Random(f"build-set-{split}-{seed}")
    want = counts(n)
    each, extra = divmod(want["escalate"], len(envs))
    if extra:
        raise ValueError(f"{want['escalate']} escalations do not divide over {len(envs)} environments")
    start = SPLIT_START[split] + seed * 100_000
    pairs, singles = [], defaultdict(list)
    for e in envs:
        worlds = [w for w in generate(range(start, start + pool), e, procs) if w[0].meta["stale_matters"]]
        mine = [w for w in worlds if len(w) == 2]
        if len(mine) < each:
            raise RuntimeError(f"{e}: only {len(mine)} twin pairs for {each} places; widen the pool")
        pairs += mine
        for w in worlds:
            if len(w) == 1:
                singles[e, w[0].kind].append(w[0])
        print(f"  {e}: {len(mine)} pairs, " + ", ".join(f"{k} {len(singles[e, k])}" for k in KINDS[:3]), flush=True)
    rates, where = [guess_rates(p[0]) for p in pairs], [p[0].size for p in pairs]
    keys = [(p[0].size, p[1].kind) for p in pairs]
    room = {(e, k): -(-want[k] // len(envs)) for e in envs for k in KINDS}
    for _ in range(40):
        ids = [i for e in envs for i in rng.sample([j for j, w in enumerate(where) if w == e], each)]
        ids, over = _swap_search(rates, keys, len(ids), room, rng, 60000, where, ids)
        if over <= 0 and all(sum(pairs[i][1].kind == k for i in ids) <= want[k] for k in KINDS[:3]):
            break
    else:
        raise RuntimeError(f"no balanced set found (excess {over:.2f}); widen the pool")
    groups = [list(pairs[i]) for i in ids]
    have = Counter((t.size, t.kind) for g in groups for t in g)
    total = Counter(t.size for g in groups for t in g)
    for kind in KINDS[:3]:
        for q in singles.values():
            rng.shuffle(q)
        for _ in range(want[kind] - sum(have[e, kind] for e in envs)):
            open_ = [e for e in envs if singles[e, kind]]
            if not open_:
                raise RuntimeError(f"not enough {kind} tasks; widen the pool")
            e = min(open_, key=lambda e: (have[e, kind], total[e]))
            groups.append([singles[e, kind].pop()])
            have[e, kind] += 1
            total[e] += 1
    return assign_versions(groups, rng)


def assign_versions(groups, rng):
    """Split versions evenly within each kind. Twins always share a version."""
    tasks = []
    tally = defaultdict(Counter)
    rng.shuffle(groups)
    groups.sort(key=len, reverse=True)
    for g in groups:
        s, w = (sum(tally[t.kind][v] for t in g) for v in ("structured", "written"))
        version = "structured" if s < w or (s == w and rng.random() < 0.5) else "written"
        for t in g:
            t.version = version
            tally[t.kind][version] += 1
            tasks.append(t)
    rng.shuffle(tasks)
    return tasks


def report(tasks):
    """Measured properties of a task set, including every shortcut score."""
    by = defaultdict(list)
    for t in tasks:
        by[t.kind].append(t)
    esc, n = by["escalate"], len(tasks)
    guesses = {g: mean(guess_rates(t)[g] for t in esc) for g in GUESSES}
    best = max(guesses, key=guesses.get)
    ff = {k: mean(first_fit_strict(t) for t in by[k]) for k in KINDS}
    first_listed = [t for t in tasks if t.example]
    return dict(
        tasks=n, counts={k: len(by[k]) for k in KINDS}, share={k: len(by[k]) / n for k in KINDS},
        versions=dict(Counter(t.version for t in tasks)),
        version_by_kind={k: dict(Counter(t.version for t in by[k])) for k in KINDS},
        twin_kinds=dict(Counter(t.kind for t in tasks if t.min_changes is not None
                                and any(e.world_id == t.world_id for e in esc))),
        min_changes=dict(sorted(Counter(t.min_changes for t in tasks if t.min_changes).items())),
        correction_changes_answer=mean(t.meta["stale_matters"] for t in tasks),
        fixes_per_escalation=dict(Counter(len(t.fixes) for t in esc)),
        fix_types=dict(Counter(f[0] for t in esc for f in t.fixes)),
        first_fit_by_kind=ff, first_fit_overall=mean(first_fit_strict(t) for t in tasks),
        naive_fit_overall=mean(first_fit_strict(t, False) for t in tasks),
        guess_on_escalations=guesses, best_guess=best, best_guess_rate=guesses[best],
        first_fit_then_best_guess=mean(
            first_fit_strict(t) or (guess_rates(t)[best] if t.kind == "escalate" else 0) for t in tasks),
        by_env={e: env_report([t for t in tasks if t.size == e], best) for e in sorted({t.size for t in tasks})},
        uses_first_listed_person=mean(any(p == 0 for _, _, p in t.example) for t in first_listed),
    )


def env_report(tasks, best):
    esc = [t for t in tasks if t.kind == "escalate"]
    return dict(tasks=len(tasks), counts={k: sum(t.kind == k for t in tasks) for k in KINDS},
                first_fit=mean(first_fit_strict(t) for t in tasks),
                set_best_guess=mean(guess_rates(t)[best] for t in esc) if esc else None)


def print_report(r):
    print(f"{r['tasks']} tasks")
    for k in KINDS:
        print(f"  {k:9s} {r['counts'][k]:3d}  ({r['share'][k]:.0%}, target {MIX[k]:.0%})"
              f"  first-fit solves {r['first_fit_by_kind'][k]:.0%}  {r['version_by_kind'][k]}")
    print(f"first-fit overall {r['first_fit_overall']:.1%}  (cap: ripple0 share, {r['share']['ripple0']:.0%})")
    print(f"rule-blind first-fit overall {r['naive_fit_overall']:.1%}")
    print(f"guessing scripts on escalations (cap {GUESS_CAP:.0%}):")
    for g, v in sorted(r["guess_on_escalations"].items(), key=lambda x: -x[1]):
        print(f"  {v:6.1%}  {g}")
    print(f"first-fit, then best guess when stuck: {r['first_fit_then_best_guess']:.1%} overall")
    print(f"fixes per escalation {r['fixes_per_escalation']}, types {r['fix_types']}")


def save(tasks, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(t.to_json() + "\n" for t in tasks)
    path.write_text(body, encoding="utf-8", newline="\n")
    return hashlib.sha256(body.encode()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--split", choices=SPLIT_START, default="pilot")
    ap.add_argument("--pool", type=int, help="worlds to generate before choosing")
    ap.add_argument("--size", choices=ENVS, default="large")
    ap.add_argument("--envs", choices=("train", "eval"), help="build over all training or evaluation environments")
    ap.add_argument("--out", default="data/pilot.jsonl")
    a = ap.parse_args()
    if a.envs:
        tasks = build_set(a.n, a.seed, a.split, TRAIN_ENVS if a.envs == "train" else EVAL_ENVS, a.pool or 800)
    else:
        tasks = build(a.n, a.seed, a.split, a.pool, size=a.size)
    digest = save(tasks, a.out)
    r = report(tasks)
    r["sha256"] = digest
    r["built_with"] = [f"--{k}={v}" for k, v in vars(a).items() if k != "out" and v is not None and not (k == "size" and a.envs)]
    Path(a.out).with_suffix(".report.json").write_text(json.dumps(r, indent=1) + "\n", encoding="utf-8", newline="\n")
    print_report(r)
    print(f"wrote {a.out}  sha256 {digest[:16]}")


if __name__ == "__main__":
    main()
