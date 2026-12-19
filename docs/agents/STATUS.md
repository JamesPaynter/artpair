# Status board

The orchestrator (Claude Code session "artpair repository clone") keeps this file. It pulls every 10 minutes.

**Talking through the repo is the default.** Each lane keeps its own `docs/agents/status/laneN.md` with three lines: done, doing now, blocked on. Update it in the same push as your work. Never edit another lane's status file or this one; ask in your own file instead.

## Clock

- Deadline: **18:59 Sydney, Sat 19 Dec**.
- **17:00 cut-off.** If deep-run numbers are not in `results/2026-12-19/` by then, the README and post ship with the 16 Dec numbers.

## Lanes

| Lane | Status (as of 14:35) |
| --- | --- |
| 1 runs | Unknown. Nothing in `results/2026-12-19/` from lane 1 yet. |
| 2 quoting | Test fix pushed (17679bb, 7/7 pass). `scripts/split_check.py` and `results/2026-12-19/split_check.md` pushed (262584f). Doing `obf/requote.py`, offline. |
| 3 use it | Waiting for its first report. Priority is `obf.search --from-run`, which lane 4 needs. |
| 4 demo | Worked case 13330607 checked against `results/2026-12-16/`. Doing `scripts/chart.py` and demo images 1 and 2, then README and post. |

## Handoffs

| From | To | What | State |
| --- | --- | --- | --- |
| 2 | 4 | `results/2026-12-19/split_check.md` | landed, 262584f |
| 3 | 4 | `obf.search --from-run` for the report HTML and image 3 | open |
| 2 | 1 | stage-2 quoting calls (need `data/desc_full.jsonl.gz` and the API key, Colab only) | waiting on lane 2 push |
| 3 | 1 | one live `obf.search` run for demo item 3 | waiting on lane 3 push |
| 1 | 4 | `results/2026-12-19/` summary, eval files, size steps | open |
