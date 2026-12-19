# Pairs that block the claim, interim

Read in Colab at 05:40 UTC, 19 Dec 2026, from `runs/eval/*.requote.json`. Interim: the pairs-only
run is still going (9 of 25 through the whole-corpus request, 6 through the check). Not for the
README, post or video. The final table replaces this as `blocking.md`.

A pair blocks when the stage 2 check (`python -m obf.requote`, the two patents read in full) returns
a quote for every claim element and every quote matches the patent text exactly. Failed stage 2
calls are left out. Each row compares a Savant route with the retriever route (arm B) and the
examiner's own pair (O) on the same applications, first 3 pairs per application.

| Savant route | File | Apps | Savant: blocking / checked | Apps with a blocking pair | Retriever: blocking / checked | Apps | Examiner pair blocks |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Pairs only, up to 30 (PP) | `PP-pairs.requote.json` | 6 | 8 / 15 | 5 | 5 / 16 | 3 | 2 of 6 |
| One request: pick, map, quote (arm A) | `A-interim.requote.json` | 11 | 7 / 20 | 5 | 10 / 26 | 6 | 3 of 11 |
| Ranked list of 40 plus 3 pairs (P) | `P-pairs.requote.json` | 5 | 1 / 12 | 1 | 4 / 13 | 2 | 1 of 5 |
| Pick 40, then the short request on them (S) | `S-pairs.requote.json` | 5 | 1 / 9 | 1 | 4 / 13 | 2 | 1 of 5 |

All 25, arm B: 20 of 64 pairs block, 12 applications have a blocking pair. All 25, examiner pairs:
5 of 25 block.

## Pairs only, first 10 pairs per application

6 applications: 36 pairs checked, 15 block, 5 applications have a blocking pair. One application
(13275027) returned no pairs.

| Application | Pairs returned | Checked | Block |
| --- | --- | --- | --- |
| 13027304 | 7 | 7 | 4 |
| 13091343 | 3 | 3 | 1 |
| 13275027 | 0 | 0 | 0 |
| 13330607 | 7 | 6 | 2 |
| 13444483 | 29 | 10 | 3 |
| 13474492 | 12 | 10 | 5 |

## Blocking pairs outside the retriever's 40

Of the 15 pairs-only blocking pairs, against the 40 patents arm B's embedding retriever returned
for the same application (`retrieved` in `B-eval.json`):

| Both patents in the 40 | One patent outside | Both outside |
| --- | --- | --- |
| 3 | 3 | 9 |

## Blocking pairs that survive a split

`python scripts/split_check.py --arm PP runs/eval/PP-pairs.requote.json`. Corpus sorted by patent
number and cut into consecutive pieces; a pair survives when both patents fall in one piece.

| Patents per piece | Pieces | Blocking pairs in one piece | Applications keeping a blocking pair |
| --- | --- | --- | --- |
| 40 | 30 | 1/15 | 1/5 |
| 120 | 10 | 4/15 | 3/5 |
| 300 | 4 | 5/15 | 2/5 |
| 600 | 2 | 8/15 | 3/5 |
| 1,199 | 1 | 15/15 | 5/5 |

## Notes

- Arm B's request asks for up to 3 pairs, so the first-3 row is the like-for-like comparison. The
  first-10 section shows what a longer answer adds.
- "Outside the 40" is measured against this repo's retriever (bge-small over title, abstract and
  the first 1,500 characters of claims). A stronger retriever would bring some of those inside.
- For P and PP the claim elements come from arm B's stage 1 for the same application. A, B and S
  use the elements their own stage 1 wrote. O uses arm B's.
- Arm A's file covers the 12 applications finished before the one-shot run was stopped; 11 had a
  pair that could be checked.
- One stage 2 call failed with an unusable answer (`Q-A-13027304-r3`, P route) and is not counted.
- Whole-corpus calls, deep corpus, cached prefix, about 3,837,000 input tokens each. Pairs only:
  110 to 347 s for the first three.
