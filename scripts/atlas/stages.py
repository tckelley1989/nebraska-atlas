"""A session's budget, stage by stage: current law, the Governor's proposal, the Appropriations Committee and the
budget as enacted.

Reads two bundle files the pipeline builds from the Fiscal Office's status sheets and stage reports and the
Governor's budget books (every figure reread from its source page there):
  ledger_budget_stages.csv   one row per session, stage, source document and fiscal year
  ledger_stage_agencies.csv  the General Fund by agency, for each session, stage and fiscal year

A stage can have several documents. The page shows each stage's latest. Nothing is shown for a stage that has no
document yet: the next stage is named, with its legal due date where the law sets one.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from datetime import date
from pathlib import Path

from .fmt import MINUS

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / "data" / "bundle"
FILES = ("ledger_budget_stages.csv", "ledger_stage_agencies.csv")
DOWNLOADS = {
    "ledger_budget_stages.csv": "Each session's General Fund status at each budget stage (current law, the Governor's proposal, the Appropriations Committee, enacted), with the document, date and page each figure is printed on.",
    "ledger_stage_agencies.csv": "General Fund appropriations by agency at each budget stage: this year's appropriation, agency requests, the Governor's proposal and the Fiscal Office's committee and enacted reports.",
}

# The order a session moves in, and how the page names each stage. Short names fit the chart's rows at 390px.
ORDER = ["current_law", "governor", "committee_preliminary", "committee_recommendation", "general_file",
         "final_reading", "passed", "after_vetoes"]
NAMES = {"current_law": "Current law", "governor": "Governor's proposal",
         "committee_preliminary": "Committee, preliminary", "committee_recommendation": "Committee recommendation",
         "general_file": "After first-round debate", "final_reading": "On final reading", "passed": "As passed",
         "after_vetoes": "Enacted"}
SOURCES = {"lfo_sheet": "Legislative Fiscal Office status", "governor": "Governor's budget",
           "lfo_report": "Legislative Fiscal Office report"}
TOL = 0.5   # $M: lines are added from whole dollars, so this only catches a real miss


def available() -> bool:
    return all((BUNDLE / n).exists() for n in FILES)


def downloads():
    return {n: d for n, d in DOWNLOADS.items() if (BUNDLE / n).exists()}


def _read(name):
    with open(BUNDLE / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _f(x):
    return float(x) / 1e6 if x not in ("", None) else None


def m1(x):
    return "—" if x is None else (MINUS if round(x, 1) < 0 else "") + f"${abs(x):,.1f}M"


def plain(x):
    return f"${abs(x):,.1f}M"


def fy(y):
    return f"FY{y}-{(y + 1) % 100:02d}"


def when(iso, source):
    """Jan. 15, 2025 for a dated document; February 2025 for a report that prints only its month."""
    d = date.fromisoformat(iso)
    if source == "lfo_report":
        return d.strftime("%B %Y")
    return d.strftime("%B %-d, %Y")


class Stages:
    def __init__(self):
        self.rows = _read("ledger_budget_stages.csv")
        self.agencies = _read("ledger_stage_agencies.csv")

    def years(self, session):
        """The two years a session budgets. An odd-year session writes the next two-year budget; an even-year
        session adjusts the one in force."""
        y = session if session % 2 else session - 1
        return [fy(y), fy(y + 1)]

    def latest(self, session):
        """{stage: (document metadata, {fiscal year: measures})} for each stage's latest document."""
        docs = defaultdict(dict)
        meta = {}
        for r in self.rows:
            if int(r["session"]) != session:
                continue
            k = (r["stage"], r["document"])
            meta[k] = r
            docs[k][r["fiscal_year"]] = {m: _f(r[m]) for m in ("beginning_balance", "net_receipts", "net_revenues",
                                                                  "appropriations", "ending_balance", "minimum_reserve", "variance")}
        out = {}
        for (st, doc), vals in docs.items():
            if st not in ORDER:
                continue
            if st not in out or meta[(st, doc)]["as_of"] > out[st][0]["as_of"]:
                out[st] = (meta[(st, doc)], vals)
        return dict(sorted(out.items(), key=lambda kv: ORDER.index(kv[0])))

    def statement(self, vals, end):
        v = vals[end]
        if any(v.get(k) is None for k in ("beginning_balance", "net_receipts", "net_revenues", "appropriations",
                                          "ending_balance", "minimum_reserve", "variance")):
            return None          # an older report that leaves a line out: the stage shows its bar, not a statement
        other = v["net_revenues"] - v["net_receipts"]
        lines = [("Beginning balance", f"Unobligated, July 1, {end[2:6]}", "", v["beginning_balance"]),
                 ("Net receipts", "Forecast taxes and other receipts", "+", v["net_receipts"]),
                 ("Transfers and other", "Moved to or from other funds, net", "+" if other >= 0 else MINUS, other),
                 ("Appropriations", "General Fund", MINUS, v["appropriations"]),
                 ("Ending balance", f"June 30, {int(end[2:6]) + 1}", "=", v["ending_balance"]),
                 ("Minimum reserve", "Required by Neb. Rev. Stat. 81-125.01", MINUS, v["minimum_reserve"])]
        add = v["beginning_balance"] + v["net_revenues"] - v["appropriations"]
        if abs(add - v["ending_balance"]) > TOL or abs(v["ending_balance"] - v["minimum_reserve"] - v["variance"]) > TOL:
            raise ValueError(f"stage statement for {end} does not add up: {v}")
        return lines

    def session(self, session, law=None):
        """Everything a page needs to show one session's budget by stage. law: for the session ahead, the site's
        current-law figures {variance_law, variance_sheet, pending, as_of} from the ledger, which split the
        Fiscal Office's sheet into current law and pending requests."""
        fys = self.years(session)
        end = fys[1]
        got = self.latest(session)
        bars, cols = [], []
        for st, (m, vals) in got.items():
            if st == "current_law":
                if law:
                    bars.append(dict(name="Current law", src=f"Legislative Fiscal Office estimate, {law['as_of']}", v=law["variance_law"], cls="law"))
                    if law.get("pending"):
                        bars.append(dict(name="With pending requests", src=f"Adds {plain(law['pending'])} agencies requested", v=law["variance_sheet"], cls="pend"))
                continue
            if end not in vals or vals[end]["variance"] is None:
                continue
            v = vals[end]["variance"]
            src = f"{SOURCES[m['source']]}, {when(m['as_of'], m['source'])}"
            bars.append(dict(name=NAMES[st], src=src, v=v, cls="law" if v < 0 else "above"))
            cols.append(dict(stage=st, name=NAMES[st], src=src, page=m["page"], as_of=m["as_of"], lines=self.statement(vals, end), result=v,
                             approps=vals[end]["appropriations"]))
        # a diverging bar: shortfalls run left of zero, a balance above the reserve runs right
        neg = max([0.0] + [-b["v"] for b in bars])
        pos = max([0.0] + [b["v"] for b in bars])
        span = (neg + pos) or 1.0
        zero = round(100 * neg / span, 2)
        for b in bars:
            w = abs(b["v"]) / span * 100
            b.update(value=m1(b["v"]), left=round(zero - w if b["v"] < 0 else zero, 2), w=round(max(w, 0.4), 2),
                     word="short of" if b["v"] < 0 else "above")
        stmt = None
        full = [c for c in cols if c["lines"]]
        if full:
            names = [l[0] for l in full[0]["lines"]]
            stmt = dict(heads=[c["name"] for c in full], srcs=[c["src"] for c in full],
                        rows=[dict(label=n, sub=full[0]["lines"][i][1], strong=n == "Ending balance",
                                   cells=[(c["lines"][i][2] + " " if c["lines"][i][2] not in ("", "=") else "") + plain(c["lines"][i][3]) for c in full])
                              for i, n in enumerate(names)],
                        result=[dict(v=m1(c["result"]), down=c["result"] < 0) for c in full])
        newest = list(got)[-1] if got else None
        after = ORDER[ORDER.index(newest) + 1:] if newest else ORDER
        nxt = [NAMES[s] for s in after if s not in ("general_file", "final_reading", "passed")]
        return dict(session=session, fys=fys, end=end, bars=bars, zero=zero, stmt=stmt, agencies=self.agency_table(session, end, cols),
                    upcoming=nxt, newest=newest, newest_name=NAMES.get(newest), governor_due=self.governor_due(session) if "governor" not in got else None,
                    cols=cols)

    def governor_due(self, session):
        """Neb. Rev. Stat. 81-125: January 15 of an odd-numbered year (February 1 in a governor's first year in office,
        which is not the case for 2027)."""
        if session % 2 == 0 or session != 2027:
            return None
        return "January 15, 2027"

    def agency_table(self, session, end, stmt_cols=None, n=15):
        """The largest agencies at each stage that has an agency table, with the total of all agencies."""
        base_fy = fy(int(end[2:6]) - 2)          # this year's appropriation, the base the session starts from
        want = [("current_law", base_fy, f"{base_fy} appropriation"), ("agency_request", end, "Agency requests"),
                ("governor", end, "Governor's proposal"), ("committee_preliminary", end, "Committee, preliminary"),
                ("committee_recommendation", end, "Committee recommendation"), ("after_vetoes", end, "Enacted")]
        vals, names = defaultdict(dict), {}
        rows = [r for r in self.agencies if int(r["session"]) == session]
        last = {}                                  # each stage's latest document, as in the stage table
        for r in rows:
            last[r["stage"]] = max(last.get(r["stage"], ""), r["document"].split("/")[-1] + "|" + r["document"])
        for r in rows:
            if r["document"] != last[r["stage"]].split("|", 1)[1] or int(r["agency_no"]) == 0:   # 0 is a report's total row
                continue
            for st, f, _ in want:
                if r["stage"] == st and r["fiscal_year"] == f:
                    no = int(r["agency_no"])
                    vals[st][no] = vals[st].get(no, 0.0) + float(r["value"]) / 1e6
                    if r["source"] == "governor" or no not in names:
                        names[no] = r["agency"]
        cols = [(st, lab) for st, f, lab in want if vals[st]]
        if len(cols) < 2:
            return None
        key = cols[0][0]
        top = sorted(vals[key], key=lambda a: -vals[key][a])[:n]
        rows = [dict(no=f"{a:03d}", name=names[a], cells=[m1(vals[st].get(a)) if a in vals[st] else "—" for st, _ in cols]) for a in top]
        sums = {st: sum(vals[st].values()) for st, _ in cols}
        total = [m1(sums[st]) for st, _ in cols]
        # where an agency table's total and the same stage's statement disagree, say by how much, as printed
        gaps = []
        for c in stmt_cols or []:
            if c["stage"] in sums and abs(sums[c["stage"]] - c["approps"]) >= 1:
                gaps.append(dict(name=c["name"], table=m1(sums[c["stage"]]), stmt=m1(c["approps"])))
        return dict(heads=[lab for _, lab in cols], rows=rows, total=total, fy=end, n=n, gaps=gaps,
                    all=len(set().union(*[set(vals[st]) for st, _ in cols])))


PHRASE = {"governor": "the Governor's proposal", "committee_preliminary": "the Appropriations Committee's preliminary plan",
          "committee_recommendation": "the Appropriations Committee's plan", "after_vetoes": "the budget as enacted"}


def updates(B):
    """A Latest item for each published stage after current law: a fact with its date, linked to the stages."""
    y = int(B["fys"][0][2:6])
    out = []
    for c in B["cols"]:
        v, word = c["result"], "short of" if c["result"] < 0 else "above"
        amt = f"${abs(v):,.1f} million {word} the minimum reserve"
        p = PHRASE.get(c["stage"], c["name"])
        head = (f"The {y}-{(y + 2) % 100:02d} budget as enacted ends {amt}" if c["stage"] == "after_vetoes"
                else f"{p[0].upper() + p[1:]} puts the {y}-{(y + 2) % 100:02d} budget {amt}")
        out.append(dict(date=c["as_of"], section="budget", headline=head,
                        summary=f"The balance on June 30, {y + 2}. {c['src']}.", href="next.html#stages"))
    return out


def front(B):
    """The front page's next-budget sentence once a stage after current law is published, else None."""
    if not B or not B["cols"]:
        return None
    c = B["cols"][-1]
    v = c["result"]
    p = PHRASE.get(c["stage"], c["name"])
    return f"{p[0].upper() + p[1:]} puts it ${abs(v):,.1f} million {'short of' if v < 0 else 'above'} the reserve ({c['src']})."


def history(S, first=2015, before=2027):
    """Each past session from the Governor's proposal to enactment, as each document printed it: the balance
    against the reserve and General Fund appropriations for the last year the session budgeted."""
    rows = []
    for s in range(first, before):
        B = S.session(s)
        by = {c["stage"]: c for c in B["cols"]}
        g, e = by.get("governor"), by.get("after_vetoes")
        if not (g and e):
            continue
        c = by.get("committee_recommendation") or by.get("committee_preliminary")
        d = e["approps"] - g["approps"]
        rows.append(dict(session=s, kind="Budget" if s % 2 else "Adjustments", fy=B["end"],
                         gov=m1(g["result"]), gov_down=g["result"] < 0,
                         com=m1(c["result"]) if c else "—", com_down=bool(c) and c["result"] < 0,
                         com_name=c["name"] if c else "", enacted=m1(e["result"]), enacted_down=e["result"] < 0,
                         ap_gov=plain(g["approps"]), ap_enacted=plain(e["approps"]), d=d,
                         ap_d=("+" if d >= 0 else MINUS) + plain(d)))
    if not rows:
        return None
    big = max(abs(r["d"]) for r in rows) or 1.0
    for r in rows:
        r["w"] = round(abs(r["d"]) / big * 50, 2)          # half the track each side of zero
        r["left"] = 50 if r["d"] >= 0 else round(50 - r["w"], 2)
    return dict(rows=rows, first=rows[0]["session"], last=rows[-1]["session"])
