"""Score condition A (whole corpus) and B (top-40 retrieval) against the examiner's pair.

python -m obf.eval --split tune|eval|holdout --condition A|B [--effort high] [--limit N] [--dry-run]
python -m obf.eval --summary
"""

import argparse
import hashlib
import json
import logging
from pathlib import Path

from obf import require
from obf import retrieve as retriever
from obf.ingest import load_applications, load_corpus, load_truth
from obf.pack import pack, pack_subset
from obf.savant import EFFORTS, MODEL, PRICE, audit, build, cost
from obf.verify import sources, verify

OUT = Path("runs/eval")
SPLITS = ("tune", "eval", "holdout")
OUTPUT_GUESS = 20_000  # output tokens per call, reasoning included. Only used by --dry-run.
HITS = ("pair_hit@1", "pair_hit@3", "single_hit@3")
RETRIEVAL = ("retrievable", "single_retrievable")
USAGE = ("input_tokens", "cached_tokens", "output_tokens")


def score(combinations: list[dict], truth: tuple[str, str]) -> dict:
    """Hits over the ranked list after dropping combinations that cite a later-filed ref
    or a ref that was not in the text sent to the model (only possible in condition B)."""
    kept = [c for c in combinations if not c["date_violation"] and c.get("in_context", True)]
    pairs = [{c["ref_a"], c["ref_b"]} for c in kept]
    refs = set(truth)
    return {
        "pair_hit@1": int(refs in pairs[:1]),
        "pair_hit@3": int(refs in pairs[:3]),
        "single_hit@3": int(any(refs & p for p in pairs[:3])),
        "n_combinations": len(kept),
        "n_verified": sum(c["verified"] for c in kept),
        "date_violations": sum(c["date_violation"] for c in combinations),
        "out_of_context": sum(not c.get("in_context", True) for c in combinations),
    }


def metrics(records: list[dict], condition: str) -> dict:
    """Rates over every application in the run. Failed calls count as misses."""
    n = len(records)
    combos = sum(r["n_combinations"] for r in records)
    keys = HITS + (RETRIEVAL if condition == "B" else ())
    return {
        "applications": n,
        "errors": sum("error" in r for r in records),
        **{k: round(sum(r[k] for r in records) / n, 4) for k in keys},
        "verified_rate": round(sum(r["n_verified"] for r in records) / combos, 4)
        if combos
        else None,
        "date_violations": sum(r["date_violations"] for r in records),
        "out_of_context": sum(r.get("out_of_context", 0) for r in records),
        **{k: sum(r.get("usage", {}).get(k, 0) for r in records) for k in USAGE},
        "cost_usd": round(sum(r.get("cost_usd", 0) for r in records), 4),
    }


def estimate_cost(condition: str, tokens: list[int], corpus_tokens: int) -> str:
    """A reuses the cached corpus prefix after its first call. Each B prompt is different."""
    cached = corpus_tokens * (len(tokens) - 1) if condition == "A" else 0
    cold = sum(tokens) - cached
    inputs = (cold * PRICE["input"] + cached * PRICE["cached"]) / 1e6
    output = len(tokens) * OUTPUT_GUESS * PRICE["output"] / 1e6
    return (
        f"{len(tokens)} calls, ~{sum(tokens):,} input tokens of which ~{cached:,} cached: "
        f"input ~${inputs:.2f} + output ~${output:.2f} (assuming {OUTPUT_GUESS:,} tokens/call) "
        f"= ~${inputs + output:.2f}. Archived responses replay for free."
    )


def subset(patents: list, keep: set[str], size: int) -> list:
    """`size` patents: the ones in `keep`, then the rest in a fixed order unrelated to content
    (SHA-256 of the patent number). Used to step the request size up before a full-size run."""
    order = sorted(patents, key=lambda p: hashlib.sha256(p.pn.encode()).hexdigest())
    chosen = [p for p in patents if p.pn in keep]
    chosen += [p for p in order if p.pn not in keep][: max(0, size - len(chosen))]
    return chosen


def evaluate(
    split: str,
    condition: str,
    *,
    effort: str = "high",
    limit: int = 0,
    dry_run: bool = False,
    shard: tuple[int, int] = (0, 1),
    corpus_limit: int = 0,
) -> dict | None:
    if not dry_run:
        require("SUBQ_API_KEY")
    patents = load_corpus()
    rows = [r for r in load_truth() if r.split == split][: limit or None]
    rows = rows[shard[0] :: shard[1]]
    if not rows:
        raise SystemExit(f"No truth rows in split {split}")
    tag = ""
    if shard[1] > 1:
        tag += f".shard{shard[0]}of{shard[1]}"
    if corpus_limit:
        patents = subset(patents, {ref for r in rows for ref in r.refs}, corpus_limit)
        tag += f".n{len(patents)}"
    # Each tagged run packs into its own directory so parallel processes never share a file.
    corpus_text, manifest = pack(patents, Path(f"runs/pack{tag}"))
    by_pn = {p.pn: p for p in patents}
    filed = {p.pn: p.filing_date for p in patents}
    apps = {a.app_id: a for a in load_applications()}
    print(
        f"Corpus: {manifest['n_patents']} patents, ~{manifest['token_estimate']:,} tokens, "
        f"SHA-256 {manifest['sha256'][:16]}. Condition {condition}, {split}, {len(rows)} apps.",
        flush=True,
    )
    if condition == "B":
        ordered = [by_pn[pn] for pn in manifest["patent_order"]]
        embedder = retriever.load_embedder()
        vectors = retriever.corpus_vectors(ordered, manifest["sha256"], embedder)
    full = sources(corpus_text) if condition == "A" and not dry_run else None
    records, tokens = [], []
    for row in rows:
        app = apps[row.app_id]
        number, claim = app.claim1
        record = {
            "app_id": app.app_id,
            "publication": app.publication,
            "title": app.title,
            "filing_date": app.filing_date,
            "claim_number": number,
            "claim": claim,
            "truth": list(row.refs),
            "mail_dt": row.mail_dt,
        }
        if condition == "A":
            text, key = corpus_text, f"artpair-{manifest['sha256'][:16]}"
        else:
            pns, queries = retriever.retrieve(app, ordered, vectors, embedder)
            text = pack_subset(by_pn[pn] for pn in pns)
            key = f"artpair-B-{hashlib.sha256(text.encode()).hexdigest()[:16]}"
            record.update(
                queries=queries,
                retrieved=pns,
                retrievable=int(set(row.refs) <= set(pns)),
                single_retrievable=int(bool(set(row.refs) & set(pns))),
            )
        records.append(record)
        if dry_run:
            payload, count = build(app, text, cache_key=key, effort=effort)
            tokens.append(count)
            line = f"{row.app_id} claim {number}: ~{count:,} tokens, {len(payload) / 2**20:.1f} MiB"
            if condition == "B":
                line += f", truth refs retrieved {len(set(row.refs) & set(pns))}/2"
            print(line)
            continue
        try:
            result = audit(app, text, cache_key=key, condition=condition, effort=effort)
        except (RuntimeError, ValueError) as exc:
            logging.getLogger(__name__).error("Skipping %s %s: %s", condition, app.app_id, exc)
            record.update(error=str(exc), **score([], row.refs))
            continue
        combos = verify(
            result["answer"]["combinations"], full or sources(text), filed, app.filing_date
        )
        record.update(
            claim1_elements=result["answer"]["claim1_elements"],
            combinations=combos,
            usage=result["usage"],
            cost_usd=round(cost(result["usage"]), 6),
            seconds=result["seconds"],
            run=result["run"],
            **score(combos, row.refs),
        )
    if dry_run:
        if condition == "B":
            n = len(records)
            both = sum(r["retrievable"] for r in records)
            one = sum(r["single_retrievable"] for r in records)
            print(f"Both truth refs in the 40: {both}/{n}; at least one: {one}/{n}")
        print(estimate_cost(condition, tokens, manifest["token_estimate"]))
        return None
    data = {
        "split": split,
        "condition": condition,
        "model": MODEL,
        "effort": effort,
        "corpus_sha256": manifest["sha256"],
        "corpus_token_estimate": manifest["token_estimate"],
        "metrics": metrics(records, condition),
        "apps": records,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{condition}-{split}{tag}.json"
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if not tag:
        write_summary()
    print(json.dumps(data["metrics"], indent=1))
    if data["metrics"]["errors"]:
        print(
            f"WARNING: {data['metrics']['errors']} failed calls counted as misses. Rerun to retry."
        )
    print(f"Wrote {path}")
    return data


def rescore(split: str, condition: str) -> None:
    """Re-run verify and score over an existing runs/eval file, without calling the model.

    Use after a verifier or scoring change. The archived model answers are not touched.
    """
    path = OUT / f"{condition}-{split}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    patents = load_corpus()
    corpus_text, _ = pack(patents)
    by_pn = {p.pn: p for p in patents}
    filed = {p.pn: p.filing_date for p in patents}
    full = sources(corpus_text)
    for record in data["apps"]:
        if "combinations" not in record:
            continue
        sent = full if condition == "A" else sources(pack_subset(by_pn[pn] for pn in record["retrieved"]))
        combos = verify(record["combinations"], sent, filed, record["filing_date"])
        record.update(combinations=combos, **score(combos, tuple(record["truth"])))
    data["metrics"] = metrics(data["apps"], condition)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    write_summary()
    print(json.dumps(data["metrics"], indent=1))


def _frac(data: dict, key: str) -> str:
    n = len(data["apps"])
    k = sum(a[key] for a in data["apps"])
    return f"{k}/{n} ({k / n:.0%})" if n else "-"


def _verified(data: dict) -> str:
    combos = sum(a["n_combinations"] for a in data["apps"])
    ok = sum(a["n_verified"] for a in data["apps"])
    return f"{ok}/{combos} ({ok / combos:.0%})" if combos else "-"


def _cost(data: dict) -> str:
    total, n = data["metrics"]["cost_usd"], len(data["apps"])
    return f"${total:.2f} (${total / n:.3f}/app)" if n else "-"


ROWS = (
    ("Applications", lambda d: str(len(d["apps"]))),
    ("Failed calls (scored as misses)", lambda d: str(d["metrics"]["errors"])),
    ("pair_hit@1", lambda d: _frac(d, "pair_hit@1")),
    ("pair_hit@3", lambda d: _frac(d, "pair_hit@3")),
    ("single_hit@3", lambda d: _frac(d, "single_hit@3")),
    (
        "Both truth refs in context",
        lambda d: _frac(d, "retrievable") if d["condition"] == "B" else "all",
    ),
    (
        "At least one truth ref in context",
        lambda d: _frac(d, "single_retrievable") if d["condition"] == "B" else "all",
    ),
    ("verified_rate (combinations)", _verified),
    ("date_violations (dropped)", lambda d: str(d["metrics"]["date_violations"])),
    (
        "Input tokens (cached)",
        lambda d: f"{d['metrics']['input_tokens']:,} ({d['metrics']['cached_tokens']:,})",
    ),
    ("Output tokens", lambda d: f"{d['metrics']['output_tokens']:,}"),
    ("Cost", _cost),
    ("Effort", lambda d: d["effort"]),
)


def write_summary() -> Path:
    """Side-by-side A vs B table per split from runs/eval/*.json."""
    results = {}
    # Only whole runs. Shard and size-step files (A-eval.shard0of2.json, A-eval.n309.json) are
    # partial and would overwrite the real row.
    for path in (OUT / f"{c}-{s}.json" for s in SPLITS for c in "AB"):
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        results[data["split"], data["condition"]] = data
    lines = [
        "# ArtPair results",
        "",
        "Generated by `python -m obf.eval` from `runs/eval/*.json`. A pair hit is an unordered",
        "match with the examiner's two references among the top-ranked combinations, after",
        "dropping combinations that cite a reference filed after the application. Hits do not",
        "require verified quotes; verified_rate reports quote grounding separately.",
    ]
    for split in SPLITS:
        if not any((split, c) in results for c in "AB"):
            continue
        lines += [
            "",
            f"## {split}",
            "",
            "| Metric | A: whole corpus | B: top-40 retrieval |",
            "| --- | --- | --- |",
        ]
        for label, cell in ROWS:
            values = [cell(results[split, c]) if (split, c) in results else "-" for c in "AB"]
            lines.append(f"| {label} | {values[0]} | {values[1]} |")
    if not results:
        lines += ["", "No results yet."]
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "summary.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m obf.eval", description=__doc__.splitlines()[0])
    parser.add_argument("--split", choices=SPLITS)
    parser.add_argument("--condition", choices=("A", "B"))
    parser.add_argument("--effort", choices=EFFORTS, default="high")
    parser.add_argument("--limit", type=int, default=0, help="first N applications of the split")
    parser.add_argument(
        "--dry-run", action="store_true", help="build prompts, estimate cost, no API"
    )
    parser.add_argument(
        "--shard", default="0/1", help="i/n: run every n-th application starting at i (parallel runs)"
    )
    parser.add_argument(
        "--corpus-limit", type=int, default=0, help="use only N patents, to step request size up"
    )
    parser.add_argument("--summary", action="store_true", help="only rewrite runs/eval/summary.md")
    parser.add_argument(
        "--rescore", action="store_true", help="re-verify and re-score an existing run, no API"
    )
    args = parser.parse_args(argv)
    if args.summary:
        print(write_summary().read_text(encoding="utf-8"))
        return
    if not (args.split and args.condition):
        parser.error("--split and --condition are required")
    logging.basicConfig(format="%(levelname)s %(message)s")
    if args.rescore:
        rescore(args.split, args.condition)
        return
    index, _, count = args.shard.partition("/")
    shard = (int(index), int(count or 1))
    if not 0 <= shard[0] < shard[1]:
        parser.error("--shard must be i/n with 0 <= i < n")
    evaluate(
        args.split,
        args.condition,
        effort=args.effort,
        limit=args.limit,
        dry_run=args.dry_run,
        shard=shard,
        corpus_limit=args.corpus_limit,
    )


if __name__ == "__main__":
    main()
