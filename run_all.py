"""Everything that is free, in one command:  .venv/Scripts/python.exe run_all.py

Rebuilds the pilot tasks from their seed, reports the shortcut scores, runs every test
(independent solver check, cheats, reproducibility, no task in two sets), then rehearses
the paid stages with a fake model. Spends nothing and calls no outside model.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent


def run(title, *args):
    print(f"\n=== {title}", flush=True)
    p = subprocess.run([sys.executable, *args], cwd=ROOT)
    if p.returncode:
        raise SystemExit(f"FAILED: {title}")


if __name__ == "__main__":
    how = json.loads((ROOT / "data/pilot.report.json").read_text())["built_with"]
    shutil.rmtree(ROOT / "runs/rehearsal", ignore_errors=True)
    run("Build 50 pilot tasks and score the shortcuts", "-m", "ripple.build", *how, "--out", "data/pilot.jsonl")
    run("Tests", "-m", "pytest", "-q", "-n", "4")
    for stage in ("baseline", "test10", "final"):
        run(f"Rehearse {stage} (fake model)", "go.py", stage, "--fake")
    print("\nAll free steps passed.")
