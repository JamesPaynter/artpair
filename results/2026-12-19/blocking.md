# Pairs that block the claim

Read in Colab at 06:50 UTC, 19 Dec 2026, from `runs/eval/*.requote.json`. The pairs-only run and
its checks are complete for all 25 eval claims. The Codex row covers the 12 claims whose check had
finished; the check on all 25 Codex results is running and will replace that row.

A pair blocks when the stage 2 check (`python -m obf.requote`, the two patents read in full) returns
a quote for every claim element and every quote matches the patent text exactly. Failed stage 2
calls are left out. Corpus: 1,199 patents, SHA-256 `947997927b8c8963...`, about 3.84M tokens.

## First 3 pairs per claim, all 25 claims

| Route | File | Blocking / checked | Claims with a blocking pair |
| --- | --- | --- | --- |
| Savant reads all 1,199, returns pairs only (PP) | `PP-pairs.requote.json` | 22 / 61 | 12 of 25 |
| Embedding retriever picks 40, Savant reads those (B) | `B-eval.requote.json` | 20 / 64 | 12 of 25 |
| The examiner's own pair (O) | `O-eval.requote.json` | 5 / 25 | 5 of 25 |

On this like-for-like row the whole-corpus route and the retriever route are level.

## Pairs only, first 10 pairs per claim

300 pairs returned over 25 claims, 173 checked, 54 block, 14 claims have a blocking pair. 5 stage 2
calls failed and are not counted. 4 claims returned no pairs.

Per claim, last four digits of the application number: pairs returned, checked, blocking.

| Claim | Returned | Checked | Block | Claim | Returned | Checked | Block |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 7304 | 7 | 7 | 4 | 1445 | 22 | 10 | 6 |
| 1343 | 3 | 3 | 1 | 0812 | 13 | 10 | 0 |
| 5027 | 0 | 0 | 0 | 5829 | 11 | 9 | 1 |
| 0607 | 7 | 6 | 2 | 7594 | 3 | 3 | 1 |
| 4483 | 29 | 10 | 3 | 0740 | 0 | 0 | 0 |
| 4492 | 12 | 10 | 5 | 4936 | 26 | 8 | 2 |
| 0180 | 24 | 10 | 10 | 7635 | 0 | 0 | 0 |
| 7451 | 6 | 6 | 3 | 3767 | 0 | 0 | 0 |
| 3001 | 4 | 4 | 0 | 5265 | 14 | 10 | 0 |
| 1462 | 8 | 8 | 0 | 5070 | 16 | 10 | 1 |
| 8464 | 22 | 10 | 0 | 9931 | 20 | 10 | 0 |
| 3238 | 17 | 9 | 9 | 2297 | 20 | 10 | 6 |
| 1776 | 16 | 10 | 0 | | | | |

## Blocking pairs outside the retriever's 40

Of the 54 pairs-only blocking pairs, against the 40 patents arm B's embedding retriever returned
for the same claim (`retrieved` in `B-eval.json`):

| Both patents in the 40 | One patent outside | Both outside |
| --- | --- | --- |
| 11 | 24 | 19 |

43 of 54 use at least one patent the retriever route never sent to the model.

## Blocking pairs that survive a split

`python scripts/split_check.py --arm PP runs/eval/PP-pairs.requote.json`. Corpus sorted by patent
number and cut into consecutive pieces; a pair survives when both patents fall in one piece.

| Patents per piece | Pieces | Blocking pairs in one piece | Claims keeping a blocking pair |
| --- | --- | --- | --- |
| 40 | 30 | 3/54 | 3/14 |
| 120 | 10 | 10/54 | 6/14 |
| 300 | 4 | 16/54 | 8/14 |
| 600 | 2 | 34/54 | 11/14 |
| 1,199 | 1 | 54/54 | 14/14 |

## Codex agent with file search (arm D), 12 claims checked so far

`results/2026-12-19/D-eval.json`: gpt-6.3-astra, effort max, codex-cli 0.179.0, read-only folder
holding the same corpus. Same checker. First 3 pairs, same 12 claims on every row.

| Route | Blocking / checked | Claims with a blocking pair |
| --- | --- | --- |
| Codex agent, file search over the corpus (D) | 17 / 33 | 9 of 12 |
| Savant reads all 1,199, pairs only (PP) | 16 / 33 | 8 of 12 |
| Embedding retriever, then Savant on 40 (B) | 10 / 29 | 6 of 12 |
| The examiner's own pair (O) | 3 / 12 | 3 of 12 |

Pairs only, first 10 pairs on those 12 claims: 37 of 83 block. 2 of the Codex check calls failed
and are not counted.

## Time and tokens per claim

| | Savant, one whole-corpus request (PP) | Codex agent (D) |
| --- | --- | --- |
| Runs | 25 | 25 |
| Seconds, median | 211 | 527 |
| Seconds, min to max | 83 to 512 | 292 to 909 |
| Input tokens, mean | 3,837,433 | 5,023,710 |
| Of which cached, mean | 3,836,001 | 4,862,504 |
| Output tokens, mean | 18,954 | 18,988 |
| Steps | 1 request | 47 shell commands, 22 files opened (means) |

Savant cost at list price with the corpus prefix cached: $0.048 per claim, $1.20 for the 25. The
Codex runs were on a subscription, so there is no dollar figure for them. Codex ran at its highest
effort setting; a lower setting was not tested here.

## Do the blocking pairs agree with the examiner

Share of blocking pairs that contain one of the two patents the examiner cited for that claim.

| Blocking pairs from | Pairs | Contain an examiner patent |
| --- | --- | --- |
| Pairs only, first 10 | 54 | 17 |
| Pairs only, first 3 | 22 | 6 |
| Codex agent, first 3 (12 claims) | 17 | 6 |
| Retriever route, first 3 | 20 | 3 |

## Limits

- Arm B's request asks for up to 3 pairs. It was not asked for 10, so its count of blocking pairs
  is capped by the request, not only by its 40 patents. The first-3 table is the like-for-like one.
- "Outside the 40" is measured against this repo's retriever (bge-small over title, abstract and
  the first 1,500 characters of claims). A stronger index, for example one built from
  model-written summaries of each patent, would bring some of those pairs inside. Not tested.
- The checker proves each quote is in the patent. Whether the quote teaches the claim element is
  judged by Savant in the same small request. No second model or person graded that.
- For PP the claim elements come from arm B's stage 1 for the same claim. B uses its own; O uses
  arm B's; D uses its own.
- The examiner's own pair passes this checker for 5 of 25 claims, so the checker is strict:
  figures, combined passages and what a skilled reader would infer cannot be quoted.
- Earlier whole-corpus designs that were stopped: one request that picks, maps and quotes (arm A,
  11 claims: 7 of 20 block, retriever 10 of 26 on the same claims); ranked list plus 3 pairs (P, 5
  claims: 1 of 12, retriever 4 of 13); pick 40 then the short request (S, 5 claims: 1 of 9).
