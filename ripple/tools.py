"""What the model sees: the prompt, four lookup tools and two ways to submit.

Both versions carry the same facts in the same four places. "structured" returns
tables; "written" returns dated notes, one of which replaces an earlier one.
The words come from the domain in envs.py.
"""
import random

SYSTEM = """{opening}

Every {slot} must be covered by exactly one {who}. No {who} takes two {slot}s {on} the same {period}. All rules found through the lookup tools must hold for the whole {plan}, except a rule that has an approved exception. If notes disagree, the later note wins. The {plan} has not started, so any {slot} {on} any {period} can be changed. It followed every rule until something went wrong, so the only broken {slot}s are the ones the affected {who} can no longer take. The {plan} stands alone: the last {period} is not followed by the first.

First call all four lookup tools ({tools}), because any of them can rule a {who} out. Then submit exactly once:
- submit_repair: a list of changes that makes the {plan} valid again using as few changes as possible. One change puts a different {who} on one {slot}. If no free {who} can cover a {slot}, look for a chain: move one there and have another {who} take over the {slot} it leaves.
- submit_escalation: only if no set of changes can work. Name the single {off}, {cap} or {lock} that, if the manager waived it, would make a repair possible. What went wrong, {skill} and the general rules at the top of the rules lookup can never be waived.

Keep your reasoning short. Do not restate the {plan} or recheck {slot}s that are not changing. For each broken {slot}, check each other {who} once: not used that {period}, available, under the limit, {skill} for a {last} {slot}, and the general rules for the {period} before and after. If nothing fits, look for a chain. Then submit.

You have at most {turns} turns, and you can call several tools in one turn. The submission is final."""

MAX_TURNS = 6
EMPTY = {"type": "object", "properties": {}}
SUBMITS = ("submit_repair", "submit_escalation")


def words(z):
    """Waivable rule kinds as plain words."""
    return {k: w.replace("_", " ") for k, w in z.d.words.items()}


def lookups(z):
    return (z.d.who_tool, "rules", "commitments", "calendar")


def system(z):
    d = z.d
    return SYSTEM.format(opening=d.opening, slot=d.slot, who=d.who, period=d.period, plan=d.plan, skill=d.skill,
                         on=z.on, last=z.shifts[z.night], tools=", ".join(lookups(z)), turns=MAX_TURNS, **words(z))


def changes_json(task, slots):
    when, slot, who = task.z.keys
    return [{when: task.z.periods[d], slot: task.z.shifts[s], who: task.names[p]} for d, s, p in slots]


def waiver_json(task, r):
    when, _, who = task.z.keys
    args = {"rule": task.z.d.words.get(r[0], r[0]), who: task.names[r[1]]}
    return args if r[0] == "cap" else {**args, when: task.z.periods[r[2]]}


def tool_specs(z):
    d, w, (when, slot, who) = z.d, z.d.words, z.keys
    periods, types = list(z.periods), list(z.shifts)
    return [
        {"name": d.who_tool, "description": f"List the {d.whos}, the {slot}s each has now, and which can take {types[-1]} {slot}s.", "parameters": EMPTY},
        {"name": "rules", "description": f"Show the general rules, the {slot} limit of each {who}, and approved exceptions.", "parameters": EMPTY},
        {"name": "commitments", "description": f"Show {slot}s that a particular {who} must take.", "parameters": EMPTY},
        {"name": "calendar", "description": f"Show when each {who} is unavailable.", "parameters": EMPTY},
        {"name": "submit_repair",
         "description": f"Final answer: the changes that repair the {d.plan}.",
         "parameters": {"type": "object", "required": ["changes"], "properties": {"changes": {
             "type": "array", "description": f"One entry per {slot} whose {who} changes.",
             "items": {"type": "object", "required": [when, slot, who], "properties": {
                 when: {"type": "string", "enum": periods},
                 slot: {"type": "string", "enum": types},
                 who: {"type": "string", "description": f"Who takes the {slot}."}}}}}}},
        {"name": "submit_escalation",
         "description": "Final answer when no repair exists: the one rule the manager should waive.",
         "parameters": {"type": "object", "required": ["rule", who], "properties": {
             "rule": {"type": "string", "enum": list(w.values())},
             who: {"type": "string"},
             when: {"type": "string", "enum": periods,
                    "description": f"Required for {w['off']} and {w['lock']}: the {when} it falls on. Leave out for {w['cap']}."}}}},
    ]


def _now(task, p):
    """The shifts a person has in the plan, as any scheduling tool would show."""
    z = task.z
    return ", ".join(f"{z.periods[d]} {z.shifts[s]}" for d, s in z.slots if task.plan[d, s] == p) or "none"


def _table(head, rows):
    return "\n".join(" | ".join(map(str, r)) for r in [head, *rows])


def plan_text(task):
    z = task.z
    rows = [[z.periods[d]] + [task.names[task.plan[d, s]] for s in range(len(z.shifts))] for d in range(z.days)]
    return _table([z.d.period, *(f"{s} {z.d.slot}" for s in z.shifts)], rows)


def trouble(task):
    """What went wrong, in one sentence."""
    z, p = task.z, task.names[task.sick[0][1]]
    if z.shock == "skill":
        return f"{p} no longer has {z.d.skill} and cannot take any {z.shifts[z.night]} {z.d.slot} this {z.horizon}."
    return z.d.out.format(p=p, d=" and ".join(z.periods[r[2]] for r in task.sick))


def user_prompt(task):
    d = task.z.d
    return f"This {task.z.horizon}'s {d.plan}:\n\n{plan_text(task)}\n\n{trouble(task)} Repair the {d.plan}."


def messages(task):
    return [{"role": "system", "content": system(task.z)}, {"role": "user", "content": user_prompt(task)}]


def rule_phrase(task, r):
    z, p, w = task.z, task.names[r[1]], words(task.z)[r[0]]
    if r[0] == "off":
        return f"{p}'s {w} {z.on} {z.periods[r[2]]}"
    if r[0] == "cap":
        return f"{p}'s {w}"
    return f"{p}'s {w} for the {z.periods[r[2]]} {z.shifts[r[3]]} {z.d.slot}"


def general_rules(task):
    d = task.z.d
    return [d.rest[task.z.rest]] + [f"{task.names[r[1]]} and {task.names[r[2]]} may never work {task.z.on} the same {d.period}."
                                    for r in task.rules if r[0] == "apart"]


# --- structured version ---

def _status(task, r):
    return "waived" if r == task.waived else "in force"


def structured(task, tool):
    n, rules, z = task.names, task.rules, task.z
    d, w = z.d, words(z)
    if tool == d.who_tool:
        lost = {r[1] for r in rules + task.sick if r[0] == "uncert"}
        return _table([d.who, f"can take {z.shifts[z.night]} {d.slot}s", f"{d.slot}s now"],
                      [[x, "no" if i in lost else "yes", _now(task, i)] for i, x in enumerate(n)])
    if tool == "rules":
        caps = [[n[r[1]], r[2], _status(task, r)] for r in rules if r[0] == "cap"]
        return ("\n".join(general_rules(task)) + "\n\n"
                + _table([d.who, f"max {d.slot}s this {z.horizon}", "status"], caps)
                + f"\n\nApproved exception: {rule_phrase(task, task.waived)} does not apply this {z.horizon}.")
    if tool == "commitments":
        return _table([d.who, f"{w['lock']}: must take", "status"],
                      [[n[r[1]], f"{z.periods[r[2]]} {z.shifts[r[3]]}", _status(task, r)] for r in rules if r[0] == "lock"])
    off = [[n[r[1]], z.periods[r[2]], d.off_label, _status(task, r)] for r in rules if r[0] == "off"]
    out = [[n[r[1]], z.periods[r[2]], d.out_label, "in force"] for r in task.sick if r[0] == "sick"]
    return _table([d.who, d.period, "reason", "status"], off + out)


# --- written version ---

def _place(z):
    return {"uncert": z.d.who_tool, "cap": "rules", "off": "calendar", "lock": "commitments"}


def _phrasings(task, r):
    z, p = task.z, task.names[r[1]]
    if r[0] == "off":
        return [t.format(p=p, d=z.periods[r[2]]) for t in z.d.off]
    if r[0] == "cap":
        return [t.format(p=p, n=r[2]) for t in z.d.cap]
    if r[0] == "lock":
        return [t.format(p=p, d=z.periods[r[2]], s=z.shifts[r[3]]) for t in z.d.lock]
    return [t.format(p=p) for t in z.d.uncert]


def _correction(task):
    new, old, z = task.stale["new"], task.stale["old"], task.z
    p, w, when = task.names[new[1]], words(z)[new[0]], z.periods
    if new[0] == "cap":
        return f"Correction for {p}: the {z.d.slot} limit this {z.horizon} is {new[2]}, not {old[2]}."
    if new[0] == "off":
        return f"{p}'s {w} has moved from {when[old[2]]} to {when[new[2]]}. The old date no longer applies."
    return (f"Change for {p}: the {when[old[2]]} {z.shifts[old[3]]} {w} is released. "
            f"{p} must take {when[new[2]]} {z.shifts[new[3]]} instead.")


def written(task, tool):
    # Seeded by the world, not the task: a twin differs only in the exception note.
    z = task.z
    d, place = z.d, _place(z)
    rng = random.Random(f"notes-{task.world_id}-{tool}")
    new, old = task.stale["new"], task.stale["old"]
    notes = [rng.choice(_phrasings(task, old if r == new else r)) for r in task.rules if place.get(r[0]) == tool]
    rng.shuffle(notes)
    if tool == place[new[0]]:
        at = next(i for i, x in enumerate(notes) if x in _phrasings(task, old))
        notes.insert(rng.randint(at + 1, len(notes)), _correction(task))
    head = []
    if tool == d.who_tool:
        head = [f"All {d.whos} and their {d.slot}s now: " + "; ".join(f"{x}: {_now(task, i)}" for i, x in enumerate(task.names)) + ".",
                f"Every {d.who} can take {z.shifts[z.night]} {d.slot}s unless a note says otherwise."]
    if tool == "rules":
        head = general_rules(task)
        notes.append(f"Approved by the manager: {rule_phrase(task, task.waived)} does not apply this {z.horizon}.")
    if tool == (d.who_tool if z.shock == "skill" else "calendar"):
        notes.append(trouble(task))
    return "\n".join(f"{i}. {x}" for i, x in enumerate(head + notes, 1)) or "No notes."


def lookup(task, tool):
    return (structured if task.version == "structured" else written)(task, tool)
