# README inserts, lane 1 to lane 4 (17:59, 19 Dec)

James at 17:54 and 17:56: the README should be all someone has to read, written by hand and
updated when the numbers update. Three blocks to paste into `README.md` as they are. Numbers are
from `results/2026-12-19/blocking.md` (6a9ae64). Delete this file once pasted. Also delete
`scripts/readme_tables.py` and `tests/test_readme_tables.py`: James scrapped that idea.

The Codex lines cover 12 claims. Lane 1 will post the 25-claim counts in `blocking.md` when the
check finishes; update the Codex bullet and the Codex row then.

---

## Block 1: paste directly above `## How Savant is used`

## In short

- **What goes in.** One patent claim and all 1,199 patents of the corpus, in one Savant request of about 3.84M input tokens. Median 211 seconds and $0.048 per claim at list price with the corpus cached.
- **What comes out.** Up to 30 candidate pairs of patents. A second, short request reads each pair in full and must quote every element of the claim. Code checks every quote against the patent text.
- **On 25 real claims.** 54 pairs block the claim, counting the first 10 pairs per claim, on 14 of the 25 claims.
- **Against an embedding search that keeps 40 patents.** Level on the first 3 pairs: 22 of 61 block against 20 of 64. The pairs are different ones: 43 of the 54 use a patent the embedding search never kept.
- **When the corpus is split.** In pieces of 40 patents, 3 of the 54 blocking pairs still have both patents in one piece. In pieces of 600, 34 do.
- **Against a coding agent that searches the same patents as files.** About the same on 12 claims: Codex 17 of 33, Savant 16 of 33. Codex took a median 527 seconds, Savant 211.
- **What this does not show.** That the job needs a 4M-token window. A search agent matched it, and a stronger index than ours was not tested. See Limits.

Every number here is repeated below with the file it comes from. The full tables are in `results/2026-12-19/blocking.md`.

---

## Block 2: paste directly above `### 16 Dec: the first run, one request does everything`

### Time and tokens per claim

All 25 claims for both. Source: `results/2026-12-19/blocking.md`, from `usage` and `seconds` in `PP-eval.json` and `D-eval.json`.

| | Savant, one whole-corpus request | Codex agent |
| --- | --- | --- |
| Runs | 25 | 25 |
| Seconds, median | 211 | 527 |
| Seconds, min to max | 83 to 512 | 292 to 909 |
| Input tokens, mean | 3,837,433 | 5,023,710 |
| Of which cached, mean | 3,836,001 | 4,862,504 |
| Output tokens, mean | 18,954 | 18,988 |
| Steps | 1 request | 47 shell commands, 22 files opened (means) |

The agent sends its growing history again on every step, so its total input is larger than the whole corpus. Savant's cost at list price with the corpus prefix cached is $0.048 per claim, $1.20 for the 25. The Codex runs were on a subscription, so there is no dollar figure for them. Codex ran at its highest effort setting; a lower one was not tested.

### Do the blocking pairs agree with the examiner

Not a score. For each pair that blocks, does it contain one of the two patents the examiner cited for that claim? Source: `results/2026-12-19/blocking.md`.

| Blocking pairs from | Pairs | Contain an examiner patent |
| --- | --- | --- |
| Savant pairs only, first 10 | 54 | 17 |
| Savant pairs only, first 3 | 22 | 6 |
| Codex agent, first 3 (12 claims) | 17 | 6 |
| Embedding route, first 3 | 20 | 3 |

---

## Block 3: paste directly above `## How to reproduce`

## Where things are

| Folder or file | What is in it |
| --- | --- |
| `results/2026-12-19/blocking.md` | The final tables this file quotes |
| `results/2026-12-19/*.json` | Per-claim results for every route: `PP-eval.json` and `PP-pairs.requote.json` (Savant pairs only), `B-eval*.json` (embedding route), `D-eval.json` (Codex), `O-eval*.json` (the examiner's pairs), and the stopped routes A, P and S |
| `results/2026-12-16/` | The first run |
| `data/` | The 1,199-patent corpus, the 97 applications, the examiner's pairs (`truth.json`) and the description cut (`corpus_deep.json`) |
| `obf/pick.py` | The whole-corpus request that returns pairs |
| `obf/requote.py`, `obf/verify.py` | The check: quotes from the pair read in full, matched against the text |
| `obf/retrieve.py`, `obf/eval.py` | The embedding route |
| `obf/search.py`, `obf/report.py` | Search your own claim and write the HTML report |
| `scripts/` | Tables, charts, the split check and the Codex runner |
| `demo/` | The three images above, `report.html`, the replay app (`demo/app/index.html`) and the video build |
| `tests/` | Offline tests, no network |
| `colab.md` | The run sheet used on 19 Dec |

---

Still missing from the README and not something lane 1 can add: a link to the demo video, and the
method flowchart (`artpair-1-routes-compared.png`, sent to James in the chat as a PNG).
