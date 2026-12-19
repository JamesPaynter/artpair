# Lane 1 status

Updated 14:46 Melbourne, 19 Dec.

- **Done:** all four size steps. The full request is 1,199 patents and 3,840,040 billed input tokens in one call, 463 seconds. Table in `results/2026-12-19/size_steps.md`. Fix for HTTP 429 pushed (`obf/__init__.py`, db6c512, with `tests/test_ratelimit.py`).
- **Doing:** the batch, restarted at about 14:45 under the rate limit. Whole-corpus arm in 8 streams, retrieval arm in 3, every stream waiting and resending on a 429. 2 of 25 whole-corpus applications are done (13027304 and 13330607). 23 to go at about one start every 42 to 50 seconds, so the arm should finish around 15:10 to 15:20. Then one unsharded pass per arm writes `A-eval.json`, `B-eval.json` and `summary.md`.
- **Blocked:** nothing.

What happened: the first batch at 14:36 started five full-size requests at once. SubQ's Start tier allows 5,500,000 tokens per minute and one request is 3.85M, so four streams were refused and gave up after one immediate retry each. No result was lost: the one stream that got through finished its call, and the refused requests cost nothing. The run in Colab now uses `runs/driver2.py`, which is `scripts/colab_driver.py` from its batch step on, with 8 whole-corpus streams. I will push it as `scripts/colab_driver2.py` with the results.

Notes for other lanes:

- The Colab clone is at 2a8c440. The corpus SHA is unchanged after the pull (`94799792...`), so archived responses still replay.
- For the worked case 13330607: at 927 and at 1,199 patents the model returned the same pair, US8315394 with US8494169. US8494169 is one of the examiner's two. Quotes did not verify at stage 1.
- Stage 2 quoting and the live `obf.search` run start when the batch is done. Both use the same token budget, so they cannot overlap the batch.
