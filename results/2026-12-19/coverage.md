# Coverage: retrieval arm's pairs against the examiner's own pairs

Read from `runs/eval/B-eval.requote.json` and `runs/eval/O-eval.requote.json` in Colab at 05:01 UTC,
19 Dec 2026. Deep corpus, SHA-256 `947997927b8c8963...`, 25 eval applications. Stage 2 is
`python -m obf.requote`: a short request that reads only the two patents of a pair (descriptions
up to 120,000 characters) and gives an exact quote for each claim element or marks it not disclosed.

| | Retrieval arm B, its top 3 pairs | Yardstick O, the examiner's pair |
| --- | --- | --- |
| Pairs checked | 64 | 25 |
| Failed calls | 0 | 0 |
| Pairs with a verified quote for every element | 20 (0.3125) | 5 (0.20) |
| Claim elements | 443 | 168 |
| Elements marked not disclosed | 98 | 41 |
| Elements disclosed per pair, mean | 5.39 of 6.92 | 5.08 of 6.72 |
| Quotes given | 345 | 127 |
| Quotes verified against the patent text | 319 | 111 |

Share of elements disclosed: B 345/443 = 0.78, O 127/168 = 0.76.

## What this says

- The stage 2 check finds every element in the examiner's own pair for 5 of 25 applications. A
  score of "every element quoted" therefore has a ceiling near 0.2 on this data with this checker.
- On this measure the pairs proposed from the embedding retriever's 40 cover the claim about as
  well as the pairs the examiner cited (0.78 against 0.76 of elements).
- Arm B proposed the examiner's exact pair for 0 of 25 and one examiner patent for 6 of 25
  (`B-eval.json`). So exact-pair agreement and element coverage are measuring different things.

## Limits

- The yardstick uses the claim elements written by arm B's stage 1 for the same application, and
  one pair per application. Arm B's column covers up to 3 pairs per application.
- A quote counts only if it matches the patent text exactly. An examiner may rely on a figure, on
  a combination of passages, or on what a skilled reader would infer; none of those can be quoted.
- Stage 1 for arm B: 25 applications, single_hit@3 0.24, pair_hit 0, both examiner patents in
  the 40 for 0 of 25, at least one for 6 of 25, verified_rate 0.8594, out_of_context 0,
  date_violations 1, input 3,306,903 tokens, output 424,054, cost $0.5427.
