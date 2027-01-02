# Ripple Repair

When one person or machine drops out of a plan, the obvious replacement often breaks another rule. Ripple Repair post-trains Qwen3.5-4B with GRPO to find the smallest chain of changes that repairs the plan, or to name the one rule a manager would need to waive when no repair exists. Plans cover staff rosters, field service, production lines, deliveries, equipment bookings and supplier orders. An exact solver proves every answer, so grading needs no AI judge.

## Result

Strict success on 320 tasks from 16 evaluation environments the model never trained on, 4 tries per task:

| | Untrained | Trained (step 50) | Gain, 95% interval |
|---|---|---|---|
| All tasks | 15.2% | 47.7% | **+32.5 points** [+28.1, +37.0] |
| New domains (bookings, supplier orders) | 14.8% | 46.7% | +31.9 [+25.9, +38.0] |
| One knock-on change needed | 8.7% | 45.8% | +37.1 [+30.1, +43.8] |
| Two or more knock-on changes | 1.6% | 14.8% | +13.3 [+7.8, +19.1] |
| No repair exists: name the rule to waive | 13.4% | 42.2% | +28.7 [+23.8, +34.7] |

![Strict success by task type for the untrained 4B, the untrained 35B and the trained 4B](docs/figures/final.svg)

Intervals resample whole environments. Every one of the 16 environments improved. For scale: the untrained Qwen3.6-35B-A3B, about 9 times larger, scores 31.6%, so the trained 4B beats it by +16.0 points [+11.9, +19.8]. A script that takes the first acceptable replacement scores 20.0%, and the best script that does not plan scores 24.7%. The main weakness: the trained model gives up on repairable plans more often (21.4% of attempts, against 11.9% before). Training cost $158.58 on Tinker (LoRA rank 32, stopped early at step 70 of 75; step 50 picked on a separate development set). Total spend $196.13, including the 35B reference run ($5.32) and a follow-up run that tried to fix the giving-up habit and did not (see the report).

Trained adapter (LoRA, PEFT format) and all 800 tasks in Harbor format: [release v1.0](https://github.com/suryacks/ripple-repair/releases/tag/v1.0). Full write-up: [docs/REPORT.md](docs/REPORT.md) (PDF in `submission/`). Worked examples: [docs/examples.md](docs/examples.md). Design: [IDEA.md](IDEA.md). Daily log: [LOGBOOK.md](LOGBOOK.md).

## Run everything that is free

```
uv venv --python 3.11 .venv
uv pip install --python .venv -r requirements.txt
.venv/Scripts/python.exe run_all.py
```

`python scripts/verify_final.py` regrades every published final answer (untrained 4B, trained 4B, untrained 35B) and recomputes the headline gain, with no model calls.

`run_all.py` rebuilds the 50 pilot tasks from their seed, reports the shortcut scores, runs the tests, and dry-runs evaluation and training with a fake model. It spends nothing. On Linux or macOS the interpreter is `.venv/bin/python`.

## Layout

| Path | What it does |
|---|---|
| `ripple/envs.py` | The 12 training and 16 evaluation environments: domains, words, rule packs |
| `ripple/world.py` | Plan generator, exact CP-SAT solver, separate rule checker, separate search used to cross-check the solver |
| `ripple/tasks.py` | Turns a seed into tasks with proven answers; makes escalation twins |
| `ripple/tools.py` | Prompt, four lookup tools, and the table and written-note versions of the rules |
| `ripple/grader.py` | Scores a submission: 1.0, 0.3 or 0 |
| `ripple/shortcuts.py` | Scripts that avoid planning, used as reference scores |
| `ripple/build.py` | Builds balanced task sets and their reports |
| `ripple/rollout.py` | Runs a model on a task; fake, local and Tinker backends; spending cap |
| `ripple/evaluate.py`, `ripple/train.py`, `ripple/compare.py` | Evaluation, GRPO training, and base against trained |
| `ripple/harbor_export.py` | Writes tasks in Harbor format, one folder per environment |
| `ripple/cost.py` | Prices paid runs from measured token counts |
| `go.py` | The four paid stages, each with a hard cap |

| Set | Tasks | Environments | Used for |
|---|---|---|---|
| `data/train.jsonl` | 480 | 12 training | Training |
| `data/dev.jsonl` | 50 | 12 training | Picking the checkpoint |
| `data/gonogo.jsonl` | 50 | 12 training | The go/no-go baseline |
| `data/eval.jsonl` | 320 | 16 evaluation | Final result only |
| `data/pilot.jsonl` | 50 | 1 | Tuned the prompt; never report results on it |

Seed ranges never overlap, and the tests check that no task appears in two sets.

## Local trial (free)

`./run_local_trial.sh --tries 1 --out runs/local` runs a 4-bit Qwen3.5-4B on this machine's GPU through a private Ollama server. Label these numbers as a trial. They are not the Tinker baseline.

## Paid runs

```
python go.py baseline    # 50 fresh tasks x 8 tries      cap $5
python go.py test10      # training steps 1-10           cap $20
python go.py main        # the same run to step 75       cap $200, including test10
python go.py final       # both models on 320 x 4 tries  cap $20
```

Run as shown, each command only prints its plan. `--live` spends money and needs `TINKER_API_KEY`. `--fake` rehearses offline. Rerunning a stage resumes it and keeps counting toward the same cap. The caps cover sampling and training tokens, not checkpoint storage. Recheck the prices in `ripple/rollout.py` first.

## Harbor

```
.venv/Scripts/python.exe -m ripple.harbor_export --tasks data/eval.jsonl --per-env 1 --out harbor/eval
scripts/harbor_check.sh harbor/eval        # inside WSL or Linux, needs Docker and uv
```
