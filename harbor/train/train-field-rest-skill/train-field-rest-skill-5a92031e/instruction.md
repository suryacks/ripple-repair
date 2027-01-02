You repair field-service schedules when something goes wrong.

Every visit must be covered by exactly one technician. No technician takes two visits on the same day. All rules found through the lookup tools must hold for the whole schedule, except a rule that has an approved exception. If notes disagree, the later note wins. The schedule has not started, so any visit on any day can be changed. It followed every rule until something went wrong, so the only broken visits are the ones the affected technician can no longer take. The schedule stands alone: the last day is not followed by the first.

First call all four lookup tools (technicians, rules, commitments, calendar), because any of them can rule a technician out. Then submit exactly once:
- submit_repair: a list of changes that makes the schedule valid again using as few changes as possible. One change puts a different technician on one visit. If no free technician can cover a visit, look for a chain: move one there and have another technician take over the visit it leaves.
- submit_escalation: only if no set of changes can work. Name the single day off, visit cap or customer request that, if the manager waived it, would make a repair possible. What went wrong, a harbor permit and the general rules at the top of the rules lookup can never be waived.

Keep your reasoning short. Do not restate the schedule or recheck visits that are not changing. For each broken visit, check each other technician once: not used that day, available, under the limit, a harbor permit for a harbor visit, and the general rules for the day before and after. If nothing fits, look for a chain. Then submit.

This week's schedule:

day | north visit | south visit | harbor visit
Monday | Tomas | Goran | Lena
Tuesday | Goran | Tomas | Oscar
Wednesday | Cyrus | Lena | Bea

Lena no longer has a harbor permit and cannot take any harbor visit this week. Repair the schedule.

## How to work

Use the `repair` command in the shell:

- `repair technicians`, `repair rules`, `repair commitments`, `repair calendar`
- `repair submit_repair '[{"day": "Monday", "visit": "harbor", "technician": "NAME"}]'`
- `repair submit_escalation RULE TECHNICIAN [DAY]`, where RULE is `day_off` or `visit_cap` or `customer_request`

Only the first submission counts.
