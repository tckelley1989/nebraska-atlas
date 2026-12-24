"""Latest: dated updates for the front page, kept by hand in registry/updates.csv (edit in Excel).

Each row is a fact with its date, the section it belongs to and the page it links to. Newest first.
"""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

from . import art

FILE = Path(__file__).resolve().parents[2] / "registry" / "updates.csv"
SECTIONS = {"budget": "Budget", "revenue": "Revenue", "appropriations": "Spending · Appropriations",
            "transfers": "Spending · Transfers", "session": "The Legislature"}
ART = {"budget": "budget", "revenue": "revenue", "appropriations": "spending", "transfers": "transfers", "session": "session"}


def load(n: int = 3, extra: list[dict] | None = None) -> list[dict]:
    """extra: rows built from the data (each budget stage as it is published), in the same columns."""
    with open(FILE, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f)) + list(extra or [])
    for r in rows:
        if r["section"] not in SECTIONS:
            raise ValueError(f"updates.csv: unknown section {r['section']!r}")
    rows.sort(key=lambda r: r["date"], reverse=True)
    out = []
    for i, r in enumerate(rows[:n]):
        d = date.fromisoformat(r["date"])
        out.append(dict(date=d.strftime("%b %-d"), year=d.year, tag=SECTIONS[r["section"]], headline=r["headline"],
                        summary=r["summary"], href=r["href"], art=art.svg(ART[r["section"]]) if i == 0 else ""))
    return out
