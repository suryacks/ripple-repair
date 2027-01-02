"""Score one submission. Reads only the submission; never trusts the agent for facts.

1.0  a repair with the proven minimum number of changes, or an exception that works
0.3  a valid repair with extra changes
0.0  everything else, including malformed answers
"""
import json
from dataclasses import dataclass

from .world import violations


@dataclass
class Grade:
    reward: float
    reason: str
    action: str = "none"     # repair, escalate or none
    changes: int | None = None

    @property
    def strict(self):
        return self.reward == 1.0


class BadAnswer(ValueError):
    pass


def _index(value, options, what):
    if not isinstance(value, str):
        raise BadAnswer(f"{what} must be text")
    v = value.strip().lower()
    for i, o in enumerate(options):
        if v == o.lower():
            return i
    short = [i for i, o in enumerate(options) if v == o[:3].lower()]
    if what == "day" and len(short) == 1:
        return short[0]
    raise BadAnswer(f"unknown {what}: {value[:40]!r}")


def parse_changes(task, changes):
    if isinstance(changes, str):
        try:
            changes = json.loads(changes)
        except (json.JSONDecodeError, RecursionError):
            raise BadAnswer("changes is not valid JSON") from None
    if not isinstance(changes, list) or not changes:
        raise BadAnswer("changes must be a non-empty list")
    z = task.z
    if len(changes) > len(z.slots):
        raise BadAnswer("more changes than shifts")
    new, seen, (when, slot_word, who) = dict(task.plan), set(), z.keys
    for c in changes:
        if not isinstance(c, dict) or set(c) != set(z.keys):
            raise BadAnswer(f"each change needs exactly {when}, {slot_word} and {who}")
        slot = (_index(c[when], z.periods, when), _index(c[slot_word], z.shifts, slot_word))
        if slot in seen:
            raise BadAnswer("the same shift is changed twice")
        seen.add(slot)
        new[slot] = _index(c[who], task.names, who)
    return new


def grade_repair(task, args):
    new = parse_changes(task, args.get("changes"))
    n = sum(new[k] != task.plan[k] for k in task.z.slots)
    bad = violations(task.active, new, task.z)
    if bad:
        return Grade(0.0, f"breaks {len(bad)} rule(s), first {bad[0]}", "repair", n)
    if task.min_changes is None or n < task.min_changes:
        raise AssertionError(f"{task.id}: checker accepts a repair the solver ruled out")
    if n == task.min_changes:
        return Grade(1.0, "minimum repair", "repair", n)
    return Grade(0.3, f"valid, {n - task.min_changes} extra change(s)", "repair", n)


def grade_escalation(task, args):
    word = args.get("rule")
    words = {w: k for k, w in task.z.d.words.items()}
    when, _, who = task.z.keys
    if not isinstance(word, str) or word.strip().lower() not in words:
        raise BadAnswer("rule must be " + " or ".join(words))
    kind = words[word.strip().lower()]
    person = _index(args.get(who), task.names, who)
    if kind == "cap":
        hit = [f for f in task.fixes if f[:2] == ("cap", person)]
    else:
        day = _index(args.get(when), task.z.periods, when)
        hit = [f for f in task.fixes if f[:3] == (kind, person, day)]
    if task.min_changes is not None:
        return Grade(0.0, "escalated although a repair exists", "escalate")
    if hit:
        return Grade(1.0, "working exception", "escalate")
    return Grade(0.0, "this exception does not help", "escalate")


def grade(task, tool, args):
    """tool is 'submit_repair' or 'submit_escalation'; anything else scores 0."""
    try:
        if not isinstance(args, dict):
            raise BadAnswer("arguments must be an object")
        if tool == "submit_repair":
            return grade_repair(task, args)
        if tool == "submit_escalation":
            return grade_escalation(task, args)
        raise BadAnswer("no submission")
    except BadAnswer as e:
        return Grade(0.0, f"malformed: {e}")
