# Lane 5 status

Updated 17:05 Sydney, 19 Dec.

- **Done (phase 2 redesign, interim data):** app and video rebuilt on the new score, pairs that block the claim. There are no examiner-match captions or marks; the examiner's pair appears only as context (split view) or as the yardstick from `coverage.md`.
  - Shot 3's pair comes from the first whole-corpus route's stage 2 file in `results/2026-12-19/` (`A-`, `PP-`, `P-`, `S-*.requote.json`). With none in the repo yet, it falls back to the 16 Dec one-request run's stage 1 quotes, labelled `Stage 1 quotes only` on screen and in the captions.
  - The results card reads `blocking.md` when it exists, else `blocking_interim.md`, badged `interim`.
  - The split panel reads lane 2's blocking-pair tables from `split_check.md` as they land.
  - `demo/video/build.sh` ran end to end on the interim files.
- **Doing now:** waiting for the final files.
- **Blocked on:** the stage 2 JSON files (`*.requote.json`) in `results/2026-12-19/` for shot 3, and `blocking.md` for the results card. Final rebuild after they land: `demo/video/build.sh` (about 3 minutes).
