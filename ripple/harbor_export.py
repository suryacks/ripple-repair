"""Write tasks as Harbor task folders: python -m ripple.harbor_export [--tasks F] [--out DIR] [--limit N]

The agent's container holds the prompt, the rendered lookups and a small `roster` command.
The task record and the grader live in tests/, which Harbor runs in a separate container.
Scoring calls the same ripple.grader as training and evaluation.
"""
import argparse
import json
import shutil
from collections import Counter
from pathlib import Path

from .evaluate import load
from .rollout import right_answer
from .tools import lookup, lookups, system, user_prompt

CLI = '''#!/usr/bin/env python3
"""repair: look up facts, then submit one answer. Submitting gives no feedback."""
import json, pathlib, sys
HERE, ANSWER = pathlib.Path("/opt/facts"), pathlib.Path("/app/answer.json")
LOOKUPS, WHEN, SLOT, WHO, RULES = @@CONFIG@@
USAGE = f"""usage:
  repair {' | '.join(LOOKUPS)}
  repair submit_repair '[{{"{WHEN}": "...", "{SLOT}": "...", "{WHO}": "..."}}]'
  repair submit_escalation RULE {WHO.upper()} [{WHEN.upper()}]     RULE is {' or '.join(RULES)}"""
a = sys.argv[1:]
if len(a) == 1 and a[0] in LOOKUPS:
    print((HERE / (a[0] + ".txt")).read_text())
elif len(a) == 2 and a[0] == "submit_repair" or len(a) in (3, 4) and a[0] == "submit_escalation":
    if ANSWER.exists():
        sys.exit("An answer was already submitted.")
    args = {"changes": a[1]} if a[0] == "submit_repair" else dict(zip(("rule", WHO, WHEN), a[1:]))
    ANSWER.write_text(json.dumps({"tool": a[0], "args": args}))
    print("Submitted.")
else:
    sys.exit(USAGE)
'''
DOCKERFILE = """FROM python:3.12-slim
WORKDIR /app
COPY repair /usr/local/bin/repair
COPY lookups/ /opt/facts/
RUN chmod 755 /usr/local/bin/repair
"""
TEST = """#!/bin/bash
set -u
mkdir -p /logs/verifier
cd /tests && python3 grade_answer.py
"""
GRADE = '''"""Grade /app/answer.json. A missing or unreadable answer scores 0."""
import json, pathlib
from ripple.grader import grade
from ripple.tasks import Task
task = Task.from_json(pathlib.Path("/tests/task.json").read_text())
try:
    raw = pathlib.Path("/app/answer.json").read_text()[:100000]
    answer = json.loads(raw)
    tool, args = answer["tool"], answer["args"]
except (OSError, ValueError, KeyError, TypeError, RecursionError):
    tool, args = None, None
g = grade(task, tool, args)
print(g)
out = pathlib.Path("/logs/verifier")
(out / "reward.json").write_text(json.dumps({"reward": g.reward, "strict": float(g.strict)}))
'''
HOWTO = """

## How to work

Use the `repair` command in the shell:

- @@LOOKUPS@@
- `repair submit_repair '@@EXAMPLE@@'`
- `repair submit_escalation RULE @@WHO@@ [@@WHEN@@]`, where RULE is @@RULES@@

Only the first submission counts.
"""


def toml(task):
    return f'''schema_version = "1.4"
artifacts = ["/app/answer.json"]

[task]
name = "ripple-repair/{task.id}"
description = "Repair a {task.z.d.plan} after something goes wrong, or name the one rule to waive"
keywords = ["planning", "scheduling", "{task.size}", "{task.version}"]

[agent]
timeout_sec = 900.0

[environment]
network_mode = "no-network"
cpus = 1
memory_mb = 512

[verifier]
timeout_sec = 60.0
environment_mode = "separate"
'''


def solve_sh(task):
    tool, args = right_answer(task)
    words = [json.dumps(args["changes"])] if "changes" in args else [args[k] for k in ("rule", task.z.d.who, task.z.d.period) if k in args]
    return "#!/bin/bash\nset -e\nrepair " + tool + "".join(f" '{w}'" for w in words) + "\n"


def export(task, root):
    """One folder per environment, one Harbor task per folder inside it."""
    d = Path(root) / task.size / task.id
    if d.exists():
        shutil.rmtree(d)
    for sub in ("environment/lookups", "solution", "tests/ripple"):
        (d / sub).mkdir(parents=True)

    def put(name, text):
        (d / name).write_text(text, encoding="utf-8", newline="\n")
    z = task.z
    when, slot, who = z.keys
    rules, names = tuple(z.d.words.values()), lookups(z)
    howto = HOWTO
    for k, v in dict(LOOKUPS=", ".join(f"`repair {x}`" for x in names), WHO=who.upper(), WHEN=when.upper(),
                     EXAMPLE=json.dumps([{when: z.periods[0], slot: z.shifts[-1], who: "NAME"}]),
                     RULES=" or ".join(f"`{x}`" for x in rules)).items():
        howto = howto.replace(f"@@{k}@@", v)
    intro = system(z).split("\n\nYou have at most")[0]
    put("instruction.md", f"{intro}\n\n{user_prompt(task)}{howto}")
    put("task.toml", toml(task))
    put("environment/Dockerfile", DOCKERFILE)
    put("environment/repair", CLI.replace("@@CONFIG@@", repr((names, when, slot, who, rules))))
    for k in names:
        put(f"environment/lookups/{k}.txt", lookup(task, k))
    put("solution/solve.sh", solve_sh(task))
    put("tests/test.sh", TEST)
    put("tests/grade_answer.py", GRADE)
    put("tests/task.json", task.to_json())
    for f in ("__init__.py", "envs.py", "world.py", "tasks.py", "grader.py"):
        shutil.copy(Path(__file__).parent / f, d / "tests/ripple" / f)
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", default="data/pilot.jsonl")
    ap.add_argument("--out", default="harbor/pilot")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--per-env", type=int, help="only the first N tasks of each environment")
    a = ap.parse_args()
    seen = Counter()
    for t in load(a.tasks)[: a.limit]:
        seen[t.size] += 1
        if not a.per_env or seen[t.size] <= a.per_env:
            export(t, a.out)
    print("wrote", a.out)


if __name__ == "__main__":
    main()
