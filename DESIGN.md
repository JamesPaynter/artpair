# Obviousness Finder: System Design Document

> Original plan, kept for reference. The PatentSearch and USPTO API ingestion it describes was replaced by local data files; see README.md for the current pipeline, data and metrics.

Dec 16, 2026 · @Jay Jay

## Overview

Obviousness Finder sends one pending patent application plus every granted patent in its CPC subgroup to SubQ Savant in a single request and returns the two-reference combinations an examiner would assert under 35 USC 103. It is graded against the examiner's real office action for 25 past applications.

Contest: Subquadratic Contextmaxxing, Best Document Intelligence, deadline Sat 19 Dec 18:59 Sydney. Judged on long-context use, execution, usefulness, originality.

Claim: one request replaces a multi-stage search pipeline at equal or better recall, and ranks the pair better because the model sees both references together. The eval measures that against a per-element retriever, not a naive one.

Product: pre-filing obviousness audit. A 103 rejection costs about $4,800 and 13 months per application. The audit costs about $0.30 per subclass fill and $0.03 per further application.

Out of scope: non-US offices, subclasses over 3.4M tokens, claim amendments, hosting, auth, billing.

## Functional requirements

1. Build one corpus file for a CPC subgroup and grant-date window from the PatentSearch API: title, abstract, claims, description per patent, stable order, byte-identical on rebuild.
2. Accept a target application by number or local file.
3. Send corpus + application + instructions to Savant as one request; receive JSON matching the schema: per independent claim, top-3 single references and top-3 two-reference combinations, each with element-to-reference map, verbatim quotes, and a motivation to combine.
4. Check every quote as an exact substring of the cited patent's text; flag misses.
5. Build ground truth from USPTO office action data: the reference pair in the first 103 rejection for 25 applications whose references are all in the corpus, plus 5 for tuning.
6. Retrieval baseline: split claim 1 into elements, embed patents locally, query per element, union, top-40 by summed similarity. Log the retrieved set.
7. Eval: 25 applications × 2 conditions (full context, retrieval), one CSV, one chart.
8. Viewer: one HTML page showing the claim, the tool's top combination, and the examiner's pair side by side.
9. Live-run mode printing elapsed time and token usage from the API response.

## Non-functional requirements

- Every number in the README comes from a response file in `runs/`; `hashes.txt` lists the corpus, eval set, and each response.
- Corpus is the stable prompt prefix; `prompt_cache_key` is the subclass; second request shows `cached_tokens` near corpus size.
- Inline request under 25 MiB. Pick a subclass that fits; no trimming logic.
- Retry once on 429 or 5xx, then log and skip.
- API keys from environment only; grep before push.
- Python 3.12, no GPU, under 8 GB RAM, one laptop.
- Total model spend under $15.

## Architecture

*Diagram: One Savant request reads the whole subclass; the examiner pair grades it (pipeline)*

Files on disk between stages. No database, no service. `ingest` pulls the subgroup from the PatentSearch API; `pack` writes `corpus.txt` and a three-field manifest (patent order, corpus hash, token count); `prompt` appends the application and instructions; `savant` streams the request and writes the raw response; `verify` checks quotes; `truth` builds the examiner pairs; `eval` scores and charts; `viewer` reads one run.

## Data

| Source | Endpoint | Gives |
| --- | --- | --- |
| PatentSearch API ([key](https://account.uspto.gov/api-manager/), 45 req/min) | `/api/v1/patent/`, `/api/v1/g_claim/`, `/api/v1/g_detail_desc_text/` | Metadata, claims, descriptions for granted patents by CPC subgroup and date |
| PatentSearch API | `/api/v1/publication/`, `/api/v1/pg_claim/`, `/api/v1/pg_detail_desc_text/` | Eval applications' as-filed text |
| USPTO Office Action Rejections and Citations APIs ([portal](https://developer.uspto.gov/api-catalog/uspto-office-action-rejection-api-will-be-migrated-odp)) | Rejections v2, Citations | `hasRej103` per action; cited reference numbers |

Subgroup: query counts for three candidates (H04L 9/08 siblings, G06F 21/62, A61B 5/00 subgroups), pick the one landing between 1.5M and 3.4M tokens with the most first-action 103 rejections. Description pull is one request per patent, about 30 minutes, resumable.

Leakage: the corpus grant-date window ends before the earliest eval application's office action date. Eval applications' own publications are excluded.

Packing: strip tags, collapse whitespace, drop patents with no claims. Header per patent: `=== PATENT US10123456B2 | granted 2019-03-12 ===` and `=== END ===`. Ascending grant date.

Fallback if the API key is delayed: PatentsView bulk TSVs, filtered by `g_cpc_current`.

## Savant request

Responses API, `subq-savant-1.4`, `reasoning.effort: high`, `max_output_tokens` omitted, `text.format: json_schema` with `strict: true` and `maxItems: 3`, `stream: true`, `prompt_cache_key` = subclass. Prompt order: corpus, application, task, schema. Task: split each independent claim into elements; find the best single reference; find two-reference combinations where neither alone covers all elements; quote under 60 words per element; motivate the combination from the references' own text; cite only the corpus. Rates: $0.10/M input, $0.01/M cached, $0.50/M output including reasoning ([docs](https://docs.subq.ai/using-the-api/models/)).

## Eval

| Condition | Model sees | Isolates |
| --- | --- | --- |
| A: full context | Whole subgroup, 1.5M to 3.4M tokens | The claim |
| B: retrieval | Top-40 patents from per-element queries, about 150K tokens | Context length, same model and prompt |

Metrics per application: `pair_hit@1`, `pair_hit@3` (examiner's pair in top-1 or top-3 combinations), `retrievable` (B only: both references were in the top-40), `verified` (all quotes found), tokens, time, cost. A combination with an unverified quote does not score. Eval set frozen and hashed before the first scored run; the README reports that run.

If B matches A, the README says so and the entry rests on one request replacing the pipeline.

## Cost

| Item | Cost |
| --- | --- |
| Subgroup probes and 5 tuning runs, up to 3 iterations | $2.00 |
| Condition A, 25 applications | $1.50 |
| Condition B, 25 applications | $0.50 |
| Demo takes | $0.60 |
| Contingency | $5.00 |
| **Total** | **$9.60** |

First fill of a 3.2M-token corpus is $0.33; each further application on the cached prefix about $0.05. Time to first token at 3M tokens is 30 to 45 seconds; the demo shows it.

## Code

```
obviousness-finder/
  README.md
  Makefile          # ingest, pack, truth, eval, chart
  obf/
    ingest.py       # PatentSearch API -> raw/
    pack.py         # raw/ -> corpus.txt + manifest.json
    truth.py        # USPTO OA data -> truth.jsonl
    savant.py       # one request in, JSON out, usage printed
    retrieve.py     # per-element embeddings, top-40
    verify.py       # exact substring check
    eval.py         # 25 x 2, results.csv, chart.png
  viewer.html
  tests/test_smoke.py   # 3 fixture applications, 5-patent corpus, mocked Savant
  runs/             # raw responses, hashes.txt
```

`ruff` before commit. Type hints on public functions. Frozen dataclasses for `Patent`, `Application`, `Combination`, `TruthRecord`. `pathlib`, standard `logging`. Dependencies: `httpx`, `sentence-transformers`, `numpy`, `matplotlib`. About 800 lines.

## Definition of Done

- [ ] Fresh clone, `make test` passes with no keys
- [ ] `make eval` reproduces `results.csv` from the committed `runs/` with a Savant key
- [ ] README: the two-condition numbers with n=25, `retrievable` rate, cost per application, hashes, one hero case with the examiner's pair beside the tool's
- [ ] Eval set frozen and hashed before the scored run; all 25 condition-A runs schema-valid
- [ ] `chart.png` matches `results.csv`
- [ ] Live run recorded cold with timer and token count on screen
- [ ] Screen recording of a coding agent calling the tool on a real application and acting on the result
- [ ] Video under 2:40, captions, no music; first 15 seconds stand alone
- [ ] X post with video, repo link, `@subquadratic`, `#BuiltWithSavant`, `#contest`; entry form at subq.ai/contextmax submitted; repo public, tagged `v1.0-contest`
- [ ] No API key in repo or video frames

## Schedule

- Wed 16 Dec: keys, subgroup pick, ingest, pack, truth, first real Savant request with cache confirmed, verifier.
- Thu 17 Dec: retriever, eval, chart, README, viewer, hero case. Repo submittable by midnight.
- Fri 18 Dec: record, edit, post, submit by 17:00 Sydney. Saturday is buffer.

Risks: PatentSearch key delayed (bulk TSV fallback); Office Action v2 endpoint moved (2008 to 2017 research dataset fallback); JSON invalid at 3M tokens (two-call fallback: references first, expand top 3); B ties A (report it).
