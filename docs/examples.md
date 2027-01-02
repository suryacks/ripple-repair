# Annotated attempts

From the Tinker baseline (Dec 27): the untrained Qwen3.5-4B, 8,192 tokens per turn, temperature 1.0. All the attempts below are on the same task, `train-staff-gap-apart-out1-0e925192` (a ripple 1 staff roster, in table form, from a training environment; it is a go/no-go task, so the model never trained on it). The report's deep dive (section 11) uses a task from the training set itself. Of 8 tries, 1 was right. The second half of this file compares the untrained and trained models on an evaluation task.

## The task

| Day | Day shift | Night shift |
|---|---|---|
| Monday | Dev | Iris |
| Tuesday | Sam | Quinn |
| Wednesday | Elif | Iris |
| Thursday | Sam | Quinn |

"Dev is sick on Monday and cannot work then. Repair the roster."

The model gets the rest through four lookups:
- Nobody works two days in a row, and Sam and Elif never work the same day.
- Shift caps: Sam, Iris and Quinn 2; Dev and Elif 1.
- Quinn has Monday and Wednesday off, and Elif has Thursday off.
- Iris's Monday-night commitment is waived this week.

**Why a one-change fix fails.** Nobody can simply take Monday day:
- Iris and Sam are at their caps, and Sam would also work two days in a row.
- Elif is at her cap.
- Quinn is off on Monday.

**The minimum repair (2 changes, a chain).** Elif takes Monday day, and Dev takes the Wednesday day shift that Elif leaves. Dev is sick only on Monday. Everyone stays under their cap, and no rule breaks.

## Right (reward 1.0, 3,061 tokens)

The model checks each person for Monday day, then tries Elif. That leaves Wednesday day uncovered. It sees that only Dev could take Wednesday, since he is sick only on Monday. It then confirms that the swap keeps both caps:

> "Dev moves to Wednesday day. Elif moves to Monday day. ... Dev: now on Wednesday day. Max shifts 1 ... Same count."

It submits exactly those two changes.

**What made it work:** it treated the sick person as available on other days. That is the step a chain needs.

## Wrong: breaks a rule (reward 0, 7,038 tokens)

It submitted Iris on Monday day and Dev on Monday night. This moves Dev to another Monday shift, although he is sick all of Monday.

**Failure type:** treating "sick on Monday" as tied to one shift rather than the whole day. Rule-breaking repairs are the largest failure group: 247 of 400 baseline tries broke at least one rule.

## Wrong: gives up although a repair exists (reward 0, 8,304 tokens)

It correctly rules out all five people for Monday day, one by one, then concludes:

> "So technically, no one can t[ake it]..."

It escalates, asking for Quinn's Monday day off to be waived. It never considers moving Elif and backfilling her Wednesday shift. The grader rejects this because the solver proves a repair exists.

**Failure type:** a correct one-step search, followed by no chain search. The baseline gave up early like this in 42 of the 304 tries on tasks that have a repair (13.8%). Training rewards the chain only when it is real, and a waiver only when no repair exists. So guessing either way is not rewarded.


# After training: one unseen task, before and after

From `go.py final` (Dec 28): the untrained model against the step-50 checkpoint, on task `eval-supply-rotate-apart-out1-5713b999`. This is a ripple 1 task from the supply domain, which the model never trained on. The untrained model got 0 of 4 tries right; the trained model got 3 of 4.

## The task

| Week | Dry order | Fresh order | Frozen order |
|---|---|---|---|
| Week 1 | Teak | Oak | Nutmeg |
| Week 2 | Hazel | Ginkgo | Birch |
| Week 3 | Teak | Hazel | Oak |

"Nutmeg's warehouse has flooded, so Nutmeg cannot deliver in Week 1. Repair the plan."

The lookups add:
- No supplier does the same type of order two weeks in a row, and Teak and Birch never work the same week.
- Monthly limits: Oak, Teak and Hazel 2; Ginkgo, Birch and Nutmeg 1.
- Birch is contracted to take Week 2 frozen.
- Oak's Week 2 closure is waived.

**Why a one-change fix fails.** Oak and Teak already work in Week 1. Oak, Teak and Hazel are at their limit of 2, and Ginkgo and Birch are at their limit of 1. Nobody can simply take Week 1 frozen.

**The minimum repairs (2 changes, a chain).** Nutmeg is out only in Week 1 and has room under its limit once it leaves Week 1. So a supplier can move into Week 1 frozen while Nutmeg takes over the order that supplier leaves:
- Hazel takes Week 1 frozen, and Nutmeg takes Week 3 fresh.
- Or Ginkgo takes Week 1 frozen, and Nutmeg takes Week 2 fresh.

## Untrained: 4 wrong answers

The untrained model called the four lookups, then submitted at once with almost no reasoning (109 to 174 tokens). Its four answers:
- 4 changes that break 3 rules.
- 4 changes that break 5 rules.
- Put Nutmeg back on Week 1 frozen, ignoring the flood.
- A single change (Birch to Week 1 frozen) that breaks Birch's limit and contract.

This was common. In the final evaluation, 620 of the untrained model's 1,280 answers came in under 500 tokens, and only 14 of those were right.

## Trained: 3 right, 1 wrong escalation

All four trained answers reasoned for 5,700 to 8,300 tokens before submitting.

**Right (3 tries).** The model checks each supplier for Week 1 frozen and rules them out for the same reasons as above: two orders in one week, or the monthly limit. It then sees that Nutmeg is free outside Week 1. Two tries submitted Hazel to Week 1 frozen and Nutmeg to Week 3 fresh. One try submitted the other minimum chain, Ginkgo and Nutmeg to Week 2 fresh.

**Wrong (1 try): gave up although a repair exists.** This try confused itself over whether a supplier can take two orders in one week. Then it escalated by asking to waive Nutmeg's flood, which the instructions say can never be waived. This is the trained model's main remaining failure. Premature escalation rose from 11.9% to 21.4% of attempts on repairable tasks, mostly on ripple 1 and ripple 2+ tasks (92 and 105 of the 205 cases).

**What changed:** the untrained model often submitted without checking anything. The trained model checks every candidate against every rule, notices when the person who dropped out is free at other times, and builds the chain from there. The trained model's reasoning still has stray words ("Heya", "Felicitous") and re-checks rules it already settled. Its median answer is 8,292 tokens, against 1,220 before training.
