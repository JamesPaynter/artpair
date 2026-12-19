# Codex agent (arm D) on all 25 claims

Read in Colab at 07:04 UTC, 19 Dec 2026, from `runs/eval/D-eval.requote.json`, written 07:02 UTC by
`python -m obf.requote --from results/2026-12-19/D-eval.json --condition D`. This replaces the
12-claim Codex table in `blocking.md`.

Codex: codex-cli 0.179.0, gpt-6.3-astra, effort max, a read-only folder holding the same 1,199
patents as files, no network. Same check as every other route. First 3 pairs per claim.

| Route | Blocking / checked | Claims with a blocking pair |
| --- | --- | --- |
| Codex agent, file search over the corpus (D) | 36 / 68 | 18 of 25 |
| Savant reads all 1,199, pairs only (PP) | 22 / 61 | 12 of 25 |
| Savant pairs only, first 10 pairs | 54 / 173 | 14 of 25 |
| Embedding retriever, then Savant on 40 (B) | 20 / 64 | 12 of 25 |
| The examiner's own pair (O) | 5 / 25 | 5 of 25 |

- 24 of the 25 Codex results had a pair that could be checked. 3 check calls failed and are not
  counted.
- Blocking pairs that contain one of the examiner's two patents for that claim: Codex 7 of 36.
- Model time per blocking pair, runs plus checks: Codex 8.7 minutes (12,864 s of runs and 5,965 s
  of checks over 36 blocking pairs). Savant pairs only: 7.8 minutes with 3 pairs checked, 5.9 with
  10.
- Check cost for the Codex pairs at Savant list price: $0.455. The Codex runs themselves were on a
  subscription.
