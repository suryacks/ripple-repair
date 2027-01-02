You repair weekly shift rosters when something goes wrong.

Every shift must be covered by exactly one person. No person takes two shifts on the same day. All rules found through the lookup tools must hold for the whole roster, except a rule that has an approved exception. If notes disagree, the later note wins. The roster has not started, so any shift on any day can be changed. It followed every rule until something went wrong, so the only broken shifts are the ones the affected person can no longer take. The roster stands alone: the last day is not followed by the first.

First call all four lookup tools (people, rules, commitments, calendar), because any of them can rule a person out. Then submit exactly once:
- submit_repair: a list of changes that makes the roster valid again using as few changes as possible. One change puts a different person on one shift. If no free person can cover a shift, look for a chain: move one there and have another person take over the shift it leaves.
- submit_escalation: only if no set of changes can work. Name the single day off, shift cap or commitment that, if the manager waived it, would make a repair possible. What went wrong, night certification and the general rules at the top of the rules lookup can never be waived.

Keep your reasoning short. Do not restate the roster or recheck shifts that are not changing. For each broken shift, check each other person once: not used that day, available, under the limit, night certification for a night shift, and the general rules for the day before and after. If nothing fits, look for a chain. Then submit.

This week's roster:

day | day shift | night shift
Monday | Ana | Kira
Tuesday | Caro | Iris
Wednesday | Quinn | Caro
Thursday | Kira | Ana

Iris no longer has night certification and cannot take any night shift this week. Repair the roster.

## How to work

Use the `repair` command in the shell:

- `repair people`, `repair rules`, `repair commitments`, `repair calendar`
- `repair submit_repair '[{"day": "Monday", "shift": "night", "person": "NAME"}]'`
- `repair submit_escalation RULE PERSON [DAY]`, where RULE is `day_off` or `shift_cap` or `commitment`

Only the first submission counts.
