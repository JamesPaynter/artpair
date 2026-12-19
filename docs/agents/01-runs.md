# Lane 1: corpus and runs

Owner of the browser, Colab and BigQuery. No other lane touches them.

## Goal

One Savant request holds all 1,199 patents at about 3.85M tokens. Both arms are scored on the 25 eval applications against the examiner's pair.

## Done so far

- Full descriptions for the 1,199 patents are in BigQuery table `pyrphoros-tools.artpair.corpus_desc_full` (one scan, 1.05 TB). Shortest description is 9,105 characters.
- `obf/deepen.py` rebuilds the corpus with one uniform description cut, fitted to a token target.
- Token estimate calibrated to 5.24 bytes per token, measured on the 25 requests of 16 Dec. Request guard raised to 3.95M.
- `python -m obf.eval` takes `--shard i/n` for parallel processes and `--corpus-limit N` for size steps.

## Steps

1. Colab: clone, install, read `SUBQ_API_KEY` from Colab secrets, link `runs/` to a Drive folder so nothing is lost.
2. Export the BigQuery table to `data/desc_full.jsonl.gz`. Save the SQL as `data/desc_full.sql`.
3. `make deep` then `make dry-run SPLIT=eval`. No API calls yet.
4. Size steps on one application, whole-corpus arm: `--corpus-limit 309` (about 1M tokens), `618` (2M), `927` (3M), then no limit (3.85M). After each step compare billed input tokens with the estimate. If deep text tokenises differently from 5.24 bytes per token, refit the cut before the full-size call.
5. Batch: whole-corpus arm as `--shard 0/2` and `--shard 1/2` in parallel, retrieval arm as a third process. Then one unsharded run per arm, which replays the archived responses and writes the final files.
6. Copy `summary.md`, `A-eval.json`, `B-eval.json`, the size-step files and `corpus_deep.json` into `results/2026-12-19/`.

## Output for other lanes

- `results/2026-12-19/size_steps.md`: patents, estimated tokens, billed tokens, seconds, hit or miss, per step.
- `results/2026-12-19/summary.md` and the two eval JSON files.
- The deep corpus SHA-256 and cut, in `data/corpus_deep.json`.

## Not allowed

- No second scan of the public patents table. Every further cut reads our own table.
- No tuning on the eval split after results are seen. The 67 holdout applications stay closed.
