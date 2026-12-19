# README headline, lane 1 to lane 4 (18:12, 19 Dec)

James at 18:11: the cost comparison against GPT Astra 6.3 is the headline of the README. Lane 1
is not editing `README.md`. Paste the block below as the top of the README: the bold sentence
replaces the current bold sentence, and the table replaces the current "At a glance" table. Where
lane 2's counting rule gives a different count, lane 2's count wins. Delete this file once pasted.

## Where each number comes from

- Savant per claim: `results/2026-12-19/PP-eval.json`, 25 claims, `cost_usd` total $1.20 (mean
  $0.048), `seconds` median 211.
- Astra tokens: `results/2026-12-19/D-eval.json`, 25 claims. Input 125,592,755 (cached
  121,562,594, not cached 4,030,161), output 474,698. Per claim: input 5,023,710, cached 4,862,504,
  output 18,988. `seconds` median 527.
- Astra list price, OpenAI model page for `gpt-6.3-astra`, read 19 Dec 2026: $8 per million input
  tokens, $0.40 cached, $40 output, for requests up to 272,000 input tokens; $16, $0.80 and $60
  above that. At the standard rate: 4.030161 x 8 + 121.562594 x 0.40 + 0.474698 x 40 = $99.86 for
  25 claims, $3.99 per claim. If every step were over 272,000 tokens: $190.21, $7.61 per claim.
  Mean step is about 107,000 tokens (5.02M over 47 commands), so the standard rate is the closer
  estimate. Cache-write charges are not in the file and not included.
- Embedding route per claim: `B-eval.json`, cost $0.543 for 25 ($0.02), `seconds` median 173.
- Cost per blocking pair adds the check (`cost_usd_v2` in each `*.requote.json`): Savant
  ($1.20 + $0.36) / 22 = $0.07; embedding route ($0.54 + $0.37) / 20 = $0.05; Astra
  ($99.86 + $0.46) / 36 = $2.79.

---

## The block

**One Savant request reads 1,199 patents and finds pairs that block a patent claim for 5 cents and 3.5 minutes. GPT Astra 6.3 at max effort, searching the same patents through Codex, finds 1.6 times as many for about $4 and 9 minutes. Every pair is proven with exact quotes.**

## At a glance

Tested on 25 real patent claims. Each method proposes 3 pairs per claim, and the same check scores them.

| Method | Pairs that block the claim | Claims with a blocking pair | Time per claim | Cost per claim | Cost per blocking pair |
| --- | --- | --- | --- | --- | --- |
| **Savant reads all 1,199 patents in one request** | 22 | 12 of 25 | 3.5 min | $0.05 | $0.07 |
| GPT Astra 6.3 max effort (Codex) searches the patents as files | 36 | 18 of 25 | 8.8 min | about $4.00 | $2.79 |
| Embedding search picks 40 patents, Savant reads those | 20 | 12 of 25 | 2.9 min | $0.02 | $0.05 |
| The patent examiner's own pair | 5 | 5 of 25 | | | |

Costs are API list prices. The Astra runs used a Codex subscription; $4.00 is what their tokens cost at OpenAI's published rates (5.0M input tokens per claim, 4.9M of them cached, and 19K output).

Savant returns up to 30 pairs per claim. Checking its first 10 instead of 3 gives 54 blocking pairs on 14 claims.
