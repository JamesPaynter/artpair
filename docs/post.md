# Post and entry form

Numbers here: 1,199 patents, `data/corpus.jsonl.gz`. 3.84M tokens: the full-size request billed 3,840,040 input tokens (`results/2026-12-19/size_steps.md`). The score is pairs that block the claim: every claim element covered by a quote that checks out against the patent text. Blocking-pair counts for Savant's arm go in when its stage 2 file is in `results/2026-12-19/`.

## X post

Attach `demo/1-one-request.png`, then `demo/2-split.png` and `demo/3-report.png`, in that order. The post is 271 characters as X counts them (a link counts as 23).

```
Give ArtPair a patent claim. Savant reads all 1,199 patents in one 3.84M-token request and picks up to 40. A short request proposes pairs and quotes every claim element; each quote is checked. A search aid.

https://github.com/JamesPaynter/artpair
@subquadratic #BuiltWithSavant #contest
```

## Entry form

**Project name:** ArtPair

**Short description** (at most 500 characters; this is 412):

```
ArtPair is a prior-art search aid for patent claims. Savant reads all 1,199 patents of a key-management corpus in one request, about 3.84M input tokens as billed, and keeps up to 40 it would rely on. Short requests then propose pairs of patents that together disclose every element of the claim, and quote each one. A pair counts only when every claim element has a quote that checks out against the patent text.
```

**Category:** Best Document Intelligence
