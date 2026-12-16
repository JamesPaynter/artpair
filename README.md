# ArtPair

## 1. Problem statement

Given a new patent application and a pile of older patents, can a model find the two older patents an examiner would combine to reject it, and does it need to read the whole pile to do so?

Concretely: ArtPair is a pre-filing obviousness audit (35 USC 103). It takes one pending patent application and a corpus of granted US patents, asks a model for up to three two-reference combinations that would make claim 1 obvious, each with an element-by-element map and verbatim quotes, and grades the answer against the pair of references the real USPTO examiner cited in the first 103 rejection of that application.

The second half of the question is the one the Subquadratic Contextmaxxing judges ask first: does this need a model that sees the entire corpus in one request, or would a short-context model with retrieval do the same job?

## 2. Data sources

Everything the code reads is a local file under `data/`. Nothing is fetched at run time.

**Examiner ground truth: `data/truth.json` (97 applications).**
Source: Google BigQuery, `patents-public-data.uspto_oce_office_actions`, the USPTO Office of the Chief Economist dataset of office actions mailed 2008 to mid-2017, with the citations each action makes. For each application the first office action containing a 103 rejection that cites exactly two US patents, both classified in CPC group H04L9/08 (key distribution / key management in cryptographic protocols), gives the truth pair. Actions were mailed 2012-11 to 2016-12. Applications whose own granted patent is in the corpus were excluded. The 97 are split with a fixed seed into `tune` 5, `eval` 25 and `holdout` 67.

**Application text: `data/apps.jsonl.gz` (97 applications).**
Source: the A1 publication page on Google Patents for each application. Holds title, abstract, the claims as published, and the first 3,000 characters of the description. Where claim 1 is cancelled or the publication starts at a later claim, the audit targets the first pending claim. Published claims can differ from the claims the examiner actually rejected (preliminary amendments), which is a known noise source.

**Prior-art corpus: `data/corpus.jsonl.gz` (1,199 granted patents).**
Source: Google BigQuery, `patents-public-data.patents.publications`, restricted to US grants in H04L9/08, 1976–2016. The corpus is every patent cited by an examiner anywhere in the source office actions (320, which includes all 173 distinct truth references) plus 879 randomly chosen H04L9/08 grants as fill. Each patent carries title, abstract, claims capped at 10,000 characters (407 patents are cut and marked `[claims truncated]`), and the first 1,000 characters of the description. **It is not full text.** The full group would be roughly 23M tokens even at abstract-plus-claims depth, and roughly 170M at full text, so a sample was unavoidable; the depth cut was a choice made to fit 1,199 patents under the model's window and is discussed under limitations.

The raw BigQuery result rows (with 3,000-character descriptions) and the examiner-pair table are kept outside the repo; the shipped files are derived from them.

## 3. Experiment setup

One task, one prompt, one output schema, one scorer. The arms differ in which model answers and what text it is given.

| Arm | Model | What the model sees | Status |
| --- | --- | --- | --- |
| A | SubQ Savant 1.4 | All 1,199 patents in one request, ~2.17M tokens as counted by the API | run (tune + eval) |
| B | SubQ Savant 1.4 | The top 40 patents chosen by a local embedding retriever, ~75K tokens | run (tune + eval) |
| C | A frontier short-context LLM | The same top-40 slice as B, identical prompt and schema; optionally a second row with as much of the corpus as that model's window holds | planned |
| D | Claude Code (general agent with file tools) | The corpus as files on disk, with grep and read, told to find two patents that make claim 1 obvious and quote the passages; output forced into the same schema | planned |

A against B isolates context length on the same model. C asks whether Savant at short context is competitive with an ordinary model at short context. D is the practical alternative anyone would try first. A matched-cost variant of B (the same dollars as an A call spent on retrieval, e.g. a larger slice or several differently-framed calls) is also planned, since A costs about three times B per application with a warm prompt cache and about fourteen times without one.

**The B retriever.** fastembed `BAAI/bge-small-en-v1.5` on CPU, one vector per patent over title + abstract + the first 1,500 characters of claims. Claim 1 is split locally on semicolons, line breaks, `comprising:` and `wherein`; each element and the whole claim are queries; the union of each query's top 20 is ranked by best cosine and cut to 40. This is whole-patent retrieval over summaries, not passage retrieval over full text, and the eval shows it is the weak link in B (see results).

**The prompt.** Corpus first, then the application, then the instructions. The packed corpus is byte-identical on every run, so in arm A every request after the first reads the corpus from SubQ's prompt cache (`prompt_cache_key` is derived from the corpus SHA-256). Savant is called through the OpenAI-compatible Responses API (`https://api.subq.ai/v1/responses`, model `subq-savant-1.4`) at temperature 1, reasoning effort `high`, streaming, strict JSON-schema output, no output cap.

**Metrics.** Computed per arm over every application in the split; a failed call counts as a miss.

- `pair_hit@1` / `pair_hit@3`: the examiner's pair, as an unordered set, is the rank-1 combination or appears in the top three.
- `single_hit@3`: at least one examiner reference appears in a top-three combination.
- `verified_rate`: the share of returned combinations in which both references were in the context sent and every quote is an exact substring of the cited reference's block after whitespace normalisation. Hits do not require verification, so this reports grounding separately.
- `date_violations`: combinations citing a reference filed after the application; dropped before ranking.
- `out_of_context`: combinations citing a reference not in the text sent; dropped before ranking, so a retrieval arm cannot score with a reference it never saw.
- Retrieval arms only: `retrievable` (both examiner references in the slice) and `single_retrievable` (at least one). These separate retrieval misses from reasoning misses.
- Tokens (input, cached, output including reasoning) and cost per application, from each response's `usage`.

`pair_hit` is reported but is expected to be near zero for any system: with ~718,000 candidate pairs, the examiner's pair is one defensible rejection among many. `single_hit@3` and `verified_rate` are the headline numbers.

## 4. Results so far

Eval split, 25 applications, arms A and B, one run each at temperature 1.

| Metric | A: whole corpus | B: top-40 retrieval |
| --- | --- | --- |
| pair_hit@1 / @3 | 0/25 | 0/25 |
| single_hit@3 | 7/25 (28%) | 4/25 (16%) |
| Both truth refs in context | all | 0/25 |
| At least one truth ref in context | all | 6/25 (24%) |
| verified_rate (combinations) | 26/53 (49%) | 50/57 (88%) |
| date_violations (dropped) | 1 | 0 |
| out_of_context (dropped) | 5 | 1 |
| Input tokens (cached) | 54.3M (49.9M) | 1.9M (0) |
| Cost | $1.16 ($0.046/app) | $0.40 ($0.016/app) |

What this says:

- A found an examiner reference for 7 applications and B for 4; they overlap on 2. The difference is not statistically distinguishable at n=25.
- B is retriever-bound. The embedding retriever put an examiner reference in its top 40 for only 6 of 25 applications and never both; when it did, B's model converted 4 of 6. Retrieval over summaries misses most of what examiners cite, which is the real argument for reading everything.
- A had both examiner references in context every time and still missed 18 of 25. Whether that is a model limitation or a consequence of the 1,000-character description stubs is not yet known; an oracle check (hand the model only the examiner's two patents and ask for the element map) is the next experiment and decides whether a full-text corpus is worth building.
- Grounding degrades with context length. At 2.17M tokens, 49% of the model's quoted evidence was an exact substring of the cited patent; at 75K tokens, 88%. A also produced five combinations citing patents not in its context versus one for B.

The tune split (5 applications) is in `runs/eval/summary.md` alongside; it is too small to read anything from on its own.

## 5. Running it

Offline tests, Python 3.10+:

```sh
pip install httpx numpy
make test
```

The tests use 6 real patents, 2 real applications and their truth rows from `tests/fixtures/`, a mocked Savant event stream and a stub embedder. They cover the loaders, deterministic packing, claim splitting, retrieval ranking and caching, quote and date checks, request shape and size guards, retry and replay, and end-to-end scoring of both arms. Nothing touches the network.

On Colab, `colab.md` lists the cells: clone, install, read `SUBQ_API_KEY` from Colab secrets, then:

| Command | Does |
| --- | --- |
| `make pack` | writes `runs/pack/corpus.txt` and `manifest.json` (SHA-256, chars, token estimate) |
| `make dry-run [SPLIT=eval]` | builds every A and B prompt, prints token counts, retrievability and a cost estimate; no API calls |
| `make tune` / `make eval` | runs arm A then B on that split |
| `make summary` | rewrites `runs/eval/summary.md` from `runs/eval/*.json` |
| `python -m obf.eval --split S --condition A\|B [--effort low\|high\|max] [--limit N] [--dry-run] [--rescore]` | runs or rescores one arm |

Every raw event stream is archived to `runs/savant/<arm>-<app>-<request hash>/response.json` before parsing, with `usage.json` beside it. An identical request replays from the archive, so reruns and `--rescore` cost nothing. A 429, 5xx or dropped stream is retried once. Results go to `runs/eval/<arm>-<split>.json`; `viewer.html` loads those files and shows, per application, the examiner pair, each arm's top three, the verified flags and the quotes.

Measured costs at Savant's rates ($0.10/M input, $0.01/M cached input, $0.50/M output including reasoning): a cold A call is about $0.23, a cached A call $0.03–0.04, a B call $0.01–0.02. The prompt cache held between back-to-back calls but was lost once during the 25-call eval run; its lifetime appears to be well under 25 minutes.

## 6. Known limitations

- Patent text is shallow: claims stop at 10,000 characters and descriptions at 1,000. Examiners mostly cite the detailed description, so a disclosure deeper in a reference is invisible to every arm. This is the largest open question in the results.
- The corpus is a 1,199-patent sample, and more than a quarter of it is examiner-cited art, which makes the search easier than a real one.
- The B retriever is whole-patent embedding over summaries. Passage-level retrieval over full text, or an iterative search loop, would be a stronger baseline and is part of the planned arms.
- Application 13848464 has a truth reference (8756419) filed after the application's filing date; the date rule drops that combination, so this pair can never score.
- Examiner pairs are a noisy gold standard: examiners pick one adequate rejection, not the best one, and other valid pairs score as misses.
- One run per arm at temperature 1; no variance estimate yet. The 67-application holdout is untouched.

## 7. Files

`obf/ingest.py` (loaders), `obf/pack.py` (corpus text), `obf/savant.py` (request, guards, parsing), `obf/retrieve.py` (arm B), `obf/verify.py` (quotes and dates), `obf/eval.py` (CLI, scoring, summary), `viewer.html`, `colab.md`, `tests/`. `DESIGN.md` is the original plan; its PatentSearch and USPTO API ingestion was replaced by the local data above.
