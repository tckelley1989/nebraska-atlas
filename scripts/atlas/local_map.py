"""The Local map: one map with a layer for each kind of local government, and an overview of the system a reader picks.

Counties and school systems are mapped now, from the geometry the measure pages already use (assets/geo-county.js,
assets/geo-system.js). This module writes assets/local-map.js, the overview figures for every mapped system:

  counties   property_taxes.csv and credits.csv (Department of Revenue), tax years 2015 to the latest
  school     school_property_taxes.csv (each district's Annual Financial Report: General Fund property taxes and the state
  systems    credits on them), school_tax_base.csv (taxable valuation each October) and school_systems.csv (TEEOSA state
             aid certification). Public filings only, the same ones the system pages cite. No tax rate: the Annual
             Financial Report figure covers the General Fund, so dividing it by valuation would understate the levy.
"""
import csv
import json
from collections import defaultdict

from .local import Local, STATE
from .overview import BUNDLE

LAYERS = [{"key": "county", "label": "Counties", "geo": "geo-county.js"},
          {"key": "system", "label": "School districts", "geo": "geo-system.js"}]


def _csv(name):
    with open(BUNDLE / name, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def counties(L: Local, names: dict) -> dict:
    taxable = {}
    for r in _csv("property_taxes.csv"):
        if r["authority"] == "total":
            taxable[(r["fips"], int(r["tax_year"]))] = float(r["taxable_value"])
    out = {}
    for fips in names:
        yrs = [y for y in L.years if (fips, y) in L.rows]
        if not yrs:
            continue
        rows = []
        for y in yrs:
            r = L.row(fips, y)
            v = taxable.get((fips, y))
            rows.append([y, round(r["total"]), round(r["credits"]), round(r["net"]), round(v) if v else None,
                         round(100 * r["total"] / v, 4) if v else None])
        last = L.row(fips, yrs[-1])
        out[fips] = {"h": rows, "g": {k: round(v) for k, v in last["groups"].items()}}
    return out


def systems(ids) -> dict:
    ptax, base, aid = defaultdict(dict), defaultdict(dict), defaultdict(dict)
    for r in _csv("school_property_taxes.csv"):
        ptax[r["system"]][r["school_year"]] = [_num(r["taxes_billed_with_credits"]), _num(r["paid_by_state_credits"]),
                                               _num(r["paid_by_local_taxpayers"]), _num(r["adm"])]
    for r in _csv("school_tax_base.csv"):
        base[r["system"]][int(r["october"])] = _num(r["taxable_value"])
    for r in _csv("school_systems.csv"):
        aid[r["system"]][int(r["aid_year"])] = [_num(r["total_state_aid"]), _num(r["formula_students"])]
    out = {}
    for code in ids:
        rows = []
        for sy in sorted(ptax.get(code, {})):
            billed, credits, local, adm = ptax[code][sy]
            y0 = int(sy[:4])                       # 2024-25: taxes levied on the October 2024 valuation, aid year 2025
            v = base.get(code, {}).get(y0)
            a = aid.get(code, {}).get(y0 + 1, [None, None])
            rows.append([sy, round(billed) if billed is not None else None, round(credits) if credits is not None else None,
                         round(local) if local is not None else None, round(v) if v else None,
                         round(a[0]) if a[0] is not None else None, round(adm, 1) if adm is not None else None])
        if rows:
            out[code] = {"h": rows}
    return out


def build(a, maps_mod) -> dict:
    L = Local()
    cnames = {i: n for i, n in maps_mod.names_for(a, "county").items()}
    snames = maps_mod.names_for(a, "system")
    data = {"county": counties(L, cnames), "system": systems(maps_mod.geo_ids(a, "system")),
            "defl": {str(y): round(v, 6) for y, v in L.defl.items()},
            "state": {"h": [[y, round(L.row(STATE, y)["total"]), round(L.row(STATE, y)["credits"])] for y in L.years]}}
    data["names"] = {"county": {k: v for k, v in cnames.items() if k in data["county"]},
                     "system": {k: v for k, v in snames.items() if k in data["system"]}}
    js = "window.LOCAL_MAP=" + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";"
    return {"js": js, "layers": LAYERS, "n_county": len(data["county"]), "n_system": len(data["system"]),
            "first": L.first, "last": L.last}
