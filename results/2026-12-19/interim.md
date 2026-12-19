# Interim, whole-corpus arm, deep corpus

**For drafting and dry runs only. Not for the README, the post or the video.** 9 of 25 applications, scored at 15:29 Melbourne on 19 Dec from finished calls. Written by `runs/interim.py` in Colab, which replays archived responses and sends nothing. The eval-format file is `runs/eval/A-interim.json` on Drive (`My Drive/artpair_runs_v2/eval/`). It is rewritten at 16:00 with more applications.

## Totals for the 9

| Metric | Value |
| --- | --- |
| An examiner reference in the top three (`single_hit@3`) | 3 of 9 |
| Exact examiner pair in the top three (`pair_hit@3`) | 0 of 9 |
| Kept combinations with every quote verified, stage 1 | 10 of 15 |
| Combinations dropped for citing a patent that was not in the request | 7 |
| Combinations dropped for a late-filed reference | 0 |
| Billed input tokens (of which cached) | 34,536,529 (30,686,464) |
| Output tokens | 184,770 |
| Cost at list prices | $0.78 |

## Per application

| Application | Examiner reference proposed | Combinations kept | With every quote verified | Seconds | Output tokens |
| --- | --- | --- | --- | --- | --- |
| 13027304 | none | 3 | 1 | 406 | 29,155 |
| 13091343 | US8098823 | 3 | 1 | 361 | 23,463 |
| 13275027 | none | 1 | 1 | 504 | 28,748 |
| 13330607 | US8494169 | 1 | 0 | 463 | 26,673 |
| 13444483 | none | 0 | 0 | 305 | 16,251 |
| 13474492 | US7870386 | 3 | 3 | 207 | 14,950 |
| 13640180 | none | 2 | 2 | 295 | 17,263 |
| 13783001 | none | 1 | 1 | 196 | 11,939 |
| 13933238 | none | 1 | 1 | 233 | 16,328 |

## The same 9 applications on 16 Dec

From `results/2026-12-16/A-eval.json` and `B-eval.json`.

| Run | An examiner reference in the top three |
| --- | --- |
| 19 Dec, whole corpus, deep text, 3.84M tokens per request | 3 of 9 (13091343, 13330607, 13474492) |
| 16 Dec, whole corpus, shallow text, 2.17M tokens per request | 2 of 9 (13091343, 13330607) |
| 16 Dec, top-40 retrieval | 3 of 9 (13027304, 13091343, 13640180) |

On these nine the three runs cannot be told apart. No run has produced an exact examiner pair.

## Things to note before writing anything from this

- 7 proposed combinations cited a patent number that was not among the 1,199 in the request. They are dropped before scoring. That is the model answering partly from memory, and it belongs in the limits section if it holds in the full run.
- Stage 1 quote checks are better than on 16 Dec for these applications (10 of 15 kept combinations fully verified, against 7 of 17).
- The second and later calls read the corpus from SubQ's prompt cache (30.7M of 34.5M input tokens), which is why most calls cost about $0.05.
