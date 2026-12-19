# Post and entry form

Numbers here come from `results/2026-12-16/`. 1,199 patents: `data/corpus.jsonl.gz`. 2.17M tokens: `usage.input_tokens` in `A-eval.json`, 2,170,829 to 2,174,361 per request. 7 of 25: `single_hit@3` in `summary.md`. 6 of 25: "At least one truth ref in context" for B in `summary.md`. When the full 19 Dec eval files are in `results/2026-12-19/`, the token count and hit count are swapped for theirs, both from that run.

## X post

Attach `demo/1-one-request.png`, then `demo/2-split.png` and `demo/3-report.png`, in that order. The post is 270 characters as X counts them (a link counts as 23).

```
Give ArtPair a patent claim. Savant gets all 1,199 patents in one 2.17M-token request and proposes prior-art pairs. Each quote is checked. It named an examiner's reference for 7 of 25 claims. A search aid.

https://github.com/JamesPaynter/artpair
@subquadratic #BuiltWithSavant #contest
```

## Entry form

**Project name:** ArtPair

**Short description** (at most 500 characters; this is 444):

```
ArtPair is a prior-art search aid for patent claims. It sends all 1,199 patents of a key-management corpus to SubQ Savant in one request, about 2.17M input tokens as billed, and asks for pairs of patents that together disclose every element of the claim, with quotes. Each quote is checked against the patent text. On 25 test applications it named one of the examiner's two references for 7. A top-40 retriever kept one within reach for only 6.
```

**Category:** Best Document Intelligence
