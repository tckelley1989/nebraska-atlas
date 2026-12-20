"""The ledger statement: the Fiscal Office's General Fund status for the current year, as one column of lines.

Every line is read from the status the front page already uses (Overview.budget_page()). The statement
adds up: beginning balance + net receipts - transfers out + Cash Reserve transfers - appropriations is the
ending balance, and the ending balance less the 3% minimum reserve is the gap. check() fails the build if
the printed lines stop reconciling, so the page can never show a sum that doesn't add.
"""

from __future__ import annotations

import re

TOLERANCE = 0.2   # $M: the status sheet prints rounded lines, so their sum can miss the printed total by a rounding step


def money(s: str) -> float:
    """'$6,805.0M' or '−$1,754.2M' to millions."""
    neg = s.strip().startswith(("−", "-"))
    v = float(re.sub(r"[^0-9.]", "", s))
    if s.strip().endswith("B"):
        v *= 1000
    return -v if neg else v


def _row(lines, group, label_start):
    for g in lines:
        if g["name"] == group:
            for r in g["rows"]:
                if r["label"].lower().startswith(label_start.lower()):
                    return r["cells"][0]
    raise KeyError(f"{group}: {label_start}")


def _plain(s: str) -> str:
    """A cell printed with its own sign, shown without it: the statement's operator carries the sign."""
    return s.lstrip("−-")


def build(B: dict) -> dict:
    """Lines for the statement from Overview.budget_page()."""
    begin = next(g["totals"][0] for g in B["lines"] if g["name"] == "Opening balance")
    receipts = _row(B["lines"], "Revenues and transfers", "Net Receipts")
    out = _row(B["lines"], "Revenues and transfers", "General Fund transfers-out")
    crf = _row(B["lines"], "Revenues and transfers", "Cash Reserve transfers")
    approps = next(c["now"] for c in B["compare"] if c["label"].startswith("Appropriations under current law"))
    fy = B["fy"]                       # e.g. FY2026-27
    y0 = int(fy[2:6])
    lines = [
        dict(op="", key="begin", label="Beginning balance", sub=f"Unobligated, July 1, {y0}", v=begin, href="budget.html"),
        dict(op="+", key="revenue", label="Net receipts", sub=f"Taxes and other receipts, {fy} forecast", v=receipts, href="revenue.html"),
        dict(op="−", key="transfers", label="Transfers out", sub="Moved by law to other funds", v=_plain(out), href="transfers.html"),
        dict(op="+", key="transfers", label="Transfers in", sub="From the Cash Reserve", v=crf, href="transfers.html"),
        dict(op="−", key="appropriations", label="Appropriations", sub="Under current law", v=approps, href="spending.html"),
        dict(op="=", key="end", label="Ending balance", sub=f"June 30, {y0 + 1}", v=B["end"], href="budget.html", strong=True),
        dict(op="−", key="reserve", label="3% minimum reserve", sub="Required by Neb. Rev. Stat. 81-125.01", v=B["reserve"], href="budget.html"),
    ]
    result = dict(label="Short of the minimum", v=B["short_law"])
    check(lines, result)
    return dict(fy=fy, as_of=B["as_of"], lines=lines, result=result)


def check(lines, result):
    vals = {l["label"]: money(l["v"]) for l in lines}
    end = (vals["Beginning balance"] + vals["Net receipts"] - vals["Transfers out"] + vals["Transfers in"]
           - vals["Appropriations"])
    if abs(end - vals["Ending balance"]) > TOLERANCE:
        raise ValueError(f"Statement doesn't add up: lines give {end:.1f}M, status prints {vals['Ending balance']:.1f}M")
    gap = vals["Ending balance"] - vals["3% minimum reserve"]
    if abs(gap - money(result["v"])) > TOLERANCE:
        raise ValueError(f"Gap doesn't add up: {gap:.1f}M against printed {result['v']}")
