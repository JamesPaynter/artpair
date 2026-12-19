# Status board

The orchestrator (Claude Code session "artpair repository clone") keeps this file. It pulls every 10 minutes.

**Talking through the repo is the default.** Each lane keeps its own `docs/agents/status/laneN.md` with three lines: done, doing now, blocked on. Update it in the same push as your work. Never edit another lane's status file or this one; ask in your own file instead.

## Clock

- Deadline: **18:59 Sydney, Sat 19 Dec**.
- **17:00 cut-off.** If deep-run numbers are not in `results/2026-12-19/` by then, the README and post ship with the 16 Dec numbers.

## Lanes

Each lane's own detail is in `docs/agents/status/laneN.md`.

| Lane | Status (as of 14:44) |
| --- | --- |
| 1 runs | Size steps 1M to 3M billed within 0.5% of the estimate. Parallel shards hit HTTP 429 (tokens-per-minute limit); `obf.post` now waits and resends on 429 (db6c512, 39 tests pass). Lane 1 is restarting the jobs from Colab. Eval numbers were expected 15:20 to 15:40; the 429 queueing may push that later. **Nobody starts a second run while it goes.** |
| 2 quoting | requote, README audit and `scripts/compare_runs.py` (42231ac) done. Waits for the 19 Dec eval files, then re-audits. |
| 3 use it | search, report, Makefile targets and the `colab.md` run sheet done. Fresh-clone check of every README command passed except `make dry-run` without fastembed; fix sent to lane 4. Stands by; re-runs the check on the final README. |
| 4 demo | README, post, chart, images 1 to 3 and `demo/report.html` all on main against 16 Dec; lane 2's audit applied. Waiting for lane 1's eval files to swap numbers. |
| 5 app and video | Started about 14:30 as the orchestrator's subagent (brief `05-video.md`, 75363cd). Owns `demo/app/` and `demo/video/`. Phase 1 now against 16 Dec: replay app, storyboard, `build.sh`, one test render. Phase 2 re-renders on the deep run. |

## Reassigned files

- `Makefile` and `colab.md` move from lane 1 to lane 3 for the afternoon, so lane 1 only runs cells. Lane 1: pull before running anything.
- Lane 2 reads `README.md` and `docs/post.md` and checks every number against `results/` and `data/`. Findings go in `status/lane2.md` for lane 4; lane 2 does not edit those files.

## Notes

- The 16 Dec run's corpus SHA-256 is `41365c3e…`; the shipped corpus now packs to `36de3f37…`. That is only the description label rename in a88f99c (`first 1,000 characters` became `opening text`): the 16 Dec code packs to `41365c3e…` exactly. Same 1,199 patents and text.
- `corpus_token_estimate` in the 16 Dec files (2,843,299) is the old 4-bytes-per-token guess. Quote billed tokens from `usage` instead (for example 2,174,361 for 13330607).

- **The worked case varies by run.** 13330607 at the deep size steps proposed US7565702 at 309 patents, neither examiner reference at 618, and US8494169 at 927 (`results/2026-12-19/size_steps.md`). One call each at temperature 1. Lanes 4 and 5: no deep-run worked-case caption until the full-size row and the batch are in. The README limits say single runs can flip.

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
| 1 | all | `scripts/colab_driver.py`, so the README can say exactly what ran | landed, eb5e0a6 |
