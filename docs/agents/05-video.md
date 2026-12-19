# Lane 5: the demo video

Run as a subagent of the orchestrator. Owns `demo/video/` and nothing else. Read `docs/agents/README.md` first.

Two phases. **Design now**, against the 16 Dec files, so every script and card exists and has been rendered once. **Record later**, when lane 1 has pushed the deep-run results and the live-run capture. Do not wait for the deep run to start designing.

## Why a video

A judge wrote that every demo should show three things, in this order: what was fed to Savant in one request, what breaks when that input is split into pieces, and someone actually using it. The third cannot be shown in a README. The contest post on X must carry a demo, and the first seconds of this video are that demo.

This design updates the storyboard from 15 Dec. Three things changed since then and the video has to follow the facts:

- A whole-corpus call takes about four and a half minutes, not 30 to 45 seconds. The wait is shown compressed, with the real elapsed time on screen.
- The tool has not reproduced an examiner's exact pair. On 16 Dec it proposed one of the examiner's two references for 7 of 25 applications and the exact pair for none. The video says what it found and what it missed.
- There is no booked practitioner. The person using it is James, on a claim that is not in the test set.

## Deliverables

| File | What |
| --- | --- |
| `demo/video/storyboard.md` | final shot list with exact on-screen text, filled with real numbers and the file each number came from |
| `demo/video/cards/*.html` | title and number cards, plain HTML, rendered to frames by script |
| `demo/video/build.sh` | one command that rebuilds the video from raw captures and cards |
| `demo/video/artpair-demo.mp4` | the full video, 1920x1080, H.264, captions burned in, no music |
| `demo/video/artpair-15s.mp4` | the first 15 seconds as a standalone cut for the X post |
| `demo/video/poster.png` | one still for link previews |

Keep the full video under 2 minutes 20 seconds. Check X's current upload limits before the final export and note them in `storyboard.md`.

## Shot list

Captions carry the whole story, because the video will mostly be watched muted. Voiceover is optional and is James's call; if there is none, nothing is lost.

| # | Time | On screen | Caption |
| --- | --- | --- | --- |
| 1 | 0:00 to 0:12 | The command `python -m obf.search --app-id <hero>` and its first output line: patent count, billed input tokens, one request. A clock starts in the corner. | Every patent in the pile, in one request. |
| 2 | 0:12 to 0:35 | The application's claim, split into its elements. The corner clock runs compressed, with the label `real time m:ss`. | An examiner rejects a claim as obvious by combining two earlier patents. The second one is the hard one to find. |
| 3 | 0:35 to 1:05 | The report from `obf/report.py`: the top pair, the element table, the marks for checked quotes. Then the examiner's actual pair appears beside it, with one line each: proposed or not proposed. | What it found, what it missed, and which quotes were checked against the patent text. |
| 4 | 1:05 to 1:35 | Part one: the corpus drawn as a row of pieces of 40 patents, the examiner's two references lit up in different pieces, then the count from `results/2026-12-19/split_check.md`. Part two: the 40 patents the retriever picked for the same application, with the examiner's references marked present or absent. | Split the pile and the two patents are almost never in the same piece. |
| 5 | 1:35 to 2:00 | James runs `python -m obf.search --claims my_claim.txt --filed <date>` on a claim from outside the test set. The report opens and he scrolls it. Optional: a few seconds of him at the desk, phone camera, no script. | Someone using it. |
| 6 | 2:00 to 2:12 | One card: the results table for both arms, cost per run, the sentence that this is a search aid that proposes candidates for a person to read, and the repo link. | The numbers, and the limits. |

The 15-second cut is shot 1 plus the last five seconds of shot 3.

## The worked case

Start with application 13330607. In the 16 Dec files the whole-corpus arm proposed one of the examiner's references at rank 1 with checked quotes, and the retrieved 40 contained neither reference. Confirm both facts from `results/2026-12-16/` before writing a caption. When the deep run lands, check the same application in `results/2026-12-19/`. If it no longer holds, or another application is clearer, switch, and say which in `storyboard.md`.

## Where each capture comes from

- **The live run (shots 1 and 2).** Lane 1 runs `python -m obf.search --app-id <hero>` in Colab, where the API key lives. Lane 1 pushes the run's printed output to `results/2026-12-19/live_search.log`, with start time, seconds, billed tokens and cost, and saves stills of the notebook during the run. Rebuild shots 1 and 2 as a terminal card from that log. Label it `output of the live run at hh:mm on 19 Dec`.
- **If `SUBQ_API_KEY` is set in the local shell** and the deep corpus is present locally, record the live run directly in a terminal instead and drop the label. Do not ask for the key and do not write it anywhere.
- **The report (shots 3 and 5).** Render with `python -m obf.search --from-run ... --app-id ...`, open the HTML in a headless browser and capture it scrolling.
- **Split and retrieval (shot 4).** Draw from `results/2026-12-19/split_check.md` and the `retrieved` list in the arm B result file.
- **Shot 5.** James supplies the claim file and does the run. Everything else in the video can be built without him.

## Tools

Scripted, so the video can be rebuilt after a number changes. Suggested: a scripted terminal recorder for terminal shots, a headless browser with video capture for the report and cards, `ffmpeg` for assembly, speed changes and burned-in captions. Install only what is missing. Nothing here becomes a dependency of the package.

## Rules

- Nothing is faked. A replay of an archived response is never shown as a live call. If a replay appears, the frame says `replay of archived response`.
- Compressed time is labelled on screen with the real elapsed time.
- The word match is used only if both of the examiner's references were proposed. Otherwise say which one was found and which was missed.
- Every number on screen is copied from a file in `results/` or `data/`. `storyboard.md` lists the file next to each number. Token counts are billed `usage.input_tokens`, never the estimate.
- No API key, token, email address or account name is visible in any frame. Check every capture before it goes into the build.
- No music. No sales language. Short captions in plain words.

## Status

Keep `docs/agents/status/lane5.md` with done, doing, blocked. First entry when `storyboard.md` and one rendered test card exist.
