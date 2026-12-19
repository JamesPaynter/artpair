# ArtPair

ArtPair reads one patent claim and proposes pairs of older patents that, read together, may disclose every part of it. This is the two-reference combination a US examiner uses to reject a claim as obvious (35 USC 103). It is for patent attorneys, inventors and searchers who want a short list to read before filing. It is a search aid. It proposes candidates for a person to read, quotes the passages it relies on, and checks each quote against the patent text. It is not legal advice, and it misses references.

## How Savant is used

One request per claim. All 1,199 patents in the corpus go to SubQ Savant 1.4 in a single prompt, with the claim after them. Nothing sits between the corpus and the model: no chunking, no retriever, no summaries. Every patent is in Savant's input, and it returns up to three pairs. For each pair it maps every claim element to one of the two patents and quotes the passage.

On 16 Dec each of these requests was billed between 2,170,829 and 2,174,361 input tokens (`usage.input_tokens` in `results/2026-12-16/A-eval.json`). The corpus text is the same in every request, so Savant can read it from its prompt cache. 23 of the 25 calls did (`usage.cached_tokens` in the same file).

On 19 Dec the descriptions were made longer, and one request with all 1,199 patents was billed 3,840,040 input tokens (`results/2026-12-19/size_steps.md`).

The call is the Responses API at `https://api.subq.ai/v1/responses`, model `subq-savant-1.4`, reasoning effort `high`, temperature 1, streaming, with a strict JSON schema for the answer (`obf/savant.py`).

## Demo

The worked case is application 13330607, *Memory storage apparatus, memory controller and password verification method*, filed 2011-12-19. The examiner's obviousness rejection cited US7565702 and US8494169 (`data/truth.json`). ArtPair audits claim 1, the first pending claim as published.

### 1. What was fed to Savant in one request

![All 1,199 patents in one request for application 13330607](demo/1-one-request.png)

Every square is a patent, and all 1,199 were sent. The request was billed 2,174,361 input tokens. Savant put US8494169, one of the examiner's two references, in its rank 1 pair, beside US7069447. All 13 of that pair's quotes were found word for word in the patent text. It did not propose US7565702, the examiner's other reference. Source: `results/2026-12-16/A-eval.json`.

This is one call at temperature 1. On the deep corpus the same application named US7565702 at 309 patents, neither reference at 618, and US8494169 at 927 and at all 1,199 (`results/2026-12-19/size_steps.md`). One answer on one application can flip between runs.

### 2. What breaks when the same input is split

We split the input two ways.

**Split by retrieval.** Arm B sends Savant only the 40 patents an embedding retriever ranks closest to the claim. Everything else about the request is the same.

![The same application through the retriever's 40 patents](demo/2-split.png)

For 13330607, neither of the examiner's references was in the 40. No answer from that request could name one, and none did. Across the 25 eval applications, the 40 held at least one examiner reference for 6 and both for 0. Whole-corpus requests proposed an examiner reference for 7 applications. For 4 of those 7, the reference Savant found was not in the retriever's 40: 13330607, 13677451, 13791462 and 14307594. Sources: `results/2026-12-16/A-eval.json` and `B-eval.json`, counted by `python scripts/chart.py`.

**The 6 of 25 will not change in the deep run.** The retriever never reads descriptions. It embeds each patent's title, abstract and the first 1,500 characters of its claims (`index_text` in `obf/retrieve.py`). The deep run makes only the descriptions longer. The retriever's input is the same, so it picks the same 40, and an examiner reference is still in the 40 for 6 of 25 applications. Savant gets longer text for those 40, so what arm B proposes can change. What it is able to see cannot.

**Split into pieces.** Cut the corpus, sorted by patent number, into pieces of N patents. A request that holds one piece can only propose a pair from that piece. This table counts the applications where the examiner's two references land in the same piece (`results/2026-12-19/split_check.md`, from `python scripts/split_check.py`):

| Patents per piece | Pieces | Both references in one piece |
| --- | --- | --- |
| 40 | 30 | 1/25 (4%) |
| 120 | 10 | 6/25 (24%) |
| 300 | 4 | 9/25 (36%) |
| 600 | 2 | 15/25 (60%) |
| 1,199 | 1 | 25/25 (100%) |

This counts what a request could see, not what Savant found. With the whole corpus in one request, Savant proposed the examiner's exact pair for 0 of 25 applications on 16 Dec. So the table shows a limit that splitting puts on any system. It is not a gain we measured. Pieces grouped by topic might keep more pairs together. That was not tested.

### 3. Someone using it

![The report for application 13330607](demo/3-report.png)

This is the report a user gets back, here for the worked case (`demo/report.html`, made by `python -m obf.search --from-run results/2026-12-16/A-eval.json --app-id 13330607 --out demo/report.html`). It opens with what was searched: 1,199 patents in one request, the billed token count, the corpus SHA-256, time and cost. Then come the claim, split into elements, and the three proposed pairs. Each pair has one row per element, giving the patent, the quote and whether the quote was found in the patent text. Pair 1 has 13 of 13 quotes checked. Pairs 2 and 3 came back with no quotes at all, and the report marks every row as not checked. The last section shows the examiner's actual pair. It appears only when the claim comes from one of the shipped applications, because someone searching a new claim would not have it.

## How to use it

Search your own claims. Put one claim per paragraph in a text file, numbered or not, and give the filing date to check references against. No sample file ships; to try it, copy one claim from any patent into `my_claims.txt`.

```sh
python -m obf.search --claims my_claims.txt --filed 2013-06-11 --title 'Key escrow device' --out report.html
```

Search one of the 97 shipped applications:

```sh
python -m obf.search --app-id 13330607 --out report.html
```

Both send one whole-corpus request to Savant, check every quote, and write a single HTML file with no scripts. They need `SUBQ_API_KEY` in the environment. They read the deep corpus, `data/corpus.jsonl`, once `make deep` has built it, and the shipped `data/corpus.jsonl.gz` before that. `--effort low|high|max` sets Savant's reasoning effort.

Re-render a report from a saved run, with no API call:

```sh
python -m obf.search --from-run results/2026-12-16/A-eval.json --app-id 13330607 --out report.html
```

## Results

The headline metric changed after the first results on 16 Dec, when the exact-pair score came back zero for both arms. The numbers we lead with now are `single_hit@3`, an examiner reference in the top three pairs, and `verified_rate`, the share of pairs whose quotes all check out.

### 16 Dec: shallow corpus, eval split

![Examiner references sent and proposed, by arm](demo/chart.png)

Sources: `results/2026-12-16/summary.md`; the out-of-context row is `metrics.out_of_context` in `A-eval.json` and `B-eval.json` in the same folder.

| Metric | A: whole corpus | B: top 40 by retrieval |
| --- | --- | --- |
| Applications | 25 | 25 |
| Failed calls (scored as misses) | 0 | 0 |
| pair_hit@1 | 0/25 (0%) | 0/25 (0%) |
| pair_hit@3 | 0/25 (0%) | 0/25 (0%) |
| single_hit@3 | 7/25 (28%) | 4/25 (16%) |
| Both examiner references in context | all | 0/25 (0%) |
| At least one examiner reference in context | all | 6/25 (24%) |
| verified_rate (combinations) | 26/53 (49%) | 50/57 (88%) |
| date_violations (dropped) | 1 | 0 |
| out_of_context (dropped) | 5 | 1 |
| Input tokens (cached) | 54,296,064 (49,909,632) | 1,907,862 (0) |
| Output tokens | 449,099 | 421,941 |
| Cost | $1.16 ($0.046/app) | $0.40 ($0.016/app) |

What this says:

- **The two arms cannot be told apart at 25 applications.** A found an examiner reference for 7 and B for 4. Both found one for 2 (13091343 and 14200812). A alone found 5 and B alone found 2. That gap is too small to separate from chance.
- **B is limited by its retriever.** When an examiner reference was in its 40 (6 applications), B proposed it for 4.
- **A saw both references every time and named one for 7 of 25.** The 16 Dec corpus cut every description at 1,000 characters. The deep run tests whether more description text helps.
- **Long context finds references but quotes them loosely.** 49% of A's pairs had every quote check out, against 88% for B. A also returned 5 pairs citing a patent that was not in the request, against 1 for B. A second pass that re-reads only the two nominated patents in full and quotes them again is built for this gap (`obf/requote.py`). It has not been run yet.

### 19 Dec: deep corpus

The deep corpus gives every patent the same description cut, 8,528 characters (`data/corpus_deep.json`). The eval batch is still running. Its results go here when `results/2026-12-19/A-eval.json` and `B-eval.json` land.

#### Size steps

Application 13330607, whole-corpus arm, one call per step at temperature 1. Each step holds the examiner's two references plus fill in a fixed order unrelated to content. Source: `results/2026-12-19/size_steps.md`.

| Patents | Billed input tokens | Estimated input tokens | Seconds | Examiner reference in the top three | Pairs kept, every quote verified |
| --- | --- | --- | --- | --- | --- |
| 309 | 977,321 | 981,471 | 272 | yes, US7565702 | 1 of 2 |
| 618 | 1,965,520 | 1,966,779 | 287 | no | 0 of 2 |
| 927 | 2,951,805 | 2,954,026 | 511 | yes, US8494169 | 0 of 1 |
| 1,199 | 3,840,040 | 3,841,435 | 463 | yes, US8494169 | 0 of 1 |

- All 1,199 patents fit in one request: 3,840,040 billed input tokens. The estimate, request bytes divided by 5.24, was within 0.5% of the bill at every step.
- None of the four calls was served from the prompt cache.
- No step found the examiner's exact pair. At 927 and 1,199 patents the model returned the same pair, US8315394 with US8494169, and its quotes did not all verify.
- Time ranged from 272 to 511 seconds and did not grow steadily with size.

## How the numbers were made

**Answer key.** For each application, the examiner's pair comes from the first office action with an obviousness (103) rejection citing exactly two US patents, both in CPC group H04L9/08 (key management in cryptographic protocols). Source: the USPTO Office of the Chief Economist office-action data on BigQuery, `patents-public-data.uspto_oce_office_actions`. That gives 97 applications in `data/truth.json`, with actions mailed 2012-11-26 to 2016-12-28. The `split` field divides them into tune 5, eval 25 and holdout 67. The holdout has not been run.

**Applications.** `data/apps.jsonl.gz` holds the 97 applications as published (A1) on Google Patents. The audit targets the first pending claim. Published claims can differ from the claims the examiner rejected.

**Corpus.** `data/corpus.jsonl.gz` holds 1,199 granted US patents in H04L9/08, granted 1980 to 2016, from BigQuery `patents-public-data.patents.publications`. 320 are patents cited by an examiner anywhere in the source office actions, which covers all 173 examiner references in the answer key. The other 879 are further grants from the same group, added as fill. Claims are capped at 10,000 characters (404 patents are cut). The shipped descriptions stop at 1,000 characters.

**The uniform cut.** Every patent gets the same description length. For the deep run it is the largest cut that keeps the packed corpus under the token target, found by bisection (`obf/deepen.py`). The examiner's citations play no part in the choice, so the cut cannot favour the answer. The full descriptions were pulled once from BigQuery (`data/desc_full.sql`).

**Checks.** A quote counts as verified only if it is an exact substring of the cited patent's text as sent, after collapsing whitespace. A pair is verified only if both patents were in the request and every quote checks. Pairs citing a patent filed after the application are dropped before ranking. So are pairs citing a patent that was not in the request, so the retrieval arm cannot score with a patent it never saw (`obf/verify.py`, `obf/eval.py`).

**Metrics.** `pair_hit@k`: the examiner's two references, in either order, are the rank 1 pair (k=1) or one of the top three (k=3). `single_hit@3`: at least one examiner reference is in a top-three pair. A failed call counts as a miss. Hits do not require verified quotes; `verified_rate` reports that separately.

**Runs.** One run per arm per split, temperature 1, effort `high`. Every raw response is archived under `runs/` and replays for free, so scores can be recomputed without new calls.

## Limits

- 25 applications, each run once per arm at temperature 1. There is no variance estimate, and the arms cannot be told apart.
- A single hit or miss can flip between runs. The size steps show it: application 13330607 named US7565702 at 309 patents, neither examiner reference at 618, and US8494169 at 927 and at 1,199, one call each (`results/2026-12-19/size_steps.md`). The input grew at each step, so this is not a pure repeat, but no one answer should be read as stable.
- Neither arm found the examiner's exact pair for any of the 25 applications.
- On 16 Dec descriptions stopped at 1,000 characters. A passage deeper in a patent was invisible to both arms.
- The corpus is a 1,199-patent sample, and 320 of them are examiner-cited art. That makes the search easier than a real one.
- At 2.17M tokens, only 49% of Savant's pairs had every quote check out. Every quote needs reading before use.
- Examiner pairs are a noisy answer key. An examiner picks one adequate rejection, not the best one, so other valid pairs score as misses.
- For application 13848464, one examiner reference (8756419, filed 2013-07-12) was filed after the application (2013-03-21). The date rule drops it, so that pair can never score.
- The prompt cache was cold for 2 of the 25 whole-corpus calls. Those two cost $0.226 and $0.224, against $0.027 to $0.041 for the rest (`cost_usd` in `results/2026-12-16/A-eval.json`).
- We did not compare other models, or an agent that searches the files with grep.

## How to reproduce

Offline tests, Python 3.10 or later. They use real fixture patents, a mocked Savant and no network:

```sh
pip install httpx numpy
make test
```

`colab.md` is the run sheet for the 19 Dec run: clone, install, API key, the deep corpus, a dry run (no API calls), size steps, both arms in shards, the unsharded replay, stage 2 quoting, one search, and copying the outputs into `results/2026-12-19/`. `scripts/colab_driver.py` is the script that actually ran the 19 Dec size steps and batch in Colab. Run locally, `make dry-run` also needs `pip install fastembed` for arm B's retriever, which downloads a small embedding model on first use. Identical requests replay from `runs/savant/`, so a rerun costs nothing.

The figures and tables in this file come from:

```sh
pip install matplotlib
python scripts/chart.py        # demo/chart.png, demo/1-one-request.png, demo/2-split.png (PNG bytes can differ with the matplotlib version; the content does not)
python scripts/split_check.py  # results/2026-12-19/split_check.md
python -m obf.search --from-run results/2026-12-16/A-eval.json --app-id 13330607 --out demo/report.html
```

`demo/3-report.png` is a headless-browser screenshot of `demo/report.html`.

`viewer.html` loads `runs/eval/*.json` and shows each application's examiner pair beside both arms' top three. `DESIGN.md` is the original plan.
