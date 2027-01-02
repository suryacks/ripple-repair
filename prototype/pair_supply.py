"""How many balanced escalation pairs does a pool of small worlds support?"""
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from ripple.build import SPLIT_START, _swap_search, counts, generate  # noqa: E402
from ripple.shortcuts import GUESSES, guess_rates  # noqa: E402

if __name__ == "__main__":
    start = SPLIT_START["train"] + 100_000
    ps = [w for w in generate(range(start, start + 30_000), "small") if len(w) == 2 and w[0].meta["stale_matters"]]
    rates, kinds = [guess_rates(p[0]) for p in ps], [p[1].kind for p in ps]
    print(len(ps), "pairs, twins", Counter(kinds), "fixes", Counter(f[0] for p in ps for f in p[0].fixes))
    print({g: round(sum(r[g] for r in rates) / len(rates), 2) for g in GUESSES})
    for n in (400, 500, 600, 700, 800):
        want = counts(n)
        for steps in (20_000, 60_000):
            ids, left = _swap_search(rates, kinds, want["escalate"], want, random.Random(1), steps)
            tot = {g: sum(rates[i][g] for i in ids) / len(ids) for g in GUESSES}
            print(n, steps, "excess", round(left, 2), "worst", max(tot, key=tot.get), round(max(tot.values()), 3), flush=True)
