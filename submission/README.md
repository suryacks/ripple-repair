# Submission package: Ripple Repair (AI Research Pilot, Capabilities track)

Due January 10, 2027.

| Deliverable | Where |
|---|---|
| Report, with every required section | `REPORT.pdf` (source `docs/REPORT.md`) |
| Logbook, as a separate PDF | `LOGBOOK.pdf` (source `LOGBOOK.md`) |
| 20+ environments in Harbor format | 28 environments (12 training, 16 evaluation), 800 tasks: https://github.com/suryacks/ripple-repair/releases/download/v1.0/ripple-repair-tasks.zip; one example per environment in `harbor/` |
| Public GitHub repository, reproducible | https://github.com/suryacks/ripple-repair (MIT); version submitted: tag `v1.0` |
| Post-trained model snapshot | https://github.com/suryacks/ripple-repair/releases/download/v1.0/ripple-repair-step50-lora.tar (LoRA adapter, step 50, PEFT format) |

**Headline:** Qwen3.5-4B, GRPO on Tinker (LoRA rank 32). Strict success on 16 unseen environments rose from 15.2% to 47.7%, +32.5 points (95% interval +28.1 to +37.0, resampling environments). The trained 4B also beats the untrained Qwen3.6-35B-A3B by +16.0 points. Total cost $196.13.

Rebuild the PDFs with `scripts/md2html.py` and headless Chrome (usage in the script).
