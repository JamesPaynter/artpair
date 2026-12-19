# ArtPair

Give it one patent claim. It finds pairs of older patents that, read together, block the claim, and proves each pair with exact quotes. Built with SubQ Savant 1.4 for the Contextmaxxing contest.

## The result

25 real patent claims. Every method proposes 3 pairs per claim. The same check scores all of them.

| Method | Pairs that block the claim | Claims with a blocking pair | Time per claim | Cost per claim |
| --- | --- | --- | --- | --- |
| **Savant 1.4 reads all 1,199 patents in one request** | 22 | 12 of 25 | 3.5 min | $0.05 |
| GPT Astra 6.3 max effort (Codex) searches the patents as files | 36 | 18 of 25 | 8.8 min | about $4.00 |
| Embedding search picks 40 patents, Savant reads those | 20 | 12 of 25 | 2.9 min | $0.02 |
| The patent examiner's own pair | 5 | 5 of 25 | | |

**GPT Astra found more. Savant did it in one request, about 80 times cheaper and 2.5 times faster.**

## The challenge

The contest asks for a project that depends on Savant seeing a large context in one request, in a way a short-context model with retrieval could not match.

Our task: a patent claim is a list of parts. Two older patents **block** the claim when, read together, they contain every part. This is how a US examiner rejects a claim as obvious (35 USC 103). Given one claim and a pile of 1,199 older patents, find the pairs that block it.

## The model

Savant 1.4 accepts about 4 million tokens in one request. The whole pile fits.

![All 1,199 patents in one request](demo/1-one-request.png)

| Step | What happens |
| --- | --- |
| 1. Propose | Savant reads all 1,199 patents and the claim in **one request**, about 3.84M input tokens, and returns up to 30 pairs as patent numbers. Nothing filters the pile first. Median 211 seconds, $0.048 per claim at list price with the pile cached. |
| 2. Check | One short request per pair reads those two patents in full and must give an exact quote for every part of the claim, or say "none". Code then checks that each quote is in the patent, word for word. |

A pair counts as **blocking** only when every part of the claim has a checked quote. That is the only score used here.

Model `subq-savant-1.4`, Responses API. Code: `obf/pick.py` (step 1), `obf/requote.py` and `obf/verify.py` (step 2).

## Why we chose this task

A blocking pair is two separate things that only matter together. One patent has most of the claim. The other has the missing part. Neither is the answer alone, and the second is only worth anything once you know what the first lacks.

A search engine scores patents one at a time. We bet that a model holding the whole pile at once could match the two halves, wherever they sit, and that a route which only sees a slice could not.

## Results

First 3 pairs per claim, 25 claims, same check.

| Method | Pairs that block / pairs checked | Claims with a blocking pair |
| --- | --- | --- |
| GPT Astra 6.3 max effort (Codex), file search | 36 of 71 | 18 of 25 |
| Savant reads all 1,199 | 22 of 63 | 12 of 25 |
| Embedding search picks 40, Savant reads those | 20 of 64 | 12 of 25 |
| The examiner's own pair | 5 of 25 | 5 of 25 |

- **Savant and the embedding search are level.** 12 claims each.
- **GPT Astra did better.** It had a blocking pair on 6 claims where Savant had none, and Savant never had one where Astra did not (paired test p = 0.03, not corrected for the 21 tests in `results/2026-12-19/blocks-common.md`).
- **Savant is the cheap, fast one.** One request against 47 shell commands. 3.84M input tokens against 5.0M. About 5 cents against about $4.
- **The check is strict.** The examiner's own pair passes it for 5 of 25 claims, because a figure or an inference cannot be quoted.

Savant returns up to 30 pairs per claim. Checking its first 10 gives 54 blocking pairs out of 178, on 14 claims.

**What breaks when the pile is split.** Of those 54 blocking pairs:

![The same claim through an embedding search that keeps 40 patents](demo/2-split.png)

- 43 use a patent the embedding search's 40 did not include.
- Sort the pile by patent number and cut it into equal pieces. A pair can only be found when both patents are in one piece:

| Patents per piece | Pieces | Blocking pairs still findable |
| --- | --- | --- |
| 40 | 30 | 3 of 54 |
| 120 | 10 | 10 of 54 |
| 300 | 4 | 16 of 54 |
| 600 | 2 | 34 of 54 |
| 1,199 (no split) | 1 | 54 of 54 |

## What we learned

The bet was wrong for this task. The window was not needed.

A claim comes apart into parts, and every part is something you can search for. An agent can look up one part, read what it finds, then go looking for the part still missing. GPT Astra did exactly that, 47 commands at a time, and found more blocking pairs than Savant did reading everything at once. What the window bought was one request for 5 cents.

A better test of a long window is a task where the answer depends on everything read and cannot be looked up. A murder mystery is one. Give the model a whole Agatha Christie novel with the last chapter removed and ask who did it. The clues are spread across the book, no search query finds "the clue", and the answer is one line that is right or wrong: "the killer was Jack". A model that reads in slices has nothing to search for. That is the experiment we would run next.

## Try it

![The report for one claim](demo/3-report.png)

```sh
pip install httpx numpy
export SUBQ_API_KEY="<your key>"   # your SubQ API key
python -m obf.search --claims my_claims.txt --filed 2013-06-11 --title 'Key escrow device' --out report.html
```

The report lists each pair, says whether it blocks, and shows the quote behind every part of the claim. This command uses an earlier single-request version, where Savant picks and quotes in one go. To open the worked example from the two-step route, with no API call:

```sh
python -m obf.search --from-run results/2026-12-19/PP-pairs.requote.json \
  --request results/2026-12-19/PP-eval.json --app-id 13444483 --out report.html
```

Offline tests: `make test`.

## Limits

- 25 claims, one run per method. Small differences cannot be told apart.
- Savant ran at reasoning effort "high" and GPT Astra at "max". Savant at "max" was not tested.
- GPT Astra ran on a Codex subscription. $4.00 is its token use at OpenAI's list price: 5.0M input tokens per claim, 4.9M of them cached, and 19K output, at $8, $0.40 and $40 per million (`usage` in `results/2026-12-19/D-eval.json`). Savant's cost is its list price with the pile cached.
- Time and cost are for proposing the pairs. The check is the same for every method and is not included.
- Our embedding search is a simple one. A stronger index would reach some of those 43 pairs. Not tested.
- The check proves a quote is in the patent. Whether the quote really teaches that part is judged by Savant. No second model or person graded it.
- The big request holds each patent's claims and the first 8,528 characters of its description. The check reads up to 120,000 characters.
- The pile is a 1,199-patent sample from one field, cryptographic key management, and 320 of them are patents some examiner cited. A real search is harder.
- A blocking pair is a lead for a person to read. It is not legal advice.

## Where things are

| Path | What |
| --- | --- |
| `results/2026-12-19/blocks-common.md`, `blocks.md`, `blocks-all-pairs.md`, `split_check.md` | Every count above, with per-claim rows. Rebuilt by `sh scripts/make_tables.sh` |
| `results/2026-12-19/` | Per-claim result files for every method |
| `docs/details.md` | The long version: how the numbers were made, earlier designs that were stopped, the 16 Dec run, how to reproduce |
| `data/` | The 1,199 patents, the 25 claims, the examiners' pairs |
| `obf/` | The code |
| `demo/` | Images, the example report, the replay app, the video build |
| `tests/` | Offline tests |

## How each method works

**Savant reads everything**

```mermaid
flowchart TD
  A["1 claim and all 1,199 patents"] --> B["Savant 1.4 reads them in one request, about 3.84M tokens"]
  B --> C["Up to 30 pairs, patent numbers only"]
  C --> D["The check, once per pair"]
  D --> E(["Blocking pairs"])
```

**Embedding search picks 40, Savant reads those**

```mermaid
flowchart TD
  A["1 claim, split into its parts"] --> B["Embedding search scores all 1,199 patents and keeps 40"]
  B --> C["Savant 1.4 reads only those 40, about 130K tokens"]
  C --> D["Up to 3 pairs"]
  D --> E["The check, once per pair"]
  E --> F(["Blocking pairs"])
```

**GPT Astra 6.3 (Codex) searches the patents as files**

```mermaid
flowchart TD
  A["1 claim and a folder holding the 1,199 patents as files"] --> B["GPT Astra 6.3 at max effort runs shell commands: search, open, read"]
  B -->|"about 47 commands and 22 files opened per claim"| B
  B --> C["Up to 3 pairs"]
  C --> D["The check, once per pair"]
  D --> E(["Blocking pairs"])
```

**The check every pair goes through**

```mermaid
flowchart TD
  A["One pair and the parts of the claim"] --> B["Savant 1.4 reads the two patents in full"]
  B --> C["For each part: an exact quote, or none"]
  C --> D["Code looks for each quote in the patent text, word for word"]
  D --> E{"Every part has a matched quote?"}
  E -->|yes| F(["The pair blocks the claim"])
  E -->|no| G(["The pair does not block"])
```
