"""The state's ledger: the front page, the Spending section and one page per area and department.

Reads five files the pipeline writes from public state budget documents (nebraska-economy,
pipeline/build_budget.py):

  state_gf_status.csv        Legislative Fiscal Office, General Fund Financial Status
  state_gf_receipts.csv      Department of Revenue, monthly General Fund receipts
  state_approps_agency.csv   DAS appropriations summary by agency, type and fund
  state_approps_program.csv  the same by program
  state_gf_functional.csv    DAS General Fund functional summary

Every session's summary covers two fiscal years and a short session revises the long session's
second year, so for each fiscal year the latest session that covers it is the one used.
Editorial words: the front page headline and lead are the editor's; other pages have no lead until one is written.
"""
import csv
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from .fmt import MINUS, pct_change

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / "data" / "bundle"
FILES = ("state_gf_status.csv", "state_gf_receipts.csv", "state_approps_agency.csv",
         "state_approps_program.csv", "state_gf_functional.csv")
DOWNLOADS = {
    "state_gf_status.csv": "The Legislative Fiscal Office's General Fund Financial Status: every numbered line and fiscal year column, by report date.",
    "state_gf_receipts.csv": "Net General Fund receipts by tax and month from the Department of Revenue: the month, the fiscal year to date, a year earlier, the projection and the full-year forecast.",
    "state_approps_agency.csv": "Appropriations by agency, type (operations, aid, construction) and fund, for each legislative session's two fiscal years, from DAS.",
    "state_approps_program.csv": "The same appropriations by agency program.",
    "state_gf_functional.csv": "General Fund appropriations by functional area and its largest items, by session, from DAS.",
    "bills.csv": "Every bill that moved in a session, from the Legislature: title, introducer, committee, stage, latest action, and the General Fund net effect (revenue less spending) in each fiscal year of its latest fiscal note.",
    "bill_actions.csv": "Every line of each bill's history: date, action, Journal page and vote.",
    "fiscal_notes.csv": "Every fiscal note version for each bill: when it was posted, its revision and date prepared, and whether the Legislative Fiscal Analyst's estimate was read.",
    "fiscal_note_values.csv": "Every cell of each fiscal note's estimate: expenditures or revenue, fiscal year, fund and amount; a cell that holds words (such as SEE BELOW) keeps them and has no amount.",
}
TAXES = [("sales_use", "Sales and use tax"), ("individual", "Individual income tax"), ("corporate", "Corporate income tax"),
         ("misc", "Miscellaneous taxes and fees")]
FUND_COLS = ["General", "Cash", "Federal", "Revolving"]  # the rest (NCCF, VCCF, Trust) show as Other
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
FRONT_HEADLINE = "Nebraska's General Fund, from the Fiscal Office's own reports"
FRONT_LEAD = "Where the budget stands, how it got here, and every bill that changes it."


def _read(name):
    with open(BUNDLE / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def available() -> bool:
    return all((BUNDLE / n).exists() for n in FILES)


def short(x: float) -> str:
    """$5.31B, $526.0M, $48,000: dollars short enough for a tile."""
    a = Decimal(str(abs(x)))
    if a >= Decimal("1e9"):
        s = f"${(a / Decimal('1e9')).quantize(Decimal('0.01'), ROUND_HALF_UP):,}B"
    elif a >= Decimal("1e6"):
        s = f"${(a / Decimal('1e6')).quantize(Decimal('0.1'), ROUND_HALF_UP):,}M"
    else:
        s = f"${a.quantize(Decimal('1'), ROUND_HALF_UP):,}"
    return (MINUS + s) if x < 0 else s


def change(now: float, then: float) -> str:
    if not then:
        return "New" if now else ""
    return pct_change(100 * (now / then - 1))


def tone(text: str) -> str:
    return "up" if text.startswith("+") else "down" if text.startswith(MINUS) else ""


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def fy_end(label: str) -> int:
    return int(label[2:6]) + 1


def month_name(key: str) -> str:
    y, m = key.split("-")
    return f"{MONTHS[int(m) - 1]} {y}"


class Ledger:
    def __init__(self):
        status = _read("state_gf_status.csv")
        self.as_of = max(r["as_of"] for r in status)
        self.status = {(r["section"], r["line"], r["item"], r["fiscal_year"]): float(r["value"])
                       for r in status if r["as_of"] == self.as_of}
        self.report = next(r["report"] for r in status if r["as_of"] == self.as_of)
        rec = _read("state_gf_receipts.csv")
        self.month = max(r["month"] for r in rec)
        self.receipts = {(r["tax"], r["measure"]): float(r["value"]) for r in rec if r["month"] == self.month}
        self.fy = next(r["fiscal_year"] for r in rec if r["month"] == self.month)
        self.agency = self._current(_read("state_approps_agency.csv"))
        self.program = _read("state_approps_program.csv")
        func = _read("state_gf_functional.csv")
        self.func_session = max(int(r["session"]) for r in func if r["fiscal_year"] == self.fy)
        self.functional = [r for r in func if int(r["session"]) == self.func_session]
        self.func_all = func

    @staticmethod
    def _current(rows):
        """For each fiscal year, only the rows of the latest session that covers it."""
        latest = {}
        for r in rows:
            latest[r["fiscal_year"]] = max(latest.get(r["fiscal_year"], 0), int(r["session"]))
        return [dict(r, amount=float(r["amount"])) for r in rows if int(r["session"]) == latest[r["fiscal_year"]]]

    def line(self, line, fy, section="general_fund"):
        return next((v for (s, ln, _, y), v in self.status.items() if s == section and ln == line and y == fy), None)

    def fys(self):
        return sorted({r["fiscal_year"] for r in self.agency}, key=fy_end)

    def prev_fy(self, fy=None):
        e = fy_end(fy or self.fy) - 1
        return f"FY{e - 1}-{str(e)[2:]}"

    def next_biennium_end(self):
        e = fy_end(self.fy)
        return f"FY{e + 1}-{str(e + 2)[2:]}"  # the column that closes the next two-year budget

    # --- the front page ---------------------------------------------------------------------

    def tiles(self):
        # Money in and Money out are both full-year Fiscal Office figures for the same fiscal year.
        # Line 14 = net receipts (9) + transfers out (10, 10a) + Cash Reserve transfers (12) + adjustments (13).
        in14 = self.line("14", self.fy)
        receipts9, out10 = self.line("9", self.fy), (self.line("10", self.fy) or 0) + (self.line("10a", self.fy) or 0)
        from_reserve = self.line("12", self.fy) or 0
        in_meta = f"General Fund net revenues for {self.fy}: {short(receipts9)} net receipts less {short(-out10)} transferred out"
        if from_reserve > 0:
            in_meta += f", including {short(from_reserve)} from the Cash Reserve"
        elif from_reserve < 0:
            in_meta += f", after {short(-from_reserve)} sent to the Cash Reserve"
        out16 = self.line("16", self.fy)
        reserve = self.line("6", self.fy, "cash_reserve")
        nb = self.next_biennium_end()
        gap = self.line("25", nb)
        end = fy_end(self.fy)
        return [
            {"short": "Money in", "value": short(in14), "tone": "", "meta": in_meta},
            {"short": "Money out", "value": short(out16), "tone": "",
             "meta": f"General Fund appropriated for {self.fy} under current law"},
            {"short": "Cash reserve", "value": short(reserve), "tone": "",
             "meta": f"projected balance on June 30, {end}"},
            {"short": "Gap to minimum reserve", "value": short(gap) if gap is not None else "", "tone": "down" if (gap or 0) < 0 else "",
             "meta": f"FY{end}-{str(end + 2)[2:]} budget, Fiscal Office status of {self.as_of_text()}"},
        ]

    def as_of_text(self):
        y, m, d = self.as_of.split("-")
        return f"{MONTHS[int(m) - 1]} {int(d)}, {y}"

    def receipts_table(self):
        r = self.receipts
        rows = []
        for key, label in TAXES + [("total", "Total net receipts")]:
            now, proj, prior = r.get((key, "fytd_actual")), r.get((key, "fytd_projected")), r.get((key, "fytd_prior_year"))
            vf, vl = change(now, proj), change(now, prior)
            rows.append({"label": label, "value": short(now), "vs_forecast": vf, "vf_tone": tone(vf),
                         "vs_last": vl, "vl_tone": tone(vl), "total": key == "total"})
        return rows

    def areas(self, fy=None):
        fy = fy or self.fy
        prev = self.prev_fy(fy)
        now = {r["area"]: float(r["amount"]) for r in self.functional if r["fiscal_year"] == fy and not r["item"]}
        then = {r["area"]: float(r["amount"]) for r in self.functional if r["fiscal_year"] == prev and not r["item"]}
        rows = []
        for name, v in sorted(now.items(), key=lambda kv: -kv[1]):
            c = change(v, then.get(name, 0))
            rows.append({"name": name, "slug": slug(name), "value": short(v), "raw": v, "vs_last": c, "tone": tone(c),
                         "last": short(then.get(name, 0))})
        tot, tot0 = sum(now.values()), sum(then.values())
        c = change(tot, tot0)
        return rows, {"value": short(tot), "raw": tot, "vs_last": c, "tone": tone(c)}

    def balance(self):
        fy = self.fy
        begin, rev, appr, end = self.line("7", fy), self.line("14", fy), self.line("21", fy), self.line("23", fy)
        enacted = self.line("16", fy)
        pending = [(item, v) for (s, ln, item, y), v in self.status.items()
                   if s == "general_fund" and y == fy and ln in ("17", "18", "19", "20") and v]
        return {"begin": short(begin), "revenue": short(rev), "approps": short(appr), "end": short(end),
                "end_tone": "down" if end < 0 else "", "enacted": short(enacted),
                "pending": [{"item": i, "value": short(v)} for i, v in pending],
                "check": abs(begin + rev - appr - end) <= 2}

    def general_fund_history(self, n=10):
        by = {}
        for r in self.agency:
            if r["fund"] == "General":
                by[r["fiscal_year"]] = by.get(r["fiscal_year"], 0) + r["amount"]
        fys = sorted(by, key=fy_end)[-n:]
        mx = max(by[f] for f in fys)
        return [{"fy": f, "value": short(by[f]), "w": round(100 * by[f] / mx, 1),
                 "session": max(int(r["session"]) for r in self.agency if r["fiscal_year"] == f)} for f in fys]

    def front(self):
        areas, area_total = self.areas()
        status16 = self.line("16", self.fy)
        return {"kicker": f"State of Nebraska · General Fund · {self.fy} · receipts through {month_name(self.month)}",
                "headline": FRONT_HEADLINE, "lead": FRONT_LEAD, "fy": self.fy,
                "ledger_tiles": self.tiles(), "receipts": self.receipts_table(), "areas": areas, "area_total": area_total,
                "area_gap": short(area_total["raw"] - status16) if abs(area_total["raw"] - status16) > 1 else "",
                "func_session": self.func_session, "balance": self.balance(), "history": self.general_fund_history(),
                "status_as_of": self.as_of_text(), "receipts_month": month_name(self.month), "report": self.report,
                "forecast_reset": all(abs(self.receipts[(k, "fytd_actual")] - self.receipts[(k, "fytd_projected")]) < 1000
                                      for k, _ in TAXES)}

    # --- the Spending section ---------------------------------------------------------------

    def departments(self):
        fy, prev = self.fy, self.prev_fy()
        agg = {}
        for r in self.agency:
            if r["fiscal_year"] not in (fy, prev):
                continue
            a = agg.setdefault(r["agency_id"], {"id": r["agency_id"], "name": None, fy: 0.0, prev: 0.0, "gf": 0.0})
            a[r["fiscal_year"]] += r["amount"]
            if r["fiscal_year"] == fy:
                a["name"] = r["agency"] or a["name"]
                if r["fund"] == "General":
                    a["gf"] += r["amount"]
        out = []
        for a in agg.values():
            if not a[fy] and not a[prev]:
                continue
            c = change(a[fy], a[prev])
            out.append({"id": a["id"], "name": a["name"] or self.agency_name(a["id"]), "gf": short(a["gf"]), "all": short(a[fy]),
                        "raw": a[fy], "vs_last": c, "tone": tone(c)})
        return sorted(out, key=lambda x: -x["raw"])

    def agency_name(self, aid):
        names = [(fy_end(r["fiscal_year"]), r["agency"]) for r in self.agency if r["agency_id"] == aid and r["agency"]]
        return max(names)[1] if names else f"Agency {aid}"

    def spending(self):
        areas, total = self.areas()
        return {"fy": self.fy, "lead": "", "areas": areas, "area_total": total,
                "departments": self.departments(), "func_session": self.func_session}

    def area_page(self, name):
        fy, prev = self.fy, self.prev_fy()
        items = [r for r in self.functional if r["area"] == name and r["item"]]
        now = {r["item"]: float(r["amount"]) for r in items if r["fiscal_year"] == fy}
        then = {r["item"]: float(r["amount"]) for r in items if r["fiscal_year"] == prev}
        rows = []
        for item, v in sorted(now.items(), key=lambda kv: -kv[1]):
            c = change(v, then.get(item, 0))
            rows.append({"name": item, "value": short(v), "last": short(then.get(item, 0)), "vs_last": c, "tone": tone(c)})
        areas, total = self.areas()
        a = next(x for x in areas if x["name"] == name)
        # The area's total in each fiscal year, from the latest session that printed this area name for it.
        hist = {}
        for r in self.func_all:
            if r["area"] == name and not r["item"]:
                s = int(r["session"])
                if s >= hist.get(r["fiscal_year"], (0, 0))[0]:
                    hist[r["fiscal_year"]] = (s, float(r["amount"]))
        fys = sorted(hist, key=fy_end)
        mx = max(v for _, v in hist.values())
        history = [{"fy": f, "value": short(hist[f][1]), "w": round(100 * hist[f][1] / mx, 1)} for f in fys]
        share = f"{100 * a['raw'] / total['raw']:.1f}%"
        return {"name": name, "slug": a["slug"], "fy": fy, "prev": prev, "lead": "",
                "tiles": [{"short": f"General Fund, {fy}", "value": a["value"], "tone": "", "meta": f"{a['last']} in {prev}"},
                          {"short": "Change from last year", "value": a["vs_last"], "tone": a["tone"], "meta": f"{prev} to {fy}"},
                          {"short": "Share of the General Fund", "value": share, "tone": "", "meta": f"of {total['value']} by area"}],
                "item_rows": rows, "items_raw": sum(now.values()), "area_raw": a["raw"], "history": history,
                "func_session": self.func_session}

    def department_page(self, aid):
        fy, prev = self.fy, self.prev_fy()
        rows = [r for r in self.agency if r["agency_id"] == aid]
        name = self.agency_name(aid)
        by_fy = {}
        for r in rows:
            col = r["fund"] if r["fund"] in FUND_COLS else "Other"
            d = by_fy.setdefault(r["fiscal_year"], {c: 0.0 for c in FUND_COLS + ["Other"]})
            d[col] += r["amount"]
        fys = sorted(by_fy, key=fy_end)[-10:]
        show_other = any(by_fy[f]["Other"] for f in fys)
        cols = FUND_COLS + (["Other"] if show_other else [])
        history = [{"fy": f, "funds": [short(by_fy[f][c]) if by_fy[f][c] else "" for c in cols],
                    "total": short(sum(by_fy[f].values()))} for f in fys]
        now = by_fy.get(fy, {})
        tot, tot0 = sum(now.values()), sum(by_fy.get(prev, {}).values())
        c = change(tot, tot0)
        gf = now.get("General", 0)
        gf_all = sum(r["amount"] for r in self.agency if r["fiscal_year"] == fy and r["fund"] == "General")
        # Programs: the latest session's program file that covers this fiscal year.
        sessions = [int(r["session"]) for r in self.program if r["fiscal_year"] == fy]
        programs = []
        if sessions:
            ps = max(sessions)
            agg = {}
            for r in self.program:
                if int(r["session"]) == ps and r["fiscal_year"] == fy and r["agency_id"] == aid:
                    key = (r["program_id"], r["program"])
                    p = agg.setdefault(key, {"gf": 0.0, "all": 0.0, "types": set()})
                    p["all"] += float(r["amount"])
                    if r["fund"] == "General":
                        p["gf"] += float(r["amount"])
                    if r["category"]:
                        p["types"].add("Agency Operations" if r["category"] == "Operations" else r["category"])
            for (pid, pname), p in sorted(((k, v) for k, v in agg.items() if v["all"]), key=lambda kv: -kv[1]["all"]):
                programs.append({"id": pid, "name": pname or "Program name not printed", "types": ", ".join(sorted(p["types"])),
                                 "gf": short(p["gf"]) if p["gf"] else "", "all": short(p["all"])})
        mix = [{"fund": c_, "value": short(now.get(c_, 0)), "share": f"{100 * now.get(c_, 0) / tot:.0f}%",
                "w": round(100 * now.get(c_, 0) / tot, 1)} for c_ in cols if tot and now.get(c_, 0) > 0]
        return {"id": aid, "name": name, "fy": fy, "prev": prev, "lead": "",
                "tiles": [{"short": f"All funds, {fy}", "value": short(tot), "tone": "", "meta": f"{short(tot0)} in {prev}"},
                          {"short": "Change from last year", "value": c, "tone": tone(c), "meta": f"{prev} to {fy}, all funds"},
                          {"short": f"General Fund, {fy}", "value": short(gf), "tone": "",
                           "meta": f"{100 * gf / gf_all:.1f}% of all General Fund appropriations" if gf_all and gf else "no General Fund appropriation"}],
                "cols": cols, "history": history, "programs": programs, "mix": mix}


def downloads():
    return {n: d for n, d in DOWNLOADS.items() if (BUNDLE / n).exists()}
