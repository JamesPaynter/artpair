# Running ArtPair on Colab

## 19 Dec run

**Lane 1's driver is running; do not start these cells while it goes.**

The 19 Dec run was driven by one background script in Colab, in this order: size steps on 13330607, the whole-corpus arm in 5 shards and the retrieval arm in 3, all in parallel, then one unsharded pass per arm that replays the archive. The cells below run the same steps with the same shard counts. The script itself is `scripts/colab_driver.py`; the last section lists where it differs from these cells.

Run these cells in order, top to bottom, in a CPU runtime. Before starting, add a Colab secret named `SUBQ_API_KEY` (key icon in the left sidebar) and give this notebook access to it.

Every Savant response is archived under `runs/savant/`, and an identical request replays from the archive at no cost. Cell 2 keeps `runs/` on Drive, so a recycled runtime loses nothing and any cell can be rerun. If a call fails twice, delete its `runs/savant/<label>-*` folders and rerun the cell to try again.

**1. Clone or pull, install, test**

```python
import os
if os.path.isdir("/content/artpair"):
    os.chdir("/content/artpair")
    !git pull --rebase
else:
    !git clone https://github.com/JamesPaynter/artpair /content/artpair
    os.chdir("/content/artpair")
!git log --oneline -1
!pip install -q httpx numpy fastembed
!make test 2>&1 | tail -3
```

**2. API key and Drive.** The key goes into the environment and is never printed. `runs/` becomes a link to a Drive folder. Change `DRIVE` if your folder has another name.

```python
from google.colab import drive, userdata
os.environ["SUBQ_API_KEY"] = userdata.get("SUBQ_API_KEY")
drive.mount("/content/drive")
DRIVE = "/content/drive/MyDrive/artpair_bq"
!mkdir -p {DRIVE}/runs
if os.path.isdir("runs") and not os.path.islink("runs"):  # keep anything made before the link
    !cp -rn runs/. {DRIVE}/runs/ && rm -rf runs
!ln -sfn {DRIVE}/runs runs
!ls -ld runs
```

**3. Deep corpus.** Needs `data/desc_full.jsonl.gz`, the BigQuery export (`data/desc_full.sql`). `CUT=8528` rebuilds the corpus committed in `data/corpus_deep.json`. The cell prints the SHA-256 and compares it with the committed one.

```python
import json
from pathlib import Path
desc = Path("data/desc_full.jsonl.gz")
if not desc.exists() and Path(f"{DRIVE}/desc_full.jsonl.gz").exists():
    !cp {DRIVE}/desc_full.jsonl.gz data/
assert desc.exists(), "No data/desc_full.jsonl.gz: export it from BigQuery first"
print(f"{desc}: {desc.stat().st_size / 2**20:.0f} MiB")
committed = json.loads(Path("data/corpus_deep.json").read_text())["sha256"]
!make deep CUT=8528
deep = json.loads(Path("data/corpus_deep.json").read_text())
print(f"SHA-256 {deep['sha256']}, cut {deep['description_cut_chars']:,}, "
      f"~{deep['token_estimate']:,} tokens")
print(f"MATCHES the committed {committed[:8]}..." if deep["sha256"] == committed
      else f"DIFFERENT from the committed {committed[:8]}...: stop and check")
```

**4. Dry run, eval split.** It builds every prompt and prints token counts, how often B's 40 hold the examiner's references, and a cost estimate. It makes no API calls. It also downloads the small embedding model and caches the corpus vectors in `runs/retrieve/`, so the three B shards in cell 6 read the cache instead of all writing it at once.

```python
!make dry-run SPLIT=eval
```

**5. Size steps.** Application 13330607 alone, whole-corpus arm, at 309, 618 and 927 patents, then the full corpus (`N=0`, no limit), as the driver ran them. Each step prints billed input tokens next to the estimate. The full step is byte for byte the request the batch sends for 13330607, so cell 6 replays it.

Stop line, the driver's rule: the full request is projected as its estimate times the worst billed/estimate ratio so far. If that plus 60,000 tokens of output room is over the 4,000,000-token window, the loop stops before the full call and prints a refit command. After a refit, rerun cell 3 and then this cell with `STEPS = (0,)`.

```python
from obf.eval import subset
from obf.ingest import load_applications, load_corpus, load_truth
from obf.pack import estimate, pack_subset
from obf.savant import prompt

STEPS = (309, 618, 927, 0)  # 0: no limit, the full corpus
WINDOW, OUTPUT_ROOM = 4_000_000, 60_000
APP = "13330607"  # the eval split's 4th application: make size-step runs only it
patents = load_corpus()  # data/corpus.jsonl, the deep corpus from cell 3
row = next(r for r in load_truth() if r.app_id == APP)
app = next(a for a in load_applications() if a.app_id == APP)
rows, worst = [], 0.0
for n in STEPS:
    est = estimate(prompt(app, pack_subset(subset(patents, set(row.refs), n or len(patents)))))
    if not n and est * worst + OUTPUT_ROOM > WINDOW:
        print(f"STOP: the full request projects to {est * worst:,.0f} tokens, no room in the "
              f"window. Refit with !make deep TARGET="
              f"{int(3_850_000 * (WINDOW - OUTPUT_ROOM) / (est * worst))} then rerun cell 3 "
              f"and this cell with STEPS = (0,)")
        break
    path = Path(f"runs/eval/A-eval.shard3of4{f'.n{n}' if n else ''}.json")
    path.unlink(missing_ok=True)  # the archived response stays; a rerun replays it
    !make size-step N={n}
    if not path.exists():
        raise RuntimeError(f"Step {n} wrote no file. Read the output above.")
    record = json.loads(path.read_text())["apps"][0]
    assert record["app_id"] == APP, record["app_id"]
    if "error" in record:
        raise RuntimeError(f"Step {n} failed: {record['error']}")
    billed = record["usage"]["input_tokens"]
    worst = max(worst, billed / est)
    hit = "yes" if record["single_hit@3"] else "no"
    rows.append(f"| {n or len(patents):,} | {est:,} | {billed:,} | {billed / est:.4f} | "
                f"{record['seconds']:.0f} | {hit} |")
    print(f"STEP {n or len(patents)} patents: estimate {est:,}, billed {billed:,}, "
          f"ratio {billed / est:.4f}")
Path("runs/eval/size_steps.md").write_text("\n".join([
    "# Size steps", "",
    f"Application {row.app_id}, whole-corpus arm, deep corpus SHA-256 "
    f"{json.loads(Path('data/corpus_deep.json').read_text())['sha256'][:16]}. "
    "Estimate: UTF-8 bytes / 5.24. Hit: an examiner reference among the top 3 pairs.", "",
    "| Patents | Estimated tokens | Billed input tokens | Billed / estimate | Seconds | Hit |",
    "| --- | --- | --- | --- | --- | --- |", *rows]) + "\n")
print(Path("runs/eval/size_steps.md").read_text())
```

**6. Both arms, eval split.** Eight processes in the background: the whole-corpus arm in 5 shards and the retrieval arm in 3. Shard `i/n` runs every n-th application from the i-th, packs into its own `runs/pack.shard<i>of<n>/` and writes `runs/eval/<arm>-eval.shard<i>of<n>.json`. The B shards read the embedding cache that cell 4 filled. The cell returns at once. Logs go to `runs/logs/`, named as the driver named them.

Each shard runs `python3 -m obf.eval --effort high --limit 0 --split eval --condition A|B --shard i/n`.

```python
!mkdir -p runs/logs
for i in range(5):
    !nohup make eval-a SPLIT=eval SHARD={i}/5 > runs/logs/A{i}.log 2>&1 &
for i in range(3):
    !nohup make eval-b SPLIT=eval SHARD={i}/3 > runs/logs/B{i}.log 2>&1 &
!sleep 10; pgrep -af "obf.eval" || echo "Nothing running: read runs/logs/"
```

**7. Wait for them.** Prints the calls finished per log every 5 minutes, then the end of each log. If the browser disconnects, the processes keep running: rerun this cell.

```python
import subprocess, time
while subprocess.run(["pgrep", "-f", "obf.eval"], capture_output=True).returncode == 0:
    done = {p.name: sum(line[:2] in ("A ", "B ") for line in open(p))
            for p in sorted(Path("runs/logs").glob("*.log"))}
    print(time.strftime("%H:%M"), done, flush=True)
    time.sleep(300)
!tail -n 4 runs/logs/*.log
```

**8. Unsharded replay, one pass per arm.** As the driver did, it first deletes every attempt folder in `runs/savant/` without a completed response, so this pass retries those calls. Every other call replays from the archive. Then `make eval-a SPLIT=eval` and `make eval-b SPLIT=eval` write `runs/eval/A-eval.json`, `B-eval.json` and `summary.md`.

```python
import shutil
from obf import _completed
for d in Path("runs/savant").iterdir():
    if d.is_dir() and not _completed(d / "response.json"):
        print("retrying", d.name)
        shutil.rmtree(d)
!make eval-a SPLIT=eval
!make eval-b SPLIT=eval
from IPython.display import Markdown
Markdown(Path("runs/eval/summary.md").read_text())
```

**9. Stage 2 quoting, both arms, in parallel shards.** One short request per nominated pair, about 50K input tokens: only its two patents in full, and the claim with its elements. Do not run it as one process. `make requote` sends the calls one at a time, 53 to 57 per arm, which takes more than 2 hours per arm. Each arm runs as shards side by side, then one plain run replays every archived call and writes the file. These cells follow lane 2's handoff in `docs/agents/status/lane2.md`. They can start before cell 8 ends, as each one says.

Each finished call prints a line `Q <arm> <app_id> r<rank> <seconds>s ...` in `runs/logs/Q<arm><i>.log`. If time runs short, add `"--top", "1"` to every shard and to both plain runs: it quotes only each application's rank 1 pair, 25 calls per arm. Use the same `--top` for both arms so they stay comparable.

**9a. Retrieval arm shards**, as soon as `runs/eval/B-eval.json` exists. Eight stage 2 shards fit beside the batch within the 5M concurrent-token limit. Beyond that, `obf.post` waits and resends on 429, so extra shards wait rather than fail.

```python
import subprocess, sys, time
LOGS = Path("runs/logs"); LOGS.mkdir(parents=True, exist_ok=True)

def requote_shards(arm, n, *extra):
    procs = []
    for i in range(n):
        log = open(LOGS / f"Q{arm}{i}.log", "w")
        cmd = [sys.executable, "-m", "obf.requote", "--split", "eval", "--condition", arm,
               "--shard", f"{i}/{n}", *extra]
        procs.append(subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT))
    return procs

def wait(procs, arm):
    while any(p.poll() is None for p in procs):
        done = sum(line.startswith(f"Q {arm} ")
                   for f in LOGS.glob(f"Q{arm}*.log") for line in open(f))
        print(time.strftime("%H:%M"), f"{arm}: {done} calls done", flush=True)
        time.sleep(120)
    print(f"{arm} shards exited with", [p.returncode for p in procs])

qb = requote_shards("B", 8)
```

**9b. Whole-corpus arm shards from the 16:00 interim**, while A's batch finishes. The interim is any eval-format stage 1 file, for example `runs/eval/A-interim.json`. A stage 2 request depends only on the pair, the claim and its elements, so every call made here replays for free in 9d. Skip this cell if there is no interim.

```python
qa = requote_shards("A", 8, "--from", "runs/eval/A-interim.json")
```

**9c. Retrieval arm: write the file**, after B's shards exit. This run makes no new calls. It replays the archive and writes `runs/eval/B-eval.requote.json` and `requote.md`.

```python
wait(qb, "B")
!python -m obf.requote --split eval --condition B
```

**9d. Whole-corpus arm: finish and write the file**, after cell 8 has written the final `runs/eval/A-eval.json`. The A batch is done, so 16 shards fit. Only applications finished after the interim make new calls. It first waits for any 9b shards still running, so the two sets never send the same request at once.

```python
if "qa" in globals():
    wait(qa, "A")
qa = requote_shards("A", 16)
wait(qa, "A")
!python -m obf.requote --split eval --condition A
Markdown(Path("runs/eval/requote.md").read_text())
```

**10. Use it: one search.** The report a user gets for application 13330607. This is the same request the eval sent for that application, so it replays that answer from the archive at no cost.

```python
!make search APP=13330607
```

**11. Keep the results.** Copies the outputs into `results/2026-12-19/`, saves that folder to Drive and downloads it as a zip. Unzip it into the repository's `results/` and commit. It leaves `results/2026-12-19/size_steps.md` alone: that is lane 1's write-up, with more columns than cell 5's table in `runs/eval/size_steps.md`.

```python
out = Path("results/2026-12-19")
out.mkdir(parents=True, exist_ok=True)
copies = {f"runs/eval/{name}": name for name in (
    "summary.md", "A-eval.json", "B-eval.json", "A-eval.shard3of4.json",
    *(f"A-eval.shard3of4.n{n}.json" for n in (309, 618, 927)),
    "A-eval.requote.json", "B-eval.requote.json", "requote.md")}
copies["data/corpus_deep.json"] = "corpus_deep.json"
copies["runs/search/13330607.html"] = "report-13330607.html"
copies["runs/search/13330607.json"] = "report-13330607.json"
for src, name in copies.items():
    if Path(src).exists():
        shutil.copy(src, out / name)
    print(("copied  " if Path(src).exists() else "MISSING ") + src)
shutil.copytree(out, f"{DRIVE}/results-2026-12-19", dirs_exist_ok=True)
!cd results && zip -qr /content/results-2026-12-19.zip 2026-12-19
from google.colab import files
files.download("/content/results-2026-12-19.zip")
```

The 16 Dec run used cells like 1, 2 and 8 on the shallow corpus at commit e6829a6; its outputs are in `results/2026-12-16/`.

## The driver: `scripts/colab_driver.py`

A copy of `runs/driver.py` as it ran in Colab on 19 Dec, started after the 309-patent step had been launched by hand. Cells 5 to 8 run the same steps in the same order, with the same shard counts and stop rule. Where they differ:

- The driver ran the 618 and 927 steps at the same time. Cell 5 runs them one after the other.
- The driver estimated each step from the corpus line in its log plus 4,423 tokens for the application and task. Cell 5 builds the exact prompt and estimates that.
- The driver ran arm B's dry run between starting the A and B shards, to fill the embedding cache. Here cell 4 does it before cell 6.
- The driver called `python -m obf.eval` directly. The cells call the `make` targets that run the same commands.
