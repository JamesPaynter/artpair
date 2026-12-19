# Lane 1 status

Updated 16:42 Melbourne, 19 Dec.

## One score

Pairs that block the claim: stage 2 (`obf.requote`) finds an exact, verified quote for every
claim element in one of the pair's two patents. Examiner-match numbers are out.

## Running in Colab (`/content/artpair`, pulled to 9927707)

- **Pairs only (PP), the main run.** `python -m obf.pick --pairs` (7e758a9). One whole-corpus
  request per application, up to 30 pairs, numbers only. 9 of 25 done at 16:40, about 3.5 minutes
  each, last one expected near 17:40. Results `runs/pick/PP-<app>.json`, log `runs/logs/pairs.log`.
- **Stage 2 on PP's first 10 pairs per application.** `runs/driver7.py`, 6 shards, reruns each time
  more applications finish, then one replay that rewrites `runs/eval/PP-pairs.requote.json`.
- **Stopped at 5 applications:** ranked-list version (P) and pick-40-then-short-request (S). Their
  stage 2 files are `P-pairs.requote.json` and `S-pairs.requote.json`.
- **Stopped at 12 applications:** one-shot arm A. Stage 2 file `A-interim.requote.json`.
- **Complete, 25 applications:** arm B (`B-eval.json`, `B-eval.requote.json`) and the examiner-pair
  yardstick (`O-eval.requote.json`).

All of these are copied to Drive `artpair_runs_v2/eval/` every 60 seconds.

## Files pushed

- `results/2026-12-19/blocking_interim.md`: counts at 16:40, with the outside-the-40 count and the
  split table for PP. Interim only.
- `results/2026-12-19/coverage.md`: arm B and the examiner pairs, all 25.
- Final table will be `results/2026-12-19/blocking.md`, same format, when PP and its checks finish.

## Labels

P and PP stage 2 calls were archived under label A, S under label B, before `--condition` took
other labels (70f2a53). They keep those labels so replays find the archive. Nothing under
`runs/savant/Q-A-13027304-r3-*` is to be deleted: arm A and the P route both have a folder there.

## Waiting on

- `results/2026-12-19/D-eval.json` from lane 6, then stage 2 on it with `--condition D`.
- An outside claim and filing date from James for `python -m obf.search --claims`.
