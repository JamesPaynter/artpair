#!/bin/sh
# Regenerate blocks.md, blocks-all-pairs.md, blocks-common.md and split_check.md in
# results/2026-12-19/ from the stage 2 files there. No API calls. Run from the repository root:
#   sh scripts/make_tables.sh            (or PYTHON=.venv/bin/python sh scripts/make_tables.sh)
set -e
PY=${PYTHON:-python}
R=results/2026-12-19
NOTE="Lane 1's \`$R/blocking.md\` leaves failed stage 2 calls out and leaves the one-shot arm's\
 application with no pair out, so its pairs checked are lower by the number of failed calls and its\
 one-shot row covers 11 applications; the blocking pairs, and the applications with one, are the same."
set -- \
  --arm "A: one-shot (12)" $R/A-interim.requote.json \
  --arm "B: retriever's 40" $R/B-eval.requote.json \
  --arm "O: examiner's pair" $R/O-eval.requote.json \
  --arm "P: Savant's ranked list" $R/P-pairs.requote.json \
  --arm "S: Savant's 40" $R/S-pairs.requote.json \
  --arm "PP: Savant pairs only" $R/PP-pairs.requote.json \
  --arm "D: Codex agent" $R/D-eval.requote.json
$PY scripts/block_table.py "$@" --note "$NOTE" --truth data/truth.json --top 3 --reach $R/B-eval.json --pool A P S PP --out $R/blocks.md >/dev/null
$PY scripts/block_table.py "$@" --note "$NOTE" --truth data/truth.json --reach $R/B-eval.json --pool A P S PP --out $R/blocks-all-pairs.md >/dev/null
$PY scripts/block_table.py "$@" --note "$NOTE" --truth data/truth.json --top 3 --reach $R/B-eval.json --each PP+D PP D S P A --against B O --out $R/blocks-common.md >/dev/null
$PY scripts/split_check.py "$@" >/dev/null
echo "wrote $R/blocks.md, blocks-all-pairs.md, blocks-common.md, split_check.md"
