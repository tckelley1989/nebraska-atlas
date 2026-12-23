"""The Local section: property taxes that local governments levy, and the share the state's credits pay.

Reads from the bundle:
  property_taxes.csv   taxable valuation and taxes levied by county (31000 = statewide), tax year and taxing authority
  credits.csv          state property tax credits by county, tax year and program, and whether each is certified or estimated
  deflators.csv        Midwest CPI-U, 2019 dollars, as the county pages use
  counties.csv         county names

The authority "schools" already includes school bond levies ("school_bonds" is a part of it, not an addition), so groups
are built from the other authorities and checked against the "total" row.
"""
import csv
from collections import defaultdict

from .overview import BUNDLE, m1

FILES = ["property_taxes.csv", "credits.csv", "deflators.csv", "counties.csv"]
GROUPS = [("schools", "School districts", ("schools",)),
          ("county", "Counties", ("county",)),
          ("cities", "Cities and villages", ("cities",)),
          ("cc", "Community colleges", ("community_college",)),
          ("nrd", "Natural resources districts", ("nrd",)),
          ("other", "Fire districts, ESUs, townships and other", ("fire", "esu", "townships", "misc"))]
PROGRAMS = {"rptc": "Property Tax Credit", "sdptrc": "School district credit on the statement", "lb1107": "LB 1107 income tax credit"}
STATE = "31000"


def available() -> bool:
    return all((BUNDLE / n).exists() for n in FILES)


def _csv(name):
    with open(BUNDLE / name, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def pct(x):
    return f"{x:.1f}%"


def chg(x):
    return ("+" if x >= 0.05 else "−" if x <= -0.05 else "") + f"{abs(x):.1f}%"


class Local:
    def __init__(self):
        lev = defaultdict(dict)                         # (fips, year) -> authority -> dollars
        for r in _csv("property_taxes.csv"):
            lev[(r["fips"], int(r["tax_year"]))][r["authority"]] = float(r["taxes_levied"])
        cred = defaultdict(lambda: defaultdict(float))  # (fips, year) -> program -> dollars
        self.estimated = set()                          # (year, program) where any county amount is estimated
        for r in _csv("credits.csv"):
            k = (r["fips"], int(r["tax_year"]))
            cred[k][r["program"]] += float(r["amount"])
            if r["method"] == "estimated":
                self.estimated.add((int(r["tax_year"]), r["program"]))
        for (f, y), d in list(cred.items()):            # the statewide credits are the sum of the counties
            for p, v in d.items():
                cred[(STATE, y)][p] += v
        self.defl = {int(r["year"]): float(r["calendar_year_deflator"]) for r in _csv("deflators.csv")}
        self.names = {r["id"]: r["name"] for r in _csv("counties.csv")}
        self.years = sorted(y for f, y in lev if f == STATE)
        self.first, self.last = self.years[0], self.years[-1]
        self.rows, self.mismatch = {}, defaultdict(float)
        sub = self._subdivisions()
        self.from_list = set()                          # years whose types come from the Reference List
        for (f, y), d in lev.items():
            g = {k: sum(d.get(a, 0.0) for a in auths) for k, _, auths in GROUPS}
            total = d["total"]
            gap = total - sum(g.values())
            if abs(gap) > 1.0 and (f, y) in sub and abs(sum(sub[(f, y)].values()) - total) <= 1.0:
                # Revenue's history workbook doesn't add its types to its own total (tax year 2024 schools), but its
                # Reference List of every taxing subdivision does: take the types from the list.
                g = {k: sum(sub[(f, y)].get(a, 0.0) for a in auths) for k, _, auths in GROUPS}
                gap = 0.0
                self.from_list.add(y)
            if abs(gap) > 1.0:
                if y == self.last:   # the year the page leads with has to add up exactly
                    raise ValueError(f"property_taxes.csv: authorities don't add to the total for {f} {y}")
                if f == STATE:
                    self.mismatch[y] = gap
            c = dict(cred.get((f, y), {}))
            credits = sum(c.values())
            if credits > total:
                raise ValueError(f"credits exceed taxes levied for {f} {y}")
            self.rows[(f, y)] = {"total": total, "groups": g, "credits": credits, "programs": c, "net": total - credits,
                                 "bonds": d.get("school_bonds", 0.0)}

    @staticmethod
    def _subdivisions():
        """(fips, year) -> authority -> taxes levied, summed from local_subdivisions.csv; the state is the sum of counties."""
        out = defaultdict(lambda: defaultdict(float))
        if not (BUNDLE / "local_subdivisions.csv").exists():
            return out
        for r in _csv("local_subdivisions.csv"):
            k, v = int(r["tax_year"]), float(r["taxes_levied"])
            out[(r["fips"], k)][r["authority"]] += v
            out[(STATE, k)][r["authority"]] += v
        return out

    def real(self, v, y):
        return v * self.defl[y]

    def row(self, f, y):
        return self.rows[(f, y)]

    def change(self, f, key="total"):
        a, b = self.row(f, self.first), self.row(f, self.last)
        return 100 * (self.real(b[key], self.last) / self.real(a[key], self.first) - 1)

    # ------------------------------------------------------------------ charts
    def by_group_chart(self, view):
        Y = self.years
        n = len(Y)
        X0, X1, Y0, Y1 = 64, 1190, 280, 20
        cw = (X1 - X0) / n
        val = (lambda v, y: v / 1e6) if view == "nominal" else (lambda v, y: self.real(v, y) / 1e6)
        top = max(val(self.row(STATE, y)["total"], y) for y in Y)
        top = (int(top / 1000) + 1) * 1000
        sy = lambda v: Y0 - v / top * (Y0 - Y1)
        bars = []
        for i, y in enumerate(Y):
            r = self.row(STATE, y)
            acc, segs = 0.0, []
            for k, name, _ in GROUPS:
                v = val(r["groups"][k], y)
                segs.append({"x": round(X0 + i * cw + 4, 1), "w": round(cw - 8, 1), "y": round(sy(acc + v), 1),
                             "h": round(sy(acc) - sy(acc + v), 1), "cls": k})
                acc += v
            tip = f"{y}: {m1(val(r['total'], y))} levied" + "".join(f"; {name} {m1(val(r['groups'][k], y))}" for k, name, _ in GROUPS)
            bars.append({"segs": segs, "tip": tip, "x": round(X0 + i * cw, 1), "w": round(cw, 1)})
        grid = [{"y": round(sy(v), 1), "label": "$0" if not v else f"${v / 1000:.0f}B"} for v in range(0, int(top) + 1, 1000)]
        xl = [{"x": round(X0 + (i + 0.5) * cw, 1), "label": str(y)} for i, y in enumerate(Y)]
        return {"bars": bars, "grid": grid, "xl": xl}

    def credits_chart(self):
        Y = self.years
        n = len(Y)
        X0, X1, Y0, Y1 = 64, 1190, 250, 20
        cw = (X1 - X0) / n
        top = (int(max(self.row(STATE, y)["total"] for y in Y) / 1e9) + 1) * 1000
        sy = lambda v: Y0 - v / top * (Y0 - Y1)
        bars = []
        for i, y in enumerate(Y):
            r = self.row(STATE, y)
            cr, net = r["credits"] / 1e6, r["net"] / 1e6
            x, w = round(X0 + i * cw + 4, 1), round(cw - 8, 1)
            bars.append({"x": x, "w": w, "net_y": round(sy(net), 1), "net_h": round(Y0 - sy(net), 1),
                         "cr_y": round(sy(net + cr), 1), "cr_h": round(sy(net) - sy(net + cr), 1),
                         "share": pct(100 * cr / (cr + net)), "lx": round(X0 + (i + 0.5) * cw, 1), "ly": round(sy(net + cr) - 6, 1),
                         "tip": f"{y}: {m1(cr + net)} levied, {m1(cr)} paid by state credits, {m1(net)} left for owners"})
        grid = [{"y": round(sy(v), 1), "label": "$0" if not v else f"${v / 1000:.0f}B"} for v in range(0, int(top) + 1, 1000)]
        xl = [{"x": round(X0 + (i + 0.5) * cw, 1), "label": str(y)} for i in range(n) for y in [Y[i]]]
        return {"bars": bars, "grid": grid, "xl": xl}

    # ------------------------------------------------------------------ page
    def counties(self):
        out = []
        for f in sorted(self.names):
            if (f, self.last) not in self.rows:
                continue
            r = self.row(f, self.last)
            share = 100 * r["credits"] / r["total"] if r["total"] else 0.0
            ch = self.change(f)
            out.append({"fips": f, "name": self.names[f], "levied": m1(r["total"] / 1e6), "levied_n": round(r["total"]),
                        "credits": m1(r["credits"] / 1e6), "credits_n": round(r["credits"]), "share": pct(share), "share_n": round(share, 2),
                        "net": m1(r["net"] / 1e6), "net_n": round(r["net"]), "change": chg(ch), "change_n": round(ch, 2),
                        "schools": pct(100 * r["groups"]["schools"] / r["total"]), "schools_n": round(100 * r["groups"]["schools"] / r["total"], 2)})
        return out

    def page(self):
        y0, y = self.first, self.last
        s, s0 = self.row(STATE, y), self.row(STATE, y0)
        share = 100 * s["credits"] / s["total"]
        groups = [{"cls": k, "label": name, "v": m1(s["groups"][k] / 1e6), "share": pct(100 * s["groups"][k] / s["total"]),
                   "change": chg(100 * (self.real(s["groups"][k], y) / self.real(s0["groups"][k], y0) - 1))} for k, name, _ in GROUPS]
        programs = [{"label": PROGRAMS[p], "v": m1(v / 1e6), "est": (y, p) in self.estimated} for p, v in sorted(s["programs"].items(), key=lambda kv: -kv[1])]
        cs = self.counties()
        top_share = max(cs, key=lambda c: c["share_n"])
        low_share = min(cs, key=lambda c: c["share_n"])
        est_years = sorted({yy for yy, _ in self.estimated})
        return {
            "year": y, "first": y0, "n_counties": len(cs),
            "headline": f"Local governments levied {m1(s['total'] / 1e6)} in property taxes for {y}",
            "lead": f"State credits paid {m1(s['credits'] / 1e6)} of it, or {pct(share)}. Owners paid the other {m1(s['net'] / 1e6)}.",
            "cards": [
                {"k": f"Taxes levied, {y}", "v": m1(s["total"] / 1e6), "sub": f"{chg(self.change(STATE))} since {y0}, after inflation"},
                {"k": f"Paid by state credits, {y}", "v": m1(s["credits"] / 1e6), "sub": f"{pct(share)} of taxes levied"},
                {"k": f"Left for owners, {y}", "v": m1(s["net"] / 1e6), "sub": f"{chg(self.change(STATE, 'net'))} since {y0}, after inflation"}],
            "groups": groups, "bonds": m1(s["bonds"] / 1e6), "programs": programs,
            "views": {v: self.by_group_chart(v) for v in ("nominal", "real")}, "credits_chart": self.credits_chart(),
            "counties": cs, "top_share": top_share, "low_share": low_share,
            "est_years": f"{est_years[0]} to {est_years[-1]}" if est_years else "",
            "keys": [{"cls": k, "label": name} for k, name, _ in GROUPS],
            "mismatch": [{"year": yy, "v": m1(abs(v) / 1e6)} for yy, v in sorted(self.mismatch.items())],
            "from_list": sorted(self.from_list),
        }


DOWNLOADS = {}
