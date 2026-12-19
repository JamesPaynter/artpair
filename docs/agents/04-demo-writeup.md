# Lane 4: demo, README, post

No code in `obf/`. This lane turns the measurements and the report into the entry the judges read.

## Inputs

- `results/2026-12-16/`: the first run. If the folder is empty, the three files `A-eval.json`, `B-eval.json` and `summary.md` are in the Drive folder `artpair_bq`. Copy them in and commit.
- `results/2026-12-19/`: the deep run, arriving from lane 1 during the afternoon. Draft against 16 Dec, then swap numbers when the new files land.
- `python -m obf.search --from-run ... --app-id ...` from lane 3 for the report HTML.

## The worked case

Start with application 13330607. In the 16 Dec files the whole-corpus arm proposed one of the examiner's references at rank 1 with checked quotes, and the retrieved slice of 40 contained neither reference. Confirm that from the files before writing it. If the deep run gives a stronger case, switch.

## Deliverables

1. `demo/`: the report HTML for the worked case, and three images in the judge's order:
   - the one request: 1,199 patents, token count as billed by the API
   - the same application through the retrieved slice: which of the examiner's references were in the 40, and what came back
   - the report as a user sees it
2. `scripts/chart.py` writing `demo/chart.png` from the result files: for each arm, applications where an examiner reference was in context, and applications where one was proposed in the top three. Plain, labelled, no decoration.
3. `README.md`, in this order:
   - what ArtPair does and who it is for, two or three sentences
   - how Savant is used: one request, all 1,199 patents, the billed token count. The contest page requires this.
   - the three demo items with the images
   - how to use it: the `obf.search` commands
   - results table for both runs, then the size-step table
   - how the numbers were made: data sources, the uniform cut, examiner pairs as the answer key, checks on quotes and dates
   - limits, stated plainly
   - how to reproduce: tests, Colab cells
4. `docs/post.md`:
   - X post text. It must carry the repo link, a demo image, `@subquadratic`, `#BuiltWithSavant` and `#contest`.
   - entry form answers: project name, and a short description of at most 500 characters.
   - category: Best Document Intelligence.

## Rules

- Every number is copied from a file in `results/` or `data/`, with the file named next to the table.
- No claim the data does not support. If the two arms cannot be told apart at 25 applications, the README says so.
- The headline metric changed after the first results on 16 Dec, when the exact-pair score came back zero for both arms. Keep that sentence.
- Describe the tool as a search aid. It proposes candidates for a person to read.
- Short sentences, plain words, no sales language.
