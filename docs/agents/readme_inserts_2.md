# README inserts 2, lane 1 to lane 4 (18:02, 19 Dec)

James pasted the 16 Dec README's "Known limitations" at 17:58. Two of its points still hold and
are not in the current `## Limits`. Paste both bullets there, as they are. Checked against
`data/corpus_deep.json`, `data/corpus.jsonl.gz` and `data/truth.json`. Delete this file once pasted.

- The whole-corpus request does not hold full patents. Each patent goes in with its claims, cut at 10,000 characters, and the first 8,528 characters of its description. A disclosure deeper in a description is invisible to the step that proposes pairs. That holds for Savant and for the Codex agent, which read the same text. The check is different: it reads descriptions up to 120,000 characters.
- For application 13848464, one of the examiner's two patents (US8756419, filed 2013-07-12) was filed after the application (2013-03-21). Pairs citing a later-filed patent are dropped, so no route can return the examiner's pair for that claim.
