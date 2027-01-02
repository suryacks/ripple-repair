# Logbook

One entry per day: who, what was done, decisions and why, blockers, money spent, next steps. Days without an entry had no project work (no commits and no spend).

## Friday, December 18, 2026

**Who:** Surya, with Claude Code.

**Done**
- Compared the Safety and Capabilities tracks and chose Capabilities.
- Researched project candidates (notes kept private) and chose Ripple Repair (`IDEA.md`).
- Prototyped 2,700 generated rosters with an exact solver (`prototype/`).

**Decisions**
- Dropped data-pipeline repair, because a public project from December 11 already covers most of it.
- Ask for one exception instead of a full proof when no repair exists, because full proofs need 5 to 18 facts.

**Spent:** $0

## Sunday, December 20, 2026

**Who:** Claude Code, at Surya's request. Surya has not reviewed this work yet.

**Done**
- Built the task generator, written-note version, lookup tools, exact solver check and grader. One command runs everything free: `run_all.py`.
- Built 50 pilot, 50 dev and 500 training tasks from seed ranges that never overlap.
- Wrote a second solver that shares no code with the first. The tests compare the two on every pilot task and on fresh worlds of every size.
- Wrote the evaluation and GRPO training scripts and dry-ran them with a fake model, including resume and the spending guards.
- Wrote the Harbor exporter. Six exported tasks ran in Docker: the reference answer scored 1.0 and doing nothing scored 0.
- Ran free trials of a 4-bit Qwen3.5-4B on the local GPU. These are not the Tinker baseline.

**Local trials (4-bit model, one try per task)**

| Setup | Attempts | Right | Never answered |
|---|---|---|---|
| Large rosters, 8,192-token limit | 16 | 1 (6%) | 75% |
| Small rosters, same limit | 12 | 2 (17%) | 58% |
| Tiny rosters, same limit | 12 | 0 | 75% |
| Small, 2,048 tokens plus a final turn to submit (stopped early) | 24 | 1 (4%) | 0% |
| Same, clearer prompt | 50 | 4 (8%) | 0% |
| **Same, all four lookups required, 4,096 tokens** | 50 | **9 (18%, 95% interval 7.5-30%)** | 0% |

By type in the last row: no ripple 60%, ripple 1 5.6%, ripple 2 or more 0%, escalate 16.7%. Tables 24%, written notes 12%. I changed the prompt after reading failures on these same pilot tasks, so 18% may be slightly flattering. With one try per task, the share of mixed tasks is unknown.

**Later the same day: environments**
- Built 12 training environments (480 tasks) and 16 evaluation environments (320 tasks) across six domains. Evaluation uses rule packs and two domains that training never sees.
- Built a fresh 50-task go/no-go set, because the prompt was tuned on the pilot tasks, and a new 50-task development set.
- All sets meet the shortcut caps and no task appears in two sets. 213 tests pass.
- Added `go.py`: one capped command per paid stage, rehearsed with a fake model. Tightened the cap so parallel calls cannot pass it together.
- Wrote the report outline, `docs/REPORT.md`.

**Decisions, and why**
- **Smaller rosters** (5 people, 4 days, 2 shifts, down from 7, 5 and 3). `IDEA.md` prescribes this when scores are near zero.
- **A short final turn after a cut-off.** Most attempts reasoned until the token limit and never answered, which would leave training with nothing to learn from.
- **The prompt now states facts it had left out:** the roster was valid before the sickness, and the last day is not followed by the first. The `people` lookup lists each person's current shifts, and the prompt asks for all four lookups. Every model gets the same prompt.
- **480 training tasks over 12 environments** replaced the earlier 500-task single-environment set.
- **No "consecutive days" rule in three-day plans.** It left almost no easy tasks there.
- **500 tasks, not 800, in the earlier set.** On small rosters, "cancel the day off on the affected day" solves 73% of unfiltered escalations. The pool supports 125 escalations that keep every guessing script under the 20% cap, but not 150.
- **Task names are neutral codes.** An earlier version revealed which tasks were escalations.

**Blockers**
- No project card and no Tinker key yet, so no paid runs. The Slack message to the sponsor is drafted and has not been sent.

**Spent:** $0

**Next**
- Surya sends the Slack message.
- Tinker baseline on December 21 if the card arrives: 50 tasks x 8 tries, about $1 at the trial's token counts.
- Watch ripple 1 and above. If they stay near zero on Tinker, start training on ripple 0-1, as `IDEA.md` says.

## Sunday, December 27, 2026

**Done**
- Posted the message to the sponsor in the pilot Slack channel (12:22 PM): Capabilities track, request for the funded project card, what ">5%" means, and until Jan 10 if the card comes after Dec 29.
- Ran all 28 Harbor tasks in Docker: the reference answer scored 1.0 on every one, and doing nothing scored 0.
- Wrote the market section of the report and rechecked novelty (`research_notes/market_and_novelty_dec27.md`). No equivalent found.
- Free local trial on the 50 development tasks (TRIAL only: 4-bit model, not the Tinker baseline). The GPU lock was free.

| Run | Strict | Ripple 0 | Ripple 1 | Ripple 2+ | Escalate | Tasks solved at least once |
|---|---|---|---|---|---|---|
| 1 try each | 4% | 10% | 0% | 0% | 8% | 2 of 50 |
| 8 tries each | 9.0% [5.6, 12.8] | 35% | 2.1% | 0% | 5.2% | 17 of 50 (34% mixed) |

By domain, tasks solved at least once: staff 5/14, field service 5/13, production line 5/11, deliveries 2/12. Tables 11%, written notes 7%.

**What it means.** The 18% on the pilot set was flattered by tuning the prompt on it, as noted on Dec 20. Every ripple 0 task is solved at least once in 8 tries, 3 of 18 ripple 1 tasks and no ripple 2+ task. With the current first-stage mix (5 ripple 0, 7 ripple 1, 1 ripple 2+, 3 escalation groups out of 16), about 7 of 16 groups would carry a learning signal on this model. That is enough to start, and it is the case `IDEA.md` plans for: start at ripple 0-1. The full-precision model on Tinker may do better; its baseline still decides.

**Token limit trial (TRIAL only, 4-bit, local).** New split `data/tune.jsonl`: 48 tasks over the 12 training environments, from a seed range used by no other set, so the evaluation and go/no-go sets stay untouched. 4 tries per task.

| Limit per turn | Strict | Ripple 0 | Ripple 1 | Ripple 2+ | Escalate | Mixed tasks | Needed the last call | Tokens out per attempt |
|---|---|---|---|---|---|---|---|---|
| 4,096 | 13.5% [7.1, 20.4] | 37.5% | 10.3% | 0% | 8.3% | 25% | 34.9% | 1,775 |
| 8,192 | 15.6% [9.4, 22.8] | 35% | 10.3% | 2.8% | 16.7% | 42% | 27.1% | 3,114 |

**Decision.** `go.py` now passes `--max-tokens 8192` to every paid stage. The success gain is within noise, but 17 more points of tasks are mixed, which means more groups with a learning signal. Repriced at the 8,192 token counts: baseline $0.83, 10 steps $11.62, all 75 steps $85.73, final evaluation $5.33; about $92 in all, each under its cap. All four stages rehearse offline with the fake model, and the 213 tests pass.

**Spent:** $0

**Paid (Dec 27 evening).** The sponsor granted a $500 virtual card on the fellowship site; Surya bought $25 of Tinker credit (receipt uploaded to the sponsor's Pilot Project Receipts folder) and set the key. Tinker's Qwen3.5-4B prices were rechecked and match `ripple/rollout.py`.

**Tinker baseline: GO.** 50 go/no-go tasks x 8 tries, full precision, 8,192 tokens per turn. Strict 15.5% [9.3, 21.6]; ripple 0 37.5%, ripple 1 11.8%, ripple 2+ 2.5%, escalate 13.5%; 54% of tasks mixed. Both go conditions are met, and ripple 1 is not near zero, so the curriculum stays as planned. Close to the local 8,192 trial (15.6%, 42% mixed).

Repriced on these token counts (5,759 in, 3,602 out per attempt): 10 steps $13.11, 75 steps $96.66, final $6.09. Still under every cap.

**Spent:** $0.86 (Tinker balance about $24)

**test10 (paid).** Stopped by its $20 cap after step 9 ($17.69 spent), before step 10 and its held-out check. The step 9 checkpoint is saved and the run resumes from it. No errors, and no answers were cut off.

| Step | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|
| Training reward | 0.23 | 0.35 | 0.42 | 0.54 | 0.54 | 0.46 | 0.38 | 0.36 | 0.42 |
| Tokens out per try | 4.0k | 5.9k | 5.8k | 6.2k | 6.1k | 6.9k | 7.1k | 7.3k | 7.1k |
| Cost of step | $1.30 | $1.66 | $1.81 | $1.72 | $1.95 | $2.10 | $2.20 | $2.35 | $2.41 |

Held-out check before training: 21% strict on 100 dev tries. Steps 1-9 all use the first curriculum stage, so the rise from 0.23 to about 0.4 is on the same task mix, but one step's 16-24 groups are noisy. The model writes longer as it trains, from 3.6k tokens per try at baseline to about 7.1k. That makes a step cost about $2.40 rather than the $1.30 estimated. If length holds, the remaining 66 steps cost about $165-180, so the $130 main cap (which includes this $17.69) would stop the run near step 50.

**Held-out check on the step 9 checkpoint ($0.46).** Same 100 dev tries as before training: 50 unseen tasks from the training environments, 2 tries each.

| | Strict | Ripple 0 | Ripple 1 | Ripple 2+ | Escalate |
|---|---|---|---|---|---|
| Before training (step 0) | 21% [14.6, 26.9] | 65% | 8% | 5% | 17% |
| After step 9 | 37% [27.1, 45.3] | 100% | 22% | 5% | 33% |

Gain: +16 points, 95% interval about [+5, +27]. The interval is unpaired, because step 0 kept only its summary. Since the tasks are the same, that is conservative. Caveats: these are new tasks but not new environments; ripple 2+ has not moved; escalating when a repair exists rose to 30% of those tries (baseline 14%); and 75% of tries now need the final short turn to submit.

**Spent:** $19.01 in all (Tinker balance about $6)

## Monday, December 28, 2026

**Done**
- Surya approved the full run: the main cap goes from $130 to $200 and the final cap from $12 to $20. Surya added $200 of Tinker credit (receipt 2870-9017, uploaded to the sponsor's Pilot Project Receipts folder). Tinker balance about $206.
- Added an early stop on the held-out dev score (`should_stop` in `ripple/train.py`). Training stops if two checkpoints in a row fail to beat the best one before them, or if a checkpoint from step 20 on is not at least 5 points above the untrained 21%. The best checkpoint is kept either way, and `go.py final` accepts a run that stopped early. Rehearsed offline; 219 tests pass.
- Resumed the main run from the step 9 checkpoint.


## Dec 28: main run, stopped early at step 70

Resumed from step 9 with the $200 cap. Held-out checks (dev, 50 tasks x 2 tries, strict success):

| Step | 0 | 9 | 10 | 20 | 30 | 40 | 50 | 60 | 70 |
|---|---|---|---|---|---|---|---|---|---|
| Dev strict | 21% | 37% | 35% | 42% | 47% | 54% | **56%** | 56% | 54% |

At step 50: ripple0 95%, ripple1 61% (from 8%), ripple2+ 15% (from 5%), escalate 50% (from 17%).
The early-stop rule fired after step 70: two checks in a row without beating 56%. Best checkpoint is step 50.
Training reward stayed around 0.40-0.53 per step as the curriculum moved to harder tasks; no answers were cut off at 8,192 tokens after step 30.
Spent: $158.58 in total on training (test10 + main), under the $200 cap. Final evaluation (cap $20) started on the step-50 checkpoint.

## Dec 28: final evaluation

`go.py final --live` on the step-50 checkpoint. 320 tasks from 16 unseen environments x 4 tries per model.
Strict success **15.2% -> 47.7%, +32.5 points [+28.1, +37.0]**. New domains +31.9, familiar +33.1. ripple1 +37.1, ripple2+ +13.3 (to 14.8%), escalate +28.7. All 16 environments improved.
Weakness: premature escalation rose from 11.9% to 21.4%.
Cost $8.20 (base $2.81, trained $5.39). Project total $168.10.

## Dec 29: follow-up, penalty for giving up (negative result)

Surya approved spending part of the remaining Tinker credit on one fix for premature escalation.
Change: training reward only (scores unchanged). Escalating when a repair exists now earns -0.25 instead of 0, so it ranks below a wrong repair attempt. Restarted from the step-50 checkpoint and replayed steps 51-65 on the same tasks as the main run (`runs/paid/esc`, cap $38).

| Steps 51-60 | Main run (no penalty) | With penalty |
|---|---|---|
| Mean training reward | 0.464 | 0.462 |
| Premature escalation in training | 22.3% | 24.8% |
| Dev strict | 56% (step 50) | 52% (step 55), 51% (step 60) |
| Dev premature escalation | 18.4% (step 50) | 18.4%, 19.7% |

The early-stop rule ended it after step 60. The penalty changed neither premature escalation nor the score, so the final evaluation was not run on it (it would have cost about $6 to confirm a null result). Step 50 of the main run stays the result.
Likely reason: in late steps most groups that mix escalations and repairs already rank escalation low, and 10 steps at this learning rate is too short to move a habit learned over 50. A stronger fix would need more steps, a larger penalty, or more repairable ripple 2+ tasks in the mix, where most premature escalations happen.
Spent: $22.71. Project total $190.81.

## Dec 30: larger-model reference and published raw answers

Surya OK'd spending a little of the remaining Tinker credit on a check worth having. Reviewers would ask how the trained 4B compares to a bigger model, so I ran the untrained Qwen3.6-35B-A3B on the same 320 evaluation tasks x 4 tries (same prompt, 8,192 tokens per turn, cap $15; `runs/paid/final/big35b`). A 2-attempt smoke test came first. Prices were rechecked on the Tinker pricing page and match `ripple/rollout.py`.

| | 4B untrained | 35B untrained | 4B trained |
|---|---|---|---|
| Strict | 15.2% | 31.6% | 47.7% |
| ripple 2+ | 1.6% | 12.5% | 14.8% |
| Premature escalation | 11.9% | 10.2% | 21.4% |

Trained 4B vs untrained 35B: **+16.0 points [+11.9, +19.8]**, ahead on 15 of 16 environments. Tied on ripple 2+.
I also published every final answer (`runs/paid/final/*/attempts.jsonl.gz`, 17 MB) and added `scripts/verify_final.py`, which regrades all 3,840 and recomputes the gains: 0 mismatches.
Spent: $5.32. Project total $196.13.

## Dec 30 to Jan 2: submission check

I checked the report against the pilot's list of required sections and rebuilt it in that order. It gained an abstract, related work, a market estimate, task-design reasoning, the production process, a reproducibility table, a reflection, resources, tools and a system diagram. The deep dive moved to a real training task (`train-staff-rest-out1-4383c48a`, its group of 8 at step 3). The earlier example had been a go/no-go task, never trained on. I fixed one wrong claim in `docs/examples.md`. The two deep-dive attempts are now published verbatim (`docs/deepdive_traces.md`, report appendix E), with the whole group of 8 in `runs/paid/main/deepdive_step3_group.jsonl`, so every annotated step can be checked against the raw text.
The step-50 adapter was exported from Tinker (PEFT LoRA, 292 MB). It is published with all 800 tasks in Harbor format as release `v1.0`. The 220 tests pass.
Spent: the export's temporary session only (under $0.01 by the pricing page). Project total $196.13.
