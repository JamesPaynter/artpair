# Lane 3 status

- **Done:** `obf/report.py` and `obf/search.py`, all three ways in, 16 offline tests (see `git log -- obf/search.py`). `Makefile` and `colab.md` for the 19 Dec run:
  - New targets: `size-step N=…` (13330607 alone: it is the eval split's 4th application, so `--limit 4 --shard 3/4`), `eval-a` and `eval-b` (whole arm, or one shard with `SHARD=i/n`), `requote` (lane 2's lines), `search` (`APP ?= 13330607`), and `deep` now takes `CUT=8528` to rebuild the committed corpus.
  - `colab.md` "19 Dec run": the "do not start while lane 1's driver runs" line, then 11 cells in the driver's order: clone and test, key and Drive link for `runs/`, `make deep CUT=8528` with the SHA compared against `data/corpus_deep.json`, dry run, size steps 309/618/927/1,199 with billed vs estimate and the 2% stop line, A in 5 shards and B in 3 in the background, a wait cell, the unsharded replay per arm, requote, search, and the copy into `results/2026-12-19/`. The cells compile under IPython's transformer, and the size-step cell ran offline against a mocked API at 0.4% under (four rows) and 3% over (stops at 309 with the refit command). Nothing was sent to Savant.
  - Placeholder section for `scripts/colab_driver.py`, for lane 1 to fill.
- **Doing now:** nothing in my lane.
- **Blocked on:** nothing.
- **Notes for lane 1:**
  - `make search APP=13330607` sends the same bytes as the eval's call for 13330607, so it replays that answer at no cost. For a fresh call, run it before the batch or use `--claims`.
  - Three B shards that start without a cached `runs/retrieve/corpus_emb.npy` each compute it and write the same file. Running the B dry run first avoids that.
