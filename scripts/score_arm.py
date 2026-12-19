"""Score a Codex arm (C or D) the way obf.eval scores A and B, from runs/codex/<arm>-<app_id>/.

python scripts/score_arm.py --arm D --split eval --corpus corpus_deep.txt [--out runs/eval/D-eval.json]
python scripts/score_arm.py --arm C --split eval --corpus corpus_deep.txt --retrieved B-eval.json

Runs in the repo, never inside Codex's folder. The text sent is the whole corpus for D and the
40-block slice for C, rebuilt from the same corpus file. Quotes, the filing-date rule and the
out-of-context rule go through obf.verify.verify, hits through obf.eval.score and the rates
through obf.eval.metrics, all unchanged. A run that is void (it named a path outside its folder),
timed out twice, was rate limited twice or left no valid answer.json counts as a failed call,
scored as a miss.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from codex_arm import OUT as RUNS  # noqa: E402
from codex_arm import slice_text, split_blocks  # noqa: E402
from obf import Application, TruthRecord  # noqa: E402
from obf.eval import metrics, score  # noqa: E402
from obf.ingest import load_applications, load_truth  # noqa: E402
from obf.pack import estimate  # noqa: E402
from obf.savant import SCHEMA, _validate  # noqa: E402
from obf.verify import sources, verify  # noqa: E402

FILED = re.compile(r"(?m)^=== US(\d+) \S+ \| filed (\d{4})-(\d{2})-(\d{2}) ")


def filing_dates(corpus_text: str) -> dict[str, str]:
    """{patent number: YYYYMMDD} from the block headers of the text that was sent."""
    return {m[1]: m[2] + m[3] + m[4] for m in FILED.finditer(corpus_text)}


def base_record(app: Application, row: TruthRecord) -> dict:
    """The fields obf.eval writes for every application, before scoring."""
    number, claim = app.claim1
    return {
        "app_id": app.app_id,
        "publication": app.publication,
        "title": app.title,
        "filing_date": app.filing_date,
        "claim_number": number,
        "claim": claim,
        "truth": list(row.refs),
        "mail_dt": row.mail_dt,
    }


def run_fields(meta: dict, run_dir: Path) -> dict:
    """Wall time, tokens, retries, audit and files opened, copied from meta.json."""
    return {
        "usage": meta["usage"],
        "seconds": meta["seconds"],
        "seconds_all_attempts": meta["seconds_all_attempts"],
        "attempts": meta["attempts"],
        "status": meta["status"],
        "void": meta["status"] == "void",
        "audit": meta["audit"],
        "n_commands": meta["n_commands"],
        "files_opened": len(meta["files_opened"]),
        "folder_commands": meta.get("folder_commands"),
        "run": str(run_dir),
    }


def score_app(record: dict, run_dir: Path, sent: dict[str, str], filed: dict[str, str]) -> dict:
    """Verify and score one application's answer, or record why there is none."""
    truth = tuple(record["truth"])
    meta_path = run_dir / "meta.json"
    if not meta_path.is_file():
        return {**record, "error": "not run", **score([], truth)}
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    record = {**record, **run_fields(meta, run_dir)}
    if meta["status"] != "ok":
        reason = "; ".join(filter(None, (a.get("problem") for a in meta["attempt_log"])))
        return {**record, "error": f"{meta['status']}: {reason}".rstrip(": "), **score([], truth)}
    answer = json.loads((run_dir / "answer.json").read_text(encoding="utf-8"))
    _validate(answer, SCHEMA)
    combos = verify(answer["combinations"], sent, filed, record["filing_date"])
    return {
        **record,
        "claim1_elements": answer["claim1_elements"],
        "combinations": combos,
        **score(combos, truth),
    }


def evaluate(args: argparse.Namespace) -> dict:
    """Records and metrics for one arm and split, in the runs/eval file format."""
    corpus_text = Path(args.corpus).read_text(encoding="utf-8")
    by_pn, filed = split_blocks(corpus_text), filing_dates(corpus_text)
    full = sources(corpus_text)
    rows = [r for r in load_truth() if r.split == args.split]
    if args.apps:
        rows = [r for r in rows if r.app_id in set(args.apps)]
    apps = {a.app_id: a for a in load_applications()}
    retrieved = {}
    if args.arm == "C":
        data = json.loads(Path(args.retrieved).read_text(encoding="utf-8"))
        retrieved = {r["app_id"]: r["retrieved"] for r in data["apps"]}
    records, model, effort, version = [], None, None, None
    for row in rows:
        record = base_record(apps[row.app_id], row)
        sent = full
        if args.arm == "C":
            pns = retrieved[row.app_id]
            sent = sources(slice_text(by_pn, pns))
            record.update(
                retrieved=pns,
                retrievable=int(set(row.refs) <= set(pns)),
                single_retrievable=int(bool(set(row.refs) & set(pns))),
            )
        run_dir = args.runs / f"{args.arm}-{row.app_id}"
        records.append(score_app(record, run_dir, sent, filed))
        if (run_dir / "meta.json").is_file():
            meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
            model, effort, version = meta["model"], meta["effort"], meta["cli_version"]
    return {
        "split": args.split,
        "condition": args.arm,
        "model": model,
        "effort": effort,
        "cli_version": version,
        "corpus_sha256": hashlib.sha256(corpus_text.encode("utf-8")).hexdigest(),
        "corpus_token_estimate": estimate(corpus_text),
        "metrics": metrics(records, args.arm),
        "apps": records,
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--arm", choices=("C", "D"), required=True)
    parser.add_argument("--split", default="eval", choices=("tune", "eval", "holdout"))
    parser.add_argument("--corpus", required=True, help="the packed corpus text Codex was given")
    parser.add_argument("--retrieved", help="arm C: eval file whose apps[].retrieved are the 40")
    parser.add_argument("--apps", nargs="*", help="only these application ids")
    parser.add_argument("--runs", type=Path, default=RUNS, help="folder of <arm>-<app_id> runs")
    parser.add_argument("--out", type=Path, help="default runs/eval/<arm>-<split>.json")
    args = parser.parse_args(argv)
    if args.arm == "C" and not args.retrieved:
        parser.error("--retrieved is required for arm C")
    data = evaluate(args)
    out = args.out or Path("runs/eval") / f"{args.arm}-{args.split}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(data["metrics"], indent=1))
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
