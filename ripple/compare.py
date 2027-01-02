"""Compare the base and trained model on the same evaluation tasks.

  python -m ripple.compare --base runs/final/base --trained runs/final/trained

The gain is in percentage points. Its 95% interval resamples whole environments, because
tasks in one environment share rules and words.
"""
import argparse
import json
import random
from collections import defaultdict
from pathlib import Path
from statistics import mean

from .envs import ENVS, TRAIN_PACKS
from .tasks import KINDS


def read(folder):
    return [json.loads(x) for x in (Path(folder) / "attempts.jsonl").read_text(encoding="utf-8").splitlines()]


def gain(base, trained, draws=10000, seed=0):
    """Gain in strict success with a paired interval over environments."""
    by = defaultdict(lambda: ([], []))
    for i, rows in enumerate((base, trained)):
        for r in rows:
            by[r["env"]][i].append(r["strict"])
    cells = [(sum(b), len(b), sum(t), len(t)) for _, (b, t) in sorted(by.items())]
    if not cells or not all(c[1] and c[3] for c in cells):
        return None

    def diff(cs):
        b, nb, t, nt = map(sum, zip(*cs))
        return t / nt - b / nb
    rng = random.Random(seed)
    ds = sorted(diff(rng.choices(cells, k=len(cells))) for _ in range(draws))
    out = dict(base=mean(r["strict"] for r in base), trained=mean(r["strict"] for r in trained),
               gain=diff(cells), environments=len(cells), attempts=[len(base), len(trained)])
    if len(cells) > 1:
        out["ci95"] = [ds[int(0.025 * draws)], ds[int(0.975 * draws) - 1]]
    return out


def compare(base, trained):
    keys = [{(r["task"], r["try"]) for r in rows} for rows in (base, trained)]
    if keys[0] != keys[1]:
        raise SystemExit(f"the two runs cover different attempts ({len(keys[0])} and {len(keys[1])}); finish both first")

    def part(f):
        return gain([r for r in base if f(r)], [r for r in trained if f(r)])
    seen = set(TRAIN_PACKS)
    return dict(
        overall=part(lambda r: True),
        familiar_domains=part(lambda r: ENVS[r["env"]].domain in seen),
        new_domains=part(lambda r: ENVS[r["env"]].domain not in seen),
        by_kind={k: part(lambda r, k=k: r["kind"] == k) for k in KINDS},
        by_version={v: part(lambda r, v=v: r["version"] == v) for v in ("structured", "written")},
        by_env={e: part(lambda r, e=e: r["env"] == e) for e in sorted({r["env"] for r in base})},
    )


def line(name, g):
    if not g:
        return f"{name:34s} n/a"
    ci = f" [{g['ci95'][0] * 100:+.1f}, {g['ci95'][1] * 100:+.1f}]" if "ci95" in g else ""
    return f"{name:34s} {g['base']:6.1%} -> {g['trained']:6.1%}   {g['gain'] * 100:+.1f} points{ci}"


def show(c):
    for k in ("overall", "familiar_domains", "new_domains"):
        print(line(k.replace("_", " "), c[k]))
    for group in ("by_kind", "by_version", "by_env"):
        for k, g in c[group].items():
            print("  " + line(k, g))
    low = c["overall"]["ci95"][0]
    print("strict reading (interval starts above +5 points):", "met" if low > 0.05 else "not met")
    print("loose reading (gain above 5 points, interval above 0):",
          "met" if c["overall"]["gain"] > 0.05 and low > 0 else "not met")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--trained", required=True)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    c = compare(read(a.base), read(a.trained))
    show(c)
    if a.out:
        Path(a.out).write_text(json.dumps(c, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
