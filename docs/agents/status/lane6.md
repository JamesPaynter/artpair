# Lane 6 status

Updated 17:46 Sydney, 19 Dec.

- **Done:**
  - Phase A: `scripts/codex_arm.py`, `scripts/score_arm.py`, `scripts/arms_table.py`, `tests/test_score_arm.py`. Task text frozen (template SHA-256 `6fcced8f349773a7…`). Settings: `codex-cli 0.179.0`, `gpt-6.3-astra`, effort `max`, read-only sandbox, network off.
  - Arm D, all 25 eval applications, deep corpus (SHA-256 `947997927b8c8963…` checked): 25 of 25 valid answers, no retries, no void runs. The 12 priority applications ran 16:46 to 17:16 (5930691), the other 13 ran 17:16 to 17:42. `results/2026-12-19/D-eval.json` with all 25 is in cda2b6c. Stage 2: `python -m obf.requote --from results/2026-12-19/D-eval.json --condition D`.
  - `arms_table.py` points to `blocking.md` for the score and no longer leads with examiner-reference matches (7a1ff47).
- **Doing now:** arm C (gpt-6.3-astra on the deep B-eval.json's 40, told not to run commands) on the 12 priority applications, started 17:44, expected about 18:00 to 18:05. Then `results/2026-12-19/C-eval.json` alone, and `arms.md`.
- **Blocked on:** nothing.
