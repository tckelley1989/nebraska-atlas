"""The Legislature: the latest session's bills, from the pipeline's bill files.

Reads bills.csv and bill_actions.csv from the bundle. Everything on the page is counted or quoted
from them; nothing is summed across bills' fiscal notes. A fiscal note prices one bill as drafted
when the note was written, the budget bills' notes do not net like other bills', and many notes say
SEE BELOW in place of an amount, so a sum of notes is not the session's cost. The Fiscal Office's
General Fund status (the front page) carries the official tally of enacted legislation.
"""

from __future__ import annotations

import csv
import json
import re

from .ledger import BUNDLE, short

FILES = ("bills.csv", "bill_actions.csv")
# stage in bills.csv -> (group shown on the page, order)
GROUPS = [
    ("Became law", ("signed", "law without signature", "veto overridden")),
    ("Vetoed", ("vetoed",)),
    ("Passed, with the Governor", ("passed",)),
    ("On Final Reading", ("final reading",)),
    ("On Select File", ("select file",)),
    ("On General File", ("general file",)),
    ("In committee", ("committee",)),
    ("Introduced", ("introduced",)),
    ("Indefinitely postponed", ("dead",)),
]
LAW = GROUPS[0][1]
# Actions that move a bill from one stage to the next, for the latest actions list.
MOVES = re.compile(r"^(Approved by Governor|Returned by Governor|Becomes law|Passed on Final Reading|Placed on |"
                   r"Advanced to |Referred to |Indefinitely postponed|Failed to become law|Passed notwithstanding|"
                   r"Became law notwithstanding)")
SESSION_NAME = {1: "First Session", 2: "Second Session"}


def available() -> bool:
    return all((BUNDLE / n).exists() for n in FILES)


def _read(name):
    with open(BUNDLE / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def brief(title: str, limit: int = 140) -> str:
    """A bill's title, cut at a word before limit characters with an ellipsis when longer."""
    if len(title) <= limit:
        return title
    return title[:limit].rsplit(" ", 1)[0].rstrip(",;") + "…"


def date_text(iso: str) -> str:
    y, m, d = (int(x) for x in iso.split("-"))
    months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
              "November", "December"]
    return f"{months[m - 1]} {d}, {y}"


def bill_url(bill: str, legislature: str) -> str:
    return f"https://nebraskalegislature.gov/bills/search_by_number.php?DocumentNumber={bill}&Legislature={legislature}"


def signed(x: float) -> str:
    """+$18.4M helps the General Fund balance, −$4.0M costs it."""
    return ("+" if x > 0 else "") + short(x)


def group_of(stage: str) -> str:
    return next((g for g, stages in GROUPS if stage in stages), "Introduced")


def page() -> dict:
    bills = _read("bills.csv")
    actions = _read("bill_actions.csv")
    leg = max(int(b["legislature"]) for b in bills)
    bills = [b for b in bills if int(b["legislature"]) == leg]
    actions = [a for a in actions if int(a["legislature"]) == leg]
    year = max(int(a["date"][:4]) for a in actions)
    session = 1 if year % 2 else 2
    days = sorted({a["date"] for a in actions if a["date"].startswith(str(year))})
    in_session = {a["bill"] for a in actions if a["date"].startswith(str(year))}
    bills = [b for b in bills if b["bill"] in in_session]
    fy = f"FY{year}-{(year + 1) % 100:02d}"
    col = f"gf_net_{fy}"

    counts = {g: 0 for g, _ in GROUPS}
    for b in bills:
        counts[group_of(b["stage"])] += 1
    groups = [{"name": g, "n": counts[g], "w": round(100 * counts[g] / max(counts.values()), 1)}
              for g, _ in GROUPS if counts[g]]
    new = sum(1 for b in bills if b["introduced"].startswith(str(year)))
    law = counts["Became law"]
    vetoed = counts["Vetoed"]

    def effect(b):
        v = b.get(col, "")
        if v not in ("", None):
            return float(v)
        return None

    enacted = [b for b in bills if b["stage"] in LAW]
    priced = sorted((b for b in enacted if effect(b) is not None and effect(b) != 0), key=lambda b: -abs(effect(b)))
    largest = [{"bill": b["bill"], "url": bill_url(b["bill"], b["legislature"]), "title": brief(b["title"], 110),
                "full": b["title"], "introducer": b["introducer"] + (f" (at the request of the {b['at_request_of']})"
                                                                     if b["at_request_of"] else ""),
                "effect": signed(effect(b)), "tone": "up" if effect(b) > 0 else "down",
                "note": date_text(b["fiscal_note_submitted"][:10]) if b["fiscal_note_submitted"] else ""}
               for b in priced[:15]]
    words = sum(1 for b in enacted if effect(b) is None and b["fiscal_note"])
    no_note = sum(1 for b in enacted if not b["fiscal_note"])
    zero = sum(1 for b in enacted if effect(b) == 0)

    last = days[-1] if days else ""
    on_last = [a for a in actions if a["date"] == last and MOVES.match(a["description"])]
    # At the end of a session the Legislature postpones every bill still pending in one motion: count those.
    postponed = sum(1 for a in on_last if a["description"].startswith("Indefinitely postponed"))
    latest = [{"bill": a["bill"], "url": bill_url(a["bill"], str(leg)), "what": a["description"], "date": a["date"]}
              for a in on_last if not a["description"].startswith("Indefinitely postponed")]
    latest.sort(key=lambda x: (int(re.sub(r"\D", "", x["bill"])), x["bill"]))

    finder = [{"b": b["bill"], "t": brief(b["title"]), "i": b["introducer"], "s": group_of(b["stage"]),
               "e": signed(effect(b)) if effect(b) is not None else "See note" if b["fiscal_note"] else "No note", "u": bill_url(b["bill"], b["legislature"]),
               "d": b["last_action_date"]} for b in bills]
    finder.sort(key=lambda x: (int(re.sub(r"\D", "", x["b"])), x["b"]))

    name = f"{ordinal(leg)} Legislature, {SESSION_NAME[session]}"
    span = (f"{date_text(days[0]).rsplit(',', 1)[0]} to {date_text(days[-1])}" if days[0][:4] == days[-1][:4]
            else f"{date_text(days[0])} to {date_text(days[-1])}")
    lead = (f"The {ordinal(leg)} Legislature's {SESSION_NAME[session].lower()} met from {span}. Senators introduced {new:,} bills and took up {len(bills) - new:,} more carried over "
            f"from {year - 1}. Of those, {law:,} became law" + (f" and the Governor vetoed {vetoed:,}." if vetoed else "."))
    return {"name": name, "year": year, "legislature": leg, "fy": fy, "lead": lead, "days": len(days),
            "first": date_text(days[0]), "last": date_text(days[-1]), "total": len(bills), "new": new, "law": law,
            "vetoed": vetoed, "groups": groups, "largest": largest, "words": words, "no_note": no_note, "zero": zero,
            "enacted": len(enacted), "latest": latest[:25], "latest_more": max(len(latest) - 25, 0),
            "latest_date": date_text(last) if last else "", "postponed": postponed, "finder": json.dumps(finder, separators=(",", ":"))}
