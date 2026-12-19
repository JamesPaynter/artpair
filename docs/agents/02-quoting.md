# Lane 2: stage 2 quoting

## Why

On 16 Dec only 49% of the whole-corpus arm's combinations had every quote verified, against 88% for the retrieval arm. Long context finds the references but quotes loosely. Stage 2 fixes the quoting without touching the finding: a short second request reads only the two nominated patents, in full, and returns exact quotes.

## First task (5 minutes)

`tests/test_smoke.py` is three lines behind `obf/pack.py`, so `make test` fails on `main`. Apply exactly:

- add `import math` after `import json`
- `(len(text.encode()) + 3) // 4` becomes `math.ceil(len(text.encode()) / 5.24)`
- `DESCRIPTION (first 1,000 characters):` becomes `DESCRIPTION (opening text):`

Push that alone, then continue.

## Build

`obf/requote.py`, run as `python -m obf.requote --split eval --condition A|B [--top 3] [--dry-run]`.

For each application in `runs/eval/<arm>-<split>.json`, and each of its first `--top` combinations that is in context and not a date violation:

1. Build one request holding the two patents in full: header line, title, abstract, every claim, and the description from `data/desc_full.jsonl.gz`, cut at 120,000 characters per patent. Then the claim and its elements from `claim1_elements`.
2. Ask Savant, with a strict JSON schema, for one entry per element: `ref` (one of the two patent numbers, or `none`), `quote` (at most 25 words copied exactly, empty when `ref` is `none`).
3. Check each quote as an exact substring of the text that was sent, after whitespace normalisation. Reuse `obf.pack.flat` and the logic in `obf.verify`.

Use `obf.post` for the call so responses are archived and replayed, with label `savant/Q-<arm>-<app_id>-r<rank>`. Follow `obf.savant.build`, `parse` and `audit` for request shape, parsing and usage.

## Output

`runs/eval/<arm>-<split>.requote.json`: the input file's `apps`, each combination extended with `element_map_v2`, `verified_v2`, `not_disclosed` (count of `none`), plus `usage_v2` and `seconds_v2`. Top-level `metrics_v2`: combinations checked, `verified_rate_v2`, mean elements disclosed, tokens, cost.

Also write `runs/eval/requote.md`: one table, arms side by side, `verified_rate` before and after.

## Rules

- Stage 2 never changes which pair was nominated, its rank, or any hit metric. It only replaces quotes.
- Both arms go through the identical step, so the comparison stays fair.
- A combination whose stage 2 call fails keeps its stage 1 result and is counted as failed, not dropped.
- Do not edit `obf/eval.py` or `obf/verify.py`. Report needed changes instead.

## Tests

`tests/test_requote.py`, offline, mock transport. Cover: request holds both patents in full and nothing else from the corpus; a correct quote verifies; an invented quote does not; `none` is counted; a failed call keeps stage 1; a rerun replays the archive with no network call.
