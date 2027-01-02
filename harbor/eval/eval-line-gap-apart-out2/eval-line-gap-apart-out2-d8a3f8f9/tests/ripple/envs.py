"""Environments: a domain (its words), a size, a rule pack and a disruption.

Training covers 4 domains x 3 rule packs. Evaluation uses rule packs that training never
sees, half in the training domains and half in two new domains.
"""
from dataclasses import dataclass

WEEK = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")


@dataclass(frozen=True)
class Domain:
    opening: str
    who: str            # singular; also the argument name
    whos: str
    slot: str           # singular; also the argument name
    plan: str
    who_tool: str       # name of the lookup that lists them
    period: str         # "day" or "week"; also the argument name
    periods: tuple
    names: tuple
    words: dict         # rule kind -> name used when escalating
    skill: str          # what the last slot type needs
    rest: dict          # rest rule kind -> sentence
    off_label: str
    out_label: str
    out: str            # {p} {d}: the disruption
    off: tuple
    cap: tuple
    lock: tuple
    uncert: tuple


def _rest(who, slot, last, period):
    return {
        "rest": f"After {'an' if last[0] in 'aeiou' else 'a'} {last} {slot}, no {who} may work on the next {period} unless it is another {last} {slot}.",
        "gap": f"No {who} may work on two {period}s in a row.",
        "rotate": f"No {who} may do the same type of {slot} on two {period}s in a row.",
    }


DOMAINS = {
    "staff": Domain(
        "You repair weekly shift rosters when something goes wrong.", "person", "people", "shift", "roster",
        "people", "day", WEEK,
        ("Ana", "Ben", "Caro", "Dev", "Elif", "Finn", "Gia", "Hugo", "Iris", "Jonas",
         "Kira", "Leo", "Mina", "Noor", "Omar", "Pia", "Quinn", "Rosa", "Sam", "Tara"),
        dict(off="day_off", cap="shift_cap", lock="commitment"), "night certification",
        _rest("person", "shift", "night", "day"), "day off", "sick",
        "{p} is sick on {d} and cannot work then.",
        ("{p} is off on {d}.", "{d}: {p} has the day off.", "{p} won't be in on {d}, approved leave.",
         "Leave request approved for {p}, {d}."),
        ("{p} can work at most {n} shift(s) this week.", "Please keep {p} to {n} shift(s) at most this week.",
         "{p}'s shift limit for the week is {n}.", "Shifts for {p} this week: no more than {n}."),
        ("{p} has to be on the {d} {s} shift, the trainee is paired with them.",
         "Keep {p} on {d} {s}. The client asked for them by name.",
         "{d} {s} must stay with {p}, who is running the inventory count."),
        ("{p} hasn't finished night certification, so no night shifts.",
         "{p} is not certified for nights.", "No nights for {p}, the certificate has lapsed.")),
    "field": Domain(
        "You repair field-service schedules when something goes wrong.", "technician", "technicians", "visit", "schedule",
        "technicians", "day", WEEK,
        ("Abel", "Bea", "Cyrus", "Dana", "Emil", "Fay", "Goran", "Hana", "Ivo", "Jada",
         "Karim", "Lena", "Milo", "Nadia", "Oscar", "Petra", "Rafi", "Selma", "Tomas", "Uma"),
        dict(off="day_off", cap="visit_cap", lock="customer_request"), "a harbor permit",
        _rest("technician", "visit", "harbor", "day"), "day off", "van broken down",
        "{p}'s van has broken down, so {p} cannot make any visit on {d}.",
        ("{p} is on leave on {d}.", "{d} is {p}'s day off.", "Don't book {p} on {d}, holiday approved."),
        ("{p} can make at most {n} visit(s) this week.", "Visit limit for {p} this week: {n}.",
         "Give {p} no more than {n} visit(s) this week."),
        ("The customer on the {d} {s} visit will only see {p}.", "{p} must make the {d} {s} visit, it is a repeat repair.",
         "{d} {s} stays with {p}, who has the spare part."),
        ("{p} has no harbor permit.", "{p}'s harbor permit has expired, so no harbor visits.",
         "Harbor security will not admit {p}.")),
    "line": Domain(
        "You repair production plans when something goes wrong.", "machine", "machines", "run", "plan",
        "machines", "day", WEEK,
        ("Atlas", "Bolt", "Comet", "Delta", "Echo", "Forge", "Gamma", "Helix", "Ion", "Jet",
         "Krypton", "Lynx", "Magnet", "Nova", "Orbit", "Pulse", "Quartz", "Rotor", "Sigma", "Turbo"),
        dict(off="maintenance", cap="run_limit", lock="fixed_run"), "a cooling kit",
        _rest("machine", "run", "long", "day"), "maintenance", "jammed",
        "{p} has jammed and cannot run on {d}.",
        ("{p} is down for maintenance on {d}.", "{d}: maintenance booked on {p}.", "The service crew has {p} on {d}."),
        ("{p} can do at most {n} run(s) this week.", "Run limit for {p} this week: {n}.",
         "To save tool wear, keep {p} to {n} run(s) at most this week."),
        ("{p} must do the {d} {s} run, its mould is already fitted.", "The {d} {s} run has to stay on {p}.",
         "{d} {s} is fixed on {p}, the customer approved samples from it."),
        ("{p} has no cooling kit, so no long runs.", "{p} overheats on long runs, the cooling kit was removed.",
         "No long runs on {p}, it has no cooling kit.")),
    "delivery": Domain(
        "You repair delivery plans when something goes wrong.", "driver", "drivers", "route", "plan",
        "drivers", "day", WEEK,
        ("Aldo", "Berta", "Chen", "Dora", "Enzo", "Freya", "Gus", "Hilda", "Igor", "Juno",
         "Klaus", "Lola", "Marco", "Nina", "Otto", "Paula", "Remy", "Sofia", "Tariq", "Vera"),
        dict(off="day_off", cap="route_cap", lock="fixed_route"), "mountain training",
        _rest("driver", "route", "mountain", "day"), "day off", "in court",
        "{p} has been called to court on {d} and cannot drive then.",
        ("{p} is off on {d}.", "{d}: no driving for {p}, leave approved.", "{p} booked {d} as holiday."),
        ("{p} can drive at most {n} route(s) this week.", "Route limit for {p} this week: {n}.",
         "Driving hours allow {p} no more than {n} route(s) this week."),
        ("{p} must drive the {d} {s} route, the depot keys are theirs.", "Leave {d} {s} with {p}, the store asked for them.",
         "The {d} {s} route is fixed for {p}."),
        ("{p} has not done the mountain training.", "No mountain routes for {p}, the training has lapsed.",
         "{p} is not trained for mountain roads.")),
    # Evaluation only.
    "booking": Domain(
        "You repair laboratory equipment bookings when something goes wrong.", "instrument", "instruments", "session",
        "booking sheet", "instruments", "day", WEEK,
        ("Argus", "Beacon", "Cobalt", "Dynamo", "Ember", "Falcon", "Glacier", "Halo", "Indigo", "Jasper",
         "Kestrel", "Lumen", "Mirage", "Nimbus", "Onyx", "Prism", "Quasar", "Raven", "Sable", "Topaz"),
        dict(off="service_day", cap="session_limit", lock="reservation"), "remote monitoring",
        _rest("instrument", "session", "overnight", "day"), "service day", "failed self-test",
        "{p} failed its self-test and cannot be used on {d}.",
        ("{p} is being serviced on {d}.", "{d}: engineer visit for {p}, not bookable.", "{p} is unavailable on {d}, calibration."),
        ("{p} can take at most {n} session(s) this week.", "Session limit for {p} this week: {n}.",
         "Lamp hours allow {p} no more than {n} session(s) this week."),
        ("The {d} {s} session is reserved on {p} for a visiting group.", "{p} must keep the {d} {s} session, the sample is loaded.",
         "{d} {s} stays on {p}, the study protocol names it."),
        ("{p} has no remote monitoring, so no overnight sessions.", "No overnight sessions on {p}, its remote monitoring is off.",
         "{p} cannot be monitored remotely.")),
    "supply": Domain(
        "You repair store replenishment plans when something goes wrong.", "supplier", "suppliers", "order", "plan",
        "suppliers", "week", ("Week 1", "Week 2", "Week 3", "Week 4"),
        ("Alder", "Birch", "Cedar", "Dogwood", "Elm", "Fir", "Ginkgo", "Hazel", "Ivy", "Juniper",
         "Koa", "Larch", "Maple", "Nutmeg", "Oak", "Pine", "Rowan", "Spruce", "Teak", "Willow"),
        dict(off="closure", cap="order_limit", lock="contract"), "cold trucks",
        _rest("supplier", "order", "frozen", "week"), "closure", "warehouse flooded",
        "{p}'s warehouse has flooded, so {p} cannot deliver in {d}.",
        ("{p} is closed in {d}.", "{d}: {p} takes no orders, stocktaking.", "No deliveries from {p} in {d}."),
        ("{p} accepts at most {n} order(s) this month.", "Order limit for {p} this month: {n}.",
         "Our credit line allows {p} no more than {n} order(s) this month."),
        ("The {d} {s} order is under contract with {p}.", "{p} must get the {d} {s} order, it is prepaid.",
         "{d} {s} stays with {p}, the promotion uses their brand."),
        ("{p} has no cold trucks, so no frozen orders.", "No frozen orders for {p}, its cold trucks were sold.",
         "{p} cannot ship frozen goods.")),
}


@dataclass(frozen=True)
class Env:
    domain: str
    staff: int
    days: int
    shifts: tuple
    p_off: float    # chance of a day off, per person and day
    p_cert: float   # chance of having the skill the last slot type needs
    cap: tuple      # lowest and highest weekly cap
    locks: int      # fixed commitments
    out: int = 1    # days lost, when the disruption is an absence
    rest: str = "rest"   # rest, gap or rotate
    apart: int = 0       # pairs that may not work on the same day
    shock: str = "out"   # out: absent; skill: loses the skill for the whole period

    @property
    def d(self):
        return DOMAINS[self.domain]

    @property
    def slots(self):
        return [(d, s) for d in range(self.days) for s in range(len(self.shifts))]

    @property
    def night(self):
        """The last slot type, the one that needs the skill."""
        return len(self.shifts) - 1

    @property
    def on(self):
        return "on" if self.d.period == "day" else "in"

    @property
    def horizon(self):
        return "week" if self.d.period == "day" else "month"

    @property
    def periods(self):
        return self.d.periods[: self.days]

    @property
    def keys(self):
        """Argument names the model uses for a slot's period, the slot and who takes it."""
        return self.d.period, self.d.slot, self.d.who

    @property
    def pack(self):
        return self.rest, self.apart, self.shock if self.shock == "skill" else f"out{self.out}"


TWO, THREE = ("day", "night"), ("day", "evening", "night")
ENVS = {  # roster sizes tried before settling on "small", which the pilot set uses
    "tiny": Env("staff", 4, 3, TWO, 0.15, 0.65, (1, 2), 1),
    "small": Env("staff", 5, 4, TWO, 0.20, 0.60, (1, 2), 1),
    "medium": Env("staff", 6, 4, THREE, 0.20, 0.50, (2, 3), 2),
    "large": Env("staff", 7, 5, THREE, 0.25, 0.45, (2, 3), 3, 2),
}
SHAPE = {  # people, periods, slot types
    "staff": (5, 4, TWO), "line": (5, 4, ("short", "long")), "booking": (5, 4, ("daytime", "overnight")),
    "field": (6, 3, ("north", "south", "harbor")), "delivery": (6, 3, ("city", "coast", "mountain")),
    "supply": (6, 3, ("dry", "fresh", "frozen")),
}
# (rest rule, pairs kept apart, disruption). No pack appears in both lists. "gap" needs the
# 4-day domains: with 3 periods it leaves almost no easy tasks.
TRAIN_PACKS = {
    "staff": [("rest", 0, "out1"), ("gap", 1, "out1"), ("rotate", 0, "skill")],
    "field": [("rotate", 0, "out1"), ("rest", 1, "out2"), ("rest", 0, "skill")],
    "line": [("gap", 0, "out1"), ("rest", 0, "skill"), ("rotate", 1, "out2")],
    "delivery": [("rest", 1, "out1"), ("rotate", 0, "out2"), ("rotate", 0, "skill")],
}
EVAL_PACKS = {
    "staff": [("rotate", 1, "out1"), ("gap", 1, "skill")],
    "field": [("rest", 1, "skill"), ("rest", 0, "out2")],
    "line": [("rest", 0, "out2"), ("gap", 1, "out2")],
    "delivery": [("rotate", 1, "skill"), ("rotate", 1, "out1")],
    "booking": [("rotate", 1, "out1"), ("rest", 0, "out2"), ("gap", 1, "skill"), ("rest", 1, "skill")],
    "supply": [("rest", 1, "skill"), ("rotate", 1, "skill"), ("rest", 0, "out2"), ("rotate", 1, "out1")],
}


def _add(packs, tag):
    keys = []
    for domain, rows in packs.items():
        staff, days, shifts = SHAPE[domain]
        for rest, apart, shock in rows:
            key = f"{tag}-{domain}-{rest}{'-apart' if apart else ''}-{shock}"
            out = int(shock[3:]) if shock.startswith("out") else 1
            ENVS[key] = Env(domain, staff, days, shifts, 0.20, 0.60, (1, 2), 1, out, rest, apart, "skill" if shock == "skill" else "out")
            keys.append(key)
    return keys


TRAIN_ENVS = _add(TRAIN_PACKS, "train")
EVAL_ENVS = _add(EVAL_PACKS, "eval")
