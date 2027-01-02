"""One attempt at one task. Shared by evaluation, training and the Harbor wrapper."""
from .grader import Grade, grade
from .tools import MAX_TURNS, SUBMITS, lookup, lookups, messages

NUDGE = "No tool call was found. Call a lookup tool, or submit your answer with a submit tool."
LAST_CALL = "You are out of thinking space. Submit your best answer now with one submit tool call and no explanation."
LAST_CALL_TOKENS = 600


class Episode:
    def __init__(self, task):
        self.task = task
        self.messages = messages(task)
        self.turns = 0
        self.lookups = []
        self.last_call = False
        self.grade = None

    @property
    def done(self):
        return self.grade is not None

    def step(self, text, calls):
        """calls: list of (tool name, arguments). The first submission ends the episode."""
        assert not self.done
        self.turns += 1
        self.messages.append({"role": "assistant", "content": text,
                              "tool_calls": [{"name": n, "arguments": a} for n, a in calls]})
        for name, args in calls:
            if name in SUBMITS:
                self.grade = grade(self.task, name, args)
                return
            if name in lookups(self.task.z):
                self.lookups.append(name)
                out = lookup(self.task, name)
            else:
                out = f"Unknown tool {name[:40]!r}."
            self.messages.append({"role": "tool", "name": name, "content": out})
        if not calls:
            self.messages.append({"role": "user", "content": NUDGE})
        if self.turns >= MAX_TURNS:
            self.grade = Grade(0.0, "ran out of turns")

    def cut_off(self, text, thinking=False):
        """The turn hit its token limit. One short turn to submit, then the attempt is over."""
        self.turns += 1
        self.messages.append({"role": "assistant", "content": "" if thinking else text, "tool_calls": [],
                              **({"thinking": text} if thinking else {})})
        if self.last_call or self.turns >= MAX_TURNS:
            self.abort("cut off at the token limit")
        else:
            self.last_call = True
            self.messages.append({"role": "user", "content": LAST_CALL})

    def abort(self, reason):
        self.grade = Grade(0.0, reason)

    def record(self):
        g = self.grade
        return dict(task=self.task.id, world=self.task.world_id, env=self.task.size, kind=self.task.kind,
                    version=self.task.version, reward=g.reward, strict=g.strict, reason=g.reason,
                    action=g.action, changes=g.changes, last_call=self.last_call, turns=self.turns, lookups=self.lookups,
                    messages=self.messages)


def run_episode(task, policy):
    """policy(messages) -> (text, calls)."""
    ep = Episode(task)
    while not ep.done:
        ep.step(*policy(ep))
    return ep
