# Lane 6: the Codex arms

Run by the orchestrator on the Mac. Owns `scripts/codex_arm.py`, `scripts/score_arm.py`, `scripts/arms_table.py`, `tests/test_score_arm.py` and `results/2026-12-19/arms.md`. Read `docs/agents/README.md` first.

## Why

The judge's first question is whether a short-context model with retrieval could do the same job. Arms A and B answer it only for Savant against Savant. The experiment notes from 15 and 16 Dec already set out the missing arms, and they were never run:

- **C: a regular model on the same retrieved slice.** The same 40 patents arm B sends, the same prompt and schema, a different model. It shows whether Savant is the right model at short context.
- **D: a general agent with file tools.** The whole corpus as files, the agent free to search however it likes. This is the practical alternative a person would actually try, and it is what James means by Codex with RAG.

James's proposals of 16 Dec, which these come from: the control should be a regular agent, or simply a coding agent pointed at the files and told to find a reason to reject the claim, and the comparison has to include a regular model, not only Savant.

Run D first. It is the comparison that matters most. Run C after it if the subscription's rate limit allows.

## Inputs

- `My Drive/artpair_runs_v2/corpus_deep.txt.gz`: 4,048,414 bytes. Unpacked it is 20,105,942 bytes with SHA-256 `947997927b8c8963b04b3891398255f7a9ff4c2aeb468272140236897be3b7dd`. This is byte for byte the corpus text every arm A request sends. Check the hash after unpacking.
- `My Drive/artpair_runs_v2/eval/B-eval.json`: the deep-run retrieval arm. Each application's `retrieved` list is the 40 patents for arm C.
- `data/apps.jsonl.gz` and `data/truth.json` from the repo. The applications go to Codex. The truth file goes only to the scorer.
- Ignore `A-eval.shard*of5.json` in that Drive folder. They are leftovers from the first attempt, with refused calls scored as misses.

## What Codex may and may not see

Build one clean folder per application, outside the repo and outside any git checkout:

```
<work>/<app_id>/
  task.md            the application and the task, see below
  corpus/US<pn>.txt   arm D only: 1,199 files, one block each, cut with obf.pack.blocks
  slice.txt           arm C only: the 40 blocks, in the order obf.pack.pack_subset gives
  answer.json         written by Codex
```

- Nothing else. No repo, no `truth.json`, no `results/`, no README, no office action, no other application's folder, no earlier run's answers.
- Read-only sandbox. Network off, so it cannot look the application up.
- A fresh `codex exec` session per application. No resume, no shared memory, no `AGENTS.md` in or above the folder.

## The task text

Use `obf.savant.TASK` and the application block exactly as `obf.savant.prompt` builds them (publication, filing date, title, abstract, claims). Change only the sentence that says where the patents are:

- Arm C: put `slice.txt` in front of the application, so the prompt is the arm B prompt. Add one line: answer from this text only and do not run commands.
- Arm D: replace `The corpus above holds granted US patents, each block starting with a ... header` with `The folder corpus/ holds 1,199 granted US patents, one file per patent, named US<number>.txt, each starting with a === US<number> ... header`, and `copied exactly from that reference's block in the corpus` with `copied exactly from that reference's file`. Add one line: search the files any way you like.

Everything else stays word for word: two references, up to three pairs, the element map, quotes of at most 25 words, the filing-date rule, patents written as in their header. Output is `answer.json` in the schema `obf.savant.SCHEMA`. Use the CLI's output-schema option if `codex exec --help` lists one; otherwise validate with `obf.savant._validate` and count a run that fails validation as a failed run.

Write the task text once. Try it on two of the five `tune` applications to check the format only. Then freeze it and run the 25 `eval` applications. Do not edit the wording after seeing any eval score.

## Settings to fix and state

- CLI version (`codex --version`), model name, reasoning effort. Use the highest effort the plan offers and say which it was. Savant runs at effort `high`.
- One run per application. 5 at a time. A wall-clock limit of 20 minutes per run. A run that hits the limit or the rate limit is retried once and the retry is counted.
- Keep the full event log of every run under `runs/codex/<arm>-<app_id>/`: commands run, wall seconds, token counts if the CLI reports them.

## Scoring

The scorer runs in the repo, never inside Codex's folder.

- `obf.verify.verify(answer['combinations'], sent, filed, app.filing_date)`, where `sent` is `obf.verify.sources` of the whole packed corpus for arm D and of `slice.txt` for arm C. Same quote check, same date rule, same rule that drops a pair citing a patent that was not available.
- `obf.eval.score` and `obf.eval.metrics`, unchanged.
- Write `runs/eval/C-eval.json` and `runs/eval/D-eval.json` in the eval file format from `docs/agents/README.md`, with `condition`, the model name and the effort filled in, and `seconds` per application. Copy them to `results/2026-12-19/`.
- `scripts/arms_table.py` writes `results/2026-12-19/arms.md`: one column per arm (A, B, C, D), the same rows as `summary.md`, plus wall seconds per application and, for D, the median number of files opened. Do not edit `obf/eval.py`.

## Rules

- Whatever comes out is reported. If an agent with file search finds the examiner's references more often than the whole-corpus arm, `arms.md` and the README say so in plain words.
- Dollar cost is not comparable. Codex runs on a subscription. Report wall time and tokens, and say that.
- Any model here may recall a granted patent and the art cited against it from training. The out-of-request rule drops citations to patents that were not supplied, for every arm, and the network is off for Codex. Say this once in the limits.
- Stage 2 quoting is not run on C or D. Report their stage 1 `verified_rate` next to A's and B's stage 1 figure, not next to a stage 2 figure.
- Not run, and listed as such: a retrieval arm at arm A's cost, and a regular model at its own maximum context.

## Status

Keep `docs/agents/status/lane6.md` with done, doing, blocked. First entry when the two `tune` runs have produced valid `answer.json` files.
