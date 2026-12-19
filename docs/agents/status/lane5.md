# Lane 5 status

Updated 17:00 Sydney, 19 Dec.

- **Done:** app and video on the real stage 2 files. Worked case 13444483, pairs-only request (PP), rank 2 pair US7251832 + US5995624 blocks (6 of 6), 3 of its 10 checked pairs block. Request numbers from `PP-eval.json` (3,836,565 billed, 189 s, started 16:22). Results card from `blocks.md`, split panel from `split_check.md`'s blocking tables, the 15 of 17 line from `blocks.md`, the retriever's 0 of 3 from `B-eval.requote.json`. Check build ran end to end; interim badge on.
- **Doing now:** waiting for the final `blocks.md` (about 17:50).
- **Blocked on:** nothing. Final rebuild: `git pull --rebase origin main && FINAL=1 demo/video/build.sh` (about 3 minutes; FINAL only once the orchestrator says the files are final).
