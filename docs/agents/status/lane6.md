# Lane 6 status

Updated 17:19 Sydney, 19 Dec.

- **Done:**
  - Phase A: `scripts/codex_arm.py`, `scripts/score_arm.py`, `scripts/arms_table.py`, `tests/test_score_arm.py`. Task text frozen (template SHA-256 `6fcced8f349773a7…`). Settings: `codex-cli 0.179.0`, `gpt-6.3-astra`, effort `max`, read-only sandbox, network off.
  - Arm D on the 12 priority eval applications, deep corpus (SHA-256 `947997927b8c8963…` checked): 12 of 12 valid answers, no retries, no void runs, 16:46 to 17:16. `results/2026-12-19/D-eval.json` pushed alone in 5930691 for lane 1's stage 2: `python -m obf.requote --from results/2026-12-19/D-eval.json --condition D`.
  - `arms_table.py` no longer leads with examiner-reference matches; it points to `blocking.md` for the score (7a1ff47).
- **Doing now:** arm D on the other 13 eval applications, started 17:16, expected done about 17:45 to 17:50. Then the audit and an updated `D-eval.json` with all 25, if before about 18:00.
- **Blocked on:** nothing. Arm C is skipped unless D finishes early.
