# Post and entry form

Numbers here: 1,199 patents, `data/corpus.jsonl.gz`. 3.84M tokens: over the 25 claims each pairs-only request was billed 3,837,433 input tokens on average, 3,836,419 to 3,839,951 (`usage.input_tokens` in `results/2026-12-19/PP-eval.json`). The score is pairs that block the claim: every claim element covered by a quote that checks out against the patent text. The post makes no comparison between routes: on the like-for-like count the pairs-only route and the embedding search are level, 12 of 25 claims each (`results/2026-12-19/blocks-common.md`); the README gives the numbers with their counts.

## X post

Attach `demo/1-one-request.png`, then `demo/2-split.png` and `demo/3-report.png`, in that order. The post is 263 characters as X counts them (a link counts as 23).

```
Give ArtPair a patent claim. Savant reads all 1,199 patents in one 3.84M-token request and returns pairs that may block it. A short request then checks a quote for every claim element. A search aid.

https://github.com/JamesPaynter/artpair
@subquadratic #BuiltWithSavant #contest
```

## Entry form

**Project name:** ArtPair

**Short description** (at most 500 characters; this is 451):

```
ArtPair is a prior-art search aid for patent claims. Savant reads all 1,199 patents of a key-management corpus in one request, about 3.84M input tokens as billed, and returns pairs of patents that together may disclose every element of the claim. A short request then reads each pair's two patents in full and gives a quote for each element or says none. A pair counts only when every claim element has a quote that checks out against the patent text.
```

**Category:** Best Document Intelligence
