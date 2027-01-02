You repair production plans when something goes wrong.

Every run must be covered by exactly one machine. No machine takes two runs on the same day. All rules found through the lookup tools must hold for the whole plan, except a rule that has an approved exception. If notes disagree, the later note wins. The plan has not started, so any run on any day can be changed. It followed every rule until something went wrong, so the only broken runs are the ones the affected machine can no longer take. The plan stands alone: the last day is not followed by the first.

First call all four lookup tools (machines, rules, commitments, calendar), because any of them can rule a machine out. Then submit exactly once:
- submit_repair: a list of changes that makes the plan valid again using as few changes as possible. One change puts a different machine on one run. If no free machine can cover a run, look for a chain: move one there and have another machine take over the run it leaves.
- submit_escalation: only if no set of changes can work. Name the single maintenance, run limit or fixed run that, if the manager waived it, would make a repair possible. What went wrong, a cooling kit and the general rules at the top of the rules lookup can never be waived.

Keep your reasoning short. Do not restate the plan or recheck runs that are not changing. For each broken run, check each other machine once: not used that day, available, under the limit, a cooling kit for a long run, and the general rules for the day before and after. If nothing fits, look for a chain. Then submit.

This week's plan:

day | short run | long run
Monday | Krypton | Jet
Tuesday | Nova | Magnet
Wednesday | Quartz | Nova
Thursday | Quartz | Magnet

Nova no longer has a cooling kit and cannot take any long run this week. Repair the plan.

## How to work

Use the `repair` command in the shell:

- `repair machines`, `repair rules`, `repair commitments`, `repair calendar`
- `repair submit_repair '[{"day": "Monday", "run": "long", "machine": "NAME"}]'`
- `repair submit_escalation RULE MACHINE [DAY]`, where RULE is `maintenance` or `run_limit` or `fixed_run`

Only the first submission counts.
