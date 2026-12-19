"""Write demo/app/data.js, the only file the demo app reads, from the archived result files.

python demo/app/build_data.py [--app 13444483] [--route PP] [--final] [--own FILE] [--response FILE]

The score is pairs that block the claim: stage 2 (obf.requote) gave every claim element a quote
from one of the pair's two patents, verified against the patent text. The worked case is a pair
that blocks, taken from a whole-corpus route's stage 2 file in results/2026-12-19/
(*.requote.json). --app and --route say which to prefer. With no stage 2 file in the repo, the
fallback is the 16 Dec one-request run's rank 1 pair for --app with its stage 1 quotes, labelled
as stage 1 and never called blocking. The examiner's pair appears only as context.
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

from obf.ingest import load_corpus, load_truth  # noqa: E402
from obf.report import LEGEND, NOTE, STYLE, _pair  # noqa: E402

APP = "13444483"  # lane 4's worked case
ROUTE = "PP"  # the pairs-only whole-corpus request
DEEP = ROOT / "results/2026-12-19"
SHALLOW = ROOT / "results/2026-12-16"
OUT = Path(__file__).resolve().parent / "data.js"
PIECE = 40
SYDNEY = ZoneInfo("Australia/Sydney")
UNSAFE = re.compile(r"<script|javascript:|\son[a-z]+\s*=", re.IGNORECASE)
# Whole-corpus routes, in order of preference, by the prefix of their stage 2 file name.
ROUTES = {
    "A": "one request that picks, maps and quotes",
    "PP": "one request that returns pairs only",
    "P": "one request that ranks 40 and proposes 3 pairs",
    "S": "one request that picks 40, then the short request on them",
}
# The file holding each route's whole-corpus request (usage, seconds, start time) per application.
REQUEST_FILE = {"A": "A-interim.json", "PP": "PP-eval.json", "P": "P-eval.json", "S": "P-eval.json"}
WHOLE_MIN = 1_000_000  # billed input tokens above this mean the request held the whole corpus


def clock(seconds: float) -> str:
    """m:ss, rounded to the second as obf.report rounds its Time line."""
    whole = round(seconds)
    return f"{whole // 60}:{whole % 60:02d}"


def day(value: datetime) -> str:
    """'16 Dec' style date."""
    return f"{value.day} {value:%b}"


def folder_day(path: Path) -> str | None:
    """'19 Dec' from a results/<date> folder; None for any other folder."""
    try:
        return day(datetime.strptime(path.name, "%Y-%m-%d"))
    except ValueError:
        return None


def rel(path: Path) -> str:
    """Path relative to the repository when it is inside it, else the file name."""
    path = Path(path).resolve()
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else path.name


def started(record: dict, response: Path | None) -> datetime | None:
    """Start of the archived request in Sydney time: the record's `started` (UTC), else
    created_at in its archived response.json."""
    if record.get("started") and not response:
        return datetime.fromisoformat(record["started"].replace("Z", "+00:00")).astimezone(SYDNEY)
    path = response or ROOT / record.get("run", "-") / "response.json"
    if not path.is_file():
        return None
    body = json.loads(path.read_text(encoding="utf-8"))["body"]
    found = re.search(r'"created_at"\s*:\s*(\d+)', body)
    if found is None:
        raise SystemExit(f"No created_at in {path}")
    return datetime.fromtimestamp(int(found[1]), SYDNEY)


def table_rows(text: str) -> list[list[str]]:
    """Cells of every markdown table row in `text`, separator rows left out."""
    rows = []
    for line in text.splitlines():
        if line.startswith("|") and not re.match(r"^\|[\s:|-]+\|$", line):
            rows.append([c.strip() for c in line.strip().strip("|").split("|")])
    return rows


def number(cell: str) -> int:
    return int(cell.replace(",", ""))


def blocks(combo: dict) -> bool:
    """As scripts/block_table.py: stage 2 verified every element and its call returned."""
    return combo.get("verified_v2") is True and "error_v2" not in combo


def stage2_files(folder: Path) -> list[tuple[str, Path]]:
    """(route, file) for whole-corpus routes' stage 2 files in `folder`, preferred route first."""
    found = {}
    for path in sorted(folder.glob("*.requote.json")):
        route = path.name.split("-", 1)[0].split(".", 1)[0]
        if route in ROUTES and route not in found:
            found[route] = path
    return [(r, found[r]) for r in ROUTES if r in found]


def choose(folder: Path, app: str, route: str | None) -> tuple[str, Path, dict, dict] | None:
    """A blocking pair: preferred route, then preferred application, then the first in order."""
    files = stage2_files(folder)
    if route:
        files = [f for f in files if f[0] == route] + [f for f in files if f[0] != route]
    candidates = []
    for name, path in files:
        for record in json.loads(path.read_text(encoding="utf-8"))["apps"]:
            for combo in sorted(record.get("combinations", []), key=lambda c: c["rank"]):
                if blocks(combo):
                    candidates.append((name, path, record, combo))
                    break
    if not candidates:
        return None
    return next((c for c in candidates if c[2]["app_id"] == app), candidates[0])


def fallback(app: str) -> tuple[str, Path, dict, dict]:
    """The 16 Dec one-request run's rank 1 pair for `app`, with its stage 1 quotes."""
    path = SHALLOW / "A-eval.json"
    record = next(a for a in json.loads(path.read_text(encoding="utf-8"))["apps"] if a["app_id"] == app)
    combo = min(record["combinations"], key=lambda c: c["rank"])
    return "A", path, record, combo


def request(record: dict, path: Path, response: Path | None) -> dict:
    """The one whole-corpus request behind the record, when the record holds it.

    A record whose billed input is under WHOLE_MIN, or that lists retrieved patents, did not
    send the whole corpus; then the size steps' 1,199-patent row stands in when it is the same
    application, and otherwise the request's tokens and time are left out.
    """
    usage = record.get("usage") or {}
    when = started(record, response)
    out = {"tokens": None, "seconds": None, "day": None, "source": None, "started": None}
    if usage.get("input_tokens", 0) >= WHOLE_MIN and "retrieved" not in record:
        out.update(tokens=usage["input_tokens"], seconds=record.get("seconds"),
                   day=folder_day(path.parent), source=rel(path))
    else:
        steps = size_steps(DEEP / "size_steps.md")
        full = steps and next((r for r in steps["rows"] if r["patents"] == 1199), None)
        if full and steps["app"] == record["app_id"]:
            out.update(tokens=full["billed"], seconds=full["seconds"], day=steps["day"],
                       source=steps["source"])
    if when:
        out.update(started=when.strftime("%H:%M"), day=day(when))
    if out["seconds"] is not None:
        out["real_time"] = clock(out["seconds"])
    out["label"] = replay_label(out)
    return out


def replay_label(req: dict) -> str:
    """The fixed replay label: start time and date when the archive has them, and real time."""
    if req["seconds"] is None:
        return "replay of an archived run; its time is not in the result file"
    if req["started"]:
        return f"replay of the run at {req['started']} on {req['day']}, real time {req['real_time']}"
    return f"replay of the run on {req['day']}, real time {req['real_time']}"


def refs_for(pns: set[str]) -> dict:
    by_pn = {p.pn: p for p in load_corpus()}
    return {pn: {"title": by_pn[pn].title, "filing_date": by_pn[pn].filing_date}
            for pn in sorted(pns) if pn in by_pn}


def whole_request(route: str, path: Path, record: dict) -> tuple[dict, Path]:
    """The record of the route's whole-corpus request for this application, and its file.

    Stage 2 files of the pick routes carry no usage or timing; those sit in the route's own
    eval file (REQUEST_FILE). Falls back to the stage 2 record itself.
    """
    name = REQUEST_FILE.get(route)
    source = path.parent / name if name else None
    if source and source.is_file() and source != path:
        found = next((a for a in json.loads(source.read_text(encoding="utf-8"))["apps"]
                      if a["app_id"] == record["app_id"]), None)
        if found and found.get("usage"):
            return found, source
    return record, path


def case(route: str, path: Path, record: dict, combo: dict, response: Path | None) -> dict:
    """One searched claim and its pair: what the app shows, and the pair's report markup."""
    req_record, req_path = whole_request(route, path, record)
    record = {**{k: req_record[k] for k in ("title", "publication") if k in req_record}, **record}
    checked = [c for c in record.get("combinations", []) if "verified_v2" in c]
    winners = [c for c in checked if blocks(c)]
    stage2 = "element_map_v2" in combo
    mapping = combo["element_map_v2"] if stage2 else combo["element_map"]
    ok = sum(bool(e.get("verified") and e.get("quote")) for e in mapping)
    refs = refs_for({combo["ref_a"], combo["ref_b"], *record.get("truth", ())})
    html = _pair(combo["rank"], combo, record, refs, blocking=stage2)
    if UNSAFE.search(html):
        raise SystemExit("The pair markup holds script or an event handler; refusing to embed")
    filed = record["filing_date"]
    return {
        "app_id": record["app_id"],
        "title": record.get("title") or "Untitled claims",
        "publication": record.get("publication", ""),
        "filing_date": f"{filed[:4]}-{filed[4:6]}-{filed[6:]}",
        "claim": record["claim"],
        "elements": record["claim1_elements"],
        "n_patents": len(load_corpus()),
        "model": json.loads(req_path.read_text(encoding="utf-8")).get("model", ""),
        "request": request(req_record, req_path, response),
        "pair": {"rank": combo["rank"], "a": combo["ref_a"], "b": combo["ref_b"],
                 "stage": 2 if stage2 else 1, "blocks": stage2 and blocks(combo),
                 "checked": ok, "elements": len(mapping), "route": route,
                 "route_label": ROUTES[route], "file": rel(path),
                 "day": folder_day(path.parent), "app_blocking": len(winners),
                 "app_checked": len(checked)},
        "blocking_pns": sorted({pn for c in winners for pn in (c["ref_a"], c["ref_b"])}),
        "pair_html": html,
        "truth": record.get("truth", []),
    }


def retrieval(app_id: str) -> dict | None:
    """The retriever's 40 for the same application, from the newest B-eval.json that has it."""
    for folder in (DEEP, SHALLOW):
        path = folder / "B-eval.json"
        if not path.is_file():
            continue
        record = next((a for a in json.loads(path.read_text(encoding="utf-8"))["apps"]
                       if a["app_id"] == app_id), None)
        if record and "retrieved" in record:
            titles = {p.pn: p.title for p in load_corpus()}
            return {"sent": [{"pn": pn, "title": titles[pn]} for pn in record["retrieved"]],
                    "source": rel(path), "corpus": len(titles), "blocking": b_blocking(app_id)}
    return None


def b_blocking(app_id: str) -> dict | None:
    """Pairs proposed from the retriever's 40 for this application that block, from stage 2."""
    path = DEEP / "B-eval.requote.json"
    if not path.is_file():
        return None
    record = next((a for a in json.loads(path.read_text(encoding="utf-8"))["apps"]
                   if a["app_id"] == app_id), None)
    if record is None:
        return None
    checked = [c for c in record.get("combinations", []) if "verified_v2" in c]
    return {"blocks": sum(blocks(c) for c in checked), "checked": len(checked), "source": rel(path)}


def split_tables(path: Path) -> dict:
    """split_check.md: blocking-pair tables per arm, and the examiner's pairs as context."""
    text = path.read_text(encoding="utf-8")
    blocking, _, context = text.partition("## Context")
    arms = []
    for section in blocking.split("\n### ")[1:]:
        name, _, body = section.partition("\n")
        rows = [{"size": number(r[0]), "pieces": int(r[1]), "together": r[2], "apps": r[3]}
                for r in table_rows(body) if r[0].replace(",", "").isdigit()]
        arms.append({"name": name.strip(), "rows": rows, "none": not rows})
    ctx = []
    for r in table_rows(context):
        if r[0].replace(",", "").isdigit():
            k, n = re.match(r"(\d+)/(\d+)", r[3]).groups()
            ctx.append({"size": number(r[0]), "pieces": int(r[1]), "together": int(k), "pairs": int(n)})
    return {"source": rel(path), "arms": arms, "context": ctx}


SHOWN = ("Applications", "Pairs checked by stage 2", "Pairs that block the claim",
         "Applications with a blocking pair in their top 3")
REACH = "## Blocking pairs the retriever route can't reach"
OUTSIDE = "At least one outside"  # the reach column the captions quote, picked by its header


def first_table(text: str) -> tuple[list[str], list[list[str]]]:
    """Header and rows of the first markdown table in `text`, bold and code marks removed."""
    block = re.search(r"((?:^\|.*\n?)+)", text, re.MULTILINE)
    rows = [[c.replace("**", "").replace("`", "") for c in r] for r in table_rows(block[1])]
    return rows[0], [r for r in rows[1:] if len(r) == len(rows[0])]


def blocking_table(folder: Path, final: bool) -> dict | None:
    """The blocking table: blocks.md (lane 2), else blocking.md, else blocking_interim.md.

    blocks.md has one column per arm; only the SHOWN rows are kept. The table is labelled
    interim unless `final` is set, and always when the file is the interim one.
    """
    names = ("blocks.md", "blocking.md", "blocking_interim.md")
    path = next((folder / n for n in names if (folder / n).is_file()), None)
    if path is None:
        return None
    text = path.read_text(encoding="utf-8")
    head, body = first_table(text)
    if head[0] == "Metric":
        body = [r for r in body if r[0] in SHOWN]
    keep = [i for i, h in enumerate(head) if h.lower() != "file"]
    read = re.search(r"^Read [^\n]*", text, re.MULTILINE)
    reach = None
    if REACH in text:
        rh, rr = first_table(text.split(REACH, 1)[1])
        reach = {"head": rh, "rows": rr}
    warn = re.search(r"\*\*(The arms cover different numbers of applications\.)\*\*", text)
    top = re.search(r"^Each application's first (\d+) checked pairs only", text, re.MULTILINE)
    return {"source": rel(path), "interim": "interim" in path.name or not final,
            "head": [head[i] for i in keep], "rows": [[r[i] for i in keep] for r in body],
            "read": read[0].split(" from ")[0].rstrip(", ") if read else None,
            "reach": reach, "warning": warn[1] if warn else None,
            "scope": f"each claim's first {top[1]} checked pairs" if top else None}


def reach_all(path: Path, route: str) -> list[str] | None:
    """The route's row of the reach table in blocks-all-pairs.md (every checked pair)."""
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    if REACH not in text:
        return None
    head, rows = first_table(text.split(REACH, 1)[1])
    row = next((r for r in rows if r[0].startswith(f"{route}:")), None)
    return row and row[head.index(OUTSIDE)]


def coverage(path: Path) -> dict | None:
    """Yardstick numbers from coverage.md: pairs checked and pairs with every element verified."""
    if not path.is_file():
        return None
    rows = {r[0]: r[1:] for r in table_rows(path.read_text(encoding="utf-8"))}
    checked, full = rows.get("Pairs checked"), rows.get("Pairs with a verified quote for every element")
    if not (checked and full):
        return None
    first = lambda cell: int(cell.split()[0])  # noqa: E731
    return {"source": rel(path),
            "B": [first(full[0]), first(checked[0])], "O": [first(full[1]), first(checked[1])]}


def size_steps(path: Path) -> dict | None:
    """Billed input tokens and seconds per size step; rows still pending are left out."""
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    title = re.search(r"^# .*application (\d+)", text, re.MULTILINE)
    table = text.split("## Tokens and time", 1)[1].split("\n## ", 1)[0]
    rows = [{"patents": number(r[0]), "billed": number(r[2]), "seconds": int(r[4])}
            for r in table_rows(table) if r[0].replace(",", "").isdigit()
            and r[2].replace(",", "").isdigit()]
    return {"source": rel(path), "app": title[1] if title else None,
            "day": folder_day(path.parent), "rows": rows}


def pns(pair: dict) -> str:
    return f"US{pair['a']} and US{pair['b']}"


def captions(main: dict, split: dict, retr: dict | None, table: dict | None,
             cov: dict | None, own: dict | None) -> dict:
    """Caption text that carries a number or a finding, built from the data."""
    p, req = main["pair"], main["request"]
    out = {"request": f"Step 1: Savant reads all {main['n_patents']:,} patents in one request."}
    out["step2"] = ("Step 2: a short check reads the pair's two patents and quotes every claim element."
                    if p["stage"] == 2 else "Step 2 re-quotes every element from the pair's two "
                    "patents. Not run on this pair yet: these are the first run's quotes.")
    out["replay"] = (f"Replay of the {req['day']} run. The real call took {req['real_time']}."
                     if req["seconds"] is not None else "Replay of an archived run.")
    if p["blocks"]:
        out["verdict"] = (f"All {p['elements']} elements quoted, every quote checked against the "
                          "patent text: this pair blocks the claim.")
        out["tally"] = (f"Of the first {p['app_checked']} pairs the request returned for this claim, "
                        f"{p['app_blocking']} block it. This one was ranked {p['rank']}.")
    else:
        out["verdict"] = (f"Stage 1 quotes from the {p['day']} run: {p['checked']} of "
                          f"{p['elements']} found word for word. Stage 2 has not checked this pair.")
    arm = next((a for a in split["arms"] if a["rows"] and a["name"].startswith(f"{p['route']}:")),
               next((a for a in split["arms"] if a["rows"]), None))
    row = arm and next((r for r in arm["rows"] if r["size"] == PIECE), None)
    if row:  # all checked pairs, as split_check.md and the README count them
        k, n = re.match(r"(\d+)/(\d+)", row["together"]).groups()
        out["split"] = (f"Cut into pieces of {PIECE}, {k} of Savant's {n} blocking pairs keep both "
                        "patents in one piece.")
    else:
        c = next(r for r in split["context"] if r["size"] == PIECE)
        out["split"] = (f"Context: the examiner's own two patents share a piece of {PIECE} "
                        f"for {c['together']} of {c['pairs']} applications.")
    if retr:
        sent = {x["pn"] for x in retr["sent"]}
        held = sum(pn in sent for pn in (p["a"], p["b"]))
        word = {0: "neither", 1: "one", 2: "both"}[held]
        out["retrieval"] = (f"The retriever's {len(retr['sent'])} for this claim held {word} of "
                            "this pair's patents.")
        bb = retr.get("blocking")
        if bb and bb["checked"]:
            out["retrieval"] += f" Of the {bb['checked']} pairs proposed from them, {bb['blocks']} block."
    every = reach_all(DEEP / "blocks-all-pairs.md", p["route"])
    if every:  # all checked pairs of the shown route, as the README counts them
        k, n = re.match(r"(\d+)/(\d+)", every).groups()
        out["reach"] = f"{k} of Savant's {n} blocking pairs use a patent the retriever's 40 did not hold."
    together = table and table["reach"] and next(
        (r for r in table["reach"]["rows"] if "together" in r[0]), None)
    if together:  # the results card: blocks.md, first 3 pairs per claim
        k, n = re.match(r"(\d+)/(\d+)", together[table["reach"]["head"].index(OUTSIDE)]).groups()
        out["reach_card"] = (f"First 3 pairs per claim, all Savant routes: {k} of {n} blocking pairs "
                             "use a patent the retriever's 40 did not hold.")
    out["results"] = "Pairs that block the claim, route by route" + (
        ": interim numbers, the run is still going." if table and table["interim"] else ".")
    if cov:
        out["yardstick"] = (f"Yardstick: the examiner's own pair passes the same check for "
                            f"{cov['O'][0]} of {cov['O'][1]} applications.")
    if own:
        verdict = "blocks the claim" if own["pair"]["blocks"] else "does not block it"
        out["own"] = f"A claim from outside the test set: its first pair {verdict}."
    return out


def build(app: str, route: str | None, own: Path | None, response: Path | None,
          final: bool = False) -> dict:
    """Everything the app reads, as one dict."""
    chosen = choose(DEEP, app, route) or fallback(app)
    main = case(*chosen, response)
    split = split_tables(DEEP / "split_check.md")
    retr = retrieval(main["app_id"])
    table = blocking_table(DEEP, final)
    cov = coverage(DEEP / "coverage.md")
    extra = None
    if own:
        record = json.loads(own.read_text(encoding="utf-8"))["apps"][0]
        combo = min(record["combinations"], key=lambda c: c["rank"])
        extra = case("A", own, record, combo, None)
    return {
        "main": main,
        "own": extra,
        "retrieval": retr,
        "split": {**split, "piece": PIECE, "order": sorted((p.pn for p in load_corpus()), key=int)},
        "blocking": table,
        "coverage": cov,
        "size_steps": size_steps(DEEP / "size_steps.md"),
        "interim": bool(table and table["interim"]) or main["pair"]["stage"] == 1,
        "note": NOTE,
        "legend": LEGEND,
        "report_style": STYLE,
        "captions": captions(main, split, retr, table, cov, extra),
    }


def main(argv: list[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--app", default=APP, help="application to prefer for the worked case")
    parser.add_argument("--route", choices=sorted(ROUTES), default=ROUTE, help="whole-corpus route to prefer")
    parser.add_argument("--own", type=Path, help="eval-format file with a claim from outside the test set")
    parser.add_argument("--response", type=Path, help="archived response.json of the worked case's request")
    parser.add_argument("--final", action="store_true", help="the results are final: no interim badge")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    os.chdir(ROOT)  # obf.ingest reads data/ relative to the working directory
    data = build(args.app, args.route, args.own and args.own.resolve(), args.response, args.final)
    text = json.dumps(data, ensure_ascii=True, separators=(",", ":"))
    args.out.write_text(f"window.ARTPAIR = {text};\n", encoding="utf-8")
    m, p = data["main"], data["main"]["pair"]
    print(f"Wrote {args.out}: application {m['app_id']}, pair {pns(p)} (rank {p['rank']}) from "
          f"{p['file']}, stage {p['stage']}, blocks {p['blocks']}; {m['request']['label']}"
          + ("; INTERIM" if data["interim"] else ""))
    for key, line in data["captions"].items():
        print(f"  caption {key}: {line}")
    return args.out


if __name__ == "__main__":
    main()
