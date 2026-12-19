# Work lanes

Four lanes run in parallel. Each brief in this folder is self-contained: read this page, then your own brief, then start.

| Lane | Brief | Owns | Depends on |
| --- | --- | --- | --- |
| 1 | `01-runs.md` | `obf/eval.py`, `obf/pack.py`, `obf/savant.py`, `obf/deepen.py`, `Makefile`, `colab.md`, `results/` | nothing |
| 2 | `02-quoting.md` | `obf/requote.py`, `tests/test_requote.py`, `tests/test_smoke.py` | file formats only |
| 3 | `03-use-it.md` | `obf/search.py`, `obf/report.py`, `tests/test_search.py` | file formats only |
| 4 | `04-demo-writeup.md` | `README.md`, `demo/`, `docs/post.md`, `scripts/chart.py` | results from lane 1, report from lane 3 |

## What the judges score

From https://subq.ai/contextmax: use of long context, technical execution, usefulness, originality. The page says a project that would work just as well on a small-context model will not win, and the README must say how Savant was used.

One judge asked every demo to show three things, in this order:

1. What was fed to Savant in one request.
2. What breaks when that same input is split into pieces.
3. Someone actually using it.

He also wrote that a better benchmark number alone will not win. The entry has to read as a tool a person would use, with the measurement as its evidence.

## Target layout

```
artpair/
  README.md              what it does, how Savant is used, the three demo items, results, limits
  DESIGN.md              design notes
  Makefile               test, deep, dry-run, eval, requote, search, summary
  colab.md               the exact cells that reproduce the runs
  viewer.html            side-by-side viewer for runs/eval/*.json
  obf/
    __init__.py          data classes and the archived HTTP post
    ingest.py            loaders for corpus, applications, examiner pairs
    pack.py              deterministic corpus text and token estimate
    deepen.py            deep corpus rebuild, sized to the window
    savant.py            the one whole-corpus request
    retrieve.py          arm B retriever (top 40 by embedding)
    verify.py            quote and filing-date checks
    eval.py              arms A and B, scoring, summary table
    requote.py           stage 2: exact quotes from the nominated pair      (lane 2)
    search.py            use-it path: claim in, report out                  (lane 3)
    report.py            self-contained HTML report                         (lane 3)
  data/
    corpus.jsonl.gz      1,199 patents, shallow text (shipped)
    apps.jsonl.gz        97 applications as filed
    truth.json           the examiner's two references per application
    corpus_deep.json     cut, size and SHA-256 of the deep corpus           (lane 1)
    desc_full.sql        the BigQuery statement that pulled descriptions    (lane 1)
  results/
    2026-12-16/          first run: shallow corpus, 2.17M tokens
    2026-12-19/          deep run: size steps, both arms, stage 2
  demo/                  worked case: report HTML and screenshots           (lane 4)
  docs/
    agents/              these briefs
    post.md              X post text and entry-form answers                 (lane 4)
  scripts/chart.py       results chart                                      (lane 4)
  tests/                 offline tests, mocked Savant, no network
```

`runs/` is git-ignored. It holds raw Savant responses and is large. Only small outputs are copied into `results/`.

## Rules for every lane

- Python 3.10+. Runtime dependencies stay at `httpx` and `numpy`, plus `fastembed` for arm B. `matplotlib` is allowed in `scripts/` only.
- Edit only the files your lane owns. If another lane's file needs a change, say so in your final report with the exact lines.
- Type hints on public functions, one-line docstrings, functions under 50 lines, `pathlib.Path`, frozen dataclasses. No bare `except`, no silent defaults for missing data.
- Tests run offline. `tests/test_smoke.py` has the mock Savant transport (`FakeSubQ`, `fake_api`) to copy from. `make test` passes before every push.
- Small commits with imperative subjects. Pull with rebase before pushing to `main`.
- No API keys, tokens or personal data in any file or commit.
- Every number in a document comes from a file in `results/` or `data/`. Nothing is typed from memory.
- State limits plainly. On 16 Dec the whole-corpus arm found one of the examiner's references for 7 of 25 applications and the exact pair for none.

## Shared file formats

`runs/eval/<arm>-<split>.json` (arm is `A` or `B`):

```
{split, condition, model, effort, corpus_sha256, corpus_token_estimate, metrics,
 apps: [{app_id, publication, title, filing_date, claim_number, claim, truth: [pn, pn],
         claim1_elements: [str],
         combinations: [{rank, ref_a, ref_b, motivation, confidence, verified, in_context,
                         date_violation,
                         element_map: [{element, ref, quote, verified}]}],
         usage: {input_tokens, cached_tokens, output_tokens, reasoning_tokens},
         cost_usd, seconds, run,
         retrieved: [pn]   # arm B only: the 40 patents sent
        }]}
```

Patent numbers are digit strings without `US` or kind code, for example `7536012`.

`data/desc_full.jsonl.gz` (git-ignored, built in Colab from BigQuery): one row per patent, `{publication_number: 'US-7536012-B1', description: full text}`. `obf.deepen.load_descriptions` reads it into `{pn: text}`.
