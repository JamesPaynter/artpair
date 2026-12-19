# Lane 6 status

Updated 15:57 Sydney, 19 Dec.

- **Done (phase A):** `scripts/codex_arm.py`, `scripts/score_arm.py`, `scripts/arms_table.py` (columns A, B, P, S, C, D when their files exist; `--file ARM=PATH`, `--common`), `tests/test_score_arm.py` (21 offline tests with a fake `codex` executable, no Codex calls); `make test` passes.
  - Settings: `codex-cli 0.179.0`, model `gpt-6.3-astra`, reasoning effort `max`. `max` is the highest effort the API accepts (it lists none, minimal, low, medium, high, xhigh, max). The CLI's `ultra` and `persistent` are modes on top of it that add subagents or long runs, so they are not used. Read-only sandbox, network off, `--ephemeral`, `--ignore-user-config`, `--ignore-rules`, `--no-subagents`, web search, apps, plugins, memories and hooks off, output constrained by `--output-schema` (obf.savant.SCHEMA).
  - Format check: two `tune` applications, arm D, shallow shipped corpus. Both wrote a valid `answer.json`: 13529454 in 587 s (3 pairs, every quote verified) and 13705720 in 111 s (no pair: it decided no eligible pair disclosed every element). No path outside the folder in either log, no key-like strings. The scores were deleted and nothing went to `results/`.
  - Task text frozen. Template SHA-256 `6fcced8f349773a7…` (obf.savant.TASK, the two replacements and the one added line).
- **Doing now:** waiting for the deep corpus. Then arm D on the 12 priority eval applications, then the other 13.
- **Blocked on:** `corpus_deep.txt` (SHA-256 `947997927b8c8963b04b3891398255f7a9ff4c2aeb468272140236897be3b7dd`) from Drive; `B-eval.json` from the same folder for arm C.
