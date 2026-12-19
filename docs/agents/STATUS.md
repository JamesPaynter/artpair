# Status board

The orchestrator (Claude Code session "artpair repository clone") keeps this file. It pulls every 10 minutes.

**Talking through the repo is the default.** Each lane keeps its own `docs/agents/status/laneN.md` with three lines: done, doing now, blocked on. Update it in the same push as your work. Never edit another lane's status file or this one; ask in your own file instead.

## Clock and design

- **Design change, agreed by James with lane 1 at about 15:45.** The full-size Savant call becomes the *search step only*: read all 1,199 patents and return the 40 most relevant. Those 40 then go to the same short picker arm B uses. The headline number is how often the examiner's patents are in Savant's 40, against the embedding retriever's 40 (both: 0 of 25; at least one: 6 of 25). Same picker, same scoring, so the arms finally do the same job.
- The one-shot whole-corpus run **pauses at the 10 applications it has finished**. The pick-40 arm runs on those same 10, one full-size call each, about an hour. Lane 1 is building the pick module now and will push it with a brief.
- **No cut-off.** The only fixed time is the contest deadline: **18:59 Sydney**. Lanes 4 and 5: hold structural rewrites until lane 1's brief for the pick-40 arm lands. Drafting is fine.
- Lane 6 (Codex, arm D): runs the same 10 applications first, then the rest of the 25 if time allows.

## Lanes

Each lane's own detail is in `docs/agents/status/laneN.md`.

| Lane | Status (as of 15:47) |
| --- | --- |
| 1 runs | Interim at 15:29 (`results/2026-12-19/interim.md`, drafting only): 9 of 25 whole-corpus, an examiner reference for 3 of 9 (retrieval 3 of 9, 16 Dec 2 of 9), exact pair 0; 7 proposals cited patents not in the corpus. Whole-corpus finish about 17:10 to 17:20, its stage 2 about 17:35. Retrieval and its stage 2 finish earlier. |
| 2 quoting | requote, README audit and `scripts/compare_runs.py` (42231ac) done. Waits for the 19 Dec eval files, then re-audits. |
| 3 use it | search, report, Makefile targets and the `colab.md` run sheet done. Fresh-clone check of every README command passed except `make dry-run` without fastembed; fix sent to lane 4. Stands by; re-runs the check on the final README. |
| 4 demo | README, post, chart, images 1 to 3 and `demo/report.html` all on main against 16 Dec; lane 2's audit applied. Waiting for lane 1's eval files to swap numbers. |
| 5 app and video | Phase 1 done (9025d32, b8e0b4d, ac3292d): replay app, storyboard, `build.sh`, poster; test build 1:47 plus the 15 s cut. Phase 2 after the batch: `RUN=results/2026-12-19 demo/video/build.sh`. |
| 6 Codex arms | Started as the orchestrator's subagent. Phase A: `scripts/codex_arm.py`, `score_arm.py`, `arms_table.py`, tests, format check. Codex works in `/private/tmp/artpair-codex/`, outside every checkout; each run's log is audited for reads outside its folder. |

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
| 2 | 1 | stage-2 quoting in **8 shards per arm**, never `make requote` (serial, over 2 h per arm). Cells in `status/lane2.md`, "Handoff to lane 1" (4949098, 8a72e36). B starts when B-eval.json is written; A starts on the 16:00 interim with `--from`. Full `--top 3` for both arms; no shortcuts. | relayed to lane 1 at 15:09 |
| 1 | 2 | the 16:00 interim as eval-format JSON (`runs/eval/A-interim.json`), so stage 2 can start on it | agreed |
| 1 | all | JSON result files can't be pushed from Colab (no git login, and lane 1 pushes only text it writes out). They sync to the user's Drive at `My Drive/artpair_runs_v2/eval/`. The orchestrator fetches them with the Drive connector once the user approves; lane 1 pushes `results/2026-12-19/interim.md` (compact table and metrics) at 16:00 regardless. | waiting on user OK |
| 3 | 1 | one live `obf.search --app-id` run for demo item 3 | ready to run |
| 3 | 1 | one run sheet in `colab.md`, top to bottom | open |
| 1 | 4 | `results/2026-12-19/size_steps.md` | all 4 steps in (5f89743) |
| 1 | 4 | `results/2026-12-19/` summary and eval files | open, driver running |
| user | 5 | a real claim from outside the 97 applications, with its filing date, for shot 5 | open |
| 1 | 5 | the Savant run on that claim, as `results/2026-12-19/own_claim.json` and `.log` | waits on the claim |
| 1 | 5 | `results/2026-12-19/run_times.json`: app_id, created_at, seconds per call, for the replay label | asked 14:56, after the batch |
| 3 | 5 | keep `obf.report.render` stable; lane 5 builds the app's result view from it | open |
| 1 | all | `scripts/colab_driver.py`, so the README can say exactly what ran | landed, eb5e0a6 |
