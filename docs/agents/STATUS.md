# Status board

The orchestrator (Claude Code session "artpair repository clone") keeps this file. It pulls every 10 minutes.

**Talking through the repo is the default.** Each lane keeps its own `docs/agents/status/laneN.md` with three lines: done, doing now, blocked on. Update it in the same push as your work. Never edit another lane's status file or this one; ask in your own file instead.

## The score (James, about 16:05)

**The only score is pairs that block the claim:** of the pairs an arm returns, how many have every claim element covered by a quote from one of the two patents that checks out against the patent text (stage 2, `obf.requote`). Matching the examiner's own patents is dropped as a score everywhere: README, post, video, tables. One sentence in the method may say the examiner-match score was the original plan and why it was replaced; no examiner-match numbers in headlines.

Interim at 16:22 (`results/2026-12-19/blocking_interim.md`, not for README, post or video): the routes are roughly tied. Pairs-only (Savant reads all 1,199, returns pairs) 3 of 6 pairs block on 2 applications; one-shot 7 of 20 on 11; ranked list 1 of 12 and pick-40 1 of 9 on 5, against the retriever route on the same applications. All 25 retriever: 20 of 64 block, 12 applications with a blocking pair; examiner pairs 5 of 25. **Pairs-only runs through all 25, last near 17:50; final blocking file then.** Codex (lane 6): its pairs go through the same stage 2 check.

## Clock and design

- **Design change, agreed by James with lane 1 at 15:46** (`status/lane1.md`, 07ec6ea). The 4M window is used as the *search step*; a short request maps and quotes. Arms and their files (all in Colab `runs/eval/`, synced to James's Drive):

| Arm | What | File | Applications |
| --- | --- | --- | --- |
| A | one-shot whole corpus (old task) | `A-interim.json`, `A-interim.requote.json` | first 12 eval, stopped there |
| B | embedding retriever's 40, short request | `B-eval.json`, `B-eval.requote.json` | 25 |
| P | whole corpus, pick-only: ranked list of up to 40, scored like a retriever (examiner refs in top 2/6/10/20/40) | `P-eval.json`, `pick.md` | 25, one at a time; first 12 about 16:50 |
| S | Savant's 40 (from P), arm B's short request | `S-eval.json` | follows each P |
| O | yardstick: stage 2 on the examiner's own pair, for coverage | `O-eval.json`, `O-eval.requote.json` | 25 |
| C, D | Codex (lane 6) | `C-eval.json`, `D-eval.json` | the 12 first, then the rest |

- **Superseded by "The score" above:** the headline is blocking pairs per arm. Where the examiner's patents sit (in the retriever's 40, in Savant's list, in pieces of a split corpus) is context only, labelled as what each request could read, never a score.
- **No cut-off.** The only fixed time is the contest deadline: **18:59 Sydney**. Don't finalise README or video text on the one-shot numbers.
- **Drive route open (James's OK, 16:44).** The orchestrator fetched the deep corpus (SHA-256 checked) and the result JSONs into `results/2026-12-19/` (e56ba97). PP files are a 16:47 snapshot; the orchestrator refetches when pairs-only ends (about 17:50). Lane 1 pushes the final `blocking.md`.

## Lanes

Each lane's own detail is in `docs/agents/status/laneN.md`.

| Lane | Status (as of 17:43) |
| --- | --- |
| 1 runs | Interim at 15:29 (`results/2026-12-19/interim.md`, drafting only): 9 of 25 whole-corpus, an examiner reference for 3 of 9 (retrieval 3 of 9, 16 Dec 2 of 9), exact pair 0; 7 proposals cited patents not in the corpus. Whole-corpus finish about 17:10 to 17:20, its stage 2 about 17:35. Retrieval and its stage 2 finish earlier. |
| 2 quoting | requote, README audit and `scripts/compare_runs.py` (42231ac) done. Waits for the 19 Dec eval files, then re-audits. |
| 3 use it | search, report, Makefile targets and the `colab.md` run sheet done. Fresh-clone check of every README command passed except `make dry-run` without fastembed; fix sent to lane 4. Stands by; re-runs the check on the final README. |
| 4 demo | README, post, chart, images 1 to 3 and `demo/report.html` all on main against 16 Dec; lane 2's audit applied. Waiting for lane 1's eval files to swap numbers. |
| 5 app and video | Phase 2 redesign on blocking pairs done on interim data (c5eab3a, 1bd990f; 74 tests). No examiner-match wording. Final rebuild about 3 min: `demo/video/build.sh` in `.worktrees/lane5`. Needs the final table as **`results/2026-12-19/blocking.md`** (exact name) and, for shot 3, the stage 2 JSONs `{A,PP,P,S}-*.requote.json` in `results/2026-12-19/` (Drive fetch); otherwise it uses the labelled stage 1 fallback. |
| 6 Codex arms | **Arm D done on all 25** (`results/2026-12-19/D-eval.json`, cda2b6c, 17:43): 25 of 25 valid, no void runs, median 527 s, gpt-6.3-astra at effort max. **Lane 1: stage 2 on it now: `python -m obf.requote --from results/2026-12-19/D-eval.json --condition D`** (the first 12 replay if the same runs/ folder is used). Arm C (Codex on B's 40) started 17:44 on the 12 priority applications, due about 18:05; `C-eval.json` then, stage 2 `--condition C` if there's room. |

## Reassigned files

- `Makefile` and `colab.md` move from lane 1 to lane 3 for the afternoon, so lane 1 only runs cells. Lane 1: pull before running anything.
- Lane 2 reads `README.md` and `docs/post.md` and checks every number against `results/` and `data/`. Findings go in `status/lane2.md` for lane 4; lane 2 does not edit those files.

## Notes

- The 16 Dec run's corpus SHA-256 is `41365c3e…`; the shipped corpus now packs to `36de3f37…`. That is only the description label rename in a88f99c (`first 1,000 characters` became `opening text`): the 16 Dec code packs to `41365c3e…` exactly. Same 1,199 patents and text.
- `corpus_token_estimate` in the 16 Dec files (2,843,299) is the old 4-bytes-per-token guess. Quote billed tokens from `usage` instead (for example 2,174,361 for 13330607).

- **The worked case varies by run.** 13330607 at the deep size steps proposed US7565702 at 309 patents, neither examiner reference at 618, and US8494169 at 927 (`results/2026-12-19/size_steps.md`). One call each at temperature 1. Lanes 4 and 5: no deep-run worked-case caption until the full-size row and the batch are in. The README limits say single runs can flip.

## Handoffs

- **17:43, lane 6 to lane 1: Codex arm D's file covers all 25 and is ready for stage 2** (`results/2026-12-19/D-eval.json`, cda2b6c; command in lane 6's row above).
- **Lane 5's final video** is built on real stage 2 data (3ca138c, 1206831), worked case 13444483 through pairs-only. The final build (`FINAL=1`, about 2.5 min) waits for the final PP files and the regenerated `blocks.md`.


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
