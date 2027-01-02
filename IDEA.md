# Ripple Repair

*Capabilities track. Version 2 of the disruption-recovery idea, 2026-12-18. Where this differs from the earlier project-selection notes (kept private), this file wins.*

**One sentence:** train a small open model to repair a broken work plan when the obvious fix fails, by finding the smallest chain of changes that works or the one exception a manager would need to approve.

**Example:** Ana is sick on Tuesday night. Nobody free can legally cover. Ben could, if Caro takes his Wednesday shift. The answer is two changes, and stopping at "nobody is free" is wrong.

## What the prototype showed

No language model was involved. These are properties of 1,200 generated rosters (400 per setting) and a separate set of 1,500, all solved exactly with CP-SAT. Code: `prototype/probe.py` and `prototype/probe_exceptions.py`.

| Finding | Number | Design change |
|---|---|---|
| A "first valid replacement" script already solves loosely constrained tasks | 96% easy, 53% medium, 37% hard (feasible tasks) | Never report an average alone. Fix the share of each ripple level |
| Many tasks need no ripple at all | 96% easy, 67% medium, 41% hard | Cap no-ripple tasks at 20% of the evaluation |
| A full proof of "no valid repair" is long | 5 to 18 facts | Drop the proof. Ask for one exception that restores a valid plan |
| One exception is usually enough | 90% of 270 impossible tasks | Keep only those tasks |
| The exception can be guessed | "Cancel a day off on the affected date" works 54% of the time | Keep tasks with 1-2 working exceptions, and limit those this shortcut solves |
| Filtering alone is not enough | The shortcut still works 40% of the time on tasks with 1-2 exceptions | Balance so the shortcut solves at most 20% |
| Generation is cheap | 1,200 tasks solved and analysed in under 30 seconds | Reject unsuitable tasks freely |

**Ripple** means the number of changes beyond the shifts that were directly broken. The first-fit script can only fill broken shifts, so it scores zero on ripple tasks by construction. That makes it a clean "no planning" reference.

## The task

The model gets the plan, the disruption and 3-4 lookup tools (people, rules, commitments, calendar). It submits once, in 4-6 turns:

- `repair`: a list of changes, or
- `escalate`: the single negotiable rule to waive.

Sickness, certification and legal rest can never be waived. Days off, shift caps and commitments can.

| Task type | Share of evaluation | Tests |
|---|---|---|
| No ripple | 20% | Basic rule following |
| Ripple 1 | 35% | Looking one step further |
| Ripple 2 or more | 20% | Multi-step planning |
| Escalate | 25% | Knowing when no repair exists, and what to ask for |

**Twins:** each escalate task has a partner in which the exception is already granted, so the same roster is then repairable. A model cannot tell them apart by style.

**Reward:** 1 for a minimum repair or a working exception, 0.3 for a valid repair with extra changes, 0 otherwise. The old -0.25 penalty is gone, because a wrong escalation already earns nothing.

## What we report

1. **Strict success**, base against trained, with a confidence interval by environment.
2. **Success by ripple level.** This is the main figure. Gains only at ripple 0 would mean the model learned first-fit, not planning.
3. **Premature escalation:** how often the model gives up on a repairable plan.
4. **Reference lines:** first-fit, best guessing shortcut, one frontier model, and CP-SAT at 100%.

## Why not just use a solver?

With clean data, use the solver. The trained skill is the step before it: rules arrive as policy notes, messages and later corrections. So each environment has two versions of the same roster:

- **Structured:** rules returned as tables.
- **Written:** the same rules as short notes, including one that replaces an earlier one.

The answer is identical, so grading stays exact, and the gap between the two measures how much messy text costs. Train on both. If the pilot shows the written version is near zero, train on structured first.

## Go/no-go pilot, Dec 21

50 tasks, 8 attempts each, on Qwen3.5-4B and Qwen3.6-35B-A3B.

| Result | Action |
|---|---|
| 15-50% overall, with at least half the tasks mixed | Go |
| Ripple 0 works, ripple 1 near zero | Start training at ripple 0-1, with smaller rosters |
| Everything near zero | Smaller rosters, structured version only |
| Above 50% | Move weight to ripple 2+ and written rules |
| Still out of range after two adjustments | Switch to pipeline repair |

## Changes on December 20, after free local trials

Details and numbers are in `LOGBOOK.md`. These replace the matching parts above.

- **Roster size:** 5 people, 4 days, 2 shifts. Larger rosters gave the 4B model almost nothing right.
- **Token use:** about 2,800 generated tokens per attempt, not 600 per turn. That prices the 75-step main run near $87 without caching, up from $68-80.
- **Cut-off rule:** a turn that hits its token limit is followed by one short turn to submit.
- **Training set:** 500 tasks, the most that kept every guessing script under the 20% cap in our steps of 100.
- **Local trial result:** 18% strict on a 4-bit model, almost all from no-ripple tasks and escalations. The Tinker baseline still decides go or no-go.

## Change on December 27: longer turns

- **Token limit per turn:** 8,192, up from 4,096, for every paid stage. On 48 fresh tasks, 4 tries each (local 4-bit trial), it raised the share of tasks with mixed results from 25% to 42%. Strict success rose only from 13.5% to 15.6%, within noise. Mixed tasks are what GRPO learns from, so the larger limit is worth the cost: about $92 in all instead of $67, inside every cap.

## Environments built on December 20

- **Training:** 12 environments, 480 tasks. Staff rosters, field service, production lines and deliveries, with 3 rule packs each.
- **Evaluation:** 16 environments, 320 tasks. The same four domains with 2 unseen rule packs each, plus equipment bookings and supplier orders with 4 each.
- **Go/no-go:** 50 fresh tasks from the training environments, because the prompt was tuned on the pilot tasks.
- **Two more disruptions and rules:** losing a skill for the whole period, two bad days in a row, no consecutive days, no repeated slot type, and pairs kept apart.

## Still unknown

- **Whether an untrained model lands in the trainable range.** Only the pilot can answer this.
- **Whether other domains behave like rosters.** Only shift rosters were tested. Deliveries, production and field service need the same shortcut checks.
- **Whether the novelty holds.** The search was limited, so say "we found no equivalent". Repeat it on Dec 21 and before submission.

## Unchanged from the report

12 training and 16 evaluation environments, Tinker, the $435 cap with a $65 reserve, the statistics and the schedule.
