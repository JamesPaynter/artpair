# ArtPair

ArtPair searches a corpus of patents for prior art against a single patent claim. It returns pairs of earlier patents that together disclose every element of the claim, and it verifies each pair with exact quotations from the patent text. It was built with SubQ Savant 1.4 for the Contextmaxxing contest.

## Summary of results

The evaluation used 25 real US patent applications. Each method proposed three pairs per claim, and every pair was scored by the same verification step.

| Method | Pairs verified as blocking | Claims with at least one blocking pair | Median time per claim | Cost per claim |
| --- | --- | --- | --- | --- |
| **Savant 1.4 reads all 1,199 patents in one request** | 22 | 12 of 25 | 3.5 min | $0.05 |
| GPT Astra 6.3 at maximum effort (Codex) searches the patents as files | 36 | 18 of 25 | 8.8 min | about $4.00 |
| Embedding search selects 40 patents, then Savant 1.4 reads those | 20 | 12 of 25 | 2.9 min | $0.02 |
| The pair cited by the patent examiner | 5 | 5 of 25 | | |

GPT Astra 6.3 found blocking pairs for more claims. Savant 1.4 needed one request per claim, cost about 80 times less, and was about 2.5 times faster.

## The challenge

The contest asks for a project that depends on Savant processing a large context in a single request, in a way that a short-context model with retrieval could not match.

The task we chose is prior-art search for obviousness. A patent claim consists of several elements. Under 35 U.S.C. 103, an examiner can reject a claim as obvious by citing two earlier patents that together disclose every element. We call such a pair a blocking pair. Given one claim and a corpus of 1,199 earlier patents, the task is to find blocking pairs.

## The model

Savant 1.4 has a context window of about 4 million tokens. That is large enough to hold the entire corpus in one request.

![All 1,199 patents in one request](demo/1-one-request.png)

ArtPair uses the model in two steps.

| Step | Description |
| --- | --- |
| 1. Propose | Savant receives all 1,199 patents and the claim in one request of about 3.84 million input tokens. It returns up to 30 candidate pairs as patent numbers. The corpus is not filtered beforehand. The median request takes 211 seconds and costs $0.048 at list price with the corpus cached. |
| 2. Verify | For each candidate pair, a separate short request reads the two patents in full. For every claim element it must return an exact quotation from one of the two patents, or state that the element is not disclosed. Code then confirms that each quotation appears verbatim in the patent text. |

A pair is counted as blocking only if every claim element has a verified quotation. This is the only metric used in this document.

The model is `subq-savant-1.4`, called through the Responses API. The code for step 1 is in `obf/pick.py`. The code for step 2 is in `obf/requote.py` and `obf/verify.py`.

## Why we chose this task

A blocking pair consists of two documents that are relevant only in combination. The primary reference discloses most of the claim elements. The secondary reference discloses the remaining ones. The value of the secondary reference depends on what the primary reference lacks, so the two cannot be assessed independently.

Conventional retrieval scores each document separately. Our hypothesis was that a model with the whole corpus in context could match the two references wherever they appear in the corpus, and that a method limited to a subset of the corpus could not.

## Results

The table below covers the first three pairs per claim for all 25 claims. Every method was scored by the same verification step.

| Method | Blocking pairs / pairs verified | Claims with at least one blocking pair |
| --- | --- | --- |
| GPT Astra 6.3 at maximum effort (Codex), file search | 36 of 71 | 18 of 25 |
| Savant 1.4 reads all 1,199 patents | 22 of 63 | 12 of 25 |
| Embedding search selects 40 patents, then Savant 1.4 reads those | 20 of 64 | 12 of 25 |
| The pair cited by the patent examiner | 5 of 25 | 5 of 25 |

- Savant and the embedding-search baseline performed equally. Each found a blocking pair for 12 of the 25 claims.
- GPT Astra 6.3 performed better. It found a blocking pair for 6 claims where Savant found none, and there was no claim where Savant found one and Astra did not (paired test, p = 0.03, not corrected for the 21 tests reported in `results/2026-12-19/blocks-common.md`).
- Savant was faster and cheaper. It used one request per claim, compared with an average of 47 shell commands for Astra. It read 3.84 million input tokens per claim, compared with 5.0 million. It cost about $0.05 per claim, compared with about $4.00.
- For reference, we ran the pairs cited by the real examiners through the same verification step. They passed for only 5 of the 25 claims. The step accepts only word-for-word quotations, and examiners often rely on drawings or on what a skilled reader would infer. A pair that fails verification is therefore not necessarily a poor pair.

Savant returns up to 30 pairs per claim. When the first 10 pairs are verified instead of the first 3, 54 of 178 pairs are blocking, and they cover 14 claims.

### Agreement with the examiners

The verification step shows that a pair blocks the claim. It does not rank blocking pairs by quality. As an external indication of quality, the table shows how many of each method's blocking pairs contain one of the two patents that the examiner cited for the same claim.

| Method | Blocking pairs | Contain a patent cited by the examiner |
| --- | --- | --- |
| Savant 1.4 reads all 1,199 patents, first 3 pairs | 22 | 6 (27%) |
| GPT Astra 6.3 at maximum effort (Codex), first 3 pairs | 36 | 7 (19%) |
| Embedding search selects 40 patents, first 3 pairs | 20 | 3 (15%) |
| Savant 1.4 reads all 1,199 patents, first 10 pairs | 54 | 17 (31%) |

### Effect of splitting the corpus

We examined those 54 blocking pairs to determine whether a method without the full corpus in context could have found them.

![The same claim through an embedding search that keeps 40 patents](demo/2-split.png)

- 43 of the 54 pairs include at least one patent that was not among the 40 patents selected by the embedding search.
- If the corpus is sorted by patent number and divided into equal parts that are processed separately, a pair can be found only when both patents fall in the same part. The table shows how many of the 54 pairs remain findable.

| Patents per part | Number of parts | Blocking pairs still findable |
| --- | --- | --- |
| 40 | 30 | 3 of 54 |
| 120 | 10 | 10 of 54 |
| 300 | 4 | 16 of 54 |
| 600 | 2 | 34 of 54 |
| 1,199 (not split) | 1 | 54 of 54 |

## Conclusion

A single Savant request finds verified blocking pairs for about five cents and 3.5 minutes per claim. It matches an embedding-retrieval pipeline on the number of claims covered and returns a different set of pairs: 43 of its 54 blocking pairs contain a patent that pipeline never retrieved.

An agent that searches the corpus step by step, GPT Astra 6.3 at maximum effort, covers more claims (18 of 25 against 12). It does so at about 80 times the cost and 2.5 times the time per claim, and it needs an agent loop of about 47 commands where Savant needs one request.

A claim can be decomposed into elements, and each element can be searched for separately. That is why iterative search performs well on this task, and it marks the limit of what the large context window contributes here: lower cost, lower latency and a simpler system, with every reported pair verified by exact quotation.

## Future work

- A corpus with one known answer per claim. In the current corpus many different pairs can block the same claim, so the methods are compared by how many verified pairs they find. A stricter benchmark would prune the corpus: remove every patent that appears in a verified blocking pair other than the examiner's, so that the pair cited by the examiner is the only known answer for each claim. Each method would then be scored on whether it returns that pair.
- Savant at reasoning effort "max", for a like-for-like comparison with GPT Astra 6.3.
- An independent grader, a second model or a patent professional, to assess whether each quotation discloses its claim element.
- A stronger retrieval baseline, for example an index built from model-written summaries of each patent.

## Usage

![The report for one claim](demo/3-report.png)

```sh
pip install httpx numpy
export SUBQ_API_KEY="<your key>"   # your SubQ API key
python -m obf.search --claims my_claims.txt --filed 2013-06-11 --title 'Key escrow device' --out report.html
```

The report lists each pair, states whether it is blocking, and shows the quotation that supports every claim element. This command uses an earlier single-request version, in which Savant selects and quotes the pairs in one request. The following command renders the worked example from the two-step method without calling the API:

```sh
python -m obf.search --from-run results/2026-12-19/PP-pairs.requote.json \
  --request results/2026-12-19/PP-eval.json --app-id 13444483 --out report.html
```

The offline tests run with `make test`.

## Limitations

- The evaluation covers 25 claims with one run per method. It cannot distinguish small differences.
- Savant ran at reasoning effort "high" and GPT Astra 6.3 at "max". Savant was not tested at "max".
- GPT Astra 6.3 ran on a Codex subscription. The figure of $4.00 is its token usage priced at OpenAI's list rates: 5.0 million input tokens per claim, of which 4.9 million were cached, and 19,000 output tokens, at $8, $0.40 and $40 per million tokens (`usage` in `results/2026-12-19/D-eval.json`). Savant's cost is its list price with the corpus cached.
- Time and cost refer to the step that proposes pairs. The verification step is identical for every method and is not included.
- The embedding search is a simple baseline. A stronger index would retrieve some of the 43 pairs it missed. This was not tested.
- The verification step confirms that a quotation appears in the patent. Whether the quotation actually discloses the claim element is decided by Savant. No second model or human reviewer assessed this.
- The whole-corpus request contains each patent's claims and the first 8,528 characters of its description. The verification step reads up to 120,000 characters of each description.
- The corpus is a sample of 1,199 patents from one field, cryptographic key management, and 320 of them were cited by an examiner in some application. A real search is harder.
- A blocking pair is a lead for a person to review. It is not legal advice.

## Repository layout

| Path | Contents |
| --- | --- |
| `results/2026-12-19/blocks-common.md`, `blocks.md`, `blocks-all-pairs.md`, `split_check.md` | All counts reported above, with per-claim rows. Regenerated by `sh scripts/make_tables.sh` |
| `results/2026-12-19/` | Per-claim result files for every method |
| `docs/details.md` | Extended documentation: how the figures were produced, the 16 December run, and reproduction steps |
| `docs/figures/` | The flowcharts shown below |
| `data/` | The 1,199 patents, the 25 claims, and the examiners' cited pairs |
| `obf/` | Source code |
| `demo/` | Images, the example report, the replay application, and the video build |
| `tests/` | Offline tests |

## How each method works

### The two Savant methods side by side

Both methods send their candidate pairs to the same verification step.

![The embedding-search method and the whole-corpus method, both scored by the same verification step](docs/figures/artpair-1-routes-compared.png)

### Savant 1.4 reads the whole corpus

![Whole-corpus method](docs/figures/artpair-2-big-route.png)

### Embedding search selects 40 patents, then Savant 1.4 reads those

![Embedding-search method](docs/figures/artpair-3-small-route.png)

### GPT Astra 6.3 (Codex) searches the patents as files

```mermaid
flowchart TD
  A["One claim and a folder containing the 1,199 patents as files"] --> B["GPT Astra 6.3 at maximum effort runs shell commands: search, open, read"]
  B -->|"about 47 commands and 22 files opened per claim"| B
  B --> C["Up to 3 candidate pairs"]
  C --> D["Verification, once per pair"]
  D --> E(["Blocking pairs"])
```

### Verification, applied to every pair

![Verification step](docs/figures/artpair-4-checker.png)
