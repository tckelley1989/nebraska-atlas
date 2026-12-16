"""The front page, its year pages, the budget and forecast pages, and the department drill-down.

Reads, besides the files ledger.py and story.py read:
  ledger_status_lines.csv  every printed line of every Fiscal Office financial status (reports since 1997 and each
                           saved status sheet), with a stable category (nebraska-economy build_status_lines.py)
  ledger_major_areas.csv   General Fund appropriations by major area (Medicaid, TEEOSA ...), latest report per year
  ledger_changes.csv       the Fiscal Office's itemized significant increases and reductions, every session listed
  ledger_agencies.csv      appropriations by agency and fund, every fiscal year since FY1996-97
Every figure is computed here; templates add no numbers. Words that judge are left out.
"""
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

from .fmt import MINUS

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / "data" / "bundle"
FILES = ("ledger_status_lines.csv", "ledger_major_areas.csv", "ledger_changes.csv", "ledger_agencies.csv",
         "ledger_bridge.csv", "ledger_estimates.csv")
DOWNLOADS = {
    "ledger_status_lines.csv": "Every line of every Fiscal Office General Fund financial status since 1997, as printed, with a stable category and its section (opening balance, revenues, appropriations).",
    "ledger_major_areas.csv": "General Fund appropriations by major area (Medicaid, TEEOSA, Corrections and others), each fiscal year from the latest Fiscal Office report that prints it.",
    "ledger_changes.csv": "The Fiscal Office's itemized significant General Fund increases and reductions, by session, with both fiscal years and the two-year total.",
    "ledger_agencies.csv": "Appropriations by agency and fund for every fiscal year since FY1996-97, from the Fiscal Office's reports.",
}
CUR = "FY2026-27"
BASE = "FY2018-19"
D0 = "FY2008-09"
SHEET = re.compile(r"^\d{4}-\d{2}-\d{2}$")  # a saved status sheet's vintage name

# Departments shown in the drill-down: agency number, name, the major areas that belong to it, and the words that
# tie an itemized change to it when the Fiscal Office does not prefix the agency.
DEPTS = [
    ("025", "Health and Human Services", ["hhs_operations", "medicaid", "developmental_disabilities_aid", "child_welfare_aid",
     "public_assistance", "behavioral_health_aid", "chip", "aging_programs", "public_health_aid"],
     r"dhhs|\bhhs\b|medicaid|developmental|child welfare|behavioral|public assistance|chip|regional center|bsdc|yrtc|provider rate|aging|public health|accessnebraska"),
    ("013", "Education", ["teeosa", "special_education", "esu_aid"],
     r"teeosa|special education|\beducation\b|\besu|aid to schools|learning communit|early childhood|student assessment"),
    ("051", "University of Nebraska", ["university_and_state_colleges"], r"universit|\bunmc\b|\bunl\b"),
    ("046", "Correctional Services", ["corrections"], r"correction|prison|inmate|tecumseh|mccook|parole"),
    ("005", "Supreme Court (courts and probation)", ["courts"], r"court|probation|judge|juvenile justice"),
    ("016", "Revenue", ["revenue_operations", "homestead_exemption"], r"\brevenue-|homestead"),
    ("083", "Community Colleges", ["community_colleges_aid"], r"community college"),
    ("064", "State Patrol", ["state_patrol"], r"patrol"),
    ("050", "Nebraska State Colleges", [], r"state college"),
    ("028", "Veterans Affairs", [], r"veteran|vets"),
    ("085", "Retirement Board", ["retirement_board"], r"retirement"),
]
NOTES = {
    "025": "In FY2026-27, $180.1M of General Fund moved from Medicaid (program 348) to developmental disabilities aid "
           "(program 424) with the change in how the Aged and Disabled waiver is run (Fiscal Office 2026 report), so "
           "the two lines should be read together.",
    "028": "Veterans Affairs grew as the veterans' homes moved to it from Health and Human Services.",
    "051": "The University and State Colleges share one major area in the Fiscal Office's tables.",
}
LAWS = [("FY2023-24", "1", "2023 session: income tax rate cuts (LB 754) and new transfers to education and property tax relief funds"),
        ("FY2024-25", "2", "August 2024 special session on property taxes")]
RECESSIONS = [("FY2000-01", "FY2001-02", "2001"), ("FY2007-08", "FY2008-09", "2008-09"), ("FY2019-20", "FY2019-20", "COVID-19")]


def _read(name):
    with open(BUNDLE / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def available() -> bool:
    return all((BUNDLE / n).exists() for n in FILES)


def m1(x):
    """$5,606.4M or −$149.6M."""
    if x is None:
        return "—"
    return (MINUS if x < 0 else "") + f"${abs(x):,.1f}M"


def s1(x):
    """+$180.0M, −$486.6M: a change, always signed."""
    if x is None:
        return "—"
    if round(x, 1) == 0:
        return "$0.0M"
    return ("+" if x > 0 else MINUS) + f"${abs(x):,.1f}M"


def sd(x):
    """+$416, −$225: dollars per resident, signed."""
    n = round(x)
    return "$0" if n == 0 else ("+" if n > 0 else MINUS) + f"${abs(n):,}"


def pct(a, b):
    if not a:
        return "new"
    v = 100 * (b / a - 1)
    return ("+" if v >= 0 else MINUS) + f"{abs(v):.0f}%"


def tone(x):
    return "up" if x is not None and round(x, 1) > 0 else "down" if x is not None and round(x, 1) < 0 else ""


def fy_start(fy):
    return int(fy[2:6])


def vintage_label(v):
    if SHEET.match(v):
        return "status sheet of " + v
    return f"{v[:4]} special session report" if v.endswith("s") else f"{v} session report"


def vintage_short(v):
    if v == "2026-12-11":
        return "Dec. 4, 2026 sheet"
    return f"{v[:4]} special" if v.endswith("s") else v


# Years whose books have closed after the latest report printed them. Receipts are the Department of Revenue's
# actual net receipts; the ending balance is the actual cash balance the next status sheet opens with. Transfers
# and appropriations stay as budgeted until the Fiscal Office prints actuals, so "One-time and other" carries the
# difference, mostly appropriations that went unspent.
ACTUALS = {
    "FY2025-26": {"receipts": 6741.003608,
                  "source": "Actual net receipts: Department of Revenue, June 2026 release ($6,741.0M). Ending balance: the actual "
                            "cash balance that opens FY2026-27 on the Dec. 4, 2026 status sheet. Transfers and appropriations are "
                            "as budgeted until the Fiscal Office prints actuals, so One-time and other includes unspent appropriations."},
}


class Overview:
    def __init__(self, led):
        self.led = led
        self.lines = _read("ledger_status_lines.csv")
        self.bridge = {r["fiscal_year"]: r for r in _read("ledger_bridge.csv")}
        self.est = _read("ledger_estimates.csv")
        self.areas = _read("ledger_major_areas.csv")
        self.changes = [r for r in _read("ledger_changes.csv") if r["primary"] == "True"]
        self.agencies = _read("ledger_agencies.csv")
        by = defaultdict(list)
        for r in self.lines:
            by[(r["fiscal_year"], r["vintage"])].append(r)
        self.by = by
        self.latest_sheet = max(v for (_, v) in by if SHEET.match(v))
        self.years = self._years()

    # --- one record per fiscal year -----------------------------------------------------------

    def version(self, fy, vintage):
        rows = self.by.get((fy, vintage))
        if not rows:
            return None
        sec = defaultdict(float)
        cat = defaultdict(float)
        for r in rows:
            sec[r["section"]] += float(r["value"])
            cat[r["category"]] += float(r["value"])
        begin = sec["opening"] / 1e6
        rev, app = sec["revenue"] / 1e6, sec["spending"] / 1e6
        receipts, transfers = cat["receipts"] / 1e6, -cat["transfers_out"] / 1e6
        var = next((float(e["value"]) / 1e6 for e in self.est if e["biennium_end"] == fy and e["vintage"] == vintage), None)
        return dict(fy=fy, vintage=vintage, begin=begin, receipts=receipts, transfers=transfers, other=rev - receipts + transfers,
                    netrev=rev, approps=app, end=begin + rev - app, variance=var)

    def _years(self):
        out = []
        for fy in sorted(self.bridge, key=fy_start):
            vs = sorted(v for (f, v) in self.by if f == fy)
            if not vs:
                continue
            # the latest status sheet for the current and later years; the latest report for the rest
            sheets = [v for v in vs if SHEET.match(v)]
            v = sheets[-1] if sheets and fy_start(fy) >= fy_start(CUR) else max(x for x in vs if not SHEET.match(x))
            rec = self.version(fy, v)
            b = self.bridge[fy]
            rec["rf"] = float(b["gf_appropriations_real"]) / float(b["gf_appropriations"])
            rec["pop"] = int(float(b["population"]))
            rec["status"] = "current" if fy == CUR else "estimate" if fy_start(fy) > fy_start(CUR) else "closed"
            rec["versions"] = vs
            rec["actual_note"] = ""
            if fy in ACTUALS and rec["status"] == "closed":
                nxt_fy = next(f for f in sorted(self.bridge, key=fy_start) if fy_start(f) == fy_start(fy) + 1)
                cash = [r for r in self.by.get((nxt_fy, self.latest_sheet), []) if r["category"] == "beginning_cash"]
                if cash:
                    act = ACTUALS[fy]
                    end = float(cash[0]["value"]) / 1e6
                    rec["receipts"] = act["receipts"]
                    rec["end"] = end
                    rec["netrev"] = end - rec["begin"] + rec["approps"]
                    rec["other"] = rec["netrev"] - rec["receipts"] + rec["transfers"]
                    rec["actual_note"] = act["source"]
            rec["pending"] = sum(float(r["value"]) for r in self.by.get((fy, self.latest_sheet), [])
                                 if r["category"] == "pending_requests") / 1e6
            out.append(rec)
        # the shortfall under current law: the latest sheet without agency requests that are not law yet;
        # a request in one year also lowers every later year's opening balance
        run = 0.0
        for rec in out:
            prev = run
            run += rec["pending"]
            open_ = rec["status"] != "closed"
            rec["variance_sheet"] = rec["variance"]
            rec["variance_law"] = rec["variance"] + run if rec["variance"] is not None and open_ else rec["variance"]
            rec["pending_run"] = run if open_ else 0.0
            rec["variance"] = rec["variance_law"]
            if open_:
                # every figure for an open year is current law; the requests stay visible as their own numbers
                rec["approps_sheet"], rec["end_sheet"] = rec["approps"], rec["end"]
                rec["approps"] -= rec["pending"]
                rec["begin"] += prev
                rec["end"] += run
            else:
                rec["approps_sheet"], rec["end_sheet"] = rec["approps"], rec["end"]
        return out

    def year(self, fy):
        return next(y for y in self.years if y["fy"] == fy)

    def per_res(self, y, v):
        return v * y["rf"] * 1e6 / y["pop"]

    # --- the front page -------------------------------------------------------------------------

    def chart_json(self):
        rows = [{k: (round(y[k], 1) if isinstance(y[k], float) else y[k]) for k in
                 ("fy", "status", "netrev", "approps", "transfers", "end", "variance", "pop")} | {"rf": round(y["rf"], 5)}
                for y in self.years]
        fys = [y["fy"] for y in self.years]
        return json.dumps({"years": rows, "cur": fys.index(CUR),
                           "recessions": [[fys.index(a), fys.index(b), lab] for a, b, lab in RECESSIONS if a in fys],
                           "laws": [[fys.index(f), n, t] for f, n, t in LAWS if f in fys]}, separators=(",", ":"))

    def front(self):
        cur, nxt = self.year(CUR), self.year("FY2028-29")
        return {"heads": [
            {"k": "This budget · ends June 30, 2027", "v": m1(abs(cur["variance_law"])), "sub": ("short of" if cur["variance_law"] < 0 else "above") + " the 3% minimum reserve under current law",
             "more": (m1(abs(cur["variance_sheet"])) + " short if pending agency requests of " + m1(cur["pending_run"]) + " are funded") if cur["pending_run"] else "",
             "link": "Full breakdown", "href": "budget.html", "dark": False},
            {"k": "Next budget · FY2027-28 and FY2028-29", "v": m1(abs(nxt["variance_law"])), "sub": ("short of" if nxt["variance_law"] < 0 else "above") + " the reserve under current law, Fiscal Office estimate",
             "more": (m1(abs(nxt["variance_sheet"])) + " short if pending agency requests of " + m1(nxt["pending_run"]) + " are funded") if nxt["pending_run"] else "",
             "link": "The current forecasts", "href": "next.html", "dark": False},
            {"k": "The Legislature · 110th, first session", "v": "Jan. 6, 2027", "sub": "convenes with both budgets in front of it",
             "more": "", "link": "Bills and key dates", "href": "session.html", "dark": True}],
            "as_of": self.led.as_of_text(), "chart": self.chart_json(), "reserve": self.reserve_note()}

    def reserve_note(self):
        """What 'short of the reserve' means, and whether the Cash Reserve could cover each gap."""
        cur, nxt = self.year(CUR), self.year("FY2028-29")
        L = self.led
        crf_now, crf_next = (L.line("6", CUR, "cash_reserve") or 0) / 1e6, (L.line("6", "FY2028-29", "cash_reserve") or 0) / 1e6
        need = cur["end_sheet"] - cur["variance_sheet"]
        return {"end": m1(cur["end"]), "need": m1(need), "crf_now": m1(crf_now), "crf_next": m1(crf_next),
                "covers_now": crf_now >= -cur["variance_law"], "covers_next": crf_next >= -nxt["variance_law"],
                "gap_now": m1(abs(cur["variance_law"])), "gap_next": m1(abs(nxt["variance_law"]))}

    # --- this budget, line by line ---------------------------------------------------------------

    def line_table(self, fys, vintage):
        names = {"opening": "Opening balance", "revenue": "Revenues and transfers", "spending": "Appropriations"}
        totals = {"opening": "Unobligated beginning balance", "revenue": "General Fund net revenues", "spending": "General Fund appropriations"}
        out = []
        for sec in ("opening", "revenue", "spending"):
            labels = []
            for fy in fys:
                for r in self.by.get((fy, vintage), []):
                    if r["section"] == sec and r["label"] not in labels and (abs(float(r["value"])) >= 5e4 or r["category"] == "appropriation_base"):
                        labels.append(r["label"])
            rows = []
            for lab in labels:
                cells, pending = [], False
                for fy in fys:
                    r = next((x for x in self.by.get((fy, vintage), []) if x["label"] == lab and x["section"] == sec), None)
                    cells.append(m1(float(r["value"]) / 1e6) if r else "—")
                    pending = pending or (r is not None and r["category"] == "pending_requests")
                rows.append({"label": lab, "cells": cells, "pending": pending})
            tot = [m1(sum(float(x["value"]) for x in self.by.get((fy, vintage), []) if x["section"] == sec) / 1e6) for fy in fys]
            out.append({"name": names[sec], "rows": rows, "total": totals[sec], "totals": tot})
        return out

    def budget_page(self):
        v = self.latest_sheet
        now = self.version(CUR, v)
        then = self.version(CUR, "2026")
        L = self.led
        cmp_rows = []
        pend = self.year(CUR)["pending"]
        now = dict(now, approps=now["approps"] - pend, end=now["end"] + pend)   # current law; requests on their own row
        for k, lab, sign in (("receipts", "Net receipts, including revenue bills", 1), ("transfers", "Transfers out", -1),
                             ("netrev", "Net revenues", 1), ("approps", "Appropriations under current law", -1), ("end", "Ending balance under current law", 1)):
            d = now[k] - then[k]
            cmp_rows.append({"label": lab, "then": m1(then[k]), "now": m1(now[k]), "change": s1(d), "tone": tone(sign * d)})
        if pend:
            cmp_rows.append({"label": "Pending agency requests, not law yet", "then": "—", "now": m1(pend), "change": "", "tone": ""})
        return {"fy": CUR, "as_of": L.as_of_text(), "report": L.report, "compare": cmp_rows,
                "lines": self.line_table([CUR], v), "end": m1(now["end"]),
                "reserve": m1(L.line("24", CUR) / 1e6) if L.line("24", CUR) is not None else "—", "short": m1(L.line("25", CUR) / 1e6) if L.line("25", CUR) is not None else m1(now["variance_sheet"]), "short_law": m1(self.year(CUR)["variance_law"]), "pending": m1(self.year(CUR)["pending_run"]),
                "receipts": L.receipts_table(), "receipts_month": None}

    # --- the next budget ---------------------------------------------------------------------------

    def next_page(self):
        v = self.latest_sheet
        L = self.led
        fys = ["FY2027-28", "FY2028-29"]
        vint = ["2025", "2026", v]
        fc = []
        for fy in [CUR] + fys:
            cells = []
            for x in vint:
                r = self.version(fy, x)
                cells.append(m1(r["receipts"]) if r else "—")
            fc.append({"fy": fy, "cells": cells})
        ys = [self.year(f) for f in fys]
        ongoing = [(L.line("33", f) + 1e6 * self.year(f)["pending"]) if L.line("33", f) is not None else None for f in fys]
        return {"vint": [vintage_short(x) for x in vint], "forecast": fc, "lines": self.line_table(fys, v), "fys": fys,
                "ends": [m1(y["end"]) for y in ys], "short": m1(ys[-1]["variance_law"]), "short_req": m1(ys[-1]["variance_sheet"]),
                "pending": m1(ys[-1]["pending_run"]),
                "ongoing": [m1(x / 1e6) if x is not None else "—" for x in ongoing], "as_of": L.as_of_text(),
                "growth": [(f, L.line("29", f)) for f in [CUR] + fys]}

    # --- every year --------------------------------------------------------------------------------

    def year_page(self, fy):
        y = self.year(fy)
        idx = self.years.index(y)
        prev = self.years[idx - 1] if idx else None
        steps = [("Starting balance", y["begin"], True), ("Net receipts", y["receipts"], False), ("Transfers out", -y["transfers"], False),
                 ("One-time and other", y["other"], False), ("Appropriations", -y["approps"], False), ("Ending balance", y["end"], True)]
        mx = max(max(z["receipts"], z["approps"]) for z in self.years) + 2000
        zero = 2000 / mx * 100
        acc, water = 0.0, []
        for lab, v, total in steps:
            if total:
                left = zero - (abs(v) / mx * 100 if v < 0 else 0)
                acc = v
            else:
                left = zero + min(acc, acc + v) / mx * 100
                acc += v
            water.append({"label": lab, "value": m1(v) if total else s1(v), "left": round(max(0, left), 2), "w": round(max(0.3, abs(v) / mx * 100), 2),
                          "cls": ("ink" if v >= 0 else "down") if total else ("up" if v >= 0 else "down"), "total": total, "tone": tone(v)})
        # how we got here: from this year to now, or from now to this estimate; from FY2018-19 when this is now
        cur = self.year(CUR)
        if fy == CUR:
            a, b = self.year(BASE), cur
        elif fy_start(fy) < fy_start(CUR):
            a, b = y, cur
        else:
            a, b = cur, y
        d = lambda k: self.per_res(b, b[k]) - self.per_res(a, a[k])
        parts = [("Receipts", d("receipts")), ("Transfers out", -d("transfers")), ("One-time and other", d("other")), ("Appropriations", -d("approps"))]
        net = sum(v for _, v in parts)
        bm = max([200.0] + [abs(v) for _, v in parts] + [abs(net)])
        bridge = [{"label": k, "value": sd(v), "tone": tone(v), "w": round(abs(v) / bm * 100, 1), "side": "neg" if v < 0 else "pos"} for k, v in parts]
        bridge.append({"label": "Yearly balance", "value": sd(net), "tone": tone(net), "w": round(abs(net) / bm * 100, 1), "side": "neg" if net < 0 else "pos", "total": True})
        yoy = []
        if prev:
            for lab, k, sign in (("Receipts", "receipts", 1), ("Transfers out", "transfers", -1), ("Appropriations", "approps", -1)):
                yoy.append({"label": lab + " against the year before", "value": s1(y[k] - prev[k]), "tone": tone(sign * (y[k] - prev[k]))})
        if y["variance"] is None:
            reserve = "The 3% reserve test applies at the end of each two-year budget, the following year."
        elif y["status"] != "closed" and y["pending_run"]:
            vl = y["variance_law"]
            reserve = ("Under current law, ends its two-year budget " + m1(abs(vl)) + (" short of" if vl < 0 else " above") + " the 3% minimum reserve; "
                       + m1(abs(y["variance_sheet"])) + " short if the " + m1(y["pending_run"]) + " in pending agency requests are funded.")
        else:
            reserve = ("Ends its two-year budget " + m1(abs(y["variance"])) + (" short of" if y["variance"] < 0 else " above") + " the 3% minimum reserve.")
        status = {"closed": "Closed year", "current": "Current year", "estimate": "Estimate"}[y["status"]]
        note = {"current": "July 1, 2026 to June 30, 2027: the enacted budget, updated by the Fiscal Office through " + self.led.as_of_text() + ".",
                "estimate": "No budget has been passed for this year: the Fiscal Office's estimate under current law plus the cost requests it lists.",
                "closed": "As last printed by the Fiscal Office."}[y["status"]]
        if y["actual_note"]:
            note = "Closed year. " + y["actual_note"]
        rail = [{"fy": z["fy"], "label": z["fy"][4:6] + "-" + z["fy"][7:9], "on": z["fy"] == fy, "status": z["status"]} for z in self.years]
        return {"fy": fy, "status": status, "st": y["status"], "note": note, "water": water, "zero": round(zero, 2), "reserve": reserve,
                "reserve_tone": "down" if (y["variance_law"] or 0) < 0 else "", "yoy": yoy, "source": vintage_label(y["vintage"]),
                "bridge": bridge, "from": a["fy"], "to": b["fy"], "net": sd(net),
                "app": sd(d("approps")), "both": sd(d("approps") + d("transfers")), "no_one": sd(net - d("other")),
                "rail": rail, "prev": prev["fy"] if prev else None, "next": self.years[idx + 1]["fy"] if idx + 1 < len(self.years) else None,
                "versions": [vintage_short(v) for v in y["versions"]], "lines": self.line_table([fy], y["vintage"])}

    # --- departments -----------------------------------------------------------------------------

    def _agency(self, no, fund):
        out = {}
        for r in self.agencies:
            if int(r["agency_no"]) == int(no) and r["fund"] == fund:
                out[r["fiscal_year"]] = out.get(r["fiscal_year"], 0.0) + float(r["value"]) / 1e6
        return out

    def dept_growth(self, base, xfers=None):
        """Which departments drove General Fund growth from `base` to the current year, after inflation.

        xfers: {agency_no: (fund name, {fiscal_year: $M})} for aid that arrives by cash transfer instead of
        appropriation; added to that department's row so the comparison counts total state support."""
        xfers = xfers or {}
        rf = {y["fy"]: y["rf"] for y in self.years}
        tot = self._agency("0", "Gen")
        rows, a_all, c_all = [], tot.get(base, 0.0), tot.get(CUR, 0.0)
        for f, by in xfers.values():
            a_all += by.get(base, 0.0)
            c_all += by.get(CUR, 0.0)
        grow = c_all - a_all
        named_a = named_c = 0.0
        for no, name, _, _ in DEPTS:
            gf = self._agency(no, "Gen")
            fund, by = xfers.get(no, (None, {}))
            a, c, xa, xc = gf.get(base, 0.0), gf.get(CUR, 0.0), by.get(base, 0.0), by.get(CUR, 0.0)
            rows.append({"id": no, "name": name, "fund": fund, "app_a": a, "app_c": c, "x_a": xa, "x_c": xc})
            named_a += a + xa
            named_c += c + xc
        rows.append({"id": "", "name": "All other agencies", "fund": None, "app_a": a_all - named_a, "app_c": c_all - named_c, "x_a": 0.0, "x_c": 0.0})
        out = []
        for r in rows:
            A, C = r["app_a"] + r["x_a"], r["app_c"] + r["x_c"]
            real = C * rf[CUR] / (A * rf[base]) - 1 if A else None
            out.append({"id": r["id"], "name": r["name"], "a": m1(A), "c": m1(C), "chg": s1(C - A),
                        "split": (f"Appropriation {m1(r['app_c'])} + cash transfer {m1(r['x_c'])}" if r["fund"] else ""),
                        "fund": r["fund"] or "", "real": pct(A * rf[base], C * rf[CUR]) if A else "new",
                        "share": (f"{100 * (C - A) / grow:.0f}%".replace("-", MINUS)) if grow else "", "dv": C - A,
                        "w": round(min(50, abs(real or 0) * 50), 1), "tone": "up" if (real or 0) >= 0 else "down"})
        out.sort(key=lambda r: -r["dv"])
        return {"base": base, "rows": out, "tot": {"a": m1(a_all), "c": m1(c_all), "chg": s1(grow), "real": pct(a_all * rf[base], c_all * rf[CUR])}}

    def dept_list(self):
        fys = [y["fy"] for y in self.years if D0 <= y["fy"] <= CUR]
        rf = {y["fy"]: y["rf"] for y in self.years}
        rows = []
        for no, name, _, _ in DEPTS:
            gf = self._agency(no, "Gen")
            vals = [gf.get(f, 0.0) for f in fys]
            mx = max(vals + [1])
            spark = " ".join(("M" if i == 0 else "L") + f"{i * 200 / (len(vals) - 1):.1f} {38 - v / mx * 34:.1f}" for i, v in enumerate(vals))
            rows.append({"id": no, "name": name, "v1": m1(gf.get(CUR)), "chg": pct(gf.get(D0), gf.get(CUR, 0)),
                         "real": pct(gf.get(D0, 0) * rf[D0], gf.get(CUR, 0) * rf[CUR]), "spark": spark,
                         "tone": "up" if gf.get(CUR, 0) >= gf.get(D0, 0) else "down", "note": NOTES.get(no, "") if no == "028" else ""})
        return rows

    def dept_extra(self, no):
        d = next((x for x in DEPTS if x[0] == no), None)
        if d is None:
            return None
        _, name, keys, kw = d
        fys = [y["fy"] for y in self.years if D0 <= y["fy"] <= CUR]
        gf = self._agency(no, "Gen")
        vals = [gf.get(f, 0.0) for f in fys]
        mx = max(vals + [1])
        bars = [{"fy": f, "short": "'" + f[7:9], "h": round(v / mx * 100, 1), "v": m1(v), "cur": f == CUR} for f, v in zip(fys, vals)]
        by = defaultdict(dict)
        lab = {}
        for r in self.areas:
            by[r["key"]][r["fiscal_year"]] = float(r["value"]) / 1e6
            lab[r["key"]] = r["label"]
        amax = max([by[k].get(CUR, 0) for k in keys] + [1])
        areas = [{"label": lab.get(k, k), "a": m1(by[k].get(D0)), "b": m1(by[k].get("FY2017-18")), "c": m1(by[k].get(CUR)),
                  "d": s1(by[k].get(CUR, 0) - by[k].get(D0, 0)), "tone": tone(by[k].get(CUR, 0) - by[k].get(D0, 0)),
                  "w": round(by[k].get(CUR, 0) / amax * 100, 1)} for k in keys if k in by]
        rx = re.compile(kw, re.I)
        sess = defaultdict(list)
        for r in self.changes:
            if r["item"].startswith("Not captured"):
                continue
            if rx.search(r["item"]) or rx.search(r["agency"] or ""):
                sess[(r["report"], r["fy1"], r["fy2"])].append(r)
        sessions = []
        for (rep, f1, f2), items in sorted(sess.items(), key=lambda kv: kv[0][0], reverse=True):
            items = sorted(items, key=lambda r: -abs(float(r["two_year"])))
            tot = sum(float(r["two_year"]) for r in items) / 1e6
            sessions.append({"title": f"{rep[:4]}{' special' if rep.endswith('s') else ''} session · {f1} and {f2}", "sum": s1(tot), "tone": tone(tot),
                             "items": [{"item": r["item"], "v": s1(float(r["two_year"]) / 1e6), "tone": tone(float(r["two_year"]))} for r in items]})
        return {"bars": bars, "max": m1(mx), "first": m1(vals[0]), "last": m1(vals[-1]), "areas": areas, "note": NOTES.get(no, ""),
                "sessions": sessions, "since": pct(vals[0], vals[-1])}


WATCH = [
    ("Jan. 6, 2027", "Legislature convenes, 110th Legislature, first session", "The December 4 status sheet stays the starting point."),
    ("By Jan. 15", "Governor's budget recommendation", "A new version: the Governor's proposed appropriations and revenue changes."),
    ("February", "Forecasting Board revises the revenue forecast", "Receipts move for both budgets."),
    ("Spring", "Appropriations Committee proposal, then floor debate", "Spending and transfer changes, scored by the Fiscal Office as they pass."),
    ("April", "Forecasting Board meets again (odd-numbered years)", "The last forecast before the budget is final."),
    ("Sine die", "Budget enacted; Fiscal Office post-session report", "The enacted FY2027-29 budget becomes the next version of every page."),
    ("July 1, 2027", "FY2027-28 begins", "Monthly receipts start to show how the forecast holds."),
]


def downloads():
    return {n: d for n, d in DOWNLOADS.items() if (BUNDLE / n).exists()}
