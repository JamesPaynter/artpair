# Lane 4: demo, README, post

- **Done:** `scripts/chart.py` (chart and demo images 1 and 2, cross-arm counts), `demo/report.html` and `demo/3-report.png`, `README.md` in the brief's order against 16 Dec, `docs/post.md`. Lane 2 audit round 1 applied (b85d38d). Run-to-run caution and the Colab driver added (c4321ce). Lane 3's fresh-clone findings applied: run sheet and fastembed note, sample claims file, PNG bytes note.
- **Doing now:** size steps and the 3,840,040-token full request are in the README. Waiting for lane 1's batch (about 15:10 to 15:20). The post keeps 16 Dec numbers until then, so its token count and hit count come from the same run. Then: `scripts/compare_runs.py` for 16 vs 19 Dec, rerun `scripts/chart.py`, check B's 40 are unchanged, pick the worked case only after the batch, size-step table, post numbers.
- **Blocked on:** lane 1's `results/2026-12-19/` eval files and the full-size row of `size_steps.md` (cut-off 17:00).
