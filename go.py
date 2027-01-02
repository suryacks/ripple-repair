"""The four paid stages, one command each, each with a hard spending cap.

  python go.py baseline          show the plan; spends nothing
  python go.py baseline --live   run it
  python go.py test10 --live     first 10 steps of the main run
  python go.py main --live       continue the same run to step 75
  python go.py final --live      base and best checkpoint on the evaluation set, then compare

Add --fake to rehearse a stage offline with a scripted model. Rerunning a stage resumes it and
keeps counting toward the same cap. Caps cover sampling and training tokens, not checkpoint storage.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
TOKENS = ["--max-tokens", "8192"]  # per turn; trial on data/tune.jsonl: 42% of tasks mixed vs 25% at 4096
CAPS = {"baseline": 5, "test10": 20, "main": 200, "final": 20}  # main and final raised Dec 28 with Surya's OK  # USD; main includes test10's spending
NOTE = {"baseline": "50 fresh go/no-go tasks x 8 tries on the untrained model",
        "test10": "training steps 1-10 of 75",
        "main": "training up to step 75, including test10's spending",
        "final": "320 evaluation tasks x 4 tries on the untrained and the trained model, half the cap each"}


def best(root, steps):
    """The checkpoint picked on the dev tasks, once training has reached `steps`."""
    p = ROOT / root / "main/state.json"
    st = json.loads(p.read_text()) if p.exists() else {}
    done = st.get("step", 0) >= steps or st.get("stopped")
    return st["best"]["sampler"] if st.get("best") and done else "MISSING"


def stages(name, root, fake):
    """Commands for a stage. Paths are relative to the project folder."""
    back = ["--backend", "fake" if fake else "tinker", *TOKENS]
    cap = CAPS[name]

    def pay(usd):
        return [] if fake else ["--live", "--max-usd", str(usd)]
    train = ["ripple.train", *back, "--steps", "75", "--out", f"{root}/main"]
    if name == "baseline":
        return [["ripple.evaluate", *back, "--tasks", "data/gonogo.jsonl", "--tries", "8",
                 "--out", f"{root}/baseline", *pay(cap)]]
    if name == "test10":
        return [[*train, "--stop-after", "10", *pay(cap)]]
    if name == "main":
        return [[*train, *pay(cap)]]
    ev = ["ripple.evaluate", *back, "--tasks", "data/eval.jsonl", "--tries", "4"]
    return [[*ev, "--out", f"{root}/final/base", *pay(cap / 2)],
            [*ev, "--checkpoint", best(root, 1 if fake else 75), "--out", f"{root}/final/trained", *pay(cap / 2)],
            ["ripple.compare", "--base", f"{root}/final/base", "--trained", f"{root}/final/trained",
             "--out", f"{root}/final/comparison.json"]]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=CAPS)
    ap.add_argument("--live", action="store_true", help="spend real money, up to the cap")
    ap.add_argument("--fake", action="store_true", help="rehearse offline")
    a = ap.parse_args()
    if a.live and a.fake:
        raise SystemExit("choose --live or --fake")
    cmds = stages(a.stage, "runs/rehearsal" if a.fake else "runs/paid", a.fake)
    print(f"{a.stage}: {NOTE[a.stage]}\nhard cap ${CAPS[a.stage]}" + (" (rehearsal, spends nothing)" if a.fake else ""))
    for c in cmds:
        print("  python -m", " ".join(c))
    if not a.live and not a.fake:
        raise SystemExit("Nothing was run. Add --live to spend, or --fake to rehearse.")
    if a.live and not os.environ.get("TINKER_API_KEY"):
        raise SystemExit("TINKER_API_KEY is not set. Nothing was run.")
    if any("MISSING" in x for c in cmds for x in c):
        raise SystemExit("The main run has not reached step 75 or stopped early. Nothing was run.")
    for c in cmds:
        sys.stdout.flush()
        if subprocess.run([sys.executable, "-m", *c], cwd=ROOT).returncode:
            raise SystemExit(f"FAILED: {c[0]}")


if __name__ == "__main__":
    main()
