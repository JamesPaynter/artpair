# Lane 5: the demo app and the video

Run as a subagent of the orchestrator. Owns `demo/app/` and `demo/video/` and nothing else. Read `docs/agents/README.md` first.

Two phases. **Design and build now**, against the 16 Dec files, so the app, the cards and the build script exist and have been rendered once. **Record later**, when lane 1 has pushed the deep-run results. Do not wait for the deep run to start.

## Why

A judge wrote that every demo should show three things, in this order: what was fed to Savant in one request, what breaks when that input is split into pieces, and someone actually using it. The third cannot be shown in a README, and a terminal is not something a person watches. So the tool is shown as a small app, and the video is a capture of that app in use. The contest post on X must carry a demo, and the first seconds of this video are that demo.

This updates the storyboard from 15 Dec. The video has to follow the facts as they are now:

- A whole-corpus call takes about four and a half minutes, not 30 to 45 seconds. The app replays the archived run with the wait compressed and the real elapsed time on screen.
- The tool has not reproduced an examiner's exact pair. On 16 Dec it proposed one of the examiner's two references for 7 of 25 applications and the exact pair for none. The video says what it found and what it missed.
- There is no booked practitioner. The person using it is James.

## The app

`demo/app/index.html`: one self-contained page. No framework, no build step, no network calls, opens from disk.

1. **Start screen.** A claim box, a filing-date field, and one button: `Search 1,199 patents`. A short line under it says what will be sent: patent count and billed input tokens, one request.
2. **Running screen.** The claim split into its elements while the request runs. A panel with patents sent, tokens sent, and an elapsed clock. In replay the clock runs compressed and the panel carries a small fixed label: `replay of the run at hh:mm on 19 Dec, real time m:ss`.
3. **Result screen.** The report: up to three proposed pairs, strongest first, each with both patents, one row per claim element, the quote, and a clear mark for checked or not checked. Reuse the markup and wording of `obf/report.py` so the app and the CLI report agree.
4. **Examiner view.** For a test-set application, a toggle that reveals the examiner's actual pair beside the result, each reference marked proposed or not proposed.
5. **Split view.** A second tab: the corpus drawn as pieces of 40 patents with the examiner's two references lit up, the count from `results/2026-12-19/split_check.md`, and the 40 patents the retriever picked for the same application with the examiner's references marked present or absent.

`demo/app/build_data.py` writes `demo/app/data.js` from the result files: the worked case, its arm B entry, the split table, the run's real timings and billed tokens. The page reads only that file. Escape every string; patent text is untrusted input.

Replay is fine and is the default. A live mode is optional and only if time allows: a tiny local server that calls `obf.search` when `SUBQ_API_KEY` is set in the shell. Do not ask for the key and do not write it anywhere.

## Deliverables

| File | What |
| --- | --- |
| `demo/app/index.html`, `demo/app/build_data.py`, `demo/app/data.js` | the app and its data bundle |
| `demo/video/storyboard.md` | final shot list with exact on-screen text, real numbers, and the file each number came from |
| `demo/video/build.sh` | one command that captures the app and rebuilds the video |
| `demo/video/artpair-demo.mp4` | the full video, 1920x1080, H.264, captions burned in, no music |
| `demo/video/artpair-15s.mp4` | the first 15 seconds as a standalone cut for the X post |
| `demo/video/poster.png` | one still for link previews |

Keep the full video under 2 minutes 20 seconds. Check X's current upload limits before the final export and note them in `storyboard.md`.

## Shot list

Captions carry the whole story, because the video will mostly be watched muted. Voiceover is optional and is James's call.

| # | Time | On screen | Caption |
| --- | --- | --- | --- |
| 1 | 0:00 to 0:12 | Start screen. The claim is pasted in, the button is pressed. Patent count and billed tokens show. The clock starts. | Every patent in the pile, in one request. |
| 2 | 0:12 to 0:35 | Running screen. The claim's elements appear. The clock runs compressed with its replay label. | An examiner rejects a claim as obvious by combining two earlier patents. The second one is the hard one to find. |
| 3 | 0:35 to 1:05 | Result screen, slow scroll through the top pair and its element table. Then the examiner toggle: proposed or not proposed for each of the two references. | What it found, what it missed, and which quotes were checked against the patent text. |
| 4 | 1:05 to 1:35 | Split view: the pieces, the two references in different pieces, the count. Then the retriever's 40 for the same application. | Split the pile and the two patents are almost never in the same piece. |
| 5 | 1:35 to 2:00 | James at the app with a claim from outside the test set: paste, search, read the result. Optional: a few seconds of him at the desk, phone camera, no script. | Someone using it. |
| 6 | 2:00 to 2:12 | One card: the results table for both arms, cost per run, the sentence that this is a search aid that proposes candidates for a person to read, and the repo link. | The numbers, and the limits. |

The 15-second cut is shot 1 plus the last five seconds of shot 3.

## The worked case

Start with application 13330607. In the 16 Dec files the whole-corpus arm proposed one of the examiner's references at rank 1 with checked quotes, and the retrieved 40 contained neither reference. Confirm both facts from `results/2026-12-16/` before writing a caption. When the deep run lands, check the same application in `results/2026-12-19/`. If it no longer holds, or another application is clearer, switch, and say which in `storyboard.md`.

For shot 5, lane 1 runs one claim from outside the test set through Savant in Colab and pushes the result, so the app has a second real case to replay. James picks the claim.

## Capture and assembly

Scripted, so the video can be rebuilt after a number changes: a headless browser with video capture drives the app through each shot, `ffmpeg` assembles the shots and burns in the captions. Install only what is missing. Nothing here becomes a dependency of the package.

## Rules

- Replay is labelled as replay, in the app itself, small and always visible while the clock runs. The label gives the real run time.
- The word match is used only if both of the examiner's references were proposed. Otherwise say which one was found and which was missed.
- Every number on screen is copied from a file in `results/` or `data/`. `storyboard.md` lists the file next to each number. Token counts are billed `usage.input_tokens`, never the estimate.
- No API key, token, email address or account name is visible in any frame. Check every capture before it goes into the build.
- No music. No sales language. Short captions in plain words.

## Status

Keep `docs/agents/status/lane5.md` with done, doing, blocked. First entry when the app opens with 16 Dec data and one shot has been captured.
