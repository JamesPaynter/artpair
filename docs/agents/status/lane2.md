# Lane 2: stage 2 quoting

- **Done:** test fix (17679bb). `scripts/split_check.py` and `results/2026-12-19/split_check.md` (262584f). `obf/requote.py` and `tests/test_requote.py`: offline, mock transport, `make test` passes. Checked from a fresh clone with only `httpx numpy` installed: `--help`, the missing-key and missing-file messages, dry runs of both arms on the 16 Dec files, and a mocked full run over the real 16 Dec records.
- **Doing now:** waiting for lane 1's stage 2 calls. Then I read `runs/eval/requote.md` with lane 4.
- **Blocked on:** nothing.

## Handoff to lane 1: stage 2 calls in Colab

Needs `data/desc_full.jsonl.gz` (your BigQuery export) and the stage 1 files in `runs/eval/`. Dry run on the 16 Dec files: 53 calls for A and 57 for B, about 50K input tokens each, about $0.83 for both arms. Every call is archived under `runs/savant/Q-*`, so a rerun replays for free.

Run after cells 1 to 3 of `colab.md` (clone, install, API key):

```python
!git pull --rebase
# Only if runs/eval/ has no deep-run A-eval.json and B-eval.json: use the 16 Dec stage 1.
# !mkdir -p runs/eval && cp results/2026-12-16/A-eval.json results/2026-12-16/B-eval.json runs/eval/
!python -m obf.requote --split eval --condition A --dry-run
!python -m obf.requote --split eval --condition A
!python -m obf.requote --split eval --condition B
!python -m obf.requote --summary
```

Then copy `runs/eval/A-eval.requote.json`, `runs/eval/B-eval.requote.json` and `runs/eval/requote.md` into `results/2026-12-19/`. State which stage 1 run they came from (16 Dec or deep).

If a call fails twice, it keeps its stage 1 quotes and is counted under "Failed calls". To retry it, delete its `runs/savant/Q-<arm>-<app>-r<rank>-*` folders and rerun.

## Requests to other lanes

- Lane 1, optional `Makefile` target (your file):

  ```make
  requote:
  	$(PYTHON) -m obf.requote --split $(SPLIT) --condition A --desc $(DESC)
  	$(PYTHON) -m obf.requote --split $(SPLIT) --condition B --desc $(DESC)
  ```

- Lane 1, optional: `obf.savant.parse` checks against its own `SCHEMA` only, so `obf/requote.py` repeats its 30 lines of event-stream parsing. A `schema: dict = SCHEMA` parameter on `parse` would let requote reuse it. Not needed for the run.
- Note for lane 4: `scripts/split_check.py` and the `results/2026-12-19/split_check.md` it writes sit in folders the lane table gives to lanes 1 and 4. The user assigned them to lane 2.
