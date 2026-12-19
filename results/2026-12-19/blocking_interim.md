# Pairs that block the claim, interim

Read in Colab at 05:22 UTC, 19 Dec 2026, from `runs/eval/*.requote.json`. Interim: the pairs-only
run is still going. Not for the README, post or video until the final file replaces it.

A pair blocks when the stage 2 check (`python -m obf.requote`, the two patents read in full) returns
a quote for every claim element and every quote matches the patent text exactly. Failed stage 2
calls are left out. Each row compares a Savant route with the retriever route (arm B) and the
examiner's own pair (O) on the same applications, first 3 pairs per application.

| Savant route | File | Apps | Savant: blocking / checked | Apps with a blocking pair | Retriever: blocking / checked | Apps | Examiner pair blocks |
| --- | --- | --- | --- | --- | --- | --- | --- |
| One request: pick, map, quote (arm A) | `A-interim.requote.json` | 11 | 7 / 20 | 5 | 10 / 26 | 6 | 3 of 11 |
| Pairs only, up to 30 (PP) | `PP-pairs.requote.json` | 2 | 3 / 6 | 2 | 3 / 4 | 1 | 1 of 2 |
| Ranked list of 40 plus 3 pairs (P) | `P-pairs.requote.json` | 5 | 1 / 12 | 1 | 4 / 13 | 2 | 1 of 5 |
| Pick 40, then the short request on them (S) | `S-pairs.requote.json` | 5 | 1 / 9 | 1 | 4 / 13 | 2 | 1 of 5 |

Claim elements found, same rows: A 92 of 133 (B 142 of 187, O 59 of 75); PP 30 of 36 (B 22 of 22,
O 12 of 12); P 63 of 100 (B 89 of 106, O 32 of 40); S 37 of 55 (B 89 of 106, O 32 of 40).

Pairs only, first 10 pairs per application: 5 of 10 block, on 2 applications. A third application
(13275027) returned no pairs. All 25, arm B: 20 of 64 pairs block, 12 applications have a blocking
pair. All 25, examiner pairs: 5 of 25 block.

## Notes

- Arm A's file covers the 12 applications finished before the one-shot run was stopped; 11 had a
  pair that could be checked.
- For P and PP the claim elements come from arm B's stage 1 for the same application. A, B and S
  use the elements their own stage 1 wrote. O uses arm B's.
- One stage 2 call failed with an unusable answer (`Q-A-13027304-r3`, P route) and is not counted.
- Whole-corpus pick calls, deep corpus, cached prefix: ranked list 82 to 254 s, pairs only 110 to
  347 s, about 3,837,000 input tokens each.
