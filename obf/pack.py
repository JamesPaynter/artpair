"""Pack patents into one deterministic text, the stable prefix of every Savant prompt."""

import hashlib
import json
import re
from collections.abc import Iterable
from pathlib import Path

from obf import Patent
from obf.ingest import load_corpus

OUT = Path("runs/pack")
HEADER = re.compile(r"(?m)^=== US(\d+) ")
TRUNCATED = "[claims truncated]"


def iso(date: str) -> str:
    return f"{date[:4]}-{date[4:6]}-{date[6:8]}"


def flat(text: str) -> str:
    return " ".join(text.split())


def estimate(text: str) -> int:
    """Tokens at four UTF-8 bytes per token."""
    return (len(text.encode("utf-8")) + 3) // 4


def block(p: Patent) -> str:
    claims = [flat(c) for c in p.claims]
    tail = []
    if claims and claims[-1].endswith(TRUNCATED):
        claims[-1] = claims[-1].removesuffix(TRUNCATED).rstrip()
        tail = [TRUNCATED]
    header = (
        f"=== US{p.pn} {p.kind} | filed {iso(p.filing_date)} | granted {iso(p.grant_date)}"
        f" | CPC {', '.join(p.cpc[:3])} ==="
    )
    lines = [
        header,
        f"TITLE: {flat(p.title)}",
        f"ABSTRACT: {flat(p.abstract)}",
        "CLAIMS:",
        *(c for c in claims if c),
        *tail,
        "DESCRIPTION (first 1,000 characters):",
        *(flat(line) for line in p.description_head.splitlines() if line.strip()),
    ]
    return "\n".join(lines) + "\n"


def pack_subset(patents: Iterable[Patent]) -> str:
    """Blocks in patent-number order, so any subset uses the full corpus's exact format."""
    return "\n".join(block(p) for p in sorted(patents, key=lambda p: int(p.pn)))


def blocks(text: str) -> dict[str, str]:
    """Split packed text back into {patent number: block}."""
    starts = [m.start() for m in HEADER.finditer(text)] + [len(text)]
    return {HEADER.match(text, a)[1]: text[a:b] for a, b in zip(starts, starts[1:], strict=False)}


def pack(patents: list[Patent], out: Path = OUT) -> tuple[str, dict]:
    """Write corpus.txt and manifest.json. Same patents, same bytes, same SHA-256."""
    text = pack_subset(patents)
    data = text.encode("utf-8")
    manifest = {
        "n_patents": len(patents),
        "chars": len(text),
        "bytes": len(data),
        "token_estimate": estimate(text),
        "sha256": hashlib.sha256(data).hexdigest(),
        "patent_order": sorted((p.pn for p in patents), key=int),
    }
    if len(blocks(text)) != len(patents):
        raise ValueError("Packed blocks do not round-trip")
    out.mkdir(parents=True, exist_ok=True)
    (out / "corpus.txt").write_bytes(data)
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    return text, manifest


if __name__ == "__main__":
    _, manifest = pack(load_corpus())
    print(
        f"{manifest['n_patents']} patents, {manifest['chars']:,} chars,"
        f" ~{manifest['token_estimate']:,} tokens, SHA-256 {manifest['sha256']}"
        f" -> {OUT / 'corpus.txt'}"
    )
