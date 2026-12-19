# Lane 5 status

Updated 14:52 Sydney, 19 Dec.

- **Done (phase 1, 16 Dec files):** the app (`demo/app/index.html`, `build_data.py`, `data.js`), `demo/video/storyboard.md`, `demo/video/build.sh` with `director.js` and `capture.cjs`, and `poster.png`. `build.sh` ran end to end: 1:47 video and the 15 s cut, every frame checked on contact sheets and by a text scan. Worked case 13330607 is one setting (`APP=`, default in `build_data.py`); the shot 3 captions, the retrieval caption and the split caption are generated from the files. The size steps table (`results/2026-12-19/size_steps.md`) is read into `data.js` and shown on the results card, labelled 19 Dec.
- **Doing now:** waiting for phase 2.
- **Blocked on:**
  - The replay label has no start time (`at hh:mm`). It needs `created_at` from the archived `response.json` of the worked case's run (`runs/savant/A-13330607-<hash>/`, git-ignored, in Colab or Drive). Copy that file anywhere local and run `RESPONSE=<path> demo/video/build.sh`. Until then the label reads `replay of the run on 16 Dec, real time 6:11`.
  - Shot 5 waits for the claim from outside the test set: an eval-format file (as `obf.search` saves to `runs/search/<id>.json`). Pass it as `OWN=<path>`; without it shot 5 is left out.

Phase 2, after lane 1's batch: `RUN=results/2026-12-19 demo/video/build.sh`, then check the generated captions against the files and record the worked case in `storyboard.md`.
