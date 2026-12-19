"""Write demo/app/data.js, the only file the demo app reads, from the archived result files.

python demo/app/build_data.py [--run results/2026-12-16] [--app 13330607] [--own FILE]

The worked case is one setting: --app (default APP below). --own adds a second case, a
claim from outside the test set, from an eval-format file such as runs/search/<id>.json.
The report markup comes from obf.report.render, so the app and the CLI report agree.
Every number in data.js is read from results/ or data/; captions with numbers are built here.
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from obf.ingest import load_corpus  # noqa: E402
from obf.report import NOTE, STYLE, render  # noqa: E402
from obf.search import from_run  # noqa: E402

APP = "13330607"
RUN = ROOT / "results/2026-12-16"
SPLIT = ROOT / "results/2026-12-19/split_check.md"
STEPS = ROOT / "results/2026-12-19/size_steps.md"
OUT = Path(__file__).resolve().parent / "data.js"
PIECE = 40
SYDNEY = ZoneInfo("Australia/Sydney")
UNSAFE = re.compile(r"<script|javascript:|\son[a-z]+\s*=", re.IGNORECASE)
SPLIT_ROW = re.compile(r"^\| ([\d,]+) \| (\d+) \| ([\d,]+) \| (\d+)/(\d+) \(\d+%\) \|$")


def clock(seconds: float) -> str:
    """m:ss, rounded to the second as obf.report rounds its Time line."""
    whole = round(seconds)
    return f"{whole // 60}:{whole % 60:02d}"


def day(value: datetime) -> str:
    """'16 Dec' style date."""
    return f"{value.day} {value:%b}"


def started(record: dict, response: Path | None) -> datetime | None:
    """Start of the archived request in Sydney time, from created_at in its response.json.

    None when the archived response is not on this machine (runs/ is git-ignored).
    """
    path = response or ROOT / record["run"] / "response.json"
    if not path.exists():
        return None
    body = json.loads(path.read_text(encoding="utf-8"))["body"]
    found = re.search(r'"created_at"\s*:\s*(\d+)', body)
    if found is None:
        raise SystemExit(f"No created_at in {path}")
    return datetime.fromtimestamp(int(found[1]), SYDNEY)


def report_parts(record: dict, meta: dict) -> dict:
    """obf.report.render output cut into its contract parts: header, claim, pairs, note, truth."""
    page = render(record, meta)
    if UNSAFE.search(page):
        raise SystemExit("The rendered report holds script or an event handler; refusing to embed")
    body = page.split("<body>", 1)[1].rsplit("</body>", 1)[0]
    header, rest = body.split("</header>", 1)
    claim, rest = rest.split("<section><h2>Proposed pairs", 1)
    pairs, rest = rest.split("<p class=note>", 1)
    note, truth = rest.split("</p>", 1)
    return {
        "header": header + "</header>",
        "claim": claim,
        "pairs": "<section><h2>Proposed pairs" + pairs,
        "note": "<p class=note>" + note + "</p>",
        "truth": truth,
    }


def checked(entries: list) -> int:
    """Quotes that count as checked, by obf.report's rule."""
    return sum(bool(e.get("verified") and e.get("quote")) for e in entries)


def case(path: Path, app_id: str, response: Path | None) -> dict:
    """One searched claim: the fields the app shows, and its report parts."""
    record, meta = from_run(path, app_id)
    combos = sorted(record["combinations"], key=lambda c: c["rank"])[:3]
    top = combos[0] if combos else None
    mapping = (top.get("element_map_v2") or top["element_map"]) if top else []
    when = started(record, response)
    return {
        "app_id": record["app_id"],
        "title": record.get("title") or "Untitled claims",
        "publication": record.get("publication", ""),
        "filing_date": f"{record['filing_date'][:4]}-{record['filing_date'][4:6]}-"
        f"{record['filing_date'][6:]}",
        "claim": record["claim"],
        "elements": record["claim1_elements"],
        "n_patents": meta["n_patents"],
        "input_tokens": meta["input_tokens"],
        "seconds": record["seconds"],
        "real_time": clock(record["seconds"]),
        "cost_usd": meta["cost_usd"],
        "model": meta["model"],
        "started": when.strftime("%H:%M") if when else None,
        "started_day": day(when) if when else None,
        "pairs": [{"rank": c["rank"], "a": c["ref_a"], "b": c["ref_b"]} for c in combos],
        "top_checked": [checked(mapping), len(record["claim1_elements"])] if top else None,
        "truth": record.get("truth", []),
        "found": [pn for pn in record.get("truth", []) if any(pn in (p["ref_a"], p["ref_b"])
                  for p in combos)],
        "report": report_parts(record, meta),
    }


def retrieval(path: Path, app_id: str) -> dict:
    """Arm B for the same application: the patents sent and which examiner references were in them."""
    record, meta = from_run(path, app_id)
    sent = record["retrieved"]
    titles = {p.pn: p.title for p in load_corpus()}
    return {
        "sent": [{"pn": pn, "title": titles[pn]} for pn in sent],
        "truth_sent": [pn for pn in record["truth"] if pn in sent],
        "input_tokens": meta["input_tokens"],
        "corpus": meta["retrieved_from"],
    }


def split_rows(path: Path) -> list[dict]:
    """Rows of results/2026-12-19/split_check.md."""
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        found = SPLIT_ROW.match(line)
        if found:
            size, pieces, last, together, pairs = found.groups()
            rows.append({"size": int(size.replace(",", "")), "pieces": int(pieces),
                         "together": int(together), "pairs": int(pairs)})
    if not any(r["size"] == PIECE for r in rows):
        raise SystemExit(f"No {PIECE}-patent row in {path}")
    return rows


def size_steps(path: Path) -> dict | None:
    """Billed input tokens and seconds per size step, from the 'Tokens and time' table.

    Rows still marked pending are left out. None when the file is not there.
    """
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    title = re.search(r"^# .*application (\d+)", text, re.MULTILINE)
    table = text.split("## Tokens and time", 1)[1].split("\n## ", 1)[0]
    rows = []
    for line in table.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 5 and cells[0].replace(",", "").isdigit() and cells[2].replace(",", "").isdigit():
            rows.append({"patents": int(cells[0].replace(",", "")),
                         "billed": int(cells[2].replace(",", "")), "seconds": int(cells[4])})
    folder = path.parent.name
    return {"source": f"results/{folder}/{path.name}", "app": title[1] if title else None,
            "day": day(datetime.strptime(folder, "%Y-%m-%d")), "rows": rows}


def arm(path: Path) -> dict:
    """Totals for one arm of an eval file, counted from its per-application flags."""
    run = json.loads(path.read_text(encoding="utf-8"))
    apps = run["apps"]
    whole = "retrieved" not in apps[0]
    return {
        "split": run["split"],
        "applications": len(apps),
        "single": sum(a.get("single_hit@3", 0) for a in apps),
        "pair": sum(a.get("pair_hit@3", 0) for a in apps),
        "both_sent": len(apps) if whole else sum(a.get("retrievable", 0) for a in apps),
        "cost_per_app": run["metrics"]["cost_usd"] / len(apps),
        "errors": run["metrics"]["errors"],
    }


def replay_label(one: dict, when: str | None) -> str:
    """The fixed replay label: start time and date when the archive has them, and real time."""
    if one["started"] and when:
        return f"replay of the run at {one['started']} on {when}, real time {one['real_time']}"
    if when:
        return f"replay of the run on {when}, real time {one['real_time']}"
    return f"replay of an archived run, real time {one['real_time']}"


def refs_phrase(pns: list[str]) -> str:
    return " and ".join(f"US{pn}" for pn in pns)


def captions(main: dict, b: dict, split: list[dict], when: str, own: dict | None) -> dict:
    """Caption text that carries a number or a finding, built from the data."""
    found, missed = main["found"], [pn for pn in main["truth"] if pn not in main["found"]]
    if not found:
        result = "It proposed neither of the examiner's two references."
    elif not missed:
        result = f"It proposed both of the examiner's references, {refs_phrase(found)}: a match."
    else:
        result = (
            f"Found {refs_phrase(found)}, one of the examiner's two references. "
            f"Missed the other, {refs_phrase(missed)}."
        )
    row = next(r for r in split if r["size"] == PIECE)
    n_sent = len(b["truth_sent"])
    sent = {0: "Neither examiner reference was", 1: "One examiner reference was",
            2: "Both examiner references were"}[n_sent]
    k, n = main["top_checked"] or (0, 0)
    out = {
        "replay": f"Replay of the {when} run. The real call took {main['real_time']}.",
        "checked": f"Pair 1: {k} of {n} quotes checked word for word against the patent text.",
        "result": result,
        "split": f"In pieces of {PIECE} patents, both references share a piece for "
        f"{row['together']} of {row['pairs']} applications.",
        "retrieval": f"Retrieval sent the {len(b['sent'])} patents most like this claim. "
        f"{sent} among them.",
    }
    if own:
        out["own"] = f"A claim from outside the test set: {len(own['pairs'])} pairs proposed."
    return out


def build(run_dir: Path, app_id: str, own: Path | None, response: Path | None) -> dict:
    """Everything the app reads, as one dict."""
    run_day = datetime.strptime(run_dir.name, "%Y-%m-%d")
    main = case(run_dir / "A-eval.json", app_id, response)
    b = retrieval(run_dir / "B-eval.json", app_id)
    split = split_rows(SPLIT)
    when = main["started_day"] or day(run_day)
    main["label"] = replay_label(main, when)
    extra = None
    if own:
        first = json.loads(own.read_text(encoding="utf-8"))["apps"][0]["app_id"]
        extra = case(own, first, None)
        extra["label"] = replay_label(extra, extra["started_day"])
    order = sorted((p.pn for p in load_corpus()), key=int)
    return {
        "run": {"folder": f"results/{run_dir.name}", "day": when, "label": main["label"]},
        "main": main,
        "own": extra,
        "retrieval": b,
        "split": {"piece": PIECE, "rows": split, "order": order},
        "arms": {"A": arm(run_dir / "A-eval.json"), "B": arm(run_dir / "B-eval.json")},
        "size_steps": size_steps(STEPS),
        "note": NOTE,
        "report_style": STYLE,
        "captions": captions(main, b, split, when, extra),
    }


def main(argv: list[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", type=Path, default=RUN, help="results/<date> with A- and B-eval.json")
    parser.add_argument("--app", default=APP, help="the worked case's application id")
    parser.add_argument("--own", type=Path, help="eval-format file with a claim from outside the test set")
    parser.add_argument("--response", type=Path, help="archived response.json of the worked case")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    os.chdir(ROOT)  # obf.ingest reads data/ relative to the working directory
    data = build(args.run.resolve(), args.app, args.own, args.response)
    text = json.dumps(data, ensure_ascii=True, indent=None, separators=(",", ":"))
    args.out.write_text(f"window.ARTPAIR = {text};\n", encoding="utf-8")
    print(f"Wrote {args.out}: case {args.app} from {data['run']['folder']}; {data['run']['label']}")
    for key, line in data["captions"].items():
        print(f"  caption {key}: {line}")
    return args.out


if __name__ == "__main__":
    main()
