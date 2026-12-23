"""The Transfers page: the second door out of the General Fund, and the Cash Reserve.

Reads from the bundle:
  ledger_transfers.csv      General Fund transfers out by receiving fund, every fiscal year (Fiscal Office Table 13)
  ledger_cash_reserve.csv   the Cash Reserve Fund's history (Fiscal Office Table 5)
The current year's appropriations and transfers come from the overview, so the two doors match the status sheet.
"""
from collections import defaultdict

from .overview import BUNDLE, CUR, _read, m1, s1

FILES = ["ledger_transfers.csv", "ledger_cash_reserve.csv"]

# What each fund is, from the law that created it (Fiscal Office budget reports, 2007, 2023 and the 2024 special session)
FUNDS = [
    ("School Property Tax Relief Fund", "sptr", "School District Property Tax Relief Credit Fund", "LB 34, 2024 special session",
     "Property owners, as a credit on each school district property tax bill, paid through the counties",
     "$750M set in law for FY2024-25; later years by legislative intent", "Tax relief: lowers a bill someone else levies"),
    ("Property Tax Credit Fund", "ptc", "Property Tax Credit Fund", "LB 367, 2007",
     "Every property owner, as a credit on the property tax statement",
     "Set by the Legislature, which may also move money back to the General Fund", "Tax relief: lowers a bill someone else levies"),
    ("Community College Future Fund", "ccff", "Community College Future Fund", "LB 243, 2023",
     "The six community college areas, in place of the operating levy the law took away",
     "Formula: last year's amount plus 3.5% or the growth in reimbursable educational units, whichever is greater",
     "Aid: replaces a local property tax"),
    ("Education Future Fund", "eff", "Education Future Fund", "LB 681, 2023 (uses added by LB 705)",
     "School districts: foundation aid and special education, appropriated from the fund (LB 583, 2023)",
     "$1B set in law for FY2023-24 and $250M a year after", "Aid: works like an appropriation"),
]
OTHER = ("other", "All other funds")


def available() -> bool:
    return all((BUNDLE / n).exists() for n in FILES)


class Transfers:
    def __init__(self, O):
        self.O = O
        yrs = {y["fy"]: y for y in O.years}
        by = defaultdict(dict)
        for r in _read("ledger_transfers.csv"):
            by[r["fiscal_year"]][r["fund"]] = float(r["value"]) / 1e6
        self.src = _read("ledger_transfers.csv")[0]["source"]
        self.rows = []
        for fy in sorted(by):
            d = by[fy]
            named = {cls: max(0.0, d.get(f, 0.0)) for f, cls, *_ in FUNDS}
            tot = d.get("Total", sum(named.values()))
            y = yrs.get(fy)
            self.rows.append({"fy": fy, **named, "other": max(0.0, tot - sum(named.values())), "total": tot,
                              "rf": y["rf"] if y else None, "receipts": y["receipts"] if y else None,
                              "est": bool(y) and y["status"] == "estimate"})
        self.cr = [{k: (float(v) / 1e6 if k in ("begin", "deposits", "automatic", "general_fund", "other_funds", "cash_flow", "end") else v)
                    for k, v in r.items()} for r in _read("ledger_cash_reserve.csv")]

    def row(self, fy):
        return next(r for r in self.rows if r["fy"] == fy)

    def chart(self, view):
        R = [r for r in self.rows if view == "nominal" or r["rf"]]
        n = len(R)
        X0, X1, Y0, Y1 = 64, 1190, 280, 20
        cw = (X1 - X0) / n
        val = (lambda r, v: v) if view == "nominal" else (lambda r, v: v * r["rf"])
        top = max(val(r, r["total"]) for r in R)
        top = (int(top / 500) + 1) * 500
        sy = lambda v: Y0 - v / top * (Y0 - Y1)
        keys = [(cls, name) for _, cls, name, *_ in FUNDS] + [OTHER]
        bars = []
        for i, r in enumerate(R):
            acc, segs = 0.0, []
            for cls, _ in keys:
                v = val(r, r[cls])
                if v > 0.05:
                    segs.append({"x": round(X0 + i * cw + 2, 1), "w": round(cw - 4, 1), "y": round(sy(acc + v), 1), "h": round(sy(acc) - sy(acc + v), 1), "cls": cls})
                acc += v
            tip = f"{r['fy']}{' (estimate)' if r['est'] else ''}: total {m1(val(r, r['total']))}" + "".join(
                f"; {name} {m1(val(r, r[cls]))}" for cls, name in keys if r[cls] > 0.05)
            bars.append({"segs": segs, "tip": tip, "est": r["est"], "x": round(X0 + i * cw, 1), "w": round(cw, 1)})
        grid = [{"y": round(sy(v), 1), "label": "$0" if not v else f"${v / 1000:.1f}B"} for v in range(0, int(top) + 1, 500)]
        xl = [{"x": round(X0 + (i + 0.5) * cw, 1), "label": "'" + r["fy"][7:9]} for i, r in enumerate(R) if i % 4 == 1 or i == n - 1]
        e0 = next((i for i, r in enumerate(R) if r["est"]), n)
        return {"bars": bars, "grid": grid, "xl": xl, "est_x": round(X0 + e0 * cw, 1), "est_w": round(X1 - X0 - e0 * cw, 1)}

    def reserve_chart(self):
        R = [r for r in self.cr if r["fiscal_year"] >= "FY1996-97"]
        n = len(R)
        X0, X1, Y0, Y1 = 64, 1130, 250, 20
        cw = (X1 - X0) / n
        top = 1800.0
        sy = lambda v: Y0 - v / top * (Y0 - Y1)
        py = lambda p: Y0 - p / 36.0 * (Y0 - Y1)
        bars = [{"x": round(X0 + i * cw + 3, 1), "w": round(cw - 6, 1), "y": round(sy(r["end"]), 1), "h": round(Y0 - sy(r["end"]), 1),
                 "est": r["kind"] == "estimate", "tip": f"{r['fiscal_year']}{' (estimate)' if r['kind'] == 'estimate' else ''}: ends at {m1(r['end'])}, {r['pct_spending']}% of spending"}
                for i, r in enumerate(R)]
        line = " ".join(("M" if i == 0 else "L") + f"{X0 + (i + 0.5) * cw:.1f} {py(float(r['pct_spending'])):.1f}" for i, r in enumerate(R))
        grid = [{"y": round(sy(v), 1), "label": f"${v / 1000:.2f}B".replace(".00B", "B").replace("0B", "B") if v else "$0", "pct": f"{int(v / 50)}%"} for v in range(0, 1801, 450)]
        xl = [{"x": round(X0 + (i + 0.5) * cw, 1), "label": "'" + r["fiscal_year"][7:9]} for i, r in enumerate(R) if i % 4 == 0 or i == n - 1]
        return {"bars": bars, "line": line, "grid": grid, "xl": xl}

    def page(self):
        cur, nxt = self.O.year(CUR), self.O.year("FY2028-29")
        approps_law = cur["approps"] - cur["pending"]
        r19, r27, r29 = self.row("FY2018-19"), self.row(CUR), self.row("FY2028-29")
        share = lambda r: r["total"] / r["receipts"] if r["receipts"] else None
        funds = []
        for f, cls, name, law, who, how, kind in FUNDS:
            first = next((r["fy"] for r in self.rows if r[cls] > 0.05), None)
            funds.append({"cls": cls, "name": name, "law": law, "who": who, "how": how, "kind": kind, "first": first,
                          "now": m1(r27[cls]), "later": m1(r29[cls])})
        cr = self.cr
        drawn = [r for r in cr if r["kind"] == "actual" and r["other_funds"] < -100]
        rows = [{"fy": r["fiscal_year"] + (" est." if r["kind"] == "estimate" else ""), "begin": m1(r["begin"]),
                 "auto": s1(r["automatic"] + r["deposits"]), "gf": s1(r["general_fund"]), "other": s1(r["other_funds"] + r["cash_flow"]),
                 "end": m1(r["end"]), "pct": f"{float(r['pct_spending']):.1f}%"} for r in reversed(cr)]
        # the status sheet's Education Future Fund shortfall line, latest vintage, if it has one for FY2028-29
        eff_short = None
        if (BUNDLE / "ledger_status_lines.csv").exists():
            sl = _read("ledger_status_lines.csv")
            last = max(r["vintage"] for r in sl)
            v = [float(r["value"]) for r in sl if r["vintage"] == last and r["fiscal_year"] == "FY2028-29"
                 and r["label"] == "Education Future Fund Shortfall"]
            if v and v[0]:
                eff_short = m1(abs(v[0]) / 1e6)
        return {
            "eff_short": eff_short,
            "doors": {"approps": m1(approps_law), "transfers": m1(cur["transfers"]), "pending": m1(cur["pending"])},
            "cards": [
                {"k": "Transferred out, " + CUR, "v": m1(cur["transfers"]), "sub": f"{s1(cur['transfers'] - r19['total'])} from FY2018-19"},
                {"k": "Share of net receipts, " + CUR, "v": f"{100 * cur['transfers'] / cur['receipts']:.1f}%", "sub": f"{100 * share(r19):.1f}% in FY2018-19"},
                {"k": "Estimated for FY2028-29", "v": m1(nxt["transfers"]), "sub": f"{s1(nxt['transfers'] - cur['transfers'])} from {CUR}"}],
            "views": {v: self.chart(v) for v in ("nominal", "real")}, "funds": funds,
            "keys": [{"cls": cls, "label": name} for _, cls, name, *_ in FUNDS] + [{"cls": OTHER[0], "label": OTHER[1]}],
            "reserve": self.reserve_chart(), "cr_rows": rows,
            "cr_now": m1((self.O.led.line("6", CUR, "cash_reserve") or next(r for r in cr if r["fiscal_year"] == CUR)["end"] * 1e6) / 1e6),
            "cr_later": m1((self.O.led.line("6", "FY2028-29", "cash_reserve") or 0) / 1e6), "as_of": self.O.led.as_of_text(),
            "cr_peak": max(cr, key=lambda r: r["end"]), "cr_peak_v": m1(max(r["end"] for r in cr)), "drawn": [{"fy": r["fiscal_year"], "v": m1(-r["other_funds"])} for r in drawn[-3:]],
            "src": self.src.split(",")[0] + "," + self.src.split(",")[1] if "," in self.src else self.src,
            "cr_src": cr[0]["source"],
        }


DOWNLOADS = {"ledger_cash_reserve.csv": "The Cash Reserve Fund, every year since FY1983-84: deposits, transfers in and out, ending balance"}


def downloads():
    return {n: d for n, d in DOWNLOADS.items() if (BUNDLE / n).exists()}


# Departments whose aid also arrives by cash transfer
DEPT_FUNDS = {"013": ("eff", "Education Future Fund", "Since FY2023-24, part of foundation aid and special education is paid from the Education Future Fund instead of by appropriation."),
              "083": ("ccff", "Community College Future Fund", "Since FY2024-25, the colleges get the Community College Future Fund in place of the operating levy the law took away.")}


def dept_xfer(T, no, approp):
    if T is None or no not in DEPT_FUNDS:
        return None
    cls, fund, note = DEPT_FUNDS[no]
    v = T.row(CUR)[cls]
    return {"fy": CUR, "fund": fund, "note": note, "app": m1(approp), "xfer": m1(v), "total": m1(approp + v)}


def dept_xfers(T):
    """Aid that reaches a department by cash transfer, by fiscal year, for Overview.dept_growth."""
    if T is None:
        return {}
    return {no: (fund, {r["fy"]: r[cls] for r in T.rows}) for no, (cls, fund, _) in DEPT_FUNDS.items()}
