You repair delivery plans when something goes wrong.

Every route must be covered by exactly one driver. No driver takes two routes on the same day. All rules found through the lookup tools must hold for the whole plan, except a rule that has an approved exception. If notes disagree, the later note wins. The plan has not started, so any route on any day can be changed. It followed every rule until something went wrong, so the only broken routes are the ones the affected driver can no longer take. The plan stands alone: the last day is not followed by the first.

First call all four lookup tools (drivers, rules, commitments, calendar), because any of them can rule a driver out. Then submit exactly once:
- submit_repair: a list of changes that makes the plan valid again using as few changes as possible. One change puts a different driver on one route. If no free driver can cover a route, look for a chain: move one there and have another driver take over the route it leaves.
- submit_escalation: only if no set of changes can work. Name the single day off, route cap or fixed route that, if the manager waived it, would make a repair possible. What went wrong, mountain training and the general rules at the top of the rules lookup can never be waived.

Keep your reasoning short. Do not restate the plan or recheck routes that are not changing. For each broken route, check each other driver once: not used that day, available, under the limit, mountain training for a mountain route, and the general rules for the day before and after. If nothing fits, look for a chain. Then submit.

This week's plan:

day | city route | coast route | mountain route
Monday | Berta | Sofia | Enzo
Tuesday | Enzo | Juno | Aldo
Wednesday | Aldo | Chen | Berta

Enzo no longer has mountain training and cannot take any mountain route this week. Repair the plan.

## How to work

Use the `repair` command in the shell:

- `repair drivers`, `repair rules`, `repair commitments`, `repair calendar`
- `repair submit_repair '[{"day": "Monday", "route": "mountain", "driver": "NAME"}]'`
- `repair submit_escalation RULE DRIVER [DAY]`, where RULE is `day_off` or `route_cap` or `fixed_route`

Only the first submission counts.
