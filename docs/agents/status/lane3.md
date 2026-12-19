# Lane 3 status

- **Done:** `obf/report.py` and `obf/search.py`, all three ways in, 16 offline tests in `tests/test_search.py`.
  - `python -m obf.search --from-run results/2026-12-16/A-eval.json --app-id 13330607 [--out demo/report.html]`: no API call. Works on A and B files and on lane 2's requote file (shows `element_map_v2` as second-pass quotes).
  - `python -m obf.search --app-id 13330607` and `python -m obf.search --claims FILE --filed YYYY-MM-DD [--title T]`: one whole-corpus request through `obf.savant.audit`, checked with `obf.verify.verify`. Mock-tested only. Ready for lane 1's live run: needs `data/corpus.jsonl` (deep) and `SUBQ_API_KEY` in the environment. Writes `runs/search/<id>.html` and `runs/search/<id>.json`; the JSON re-renders with `--from-run`. Same prompt cache key as `obf.eval` condition A, so `--app-id` for an application already run in the eval replays the archive at no cost.
  - Claims file: one claim per paragraph, numbered or not. With numbers, each line starting `N.` begins a claim and a heading like "What is claimed is:" is dropped. A cancelled claim 1 is skipped, as in the eval.
- **Doing now:** nothing in my lane. For lane 1, the Makefile has no `search` target yet (the layout lists one). Suggested lines: `.PHONY` gains `search`, and `search:` runs `$(PYTHON) -m obf.search --app-id $(APP) --effort $(EFFORT)` with `APP ?= 13330607`.
- **Blocked on:** nothing.
