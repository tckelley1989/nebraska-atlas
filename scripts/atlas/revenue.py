"""The Revenue page: where the General Fund's money comes from, how the mix moved, and the laws that moved it.

Reads two files the pipeline pushes into the bundle:
  ledger_revenue.csv        net receipts by tax for every fiscal year (actual, then the current forecast)
  ledger_revenue_bills.csv  every session's revenue bills, as the Fiscal Office scored them when they passed
Inflation and population come from the overview's years, so every page uses the same adjustment.
"""
from collections import defaultdict

from .overview import BUNDLE, MINUS, _read, m1, s1

FILES = ["ledger_revenue.csv", "ledger_revenue_bills.csv"]
TAXES = [("individual", "Individual income tax", "income"), ("sales", "Sales and use tax", "sales"),
         ("corporate", "Corporate income tax", "corp"), ("misc", "Miscellaneous taxes and fees", "misc")]
FIRST = "FY1996-97"


def available() -> bool:
    return all((BUNDLE / n).exists() for n in FILES)


def pc(x, d=0):
    return f"{100 * x:.{d}f}%"


def sp(x):
    v = round(100 * x)
    return "0%" if v == 0 else ("+" if v > 0 else MINUS) + f"{abs(v)}%"


class Revenue:
    def __init__(self, O):
        self.O = O
        yrs = {y["fy"]: y for y in O.years}
        self.rows = []
        for r in _read("ledger_revenue.csv"):
            fy = r["fiscal_year"]
            if fy < FIRST or fy not in yrs:
                continue
            v = {k: float(r[k]) / 1e6 for k, _, _ in TAXES}
            self.rows.append({"fy": fy, "kind": r["kind"], **v, "total": sum(v.values()), "source": r["source"],
                              "adj": float(r["adjusted_growth"]) if r["adjusted_growth"] else None,
                              "rf": yrs[fy]["rf"], "pop": yrs[fy]["pop"]})
        self.bills = _read("ledger_revenue_bills.csv")

    def row(self, fy):
        return next(r for r in self.rows if r["fy"] == fy)

    # --- the stacked chart, drawn server-side once per view --------------------------------------

    def chart(self, view):
        R = self.rows
        n = len(R)
        X0, X1, Y0, Y1 = 64, 1190, 300, 24
        cw = (X1 - X0) / n
        val = {"nominal": lambda r, k: r[k], "real": lambda r, k: r[k] * r["rf"],
               "person": lambda r, k: r[k] * r["rf"] * 1e6 / r["pop"], "share": lambda r, k: 100 * r[k] / r["total"]}[view]
        top = max(sum(val(r, k) for k, _, _ in TAXES) for r in R)
        step = {"nominal": 1000, "real": 1000, "person": 500, "share": 25}[view]
        top = (int(top / step) + 1) * step if view != "share" else 100
        sy = lambda v: Y0 - v / top * (Y0 - Y1)
        unit = {"nominal": lambda v: m1(v), "real": lambda v: m1(v), "person": lambda v: f"${v:,.0f}", "share": lambda v: f"{v:.1f}%"}[view]
        bars = []
        for i, r in enumerate(R):
            acc = 0.0
            segs = []
            for k, lab, cls in TAXES:
                v = val(r, k)
                segs.append({"x": round(X0 + i * cw + 2, 1), "w": round(cw - 4, 1), "y": round(sy(acc + v), 1),
                             "h": round(sy(acc) - sy(acc + v), 1), "cls": cls})
                acc += v
            tip = f"{r['fy']} ({'forecast' if r['kind'] == 'forecast' else 'actual'}): " + "; ".join(
                f"{lab} {unit(val(r, k))}" for k, lab, _ in TAXES) + ("" if view == "share" else f"; total {unit(acc)}")
            bars.append({"segs": segs, "tip": tip, "est": r["kind"] == "forecast", "x": round(X0 + i * cw, 1), "w": round(cw, 1)})
        grid = [{"y": round(sy(v), 1), "label": (f"{v}%" if view == "share" else f"${v:,}" if view == "person" else f"${v / 1000:.0f}B")}
                for v in range(0, int(top) + 1, step)]
        xl = [{"x": round(X0 + (i + 0.5) * cw, 1), "label": "'" + r["fy"][7:9]} for i, r in enumerate(R) if i % 4 == 0 or i == n - 1]
        e0 = next((i for i, r in enumerate(R) if r["kind"] == "forecast"), n)
        return {"bars": bars, "grid": grid, "xl": xl, "est_x": round(X0 + e0 * cw, 1), "est_w": round(X1 - X0 - e0 * cw, 1)}

    # --- growth: the economy against the law ------------------------------------------------------

    def growth(self):
        R = self.rows
        pts = []
        for a, b in zip(R, R[1:]):
            pts.append({"fy": b["fy"], "adj": b["adj"], "act": 100 * (b["total"] / a["total"] - 1), "est": b["kind"] == "forecast"})
        X0, X1, Y0, Y1, lo, hi = 44, 1190, 236, 12, -20.0, 40.0
        cw = (X1 - X0) / len(pts)
        sy = lambda v: Y0 - (max(lo, min(hi, v)) - lo) / (hi - lo) * (Y0 - Y1)
        bars = [{"x": round(X0 + i * cw + 3, 1), "w": round(cw - 6, 1), "y": round(min(sy(p["adj"]), sy(0)), 1),
                 "h": round(abs(sy(p["adj"]) - sy(0)), 1), "est": p["est"],
                 "tip": f"{p['fy']}: economy {p['adj']:+.1f}%, as collected {p['act']:+.1f}%"} for i, p in enumerate(pts) if p["adj"] is not None]
        dots = [{"x": round(X0 + (i + 0.5) * cw, 1), "y": round(sy(p["act"]), 1),
                 "tip": f"{p['fy']}: as collected {p['act']:+.1f}%" + ("" if p["adj"] is None else f", economy {p['adj']:+.1f}%")} for i, p in enumerate(pts)]
        grid = [{"y": round(sy(v), 1), "label": f"{v:+d}%" if v else "0%", "zero": v == 0} for v in range(-20, 41, 10)]
        xl = [{"x": round(X0 + (i + 0.5) * cw, 1), "label": "'" + p["fy"][7:9]} for i, p in enumerate(pts) if i % 4 == 3 or i == len(pts) - 1]
        gaps = [p for p in pts if p["adj"] is not None and not p["est"]]
        big = sorted(gaps, key=lambda p: p["act"] - p["adj"])[:3]
        return {"bars": bars, "dots": dots, "grid": grid, "xl": xl,
                "lows": [{"fy": p["fy"], "gap": f"{p['act'] - p['adj']:+.1f}"} for p in big]}

    # --- the laws ---------------------------------------------------------------------------------

    def sessions(self):
        by = defaultdict(list)
        for b in self.bills:
            by[b["report"]].append(b)
        out = []
        for rep in sorted(by, key=lambda r: (r[:4], r), reverse=True):
            rows = by[rep]
            fys = sorted({r["fiscal_year"] for r in rows})
            items = defaultdict(dict)
            meta = {}
            for r in rows:
                key = (int(r["item"]), r["label"])
                items[key][r["fiscal_year"]] = float(r["value"]) / 1e6
                meta[key] = r
            lines = []
            for key in sorted(items):
                r = meta[key]
                lines.append({"label": r["label"], "kind": r["kind"], "tax": r["tax"],
                              "cells": [s1(items[key].get(f)) if f in items[key] else "—" for f in fys],
                              "tones": [("up" if (items[key].get(f) or 0) > 0.05 else "down" if (items[key].get(f) or 0) < -0.05 else "") for f in fys]})
            tax = lambda f: sum(v.get(f, 0) for k, v in items.items() if meta[k]["kind"] != "transfer")
            last = fys[-1]
            title = ("2024 special session" if rep == "2024s" else f"{rep} session")
            out.append({"id": "s" + rep, "title": title, "fys": fys, "lines": lines, "last": last, "net": s1(tax(last)),
                        "tone": "up" if tax(last) > 0.05 else "down" if tax(last) < -0.05 else "",
                        "n": sum(1 for l in lines if l["kind"] == "bill"), "source": rows[0]["table_title"][:90]})
        return out

    def largest(self, k=10):
        best = defaultdict(dict)
        for b in self.bills:
            if b["kind"] != "bill":
                continue
            # a bill split across tax rows (LB 34: individual and corporate) counts once, summed
            d = best[(b["report"], b["bill"] or b["label"])]
            d.setdefault("_label", b["label"])
            d[b["fiscal_year"]] = d.get(b["fiscal_year"], 0.0) + float(b["value"]) / 1e6
        rows = []
        for (rep, _), d in best.items():
            lab = d.pop("_label")
            last = max(d)
            rows.append({"session": "2024 special" if rep == "2024s" else rep, "label": lab, "fy": last, "v": d[last]})
        rows.sort(key=lambda r: -abs(r["v"]))
        return [dict(r, value=s1(r["v"]), tone="up" if r["v"] > 0 else "down") for r in rows[:k]]

    # --- the page ---------------------------------------------------------------------------------

    def page(self):
        now = next(r for r in reversed(self.rows) if r["fy"] == "FY2026-27")
        base, first = self.row("FY2018-19"), self.row(FIRST)
        cards = [{"k": "Net receipts, FY2026-27 forecast", "v": m1(now["total"]), "cls": "ink",
                  "sub": f"{sp(now['total'] / base['total'] - 1)} since FY2018-19; {sp(now['total'] * now['rf'] / (base['total'] * base['rf']) - 1)} after inflation"}]
        for k, lab, cls in TAXES:
            cards.append({"k": lab, "v": pc(now[k] / now["total"]), "cls": cls, "sub": f"of receipts, {m1(now[k])}"})
        mix = [{"label": lab, "cls": cls, "a": pc(first[k] / first["total"], 1), "b": pc(base[k] / base["total"], 1), "c": pc(now[k] / now["total"], 1)}
               for k, lab, cls in TAXES]
        last_actual = max(r["fy"] for r in self.rows if r["kind"] == "actual")
        return {"cards": cards, "mix": mix, "views": {v: self.chart(v) for v in ("nominal", "real", "person", "share")},
                "growth": self.growth(), "sessions": self.sessions(), "largest": self.largest(), "last_actual": last_actual,
                "forecast_src": next(r["source"] for r in self.rows if r["kind"] == "forecast").split(" http")[0],
                "taxes": [{"label": lab, "cls": cls} for _, lab, cls in TAXES], "first": FIRST,
                "gaps": [s for s in ("2013",) if not any(b["report"] == s for b in self.bills)]}



DOWNLOADS = {"ledger_revenue.csv": "Net receipts by tax, every fiscal year, actual and forecast",
             "ledger_revenue_bills.csv": "Every session's revenue bills, as the Fiscal Office scored them when they passed"}


def downloads():
    return {n: d for n, d in DOWNLOADS.items() if (BUNDLE / n).exists()}
