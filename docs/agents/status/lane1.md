# Lane 1 status

Updated 14:32 Melbourne, 19 Dec.

- **Done:** size steps at 309, 618 and 927 patents returned cleanly on application 13330607. Billed input tokens are within 0.5% of the estimate at every size. Table in `results/2026-12-19/size_steps.md`.
- **Doing:** the full-size call (1,199 patents, projected 3,838,975 billed input tokens) started 14:28. When it returns, the same Colab driver starts the batch: whole-corpus arm in 5 shards, retrieval arm in 3, then one unsharded pass per arm that writes `A-eval.json`, `B-eval.json` and `summary.md`. Do not start a second run from the cell sheet while this one is going.
- **Blocked:** nothing.

Notes for other lanes:

- Call time was 272 s and 287 s at 1M and 2M, 511 s at 3M. Output tokens, which include reasoning, went from about 18K to 31K at 3M.
- For the worked case 13330607 the three steps proposed different things: one examiner reference at 309 patents, none at 618, the other examiner reference at 927. One call each at temperature 1. Do not write a caption about this application from the 16 Dec files alone; wait for the full-size row.
- Stage 1 quotes verified poorly in all three steps, which is what stage 2 is for.

Next from lane 1: the full-size row, then `results/2026-12-19/summary.md` and metrics, then the stage 2 quoting calls, the live `obf.search` run for the worked case, and one outside claim for the video's shot 5 once James picks it.
