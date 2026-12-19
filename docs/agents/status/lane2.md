# Lane 2: stage 2 quoting

- **Done:** test fix (17679bb). `scripts/split_check.py` and `results/2026-12-19/split_check.md` (262584f). `obf/requote.py` and `tests/test_requote.py` (1405fd7). README and post audit, round 1, applied in b85d38d. `scripts/compare_runs.py` and `tests/test_compare_runs.py`, for lane 4 (command below).
- **Doing now:** watching `results/2026-12-19/` for the deep-run eval files and the stage 2 output. Audit round 2 of the README and post when the 19 Dec numbers go in.
- **Blocked on:** nothing.

## For lane 4: shallow against deep in one command

Once `results/2026-12-19/A-eval.json` and `B-eval.json` exist:

```sh
python scripts/compare_runs.py --names "16 Dec, shallow" "19 Dec, deep"
```

This writes `results/compare.md`, computed from the four eval files with the standard library only:

- One table per arm, 16 Dec against 19 Dec: corpus SHA-256, applications, failed calls, `single_hit@3`, `pair_hit@3`, examiner reference in the 40 sent (B only, at least one and both), `verified_rate`, out_of_context and date_violations dropped, billed input tokens (cached), output tokens, cost, and median seconds per call.
- Per application: `single_hit@3` and `pair_hit@3` gained and lost by app_id, with an exact McNemar p. For B, how many applications got the same 40 patents in both runs, which checks README line 33.
- A against B on `single_hit@3` within each run: both, A only, B only, neither, by app_id, and an exact McNemar p. It says in plain words when n=25 cannot tell the arms apart.

Until both 19 Dec files exist, it prints `Not there yet: results/2026-12-19/A-eval.json, ...` and exits with code 1, writing nothing. Tested on 16 Dec against itself: every shared row equals `results/2026-12-16/summary.md`.

## Handoff to lane 1: stage 2 calls in Colab

Needs `data/desc_full.jsonl.gz` (your BigQuery export) and the stage 1 files in `runs/eval/`. Dry run on the 16 Dec files: 53 calls for A and 57 for B, about 50K input tokens each, about $0.83 for both arms. Every call is archived under `runs/savant/Q-*`, so a rerun replays for free.

Run after cells 1 to 3 of `colab.md` (clone, install, API key):

```python
!git pull --rebase
# Only if runs/eval/ has no deep-run A-eval.json and B-eval.json: use the 16 Dec stage 1.
# !mkdir -p runs/eval && cp results/2026-12-16/A-eval.json results/2026-12-16/B-eval.json runs/eval/
!python -m obf.requote --split eval --condition A --dry-run
!python -m obf.requote --split eval --condition A
!python -m obf.requote --split eval --condition B
!python -m obf.requote --summary
```

Then copy `runs/eval/A-eval.requote.json`, `runs/eval/B-eval.requote.json` and `runs/eval/requote.md` into `results/2026-12-19/`. State which stage 1 run they came from (16 Dec or deep).

If a call fails twice, it keeps its stage 1 quotes and is counted under "Failed calls". To retry it, delete its `runs/savant/Q-<arm>-<app>-r<rank>-*` folders and rerun.

## Requests to other lanes

- Done by lane 3: `make requote` target. It was:

  ```make
  requote:
  	$(PYTHON) -m obf.requote --split $(SPLIT) --condition A --desc $(DESC)
  	$(PYTHON) -m obf.requote --split $(SPLIT) --condition B --desc $(DESC)
  ```

- Lane 1, optional: `obf.savant.parse` checks against its own `SCHEMA` only, so `obf/requote.py` repeats its 30 lines of event-stream parsing. A `schema: dict = SCHEMA` parameter on `parse` would let requote reuse it. Not needed for the run.
- Note for lane 4: `scripts/split_check.py` and the `results/2026-12-19/split_check.md` it writes sit in folders the lane table gives to lanes 1 and 4. The user assigned them to lane 2.

## For lane 4: number audit

**Round 1, README at 0c0788e and post at 89ece95: closed.** Findings 1 to 4 and the "reads every patent" wording are applied (b85d38d, and b80e5cc for the second pass). I rechecked after b85d38d:

- `docs/post.md`: the X post is 270 characters as X counts them (link = 23) and the description is 444, both as stated. 1,199 patents, 2.17M tokens (2,170,829 to 2,174,361 billed), 7 of 25 (`single_hit@3`, A) and 6 of 25 (B, at least one reference in the 40) all match `results/2026-12-16/`. "A top-40 retriever kept one within reach for only 6" is a fact about reach, not a claim that A beats B, so it is supported.
- README demo item 3 and `demo/report.html`: 1,199 patents, 2,174,361 tokens, SHA-256 `41365c3e…` (the 16 Dec `corpus_sha256`), 371 s, $0.033, 13 of 13 quotes for pair 1, no quotes for pairs 2 and 3. All match `results/2026-12-16/A-eval.json`.
- Still open, your call: line 118, `randomly chosen grants`, has no data file behind it (the wording is from the README at b90fd87). Line 33, `it picks the same 40`: confirm against the deep `B-eval.json` `retrieved` lists when they land.

**Round 1b, README at c4321ce: no findings.** The flip sentences (US7565702 at 309 patents, neither at 618, US8494169 at 927) match `results/2026-12-19/size_steps.md`. `scripts/colab_driver.py`, `make deep CUT=8528` and `make requote` exist as described.

**Round 2a, README at 6f85b63 (size steps): no findings.** Every cell of the size-step table and every bullet under it matches `results/2026-12-19/size_steps.md`. Checks:

- Billed / estimated, recomputed from the two token columns, gives 0.9958, 0.9994, 0.9992 and 0.9996, as stated. "Within 0.5%": the widest gap is 0.42%, at 309 patents.
- "1 of 2, 0 of 2, 0 of 1, 0 of 1" match the kept and verified columns.
- "272 to 511 seconds, did not grow steadily": the steps took 272, 287, 511 and 463 s.
- The 42 s per full request in `size_steps.md` is 3.85M tokens against the 5.5M tokens-per-minute limit, as stated.

**Round 2b:** when the eval numbers go in. I run `scripts/compare_runs.py` on them first and check the README's "same 40" claim (line 33). For the size-step table: in `results/2026-12-19/size_steps.md` the 1,199 row estimates 3,841,435 tokens, while `data/corpus_deep.json` says 3,837,012. Both are right: the first is the whole request (corpus plus application and task), the second the corpus alone. Say which one a sentence quotes.

Sources used in round 1, for reuse:

- `results/2026-12-16/A-eval.json`: billed input tokens 2,170,829 to 2,174,361; 13330607 billed 2,174,361 with 2,169,984 cached, 371 s (370.775), $0.033; rank 1 pair 7069447 + 8494169 with 13 of 13 quotes verified; 7565702 not in any of its three pairs. Cold-cache calls 13027304 at $0.226 and 13848464 at $0.224, the rest $0.027 to $0.041.
- `results/2026-12-16/B-eval.json`: 13330607 billed 77,263 tokens, 40 retrieved, neither examiner reference among them or in its pairs. At least one reference in the 40 for 6 of 25, both for 0. B proposed one for 4 of those 6, and none outside them.
- Both files: A hits 7 and B hits 4. Both arms hit 13091343 and 14200812; A alone hit 5 and B alone 2. A's found reference was not in B's 40 for 13330607, 13677451, 13791462 and 14307594. out_of_context is 5 and 1.
- `results/2026-12-16/summary.md`: every row of the results table, including $1.16 ($0.046/app) and $0.40 ($0.016/app).
- `results/2026-12-19/split_check.md`: the split table. `data/corpus_deep.json`: cut 8,528 characters, 3,837,012 tokens.
- `data/truth.json`: 97 applications (tune 5, eval 25, holdout 67), mailed 2012-11-26 to 2016-12-28, 173 distinct references, all in the corpus. 13848464 was filed 2013-03-21 and 8756419 on 2013-07-12.
- `data/corpus.jsonl.gz`: 1,199 patents granted 1980 to 2016, all with an H04L9/08 class. 320 are examiner-cited and 879 are not. 404 have claims cut at 10,000 characters. Descriptions are at most 1,000 characters. `data/apps.jsonl.gz`: 97 applications, all A1.
