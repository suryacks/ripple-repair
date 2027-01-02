"""Price planned Tinker runs from measured token counts.

  python -m ripple.cost --run runs/some-eval            tokens per attempt from a real run
  python -m ripple.cost --tokens-in 2600 --tokens-out 4000

Assumes no prompt caching, so the true bill should be lower.
"""
import argparse
import json
from pathlib import Path

from .rollout import MODEL, PRICES


def sampling(attempts, tin, tout, p):
    return attempts * (tin * p["prefill"] + tout * p["sample"]) / 1e6


def training(steps, tin, tout, p, played=20, kept=16, group=8, dev_attempts=100, save_every=10):
    """Play `played` groups a step, train on `kept`, check 100 dev attempts per checkpoint."""
    return (sampling(steps * played * group, tin, tout, p)
            + steps * kept * group * (tin + tout) * p["train"] / 1e6
            + sampling((steps // save_every + 1) * dev_attempts, tin, tout, p))


def table(tin, tout, model=MODEL):
    p = PRICES[model]
    return {"baseline, 50 tasks x 8": sampling(400, tin, tout, p),
            "10-step training pilot": training(10, tin, tout, p),
            "main run, 75 steps": training(75, tin, tout, p),
            "final evaluation, 1,280 attempts x 2 models": sampling(2560, tin, tout, p)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run")
    ap.add_argument("--tokens-in", type=float)
    ap.add_argument("--tokens-out", type=float)
    ap.add_argument("--model", default=MODEL, choices=PRICES)
    a = ap.parse_args()
    tin, tout = a.tokens_in, a.tokens_out
    if a.run:
        s = json.loads((Path(a.run) / "summary.json").read_text())
        tin, tout = s["tokens_in"], s["tokens_out"]
    print(f"{a.model}: {tin:.0f} prompt and {tout:.0f} generated tokens per attempt")
    for k, v in table(tin, tout, a.model).items():
        print(f"  ${v:7.2f}  {k}")
