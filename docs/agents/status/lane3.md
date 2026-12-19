# Lane 3 status

- **Done:** `obf/report.py` and `obf/search.py`, all three ways in, 16 offline tests (see `git log -- obf/search.py`). `Makefile` and `colab.md` for the 19 Dec run:
  - New targets: `size-step N=…` (13330607 alone: it is the eval split's 4th application, so `--limit 4 --shard 3/4`), `eval-a` and `eval-b` (whole arm, or one shard with `SHARD=i/n`), `requote` (lane 2's lines), `search` (`APP ?= 13330607`), and `deep` now takes `CUT=8528` to rebuild the committed corpus.
  - `colab.md` "19 Dec run": the "do not start while lane 1's driver runs" line, then 11 cells in the driver's order: clone and test, key and Drive link for `runs/`, `make deep CUT=8528` with the SHA compared against `data/corpus_deep.json`, dry run, size steps 309/618/927/1,199 with billed vs estimate and the 2% stop line, A in 5 shards and B in 3 in the background, a wait cell, the unsharded replay per arm, requote, search, and the copy into `results/2026-12-19/`. The cells compile under IPython's transformer, and the size-step cell ran offline against a mocked API at 0.4% under (four rows) and 3% over (stops at 309 with the refit command). Nothing was sent to Savant.
  - `colab.md` now matches `scripts/colab_driver.py` (eb5e0a6): the full size step runs with no limit (`make size-step N=0`, the new default), the stop rule is the driver's (projected full request plus 60,000 output tokens must fit the 4M window), logs are named `A0`…`B2`, and the replay pass first deletes unfinished attempts so it retries them. The last section lists the four ways the cells differ from the driver. The warning line stays until lane 1's batch ends.
  - `colab.md` cell 9 is now lane 2's sharded stage 2 (8a72e36): 9a B in 8 shards once `B-eval.json` exists, 9b A in 8 shards `--from` the 16:00 interim, 9c B's plain run writes the file, 9d A in 16 shards after the final `A-eval.json`, then A's plain run. One addition to lane 2's cells: 9d first waits for any 9b shards still running, so the two sets never send the same request at once (both would write the same `runs/savant/Q-…` folder). The Makefile `requote` target is marked serial, for replays only.
- **Done, for lane 4's demo item 3:** `--from-run` renders stage 2 files, with `--request` for files that lack the request's facts, such as `PP-pairs.requote.json` (it has no model, SHA-256, tokens, time or title). See "For lane 4: demo/report.html" below.
- **Doing now:** nothing. Stood down after the last fresh-clone check (8b03e23, pass), as the orchestrator asked.
- **Blocked on:** nothing.
- **Notes for lane 1:**
  - `make search APP=13330607` sends the same bytes as the eval's call for 13330607, so it replays that answer at no cost. For a fresh call, run it before the batch or use `--claims`.
  - Three B shards that start without a cached `runs/retrieve/corpus_emb.npy` each compute it and write the same file. Running the B dry run first avoids that.

## For lane 4: demo/report.html

```
python -m obf.search --from-run results/2026-12-19/PP-pairs.requote.json \
  --request results/2026-12-19/PP-eval.json --app-id 13444483 --out demo/report.html
```

No API call. What the page shows, checked against the 16:47 files:

- Header, all from `PP-eval.json`: 1,199 patents in one request, 3,836,565 tokens in as billed, 189 s, US$0.045, model `subq-savant-1.4`, corpus SHA-256 `947997927b8c…`. One more line for the second pass: 10 more requests, one per pair, 253,887 tokens in, 784 s, US$0.063.
- The claim and its 6 elements (from arm B's stage 1, as the stage 2 file holds them).
- "3 of 10 checked pairs block the claim: pairs 2, 6 and 8. The request proposed 29 pairs. The second pass checked the 10 below; the other 19 were not checked and are not shown." Then the definition: "A pair blocks the claim when every claim element is quoted from one of the two patents and every quote is checked against the patent text, found word for word in the patent it names."
- The 10 pairs in rank order, headed "Pair <rank>: US… + US…". Each opens with a verdict: "Blocks the claim. All 6 elements are quoted from the pair, and every quote is checked." (ranks 2, 6, 8), or "Does not block: n of 6 elements have no checked quote." Then the second-pass quotes, one row per element with ✓ Checked or ✗ Not checked (46 and 14 over the 10 pairs).
- No examiner section and no examiner marks. "Blocks" is lane 2's field exactly: `verified_v2` true and no `error_v2`. A pair whose second pass failed says so and does not count.

The PP files are the 16:47 snapshot. When the orchestrator refetches them, run the command again; if 13444483's stage 2 results change, so does the page. Until then the committed `demo/report.html` (16 Dec) differs from its README command only in the stylesheet (two new rules for the verdict); the body is byte-identical.

Without `--request`, the same command stops with "… has no model, corpus SHA-256 or billed tokens for 13444483: give the eval file of the request that proposed its pairs with --request". Stage 2 files that keep those facts (`A-interim.requote.json`, `B-eval.requote.json`) need no `--request` and now get the same blocking view.

## Render contract (for lane 5)

`obf.report.render(record: dict, meta: dict) -> str` stays as it is. Any change to it is listed here first.

- `record`: one entry of `apps` in a `runs/eval` file (or `runs/search/<id>.json`). Uses `title`, `publication` (optional), `claim_number`, `filing_date` (YYYYMMDD), `claim`, `claim1_elements`, `combinations` (each `rank`, `ref_a`, `ref_b`, `element_map` or lane 2's `element_map_v2`, `motivation`, `confidence`, `date_violation`, `in_context`), and optionally `truth`, `mail_dt`, `retrieved` (arm B).
- `meta`: `n_patents`, `sha256`, `model`, `input_tokens` (billed), `seconds`, `cost_usd`, `refs` (`{pn: {"title", "filing_date"}}`), optional `retrieved_from` (arm B corpus size). `obf.search.from_run(path, app_id)` returns a ready `(record, meta)` pair.
- Output: one HTML document, styles inline in `<head>`, no script. Body in this order:
  1. `<header>`: `h1` "Prior-art search: <title>", `p.sub`, `dl.facts` with Searched, Tokens in, Model, Corpus SHA-256, Time, Cost.
  2. `<section>` "The claim": `p.claim`, then `ol.elements`, one `li` per element.
  3. `<section>` "Proposed pairs, strongest first": `p.legend`, then up to three `section.pair`, each with `h3` "Pair n: US… + US…", `p.flags`, a Primary/Secondary `ul`, then a `table` (Claim element | Disclosed in | Quote | Check). Check cells are `td.mark.checked` "✓ Checked" or `td.mark.unchecked` "✗ Not checked".
  4. `p.note`: the search-aid line.
  5. Only when `record` has `truth`: `<section>` "For comparison: the examiner's pair", one `li` per reference ending "proposed in pair n" or "not proposed" (arm B adds "in/not in the patents sent").
- Every string from `record` and `meta` is HTML-escaped inside `render`. Do not escape it again.
- **Added for stage 2 (nothing above changed):** `meta["blocking"]` true switches section 3 to "Pairs checked in the second pass, in the model's order": a summary line, the `BLOCKS` definition, the legend, then every pair with stage 2 results in rank order, each `section.pair` with a `p.verdict` after its `h3` (`p.verdict.blocks` "Blocks the claim." or "Does not block: …"); section 5 is left out. `meta["second_pass"]` adds a "Second pass" row to `dl.facts`. `from_run` sets both for any record with `verified_v2`. `_pair(n, combo, record, refs, blocking=False)` takes the new flag as an optional fifth argument, so `demo/app/build_data.py`'s call is unchanged; `n` is now escaped. New in `obf.report`: `blocks(combo)` (stage 2's verdict) and `BLOCKS` (its wording). `STYLE` has two new rules, `.verdict` and `.blocks strong`.

## Fresh-clone check

Fresh clone of `main` at db7f9dd into `scratchpad/lane3-fresh/`, new venv on Python 3.10.18 (the README's minimum), `SUBQ_API_KEY` unset throughout, a clean shell. Commands exactly as the README writes them. Nothing was sent to Savant: no `runs/savant/` was created.

| Command | Result |
| --- | --- |
| `pip install httpx numpy` | pass |
| `make test` | pass, 35 tests (on that commit) |
| `python -m obf.search --from-run results/2026-12-16/A-eval.json --app-id 13330607 --out report.html` | pass |
| same with `results/2026-12-16/B-eval.json` | pass (says the request held 40 of 1,199, and both examiner references were not in them) |
| `python -m obf.search --claims my_claims.txt --filed 2013-06-11 --title 'Key escrow device' --out report.html` | stops at "Set SUBQ_API_KEY in the environment", as it should without a key |
| `python -m obf.search --app-id 13330607 --out report.html` | same, stops at the key check |
| `make dry-run` | **fail** at arm B: "Condition B needs fastembed: pip install fastembed". Arm A passes. After `pip install fastembed` it passes, no API calls. |
| `make summary` | pass; prints "No results yet." because a fresh clone has no `runs/eval/`. That is right where the README places it, after `make eval`. |
| `pip install matplotlib`, `python scripts/chart.py` | pass. The three PNGs match the committed ones in size and content; bytes differ because font rendering differs by matplotlib version. |
| `python scripts/split_check.py` | pass, `results/2026-12-19/split_check.md` byte-identical |
| `python -m obf.search --from-run results/2026-12-16/A-eval.json --app-id 13330607 --out demo/report.html` | pass, `demo/report.html` byte-identical |
| `viewer.html` with the 16 Dec files, file picker from disk | pass: "Loaded A-eval, B-eval", 25 applications, 13330607 shows the examiner's pair and both columns, no console errors (headless Chromium) |
| `viewer.html` served over HTTP with the files in `runs/eval/` | pass, same view |

Fixed in my own files: a missing `--claims` or `--from-run` file gave a `FileNotFoundError` traceback. It now stops with "no such file: …" before the key check (6f6a95b, with a test).

### For lane 4: README

1. "How to reproduce", the line starting "`colab.md` lists the Colab cells that made the runs: clone, install, read `SUBQ_API_KEY` from Colab secrets, then `make dry-run` (no API calls), `make eval` and `make summary`."
   → Fix: `make dry-run` needs fastembed for arm B, and `colab.md` is now the 19 Dec run sheet. Suggested text: "`colab.md` is the run sheet for the 19 Dec run: clone, install, API key, the deep corpus, a dry run (no API calls), size steps, both arms in shards, the unsharded replay, stage 2 quoting, one search, and copying the outputs into `results/2026-12-19/`. Run locally, `make dry-run` also needs `pip install fastembed` for arm B's retriever, which downloads a small embedding model on first use. Identical requests replay from `runs/savant/`, so a rerun costs nothing."
2. Optional: under "How to use it", nothing ships a sample claims file, so `--claims my_claims.txt` needs the reader to write one. One sentence would cover it, for example "copy one claim from any patent into `my_claims.txt`".
3. Optional: next to `python scripts/chart.py`, "PNG bytes can differ with the matplotlib version; the content does not."

## Final fresh-clone check: PASS on 8b03e23

**8b03e23 (18:10: README.md and docs/details.md final): PASS.** Fresh clone into `scratchpad/lane3-final/`, a new Python 3.10.18 venv holding only what the docs install, a clean shell, no `SUBQ_API_KEY`. Every `sh` block of README.md and then docs/details.md ran as written, from the repository root as details.md line 3 says. The one line that sets the key (`export SUBQ_API_KEY="<your key>"`) was left out, so the live commands stop at the key check. No `runs/` was created: nothing was sent to Savant. `make test`: 80 tests, OK. The README now puts `pip install httpx numpy` before the search command, so the optional install note below is done.

| Command (where) | Result |
| --- | --- |
| `--from-run …PP-pairs.requote.json --request …PP-eval.json --app-id 13444483` (README and details) | pass, the same page as `demo/report.html` |
| `--claims my_claims.txt …`, `--app-id 13330607` (details) | stop at "Set SUBQ_API_KEY in the environment", as they should without a key |
| `pip install httpx numpy`, `make test` (details) | pass |
| `pip install matplotlib`, `chart.py … --out demo`, the `demo/report.html` command (details) | pass. `demo/report.html` byte-identical. `chart.png` reads 22 of 63, 20 of 64, 5 of 25, matching the table. Images 1 and 2 show the same squares and text as the committed ones. PNG bytes differ only in font rendering. |
| `sh scripts/make_tables.sh` (details) | pass. `blocks.md`, `blocks-all-pairs.md`, `blocks-common.md`, `split_check.md` byte-identical to the committed files |
| Every path README.md and details.md name | all on main |
| Image links | resolve: README's `demo/…` from the root; details.md's `../demo/1-one-request.png`, `2-split.png`, `3-report.png`, `chart.png` from `docs/` |
| `make dry-run` with `pip install fastembed` (details' prose) | pass on d77e7dd; `obf/` and the Makefile have not changed since |

Earlier on: 359d361 (18:01) failed because `docs/details.md` was missing; f1b70c0 added it. 8ae4192, 7bbb5c9, ecb67ce, dfc278f and 482df58 passed. 0c7211a (18:07) failed: cdd46c7 brought `D-eval.requote.json` to 25 claims while 151e621's tables still held Codex on 12, so `make test` failed `test_split_check.test_committed_table_reproduces` and `make_tables.sh` output differed. Lane 2's dfc278f fixed both. My runner's fault, not the docs': on 359d361 it ran the README's `export SUBQ_API_KEY=...` line as written, so one `--claims` request with the literal key `...` reached api.subq.ai and was refused (HTTP 401, invalid key). No real key was in that shell, so nothing was billed. The runner now leaves out any line that sets the key.

Optional, not a failure: README.md's "Someone using it" shows `--from-run` and `--claims` before any install line (that is in details.md). Someone running them in a new venv gets `No module named 'httpx'`. One clause would fix it: "after `pip install httpx numpy` (Python 3.10 or later)".

**Before the short README, ecc2c25 (main at 18:00, holding lane 4's README 65c1ef7): PASS.** Fresh clone into `scratchpad/lane3-final/`, a new Python 3.10.18 venv holding only what the README installs (`httpx numpy`, then `matplotlib`), a clean shell, no `SUBQ_API_KEY`. Every `sh` block of the README ran as written, in order. Nothing was sent to Savant.

| README command | Result |
| --- | --- |
| `pip install httpx numpy`, `make test` | pass |
| `python -m obf.search --from-run results/2026-12-19/PP-pairs.requote.json --request results/2026-12-19/PP-eval.json --app-id 13444483 --out report.html` | pass. The page says 3,836,565 tokens, 189 s, US$0.045, a second pass of 253,887 tokens, 784 s, US$0.063, "3 of 10 checked pairs block the claim: pairs 2, 6 and 8". These match the README's worked-case text. |
| `--claims my_claims.txt …` and `--app-id 13330607` | stop at "Set SUBQ_API_KEY in the environment", as they should without a key |
| `pip install matplotlib`, `chart.py … --out demo`, the `demo/report.html` command | pass. `demo/report.html` is byte-identical. `chart.png` reads 22 of 63, 20 of 64, 5 of 25, and 12/12/5 of 25 claims, the same as the README table. Images 1 and 2 show the same squares and text as the committed ones. The PNG bytes differ only in font rendering (matplotlib 3.10.9 here), as the README says. |
| `sh scripts/make_tables.sh` | pass. `blocks.md`, `blocks-all-pairs.md`, `blocks-common.md` and `split_check.md` are byte-identical to the committed ones. |
| Every file path the README names | all on main: 37 paths and 17 bare file names, including every `results/2026-12-19/` file it cites |

Results files on main: PP-eval, PP-pairs, PP-pairs.requote, B, O and D-eval hold 25 applications each; D-eval.requote and C-eval hold 12; A-interim holds 12; P and S hold 5 (stopped by design).

Optional, not a failure: "How to use it" comes before the install line, which is only under "How to reproduce". Someone following the README top to bottom in a new venv gets `ModuleNotFoundError: No module named 'httpx'` from the `--from-run` command there. A fix would be one sentence at the top of "How to use it": "Install first, with Python 3.10 or later: `pip install httpx numpy`."

The earlier checks (16:00 fresh clone, 17:56 rehearsal on 565b25b before the refetch) are in this file's history.
