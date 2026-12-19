# Lane 3 status

- **Done:** `obf/report.py` and `python -m obf.search --from-run results/2026-12-16/A-eval.json --app-id 13330607 [--out demo/report.html]`. No API call. Works on A and B files (B says the request held only the retrieved 40, and whether each examiner reference was in them). Shows lane 2's `element_map_v2` when present. Tests in `tests/test_search.py`, offline.
- **Doing now:** live paths `--claims FILE --filed YYYY-MM-DD [--title]` and `--app-id ID`, tested with the mock transport only.
- **Blocked on:** nothing.
