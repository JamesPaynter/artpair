# Demo video storyboard

The video is a scripted capture of the demo app, `demo/app/index.html`, replaying archived runs. One command rebuilds everything from the result files:

```
demo/video/build.sh
```

`build.sh` runs `demo/app/build_data.py` (writes `demo/app/data.js` from `results/` and `data/`), drives the app frame by frame in headless Chromium following `demo/video/director.js`, pipes the frames to ffmpeg, and writes `artpair-demo.mp4`, `artpair-15s.mp4` and `poster.png` here. Captions are drawn by the page during capture (this ffmpeg build has no text filters), so they are burned into every frame. Settings: `FINAL=1` once the result files are final (drops the interim badge); `APP=<id>` and `ROUTE=A|PP|P|S` (default 13444483 and PP, lane 4's worked case); `OWN=<eval-format file>` (adds shot 5); `RESPONSE=<response.json>` (start time, when the record has no `started`).

**Worked case: application 13444483, the pairs-only whole-corpus request (PP).** Of the first 10 pairs it returned, stage 2 found 3 that block (ranks 2, 6 and 8); shot 3 shows rank 2, US7251832 + US5995624, 6 of 6 elements quoted and checked (`results/2026-12-19/PP-pairs.requote.json`). The request: 3,836,565 billed input tokens, 189 s, started 16:26 Sydney on 19 Dec (the record's `started`, UTC, converted) (`results/2026-12-19/PP-eval.json`, `usage`, `seconds`, `started`).

## The story and the score

- **Step 1.** Savant reads all 1,199 patents in one request and proposes pairs.
- **Step 2.** A short check reads each pair's two patents and quotes every claim element (`obf/requote.py`).
- **The score.** A pair blocks the claim when every element has a quote from one of its two patents that checks out against the patent text. That is the only score. The comparison is the embedding retriever's 40 through the same picker and check.
- **The examiner's pair** appears only as context or as a yardstick ("the examiner's own pair passes the same check for 5 of 25"). Nothing on screen says found or missed, proposed or not proposed.

## Where shot 3's pair comes from

`build_data.py` looks in `results/2026-12-19/` for stage 2 files of the whole-corpus routes (`A-*.requote.json`, `PP-`, `P-`, `S-`). It takes the first pair, by rank, that blocks: in `ROUTE` first, for `APP` if that application has one, else the first application in the file. The screen names the file. The request's tokens, time and start come from the route's own request file (`PP-eval.json` for PP, `P-eval.json` for P and S, `A-interim.json` for A), not from the stage 2 file, which has none.

Until a stage 2 file is in the repo, the fallback is the 16 Dec one-request run's rank 1 pair for 13330607 (`results/2026-12-16/A-eval.json`) with its stage 1 quotes. The verdict panel then reads "Stage 1 quotes only … Stage 2 has not checked this pair, so it does not count as blocking", and the captions say the same. While the fallback or the interim table is used, the top bar reads `replay · interim data` and the results card carries an `interim` badge.

## Shots

Times are for the cut without shot 5 (1:47). With shot 5 the video is 2:12 and shot 6 starts at 2:00.

| # | Time | On screen | Caption |
| --- | --- | --- | --- |
| 1 | 0:00 to 0:10 | Start screen, `Step 1 · search the whole pile`. The claim is pasted, the filing date fills, the pointer presses `Search 1,199 patents`. Under the button: `Sends the claim and all 1,199 patents in one request: <billed input tokens>, as billed on <day>.` At 0:07 the running screen opens. | *generated:* `Step 1: Savant reads all 1,199 patents in one request.` |
| 2 | 0:10 to 0:35 | Running screen: the claim's elements appear one by one. Panel: patents sent, tokens sent (billed), clock running compressed to the real time, the replay label. At the end: `Answer received. Checking each quote against the patent text.` | 0:10 `An examiner rejects a claim as obvious by combining two earlier patents.` · 0:21 `ArtPair looks for a pair that, read together, discloses every element of the claim.` · 0:27 *generated:* `Replay of the <day> run. The real call took <m:ss>.` |
| 3 | 0:35 to 1:05 | Result screen, `Step 2 · quote every element from the pair, check every quote`. The pair's table from `obf.report` (`Pair 2: US7251832 + US5995624`, `confidence not given · 6 of 6 quotes checked`, `These quotes come from the second pass, which read both patents in full.`) scrolls to its end and back. Right: verdict panel `Blocks the claim`, `3 of the 10 pairs checked for this claim block it.`, its file; the search facts (1,199 patents, 3,836,565 billed, 189 s (3:09), subq-savant-1.4, `ranked 2 by one request that returns pairs only`, replay label `replay of the run at 16:26 on 19 Dec, real time 3:09`); the yardstick line. | 0:35 *generated:* `Step 2: a short check reads the pair's two patents and quotes every claim element.` · 0:44 *generated:* `Of the first 10 pairs the request returned for this claim, 3 block it. This one was ranked 2.` · 0:52 to 1:05 *generated:* `All 6 elements quoted, every quote checked against the patent text: this pair blocks the claim.` |
| 4 | 1:05 to 1:35 | `Split the pile`: 30 rows of 40 in patent-number order. At 1:07.5 the patents of this claim's three blocking pairs light up green, the shown pair's rows (3 and 8) outlined and labelled; the examiner's patent for 13444483 is amber, labelled context. Panel: `This pair: rows 8 and 3. No single piece holds both.`, then every arm's blocking pairs in one piece of 40 and in the whole pile (`split_check.md`), then the context line for the examiner's pairs. At 1:21.8 the pointer clicks `Retrieval`: the retriever's 40 light up blue and are listed; US7251832 and US5995624 `not in the 40`; `Pairs proposed from these 40: 0 of 3 block the claim.`; the 27 of 31 line. | 1:05 `Split the pile and a pair survives only if both of its patents land in the same piece.` · 1:13 *generated:* `Cut into pieces of 40, 3 of Savant's 54 blocking pairs keep both patents in one piece.` (pairs-only route, every checked pair: `split_check.md`, `### PP` table, row 40) · 1:21.9 *generated:* `The retriever's 40 for this claim held neither of this pair's patents. Of the 3 pairs proposed from them, 0 block.` · 1:28.5 *generated:* `43 of Savant's 54 blocking pairs use a patent the retriever's 40 did not hold.` (pairs-only route, every checked pair: `blocks-all-pairs.md`, reach table, row PP; the same scope as the README) |
| 5 | 1:35 to 2:00 | **Only when the case exists** (`OWN=`). A claim from outside the test set: pasted, searched, its first pair with the verdict panel. | 1:35 `Someone using it.` · 1:43 *generated:* `A claim from outside the test set: its first pair blocks the claim / does not block it.` |
| 6 | 1:35 to 1:47 | `Results`: `The score: pairs that block the claim` (built with `FINAL=1`: no interim badge); four rows of `blocks.md` for every arm (A, B, O, P, S, PP, and D, the Codex agent on 12 applications); its warning `The arms cover different numbers of applications.`; the 27 of 31 line; the yardstick. Right: the size steps, the search-aid sentence, the repo link. | 1:35 *generated:* `Pairs that block the claim, route by route.` (interim: `…: interim numbers, the run is still going.`) · 1:41.5 *generated:* `Yardstick: the examiner's own pair passes the same check for 5 of 25 applications.` |

The 15-second cut (`artpair-15s.mp4`) is shot 1 (0:00 to 0:10) followed by the last five seconds of shot 3 (1:00 to 1:05): the claim going into one request, then the pair with its verdict. The cut points come from `DIRECTOR.cut15`. `poster.png` is the frame at 1:02.

## Every number on screen and where it comes from

| On screen | Source |
| --- | --- |
| 1,199 patents, the squares | `data/corpus.jsonl.gz` |
| Billed input tokens, real time and start of the one request | the route's request file (`PP-eval.json`: `usage.input_tokens`, `seconds`, `started`), when it is a whole-corpus record (no `retrieved` list, over 1,000,000 billed tokens). Otherwise the 1,199-patent row of `size_steps.md` when it is the same application. Otherwise left out. |
| Claim, elements, the pair, its rank, quotes and checks | the chosen stage 2 file (`element_map_v2`, `verified_v2`), or on the fallback `results/2026-12-16/A-eval.json` (`element_map`) |
| Verdict | `verified_v2` true and no `error_v2`, as `scripts/block_table.py` defines blocking |
| Yardstick, retriever route on all 25 | `results/2026-12-19/coverage.md`, rows `Pairs checked` and `Pairs with a verified quote for every element` |
| Rows of the pair and of the examiner's patents | `data/corpus.jsonl.gz` sorted by patent number, `data/truth.json` via the record's `truth` |
| Blocking pairs per piece, per arm; examiner context per piece size | `results/2026-12-19/split_check.md` |
| The retriever's 40 | `results/2026-12-19/B-eval.json` when present, else `results/2026-12-16/B-eval.json` (the same 40: the retriever embeds title, abstract and claims only) |
| Route-by-route table | `results/2026-12-19/blocks.md` (lane 2, `scripts/block_table.py`), rows Applications, Pairs checked, Pairs that block, Applications with a blocking pair in their top 3; else `blocking.md`, else `blocking_interim.md` |
| Blocking pairs the retriever can't reach: shot 4 ("43 of Savant's 54") and the results card ("27 of 31", first 3 pairs per claim) | `blocks-all-pairs.md` reach table row PP; `blocks.md` reach table row `A + P + S + PP together` |
| Pairs proposed from the retriever's 40 for this claim that block ("0 of 3") | `results/2026-12-19/B-eval.requote.json` |
| Of the first n pairs for this claim, k block ("3 of 10") | the chosen stage 2 file, every checked pair of the application |
| Size steps | `results/2026-12-19/size_steps.md`, table `Tokens and time`, pending rows left out |
| Search-aid sentence, legend, pair markup | `obf/report.py` (`NOTE`, `LEGEND`, `_pair`) |

## Rules followed

- Replay is labelled in the app while the clock runs and on the result screen, with the real time of the call when the file has it. The top bar always says `replay`.
- No examiner-match score anywhere. The examiner's pair is drawn and listed only as context or yardstick.
- Token counts are billed `usage.input_tokens`, never an estimate.
- No key, token string, email address or local path in any frame: `build.sh` collects the text of every distinct screen into `visible_text.txt` and stops on a match, and writes contact sheets for a check by eye. The one account name on screen is the repo link on the results card.
- No music. The audio track is silence.

## X upload limits (checked 19 Dec 2026)

- Length: up to 140 s for accounts without Premium ([help.x.com, longer videos](https://help.x.com/en/using-x/premium-longer-videos)).
- Through the X API: at most 512 MB, at most 60 fps, H.264 High, yuv420p, progressive, closed GOP, AAC-LC mono or stereo; the API lists 1280x1024 as its largest frame ([docs.x.com, media best practices](https://docs.x.com/x-api/media/quickstart/best-practices)). x.com uploads take 1920x1080 ([Media Studio FAQ](https://help.x.com/en/using-x/media-studio-faqs)). If the post goes through the API, re-encode to 1280x720 first.
- The build writes H.264 High, yuv420p (TV range), 30 fps, closed GOP, CRF 18, AAC-LC stereo 128 kbps of silence, `+faststart`.
