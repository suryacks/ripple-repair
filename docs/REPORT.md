# Ripple Repair: teaching a small model to repair a plan when the obvious fix fails

**Status: complete (Jan 2, 2027).** Code, tasks, logbook and results: https://github.com/suryacks/ripple-repair (MIT). Permalinks for the model, the task zip and the code are in the appendix.

## 1. Abstract

When one person or machine drops out of a plan, the obvious replacement often breaks another rule. We post-trained Qwen3.5-4B with GRPO (LoRA rank 32, on Tinker) to find the smallest chain of changes that repairs the plan, or, when no repair exists, to name the one rule a manager must waive. Tasks are generated from seeds, and an exact solver proves every answer, so grading uses no AI judge. We built 12 training and 16 evaluation environments in Harbor format (800 tasks); the evaluation uses rule packs never seen in training, and 8 of its environments use two domains training never sees.

| | Untrained | Trained | Gain |
|---|---|---|---|
| Strict success, 16 unseen environments | 15.2% | 47.7% | **+32.5 points** [+28.1, +37.0] |
| One knock-on change needed (ripple 1) | 8.7% | 45.8% | +37.1 [+30.1, +43.8] |
| Two or more knock-on changes (ripple 2+) | 1.6% | 14.8% | +13.3 [+7.8, +19.1] |
| Name the rule to waive (escalate) | 13.4% | 42.2% | +28.7 [+23.8, +34.7] |

320 tasks x 4 tries per model; 95% intervals resample the 16 environments. The gain is far above the 5-point target and statistically significant. Best checkpoint: step 50 of 75 (early stop). For scale, the untrained **Qwen3.6-35B-A3B** (about 9 times the parameters, 3B active per token) scores 31.6% on the same tasks; the trained 4B beats it by **+16.0 points [+11.9, +19.8]** and does better on 15 of the 16 environments. The main weakness: the trained model gives up on repairable plans more often (21.4% of attempts, against 11.9% before). Total spend $196.13. Anyone can regrade all 3,840 final answers with `python scripts/verify_final.py`.

![Strict success by task type for the untrained 4B, the untrained 35B and the trained 4B](figures/final.svg)

## 2. The capability and the model

**Capability: minimal plan repair under written rules.** The model gets a plan (a staff roster, technician visits, production runs, deliveries, equipment bookings or supplier orders), one disruption, and four lookup tools that return the people, the rules, the commitments and the calendar. It must submit once:

- **a repair**: the fewest changes that make every rule hold again. When nobody free can take a broken slot, this needs a chain: move someone in and have another person take over the slot they leave (a "knock-on" change, or "ripple"); or
- **an escalation**: when the solver proves no repair exists, the single negotiable rule (a day off, a shift cap or a commitment) whose waiver would make a repair possible.

This is the step dispatchers and shift managers do by hand many times a week. A solver does it well when the rules are clean data, but real rules live in notes, emails and policy text, and they change ("Quinn's Wednesday is off after all"). The capability is reading those rules, searching for the smallest fix, and knowing when to stop and ask.

| Task property | Value |
|---|---|
| Reward | 1.0 for a proven minimum repair or a working exception; 0.3 for a valid repair with extra changes; 0 otherwise. The headline counts only scores of 1 ("strict success") |
| Task kinds in every set | 20% no ripple, 35% ripple 1, 20% ripple 2 or more, 25% escalate |
| Twins | each escalation task has a partner built from the same plan in which a different rule is waived and a repair exists, so wording cannot give the answer away |
| Two versions | tables, or dated written notes in which a later note corrects an earlier one; every task is chosen so that believing the old note changes the answer |

**Model: Qwen3.5-4B**, trained with a LoRA adapter on Tinker, with thinking turned off (it reasons in plain text before its tool call). Reasons: the pilot suggests a 4B model; it is cheap enough to run several training and evaluation iterations within the budget; its baseline here is low but not zero (15.5% on 50 fresh tasks), which GRPO needs, because a task where all 8 attempts score the same gives no signal; and a small model is what a scheduling vendor could afford to run on every disruption.

## 3. Related work

**Academic.** We searched arXiv, GitHub, Hugging Face and the public environment hubs (Dec 18 and again Dec 27). We found no prior work that trains a language model with RL to repair a plan with the fewest changes, or to name the rule to waive when no repair exists.

- *Closest RL work.* PEARL ([arXiv 2601.11957](https://arxiv.org/abs/2601.11957)) trains Qwen3-4B with GRPO on personal calendar conflicts (error rate 0.45 to 0.12), but has no minimal-change goal and no rule to waive. CAP-GRPO ([anonymous repository](https://github.com/reviewer-blind-code/cap-grpo)) uses GRPO with a schedule checker audited against CP-SAT, but builds job-shop schedules from scratch. A CP-SAT-verified study of 2-3B models on project scheduling ([arXiv 2604.17573](https://arxiv.org/html/2604.17573)) found default GRPO-LoRA gave mixed results (-10.0 to +8.5 points) and blamed sparse binary reward; our reward and curriculum were designed with this in mind. "LLMs as end-to-end CO solvers" ([arXiv 2509.16865](https://arxiv.org/html/2509.16865v1)) raised routing feasibility with RL while the optimality gap got worse, which is why our reward pays fully only for the proven minimum.
- *Repair and minimal edits.* DScheLLM ([arXiv 2601.09100](https://arxiv.org/abs/2601.09100)) reschedules job shops after disruptions with supervised fine-tuning, not RL. "Replan, Repair, or Edit?" ([arXiv 2609.19654](https://arxiv.org/html/2609.19654)) compares itinerary repair methods without training, and shows repair keeps far more of a plan (about 1 edit and 92% of slots kept, against 6.6 edits for full replanning). PRepair ([arXiv 2604.05963](https://arxiv.org/pdf/2604.05963)) applies an edit-aware GRPO reward to minimal code fixes, the same idea in another domain. Minimal-change rerostering and schedule repair have a long history in operations research without language models ([KU Leuven nurse rerostering](https://lirias.kuleuven.be/server/api/core/bitstreams/76a7f692-8287-4a5e-90a8-0eaa186ec70e/content); [Planning with Minimal Disruption, arXiv 2508.15358](https://arxiv.org/abs/2508.15358)).
- *Knowing when no answer exists.* UnsolvableRL ([arXiv 2512.01661](https://arxiv.org/abs/2512.01661)) trains Qwen3-4B to detect unsolvable puzzles (38.8% to 87.5%) but does not say what would make them solvable. It also shows both failure directions: penalising false "unsolvable" claims without unsolvable data destroyed detection, and BAGEN ([arXiv 2606.00198](https://arxiv.org/html/2606.00198)) saw RL collapse to "impossible" for everything. Our twins and the 25% escalation share are the guard against both.
- *Benchmarks.* SCHEDBench ([arXiv 2608.00991](https://arxiv.org/pdf/2608.00991)) and ConstraintBench ([arXiv 2602.22465](https://arxiv.org/pdf/2602.22465)) show language models are weak at producing feasible schedules directly (frontier models at best 65% feasible on ConstraintBench), and both generate instances from seeds with a solver-checked reference, as we do. PlanningBench ([arXiv 2605.20873](https://arxiv.org/html/2605.20873)) trains a 30B model with GRPO on planning but grades with a language-model judge. REALM-Bench ([arXiv 2502.18836](https://arxiv.org/abs/2502.18836)) includes disruption replanning as an evaluation only.

**Commercial.** Scheduling vendors are adding language-model agents to rescheduling: Salesforce ([Agentforce for Field Service, April 2025](https://www.salesforce.com/news/stories/agentforce-for-field-service-announcement/)), Microsoft ([Dynamics 365 Field Service Scheduling Operations Agent](https://learn.microsoft.com/en-us/dynamics365/release-plan/2024wave2/service/dynamics365-field-service/optimize-schedules-scheduling-operations-agent)), Workday ([Workforce Management Agent](https://www.workday.com/en-us/ai-agents/hr/workforce-management.html)), UKG ([June 2026](https://www.businesswire.com/news/home/20260608440470/en/)) and Kinaxis ([Maestro Agents, October 2025](https://www.businesswire.com/news/home/20251017746583/en/)). They wrap agents around existing solvers and keep a person approving each change; Salesforce says its agent uses deterministic scripts on top of the optimizer so it is "not relying on an LLM to guess". None says it trains a model to make the fewest changes or to name the rule to waive. NVIDIA's NeMo Gym publishes an RL environment for office tasks graded on final state ([docs](https://docs.nvidia.com/nemo/gym/main/training-tutorials/nemo-rl-grpo/about-workplace-assistant.md)), the closest public environment in spirit. Sources and search notes: `research_notes/market_and_novelty_dec27.md`.

## 4. Market: TAM, SAM, SOM

Suppose the trained model were sold through an API that scheduling software calls whenever a plan breaks.

| | Size | How it is estimated |
|---|---|---|
| **TAM**: software that plans and replans this work | **about $17-25B a year** (2025) | Field service management $5.9B ([Verdantix](https://www.verdantix.com/insights/report/market-size-and-forecast--field-service-management-software-2025-2031-global), forecast $11.3B by 2031) + workforce management $5-10B + route planning $6-8B + production scheduling about $1B. The last three come only from commercial report publishers whose estimates disagree by up to 2x |
| **SAM**: the part spent on handling disruptions with AI, which an API could serve | **about $0.9-2.5B a year** | Assumption: 5-10% of that software spend goes to automated rescheduling features, the features the vendors above are now building |
| **SOM**: what a small API supplier could win in about 3 years | **about $2-20M a year** | Bottom-up floor: about 3.2% of US full-time workers are absent in an average week ([BLS, table 47](https://www.bls.gov/cps/cpsaat47.htm)); with about 130 million full-time workers that is about 4 million absences a week, or 200 million a year. If 10% of those hit a software-scheduled plan routed to the API at $0.10 per repair, that is $2M a year from US staff absences alone. The top of the range is 1% of SAM, adding machine downtime, deliveries and other countries |

Unit cost supports the price: one trained repair cost about $0.004 in Tinker sampling (section 14). The SAM share and the routing share are assumptions, not measurements; we found no reliable figure for the cost of one reschedule. Disruptions are frequent: the BLS rate means about one absence a week on a roster of 30, and Siemens estimates unplanned machine downtime costs the 500 largest companies about $1.4 trillion a year ([Siemens, 2024](https://assets.new.siemens.com/siemens/assets/api/uuid:1b43afb5-2d07-47f7-9eb7-893fe7d0bc59/TCOD-2024_original.pdf); a maintenance vendor, so treat it as an upper bound).

## 5. Evaluation tasks: design and justification

An environment is a domain plus a rule pack: the general rule (no night then day shift; no two days in a row; no same shift type two days in a row), whether one pair must be kept apart, and the kind of disruption (one slot out, two slots out, or a lost skill such as night certification).

| Set | Environments | Tasks | Domains |
|---|---|---|---|
| Training | 12 | 480 | Staff rosters, field service, production lines, deliveries |
| Evaluation | 16 | 320 | The same four (8 environments, new rule packs), plus equipment bookings and supplier orders (8), which training never sees |
| Go/no-go | the 12 training ones | 50 | Fresh tasks, never shown to any model before the baseline |
| Development | the 12 training ones | 50 | Picks the checkpoint |
| Pilot | 1 | 50 | Used to tune the prompt, so excluded from every result |

**Why it measures the capability.**

1. *Exact answers.* Every task's minimum number of changes is proven by CP-SAT, and a separate search that shares no code with the solver agrees on every task in every set. Grading reads only the submitted answer, so there is no judge to fool.
2. *Transfer, not memory.* No evaluation rule pack appears in training. No task appears in two sets, compared by id, by world and by content without names. Half the evaluation is in two domains with their own words (equipment bookings, supplier orders). Training and evaluation share one underlying puzzle structure, so this tests transfer to new rules and words, not to a new kind of problem.
3. *All four skills, in fixed shares.* Each set has the same mix of no-ripple, ripple 1, ripple 2+ and escalation tasks, so a gain on one cannot hide a loss on another, and results are reported per kind.
4. *Shortcuts are capped.* Scripts that do not plan score at most about 25% (table below). Escalation twins share a plan, so "always escalate" gets at most half of each pair right.
5. *Reading, not just search.* In the written version a later note overrides an earlier one, and the task is chosen so that believing the stale note changes the answer.
6. *Frozen early.* The evaluation set was frozen on Dec 20 (commit `d967129`), before any paid run. No real model saw it until the final evaluation; earlier runs on it were rehearsals with a fake model. Every training decision (prompt, token limit, checkpoint, early stop) used the pilot, tune or development sets.

| Set | First-fit, all tasks | Best guessing script, escalations | First-fit then best guess, all tasks |
|---|---|---|---|
| *Cap* | *20%* | *20%* | |
| Training | 20.0% | 19.0% | 24.8% |
| Evaluation | 20.0% | 18.8% | 24.7% |
| Go/no-go | 20.0% | 17.4% | 24.2% |
| Development | 20.0% | 18.8% | 24.5% |

- **First-fit** puts the first acceptable candidate in each broken slot. By design it solves no task that needs a chain.
- **Guessing scripts:** 12 scripts that name a rule to waive without planning; the table shows the best one for each set. The caps hold for each whole set; one environment has only 5 escalations in evaluation, so its own rate can be higher.
- **Harbor in Docker:** one exported task per environment (28) ran in Docker. The reference answer scored 1.0 on every one, and doing nothing scored 0.
- **Cheating attempts:** the tests try resubmitting the broken plan, escalating every time, naming every rule, malformed and oversized answers, extra fields and second submissions. All score 0.

## 6. Training tasks: design and justification

Training uses 12 environments in four domains (480 tasks), with the same task kinds, twins and two versions as evaluation, but different rule packs. Why these tasks should improve the capability, apart from the evaluation:

- *The reward is the skill.* Full reward needs the proven minimum, so the model is pushed to search for chains rather than stop at the first valid plan, and to check every rule rather than guess. A valid but longer repair still earns 0.3, so partial progress is not wasted.
- *Every task can teach.* GRPO learns only from groups where attempts differ. The baseline (section 8) had both right and wrong attempts on 54% of tasks, and groups where all 8 attempts scored the same were dropped and replaced (up to 24 groups played to keep 16).
- *A curriculum from easy to hard.* Per 16 groups, ripple 0/1/2+/escalate go from 5/7/1/3 at the start to 3/7/2/4 at step 15 and 2/6/4/4 at step 38 of 75, so early steps teach the format and single fixes, and later steps teach chains and escalation.
- *Escalation is earned, not guessed.* Twins mean the same plan needs a repair in one task and a waiver in the other; the model must actually search to tell them apart. Escalating when a repair exists scores 0.
- *Variety the model must generalise over.* Four domains with their own words, three general rules, three disruption types, tables and written notes. The evaluation then removes the rule packs and adds two domains.

## 7. Task production process

![Pipeline: seeds to tasks, Harbor export, GRPO training on Tinker, and evaluation](figures/pipeline.svg)

All task types come from one generator (`ripple/tasks.py`, `ripple/world.py`, `ripple/envs.py`):

1. **World from a seed.** `random_world` draws a plan for an environment (5 or 6 people, 3 or 4 days, 2 or 3 slot types), the general rule, a keep-apart pair if the pack has one, shift caps, days off and commitments, using `random.Random("ripple-<env>-<seed>")`. The plan follows every rule.
2. **Disruption.** One or two slots become unavailable (sickness, a breakdown) or a person loses a skill (night certification). These rules can never be waived.
3. **One approved exception.** Every world has exactly one waived rule ("the manager already approved this"), drawn from the waivable kinds: day off, cap or commitment.
4. **Solve.** CP-SAT finds the minimum number of changes. If a repair exists, the task kind follows from how many changes go beyond the broken slots (ripple 0, 1, 2+). If not, the task is an escalation and the generator lists every single waiver that would make a repair possible; it keeps the world only if there are one or two, and only if waiving a *different* rule instead yields a repairable twin.
5. **Stale note.** For the written version the generator picks an outdated rule that a later note replaces, choosing one where believing the old note changes the answer (`pick_stale`).
6. **Render.** The same task is written as tables (structured) or as dated notes (written), with domain words (shifts, visits, runs, routes, bookings, orders).
7. **Check and split.** The independent search re-proves every answer; sets are filled to the fixed kind shares, deduplicated across sets, and written to `data/*.jsonl`. `ripple/harbor_export.py` writes each task as a Harbor folder (instruction, four lookup files, a grader under `tests/`, and a reference solution).

Every task, its proof and its split can be rebuilt from the seeds with `run_all.py`.

## 8. Baseline and go/no-go

**Free local trial, not a baseline.** A 4-bit copy of Qwen3.5-4B, one try on each pilot task: 18% right (95% interval 7.5-30%); no ripple 60%, ripple 1 5.6%, ripple 2+ 0%, escalate 16.7%. The prompt was tuned on these tasks, and they cover one environment, so this may be flattering.

**Tinker baseline (Dec 27, full precision, 8,192 tokens per turn):** 50 fresh tasks x 8 tries on the untrained Qwen3.5-4B. Rule set in advance: go if the average is 15-50% and at least half the tasks have both right and wrong attempts. **Verdict: GO.**

| Strict | Ripple 0 | Ripple 1 | Ripple 2+ | Escalate | Tables | Written | Mixed tasks |
|---|---|---|---|---|---|---|---|
| 15.5% [9.3, 21.6] | 37.5% | 11.8% | 2.5% | 13.5% | 18.0% | 13.0% | 54% |

Ripple 1 is well above zero, so training kept the planned curriculum. Malformed answers 6.5%; escalating when a repair exists 13.8% of tries. Cost $0.86.

## 9. Training setup

Enough to reproduce the step-50 checkpoint (`python go.py test10 --live`, then `python go.py main --live`; code in `ripple/train.py`):

| Setting | Value |
|---|---|
| Base model | `Qwen/Qwen3.5-4B` on Tinker (SDK 0.43.0, tinker-cookbook 0.5.9), renderer `qwen3_5_disable_thinking` |
| Adapter | LoRA rank 32 (attention, MLP and unembedding), training-client seed 1 |
| Algorithm | GRPO: advantage = reward minus the group mean, no critic, no KL term; Tinker's `cispo` loss |
| Optimizer | Adam, learning rate 4e-5, beta1 0.9, beta2 0.95, gradient clip 1.0 |
| Batch | 16 groups x 8 attempts per step; groups whose 8 rewards are all equal are dropped and replaced, up to 24 groups played |
| Sampling | temperature 1.0, up to 8,192 tokens per turn, at most 6 turns; a turn cut off at the limit gets one short "submit now" turn |
| Data order | `schedule(tasks, steps=75, max_groups=24, seed=1)`: each kind's tasks in a seeded shuffle, with the curriculum in section 6 |
| Checkpoints | every 10 steps, scored on the development set (50 tasks x 2 tries) |
| Early stop | after 2 checkpoints without beating the best, or if a checkpoint from step 20 on is less than 5 points above the untrained score |

The first 10 steps ran as `test10`, which its $20 cap stopped after step 9; `main` resumed from the step-9 checkpoint and stopped early after step 70, because steps 60 and 70 did not beat step 50.

![Development-set strict success by training step, rising from 21% to 56% at step 50](figures/dev.svg)

| Step | 0 | 9 | 10 | 20 | 30 | 40 | 50 | 60 | 70 |
|---|---|---|---|---|---|---|---|---|---|
| Dev strict (50 tasks x 2) | 21% | 37% | 35% | 42% | 47% | 54% | **56%** | 56% | 54% |

Training reward rose from 0.23 at step 1 to 0.40-0.53 and stayed there while the task mix got harder. 16 groups were kept in most steps (13 to 15 in the rest), out of up to 24 played. Answers grew from about 3.6k to 7k tokens; after step 30 no answer was cut off at 8,192 tokens. Steps cost $1.3 at first and about $2.3 later. Full per-step log: `runs/paid-main.log`. Figures are drawn from the stored results by `scripts/make_figures.py`.

## 10. Results

`go.py final`: the untrained model and the step-50 checkpoint, 320 tasks from 16 unseen environments, 4 tries each (1,280 attempts per model). Intervals are 95% and resample the 16 environments (`ripple/compare.py`). Source: `runs/paid/final/comparison.json`. The raw answers are in `runs/paid/final/*/attempts.jsonl.gz`; `scripts/verify_final.py` regrades every one and recomputes the gain.

| | Untrained | Trained | Gain |
|---|---|---|---|
| Overall | 15.2% | 47.7% | +32.5 [+28.1, +37.0] |
| Familiar domains (8 envs, new rule packs) | 15.5% | 48.6% | +33.1 [+26.6, +39.5] |
| New domains: booking, supply (8 envs) | 14.8% | 46.7% | +31.9 [+25.9, +38.0] |
| ripple 0 | 42.2% | 90.6% | +48.4 [+37.9, +59.0] |
| ripple 1 | 8.7% | 45.8% | +37.1 [+30.1, +43.8] |
| ripple 2+ | 1.6% | 14.8% | +13.3 [+7.8, +19.1] |
| escalate | 13.4% | 42.2% | +28.7 [+23.8, +34.7] |
| Tables | 16.1% | 48.8% | +32.7 [+26.5, +38.4] |
| Written notes | 14.2% | 46.6% | +32.3 [+26.8, +37.9] |

Every one of the 16 environments improved, by 18.8 to 46.2 points. The interval's lower end (+28.1) is far above +5 points, so the gain is above 5% under either reading of the target.

What this shows:

1. The gain is not only at ripple 0: the model learned chained repairs (ripple 1 up 37 points), so it is not just first-fit. Ripple 2+ improved but stays low at 14.8%.
2. New domains gain about as much as familiar ones, so the skill transfers beyond the training domains. Tables and written notes gain the same.
3. **Premature escalation rose from 11.9% to 21.4%**: the trained model gives up on a repairable plan more often. It learned that escalating is sometimes right and now overuses it. This is the main weakness. The trained model escalates on 33.0% of all attempts, against a true share of 25% (16.2% before training). The escalation gain is still not just escalating more: on true escalation tasks it names a rule that works in 62% of its escalations, against 46% before, and the chance of getting both twins right rose from 3.8% to 24.8%, which always escalating cannot do.
4. Checks on the result: all 2,560 final answers were regraded and every score matched. All 626 accepted minimum repairs were rechecked with the separate search in `ripple/world.py`, which shares no code with the CP-SAT solver, and none failed. The trained model did better than the untrained one on 219 of the 320 tasks and worse on 10.
5. Reference lines: the untrained model (15.2%) scores below first-fit (20.0%). The trained model (47.7%) is almost double the best script that does not plan, first-fit followed by the best guess at which rule to waive (24.7%). The solver scores 100% by construction.
6. **A larger model** (`runs/paid/final/big35b`, Dec 30): the untrained Qwen3.6-35B-A3B on the same 320 tasks x 4 tries, same prompt and 8,192-token limit. Source: `runs/paid/final/comparison_35b.json`.

| | 4B untrained | 35B untrained | 4B trained | Trained 4B vs 35B |
|---|---|---|---|---|
| Overall | 15.2% | 31.6% | 47.7% | +16.0 [+11.9, +19.8] |
| ripple 0 | 42.2% | 51.6% | 90.6% | +39.1 [+30.5, +47.7] |
| ripple 1 | 8.7% | 32.1% | 45.8% | +13.6 [+7.4, +20.1] |
| ripple 2+ | 1.6% | 12.5% | 14.8% | +2.3 [-3.5, +9.0] |
| escalate | 13.4% | 30.3% | 42.2% | +11.9 [+5.9, +17.5] |
| Premature escalation | 11.9% | 10.2% | 21.4% | |

The trained 4B is ahead on 15 of 16 environments (behind by 3.7 points on one field-service environment). Much of its lead is on ripple 0: 89 of the 35B's 124 misses there break a rule the lookups showed, and 20 are valid but not minimal, so it skips checks the trained model learned to do. On ripple 2+ the two are tied within noise. The 35B also gives up on repairable plans half as often, so the over-escalation in point 3 comes from training, not from the task. The 35B is not a frontier model; no closed model was run.

**Follow-up: a penalty for giving up (negative result).** Escalating when a repair exists earned 0, the same as a wrong repair attempt, so the model lost nothing by giving up. A follow-up run (`runs/paid/esc`) changed only the training reward for that case to -0.25 and replayed steps 51-65 from the step-50 checkpoint on the same tasks. Over steps 51-60, premature escalation in training was 24.8% against 22.3% without the penalty. On the development set it stayed at 18-20%, and strict success fell to 52% and 51%. The early-stop rule ended the run after step 60 ($22.71). Because the development set showed no change, the final evaluation was not run on it. Step 50 of the main run stays the result.

Appendix D shows one unseen evaluation task before and after training.

## 11. Deep dive: one training task

Task `train-staff-rest-out1-4383c48a`, from the training environment `train-staff-rest-out1` (staff rosters; after a night shift nobody works the next day unless it is another night; one person out for one day). Ripple 1, table version, in `data/train.jsonl`. The attempts below are the group of 8 that GRPO trained on at **training step 3**, when the model was still close to untrained (`runs/paid/main/rollouts.jsonl`): 5 were right and 3 escalated although a repair exists. The full Harbor folder is in the task zip (appendix A) under `ripple-repair-tasks/train/train-staff-rest-out1/`.

### Task description

The model sees a system prompt (the rules of the job, the tools, and "submit exactly once") and this message:

```
This week's roster:

day | day shift | night shift
Monday | Gia | Ana
Tuesday | Hugo | Dev
Wednesday | Finn | Dev
Thursday | Finn | Ana

Dev is sick on Wednesday and cannot work then. Repair the roster.
```

### Grading methodology

`ripple/grader.py` reads only the submission and the task file:

1. **Parse.** `submit_repair` needs a non-empty list of changes, each with exactly `day`, `shift` and `person`, naming real days, shifts and people, with no slot changed twice. Anything else scores 0 as malformed.
2. **Check every rule.** The changes are applied to the roster, and `violations` checks every active rule (the general rule, caps, days off, commitments, night certification, sickness, and one shift per person per day), ignoring only the approved exception. Any violation scores 0.
3. **Count changes.** A valid repair with exactly the solver's minimum (here 2) scores 1.0; more changes score 0.3. Fewer than the minimum cannot pass step 2, and the grader stops with an error if it ever does.
4. **Escalations.** `submit_escalation` scores 0 whenever a repair exists (as here). On escalation tasks it scores 1.0 only if the named rule is one of the waivers the solver proved would work.

In training, each attempt's advantage is its reward minus the group mean. This group's mean is 0.625, so the 5 right attempts get +0.375 and the 3 escalations get -0.625.

### Data and tools in the environment

The four lookup tools return the facts below, verbatim. Each one is needed: any of them can rule a person out, and the prompt tells the model to call all four.

| Tool | Returns | Why it is there |
|---|---|---|
| `people` | who can take night shifts, and each person's current shifts | Only Dev and Ana can take nights, so the broken night shift has two candidates |
| `rules` | the general rule, shift caps, and the approved exception | The caps make the one-change fix fail; the general rule limits who can move |
| `commitments` | shifts a person must take | Hugo must keep Tuesday day, so he cannot be moved |
| `calendar` | days off and sickness | Gia's and Hugo's days off; Ana's Wednesday off is waived; Dev is sick only on Wednesday |

```
people:      person | can take night shifts | shifts now
             Dev | yes | Tuesday night, Wednesday night
             Gia | no | Monday day
             Ana | yes | Monday night, Thursday night
             Finn | no | Wednesday day, Thursday day
             Hugo | no | Tuesday day
rules:       After a night shift, no person may work on the next day unless it is another night shift.
             max shifts this week: Dev 2, Gia 2, Ana 2, Finn 2, Hugo 1 (all in force)
             Approved exception: Ana's day off on Wednesday does not apply this week.
commitments: Hugo | Tuesday day | in force
calendar:    Gia | Tuesday, Wednesday, Thursday | day off
             Ana | Wednesday | day off | waived
             Hugo | Monday | day off
             Dev | Wednesday | sick
```

**The answer.** Wednesday night breaks. Only Dev and Ana can take nights: Dev is sick, and Ana is at her cap of 2 (Monday and Thursday nights). The minimum repair is a chain of 2 changes: Ana takes Wednesday night (her Wednesday day off is waived), and Dev, who now has only Tuesday night, takes the Thursday night Ana leaves. Nobody works a day shift after a night. CP-SAT and the separate search both prove 2 is the minimum.

### Golden trajectory (reward 1.0, 3,966 output tokens)

Checked step by step against the lookup outputs above and the solver's answer.

| # | Step | Content |
|---|---|---|
| 1 | Tool calls | `people`, `rules`, `commitments`, `calendar`, all in the first turn |
| 2 | Tool results | the four outputs above |
| 3 | Reasoning | Finds the broken slot: Wednesday night, because Dev is sick |
| 4 | Reasoning | Checks each person for Wednesday night: Finn, Gia and Hugo cannot take nights; Hugo is also at his cap of 1; Ana can, but she has 2 shifts, her limit; Dev is sick |
| 5 | Reasoning | Considers moving Ana from Thursday night to Wednesday night, which keeps her at 2 but uncovers Thursday night |
| 6 | Reasoning (detour) | Briefly concludes that nobody can take Thursday night, and that the situation "seems like an impossible situation without waiving a rule" |
| 7 | Reasoning (the key step) | "Dev is sick on Wednesday, not Thursday. So Dev can work Thursday night!" Dev keeps Tuesday night and takes Thursday night: 2 shifts, his cap |
| 8 | Reasoning | Checks the new roster: Ana Monday and Wednesday nights (2 of 2), Dev Tuesday and Thursday nights (2 of 2); the night rule for every person and the next day; Hugo's commitment; that Ana's Wednesday off is waived |
| 9 | Reasoning | Counts 2 changes and checks that no single change works |
| 10 | Tool call | `submit_repair` with `[{"day": "Wednesday", "shift": "night", "person": "Ana"}, {"day": "Thursday", "shift": "night", "person": "Dev"}]` |

What made it work: it treated the sick person as available on the other days, and recounted his shifts without the one he can no longer take. That is the step a chain needs.

### Failure trajectory and analysis (reward 0, 912 output tokens)

The shortest of the three escalations in the same group.

| # | Step | Content | Error |
|---|---|---|---|
| 1 | Tool calls | all four lookups | |
| 2 | Reasoning | Finds the broken slot (Wednesday night) and that only Dev and Ana can take nights | |
| 3 | Reasoning | Ana has 2 shifts, her limit, so she cannot add Wednesday night: "no one can cover Wednesday night!" | Correct as far as it goes, but this is only the one-step search |
| 4 | Reasoning | Starts a chain search: free Ana by having Dev take one of her nights | The right idea |
| 5 | Reasoning | "Dev has Tuesday night and Wednesday night. That's 2 shifts, which is his max. So Dev cannot take an additional shift." | **The decisive error**: it counts the Wednesday night Dev can no longer work. Without it Dev has 1 shift and room for Thursday night |
| 6 | Reasoning | "Maybe the solution is to waive the shift cap for Ana? Or waive Dev's shift cap?" | Gives up on the chain after one wrong count |
| 7 | Tool call | `submit_escalation` with `{"rule": "shift_cap", "person": "Ana"}` | A repair exists, so any escalation scores 0 |

### Final scores

| Attempt | Parse | Rules | Changes vs minimum (2) | Score | Advantage in training |
|---|---|---|---|---|---|
| Golden | valid, 2 changes | no violation | 2 = 2 | **1.0** (strict success) | +0.375 |
| Failure | valid escalation | not checked | a repair exists (minimum 2) | **0** ("escalated although a repair exists") | -0.625 |

Of the other two escalations, one made the same miscount of Dev's shifts, and the other lost track of Ana's shifts while building the chain; both asked to waive Ana's cap. This pattern, a correct one-step search followed by a wrong or missing chain search, is what training targets: it pays only for a real chain, and only for a waiver when no repair exists. `docs/examples.md` annotates a second task from a training environment (a go/no-go task, never trained on) with one right attempt and two kinds of failure.

## 12. Reflection

**The choice of capability.**
- *Worked:* exact, cheap grading (a solver proof per task, no judge); a low but nonzero baseline (15%), so GRPO had signal from the first step; seeded generation gave as many tasks as we wanted with fixed difficulty shares; and the gain transferred to two unseen domains. Repair with the fewest changes plus "name the rule to waive" turned out to be new as an RL target.
- *Did not work as well:* the hardest part, chains of two or more knock-on changes, stayed at 14.8%. Training and evaluation share one puzzle structure, so the transfer test is to new rules and words, not a new kind of problem. Plans are small (5 or 6 people, 8 or 9 slots); with clean data a solver remains better, so the value is in reading rules written as notes.

**The choice of training and evaluation curriculums.**
- *Worked:* the easy-to-hard mix and dropping uniform groups kept 16 useful groups in most steps; twins and fixed kind shares prevented the collapse to "always impossible" reported in related work; the development set and early stop picked step 50 and stopped before overtraining; evaluation by rule packs and domains made the transfer claim testable.
- *Did not work:* escalating when a repair exists cost nothing relative to a wrong repair (both 0), and the model learned to over-escalate (21.4% of repairable attempts). Ripple 2+ was only 1 to 4 of 16 groups per step, too few to learn long chains. The development set came from the training environments, so with 100 attempts per check it could not separate steps 50 and 60.

**How it could have been better with the same budget and time.**
- Put the escalation penalty (or UnsolvableRL's asymmetric reward) in from step 0, rather than as a late follow-up; 10 steps at the end could not undo a habit learned over 50.
- Give ripple 2+ a larger share after step 30, and generate more repairable ripple 2+ tasks, where 105 of the 205 premature escalations happen.
- Use 4,096 tokens per turn after the model learned the format: answers doubled in length, and training cost $158.58 against an estimated $86. The saving would have paid for a second training seed, the one thing that would turn "one run" into a measured spread.
- Draw the development set from held-out rule packs, so checkpoint choice tracks transfer, not fit to training environments.

## 13. Limits

- Generated plans, not customer data. Small plans: 5 or 6 candidates and 8 or 9 slots.
- With clean data, a solver is better. The trained skill is working from rules written as notes.
- One model, one training seed. Intervals cover tasks and environments, not differences between training runs.
- The trained model gives up on repairable plans in 21.4% of attempts (11.9% untrained). A deployed version would need this fixed first; one reward penalty was tried and did not help.
- Long chains stay hard: 14.8% on ripple 2+, tied with the untrained 35B.
- Answers are long: a median of 8,292 tokens, against 1,220 untrained. That is fine for a planner that runs once per disruption, but it costs latency.
- The checkpoint was picked on a development set drawn from the training environments, with 100 attempts per check, so the choice between steps 50 and 60 (both 56%) is within noise.

## 14. Spend analysis

All spending was Tinker tokens, paid from the pilot's grant card ($225 of Tinker credit bought in two receipts, Dec 27 and Dec 28). Each run had a hard cap enforced in code (`ripple/cost.py`) from Tinker's published prices.

| Line item | Estimate | Hard cap | Actual |
|---|---|---|---|
| Baseline: 50 tasks x 8 tries | $1 | $5 | $0.86 |
| Training, steps 1-9 (`test10`, stopped by its $20 cap after step 9) | $12 | $20 | $17.69 |
| Training, steps 10-70 (`main`, stopped early) | $74 | $180 | $140.89 |
| Development check of the step-9 checkpoint | | | $0.46 |
| Final evaluation, both models (2 x 1,280 attempts) | $5 | $20 | $8.20 |
| Follow-up: penalty for giving up (steps 51-60) | | $38 | $22.71 |
| Reference: untrained Qwen3.6-35B-A3B on the final set (plus a 2-attempt test) | $8.40 | $15.50 | $5.32 |
| **Total** | **$100** | **$278** | **$196.13** |

Training in all cost $158.58 against one $200 cap shared by `test10` and `main`. One final-evaluation attempt cost about $0.002 untrained and $0.004 trained, because trained answers are longer. Local work (task generation, the solver, tests, the 4-bit trial on a home GPU, Docker checks) cost nothing. Checkpoint storage on Tinker is not billed by token and is not included.

Caps were raised on Dec 28 with Surya's OK after answers grew longer during training. Estimates use the token counts of the Dec 27 local trial at 8,192 tokens per turn (5,238 in, 3,114 out per attempt) and December prices without caching. At 4,096 tokens the total would have been about $67; see section 5 of the logbook for why the larger limit was chosen.

## 15. Resources referenced

Besides the pilot's own materials:

| Resource | How we used it |
|---|---|
| [Tinker docs](https://tinker-docs.thinkingmachines.ai/) and [pricing](https://thinkingmachines.ai/tinker/pricing/) | Training and sampling API, LoRA settings, the CISPO loss, and prices for the spend caps |
| [tinker-cookbook](https://github.com/thinking-machines-lab/tinker-cookbook) | The Qwen3.5 chat renderer and tokenizer helpers, so sampling and training see the same tokens |
| [Harbor framework](https://harborframework.com/) | The task folder format and the Docker runner used to check all 28 exported environments |
| [OR-Tools CP-SAT docs](https://developers.google.com/optimization/cp/cp_solver) | The solver that proves every minimum repair and every working waiver |
| GRPO ([DeepSeekMath, arXiv 2402.03300](https://arxiv.org/abs/2402.03300)) | The group-relative advantage used in training |
| Papers in section 3 | Novelty check, baseline expectations, and reward design (UnsolvableRL and BAGEN for escalation, the CP-SAT scheduling study for sparse reward, PRepair for minimal edits) |
| SCHEDBench and ConstraintBench | The idea of seeded generation with solver-checked references, and expected weakness of small models |
| [BLS CPS table 47](https://www.bls.gov/cps/cpsaat47.htm), [Verdantix](https://www.verdantix.com/insights/report/market-size-and-forecast--field-service-management-software-2025-2031-global), [Siemens downtime report](https://assets.new.siemens.com/siemens/assets/api/uuid:1b43afb5-2d07-47f7-9eb7-893fe7d0bc59/TCOD-2024_original.pdf), market-report publishers | Market sizing in section 4 |
| Vendor announcements (Salesforce, Microsoft, Workday, UKG, Kinaxis) | The commercial landscape in section 3 |

## 16. Tools, services and libraries

| Tool | Use |
|---|---|
| Tinker (Thinking Machines) | Hosted LoRA training and sampling for every paid run |
| Python 3.11 | All code |
| OR-Tools 9.15 (CP-SAT) | Exact solver for minimum repairs and waivers |
| tinker 0.43.0, tinker-cookbook 0.5.9 | Training and sampling clients, Qwen3.5 renderer |
| transformers 5.27.1, tokenizers 0.23.3, torch 2.16.0 | Tokenizer loading for the renderer |
| pytest 9.2.0, pytest-xdist 3.9.0 | 220 tests (grader, generator, shortcuts, early stop, cost caps, Harbor export) |
| Harbor and Docker (in WSL) | Running the exported environments with the reference and empty answers |
| Ollama with a 4-bit Qwen3.5-4B | The free local trial on a home GPU |
| uv | Virtual environment and pinned installs |
| Git and GitHub | Version control and the public repository |
| Headless Chrome | Exporting the report and logbook to PDF |
| Claude Code (Anthropic) | AI coding assistant used throughout to write code, run checks and draft documents, under Surya's direction; the logbook records who did what |

## 17. Reproduce

`README.md` has the commands. `run_all.py` runs every free check (task rebuild, shortcut caps, tests, fake-model rehearsals). `go.py` runs the four paid stages with their caps. `scripts/verify_final.py` regrades the published final answers. `scripts/make_figures.py` redraws the figures.

## Appendix

### A. Permalinks

| Item | Link |
|---|---|
| Post-trained model (LoRA adapter, step 50; PEFT format, base `Qwen/Qwen3.5-4B`) | https://github.com/suryacks/ripple-repair/releases/download/v1.0/ripple-repair-step50-lora.tar (292 MB, SHA-256 `1878d44c4802db25aa73991aa4b59a835c369767f7edfdd951624bd5c0dbe03d`); release page https://github.com/suryacks/ripple-repair/releases/tag/v1.0; on Tinker as `tinker://ba4d26fc-461c-5daf-ae87-8c8c9518002c:train:0/sampler_weights/step050` |
| All tasks, training and evaluation (Harbor format, 800 tasks) | https://github.com/suryacks/ripple-repair/releases/download/v1.0/ripple-repair-tasks.zip (15.5 MB, SHA-256 `ac74cb492e3dfdd0e2a221cded933c7dbe0d28572eef5c9d18be6e0d43bec7fa`) |
| Code (public GitHub repository, at the submitted version) | https://github.com/suryacks/ripple-repair/tree/v1.0 |
| Logbook | `submission/LOGBOOK.pdf` in the repository, also submitted separately |

### B. Data of the sample task

All data in the deep-dive task fits on one page and is reproduced in section 11: the roster, the disruption, and the verbatim output of all four lookups. The same task as a Harbor folder is `ripple-repair-tasks/train/train-staff-rest-out1/train-staff-rest-out1-4383c48a/` in the task zip.

### C. Logbook

The daily logbook is `LOGBOOK.md` (PDF: `submission/LOGBOOK.pdf`).

### D. One unseen task, before and after training

From `go.py final` (Dec 28): task `eval-supply-rotate-apart-out1-5713b999`, a ripple 1 task from the supply domain, which the model never trained on. The untrained model got 0 of 4 tries right; the trained model got 3 of 4.

| Week | Dry order | Fresh order | Frozen order |
|---|---|---|---|
| Week 1 | Teak | Oak | Nutmeg |
| Week 2 | Hazel | Ginkgo | Birch |
| Week 3 | Teak | Hazel | Oak |

"Nutmeg's warehouse has flooded, so Nutmeg cannot deliver in Week 1. Repair the plan." The lookups add: no supplier does the same type of order two weeks in a row, and Teak and Birch never work the same week; monthly limits Oak, Teak and Hazel 2, Ginkgo, Birch and Nutmeg 1; Birch is contracted to take Week 2 frozen; Oak's Week 2 closure is waived.

Nobody can simply take Week 1 frozen (two orders in one week, or a limit). The minimum repairs are chains of 2: Hazel takes Week 1 frozen and Nutmeg takes Week 3 fresh, or Ginkgo takes Week 1 frozen and Nutmeg takes Week 2 fresh.

- **Untrained, 4 wrong.** It called the four lookups and submitted at once with almost no reasoning (109 to 174 tokens): two answers with 4 changes that break 3 and 5 rules, one that puts Nutmeg back on Week 1, and one change (Birch to Week 1 frozen) that breaks Birch's limit and contract. This was common: 620 of the untrained model's 1,280 final answers came in under 500 tokens, and only 14 of those were right.
- **Trained, 3 right.** It checks each supplier for Week 1 frozen, rules them out for the reasons above, sees that Nutmeg is free outside Week 1, and submits one of the two minimum chains.
- **Trained, 1 wrong.** It confused itself over whether a supplier can take two orders in one week, then escalated by asking to waive Nutmeg's flood, which can never be waived. This is the main remaining failure.

The trained model's reasoning still has stray words ("Heya", "Felicitous") and re-checks rules it already settled. More annotated attempts: `docs/examples.md`.
