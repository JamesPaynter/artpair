# Pairs that block the claim, interim

Read in Colab at 06:18 UTC, 19 Dec 2026, from `runs/eval/*.requote.json`. Interim: the pairs-only
run is still going (18 of 25 through the whole-corpus request, 16 through the check). Not for the
README, post or video. The final table replaces this as `blocking.md`.

A pair blocks when the stage 2 check (`python -m obf.requote`, the two patents read in full) returns
a quote for every claim element and every quote matches the patent text exactly. Failed stage 2
calls are left out. Each row compares a Savant route with the retriever route (arm B) and the
examiner's own pair (O) on the same applications, first 3 pairs per application.

| Savant route | File | Apps | Savant: blocking / checked | Apps with a blocking pair | Retriever: blocking / checked | Apps | Examiner pair blocks |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Pairs only, up to 30 (PP) | `PP-pairs.requote.json` | 16 | 17 / 44 | 9 | 15 / 40 | 8 | 4 of 16 |
| One request: pick, map, quote (arm A) | `A-interim.requote.json` | 11 | 7 / 20 | 5 | 10 / 26 | 6 | 3 of 11 |
| Ranked list of 40 plus 3 pairs (P) | `P-pairs.requote.json` | 5 | 1 / 12 | 1 | 4 / 13 | 2 | 1 of 5 |
| Pick 40, then the short request on them (S) | `S-pairs.requote.json` | 5 | 1 / 9 | 1 | 4 / 13 | 2 | 1 of 5 |

All 25, arm B: 20 of 64 pairs block, 12 applications have a blocking pair. All 25, examiner pairs:
5 of 25 block.

## Pairs only, first 10 pairs per application

16 applications: 122 pairs checked, 44 block, 10 applications have a blocking pair. 3 stage 2 calls
failed and are not counted. One application (13275027) returned no pairs.

Per application, last four digits of the number: pairs returned, checked, blocking.

| App | Returned | Checked | Block | App | Returned | Checked | Block |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 7304 | 7 | 7 | 4 | 3001 | 4 | 4 | 0 |
| 1343 | 3 | 3 | 1 | 1462 | 8 | 8 | 0 |
| 5027 | 0 | 0 | 0 | 8464 | 22 | 10 | 0 |
| 0607 | 7 | 6 | 2 | 3238 | 17 | 9 | 9 |
| 4483 | 29 | 10 | 3 | 1776 | 16 | 10 | 0 |
| 4492 | 12 | 10 | 5 | 1445 | 22 | 10 | 6 |
| 0180 | 24 | 10 | 10 | 0812 | 13 | 10 | 0 |
| 7451 | 6 | 6 | 3 | 5829 | 11 | 9 | 1 |

## Blocking pairs outside the retriever's 40

Of the 44 pairs-only blocking pairs, against the 40 patents arm B's embedding retriever returned
for the same application (`retrieved` in `B-eval.json`):

| Both patents in the 40 | One patent outside | Both outside |
| --- | --- | --- |
| 7 | 19 | 18 |

## Blocking pairs that survive a split

`python scripts/split_check.py --arm PP runs/eval/PP-pairs.requote.json`. Corpus sorted by patent
number and cut into consecutive pieces; a pair survives when both patents fall in one piece.

| Patents per piece | Pieces | Blocking pairs in one piece | Applications keeping a blocking pair |
| --- | --- | --- | --- |
| 40 | 30 | 3/44 | 3/10 |
| 120 | 10 | 9/44 | 5/10 |
| 300 | 4 | 14/44 | 6/10 |
| 600 | 2 | 25/44 | 7/10 |
| 1,199 | 1 | 44/44 | 10/10 |

## Notes

- On the like-for-like row (first 3 pairs) the two routes are level at 16 applications: 17 of 44
  against 15 of 40. The difference is in how many blocking pairs come back and which patents they
  use.
- Arm B's request asks for up to 3 pairs. It was not asked for 10, so its count of blocking pairs
  is capped by the request, not only by its 40 patents.
- "Outside the 40" is measured against this repo's retriever (bge-small over title, abstract and
  the first 1,500 characters of claims). A stronger retriever would bring some of those inside. A
  passage-level retriever was started and stopped: on the Colab CPU it would not have finished
  before the deadline.
- For P and PP the claim elements come from arm B's stage 1 for the same application. A, B and S
  use the elements their own stage 1 wrote. O uses arm B's.
- Arm A's file covers the 12 applications finished before the one-shot run was stopped; 11 had a
  pair that could be checked.
- Codex arm D: stage 2 on `results/2026-12-19/D-eval.json` started 06:18 UTC with `--condition D`.
