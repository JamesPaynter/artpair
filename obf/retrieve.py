"""Condition B: a local embedding retriever picks the 40 patents Savant gets to see."""

import json
import re
from pathlib import Path

import numpy as np

from obf import Application, Patent
from obf.pack import flat

MODEL = "BAAI/bge-small-en-v1.5"
CACHE = Path("runs/retrieve")
TOP = 40
PER_QUERY = 20


def load_embedder() -> object:
    """fastembed TextEmbedding on CPU, imported lazily so tests and condition A never need it."""
    try:
        from fastembed import TextEmbedding
    except ImportError:
        raise SystemExit("Condition B needs fastembed: pip install fastembed") from None
    try:
        return TextEmbedding(MODEL)
    except Exception as exc:  # usually a failed model download
        raise SystemExit(f"Could not load {MODEL} with fastembed: {exc}") from None


def embed(embedder: object, texts: list[str]) -> np.ndarray:
    vectors = np.array(list(embedder.embed(texts)), dtype=np.float32)
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def index_text(p: Patent) -> str:
    return f"{flat(p.title)}\n{flat(p.abstract)}\n{flat(' '.join(p.claims))[:1500]}"


def corpus_vectors(patents: list[Patent], sha256: str, embedder: object) -> np.ndarray:
    """One vector per patent, in the given order, cached under the corpus SHA-256."""
    npy, meta = CACHE / "corpus_emb.npy", CACHE / "corpus_emb.json"
    key = {"sha256": sha256, "model": MODEL, "n": len(patents)}
    if npy.exists() and meta.exists() and json.loads(meta.read_text()) == key:
        return np.load(npy)
    vectors = embed(embedder, [index_text(p) for p in patents])
    CACHE.mkdir(parents=True, exist_ok=True)
    np.save(npy, vectors)
    meta.write_text(json.dumps(key) + "\n")
    return vectors


def elements(claim: str) -> list[str]:
    """Deterministic claim split on semicolons, line breaks, 'comprising:' and 'wherein'."""
    body = re.sub(r"^\s*\d+\s*\.\s*", "", claim)
    parts = re.split(r";|\n|(?<=comprising:)|(?=\bwherein\b)", body, flags=re.IGNORECASE)
    found = []
    for part in parts:
        part = re.sub(r"^(?:and|or)\s+", "", flat(part).strip(" ,.;:"), flags=re.IGNORECASE)
        if len(part.split()) >= 3 and part not in found:
            found.append(part)
    return found


def retrieve(
    app: Application, patents: list[Patent], vectors: np.ndarray, embedder: object
) -> tuple[list[str], list[str]]:
    """Top-40 patent numbers and the queries used: each claim element plus the whole claim.

    The union of each query's top 20 is ranked by best cosine over all queries. If the union
    has fewer than 40, the next best by the same score fill it. Ties follow corpus order.
    """
    _, claim = app.claim1
    whole = flat(re.sub(r"^\s*\d+\s*\.\s*", "", claim)).strip(" ,.;:")
    queries = [q for q in elements(claim) if q != whole] + [whole]
    scores = embed(embedder, queries) @ vectors.T
    union = np.zeros(len(patents), dtype=bool)
    union[np.argsort(-scores, axis=1, kind="stable")[:, :PER_QUERY].ravel()] = True
    best = scores.max(axis=0)
    order = np.lexsort((np.arange(len(patents)), -best, ~union))[:TOP]
    return [patents[i].pn for i in order], queries
