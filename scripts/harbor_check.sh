#!/usr/bin/env bash
# Run exported tasks in Docker with Harbor's reference (must score 1) and do-nothing (must score 0) agents.
# Usage, inside WSL: scripts/harbor_check.sh FOLDER_OF_TASKS
set -euo pipefail
src=$(realpath "$1"); work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
mkdir "$work/tasks"
cp -r "$src"/*/* "$work/tasks"  # Harbor wants task folders side by side, not grouped by environment
export PYTHONWARNINGS=ignore
uvx harbor lint "$work"/tasks/* 2>&1 | tail -15 || true
for agent in oracle nop; do
  uvx harbor run -p "$work/tasks" -a $agent -o "$work/jobs-$agent" -n 4 2>&1 | tail -22
  python3 - "$work/jobs-$agent" $agent <<'P'
import json, pathlib, sys
want = {"oracle": 1.0, "nop": 0.0}[sys.argv[2]]
got = [json.loads(p.read_text())["reward"] for p in pathlib.Path(sys.argv[1]).rglob("reward.json")]
print(f"{sys.argv[2]}: {len(got)} graded, rewards {sorted(set(got))}, expected {want}")
sys.exit(0 if got and set(got) == {want} else 1)
P
done
