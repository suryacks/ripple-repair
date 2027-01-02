"""Turn seeds into tasks with a proven answer.

Every world has exactly one waived rule ("the manager already approved this exception").
An escalation task and its twin share the world and differ only in which rule is waived,
so wording cannot tell them apart.
"""
import hashlib
import json
import random
from dataclasses import asdict, dataclass, field

from .world import ENVS, WAIVABLE, best_repair, feasible, hurt_slots, random_world, violations

KINDS = ("ripple0", "ripple1", "ripple2+", "escalate")


@dataclass
class Task:
    id: str
    world_id: str
    kind: str
    version: str            # "structured" or "written"
    size: str               # the environment, a key of envs.ENVS
    names: list
    rules: list             # every rule, including the waived one
    waived: tuple
    sick: list              # the disruption, as rules
    plan: dict
    stale: dict             # outdated rule that a later note replaces (written version)
    broken: int             # slots the disruption breaks
    min_changes: int | None  # proven optimum, None if no repair exists
    example: list           # one optimal repair as [day, shift, person]
    fixes: list             # single waivable rules whose waiver makes a repair possible
    meta: dict = field(default_factory=dict)

    @property
    def z(self):
        return ENVS[self.size]

    @property
    def hurt(self):
        return hurt_slots(self.sick, self.plan, self.z)

    @property
    def active(self):
        return [r for r in self.rules if r != self.waived] + self.sick

    def to_json(self):
        d = asdict(self)
        d["plan"] = [[day, s, p] for (day, s), p in sorted(self.plan.items())]
        return json.dumps(d, sort_keys=True)

    @staticmethod
    def from_json(line):
        d = json.loads(line)
        d["plan"] = {(a, b): p for a, b, p in d["plan"]}
        for k in ("rules", "sick", "fixes"):
            d[k] = [tuple(r) for r in d[k]]
        d["waived"] = tuple(d["waived"])
        d["stale"] = {k: tuple(v) for k, v in d["stale"].items()}
        return Task(**d)


def working_fixes(rules, sick, waived, z):
    active = [r for r in rules if r != waived] + sick
    return [r for r in active if r[0] in WAIVABLE and feasible([q for q in active if q != r], z)]


def outcome(rules, sick, waived, plan, z):
    """What the right answer looks like: ("repair", k) or ("escalate", fixes)."""
    k, _ = best_repair([r for r in rules if r != waived] + sick, plan, z)
    return ("repair", k) if k is not None else ("escalate", tuple(working_fixes(rules, sick, waived, z)))


def stale_candidates(world, protected, rng):
    """Pairs (current rule, plausible outdated version of it)."""
    rules, plan, z = world["rules"], world["plan"], world["z"]
    out = []
    for r in rules:
        if r in protected:
            continue
        if r[0] == "cap":
            out += [(r, ("cap", r[1], n)) for n in range(z.cap[0], z.cap[1] + 1) if n != r[2]]
        elif r[0] == "off":
            for d in range(z.days):
                if not any(q[0] == "off" and q[1:] == (r[1], d) for q in rules):
                    out.append((r, ("off", r[1], d)))
        elif r[0] == "lock":
            for d, s in z.slots:
                if plan[d, s] == r[1] and not any(q[0] == "lock" and q[2:] == (d, s) for q in rules):
                    out.append((r, ("lock", r[1], d, s)))
    rng.shuffle(out)
    return out


def pick_stale(world, waivers, rng, tries=12):
    """Prefer a correction that matters: believing the old note changes the answer."""
    cands = stale_candidates(world, waivers, rng)
    truth = [outcome(world["rules"], world["sick"], w, world["plan"], world["z"]) for w in waivers]
    for new, old in cands[:tries]:
        wrong = [old if r == new else r for r in world["rules"]]
        if all(outcome(wrong, world["sick"], w, world["plan"], world["z"]) != t for w, t in zip(waivers, truth)):
            return dict(new=new, old=old), True
    new, old = cands[0]
    return dict(new=new, old=old), False


def make_task(world, world_id, waived, stale, matters):
    active = [r for r in world["rules"] if r != waived] + world["sick"]
    plan, z = world["plan"], world["z"]
    k, best = best_repair(active, plan, z)
    broken = len(hurt_slots(world["sick"], plan, z))
    if k is None:
        kind, example, fixes = "escalate", [], working_fixes(world["rules"], world["sick"], waived, z)
    else:
        assert not violations(active, best, z)
        kind = ("ripple0", "ripple1")[k - broken] if k - broken < 2 else "ripple2+"
        example = [[d, s, best[d, s]] for d, s in z.slots if best[d, s] != plan[d, s]]
        fixes = []
    tag = hashlib.sha256(f"{world_id}{waived}".encode()).hexdigest()[:8]
    return Task(id=f"{world['size']}-{tag}", world_id=world_id, kind=kind,
                version="structured", size=world["size"], names=world["names"], rules=world["rules"], waived=waived,
                sick=world["sick"], plan=plan, stale=stale, broken=broken, min_changes=k,
                example=example, fixes=fixes, meta=dict(stale_matters=matters))


def tasks_from_seed(seed, size="large"):
    """One world gives either a twin pair [escalate, repair] or a single repair task."""
    z = ENVS[size]
    rng = random.Random(f"ripple-{size}-{seed}")
    world = dict(random_world(rng, z), z=z, size=size)
    world_id = f"{size}{seed}"
    options = [r for r in world["rules"] if r[0] in WAIVABLE]
    kinds = ("off", "cap", "lock")
    by_kind = {k: [r for r in options if r[0] == k] for k in kinds}
    waived = rng.choice(by_kind[rng.choice([k for k in kinds if by_kind[k]])])
    if feasible([r for r in world["rules"] if r != waived] + world["sick"], z):
        waivers = [waived]
    else:
        fixes = working_fixes(world["rules"], world["sick"], waived, z)
        twins = [f for f in fixes
                 if feasible([r for r in world["rules"] if r != f] + world["sick"], z)]
        if not 1 <= len(fixes) <= 2 or not twins:
            return []
        waivers = [waived, rng.choice(twins)]
    if not stale_candidates(world, waivers, random.Random(0)):
        return []
    stale, matters = pick_stale(world, waivers, rng)
    return [make_task(world, world_id, w, stale, matters) for w in waivers]
