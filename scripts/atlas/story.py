"""How did we get here: the front page's account of the General Fund gap, from public state budget documents.

Reads six files the pipeline copies from nebraska-economy (sources/lfo_budget), plus the Fiscal Office status
already in the bundle (state_gf_status.csv, read through ledger.Ledger):

  ledger_bridge.csv        receipts, transfers out, appropriations and one-time adjustments by fiscal year, with
                           real (FY2025-26 dollars, BEA state and local price index) and per-resident columns
  ledger_revisions.csv     each two-year budget's ending excess (shortfall) from the 3% reserve, vintage to vintage,
                           split into categories that add to the printed change
  ledger_estimates.csv     every printed estimate of each budget's ending excess (shortfall)
  ledger_ongoing.csv       the Fiscal Office's "On-Going Revenues vs Appropriations" line, by vintage
  ledger_property_tax.csv  local property taxes levied (Department of Revenue) beside General Fund transfers to the
                           two property tax credit funds
  ledger_transfers.csv     General Fund transfers out by fund and fiscal year (Fiscal Office Tables 12 and 13)

Every figure shown is read or computed here; the templates add no numbers. Words that judge are left out: the page
states what moved and by how much.
"""
import csv
from collections import defaultdict
from pathlib import Path

from .fmt import MINUS

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / "data" / "bundle"
FILES = ("ledger_bridge.csv", "ledger_revisions.csv", "ledger_estimates.csv", "ledger_ongoing.csv",
         "ledger_property_tax.csv", "ledger_transfers.csv")
DOWNLOADS = {
    "ledger_bridge.csv": "General Fund receipts, transfers out, one-time adjustments, appropriations and the yearly balance by fiscal year, from the Fiscal Office's reports, in dollars of each year, FY2025-26 dollars and per resident.",
    "ledger_revisions.csv": "Each two-year budget's ending excess or shortfall against the 3% minimum reserve, from one Fiscal Office version to the next, split into the parts that moved it.",
    "ledger_estimates.csv": "Every estimate the Fiscal Office printed of each two-year budget's ending excess or shortfall, since 1997.",
    "ledger_ongoing.csv": "The Fiscal Office's own comparison of ongoing revenues with appropriations, by version and fiscal year.",
    "ledger_property_tax.csv": "Local property taxes levied by tax year (Department of Revenue) beside General Fund transfers to the two property tax credit funds.",
    "ledger_transfers.csv": "General Fund transfers out by receiving fund and fiscal year.",
}
BASES = ("FY2018-19", "FY2022-23")
TARGET = "FY2026-27"
RELIEF = ("School Property Tax Relief Fund", "Property Tax Credit Fund")


def _read(name):
    with open(BUNDLE / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def available() -> bool:
    return all((BUNDLE / n).exists() for n in FILES)


def signed(x: float, unit: str = "") -> str:
    """+$416, −$225: a change, always signed, rounded to whole units."""
    n = round(x)
    if n == 0:
        return f"$0{unit}"
    return ("+" if n > 0 else MINUS) + f"${abs(n):,}{unit}"


def level(x: float, unit: str = "M") -> str:
    """$1,999M or −$1,999M: a level, signed only when negative."""
    n = round(x)
    return (MINUS if n < 0 else "") + f"${abs(n):,}{unit}"


def tone(x: float) -> str:
    return "up" if round(x) > 0 else "down" if round(x) < 0 else ""


def vintage_name(v: str, short=False) -> str:
    if len(v) == 10:  # a saved status sheet, named by the day it was saved
        return "Dec. 2026 sheet" if short else "the December 4, 2026 status sheet"
    if v.endswith("s"):
        return f"{v[:4]} special session" if not short else f"{v[:4]} special"
    return v if short else f"the {v} session"


def bars(items, scale=None):
    """Diverging bars: each item gets a width (share of the largest) and a side."""
    mx = scale or max(1.0, *(abs(v) for _, v in items))
    return [{"label": k, "value": signed(v), "tone": tone(v), "w": round(100 * abs(v) / mx, 1),
             "side": "neg" if v < 0 else "pos"} for k, v in items]


# The bridge file's current year comes from the last budget report. When the Fiscal Office posts a newer status, the
# front page, the statement and the year pages use it, so this page must too: use_status() puts that status's
# lines in the current year's row, in dollars of the year, FY2025-26 dollars and per resident, with the same
# deflator and population the year pages use. Without it the site would show two splits of the same change.
STATUS_COLS = {"net_receipts": "receipts", "transfers_out": "transfers", "other_revenue_adjustments": "other",
               "gf_appropriations": "approps", "gf_net_revenues": "netrev"}


class Story:
    def __init__(self, led, O=None):
        self.led = led
        self.bridge = {r["fiscal_year"]: r for r in _read("ledger_bridge.csv")}
        if O is not None:
            self.use_status(O)
        self.rev = _read("ledger_revisions.csv")
        self.est = _read("ledger_estimates.csv")
        self.ongoing = _read("ledger_ongoing.csv")
        self.ptax = _read("ledger_property_tax.csv")
        self.transfers = defaultdict(dict)
        for r in _read("ledger_transfers.csv"):
            self.transfers[r["fiscal_year"]][r["fund"]] = float(r["value"])

    def use_status(self, O):
        y = O.year(TARGET)
        row = dict(self.bridge[TARGET])
        vals = {c: y[k] * 1e6 for c, k in STATUS_COLS.items()}
        vals["balance"] = vals["gf_net_revenues"] - vals["gf_appropriations"]
        for c, v in vals.items():
            row[c] = v
            row[c + "_real"] = v * y["rf"]
            row[c + "_real_per_resident"] = v * y["rf"] / y["pop"]
        row["population"] = y["pop"]
        row["source_report"] = f"status {O.front()['as_of']}"
        self.bridge[TARGET] = row
        self.status_as_of = O.front()["as_of"]

    def b(self, fy, col):
        return float(self.bridge[fy][col] or 0)

    # --- how did we get here --------------------------------------------------------------------

    def bridge_parts(self, base):
        """Effect on the yearly balance per resident, FY2025-26 dollars, from base to TARGET. Adds to the net."""
        d = lambda c: self.b(TARGET, c + "_real_per_resident") - self.b(base, c + "_real_per_resident")
        parts = [("Receipts", d("net_receipts")), ("Transfers out", -d("transfers_out")),
                 ("Appropriations", -d("gf_appropriations")), ("One-time adjustments", d("other_revenue_adjustments"))]
        net = d("balance")
        return parts, net

    def how(self):
        cols = []
        for base in BASES:
            parts, net = self.bridge_parts(base)
            nom = lambda c: (self.b(TARGET, c) - self.b(base, c)) / 1e6
            appr_r = -dict(parts)["Appropriations"]
            both_r = appr_r + (-dict(parts)["Transfers out"])
            cols.append({"base": base, "parts": [{"label": k, "value": signed(v), "tone": tone(v)} for k, v in parts],
                         "bars": bars(parts + [("Change in the yearly balance", net)], 700), "net": signed(net), "net_raw": net,
                         "check": abs(sum(v for _, v in parts) - net) < 0.6,
                         "appr_real": signed(appr_r), "both_real": signed(both_r),
                         "appr_nom": signed(nom("gf_appropriations"), "M"),
                         "both_nom": signed(nom("gf_appropriations") + nom("transfers_out"), "M"),
                         "without_one_time": signed(net - dict(parts)["One-time adjustments"])})
        t = self.transfers
        base = BASES[0]
        pop0, pop1 = self.b(base, "population"), self.b(TARGET, "population")
        # implied price change: nominal over real, at the two years
        price = (self.b(TARGET, "gf_appropriations") / self.b(TARGET, "gf_appropriations_real")) / \
                (self.b(base, "gf_appropriations") / self.b(base, "gf_appropriations_real"))
        facts = {
            "transfers_then": level(self.b(base, "transfers_out") / 1e6), "transfers_now": level(self.b(TARGET, "transfers_out") / 1e6),
            "relief_now": level(sum(t[TARGET].get(f, 0) for f in RELIEF) / 1e6),
            "ccff_now": level(t[TARGET].get("Community College Future Fund", 0) / 1e6),
            "eff_now": level(t[TARGET].get("Education Future Fund", 0) / 1e6),
            "receipts_nom": level((self.b(TARGET, "net_receipts") - self.b(base, "net_receipts")) / 1e6),
            "appr_then": level(self.b(base, "gf_appropriations") / 1e6), "appr_now": level(self.b(TARGET, "gf_appropriations") / 1e6),
            "appr_pct": f"{100 * (self.b(TARGET, 'gf_appropriations') / self.b(base, 'gf_appropriations') - 1):.0f}%",
            "price_pct": f"{100 * (price - 1):.0f}%", "pop_pct": f"{100 * (pop1 / pop0 - 1):.1f}%",
            "one_time_now": level(self.b(TARGET, "other_revenue_adjustments") / 1e6),
        }
        return {"cols": cols, "target": TARGET, "facts": facts, "projected": self.bridge[TARGET]["adjust_basis"] != "observed"}

    # --- how each budget moved -------------------------------------------------------------------

    def budgets(self):
        by = defaultdict(list)
        for r in self.rev:
            by[r["biennium_first_year"]].append(r)
        est = defaultdict(list)
        for e in self.est:
            est[e["biennium_end"]].append(e)
        out = []
        for fy in sorted(by):
            rows = sorted(by[fy], key=lambda r: r["from_vintage"])
            y = int(fy[2:6])
            end = f"FY{y + 1}-{(y + 2) % 100:02d}"
            steps, tot = [], defaultdict(float)
            for r in rows:
                f = lambda k: float(r[k]) / 1e6
                rev = f("change_receipts") + f("change_transfers_out") + f("change_transfers_in_and_other")
                sp = sum(f(k) for k in ("change_appropriation_base", "change_session_actions", "change_projected_growth",
                                        "change_pending_requests"))
                parts = {"Revenue": rev, "Cash Reserve transfers": f("change_cash_reserve_transfers"), "Spending": sp,
                         "Opening balance": f("change_beginning_cash") + f("change_opening_adjustments"),
                         "Reserve rule": f("change_reserve_requirement")}
                for k, v in parts.items():
                    tot[k] += v
                listed = r["revenue_law_listed"] == "True"
                law = f("of_which_revenue_law") if listed else None
                if listed:
                    tot["law"] += law
                    tot["law_n"] += 1
                steps.append({"when": f"{vintage_name(r['from_vintage'], True)} to {vintage_name(r['to_vintage'], True)}",
                              "cells": [{"v": signed(v), "tone": tone(v)} for v in parts.values()],
                              "law": signed(law) if listed else "in receipts", "law_tone": tone(law) if listed else "",
                              "change": signed(f("change_variance")), "change_tone": tone(f("change_variance")),
                              "after": level(f("variance_to")), "after_tone": tone(f("variance_to")),
                              "check": abs(sum(parts.values()) - f("change_variance")) < 1.0})
            e = sorted(est[end], key=lambda x: x["vintage"])
            path = [float(x["value"]) / 1e6 for x in e]
            first, last = float(rows[0]["variance_from"]) / 1e6, float(rows[-1]["variance_to"]) / 1e6
            closed = e[-1]["closed"] == "True" if e else False
            out.append({"id": fy, "name": f"{y}-{(y + 2) % 100:02d}", "years": f"{fy} and {end}",
                        "first": level(path[0] if path else first), "last": level(path[-1] if path else last),
                        "first_raw": path[0] if path else first, "last_raw": path[-1] if path else last,
                        "first_when": vintage_name(e[0]["vintage"], True) if e else "", "last_when": vintage_name(e[-1]["vintage"], True) if e else "",
                        "path": path, "closed": closed, "steps": steps,
                        "bars": bars([(k, tot[k]) for k in ("Revenue", "Cash Reserve transfers", "Spending", "Opening balance", "Reserve rule")]),
                        "law": signed(tot["law"]) if tot["law_n"] else "", "law_n": int(tot["law_n"]), "n": len(steps),
                        "table_last": level(float(rows[-1]["variance_to"]) / 1e6),
                        "table_short": abs((path[-1] if path else last) - last) >= 0.5})
        # positions on one shared scale for the strip of estimates
        lo, hi = -2100.0, 1600.0
        x = lambda v: round(100 * (min(max(v, lo), hi) - lo) / (hi - lo), 2)
        for o in out:
            o["x_first"], o["x_last"] = x(o["first_raw"]), x(o["last_raw"])
            o["x_marks"] = [x(v) for v in o["path"][1:-1]]
            o["x_left"], o["x_w"] = min(o["x_first"], o["x_last"]), round(abs(o["x_last"] - o["x_first"]), 2)
            o["move_tone"] = tone(o["last_raw"] - o["first_raw"]) if o["closed"] else ""
        done = [o for o in out if o["closed"]]
        moves = sorted(abs(o["last_raw"] - o["first_raw"]) for o in done)
        n = len(moves)
        median = (moves[n // 2] if n % 2 else (moves[n // 2 - 1] + moves[n // 2]) / 2) if n else 0
        return {"budgets": out, "zero_x": x(0), "median": level(median), "n_done": n,
                "n_better": sum(1 for o in done if o["last_raw"] > o["first_raw"]),
                "n_worse": sum(1 for o in done if o["last_raw"] < o["first_raw"])}

    # --- one-time or every year --------------------------------------------------------------

    def ongoing_years(self):
        latest = {}
        for r in self.ongoing:
            if r["fiscal_year"] not in latest or r["vintage"] > latest[r["fiscal_year"]]["vintage"]:
                latest[r["fiscal_year"]] = r
        rows = []
        for fy in sorted(latest):
            v = float(latest[fy]["value"]) / 1e6
            vint = latest[fy]["vintage"]
            if len(vint) == 10:          # the current status sheet: take out requests that are not law yet
                v += self._pending(fy)
            # an estimate when the version was printed before the year closed (June 30 of its end year)
            end_year, vy = int(fy[2:6]) + 1, int(vint[:4])
            est = end_year > vy if len(vint) == 10 else end_year >= vy  # reports print by summer; the sheet in December
            rows.append({"fy": fy, "short": "'" + fy[7:9], "v": v, "value": signed(v), "tone": tone(v), "est": est,
                         "h": round(abs(v) / 10)})
        return rows

    def _pending(self, fy):
        """Agency requests on the latest sheet that are not law yet (lines 19-20), $M; the site leads with current law."""
        L = self.led
        return sum(v for (s, ln, item, y), v in L.status.items() if s == "general_fund" and ln in ("19", "20") and y == fy) / 1e6

    # --- how big is the gap -------------------------------------------------------------------

    def size(self):
        L = self.led
        y1, y2 = "FY2027-28", "FY2028-29"
        p0, p1, p2 = self._pending("FY2026-27"), self._pending(y1), self._pending(y2)
        gap = L.line("25", y2) / 1e6 + p0 + p1 + p2     # current law: without the pending requests
        appr = (L.line("21", y1) + L.line("21", y2)) / 1e6 - p1 - p2
        rev = (L.line("14", y1) + L.line("14", y2)) / 1e6
        pop = self.b(TARGET, "population")
        pend = {item: (L.status.get(("general_fund", ln, item, y1), 0) + L.status.get(("general_fund", ln, item, y2), 0)) / 1e6
                for (s, ln, item, y) in L.status if s == "general_fund" and ln in ("19", "20") and y == y2}
        ongoing = (L.line("33", y1) + L.line("33", y2)) / 1e6 + p1 + p2 if L.line("33", y1) is not None else None
        relief = sum(self.transfers[y].get(f, 0) for y in (y1, y2) for f in RELIEF) / 1e6
        crf = L.line("6", y2, "cash_reserve") / 1e6
        items = [("The shortfall against the reserve, end of FY2028-29, under current law", -gap, True),
                 ("Transfers to the two property tax credit funds, both years", relief, False)]
        if ongoing is not None:
            items.append(("Ongoing revenues short of appropriations, both years", -ongoing, False))
        items.append(("Cash Reserve Fund balance projected for June 30, 2029", crf, False))
        items += [(f"{k}, both years (a request, not law yet)", v, False) for k, v in sorted(pend.items(), key=lambda kv: -kv[1])]
        mx = max(v for _, v, _ in items)
        return {"gap": level(gap), "share_appr": f"{100 * -gap / appr:.1f}%", "appr": level(appr), "share_rev": f"{100 * -gap / rev:.1f}%",
                "rev": level(rev), "per_res": f"${round(-gap * 1e6 / pop):,}", "pop_fy": TARGET,
                "rows": [{"label": k, "value": level(v), "w": round(100 * v / mx, 1), "ref": ref} for k, v, ref in items],
                "as_of": L.as_of_text()}

    # --- property tax relief, counted both ways ----------------------------------------------------

    def property_tax(self):
        rows = [r for r in self.ptax if r["gf_transfers_to_relief_funds_m"]]
        mx = max(float(r["taxes_levied_m"]) for r in rows)
        bars_ = [{"y": r["tax_year"], "short": "'" + r["tax_year"][2:], "lev": float(r["taxes_levied_m"]),
                  "cr": float(r["gf_transfers_to_relief_funds_m"]),
                  "h_lev": round(100 * float(r["taxes_levied_m"]) / mx, 1),
                  "h_cr": round(100 * float(r["gf_transfers_to_relief_funds_m"]) / float(r["taxes_levied_m"]), 1)} for r in rows]
        a, z = next(r for r in bars_ if r["y"] == "2018"), bars_[-1]
        return {"bars": bars_, "then_y": a["y"], "now_y": z["y"],
                "then_cr": level(a["cr"]), "now_cr": level(z["cr"]), "then_lev": f"${a['lev']:,.1f}M", "now_lev": f"${z['lev']:,.1f}M",
                "then_share": f"{100 * a['cr'] / a['lev']:.1f}%", "now_share": f"{100 * z['cr'] / z['lev']:.1f}%",
                "then_fy": f"FY{a['y']}-{(int(a['y']) + 1) % 100:02d}", "now_fy": f"FY{z['y']}-{(int(z['y']) + 1) % 100:02d}"}

    def page(self):
        return {"how": self.how(), "moved": self.budgets(), "ongoing": self.ongoing_years(), "size": self.size(),
                "ptax": self.property_tax(), "watch": WATCH}


WATCH = [
    ("Jan. 6, 2027", "Legislature convenes, 110th Legislature, first session", "The December 4 status sheet stays the starting point."),
    ("By Jan. 15", "Governor's budget recommendation", "A new version: the Governor's proposed appropriations and revenue changes against the same ledger."),
    ("February", "Forecasting Board revises the revenue forecast", "Receipts move for both budgets, and the revision tables show by how much."),
    ("Spring", "Appropriations Committee proposal, then floor debate", "Spending and transfer changes, scored by the Fiscal Office as they pass."),
    ("April", "Forecasting Board meets again (odd-numbered years)", "The last forecast before the budget is final."),
    ("Sine die", "Budget enacted; Fiscal Office post-session report", "The enacted FY2027-29 budget becomes the next version of every table here."),
    ("July 1, 2027", "FY2027-28 begins", "Monthly receipts start to show how the forecast holds."),
]


def downloads():
    return {n: d for n, d in DOWNLOADS.items() if (BUNDLE / n).exists()}
