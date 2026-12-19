"""ArtPair. Run commands from the project directory."""

import hashlib
import json
import logging
import os
import random
import re
import time
from dataclasses import dataclass
from pathlib import Path

import httpx

CANCELLED = re.compile(r"\d+\s*\.\s*\(?\s*cancell?ed\s*\)?\s*\.?", re.IGNORECASE)


@dataclass(frozen=True)
class Patent:
    pn: str
    kind: str
    grant_date: str
    filing_date: str
    title: str
    abstract: str
    claims: tuple[str, ...]
    description_head: str
    cpc: tuple[str, ...]
    examiner_cited: bool


@dataclass(frozen=True)
class Application:
    app_id: str
    publication: str
    application_number: str
    title: str
    abstract: str
    claims: tuple[str, ...]
    description_head: str
    split: str
    filing_date: str

    @property
    def claim1(self) -> tuple[str, str]:
        """The first pending claim as (number, text). Published claim 1 is sometimes cancelled."""
        for claim in self.claims:
            if not CANCELLED.fullmatch(claim.strip()):
                number = re.match(r"\s*(\d+)\s*\.", claim)
                return (number[1] if number else "1"), claim
        raise ValueError(f"No pending claim in {self.app_id}")


@dataclass(frozen=True)
class TruthRecord:
    app_id: str
    publication: str
    mail_dt: str
    ifw_number: str
    filing_date: str
    refs: tuple[str, str]
    split: str


def require(name: str) -> str:
    key = os.environ.get(name, "").strip()
    if not key:
        raise SystemExit(f"Set {name} in the environment")
    return key


def _completed(path: Path) -> bool:
    if not path.exists():
        return False
    saved = json.loads(path.read_text(encoding="utf-8"))
    return 200 <= saved["status"] < 300 and "response.completed" in saved["body"]


RATE_WAITS = 60  # a 429 is a place in a queue, not a failure: wait and resend this many times


def _rate_wait(body: str) -> float:
    """Seconds a rate-limit message asks for, plus a spread so parallel runs do not collide."""
    asked = re.search(r"try again in (\d+(?:\.\d+)?)\s*s", body)
    return (float(asked[1]) if asked else 30.0) + random.uniform(1.0, 8.0)


def _send(url: str, headers: dict, payload: bytes, part: Path, timeout: httpx.Timeout) -> dict | None:
    """One streamed POST into `part`. None when the connection dropped."""
    start = time.monotonic()
    try:
        with (
            httpx.stream(
                "POST",
                url,
                content=payload,
                headers={**headers, "Content-Type": "application/json"},
                timeout=timeout,
            ) as res,
            part.open("wb") as out,
        ):
            for chunk in res.iter_bytes():
                out.write(chunk)
    except httpx.TransportError as exc:
        logging.getLogger(__name__).warning(
            "%s from %s, partial body in %s", type(exc).__name__, url, part
        )
        return None
    return {
        "status": res.status_code,
        "seconds": round(time.monotonic() - start, 3),
        "body": part.read_bytes().decode("utf-8", errors="replace"),
    }


def post(url: str, headers: dict, payload: bytes, *, label: str, timeout: httpx.Timeout) -> Path:
    """Stream one Responses API request into runs/<label>-<hash>[-retry]/response.json.

    The hash covers the URL and payload, never credentials, so an identical request replays
    its archive at no cost. A 429 waits for the time the API asks and resends, up to RATE_WAITS
    times, without using up an attempt: under a tokens-per-minute limit, parallel runs take
    turns. A 5xx, dropped connection or stream without response.completed is retried once.
    After two archived failures, delete both directories to try again. Other 4xx responses
    stop the run and are kept as rejected.json, outside the retry budget.
    """
    digest = hashlib.sha256(url.encode() + b"\n" + payload).hexdigest()[:16]
    run = Path("runs") / f"{label}-{digest}"
    attempts = (run, run.with_name(run.name + "-retry"))
    for attempt in attempts:
        if _completed(attempt / "response.json"):
            return attempt / "response.json"
    log = logging.getLogger(__name__)
    for attempt in attempts:
        path = attempt / "response.json"
        if path.exists():
            continue  # an archived failure
        attempt.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".part")
        saved = _send(url, headers, payload, part, timeout)
        waits = 0
        while saved and saved["status"] == 429 and waits < RATE_WAITS:
            pause = _rate_wait(saved["body"])
            log.warning("Rate limited, resending %s in %.0f s", label, pause)
            time.sleep(pause)
            waits += 1
            saved = _send(url, headers, payload, part, timeout)
        if saved is None:
            continue
        part.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
        if 400 <= saved["status"] < 500 and saved["status"] != 429:
            part.replace(attempt / "rejected.json")
            raise SystemExit(f"HTTP {saved['status']} from {url}: {saved['body'][:500]}")
        part.replace(path)
        if _completed(path):
            return path
        log.warning(
            "HTTP %s without response.completed from %s, saved %s", saved["status"], url, path
        )
    raise RuntimeError(f"Two failed attempts. See {run}*")
