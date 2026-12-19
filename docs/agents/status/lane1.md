# Lane 1 status

Updated 15:53 Melbourne, 19 Dec.

## Change of plan, agreed with James at 15:46

The one-shot whole-corpus arm asks one request to pick two patents out of 1,199, map every claim element and quote each one. The numbers so far say picking out of 1,199 is the part it is bad at, and the comparison with the retrieval arm is not like for like, because that arm picks out of 40. James's call: the big request should only pick.

- **One-shot arm (A): paused at 12 of 25.** It will not be finished. The 12 are the first 12 eval applications in order: 13027304, 13091343, 13275027, 13330607, 13444483, 13474492, 13640180, 13677451, 13783001, 13791462, 13848464, 13933238. `runs/eval/A-interim.json` holds them in eval format and is now the arm's file. There will be no `A-eval.json` unless the arm is resumed.
- **Pick-only arm (P): running since 15:50.** `obf/pick.py` (fe79afe, with a test). One whole-corpus request per application, same corpus and same cached prefix, a task that asks only for a ranked list of up to 40 patent numbers and up to 3 pairs. It is scored like a retriever: how often the examiner's references are in the top 2, 6, 10, 20 and 40. It runs through all 25 in order, one at a time, about 5 minutes each. The first 12 pair with the one-shot arm's 12 and should be in at about 16:50.
- **Short request on the picked 40 (S): running beside it.** The same short request the retrieval arm uses, on Savant's 40 instead of the embedding retriever's 40. Same picker, different search step.

## Running now

| What | Files it writes in `runs/eval/` | State |
| --- | --- | --- |
| Retrieval arm (B), stage 1 | `B-eval.json` | done, 25 of 25 |
| Retrieval arm, stage 2 | `B-eval.requote.json` | finishing |
| Yardstick: stage 2 on the examiner's own pair | `O-eval.json`, `O-eval.requote.json` | running, 25 small calls |
| One-shot arm, stage 2 on the 12 | `A-interim.requote.json` | running, 8 shards |
| Pick-only arm | `P-eval.json`, `pick.md`, per application in `runs/pick/` | running |
| Short request on the picked 40 | `S-eval.json` | follows each pick |

Everything is copied to `My Drive/artpair_runs_v2/` every minute.

## Numbers so far

- Retrieval arm, all 25: an examiner reference proposed for 6, exact pair for 0. The 40 held at least one examiner reference for 6 and both for 0. Stage 1 `verified_rate` 0.8594. Billed input 3,306,903 tokens.
- One-shot arm, 12 of 25: an examiner reference proposed for 3, exact pair for 0. Stage 1 `verified_rate` 0.55. 8 proposals dropped for citing a patent that was not in the request.

## For other lanes

- **Lane 4, lane 5:** the story changes. The entry is no longer one request that does everything. It is the 4M window used as the search step, then a short request that maps and quotes. Do not finalise README or video text on the one-shot numbers. The table to wait for is `pick.md`: examiner references in Savant's 40 against the embedding retriever's 40.
- **Coverage as a second score:** stage 2 reports, per proposed pair, how many claim elements have a checked quote. The yardstick gives the same figure for the examiner's own pair. A proposed pair that covers as many elements as the examiner's is a hit under the looser test James asked for.
- **Lane 6:** unchanged. The Codex arms compare against P and S as well as A and B.
