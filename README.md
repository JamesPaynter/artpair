# ArtPair

ArtPair helps a person find prior art against one patent claim. It looks for pairs of older patents that, read together, disclose every element of the claim. This is the two-reference combination a US examiner uses to reject a claim as obvious (35 USC 103). It is for patent attorneys, inventors and searchers who want a short list to read before filing. It is a search aid. It proposes pairs for a person to read, quotes the passage behind every claim element, and checks each quote against the patent text. It is not legal advice, and it misses references.

## How Savant is used

ArtPair works in two steps.

1. **Search.** Savant reads all 1,199 patents of the corpus in one request and returns up to 40 it would rely on, ranked (`obf/pick.py`). Nothing filters the corpus before Savant reads it: no chunking, no embedding search, no summaries. A request holding all 1,199 patents of the deep corpus was billed 3,840,040 input tokens (`results/2026-12-19/size_steps.md`).
2. **Pick and quote.** A short request reads only those patents and proposes up to three pairs, with a quote for every claim element. A second short request then reads each pair's two patents in full and quotes again, and every quote is checked against the patent text (`obf/requote.py`).

The usual first step is an embedding search: score every patent against the claim and keep the closest 40. ArtPair's comparison arm does exactly that, then hands its 40 to the same pick-and-quote requests. Same picker, same check. The only difference is who chose the 40.

The calls go to the Responses API at `https://api.subq.ai/v1/responses`, model `subq-savant-1.4`, reasoning effort `high`, temperature 1, streaming, with a strict JSON schema for every answer (`obf/savant.py`).

## The score: pairs that block the claim

A pair blocks the claim when every claim element is covered by a quote from one of its two patents, and every quote checks out word for word against that patent's text. The check reads both patents in full, with descriptions up to 120,000 characters (`obf/requote.py`).

The check is strict. Applied to the examiner's own pair, it finds a checked quote for every element for 5 of 25 applications (`results/2026-12-19/coverage.md`). An examiner may rely on a figure, on several passages together, or on what a skilled reader would infer, and none of that can be quoted. So a pair that blocks is a strong result, and a pair that does not block can still be worth reading.

The original plan scored a pair by whether it matched the examiner's. The headline metric changed after the first results on 16 Dec, when the exact-pair score came back zero for both arms: it moved to whether one of the examiner's patents appeared in a proposed pair. On 19 Dec that was replaced by pairs that block the claim, because many different pairs can block the same claim, and the examiner's own pair passes this check for only 5 of 25 applications.

## Demo

The worked case is application 13330607, *Memory storage apparatus, memory controller and password verification method*, filed 2011-12-19. ArtPair audits claim 1, the first pending claim as published.

### 1. What was fed to Savant in one request

![All 1,199 patents in one request for application 13330607](demo/1-one-request.png)

Every square is a patent, and all 1,199 were sent in one request, billed 2,174,361 input tokens. This is the first version, from 16 Dec, where the same request also chose the pairs and quoted them. Its rank 1 pair, US7069447 with US8494169, had all 13 quotes found word for word in the patent text. Pairs 2 and 3 came back without quotes. Source: `results/2026-12-16/A-eval.json`.

This is one call at temperature 1. On the deep corpus the same application got a different set of pairs at each of 309, 618 and 927 patents, and the same pair at 927 and 1,199 (`results/2026-12-19/size_steps.md`). One answer on one application can change between runs.

### 2. What breaks when the same input is split

**Split by an embedding search.** The comparison arm sends the picker only the 40 patents an embedding search ranks closest to the claim. Everything else about the request is the same.

![The same application through the embedding search's 40 patents](demo/2-split.png)

**Where the examiner's patents sit relative to what each request could read.** These counts are context, not a score: they show what a split request can and cannot see. For 13330607, neither of the examiner's two patents (US7565702 and US8494169, `data/truth.json`) is in the embedding search's 40. Across the 25 eval applications, its 40 held at least one of the examiner's patents for 6 and both for 0 (`results/2026-12-16/B-eval.json`, and the same in `results/2026-12-19/B-eval.json`).

The 6 of 25 does not change with longer descriptions, because the embedding search never reads descriptions. It embeds each patent's title, abstract and the first 1,500 characters of its claims (`index_text` in `obf/retrieve.py`). The deep corpus makes only the descriptions longer, so the embedding search's input is the same and it picks the same 40. The files bear this out: for all 25 applications, the 40 sent on 19 Dec are the same patents in the same order as on 16 Dec (`retrieved` in `results/2026-12-16/B-eval.json` and `results/2026-12-19/B-eval.json`). The picker gets longer text for those 40, so what it proposes can change. What it is able to see cannot.

**Split into pieces.** Cut the corpus, sorted by patent number, into pieces of N patents. A request that holds one piece can only propose a pair from that piece. This table counts the applications where the examiner's two patents land in the same piece (`results/2026-12-19/split_check.md`, from `python scripts/split_check.py`):

| Patents per piece | Pieces | Both examiner patents in one piece |
| --- | --- | --- |
| 40 | 30 | 1/25 (4%) |
| 120 | 10 | 6/25 (24%) |
| 300 | 4 | 9/25 (36%) |
| 600 | 2 | 15/25 (60%) |
| 1,199 | 1 | 25/25 (100%) |

This counts what a request could see, not what it found. It shows a limit that splitting puts on any system, not a gain we measured. Pieces grouped by topic might keep more pairs together. That was not tested.

### 3. Someone using it

![The report for application 13330607](demo/3-report.png)

This is the report a user gets back, here for the worked case (`demo/report.html`, made by `python -m obf.search --from-run results/2026-12-16/A-eval.json --app-id 13330607 --out demo/report.html`). It opens with what was searched: 1,199 patents in one request, the billed token count, the corpus SHA-256, time and cost. Then come the claim, split into elements, and the proposed pairs. Each pair has one row per element, giving the patent, the quote and whether the quote was found in the patent text. Pair 1 has 13 of 13 quotes checked. Pairs 2 and 3 came back with no quotes at all, and the report marks every row as not checked.

## How to use it

Search your own claims. Put one claim per paragraph in a text file, numbered or not, and give the filing date to check references against. No sample file ships; to try it, copy one claim from any patent into `my_claims.txt`.

```sh
python -m obf.search --claims my_claims.txt --filed 2013-06-11 --title 'Key escrow device' --out report.html
```

Search one of the 97 shipped applications:

```sh
python -m obf.search --app-id 13330607 --out report.html
```

Both send one whole-corpus request to Savant that chooses and quotes the pairs in one go, check every quote, and write a single HTML file with no scripts. They need `SUBQ_API_KEY` in the environment. They read the deep corpus, `data/corpus.jsonl`, once `make deep` has built it, and the shipped `data/corpus.jsonl.gz` before that. `--effort low|high|max` sets Savant's reasoning effort. The two-step version (search, then pick and quote) runs over the eval applications with `python -m obf.pick --split eval`, then `python -m obf.pick --second`.

Re-render a report from a saved run, with no API call:

```sh
python -m obf.search --from-run results/2026-12-16/A-eval.json --app-id 13330607 --out report.html
```

## Results

### Pairs that block the claim

Eval split, deep corpus. Source: `results/2026-12-19/coverage.md`.

| Arm | Who chooses the patents the picker reads | Applications | Pairs checked | Pairs that block the claim |
| --- | --- | --- | --- | --- |
| B | An embedding search keeps 40 | 25 | 64 | 20 (31%) |
| S | Savant reads all 1,199 and keeps up to 40 | running | | |
| O | The examiner's own pair, checked the same way | 25 | 25 | 5 (20%) |

The arm where Savant reads all 1,199 patents is still running. Its row goes in when its stage 2 file is in `results/2026-12-19/`.

Element by element, the embedding arm's pairs have a quote for 345 of 443 claim elements (0.78), and the examiner's own pairs for 127 of 168 (0.76). O uses the claim elements that the embedding arm's first request wrote for the same application, and one pair per application, where B has up to three (`coverage.md`).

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

- 25 applications, each run once per arm at temperature 1. There is no variance estimate. One answer on one application can change between runs; the size steps show it (`results/2026-12-19/size_steps.md`).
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
python scripts/chart.py        # demo/1-one-request.png, demo/2-split.png (PNG bytes can differ with the matplotlib version; the content does not)
python scripts/split_check.py  # results/2026-12-19/split_check.md
python -m obf.search --from-run results/2026-12-16/A-eval.json --app-id 13330607 --out demo/report.html
```

`demo/3-report.png` is a headless-browser screenshot of `demo/report.html`.

`viewer.html` loads `runs/eval/*.json` and shows each application's proposed pairs, their quotes and the checks. `DESIGN.md` is the original plan.
