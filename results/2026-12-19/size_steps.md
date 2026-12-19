# Size steps, whole-corpus arm, application 13330607

One application, the same prompt, a growing number of patents in the single request. Patents are the examiner's two references (US7565702 and US8494169) plus fill in a fixed order unrelated to content. Deep corpus: 8,528 characters of description per patent. One call per step at temperature 1, so differences between rows include run-to-run variation.

All figures are read from the Colab run logs and the per-step result files (`runs/eval/A-eval.shard3of4.n<N>.json`, and `A-eval.shard3of4.json` for the full corpus). `Billed input tokens` is `usage.input_tokens` as returned by the API. `Estimated` is request bytes / 5.24.

## Tokens and time

| Patents | Estimated input tokens | Billed input tokens | Billed / estimated | Seconds | Output tokens |
| --- | --- | --- | --- | --- | --- |
| 309 | 981,471 | 977,321 | 0.9958 | 272 | 18,155 |
| 618 | 1,966,779 | 1,965,520 | 0.9994 | 287 | 17,214 |
| 927 | 2,954,026 | 2,951,805 | 0.9992 | 511 | 31,389 |
| 1,199 | 3,841,435 | 3,840,040 | 0.9996 | 463 | 26,673 |

The full request is 1,199 patents and 3,840,040 billed input tokens in one call. Nothing was cached on any of the four calls (`cached_tokens` 0). Of the 26,673 output tokens on the full call, 25,520 were reasoning.

## What was proposed

| Patents | An examiner reference in the top three | Exact examiner pair | Combinations kept | Kept combinations with every quote verified |
| --- | --- | --- | --- | --- |
| 309 | yes, US7565702 | no | 2 | 1 |
| 618 | no | no | 2 | 0 |
| 927 | yes, US8494169 | no | 1 | 0 |
| 1,199 | yes, US8494169 | no | 1 | 0 |

`Combinations kept` counts proposals left after dropping any that cite a patent filed after the application or a patent that was not in the request.

At 927 and at 1,199 patents the model returned the same pair, US8315394 with US8494169.

The quote check in these rows is stage 1 only: the model quoting from a multi-million-token request. Stage 2 quoting has not been run on them yet.

## Rate limit met on the way

The account is on SubQ's Start tier, which the API reported as 5,500,000 tokens per minute for `subq-savant-1.4`. One full request is about 3.85M tokens, so two cannot start in the same minute. The first attempt at five parallel streams had every stream but one refused with HTTP 429. The client now waits for the time the API asks and resends (`obf.post`, commit db6c512), so parallel streams take turns at about one full request every 42 seconds.
