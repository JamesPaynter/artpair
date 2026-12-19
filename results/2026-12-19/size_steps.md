# Size steps, whole-corpus arm, application 13330607

One application, the same prompt, a growing number of patents in the single request. Patents are the examiner's two references plus fill in a fixed order unrelated to content. Deep corpus: 8,528 characters of description per patent.

`Billed input tokens` is `usage.input_tokens` as returned by the API. `Estimated` is request bytes / 5.24, read from the run log.

| Patents | Estimated input tokens | Billed input tokens | Billed / estimated | Seconds | Output tokens |
| --- | --- | --- | --- | --- | --- |
| 309 | 981,471 | 977,321 | 0.9958 | 272 | 18,155 |
| 618 | pending | 1,965,520 | pending | 287 | 17,214 |
| 927 | pending | pending | | | |
| 1,199 | 3,841,435 | pending | | | |

The 618 estimate is filled in from the driver log when the 927 step finishes. Hit and quote columns are added when all four steps are in.
