# ArtPair

**Give it one patent claim. Savant reads 1,199 older patents in a single 3.84M-token request and names pairs of patents that may block the claim. A separate check then proves each pair with exact quotes.**

A search aid for patent attorneys, inventors and searchers. It is not legal advice.
Built with SubQ Savant 1.4 for the Contextmaxxing contest.

![All 1,199 patents in one request](demo/1-one-request.png)

## The idea in 30 seconds

- A patent claim is a list of parts.
- Two older patents **block** the claim when, read together, they contain every part. This is how a US examiner rejects a claim as obvious (35 USC 103).
- The two patents can be anywhere in the pile, so ArtPair puts the whole pile in front of the model at once.

## How Savant is used

| Step | What happens | Size |
| --- | --- | --- |
| 1. Propose | Savant reads all 1,199 patents and the claim in **one request** and returns up to 30 pairs, as patent numbers only. Nothing filters the pile first. | About 3.84M input tokens. Median 211 seconds. $0.048 per claim at list price with the corpus cached. |
| 2. Check | One short request per pair reads those two patents in full and must give an exact quote for every part of the claim, or say "none". Code then checks that each quote is in the patent, word for word. | Two patents per request. |

A pair counts as **blocking** only when every part of the claim has a checked quote. That is the one score used below. A failed check counts as not blocking. The headline metric changed after the first results on 16 Dec, when the exact-pair score came back zero for both arms; `docs/details.md` gives the history.

Model `subq-savant-1.4`, Responses API. Code: `obf/pick.py` (step 1), `obf/requote.py` and `obf/verify.py` (step 2).

## Results on 25 real claims

The claims are 25 real US patent applications. Every route's pairs go through the same check.

| | Savant reads all 1,199 | Embedding search keeps 40, Savant reads those | The examiner's own pair |
| --- | --- | --- | --- |
| Of the first 3 pairs, how many block | 22 of 63 | 20 of 64 | 5 of 25 |
| Claims with a blocking pair in the first 3 | 12 of 25 | 12 of 25 | 5 of 25 |
| Blocking pairs when the first 10 are checked | 54, on 14 claims | asked for 3 only | one pair per claim |

What this says:

- **Pair for pair, the two routes are level.** Reading everything does not pick better pairs than a search step plus a close read.
- **They find different pairs.** See the next section.
- **The check is strict.** The examiner's own pair passes it for only 5 of 25 claims, because a figure or an inference cannot be quoted.

## What breaks when the input is split

![The same claim through an embedding search that keeps 40 patents](demo/2-split.png)

**Split by a search step.** The embedding search keeps the 40 patents closest to the claim. Of Savant's 54 blocking pairs:

| Both patents among the 40 | One patent outside | Both outside |
| --- | --- | --- |
| 11 | 24 | 19 |

43 of the 54 use a patent that route never showed the model.

**Split into pieces.** Sort the 1,199 patents by number, cut them into equal pieces and run each piece alone. A pair can only be found when both of its patents are in the same piece.

| Patents per piece | Pieces | Blocking pairs still findable |
| --- | --- | --- |
| 40 | 30 | 3 of 54 |
| 120 | 10 | 10 of 54 |
| 300 | 4 | 16 of 54 |
| 600 | 2 | 34 of 54 |
| 1,199 (no split) | 1 | 54 of 54 |

## The control we did not beat

We also gave the same 1,199 patents, as files, to a coding agent that searches them step by step (Codex, gpt-6.3-astra, highest effort). Same check, the 12 claims checked so far:

| First 3 pairs, 12 claims | Blocking pairs | Claims with a blocking pair | Time per claim, median | Steps |
| --- | --- | --- | --- | --- |
| Codex agent with file search | 17 of 35 | 9 of 12 | 527 s | 47 shell commands |
| Savant reads all 1,199 | 16 of 33 | 8 of 12 | 211 s | 1 request |
| Embedding search keeps 40 | 10 of 29 | 6 of 12 | | |

A search agent finds blocking pairs about as well as one big read. It takes about 2.5 times as long and its steps add up to more input tokens (5.0M against 3.84M per claim). So this job does not strictly need a 4M-token window. The window turns it into one request.

## Someone using it

![The report for one claim](demo/3-report.png)

Put your claim in a text file and give its filing date:

```sh
export SUBQ_API_KEY="<your key>"   # your SubQ API key
python -m obf.search --claims my_claims.txt --filed 2013-06-11 --title 'Key escrow device' --out report.html
```

The report lists each pair, says whether it blocks, and shows the quote behind every part of the claim. This command uses the earlier single-request version, where Savant picks and quotes in one go. To open the worked example from the two-step route, with no API call:

```sh
python -m obf.search --from-run results/2026-12-19/PP-pairs.requote.json \
  --request results/2026-12-19/PP-eval.json --app-id 13444483 --out report.html
```

For that claim, Savant read 3,836,565 input tokens in 189 seconds and returned 29 pairs. Of the first 10, three block. None of their five patents was among the embedding search's 40.

## Limits

- 25 claims, one run per route. Small differences cannot be told apart.
- The embedding route was asked for 3 pairs, so "54 against 20" is not like for like. The first-3 row is.
- Our embedding search is a simple one. A stronger index would bring some of those 43 pairs within reach. Not tested.
- The check proves a quote is in the patent. Whether the quote really teaches that part is judged by Savant. No second model or person graded it.
- The big request holds each patent's claims and the first 8,528 characters of its description, not the full text. The check reads up to 120,000 characters.
- The pile is a 1,199-patent sample from one field (cryptographic key management), and 320 of them are patents some examiner cited. A real search is harder.
- A blocking pair is a lead for a person to read. Whether two patents may be combined is a legal judgement.

## Where things are

| Path | What |
| --- | --- |
| `results/2026-12-19/blocks-common.md`, `blocks-all-pairs.md`, `split_check.md` | Every table above, with per-claim counts. Rebuilt by `sh scripts/make_tables.sh` |
| `results/2026-12-19/` | Per-claim result files for every route |
| `docs/details.md` | The long version: how the numbers were made, earlier designs that were stopped, the 16 Dec run, how to reproduce |
| `data/` | The 1,199 patents, the applications, the examiners' pairs |
| `obf/` | The code |
| `demo/` | Images, the example report, the replay app, the video build |
| `tests/` | Offline tests: `pip install httpx numpy && make test` |
