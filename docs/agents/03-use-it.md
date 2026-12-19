# Lane 3: the use-it path

## Why

A judge asked to see someone actually using the entry. Today the only way in is the eval. This lane adds the path a patent attorney or inventor would take: give it a claim, get back a report.

## Build

`obf/search.py`, run three ways:

```
python -m obf.search --claims my_claims.txt --filed 2013-06-11 [--title 'Key escrow device'] [--out report.html]
python -m obf.search --app-id 13330607 [--out report.html]
python -m obf.search --from-run runs/eval/A-eval.json --app-id 13330607 [--out report.html]
```

- `--claims`: a text file with one claim per paragraph, numbered or not. Build an `obf.Application` from it, send one whole-corpus request with `obf.savant.audit`, check the answer with `obf.verify.verify`, write the report.
- `--app-id`: the same for one of the 97 shipped applications.
- `--from-run`: no API call. Render the report from a saved eval file. Lane 4 uses this for the demo, and it is what the offline tests exercise.

`obf/report.py`: `render(record: dict, meta: dict) -> str`, where `record` is one entry of `apps` in the eval file format (see `README.md` in this folder) and `meta` carries corpus size, patent count, SHA-256, model, tokens in, seconds and cost.

## The report

One self-contained HTML file. No framework, no external assets, no script needed to read it. Readable when printed.

1. Header: what was searched (patent count, tokens in the one request, corpus SHA-256, model), time taken, cost.
2. The claim, split into its elements.
3. Up to three proposed pairs, strongest first. For each: both patents with number, title and filing date; one row per claim element showing which patent discloses it, the quote, and a clear mark for checked or not checked against the patent text; the stated reason to combine.
4. A plain line on what the tool is: a search aid that proposes candidates for a person to read. It is not legal advice and it misses references.
5. When the record has `truth`, an optional section showing the examiner's actual pair and whether each reference was proposed. Hidden for `--claims` input.

If lane 2's `element_map_v2` is present in the record, show those quotes and say they come from the second pass. Do not import `obf.requote`.

## Rules

- Escape every string that goes into HTML. Patent text is untrusted input.
- No new dependencies. `html` and string templates from the standard library are enough.
- Do not edit `obf/eval.py`, `obf/savant.py` or `obf/verify.py`. Report needed changes instead.

## Tests

`tests/test_search.py`, offline. Cover: claims file parsing (numbered, unnumbered, a cancelled first claim); `--from-run` renders without network; the report contains every element and marks checked and unchecked quotes correctly; HTML special characters in patent text are escaped; `--claims` with the mock transport sends exactly one request.
