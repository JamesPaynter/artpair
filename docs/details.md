# ArtPair: the long version

The short version is `README.md`. This file has how the numbers were made, every route, the 16 Dec run, the limits in full and how to reproduce. Commands below run from the repository root.

ArtPair helps a person find prior art against one patent claim. It looks for pairs of older patents that, read together, disclose every element of the claim. This is the two-reference combination a US examiner uses to reject a claim as obvious (35 USC 103). It is for patent attorneys, inventors and searchers who want a short list to read before filing. It is a search aid. It proposes pairs for a person to read, quotes the passage behind every claim element, and checks each quote against the patent text. It is not legal advice, and it misses references.

## In short

- **What goes in.** One patent claim and all 1,199 patents of the corpus, in one Savant request of about 3.84M input tokens. Median 211 seconds and $0.048 per claim at list price with the corpus cached.
- **What comes out.** Up to 30 candidate pairs of patents. A second, short request reads each pair in full and must quote every element of the claim. Code checks every quote against the patent text.
- **On 25 real claims.** 54 pairs block the claim, counting the first 10 pairs per claim, on 14 of the 25 claims.
- **Against an embedding search that keeps 40 patents.** Level on the first 3 pairs: 22 of 63 block against 20 of 64, and 12 of 25 claims have a blocking pair either way. The pairs are different ones: 43 of the 54 use a patent the embedding search never kept.
- **When the corpus is split.** In pieces of 40 patents, 3 of the 54 blocking pairs still have both patents in one piece. In pieces of 600, 34 do.
- **Against a coding agent that searches the same patents as files.** About the same on the first 12 claims (on all 25, see the README): Codex 17 of 35, Savant 16 of 33. Codex took a median 527 seconds, Savant 211.
- **What this does not show.** That the job needs a 4M-token window. A search agent matched it, and a stronger index than ours was not tested. See Limits.

Every number here is repeated below with the file it comes from.

## How Savant is used

ArtPair works in two steps.

1. **Read everything and propose pairs.** Savant reads all 1,199 patents of the corpus in one request, with the claim after them, and returns up to 30 pairs and nothing else (`python -m obf.pick --pairs`). Nothing filters the corpus before Savant reads it: no chunking, no embedding search, no summaries. Over the 25 eval claims each request was billed 3,837,433 input tokens on average, 3,836,001 of them read from Savant's prompt cache, since the corpus text is the same every time. The median request took 211 seconds, and the 25 cost $1.20 at list price (`usage`, `seconds` and `cost_usd` in `results/2026-12-19/PP-eval.json`).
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

![All 1,199 patents in one request for application 13444483](../demo/1-one-request.png)

Every square is a patent, and all 1,199 were sent in one request, billed 3,836,565 input tokens. It took 189 seconds and returned 29 pairs. The check read the first 10. Three of them block the claim: every element has a quote from one of the pair's two patents that checks out against the patent text. The dark squares are their five patents. Sources: `results/2026-12-19/PP-eval.json` and `PP-pairs.requote.json`.

This is one call at temperature 1. One answer on one application can change between runs (see Limits).

### 2. What breaks when the same input is split

**Split by an embedding search.** The comparison arm keeps the 40 patents an embedding search ranks closest to the claim, and only those reach the short request that chooses pairs.

![The same claim through the embedding search's 40 patents](../demo/2-split.png)

For 13444483, none of the five patents in Savant's blocking pairs is among the embedding search's 40. They are the black squares. None of the three pairs chosen from those 40 blocks the claim (`results/2026-12-19/B-eval.requote.json`).

Across all 25 claims the same holds for most of what Savant finds. The pairs-only route's first 10 pairs per claim include 54 that block. Measured against the embedding search's 40 for the same claim (`results/2026-12-19/blocks-all-pairs.md`, "Blocking pairs the retriever route can't reach"):

| Both patents in the embedding 40 | One patent outside | Both outside |
| --- | --- | --- |
| 11 | 24 | 19 |

43 of the 54 use at least one patent the embedding route never sent to the model, so that route could not have proposed them. This is measured against this repository's embedding search; a stronger index would bring some of those patents inside.

**Split into pieces.** Cut the corpus, sorted by patent number, into pieces of N patents. A request that holds one piece can only propose a pair from that piece. Of those 54 blocking pairs, this many have both patents in one piece (`results/2026-12-19/split_check.md`, from `scripts/split_check.py`):

| Patents per piece | Pieces | Blocking pairs in one piece | Claims keeping a blocking pair |
| --- | --- | --- | --- |
| 40 | 30 | 3/54 (6%) | 3/14 (21%) |
| 120 | 10 | 10/54 (19%) | 6/14 (43%) |
| 300 | 4 | 16/54 (30%) | 8/14 (57%) |
| 600 | 2 | 34/54 (63%) | 11/14 (79%) |
| 1,199 | 1 | 54/54 (100%) | 14/14 (100%) |

Context, not a score: the next table counts the applications where the examiner's two patents land in the same piece (`results/2026-12-19/split_check.md`).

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

![The report for application 13444483](../demo/3-report.png)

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

![How many of the first three pairs block the claim](../demo/chart.png)

All 25 eval claims, first 3 pairs per claim, the like-for-like comparison (`results/2026-12-19/blocks-common.md`, "PP against B and O"). A failed check counts as checked and not blocking.

| Route | Pairs that block the claim | Claims with a blocking pair |
| --- | --- | --- |
| Savant reads all 1,199, returns pairs only | 22 of 63 (35%) | 12 of 25 |
| Embedding search keeps 40, Savant chooses pairs from those | 20 of 64 (31%) | 12 of 25 |
| The examiner's own pair | 5 of 25 (20%) | 5 of 25 |

This section covers the first 12 claims, from `results/2026-12-19/blocks-common.md` as committed in 74aee1c. Codex on all 25 claims is in the README and the current `results/2026-12-19/blocks-common.md` (36 of 71 pairs block, 18 of 25 claims, p = 0.03 against Savant).

A coding agent was also given the corpus. Codex (codex-cli 0.179.0, model gpt-6.3-astra, highest effort) ran in a read-only folder holding the same 1,199 patents as files, with no network, and searched them with its own commands. Its pairs went through the same check on 12 claims (`results/2026-12-19/blocks-common.md`, "PP against D (and B, O)"):

| Route, the same 12 claims | Pairs that block the claim | Claims with a blocking pair |
| --- | --- | --- |
| Codex agent, file search over the corpus | 17 of 35 (49%) | 9 of 12 |
| Savant reads all 1,199, returns pairs only | 16 of 33 (48%) | 8 of 12 |
| Embedding search keeps 40, Savant chooses pairs from those | 10 of 29 (34%) | 6 of 12 |
| The examiner's own pair | 3 of 12 (25%) | 3 of 12 |

What this says:

- **On the like-for-like count, reading everything and the embedding search are level.** 22 of 63 pairs against 20 of 64, and 12 claims each have a blocking pair. Four claims have one only from Savant and four only from the embedding route; the paired test gives p = 1.00 (`results/2026-12-19/blocks-common.md`).
- **They find different pairs.** 43 of the 54 blocking pairs in the pairs-only route's first 10 use a patent the embedding search never kept (demo item 2). Reading further down Savant's list adds blocking pairs: 54 in its first 10, on 14 claims (`results/2026-12-19/blocks-all-pairs.md`). The embedding route was asked for only 3 pairs, so that count has no like-for-like partner. Across all four whole-corpus routes, 52 of 63 distinct blocking pairs use a patent outside the embedding 40 (`results/2026-12-19/blocks-all-pairs.md`).
- **A coding agent with file search does about as well, more slowly.** On the 12 claims both ran, Savant reading all 1,199 patents in one request and Codex searching the same 1,199 files with its own tools found blocking pairs at the same rate: 16 of 33 against 17 of 35. They cannot be told apart on these 12 claims: Codex alone has a blocking pair on one, Savant alone on none (p = 1.00). Both did at least as well as the embedding route, 10 of 29, and almost all of both routes' blocking pairs use a patent the embedding route never kept: 14 of Savant's 16 and all 17 of Codex's (`results/2026-12-19/blocks-common.md`, same section). Savant took one request, a median 211 seconds over all 25 claims; Codex took a median 527 seconds, about 9 minutes, and 47.5 shell commands on average (time table below).
- **The paired tests.** Against the embedding route, no paired test separates the routes. Against the examiner's own pair, pairs-only (p = 0.04) and Codex (p = 0.03) have more claims with a blocking pair, uncorrected for the 21 tests in `results/2026-12-19/blocks-common.md`. On the 12 claims Codex ran, pairs-only against the examiner's pair gives p = 0.06. The examiner's pair passes this strict checker on 5 of 25 claims.
- **Earlier ways of using the whole-corpus request did worse and were stopped.** One request that picks, maps and quotes: 7 of 20 on 12 claims, against 10 of 29 for the embedding route on the same claims. A ranked list plus 3 pairs: 1 of 14 on 5 claims, two of them failed checks, against 4 of 13. Savant keeping up to 40 for the short request: 1 of 9 on 5 claims, against 4 of 13 (`results/2026-12-19/blocks-common.md`).

### Time and tokens per claim

All 25 claims for both (`usage` and `seconds` in `results/2026-12-19/PP-eval.json`; `usage`, `seconds`, `n_commands` and `files_opened` in `results/2026-12-19/D-eval.json`).

| | Savant, one whole-corpus request | Codex agent |
| --- | --- | --- |
| Runs | 25 | 25 |
| Seconds, median | 211 | 527 |
| Seconds, min to max | 83 to 512 | 292 to 909 |
| Input tokens, mean | 3,837,433 | 5,023,710 |
| Of which cached, mean | 3,836,001 | 4,862,504 |
| Output tokens, mean | 18,954 | 18,988 |
| Steps | 1 request | 47.5 shell commands, 22.4 files opened (means) |

The agent sends its growing history again on every step, so its total input is larger than the whole corpus. Savant's cost at list price with the corpus prefix cached is $0.048 per claim, $1.20 for the 25 (`cost_usd` in `PP-eval.json`). The Codex runs were on a subscription, so there is no dollar figure for them. Codex ran at its highest effort setting; a lower one was not tested.

### Do the blocking pairs agree with the examiner

Not a score. For each pair that blocks, does it contain one of the two patents the examiner cited for that claim? Counted from `verified_v2` in the stage 2 files in `results/2026-12-19/` and `refs` in `data/truth.json`.

| Blocking pairs from | Pairs | Contain an examiner patent |
| --- | --- | --- |
| Savant pairs only, first 10 | 54 | 17 |
| Savant pairs only, first 3 | 22 | 6 |
| Codex agent, first 3 (12 claims) | 17 | 6 |
| Embedding route, first 3 | 20 | 3 |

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

- 25 claims. On the like-for-like count the pairs-only route and the embedding route are level, and 25 claims could not separate a small difference. The Codex comparison covers 12 claims. The other whole-corpus designs ran on 5 to 12 claims before they were stopped.
- Savant cites patents that are not in the corpus. Over the 25 pairs-only requests, 103 pairs named a patent number outside the 1,199 and were dropped before the check (`out_of_corpus` in `results/2026-12-19/PP-eval.json`). Savant's ranked lists named 18 patents that are not in the corpus. After those and late-filed picks were dropped, the lists held 8 to 28 patents, not 40, so the route where Savant chose the patents for the short request read 8 to 28 while the embedding route read 40 (`out_of_corpus` and `ranked` in `results/2026-12-19/P-eval.json`, 5 applications). Both are the model answering partly from memory.
- Each route ran once at temperature 1. There is no variance estimate. One answer on one application can change between runs; the size steps show it (`results/2026-12-19/size_steps.md`).
- The pairs-only route returns up to 30 pairs; the check read the first 10, and the comparison uses the first 3. The embedding route was asked for 3 pairs, so its count is capped by the request as well as by its 40 patents. For the pairs-only route the claim's elements come from the embedding arm's first request for the same claim; the embedding arm and Codex use their own.
- The check proves each quote is in the patent. Whether the quote teaches the claim element is judged by Savant in the same short request; no second model or person graded that.
- "Outside the embedding 40" is measured against this repository's embedding search (bge-small over title, abstract and the first 1,500 characters of claims). A stronger index, for example one built from model-written summaries of each patent, would bring some of those patents inside. Not tested.
- The check counts only exact quotes. It cannot see a figure, a combination of passages, or what a skilled reader would infer. The examiner's own pair passes it for 5 of 25 applications, so many good pairs will not count as blocking.
- The whole-corpus request does not hold full patents. Each patent goes in with its claims, cut at 10,000 characters, and the first 8,528 characters of its description. A disclosure deeper in a description is invisible to the step that proposes pairs. That holds for Savant and for the Codex agent, which read the same text. The check is different: it reads descriptions up to 120,000 characters.
- For application 13848464, one of the examiner's two patents (US8756419, filed 2013-07-12) was filed after the application (2013-03-21). Pairs citing a later-filed patent are dropped, so no route can return the examiner's pair for that claim.
- A pair that blocks is a lead for a person to read, not a finding that the claim is obvious. Whether two patents can be combined is a legal judgement the check does not make.
- The corpus is a 1,199-patent sample, and 320 of them are examiner-cited art. That makes the search easier than a real one.
- Long requests quote loosely. At 2.17M tokens, only 49% of the one-request version's pairs had every quote check out. Every quote needs reading before use.
- The prompt cache was cold for 2 of the 25 whole-corpus calls on 16 Dec. Those two cost $0.226 and $0.224, against $0.027 to $0.041 for the rest (`cost_usd` in `results/2026-12-16/A-eval.json`).

## Where things are

| Folder or file | What is in it |
| --- | --- |
| `results/2026-12-19/blocks.md`, `blocks-common.md`, `blocks-all-pairs.md`, `split_check.md` | The tables this file quotes, rebuilt by `sh scripts/make_tables.sh` |
| `results/2026-12-19/*.json` | Per-claim results for every route: `PP-eval.json` and `PP-pairs.requote.json` (Savant pairs only), `B-eval*.json` (embedding route), `D-eval*.json` (Codex), `O-eval*.json` (the examiner's pairs), and the stopped routes A, P and S |
| `results/2026-12-16/` | The first run |
| `data/` | The 1,199-patent corpus, the 97 applications, the examiner's pairs (`truth.json`) and the description cut (`corpus_deep.json`) |
| `obf/pick.py` | The whole-corpus request that returns pairs |
| `obf/requote.py`, `obf/verify.py` | The check: quotes from the pair read in full, matched against the text |
| `obf/retrieve.py`, `obf/eval.py` | The embedding route |
| `obf/search.py`, `obf/report.py` | Search your own claim and write the HTML report |
| `scripts/` | Tables, charts, the split check and the Codex runner |
| `demo/` | The three images above, `chart.png`, `report.html`, the replay app (`demo/app/index.html`) and the video build |
| `tests/` | Offline tests, no network |
| `colab.md` | The run sheet used on 19 Dec |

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
python -m obf.search --from-run $R/PP-pairs.requote.json --request $R/PP-eval.json \
  --app-id 13444483 --out demo/report.html
```

The tables the results quote are rebuilt from the stage 2 files in `results/2026-12-19/`, with no API calls:

```sh
sh scripts/make_tables.sh   # blocks.md, blocks-all-pairs.md, blocks-common.md, split_check.md
```

`demo/3-report.png` is a headless-browser screenshot of `demo/report.html`. PNG bytes can differ with the matplotlib version; the content does not.

`viewer.html` loads `runs/eval/*.json` and shows each application's proposed pairs, their quotes and the checks. `DESIGN.md` is the original plan.
