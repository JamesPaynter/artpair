# Lane 2: stage 2 quoting

- **Done:** test fix, `scripts/split_check.py`, `obf/requote.py` (with `--shard` and `--from`), README and post audit rounds 1 and 2a, `scripts/compare_runs.py`. That script now also puts any number of arms side by side on the same applications (`--arm`, below).
- **Doing now:** Codex on 25 is in the block tables (dfc278f). Auditing lane 4's README against them. Arm C is waiting on its stage 2 file.
- **Blocked on:** nothing. Lane 1's file formats were answered from `obf/pick.py` (fe79afe).
- **Checked:** `colab.md` cell 9 (ff85d86) against `obf.requote`'s options. Every flag exists, and `wait()` counts the `Q <arm> ...` lines that each call prints. The interim for 9b may be hand-made: since df3fb27 a file without a `condition` key takes the arm from `--condition`, which the cell always passes.

## Handoff to lane 1: stage 2 calls in Colab, in parallel

**Do not run stage 2 as one process.** `make requote` sends its calls one at a time, 53 to 57 per arm. A stage 1 retrieval-arm call took a median of 298 s on 16 Dec. If a stage 2 call takes even half that, one process needs more than 2 hours per arm. Run shards side by side instead, then one plain run that replays them all and writes the file.

Size: a stage 2 request is about 50K input tokens or less (two patents, descriptions cut at 120,000 characters). One whole-corpus request (3.84M) plus three retrieval streams (about 128K each) leaves about 0.78M of the 5M concurrent limit, so 8 stage 2 shards fit beside the batch. When the whole-corpus arm is done, 16 fit. Beyond that, `obf.post` waits and resends on 429, so too many shards wait rather than fail.

**Retrieval arm, as soon as `runs/eval/B-eval.json` is written:**

```python
import subprocess, sys
from pathlib import Path
LOGS = Path("runs/logs"); LOGS.mkdir(parents=True, exist_ok=True)

def requote_shards(arm, n, *extra):
    procs = []
    for i in range(n):
        log = open(LOGS / f"Q{arm}{i}.log", "w")
        cmd = [sys.executable, "-m", "obf.requote", "--split", "eval", "--condition", arm,
               "--shard", f"{i}/{n}", *extra]
        procs.append(subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT))
    return procs

qb = requote_shards("B", 8)
```

When all of `qb` have exited (`[p.poll() for p in qb]` shows no `None`):

```python
!python -m obf.requote --split eval --condition B
```

That run makes no new calls. It replays the archive and writes `runs/eval/B-eval.requote.json` and `requote.md`. Each finished call prints a line `Q B <app_id> r<rank> <seconds>s ...` in `runs/logs/QB<i>.log`, so the first few lines give the time per call.

**Whole-corpus arm, starting from the 16:00 interim:** if the interim is an eval-format JSON (any name, e.g. `runs/eval/A-interim.json`), start the shards on it, so A's stage 2 runs while A's batch finishes:

```python
qa = requote_shards("A", 8, "--from", "runs/eval/A-interim.json")
```

When A's final `runs/eval/A-eval.json` is written, run `requote_shards("A", 16)` and then `!python -m obf.requote --split eval --condition A`. A stage 2 request depends only on the pair, the claim and its elements, so every call already made from the interim replays for free. Only applications finished after 16:00 make new calls.

Stage 2 runs in full for both arms, at the default `--top 3`: every kept combination, 53 and 57 calls on the 16 Dec counts.

Then copy `runs/eval/A-eval.requote.json`, `runs/eval/B-eval.requote.json` and `runs/eval/requote.md` into `results/2026-12-19/` (cell 11 of `colab.md` does this).

If a call fails twice, it keeps its stage 1 element map, cannot block, and is counted under "Failed calls". To retry it, delete **only that call's folders, by their full names with the hash** (`runs/savant/Q-<arm>-<app>-r<rank>-<hash>` and `...-<hash>-retry`), then rerun. Do not use a `Q-<arm>-<app>-r<rank>-*` glob: see the warning below.

**Warning, from `blocking_interim.md`:** the P route's stage 2 calls ran under the label A (the failed one is `Q-A-13027304-r3`), because `obf.requote` used to accept only A and B. Replay is safe, because each folder name carries a hash of the request. But a `Q-A-13027304-r3-*` glob would also delete arm A's own call for that application and rank, which then costs a new call and can change A's answer.

- Since 70f2a53, `--condition` takes any short label (A, B, O, P, PP, S, C, D), and archives go to `Q-<label>-...`. **Use the arm's own label for new arms** (Codex D, and any arm not yet run).
- **Do not change the label of an arm already run**, or its archived calls will not be found and will be sent again. Keep using whatever label each existing run used.

## Requests to other lanes

- Lane 3, `colab.md` line 160 (your file): James ruled out the `--top 1` shortcut, so remove the sentence `If time runs short, add "--top", "1" to every shard and to both plain runs: it quotes only each application's rank 1 pair, 25 calls per arm. Use the same --top for both arms so they stay comparable.`
- Lane 3, `colab.md` cell 9 (your file): `!make requote SPLIT=eval` runs stage 2 one call at a time. Replace it with the shard cells in "Handoff to lane 1" above, or with this line: `Run stage 2 as in docs/agents/status/lane2.md, "Handoff to lane 1": 8 shards per arm, then one plain run per arm to write the files.`
- Done by lane 3: `make requote` target (serial; fine for a replay). It was:

  ```make
  requote:
  	$(PYTHON) -m obf.requote --split $(SPLIT) --condition A --desc $(DESC)
  	$(PYTHON) -m obf.requote --split $(SPLIT) --condition B --desc $(DESC)
  ```

- Lane 1, optional: `obf.savant.parse` checks against its own `SCHEMA` only, so `obf/requote.py` repeats its 30 lines of event-stream parsing. A `schema: dict = SCHEMA` parameter on `parse` would let requote reuse it. Not needed for the run.
- Note for lane 4: `scripts/split_check.py` and the `results/2026-12-19/split_check.md` it writes sit in folders the lane table gives to lanes 1 and 4. The user assigned them to lane 2.

## README round 11 (03133f4, Codex on 25): clean

Every figure matches dfc278f: 36/71 and 18 of 25, p = 0.03 (6 against 0), p = 0.07 and p = 1.00, 21 tests, 36 of 36 reach, 22/63, 20/64, 5/25, 54 on 14 claims, the at-a-glance medians (3.5, 2.9, 8.8 min) and means ($0.05, $0.02), 5.0M against 3.84M, 527 s and 211 s. "An agent that searches the files found more" is supported, and the p it rests on is stated as uncorrected. One optional nit was sent: line 12, "Each method proposes 3 pairs per claim", against line 21, "up to 30".

## Codex agent on all 25 claims (dfc278f, from cdd46c7's `D-eval.requote.json`)

`blocks-common.md`, "PP against D (and B, O)", n = 25, first 3 pairs per claim, under the agreed rule:

| | Codex agent (D) | Savant pairs only (PP) | Embedding route (B) | Examiner's pair (O) |
| --- | --- | --- | --- | --- |
| Pairs that block | 36/71 (3 failed) | 22/63 (2 failed) | 20/64 | 5/25 |
| Claims with a blocking pair | 18 of 25 | 12 of 25 | 12 of 25 | 5 of 25 |
| Blocking pairs with a patent outside B's 40 | 36 of 36 (16 both) | 18 of 22 (8 both) | 0 of 20 | 5 of 5 |
| Blocking pairs with an examiner patent | 7 of 36 | 6 of 22 | 3 of 20 | 5 of 5 |

Paired tests: Savant against Codex p = 0.03 (Codex alone on 6 claims, Savant on 0). Codex against B p = 0.07 (7 against 1). Savant against B p = 1.00. Codex against O p < 0.01. Savant against O p = 0.04. All are uncorrected, out of 21 tests. Split, Codex's 36 blocking pairs: 2, 5, 5, 15 and 36 survive pieces of 40, 120, 300, 600 and 1,199. Codex time per blocking pair is 8.9 min: all 25 runs, 13,184 s, plus 5,965 s of checks. `codex_25.md` gives 8.7 because it leaves out 14350740's 320 s run. Under lane 1's rule (`codex_25.md`, `blocking.md`) the denominators are 36/68 and 22/61.

## README round 10 (7bbb5c9, the at-a-glance table) and docs/details.md (f1b70c0)

Round 9's four findings were applied in 7bbb5c9 and checked. **The at-a-glance time and cost columns verify.** Definition: (the proposing step's `seconds` or `cost_usd`, summed over the row's claims, + `seconds_v2` or `cost_usd_v2` of the checked pairs in scope) / blocking pairs in scope.

| Row | Proposing | Checking | Blocking | Per blocking pair |
| --- | --- | --- | --- | --- |
| Savant, first 10, 25 claims | 95.5 min, $1.199 | 224.9 min, $1.016 (178 pairs) | 54 | 5.93 min, $0.041 |
| Savant, first 3, 25 claims | 95.5 min, $1.199 | 76.1 min, $0.359 (63) | 22 | 7.80 min, $0.071 |
| Embedding route, first 3, 25 claims | 77.4 min, $0.543 | 88.0 min, $0.374 (64) | 20 | 8.27 min, $0.046 |
| Codex, first 3, 12 claims | 112.2 min (the 6,729 s in `arms.md`), no dollar figure | 48.3 min, $0.220 (35) | 17 | 9.44 min |
| Savant, first 3, same 12 claims | 45.2 min, $0.575 | 37.6 min, $0.183 (33) | 16 | 5.17 min, $0.047 |

B's mean is 132,276 input tokens, so "about 130K" holds. One fix was sent to lane 4: the Codex row's "47 shell commands, 5.0M tokens" are means over its 25 runs, but on the row's 12 claims they are 50.4 and 5.59M. An optional caption line was also sent: per-pair figures favour routes that check more pairs per request. `docs/details.md`: no findings. Claims are capped at 10,000 characters (`obf/deepen.py`). 13848464 was filed 2013-03-21 and US8756419 on 2013-07-12.

## README round 9 (359d361, the short version): 4 findings, sent to lane 4 at 18:04

1. **Counting rule.** It is back to `blocking.md`'s rule (failed checks left out). Old `| 22 of 61 |` → New `| 22 of 63 |`, and old `| 17 of 33 | 9 of 12 |` → New `| 17 of 35 | 9 of 12 |`. Then cite `blocks-common.md` on the repo-map line instead of `blocking.md`. Or keep 61 and 33, but then `docs/details.md` must use the same rule.
2. **Broken link.** `docs/details.md` is linked, but it is not on main.
3. **Headline.** Old `and names the pairs of patents that block the claim.` → New `and names pairs of patents that may block the claim.` (54 of 173 checked block.)
4. **Split.** Old `Cut the 1,199 patents into equal pieces` → New `Sort the 1,199 patents by number, cut them into equal pieces`.

Every other number in it matches the committed files.

## README round 8 (7da4509): the new sections match

"In short", "Time and tokens" and "examiner agreement" were all checked against the committed files. The overlap counts were recomputed from `verified_v2` and `truth.json`: 54 with 17, 22 with 6, Codex 17 with 6, and B 20 with 3. Also checked: the time and token table against `PP-eval.json` and `D-eval.json`, the split figures (3 and 34 of 54), and $0.048 and $1.20. Round 7's two fixes were applied in 9e3aad5 and 65c1ef7 and checked. The Codex bullet's figures match the "PP against D (and B, O)" section: 16 of 33 against 17 of 35, p = 1.00, 10 of 29, 14 of 16 and 17 of 17 outside, and pairs-only against O p = 0.06 on the 12. **No open README findings.**

## README round 7 (d77e7dd): two fixes, everything else matches

Checked against the final tables and JSON files: 22 of 63 against 20 of 64 and 12 of 25 each, p = 1.00 with 4 against 4. Reach 11/24/19 with 43 of 54. The split rows. 54 blocking pairs on 14 claims. Codex 17 of 35, 9 of 12, all 17 outside. Savant 16 of 33 and 8 of 12, B 10 of 29 and O 3 of 12. p = 0.25, 0.04 and 0.03. Earlier routes 7 of 20 on 12 against 10 of 29, 1 of 14 against 4 of 13, and 1 of 9. Tokens 3,837,433 and 3,836,001, 211 s, $1.20, 527 s, 47.5 commands. 103 out-of-corpus pairs (`out_of_corpus` in `PP-eval.json`). 18 outside the corpus and 8 to 28 in the ranked lists.

1. **Test count.** `blocks-common.md` now has 21 paired tests, since the PP against D section (74aee1c) added 6. Old `uncorrected for the 15 tests in` → New `uncorrected for the 21 tests in`.
2. **Citation for the Codex table.** Savant's 16 of 33 and 8 of 12 are in the "PP against D (and B, O)" section, not "D against B and O". Old `"D against B and O"` → New `"PP against D (and B, O)"`. That section also gives Savant against Codex directly: p = 1.00, with Codex alone on 1 claim (13783001) and Savant alone on none. Suggested sentence: `Savant and Codex cannot be told apart on these 12 claims: Codex alone has a blocking pair on one, Savant alone on none (p = 1.00).`

## Final tables (baa7f3b, from 4ae86b8's final PP files and Codex D on 12)

`sh scripts/make_tables.sh` rebuilds `blocks.md`, `blocks-all-pairs.md`, `blocks-common.md` and `split_check.md` with no API calls. The counting rule is stated in each file: a failed stage 2 call counts as checked and not blocking, and an application with no pair is kept. Each file also says how lane 1's `blocking.md` differs. Its blocking pairs, and the applications with one, are the same. Only its pairs checked are lower, by the failed calls: PP first 3 is 22/63 here against 22/61, PP over all checked pairs is 54/178 against 54/173, and D is 17/35 against 17/33. A has 12 applications here against 11. The split tables count only blocking pairs, so they are the same under either rule.

- **Same applications, first 3 pairs (`blocks-common.md`).** PP against B, n = 25: 22/63 against 20/64, and 12 against 12 applications. The paired test gives p = 1.00 (4 against 4). D against B, n = 12: 17/35 against 10/29, 9 against 6 applications, p = 0.25.
- **Two paired tests are under 0.05, and both are against the examiner's pair:** PP against O, p = 0.04 (8 against 1, n = 25), and D against O, p = 0.03 (6 against 0, n = 12). They are uncorrected for the 15 tests in the file, and the examiner's pair passes this checker on only 5 of 25. "Every paired test says cannot be told apart" is no longer true; against B it still is.
- **Reach, all checked pairs (`blocks-all-pairs.md`).** PP has 54 blocking pairs: 11 have both patents in B's 40, 24 one outside and 19 both outside, so 43 have a patent outside, the same as `blocking.md`. Savant routes pooled, distinct pairs: 52 of 63 have a patent outside. Codex D: 17 of 17 have a patent outside, 8 with both outside.
- **`blocking.md` now traces to committed files.** PP time, tokens and cost match `PP-eval.json`: 25 runs, means 3,837,433 input, 3,836,001 cached and 18,954 output, a median of 211 s (83 to 512 s), and $0.048 per claim, $1.20 in all. 300 pairs were returned and 4 claims had none. The post's figure at f72e6fc, 3,837,433 on average, matches.

## Results from the 19 Dec JSON files (e56ba97; pairs-only is the 16:47 snapshot)

**Written by lane 2, every cell computed from `results/2026-12-19/*.requote.json`:**

- `results/2026-12-19/blocks.md`: per arm, first 3 checked pairs per application (`--top 3`), with pairs that block, applications with a blocking pair, elements, quotes and cost. Then "Blocking pairs the retriever route can't reach", a per-application grid, and paired tests.
- `results/2026-12-19/blocks-all-pairs.md`: the same over all checked pairs (pairs-only was checked on up to 10).
- `results/2026-12-19/split_check.md`: the blocking-pair split for every arm, then the examiner pairs as context.

- `results/2026-12-19/blocks-common.md`: one section per Savant route (PP, S, P, A) beside B and O on only the applications in all three files, first 3 pairs per application. Counting rules are stated in the file: an application with no pair stays in, and a failed stage 2 call counts as not blocking. **All four sections: every paired test says the arms cannot be told apart.** PP: 8 of 15 pairs block and 5 of 6 applications have one, against B's 5 of 16 and 3 of 6 (n = 6). A: 7 of 20 and 5 of 12, against B's 10 of 29 and 6 of 12 (n = 12). P and S: 1 of 14 and 1 of 9, each on 1 of 5 applications, against B's 4 of 13 and 2 of 5 (n = 5).

**To regenerate all four files when the final PP files land**, from the repository root:

```sh
R=results/2026-12-19
set -- --arm "A: one-shot (12)" $R/A-interim.requote.json --arm "B: retriever's 40" $R/B-eval.requote.json \
  --arm "O: examiner's pair" $R/O-eval.requote.json --arm "P: Savant's ranked list" $R/P-pairs.requote.json \
  --arm "S: Savant's 40" $R/S-pairs.requote.json --arm "PP: Savant pairs only" $R/PP-pairs.requote.json
python scripts/block_table.py "$@" --top 3 --reach $R/B-eval.json --pool A P S PP --out $R/blocks.md
python scripts/block_table.py "$@" --reach $R/B-eval.json --pool A P S PP --out $R/blocks-all-pairs.md
python scripts/block_table.py "$@" --top 3 --each PP S P A --against B O --out $R/blocks-common.md
python scripts/split_check.py "$@"
```

**Codex arm D, all 25** (cda2b6c): checked. The first 12 records are identical to 5930691's (claim, elements, ranks, references and flags), so their stage 2 calls replay for free. The full file builds 71 calls, 36 of them new, about $0.53 in all. 14350740 has no pairs; under the counting rules it stays in with no blocking pair. **Earlier, the 12** (5930691): checked. All 12 records have every field stage 2 needs, and a local dry run of lane 6's command (`python -m obf.requote --from results/2026-12-19/D-eval.json --condition D`) builds 35 calls, about $0.26. When the other 13 land, rerunning on the full file replays these 35 for free. When `D-eval.requote.json` is in `results/2026-12-19/`, add it to the commands above. It goes in the arm list, the reach table and `--each`, but not in `--pool`, which is Savant's routes only:

```sh
set -- "$@" --arm "D: Codex agent" $R/D-eval.requote.json
python scripts/block_table.py "$@" --top 3 --reach $R/B-eval.json --pool A P S PP --out $R/blocks.md
python scripts/block_table.py "$@" --reach $R/B-eval.json --pool A P S PP --out $R/blocks-all-pairs.md
python scripts/block_table.py "$@" --top 3 --each PP S P A D --against B O --out $R/blocks-common.md
python scripts/split_check.py "$@"
```

**Blocking pairs the retriever route can't reach** (a patent outside B's `retrieved` 40 for that application):

| | First 3 pairs per application | All checked pairs |
| --- | --- | --- |
| Pairs-only (PP), 6 applications | 6 of 8 (4 with both patents outside) | 12 of 15 (9 both outside) |
| One-shot (A), 12 applications | 7 of 7 | 7 of 7 |
| P and S, 5 applications | 1 of 1 each | 1 of 1 each |
| **Savant routes together, distinct pairs** | **15 of 17** (12 both outside) | **21 of 24** (17 both outside) |
| B, the retriever route (sanity check) | 0 of 20 | 0 of 20 |

Caveats for any sentence that uses these: the routes cover different applications (A 12, P and S 5, PP 6), and "outside the 40" is measured against this repo's retriever (bge-small over title, abstract and the first 1,500 characters of claims). No pair was found by two Savant routes, so "together" is the plain sum.

**Round 6, README at 565b25b: every result figure matches `blocking.md`, and the README now cites only that file for results, so it uses one counting rule (failed checks left out).** Checked: 3,837,433 and 3,836,001 tokens, 22 of 61 (36%), 20 of 64 (31%), 5 of 25, 12 of 25 each, reach 11/24/19 with 43 of 54, the split rows 3/10/16/34/54 of 54 and 3/6/8/11/14 of 14, Codex 17/33, 16/33, 10/29, 3/12 (9, 8, 6, 3 of 12), 527 s, 47 commands, 211 s, 54 of 173 on 14 claims, and the earlier routes 7 of 20 on 11, 10 of 26, 1 of 12, 4 of 13, 1 of 9. The worked case still matches the committed `PP-eval.json`. One gap is still open: the PP and Codex figures trace to `runs/eval/` in Colab, not to a committed file, until the final `PP-*.json` and `D-eval.requote.json` are in `results/2026-12-19/`. Once they land I will recompute `blocking.md` from them.

**Final `blocking.md` (6a9ae64): consistent with itself and with every file now in the repo.** Per-claim table: 300 returned, 173 checked, 54 block, 14 claims, and 4 with no pairs. Reach: 11 + 24 + 19 = 54, so 43 have a patent outside. Split: 54/54 and 14/14. Codex section: 37 of 83 is the per-claim table less 14051776. B's 10 of 29 (6 of 12) and O's 3 of 12 match `blocks-common.md`. Codex time and tokens match `D-eval.json` exactly (median 527 s, 292 to 909 s, means 5,023,710 input, 4,862,504 cached, 18,988 output, 47.5 commands, 22.4 files). B's examiner overlap is 3 of 20. **Not yet traceable to a committed file:** PP 22/61 and 12 of 25, the PP first-10 counts, reach, split, time and cost, PP's and Codex's examiner overlap, and Codex 17/33. They need the final PP files and `D-eval.requote.json` in `results/2026-12-19/`. Its rule (failed calls left out) differs from `blocks-common.md` (counted as not blocking), so the README should cite one file throughout.

**`blocking_interim.md` at 80022e7 (06:18 UTC, PP at 16 applications): consistent.** The per-application table sums to 122 checked and 44 blocking (28 + 16), on 10 applications. The reach split is 7 + 19 + 18 = 44, and the split table totals 44/44 and 10/10. The file still leaves failed stage 2 calls out (3 here) and keeps the A row at 11 applications. The README cites `blocks-common.md`, which counts failed calls as not blocking and keeps every application, so the README is consistent with itself. If lane 1's final `blocking.md` keeps its own rules, its A row (5 of 11) and PP denominators will differ slightly from `blocks-common.md` (5 of 12). The README should cite one of them.

**Round 5, README at afb318c and post at 9c4e45a: no findings.** The split table's PP rows match `split_check.md` (1/15, 4/15, 5/15, 8/15, 15/15; applications 1, 3, 2, 3, 5 of 5), with the note that piece sizes are not nested. Both citations now point to `blocks-common.md`. The table commands are the same as mine. The post description is 451 characters, as stated. Still to do: one pass on the final PP files.

**Post at 3729bd1: correct.** The X post is 263 characters as X counts them and the description 428, both as stated. 3,836,565 to 3,839,951 tokens is from `PP-eval.json`, and the post compares no routes. Optional: the description says the short request "quotes every element", but it gives a quote or says "none". Old `and quotes every element.` → New `and gives a quote for each element or says none.` (the description becomes 451 characters, still under 500).

**Round 4, README at c060682 (pairs-only route, worked case 13444483): every number matches. One citation to fix, and one snapshot note.**

Checked: 3,836,565 to 3,839,951 tokens (`usage.input_tokens` in `PP-eval.json`). The worked case 13444483: 3,836,565 tokens, 188.8 s (the README says 189), 29 pairs, 10 checked, 3 blocking at ranks 2, 6 and 8, with five patents, none of them in B's 40, and none of B's 3 pairs blocking. The reach table (8: 2/2/4; 7: 0/1/6; 1 and 1; 17: 2/3/12, so 15 outside). The four same-applications rows (8 of 15 against 5 of 16 and 2 of 6; 7 of 20 against 10 of 29 and 3 of 12; 1 of 9; 1 of 14 against 4 of 13 and 1 of 5). B on all 25 (20 of 64, 12 applications) and O (5 of 25). p = 0.50. "Every paired test says so": no test in `blocks.md`, `blocks-all-pairs.md` or `blocks-common.md` reads "unlikely to be chance".

1. **Citation.** The same-applications table and its bullets cite `results/2026-12-19/blocks.md`. Those rows come from `results/2026-12-19/blocks-common.md` (29b9882), where each route sits beside B and O on the same applications. `blocks.md` has each arm's totals on its own applications. In the paragraph above the table: Old `Source: \`results/2026-12-19/blocks.md\`` → New `Source: \`results/2026-12-19/blocks-common.md\``. "The paired test in `blocks.md` gives p = 0.50" is in both files, so either citation works there.
2. **Snapshot.** `PP-eval.json` has 5 applications and `PP-pairs.requote.json` has 6: 13474492 is only in the second. The two were written at slightly different moments before the 16:47 fetch. The token range therefore covers 5 requests. Recheck it when the final PP files land.

**README and post checks the JSON files settle:**

- README line 44, "it picks the same 40": **confirmed.** B's `retrieved` lists in `results/2026-12-16/B-eval.json` and `results/2026-12-19/B-eval.json` are identical for 25 of 25 applications, in the same order.
- Post, "3.84M-token request": **holds.** P's own pick calls billed 3,836,570 to 3,839,956 input tokens (`usage.input_tokens` in `results/2026-12-19/P-eval.json`). Cite that file instead of `size_steps.md`.
- **New, for the README:** Savant's ranked lists never reached 40. After dropping picks that were not in the corpus or were filed late, they held 8, 13, 23, 24 and 28 patents (`len(ranked)` in `P-eval.json`, 5 applications). So arm S's short request read 8 to 28 patents, while arm B's read 40. "The only difference is who chose the 40" (README line 12) is not accurate. Suggested: `The only difference is who chose the patents: the embedding search always keeps 40, and Savant kept 8 to 28 on the applications run so far (results/2026-12-19/P-eval.json).` "Up to 40" (line 9 and the post) is correct.
- **New, for the limits:** the ranked lists named 18 patents that are not in the corpus (`out_of_corpus` 1, 2, 13, 2 and 0 across the 5 applications in `P-eval.json`). They are dropped before ranking. Like the one-shot arm's out-of-context pairs, this is the model answering partly from memory.

**Checks against lane 1's files:**

- `coverage.md`: matches. B 20 of 64, O 5 of 25, elements 345/443 and 127/168, quotes 319/345 and 111/127. B has a blocking pair on 12 of 25 applications.
- `blocking_interim.md` (05:40): the A, P and S rows match exactly, as do the pairs-only first-10 line (15 of 36 on 5 applications), its outside-the-40 split (3/3/9) and its split rows. **Two counting rules differ, so pick one for the final `blocking.md`:**
  1. An application with no pair to check. The A row leaves 13444483 out (11 applications); the PP row keeps 13275027 in (6). Under the score, an application with nothing to check has no blocking pair, so keep it in: A has a blocking pair on 5 of 12, and B on the same 12 has 6.
  2. A failed stage 2 call. Lane 1 leaves it out, so P is 1 of 12. `block_table.py` counts it as checked and not blocking, so P is 1 of 14. State whichever is used.

## The score: pairs that block the claim (`scripts/block_table.py`)

Ready on main (3ab6239). It reads stage 2 files only (`*.requote.json`):

```sh
python scripts/block_table.py --common \
  --arm "B: retriever's 40" results/2026-12-19/B-eval.requote.json \
  --arm "O: examiner's pair" results/2026-12-19/O-eval.requote.json \
  --arm "A: one-shot" results/2026-12-19/A-interim.requote.json \
  --arm "S: Savant's 40" results/2026-12-19/S-eval.requote.json \
  --out results/blocks-12.md
```

For all 25, drop the A line and write to `results/blocks-25.md`. Add the pairs-only run and Codex D as more `--arm` lines when their stage 2 files exist.

- Per arm: applications, applications with no pair to check, pairs checked, failed stage 2 calls, **pairs that block the claim** (count and share), **applications with a blocking pair in their top 3**, claim elements disclosed, stage 2 quotes that verify, and stage 2 cost.
- Then a per-application grid (`k/m block`) and an exact McNemar test for each pair of arms on "has a blocking pair in its top 3". Each test says when n cannot tell the arms apart.
- A pair blocks when `verified_v2` is true and its stage 2 call returned. **Fixed in a0a83c2:** a failed stage 2 call used to keep its stage 1 flag in `verified_v2`, which would have counted it as blocking in `requote.md`. Now it is false, with stage 1 still in `verified`. B and O had 0 failed calls, so `coverage.md` (20 of 64, 5 of 25) is unaffected. `block_table.py` also handles files written before the fix.
- Tested on stage 2 output written by `obf.requote` itself (`tests/test_requote.py`), so the two stay in step.

## What breaks when split, on blocking pairs (`scripts/split_check.py`)

Ready on main. This is lane 4's spec, approved by the orchestrator. One table per arm with a stage 2 file. Each row is a piece size (40, 120, 300, 600 and 1,199) with two counts: the arm's blocking pairs whose two patents fall in one piece, out of all its blocking pairs, and the applications that keep at least one blocking pair. The examiner-pair table stays below as context. I run it as each stage 2 file reaches `results/2026-12-19/`:

```sh
python scripts/split_check.py \
  --arm "S: Savant's 40" results/2026-12-19/S-eval.requote.json \
  --arm "B: retriever's 40" results/2026-12-19/B-eval.requote.json
```

Add the pick-only or pairs-only run and Codex D as more `--arm` lines when theirs exist. It writes `results/2026-12-19/split_check.md`. The file lists the stage 2 files it read, and a test rebuilds the committed file from that list. A pair blocks exactly as in `scripts/block_table.py`: a failed stage 2 call cannot block.

**For lane 4:** `split_check.md` now opens with "Pairs that block the claim" (no stage 2 files yet, so it says "none yet"). The examiner-pair table follows under "Context: the examiner's own pairs", with the same five rows as before. README lines 39 to 49 quote that context table. Point demo item 2 at the blocking-pair tables once they have rows.

## For lane 4: README and post against the new score

README at 6a43eb8, post at 6a43eb8. Under "The score" on the board, every examiner-match number used as a score has to go, except one method sentence saying why it was replaced. Numbers available now for the new score, all from `results/2026-12-19/coverage.md`: B, 20 of 64 pairs block (31%); O (the examiner's own pairs), 5 of 25 (20%). Per-application counts and the other arms need the JSON files.

**`blocking_interim.md` at 193c224 (05:40 UTC, interim): consistent.** Pairs-only, first 3 pairs on 6 applications: 3+3+0+3+3+3 = 15 checked. First 10: 7+3+0+6+10+10 = 36 checked and 4+1+0+2+3+5 = 15 blocking, on 5 applications. Against the retriever's 40, 3+3+9 = 15. The split rows come from `scripts/split_check.py`. **For lane 4, before quoting the split rows:** "Applications keeping a blocking pair" goes from 3 of 5 at 120 per piece to 2 of 5 at 300. That is not an error. Pieces of 300 are not made of whole pieces of 120 (the boundaries fall at 300 and 600, not on multiples of 120), so a pair that shares a 120-piece can straddle a 300 boundary. If a sentence says "fewer survive as pieces shrink", base it on the 40 row against the 1,199 row, not on every step.

**`results/2026-12-19/blocking_interim.md` (96e06c7, interim): consistent.** P and S cover the same 5 applications, and their B columns agree (4 of 13, 89 of 106 elements) as do their O columns (1 of 5, 32 of 40). The all-25 line for B (20 of 64) matches `coverage.md`. The first-3 row for PP (3 of 6, on 2 applications) fits its first-10 line (5 of 10). The new figures (B: 12 applications with a blocking pair; the per-route counts) need the JSON files to check. README line 22 is fixed in 8aef813.

**Round 3, README at 3b2dcef and post at 048d59f, on the new score: one wording fix, two checks waiting for the JSON files.**

Every number matches its source. Checked: B 20 of 64 (31%) and O 5 of 25 (20%); 345 of 443 (0.78) and 127 of 168 (0.76); the 16 Dec table (26/53, 50/57, 5 and 1, 1 and 0, tokens and cost); "about half failed, against about one in eight" (51%; 7 of 57 is 12%); the size steps; 3,840,040 tokens; 8,528 characters; the corpus and answer-key facts; and the cold-cache costs. The post is 271 characters as X counts them and the description 412, both as stated. No examiner-match number is used as a score. The context paragraphs at lines 42 to 56 say they are context.

1. Line 22 merges two changes into one. After 16 Dec the headline moved to `single_hit@3` (an examiner reference in a top-three pair). The blocking score came on 19 Dec.
   - Old: `The headline metric changed after the first results on 16 Dec, when the exact-pair score came back zero for both arms. It was replaced by pairs that block the claim, because many different pairs can block the same claim, and the examiner's own pair passes this check for only 5 of 25 applications.`
   - New: `The exact-pair score came back zero for both arms on 16 Dec, and on 19 Dec it was replaced by pairs that block the claim: many different pairs can block the same claim, and the examiner's own pair passes this check for only 5 of 25 applications.`
   - "Many different pairs can block the same claim" is supported. B proposed the examiner's exact pair for 0 of 25 (`coverage.md`), so all 20 of B's blocking pairs differ from the examiner's.
2. Waiting for `B-eval.json` (19 Dec): line 44, "it picks the same 40". `scripts/compare_runs.py` compares the 16 Dec and 19 Dec `retrieved` lists for every application.
3. Waiting for `P-eval.json`: the post's "3.84M-token request". `size_steps.md` measured the one-shot task's request, not the pick request. README line 9 words it correctly ("A request holding all 1,199 patents ... was billed 3,840,040"). The post should take P's own `usage.input_tokens` when it lands.

**Post at 1055d9d: no examiner-match numbers left.** 3,840,040 billed tokens is in `size_steps.md`. The X post is 265 characters as X counts them, and the description 385, both as stated. Three points:

1. Description, last sentence. It is not the score: a pair with an element marked "not disclosed" has every given quote checking out, yet does not block.
   - Old: `A pair counts only when every quote checks out against the patent text.`
   - New: `A pair counts only when every claim element has a quote that checks out against the patent text.`
2. Source of "3.84M". It is the size-step call (`size_steps.md`), which used the one-shot task. The post now describes the pick request, whose task text is different, so the count differs by a few thousand tokens. When `P-eval.json` is in `results/2026-12-19/`, take P's `usage.input_tokens` instead and keep whichever rounds the same.
3. "picks 40" and "keeps the 40". P returns up to 40, and `obf.pick.score_pick` drops picks outside the corpus or filed late, so some lists may be shorter. I check `len(ranked)` when `P-eval.json` lands. Until then, "up to 40" is safe.

**Must change (examiner match used as a result):**

- Line 23, demo item 1: "Savant put US8494169, one of the examiner's two references, in its rank 1 pair...". Replace with whether the worked case's pairs block, from the block table.
- Line 25: the size-step flip, stated as examiner references named at 309, 618, 927 and 1,199.
- Lines 35 to 37, demo item 2: examiner references in the retriever's 40 (6 of 25, both 0). Also the board's "Clock and design" headline; see the note below.
- Lines 39 to 49, the split table: it counts examiner pairs that share a piece. For the new score, the same table can count **blocking pairs** whose two patents share a piece. I can add that to `scripts/split_check.py` once the stage 2 files are in. Tell me through the orchestrator.
- Line 81: "The numbers we lead with now are `single_hit@3`...". Line 85: `demo/chart.png` (lane 4 redrew it in a9747df; check its caption). Lines 89 to 109: the 16 Dec results table and its bullets.
- Lines 118 to 129: the size-step table's "Examiner reference in the top three" column and the bullet at line 129.
- Line 144, Metrics: `pair_hit@k` and `single_hit@3`. Replace with the blocking definition.
- Lines 151, 152, 156 and 157, Limits: examiner-match statements. Line 156 ("Examiner pairs are a noisy answer key...") can become the one method sentence on why the score changed.
- Post line 10: "It named an examiner's reference for 7 of 25 claims." Post line 23 (entry description): "On 25 test applications it named one of the examiner's two references for 7. A top-40 retriever kept one within reach for only 6." Post line 3, the sources note: the 7 of 25 and 6 of 25 sources.

**Can stay (describe the task or the data, not a result):** line 3 (the 103 rejection the tool imitates), line 17 (the worked case's examiner pair as context), lines 134 and 136 (how the answer key was built), line 138 (corpus composition: 320 examiner-cited patents is a fact about the sample, and line 154 rightly lists it as a limit), line 140 (the cut ignores examiner citations), and line 183 (the viewer).

**Board conflict, for the orchestrator:** "Clock and design" still says "Headline: examiner refs in Savant's 40 (P) against the embedding retriever's 40 (B)", but "The score" (16:05) says no examiner-match numbers in headlines. My `compare_runs.py` arms table leads with that comparison too. Under the new score it is supporting detail at most.

## Arms A, B, P and S side by side (examiner match; supporting detail only under the new score)

Ready on main. These need lane 1's files in `results/2026-12-19/`: `A-interim.json`, `B-eval.json`, `P-eval.json` and `S-eval.json`.

**The 12 applications the one-shot arm finished:**

```sh
python scripts/compare_runs.py --common --pipeline S P \
  --arm "A: one-shot, whole corpus" results/2026-12-19/A-interim.json \
  --arm "B: retriever's 40, then the picker" results/2026-12-19/B-eval.json \
  --arm "P: Savant's ranked list" results/2026-12-19/P-eval.json \
  --arm "S: Savant's 40, then the picker" results/2026-12-19/S-eval.json \
  --out results/arms-12.md
```

**All 25, once P finishes:** the same command without the A line, with `--out results/arms-25.md`.

What the file holds:

- **n** in bold. `--common` lists every application it dropped and the arms that lack it. A failed pick call writes no record, so a P failure shows up here instead of disappearing.
- Headline rows: "Both" and "At least one examiner reference in the 40 sent". These come from `truth` and the 40 each arm put before its picker: B's and S's `retrieved`, and the top 40 of P's `ranked`. They are scored as obf.eval scores B's `retrievable` and `single_retrievable`, and on the 16 Dec B file they agree for all 25 applications (test). A shows "whole corpus".
- Picker metrics for every arm: `single_hit@3`, `pair_hit@3`, `verified_rate`, failed calls, dropped combinations, P's dropped picks, tokens, cost and median seconds. A cell shows "-" where an arm's records lack the field, for example P's `verified_rate`, instead of a false zero. P's `single_hit@3` and `pair_hit@3` score the unquoted pairs its request named, and the file says so.
- `--pipeline S P` adds three rows for the S column, labelled `P + S`: billed input tokens, cost and median seconds per application with P's 3.84M search call added to S's short call, matched by app_id. S's own cost row stays short-call only.
- A per-application grid (`k/2 in 40`, then `ref`, `pair`, `miss` or `failed`), and an exact McNemar test for each pair of arms on `single_hit@3`, and on "at least one in the 40" where both arms have a 40. Each test says "cannot be told apart at n = 12" where it applies.

## For lane 4: shallow against deep in one command

**Final**, once `results/2026-12-19/A-eval.json` and `B-eval.json` exist:

```sh
python scripts/compare_runs.py --names "16 Dec, shallow" "19 Dec, deep"
```

**Against the 16:00 interim** (`results/2026-12-19/A-interim.json`, about 14 applications):

```sh
python scripts/compare_runs.py --new-a results/2026-12-19/A-interim.json --common \
  --names "16 Dec, shallow" "19 Dec, deep (interim)" --out results/compare-interim.md
```

`--common` counts both runs and both arms over only the applications present in all four files, and the file says how many. Without it, the file warns in bold when the files cover different numbers of applications. If `results/2026-12-19/B-eval.json` isn't there yet, add `--new-b results/2026-12-16/B-eval.json` and say so.

It writes `results/compare.md` (or `--out`), computed from the eval files with the standard library only:

- One table per arm, old against new: corpus SHA-256, applications, failed calls, `single_hit@3`, `pair_hit@3`, examiner reference in the 40 sent (B only, at least one and both), `verified_rate`, out_of_context and date_violations dropped, billed input tokens (cached), output tokens, cost, and median seconds per call.
- Per application: `single_hit@3` and `pair_hit@3` gained and lost by app_id, with an exact McNemar p. For B, how many applications got the same 40 patents in both runs, which checks README line 33.
- A against B on `single_hit@3` within each run: both, A only, B only, neither, by app_id, and an exact McNemar p. It says in plain words when n=25 cannot tell the arms apart.

While a file is missing it prints `Not there yet: ...` and exits with code 1, writing nothing. Tested on 16 Dec against itself: every shared row equals `results/2026-12-16/summary.md`.

## For lane 4: number audit

**Round 1, README at 0c0788e and post at 89ece95: closed.** Findings 1 to 4 and the "reads every patent" wording are applied (b85d38d, and b80e5cc for the second pass). I rechecked after b85d38d:

- `docs/post.md`: the X post is 270 characters as X counts them (link = 23) and the description is 444, both as stated. 1,199 patents, 2.17M tokens (2,170,829 to 2,174,361 billed), 7 of 25 (`single_hit@3`, A) and 6 of 25 (B, at least one reference in the 40) all match `results/2026-12-16/`. "A top-40 retriever kept one within reach for only 6" is a fact about reach, not a claim that A beats B, so it is supported.
- README demo item 3 and `demo/report.html`: 1,199 patents, 2,174,361 tokens, SHA-256 `41365c3e…` (the 16 Dec `corpus_sha256`), 371 s, $0.033, 13 of 13 quotes for pair 1, no quotes for pairs 2 and 3. All match `results/2026-12-16/A-eval.json`.
- Still open: line 33, `it picks the same 40`. `scripts/compare_runs.py` checks it once the deep `B-eval.json` lands.

**Round 1b, README at c4321ce: no findings.** The flip sentences (US7565702 at 309 patents, neither at 618, US8494169 at 927) match `results/2026-12-19/size_steps.md`. `scripts/colab_driver.py`, `make deep CUT=8528` and `make requote` exist as described.

**Round 2a, README at 6f85b63 (size steps): no findings.** Every cell of the size-step table and every bullet under it matches `results/2026-12-19/size_steps.md`. Checks:

- Billed / estimated, recomputed from the two token columns, gives 0.9958, 0.9994, 0.9992 and 0.9996, as stated. "Within 0.5%": the widest gap is 0.42%, at 309 patents.
- "1 of 2, 0 of 2, 0 of 1, 0 of 1" match the kept and verified columns.
- "272 to 511 seconds, did not grow steadily": the steps took 272, 287, 511 and 463 s.
- The 42 s per full request in `size_steps.md` is 3.85M tokens against the 5.5M tokens-per-minute limit, as stated.

**Interim at fab577d (`results/2026-12-19/interim.md`, drafting only): consistent.** Its per-application rows sum to its totals: 15 kept, 10 fully verified, 184,770 output tokens. The token counts give $0.784 at list prices, as stated. Its 16 Dec rows match `results/2026-12-16/`: on the same nine applications A hit 2 (13091343, 13330607) and B hit 3 (13027304, 13091343, 13640180), and A's stage 1 verified 7 of 17. Line 118's "randomly chosen" became "added as fill" in 6a43eb8, so round 1 has nothing open.

**`results/2026-12-19/coverage.md` (1f566e2): consistent, and one point for the README.** Every derived figure follows from its own rows. B: 443 elements less 98 not disclosed leaves 345, which matches its 345 quotes given. 345/64 = 5.39 and 443/64 = 6.92 per pair, 345/443 = 0.78, and 20/64 = 0.3125. O: 168 less 41 leaves 127, and 127/25 = 5.08, 168/25 = 6.72, 127/168 = 0.76 and 5/25 = 0.20. Stage 1 B's verified_rate of 0.8594 is 55/64, and single_hit@3 of 0.24 is the "6 of 25" it states.

**For lane 4, before any sentence about stage 2:** B's verified_rate goes from 55/64 (86%) at stage 1 to 20/64 (31%) at stage 2, by `coverage.md`'s own counts. That is not stage 2 quoting worse. The two measure different things:

- Stage 1 "verified" means every quote the model chose was found. The model chose which elements to map, and it maps every one, disclosed or not.
- Stage 2 "verified" means every element of the claim was disclosed and quoted exactly. An element the model honestly marks "not disclosed" fails the pair. This is the stage 1 rule applied strictly. `requote.md` says so in its header.
- Stage 2's own quotes are accurate: 319 of 345 given (92%) verify for B, and 111 of 127 (87%) for O.
- The ceiling: the examiner's own pair passes the strict test for 5 of 25 applications (0.20). So 20/64 for B is not low on this checker.

Suggested README wording: "Stage 2 re-reads only the two patents of each pair in full. It found an exact quote for 92% of the elements it said were disclosed (319 of 345). By its stricter rule, every claim element disclosed and quoted, 20 of B's 64 pairs pass. The examiner's own pairs pass for 5 of 25 (`results/2026-12-19/coverage.md`)."

**Round 2b:** when the eval numbers go in. I run `scripts/compare_runs.py` on them first and check the README's "same 40" claim (line 33). For the size-step table: in `results/2026-12-19/size_steps.md` the 1,199 row estimates 3,841,435 tokens, while `data/corpus_deep.json` says 3,837,012. Both are right: the first is the whole request (corpus plus application and task), the second the corpus alone. Say which one a sentence quotes.

Sources used in round 1, for reuse:

- `results/2026-12-16/A-eval.json`: billed input tokens 2,170,829 to 2,174,361; 13330607 billed 2,174,361 with 2,169,984 cached, 371 s (370.775), $0.033; rank 1 pair 7069447 + 8494169 with 13 of 13 quotes verified; 7565702 not in any of its three pairs. Cold-cache calls 13027304 at $0.226 and 13848464 at $0.224, the rest $0.027 to $0.041.
- `results/2026-12-16/B-eval.json`: 13330607 billed 77,263 tokens, 40 retrieved, neither examiner reference among them or in its pairs. At least one reference in the 40 for 6 of 25, both for 0. B proposed one for 4 of those 6, and none outside them.
- Both files: A hits 7 and B hits 4. Both arms hit 13091343 and 14200812; A alone hit 5 and B alone 2. A's found reference was not in B's 40 for 13330607, 13677451, 13791462 and 14307594. out_of_context is 5 and 1.
- `results/2026-12-16/summary.md`: every row of the results table, including $1.16 ($0.046/app) and $0.40 ($0.016/app).
- `results/2026-12-19/split_check.md`: the split table. `data/corpus_deep.json`: cut 8,528 characters, 3,837,012 tokens.
- `data/truth.json`: 97 applications (tune 5, eval 25, holdout 67), mailed 2012-11-26 to 2016-12-28, 173 distinct references, all in the corpus. 13848464 was filed 2013-03-21 and 8756419 on 2013-07-12.
- `data/corpus.jsonl.gz`: 1,199 patents granted 1980 to 2016, all with an H04L9/08 class. 320 are examiner-cited and 879 are not. 404 have claims cut at 10,000 characters. Descriptions are at most 1,000 characters. `data/apps.jsonl.gz`: 97 applications, all A1.
