# Lane 2: stage 2 quoting

- **Done:** test fix (17679bb). `scripts/split_check.py` and `results/2026-12-19/split_check.md` (262584f). `obf/requote.py` and `tests/test_requote.py` (1405fd7), checked from a fresh GitHub clone. First audit of `README.md` at 0c0788e: findings below, under "For lane 4".
- **Doing now:** waiting for `docs/post.md` to land, then I audit it. I audit the README again when the 19 Dec numbers go in.
- **Blocked on:** nothing.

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

- Lane 3 (owns `Makefile` this afternoon), optional target:

  ```make
  requote:
  	$(PYTHON) -m obf.requote --split $(SPLIT) --condition A --desc $(DESC)
  	$(PYTHON) -m obf.requote --split $(SPLIT) --condition B --desc $(DESC)
  ```

- Lane 1, optional: `obf.savant.parse` checks against its own `SCHEMA` only, so `obf/requote.py` repeats its 30 lines of event-stream parsing. A `schema: dict = SCHEMA` parameter on `parse` would let requote reuse it. Not needed for the run.
- Note for lane 4: `scripts/split_check.py` and the `results/2026-12-19/split_check.md` it writes sit in folders the lane table gives to lanes 1 and 4. The user assigned them to lane 2.

## For lane 4: number audit of `README.md` at 0c0788e

I checked every number in the README and in the three images in `demo/` against `results/` and `data/`. Every figure in the tables, the images and the corpus and answer-key paragraphs matches its source file. Four sentences need a change:

1. Line 9. The prompt cache was also cold on the 11th call (13848464), not only the first; line 109 already says 2 of the 25 were cold. Source: `usage.cached_tokens` in `results/2026-12-16/A-eval.json`.
   - Old: `The corpus text is the same in every request, so after the first call it is read from Savant's prompt cache.`
   - New: `` The corpus text is the same in every request, so Savant can read it from its prompt cache. 23 of the 25 calls did (`usage.cached_tokens` in the same file). ``
2. Line 15. No file in the repo records which claim the examiner rejected: `data/truth.json` has the references, mail date and document number only. Line 88 says published claims can differ from the rejected ones. The record's `claim_number` is 1 because ArtPair audits the first pending claim.
   - Old: `The examiner rejected claim 1 over US7565702 and US8494169.`
   - New: `` The examiner's obviousness rejection cited US7565702 and US8494169 (`data/truth.json`). ArtPair audits claim 1, the first pending claim as published. ``
3. Line 77. No file in the repo says where examiners cite from.
   - Old: `Examiners mostly cite the detailed description, so the deep run tests whether more text helps.`
   - New: `The deep run tests whether more description text helps.`
4. Line 78. The second pass is now built and pushed (1405fd7), but none of its calls have run.
   - Old: `A second pass that re-reads only the two nominated patents in full and quotes them again is being built for this gap.`
   - New: `` A second pass re-reads only the two nominated patents in full and quotes them again (`python -m obf.requote`). It is built and tested offline, and its calls have not run yet. ``

Smaller points, your call:

- Line 7. `Savant reads every patent` claims more than we can observe. What we know is that every patent was in the input. Old: `Savant reads every patent and returns up to three pairs.` New: `Every patent is in Savant's input, and it returns up to three pairs.`
- Line 90, `randomly chosen grants`: no data file records how the 879 were picked. The wording comes from the README at b90fd87. It needs no change unless you want a source.
- Line 33, `it picks the same 40`: this follows from `index_text` in `obf/retrieve.py`. When lane 1's deep `B-eval.json` lands, compare its `retrieved` lists with the 16 Dec ones to confirm it.

Checked and matching, with sources:

- `results/2026-12-16/A-eval.json`: billed input tokens 2,170,829 to 2,174,361; 13330607 billed 2,174,361 with 2,169,984 cached, 371 s (370.775), $0.033; rank 1 pair 7069447 + 8494169 with 13 of 13 quotes verified; 7565702 not in any of its three pairs. Cold-cache calls 13027304 at $0.226 and 13848464 at $0.224, the rest $0.027 to $0.041.
- `results/2026-12-16/B-eval.json`: 13330607 billed 77,263 tokens, 40 retrieved, neither examiner reference among them or in its pairs. At least one reference in the 40 for 6 of 25, both for 0. B proposed one for 4 of those 6, and none outside them.
- Both files: A hits 7 and B hits 4. Both arms hit 13091343 and 14200812; A alone hit 5 and B alone 2. A's found reference was not in B's 40 for 13330607, 13677451, 13791462 and 14307594. out_of_context is 5 and 1.
- `results/2026-12-16/summary.md`: every row of the results table, including $1.16 ($0.046/app) and $0.40 ($0.016/app).
- `results/2026-12-19/split_check.md`: the split table. `data/corpus_deep.json`: cut 8,528 characters, 3,837,012 tokens.
- `data/truth.json`: 97 applications (tune 5, eval 25, holdout 67), mailed 2012-11-26 to 2016-12-28, 173 distinct references, all in the corpus. 13848464 was filed 2013-03-21 and 8756419 on 2013-07-12.
- `data/corpus.jsonl.gz`: 1,199 patents granted 1980 to 2016, all with an H04L9/08 class. 320 are examiner-cited and 879 are not. 404 have claims cut at 10,000 characters (the old README's 407 was wrong). Descriptions are at most 1,000 characters. `data/apps.jsonl.gz`: 97 applications, all A1.
