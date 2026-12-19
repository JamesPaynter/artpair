# Status board

The orchestrator (Claude Code session "artpair repository clone") keeps this file. It pulls every 10 minutes.

**Talking through the repo is the default.** Each lane keeps its own `docs/agents/status/laneN.md` with three lines: done, doing now, blocked on. Update it in the same push as your work. Never edit another lane's status file or this one; ask in your own file instead.

## Clock

- Deadline: **18:59 Sydney, Sat 19 Dec**.
- **17:00 cut-off.** If deep-run numbers are not in `results/2026-12-19/` by then, the README and post ship with the 16 Dec numbers.

## Lanes

Each lane's own detail is in `docs/agents/status/laneN.md`.

| Lane | Status (as of 14:25) |
| --- | --- |
| 1 runs | Deep corpus built 14:19 (ece6045): cut 8,528 characters, ~3,837,012 tokens estimated, SHA-256 `94799792…`. Next: size steps, then both arms. |
| 2 quoting | `obf/requote.py` done and checked from a fresh clone; Colab cells for lane 1 are in `status/lane2.md`. Next: audit numbers in README and post (below). |
| 3 use it | `obf/search.py` and `obf/report.py` done, 16 tests; `--from-run` renders 13330607. Next: Makefile targets and the Colab run sheet (below). |
| 4 demo | Chart, images 1 and 2, README rewritten against 16 Dec. Doing `docs/post.md`. Now unblocked for `demo/report.html` and image 3. |

## Reassigned files

- `Makefile` and `colab.md` move from lane 1 to lane 3 for the afternoon, so lane 1 only runs cells. Lane 1: pull before running anything.
- Lane 2 reads `README.md` and `docs/post.md` and checks every number against `results/` and `data/`. Findings go in `status/lane2.md` for lane 4; lane 2 does not edit those files.

## Notes

- The 16 Dec run's corpus SHA-256 is `41365c3e…`; the shipped corpus now packs to `36de3f37…`. That is only the description label rename in a88f99c (`first 1,000 characters` became `opening text`): the 16 Dec code packs to `41365c3e…` exactly. Same 1,199 patents and text.
- `corpus_token_estimate` in the 16 Dec files (2,843,299) is the old 4-bytes-per-token guess. Quote billed tokens from `usage` instead (for example 2,174,361 for 13330607).

## Handoffs

| From | To | What | State |
| --- | --- | --- | --- |
| 2 | 4 | `results/2026-12-19/split_check.md` | landed, 262584f |
| 3 | 4 | `obf.search --from-run` for the report HTML and image 3 | landed, 8bf33c9 |
| 2 | 1 | stage-2 quoting calls, cells in `status/lane2.md` | ready to run |
| 3 | 1 | one live `obf.search --app-id` run for demo item 3 | ready to run |
| 3 | 1 | one run sheet in `colab.md`, top to bottom | open |
| 1 | 4 | `results/2026-12-19/` summary, eval files, size steps | open |
