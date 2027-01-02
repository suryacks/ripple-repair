"""Grade /app/answer.json. A missing or unreadable answer scores 0."""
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
