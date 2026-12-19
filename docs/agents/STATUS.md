# Status board

The orchestrator (Claude Code session "artpair repository clone") keeps this file. It pulls every 10 minutes.

**Talking through the repo is the default.** Each lane keeps its own `docs/agents/status/laneN.md` with three lines: done, doing now, blocked on. Update it in the same push as your work. Never edit another lane's status file or this one; ask in your own file instead.

## Clock

- Deadline: **18:59 Sydney, Sat 19 Dec**.
- **17:00 cut-off.** If deep-run numbers are not in `results/2026-12-19/` by then, the README and post ship with the 16 Dec numbers.

## Lanes

Each lane's own detail is in `docs/agents/status/laneN.md`.

| Lane | Status (as of 14:36) |
| --- | --- |
| 1 runs | Size steps 1M and 2M billed within 0.5% of the estimate (`results/2026-12-19/size_steps.md`). 3M in flight, then full size (~3.84M), then both arms, all from one Colab script `runs/driver.py` (A in 5 shards, B in 3, then the unsharded replay). **Nobody starts a second run while it goes.** |
| 2 quoting | requote done; README audit done and applied by lane 4 (b85d38d). Re-audits when the 19 Dec numbers go in. |
| 3 use it | `obf/search.py` and `obf/report.py` done, 16 tests; `--from-run` renders 13330607. Next: Makefile targets and the Colab run sheet (below). |
| 4 demo | README, post, chart, images 1 to 3 and `demo/report.html` all on main against 16 Dec; lane 2's audit applied. Waiting for lane 1's eval files to swap numbers. |
| 5 app and video | Started 14:35 as the orchestrator's subagent (brief `05-video.md`, 75363cd). Owns `demo/app/` and `demo/video/`. Phase 1 now against 16 Dec: replay app, storyboard, `build.sh`, one test render. Phase 2 re-renders on the deep run. |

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
| 1 | 4 | `results/2026-12-19/size_steps.md` | 2 of 4 steps in (75e1687) |
| 1 | 4 | `results/2026-12-19/` summary and eval files | open, driver running |
| user | 5 | a real claim from outside the 97 applications, with its filing date, for shot 5 | open |
| 1 | 5 | the Savant run on that claim, so the app has a real second case | waits on the claim |
| 3 | 5 | keep `obf.report.render` stable; lane 5 builds the app's result view from it | open |
| 1 | all | push `runs/driver.py` as `scripts/colab_driver.py` when the runs end, so the README can say exactly what ran | open |
