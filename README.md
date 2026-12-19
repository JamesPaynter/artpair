# ArtPair

ArtPair helps a person find prior art against one patent claim. It looks for pairs of older patents that, read together, disclose every element of the claim. This is the two-reference combination a US examiner uses to reject a claim as obvious (35 USC 103). It is for patent attorneys, inventors and searchers who want a short list to read before filing. It is a search aid. It proposes pairs for a person to read, quotes the passage behind every claim element, and checks each quote against the patent text. It is not legal advice, and it misses references.

## How Savant is used

ArtPair works in two steps.

1. **Read everything and propose pairs.** Savant reads all 1,199 patents of the corpus in one request, with the claim after them, and returns up to 30 pairs and nothing else (`python -m obf.pick --pairs`). Nothing filters the corpus before Savant reads it: no chunking, no embedding search, no summaries. Each of these requests was billed between 3,836,565 and 3,839,951 input tokens (`usage.input_tokens` in `results/2026-12-19/PP-eval.json`). The corpus text is the same in every request, so most of it is read from Savant's prompt cache.
2. **Check each pair.** A short request reads one pair's two patents in full, with descriptions up to 120,000 characters, and gives an exact quote for every claim element or says "none". Every quote is checked against the patent text (`python -m obf.requote`).

The usual alternative to step 1 is an embedding search: score every patent against the claim, keep the closest 40, and let a short request choose three pairs from those. ArtPair's comparison arm does exactly that, and its pairs go through the same check. We also tried three other ways of using the whole-corpus request. They are in the results.

The calls go to the Responses API at `https://api.subq.ai/v1/responses`, model `subq-savant-1.4`, reasoning effort `high`, temperature 1, streaming, with a strict JSON schema for every answer (`obf/savant.py`, `obf/pick.py`, `obf/requote.py`).

## The score: pairs that block the claim

A pair blocks the claim when every claim element is covered by a quote from one of its two patents, and every quote checks out word for word against that patent's text. The check reads both patents in full, with descriptions up to 120,000 characters (`obf/requote.py`).

The check is strict. Applied to the examiner's own pair, it finds a checked quote for every element for 5 of 25 applications (`results/2026-12-19/coverage.md`). An examiner may rely on a figure, on several passages together, or on what a skilled reader would infer, and none of that can be quoted. So a pair that blocks is a strong result, and a pair that does not block can still be worth reading.

The original plan scored a pair by whether it matched the examiner's. The headline metric changed after the first results on 16 Dec, when the exact-pair score came back zero for both arms: it moved to whether one of the examiner's patents appeared in a proposed pair. On 19 Dec that was replaced by pairs that block the claim, because many different pairs can block the same claim, and the examiner's own pair passes this check for only 5 of 25 applications.

## Demo

The worked case is application 13444483, *Secure Distribution of Media Data*, filed 2012-04-11. ArtPair audits claim 1, the first pending claim as published.

### 1. What was fed to Savant in one request

![All 1,199 patents in one request for application 13444483](demo/1-one-request.png)

Every square is a patent, and all 1,199 were sent in one request, billed 3,836,565 input tokens. It took 189 seconds and returned 29 pairs. The check read the first 10. Three of them block the claim: every element has a quote from one of the pair's two patents that checks out against the patent text. The dark squares are their five patents. Sources: `results/2026-12-19/PP-eval.json` and `PP-pairs.requote.json`.

This is one call at temperature 1. One answer on one application can change between runs (see Limits).

### 2. What breaks when the same input is split

**Split by an embedding search.** The comparison arm keeps the 40 patents an embedding search ranks closest to the claim, and only those reach the short request that chooses pairs.

![The same claim through the embedding search's 40 patents](demo/2-split.png)

For 13444483, none of the five patents in Savant's blocking pairs is among the embedding search's 40. They are the black squares. None of the three pairs chosen from those 40 blocks the claim (`results/2026-12-19/B-eval.requote.json`).

Across the applications run so far, most of the blocking pairs found by Savant reading everything have at least one patent the embedding search never kept (`results/2026-12-19/blocks.md`, "Blocking pairs the retriever route can't reach"):

| Savant route | Blocking pairs | Both patents in the embedding 40 | One outside | Both outside |
| --- | --- | --- | --- | --- |
| Pairs only | 8 | 2 | 2 | 4 |
| One request does everything (12 applications) | 7 | 0 | 1 | 6 |
| Savant's 40, then the short request | 1 | 0 | 0 | 1 |
| Savant's ranked list plus 3 pairs | 1 | 0 | 0 | 1 |
| All four together, distinct pairs | 17 | 2 | 3 | 12 |

A pair with a patent outside the 40 could not have come from the embedding route. That is measured against this repository's embedding search; a stronger one would bring some of those patents inside.

**Split into pieces.** Cut the corpus, sorted by patent number, into pieces of N patents. A request that holds one piece can only propose a pair from that piece. Of the 15 blocking pairs the pairs-only route found (in the first 10 pairs checked per application, 5 applications), this many have both patents in one piece (`results/2026-12-19/split_check.md`, from `python scripts/split_check.py`):

| Patents per piece | Pieces | Blocking pairs in one piece | Applications keeping a blocking pair |
| --- | --- | --- | --- |
| 40 | 30 | 1/15 (7%) | 1/5 (20%) |
| 120 | 10 | 4/15 (27%) | 3/5 (60%) |
| 300 | 4 | 5/15 (33%) | 2/5 (40%) |
| 600 | 2 | 8/15 (53%) | 3/5 (60%) |
| 1,199 | 1 | 15/15 (100%) | 5/5 (100%) |

Piece sizes are not nested, so a larger piece can keep fewer applications than a smaller one. The same file has the table for every route. Context, not a score: the next table counts the applications where the examiner's two patents land in the same piece.

| Patents per piece | Pieces | Both examiner patents in one piece |
| --- | --- | --- |
| 40 | 30 | 1/25 (4%) |
| 120 | 10 | 6/25 (24%) |
| 300 | 4 | 9/25 (36%) |
| 600 | 2 | 15/25 (60%) |
| 1,199 | 1 | 25/25 (100%) |

This counts what a request could see, not what it found. Pieces grouped by topic might keep more pairs together. That was not tested.

**Where the examiner's patents sit relative to what the embedding search could read.** Also context, not a score. Its 40 held at least one of the examiner's two patents for 6 of 25 applications and both for 0 (`results/2026-12-16/B-eval.json`, and the same in `results/2026-12-19/B-eval.json`). Longer descriptions do not change this, because the embedding search never reads descriptions. It embeds each patent's title, abstract and the first 1,500 characters of its claims (`index_text` in `obf/retrieve.py`). The files bear this out: for all 25 applications, the 40 sent on 19 Dec, with the deep corpus, are the same patents in the same order as on 16 Dec (`retrieved` in both `B-eval.json` files).

### 3. Someone using it

![The report for application 13444483](demo/3-report.png)

This is the report a user gets back, here for the worked case (`demo/report.html`, made with no API call by `python -m obf.search --from-run results/2026-12-19/PP-pairs.requote.json --request results/2026-12-19/PP-eval.json --app-id 13444483 --out demo/report.html`). It opens with what was searched: 1,199 patents in one request, 3,836,565 input tokens as billed, the corpus SHA-256, 189 seconds and US$0.045, then the second pass: 10 more requests, one per pair, 253,887 input tokens, 784 seconds and US$0.063. Then come the claim and its six elements, and the pairs in the order Savant gave them. Each pair says whether it blocks the claim and shows one row per element: the patent, the quote, and whether the quote was found word for word. Pair 1 does not block: 3 of its 6 elements have no checked quote. Pairs 2, 6 and 8 block.

## How to use it

Search your own claims. Put one claim per paragraph in a text file, numbered or not, and give the filing date to check references against. No sample file ships; to try it, copy one claim from any patent into `my_claims.txt`.

```sh
python -m obf.search --claims my_claims.txt --filed 2013-06-11 --title 'Key escrow device' --out report.html
```

Search one of the 97 shipped applications:

```sh
python -m obf.search --app-id 13330607 --out report.html
```

Both send one whole-corpus request to Savant that chooses and quotes the pairs in one go (the "one request does everything" route in the results), check every quote, and write a single HTML file with no scripts. They need `SUBQ_API_KEY` in the environment. They read the deep corpus, `data/corpus.jsonl`, once `make deep` has built it, and the shipped `data/corpus.jsonl.gz` before that. `--effort low|high|max` sets Savant's reasoning effort. The pairs-only route, the one in the demo, runs over the eval applications in two commands: `python -m obf.pick --split eval --pairs` (one whole-corpus request per application, written to `runs/pick/` and summarised in `runs/eval/PP-pairs.json`), then `python -m obf.requote --from runs/eval/PP-pairs.json --condition PP --top 10` (the check on each application's first 10 pairs). In Colab the check ran in parallel with `--shard i/n`, then once without `--shard` to write the file.

Re-render a report from saved files, with no API call:

```sh
python -m obf.search --from-run results/2026-12-19/PP-pairs.requote.json \
  --request results/2026-12-19/PP-eval.json --app-id 13444483 --out report.html
```

## Results

### Pairs that block the claim

Each whole-corpus route was run on the first applications of the eval split while time allowed, so the routes cover different numbers of applications. Each row compares one route with the embedding search's 40 and with the examiner's own pair on the same applications, using the first three pairs per application. Source: `results/2026-12-19/blocks-common.md`, one section per route on only the applications all three files share (`python scripts/block_table.py`). An application with no pair to check stays in, and a failed check counts as not blocking.

| How Savant was used | Applications | Savant's pairs that block | Embedding search's 40, same applications | Examiner's own pair, same applications |
| --- | --- | --- | --- | --- |
| Reads all 1,199, returns pairs only | 6 | 8 of 15 (53%) | 5 of 16 (31%) | 2 of 6 |
| Reads all 1,199, picks, maps and quotes in one request | 12 | 7 of 20 (35%) | 10 of 29 (34%) | 3 of 12 |
| Reads all 1,199, keeps 40; the short request picks from those | 5 | 1 of 9 (11%) | 4 of 13 (31%) | 1 of 5 |
| Reads all 1,199, returns a ranked list and 3 pairs | 5 | 1 of 14 (7%) | 4 of 13 (31%) | 1 of 5 |

All 25 applications, the embedding search's 40: 20 of 64 pairs block (31%), and 12 applications have a blocking pair. The examiner's own pairs: 5 of 25. Two of the ranked-list route's stage 2 calls failed; a failed call counts as checked and not blocking.

![How many of the first three pairs block the claim](demo/chart.png)

What this says:

- **Pairs only is the best route so far, on 6 applications.** 8 of its 15 first-three pairs block, against 5 of 16 for the embedding search on the same applications, and 5 applications against 3 have a blocking pair. Six applications cannot separate the two: the paired test in `blocks-common.md` gives p = 0.50.
- **Asking Savant for 40 patents did not help.** When Savant kept 40 and the short request picked from them, 1 of 9 pairs blocked, against 4 of 13 from the embedding search's 40 on the same 5 applications. The ranked list did no better.
- **When it helps, it reaches patents the embedding search never kept.** Of 17 distinct blocking pairs from the whole-corpus routes, 15 have at least one patent outside the embedding 40.
- **No route is shown better at these numbers.** Every paired test in `blocks-common.md` says the routes cannot be told apart at this many applications.

### 16 Dec: the first run, one request does everything

On 16 Dec one Savant request read all 1,199 patents of the shallow corpus (descriptions cut at 1,000 characters) and chose and quoted the pairs itself. The comparison arm sent the same request only the embedding search's 40. There was no second quoting pass yet. Source: `results/2026-12-16/summary.md`; out-of-context counts are `metrics.out_of_context` in `A-eval.json` and `B-eval.json` in the same folder.

| | Whole corpus, one request | Embedding search's 40 |
| --- | --- | --- |
| Applications | 25 | 25 |
| Failed calls | 0 | 0 |
| Pairs with every quote checked (first request only) | 26/53 (49%) | 50/57 (88%) |
| Pairs citing a patent not in the request (dropped) | 5 | 1 |
| Pairs citing a patent filed after the application (dropped) | 1 | 0 |
| Input tokens (cached) | 54,296,064 (49,909,632) | 1,907,862 (0) |
| Output tokens | 449,099 | 421,941 |
| Cost | $1.16 ($0.046/app) | $0.40 ($0.016/app) |

At 2.17M tokens, about half of the whole-corpus request's pairs failed the quote check, against about one in eight with 40 patents. That gap is why choosing and quoting moved to short requests, and why every pair now gets a second quoting pass.

### Size steps

Application 13330607, the one-request version on the deep corpus, one call per step at temperature 1. Source: `results/2026-12-19/size_steps.md`.

| Patents | Billed input tokens | Estimated input tokens | Seconds | Pairs kept, every quote checked (first request only) |
| --- | --- | --- | --- | --- |
| 309 | 977,321 | 981,471 | 272 | 1 of 2 |
| 618 | 1,965,520 | 1,966,779 | 287 | 0 of 2 |
| 927 | 2,951,805 | 2,954,026 | 511 | 0 of 1 |
| 1,199 | 3,840,040 | 3,841,435 | 463 | 0 of 1 |

- All 1,199 patents fit in one request: 3,840,040 billed input tokens. The estimate, request bytes divided by 5.24, was within 0.5% of the bill at every step.
- None of the four calls was served from the prompt cache.
- Time ranged from 272 to 511 seconds and did not grow steadily with size.

## How the numbers were made

**Claims.** `data/apps.jsonl.gz` holds 97 US applications as published (A1) on Google Patents. ArtPair audits the first pending claim. `data/truth.json` gives each one's `split`: tune 5, eval 25 and holdout 67. Results above are on the eval 25. The holdout has not been run.

**The examiner's pairs.** For each application, `data/truth.json` holds the two US patents cited in the first office action with an obviousness (103) rejection citing exactly two US patents, both in CPC group H04L9/08 (key management in cryptographic protocols). Source: the USPTO Office of the Chief Economist office-action data on BigQuery, `patents-public-data.uspto_oce_office_actions`, actions mailed 2012-11-26 to 2016-12-28. They pick the applications and the corpus, and they give the yardstick row O. They are not the score.

**Corpus.** `data/corpus.jsonl.gz` holds 1,199 granted US patents in H04L9/08, granted 1980 to 2016, from BigQuery `patents-public-data.patents.publications`. 320 are patents cited by an examiner anywhere in the source office actions, which covers all 173 examiner patents in `data/truth.json`. The other 879 are further grants from the same group, added as fill. Claims are capped at 10,000 characters (404 patents are cut). The shipped descriptions stop at 1,000 characters.

**The uniform cut.** For the deep corpus every patent gets the same description length, 8,528 characters (`data/corpus_deep.json`): the largest cut that keeps the packed corpus under the token target, found by bisection (`obf/deepen.py`). The examiner's citations play no part in the choice. The full descriptions were pulled once from BigQuery (`data/desc_full.sql`).

**Checks.** A quote counts only if it is an exact substring of the cited patent's text as sent, after collapsing whitespace. Pairs citing a patent filed after the application are dropped, and so are pairs citing a patent that was not in the request (`obf/verify.py`). The second quoting pass sends one pair's two patents in full and asks, per claim element, for the patent that discloses it and an exact quote, or "none" (`obf/requote.py`). A pair blocks the claim when every element has a quote that checks. A failed call cannot block.

**Runs.** One run per arm, temperature 1, effort `high`. Every raw response is archived under `runs/` and replays for free, so scores can be recomputed without new calls.

## Limits

- The whole-corpus routes ran on 5 to 12 applications, not all 25, because each request takes minutes and the account's rate limit lets only one full request start in a minute (`results/2026-12-19/size_steps.md`). At these numbers no route can be told apart from the embedding search; every paired test in `results/2026-12-19/blocks.md` says so.
- Each route ran once at temperature 1. There is no variance estimate. One answer on one application can change between runs; the size steps show it (`results/2026-12-19/size_steps.md`).
- The pairs-only route returns up to 30 pairs; the check read the first 10, and the comparison uses the first 3. For the pairs-only and ranked-list routes, the claim's elements come from the embedding arm's first request for the same application; the other routes use their own.
- "Outside the embedding 40" is measured against this repository's embedding search (bge-small over title, abstract and the first 1,500 characters of claims). A stronger retriever would bring some of those patents inside.
- The check counts only exact quotes. It cannot see a figure, a combination of passages, or what a skilled reader would infer. The examiner's own pair passes it for 5 of 25 applications, so many good pairs will not count as blocking.
- A pair that blocks is a lead for a person to read, not a finding that the claim is obvious. Whether two patents can be combined is a legal judgement the check does not make.
- The corpus is a 1,199-patent sample, and 320 of them are examiner-cited art. That makes the search easier than a real one.
- Long requests quote loosely. At 2.17M tokens, only 49% of the one-request version's pairs had every quote check out. Every quote needs reading before use.
- The prompt cache was cold for 2 of the 25 whole-corpus calls on 16 Dec. Those two cost $0.226 and $0.224, against $0.027 to $0.041 for the rest (`cost_usd` in `results/2026-12-16/A-eval.json`).

## How to reproduce

Offline tests, Python 3.10 or later. They use real fixture patents, a mocked Savant and no network:

```sh
pip install httpx numpy
make test
```

`colab.md` is the run sheet for the 19 Dec run: clone, install, API key, the deep corpus, a dry run (no API calls), size steps, both arms in shards, the unsharded replay, stage 2 quoting, one search, and copying the outputs into `results/2026-12-19/`. `scripts/colab_driver.py` is the script that actually ran the 19 Dec size steps and batch in Colab. Run locally, `make dry-run` also needs `pip install fastembed` for the embedding search, which downloads a small embedding model on first use. Identical requests replay from `runs/savant/`, so a rerun costs nothing.

The figures and tables in this file come from:

```sh
pip install matplotlib
R=results/2026-12-19
python scripts/chart.py --arm "PP: Savant reads all 1,199, returns pairs" $R/PP-pairs.requote.json \
  --arm "B: embedding search's 40, then the picker" $R/B-eval.requote.json \
  --arm "O: the examiner's own pair" $R/O-eval.requote.json --common \
  --search $R/PP-eval.json --picked $R/PP-pairs.requote.json --slice $R/B-eval.requote.json \
  --app-id 13444483 --out demo   # chart.png, 1-one-request.png, 2-split.png
python scripts/split_check.py  # results/2026-12-19/split_check.md
python -m obf.search --from-run $R/PP-pairs.requote.json --request $R/PP-eval.json \
  --app-id 13444483 --out demo/report.html
```

The tables in `results/2026-12-19/` come from:

```sh
R=results/2026-12-19
set -- --arm "A: one-shot (12)" $R/A-interim.requote.json --arm "B: retriever's 40" $R/B-eval.requote.json \
  --arm "O: examiner's pair" $R/O-eval.requote.json --arm "P: Savant's ranked list" $R/P-pairs.requote.json \
  --arm "S: Savant's 40" $R/S-pairs.requote.json --arm "PP: Savant pairs only" $R/PP-pairs.requote.json
python scripts/block_table.py "$@" --top 3 --reach $R/B-eval.json --pool A P S PP --out $R/blocks.md
python scripts/block_table.py "$@" --reach $R/B-eval.json --pool A P S PP --out $R/blocks-all-pairs.md
python scripts/block_table.py "$@" --top 3 --each PP S P A --against B O --out $R/blocks-common.md
python scripts/split_check.py "$@"
```

`demo/3-report.png` is a headless-browser screenshot of `demo/report.html`. PNG bytes can differ with the matplotlib version; the content does not.

`viewer.html` loads `runs/eval/*.json` and shows each application's proposed pairs, their quotes and the checks. `DESIGN.md` is the original plan.
