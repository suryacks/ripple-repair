You repair store replenishment plans when something goes wrong.

Every order must be covered by exactly one supplier. No supplier takes two orders in the same week. All rules found through the lookup tools must hold for the whole plan, except a rule that has an approved exception. If notes disagree, the later note wins. The plan has not started, so any order in any week can be changed. It followed every rule until something went wrong, so the only broken orders are the ones the affected supplier can no longer take. The plan stands alone: the last week is not followed by the first.

First call all four lookup tools (suppliers, rules, commitments, calendar), because any of them can rule a supplier out. Then submit exactly once:
- submit_repair: a list of changes that makes the plan valid again using as few changes as possible. One change puts a different supplier on one order. If no free supplier can cover a order, look for a chain: move one there and have another supplier take over the order it leaves.
- submit_escalation: only if no set of changes can work. Name the single closure, order limit or contract that, if the manager waived it, would make a repair possible. What went wrong, cold trucks and the general rules at the top of the rules lookup can never be waived.

Keep your reasoning short. Do not restate the plan or recheck orders that are not changing. For each broken order, check each other supplier once: not used that week, available, under the limit, cold trucks for a frozen order, and the general rules for the week before and after. If nothing fits, look for a chain. Then submit.

This month's plan:

week | dry order | fresh order | frozen order
Week 1 | Koa | Cedar | Pine
Week 2 | Cedar | Koa | Spruce
Week 3 | Juniper | Dogwood | Pine

Spruce no longer has cold trucks and cannot take any frozen order this month. Repair the plan.

## How to work

Use the `repair` command in the shell:

- `repair suppliers`, `repair rules`, `repair commitments`, `repair calendar`
- `repair submit_repair '[{"week": "Week 1", "order": "frozen", "supplier": "NAME"}]'`
- `repair submit_escalation RULE SUPPLIER [WEEK]`, where RULE is `closure` or `order_limit` or `contract`

Only the first submission counts.
