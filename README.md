# ArtPair

**Problem statement.** Given a new patent application and a pile of older patents, can a model find the two older patents an examiner would combine to reject it, and does it need to read the whole pile to do so?

ArtPair is a pre-filing obviousness audit (35 USC 103). It sends one pending patent application and a corpus of 1,199 granted US patents from CPC group H04L9/08 to SubQ Savant 1.4 in a single request. Savant returns up to three two-reference combinations that would make claim 1 obvious, with an element-by-element map and verbatim quotes. Each answer is graded against the pair of references the real USPTO examiner cited in the first 103 rejection.

**Status (16 Dec 2026):** tune (5 apps) and eval (25 apps) have run for both conditions. On eval, `single_hit@3` was A 7/25 vs B 4/25, `pair_hit` 0/25 for both, `verified_rate` A 49% vs B 88%, and B's retriever placed an examiner reference in its top 40 for only 6/25 applications. Full tables are in `runs/eval/summary.md` from the run. Results section to follow.

## The question: does Savant need to see everything at once?

| Condition | What Savant sees | Prompt |
| --- | --- | --- |
| A | All 1,199 patents (about 2.84M tokens) in one request | identical |
| B | The top 40 patents from a local embedding retriever (about 100k tokens) | identical |

Both conditions use the same model, instructions, block format and settings. Only the context changes, so any A vs B gap measures what seeing the whole corpus adds over a short-context model with retrieval.

The B retriever is deliberately not naive. It uses fastembed `BAAI/bge-small-en-v1.5` on CPU, with one vector per patent over title + abstract + the first 1,500 characters of claims. Claim 1 is split locally (no model call) on semicolons, line breaks, `comprising:` and `wherein`. Each element and the whole claim become queries. The union of each query's top 20 is ranked by best cosine score and cut to 40.

The prompt puts the corpus first, then the application, then the instructions. The packed corpus is byte-identical on every run, so in condition A every request after the first reads the corpus from SubQ's prompt cache (`prompt_cache_key` is derived from the corpus SHA-256).

## Metrics

Each is computed per condition over every application in the split. A failed call counts as a miss.

- `pair_hit@1` / `pair_hit@3`: the examiner's pair, as an unordered set, is the rank-1 combination or appears in the top three.
- `single_hit@3`: at least one examiner reference appears in a top-three combination.
- `verified_rate`: the share of returned combinations in which both references were in the context sent, and every quote is an exact substring of the cited reference's block after whitespace normalisation. Pair hits do not require verification, so `verified_rate` reports grounding separately.
- `date_violations`: combinations citing a reference filed after the application. These are dropped before ranking.
- `out_of_context`: combinations citing a reference that was not in the text sent to the model (possible only in condition B). Also dropped before ranking, so B cannot score with a reference it never saw.
- B only: `retrievable` (both examiner references among the 40) and `single_retrievable` (at least one). Together they separate retrieval misses from reasoning misses.
- Tokens (input, cached, output including reasoning) and cost per application, taken from the `usage` field of each response.

## Data

All inputs are local files, so no network ingestion is needed.

- `data/truth.json` holds 97 applications and their examiner pairs. The source is Google BigQuery `patents-public-data.uspto_oce_office_actions`, the USPTO Office of the Chief Economist office-action dataset, which covers actions mailed 2008 to mid-2017. For each application it takes the first office action with a 103 rejection citing exactly two US patents, both in H04L9/08. The actions were mailed between 2012-11 and 2016-12. The applications split into `tune` 5, `eval` 25 and `holdout` 67.
- `data/apps.jsonl.gz` holds those 97 applications as published (A1). It comes from Google Patents pages and includes title, abstract, claims and the first 3,000 characters of the description. Some publications start at a later claim number or with claim 1 cancelled. In those cases the audit targets the first pending claim.
- `data/corpus.jsonl.gz` holds 1,199 granted US patents, all classified in H04L9/08. Of these, 320 were cited by examiners in the source office actions, including all 173 distinct truth references. The other 879 are a random fill drawn from H04L9/08 grants 1976–2016. Each patent's text is limited to title, abstract, claims capped at 10,000 characters (407 patents are cut and marked `[claims truncated]`) and the first 1,000 characters of the description. It is **not** full text.

`load_corpus` and `load_applications` read either the plain `.jsonl` or the `.jsonl.gz`. The plain file wins if both exist.

## Run the offline tests

Use Python 3.10+.

```sh
pip install httpx numpy
make test
```

The tests use 6 real patents, 2 real applications and their 2 truth rows from `tests/fixtures/`, plus a mocked Savant event stream and a stub embedder. They cover the gz loaders, deterministic packing, claim splitting, retrieval ranking and caching, quote and date checks, request shape and size guards, retry and replay, and end-to-end scoring of both conditions. Nothing touches the network or downloads a model. Every quote, token count and outcome in the tests is synthetic.

## Run on Colab

`colab.md` lists the cells: clone, install, read `SUBQ_API_KEY` from Colab secrets, then `make test`, `make dry-run`, `make tune`, `make eval` and `make summary`.

| Command | Does |
| --- | --- |
| `make pack` | writes `runs/pack/corpus.txt` and `manifest.json` (SHA-256, chars, token estimate) |
| `make dry-run [SPLIT=eval]` | builds every A and B prompt, prints token counts, retrievability and a cost estimate. No API calls |
| `make tune` / `make eval` | runs condition A then B on that split |
| `make summary` | rewrites `runs/eval/summary.md` from `runs/eval/*.json` |
| `python -m obf.eval --split S --condition A\|B [--effort low\|high\|max] [--limit N] [--dry-run]` | runs one condition |

Savant is called through the OpenAI-compatible Responses API (`https://api.subq.ai/v1/responses`, model `subq-savant-1.4`). The call uses temperature 1, reasoning effort `high` by default, streaming, and strict JSON-schema output, with no output cap. The client allows up to 30 minutes between stream events because keepalives arrive about every 15 s and time to first token can reach 30–45 s at 3M tokens. It refuses any request over 3.4M estimated tokens or 25 MiB.

Every raw event stream is saved to `runs/savant/<condition>-<app>-<request hash>/response.json` before it is parsed, with `usage.json` beside it. An identical request replays from that archive, so reruns cost nothing. A 429, 5xx, dropped stream or stream without `response.completed` is retried once in a `-retry` directory. After two archived failures, delete both directories to try again. Results go to `runs/eval/<condition>-<split>.json`. Open `viewer.html` in a browser and load those files to compare, for each application, the examiner pair, A's and B's top three, the verified flags and the quotes.

## Cost

Savant rates are $0.10/M input, $0.01/M cached input and $0.50/M output including reasoning. With a corpus of about 2.84M tokens:

- The first A call is about $0.28 of input.
- Each later A call reads the cached corpus for about $0.03, plus output.
- Each B call is about $0.01 of input, plus output.

The tune A dry run estimates about $0.45 for 5 calls, assuming 20k output tokens per call. Tune and eval together, both conditions, should be a few dollars. Run `make dry-run` first for the current estimate.

## Known limitations

- Patent text is shallow. Claims stop at 10,000 characters and only the first 1,000 characters of each description are included, so a disclosure deeper in a reference is invisible to both conditions.
- The corpus is a 1,199-patent sample, not every H04L9/08 grant. More than a quarter of it is examiner-cited art, which makes the search easier than a real one.
- Application 13848464 has a truth reference (8756419) filed after the application's filing date. The date rule drops that combination, so this pair can never score.
- Examiner pairs are a noisy gold standard. Examiners pick one adequate rejection, not the best one, and other valid pairs score as misses.
- Published claims can differ from the claims the examiner rejected (preliminary amendments).
- There is one run per condition at temperature 1, and no variance estimate yet.

## Files

`obf/ingest.py` (loaders), `obf/pack.py` (corpus text), `obf/savant.py` (request, guards, parsing), `obf/retrieve.py` (condition B), `obf/verify.py` (quotes and dates), `obf/eval.py` (CLI, scoring, summary), `viewer.html`, `colab.md`, `tests/`. `DESIGN.md` is the original plan. Its PatentSearch and USPTO API ingestion was replaced by the local data above.
