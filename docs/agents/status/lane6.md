# Lane 6 status

Updated 17:58 Sydney, 19 Dec.

- **Done:**
  - Phase A: `scripts/codex_arm.py`, `scripts/score_arm.py`, `scripts/arms_table.py`, `tests/test_score_arm.py`. Task text frozen (template SHA-256 `6fcced8f349773a7…`). Settings: `codex-cli 0.179.0`, `gpt-6.3-astra`, effort `max`, read-only sandbox, network off.
  - Arm D (agent, corpus as 1,199 files), all 25 eval applications, deep corpus (SHA-256 `947997927b8c8963…` checked): 25 of 25 valid answers, no retries, no void runs, 16:46 to 17:42. `results/2026-12-19/D-eval.json` (cda2b6c; the first 12 were pushed alone in 5930691).
  - Arm C (model given the deep B-eval.json's 40, told not to run commands), the 12 priority applications: 12 of 12 valid answers, no commands run, no retries, no void runs, 17:44 to 17:55. `results/2026-12-19/C-eval.json` (750de41).
  - `results/2026-12-19/arms.md` (309da5f): run facts for A, B, C and D on the 12 shared applications. The score is `blocks.md`.
  - Stage 2 for lane 1: `python -m obf.requote --from results/2026-12-19/D-eval.json --condition D` and the same with `C-eval.json --condition C`.
- **Doing now:** nothing. Arm C was not run on the other 13.
- **Blocked on:** nothing. Once P and S cover the 12, `arms.md` can be regenerated with all arms: `python scripts/arms_table.py --file A=results/2026-12-19/A-interim.json --common`.
