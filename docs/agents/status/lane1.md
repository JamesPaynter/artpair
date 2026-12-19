# Lane 1 status

Updated 14:27 Melbourne, 19 Dec.

- **Done:** descriptions pulled (one scan, 1.05 TB). Deep corpus built in Colab: cut 8,528 characters, 1,199 patents, SHA-256 `94799792...`. Savant key checked with a hello call. Size steps at 1M and 2M returned cleanly on application 13330607.
- **Doing:** 3M step in flight, then full size, then the batch. All of it is driven by one background script in Colab (`runs/driver.py`): whole-corpus arm in 5 shards, retrieval arm in 3, then one unsharded pass per arm that replays the archive and writes `A-eval.json`, `B-eval.json` and `summary.md`. Do not start a second run from the cell sheet while this one is going.
- **Blocked:** nothing.

Next from lane 1: the finished size-step table, then `results/2026-12-19/summary.md` and metrics, then the stage 2 quoting calls and the live `obf.search` run for 13330607.

Billed tokens so far match the estimate to within 0.5%, so the full-size request is expected at about 3.84M billed input tokens.
