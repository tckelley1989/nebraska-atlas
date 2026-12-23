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
    S = subdivisions(cnames)
    layers = list(LAYERS)
    out = {"js": js, "first": L.first, "last": L.last, "n_county": len(data["county"]), "n_system": len(data["system"])}
    if S:
        layers += [{"key": "city", "label": "Cities and villages"}, {"key": "nrd", "label": "NRDs"},
                   {"key": "esu", "label": "ESUs"}, {"key": "cc", "label": "Community colleges"},
                   {"key": "other", "label": "Other districts"}]
        other = S["layers"].pop("other")
        out["sub_js"] = "window.LOCAL_SUB=" + json.dumps(S, ensure_ascii=False, separators=(",", ":")) + ";"
        out["other_js"] = "window.LOCAL_OTHER=" + json.dumps(other, ensure_ascii=False, separators=(",", ":")) + ";"
        S["layers"]["other"] = other
        out["geo_local"] = (BUNDLE / "geo_local.js").read_text(encoding="utf-8")
        out["counts"] = {k: len(v) for k, v in S["layers"].items()}
        out["sub_years"] = S["years"]
    out["layers"] = layers
    return out


# ---------------------------------------------------------------- every other taxing subdivision
# local_subdivisions.csv: Revenue's Reference List of All Individual Taxing Subdivisions, one row per subdivision per
# county per tax year. Cities and villages, NRDs, ESUs and community college areas have boundaries in geo_local.js
# (keyed by Revenue's name); fire, township and miscellaneous districts (SIDs, cemeteries, ag societies, airports,
# hospitals) have none, so they go in a searchable list.

MAPPED = {"cities": "city", "nrd": "nrd", "esu": "esu", "community_college": "cc"}
LISTED = ("fire", "townships", "misc")
TYPE_LABEL = {"FIRE DIST.": "Fire district", "TOWNSHIP": "Township", "MISC. DIST.": "District"}
MISC_LABEL = [("SID", "Sanitary improvement district"), ("CEMETERY", "Cemetery district"), ("AG SOCIETY", "Agricultural society"),
              ("AIRPORT", "Airport authority"), ("HOSPITAL", "Hospital district"), ("HISTORICAL", "Historical society"),
              ("RECLAMATION", "Reclamation district"), ("JPA", "Joint public agency"), ("ROAD", "Road district"),
              ("RAILROAD", "Railroad transportation district")]


def nkey(s: str) -> str:
    import re
    return re.sub(r"[^A-Z0-9]", "", str(s).upper())


def title(s: str) -> str:
    import re
    def word(w):
        if re.fullmatch(r"[A-Z]*\d+[A-Z]*|ESU|SID|NRD|JPA|II|III|IV", w):
            return w
        return "-".join("Mc" + p[2:].capitalize() if p.startswith("MC") and len(p) > 2 else p.capitalize() for p in w.split("-"))
    t = re.sub(r"\s*-\s*", "-", str(s))
    return " ".join(word(w) for w in t.split()).replace("Mc", "Mc")


def subdivisions(cnames: dict) -> dict | None:
    path = BUNDLE / "local_subdivisions.csv"
    gpath = BUNDLE / "geo_local.js"
    if not path.exists() or not gpath.exists():
        return None
    rows = _csv("local_subdivisions.csv")
    geo = json.loads(gpath.read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";"))
    years = sorted({int(r["tax_year"]) for r in rows})
    last = years[-1]
    # a mapped subdivision is one name across counties; a listed one is a fire district by its code, else one name in one county
    agg = defaultdict(lambda: {"y": defaultdict(lambda: [0.0, 0.0]), "c": defaultdict(float), "names": set(), "types": set()})
    for r in rows:
        a = r["authority"]
        if a in MAPPED:
            k = (MAPPED[a], nkey(r["name"]))
        elif a in LISTED:
            fire_code = r["type"] == "FIRE DIST." and len(r["code"]) == 7 and r["code"][2] == "-"
            k = ("other", "F" + r["code"]) if fire_code else ("other", r["type"] + "|" + nkey(r["name"]) + "|" + r["fips"])
        else:
            continue
        y = int(r["tax_year"])
        x = agg[k]
        x["y"][y][0] += float(r["taxes_levied"])
        x["y"][y][1] += float(r["taxable_value"])
        if y == last:
            x["c"][r["fips"]] += float(r["taxes_levied"])
            x["names"].add(r["name"])
            x["types"].add(r["type"])
    out = {"city": {}, "nrd": {}, "esu": {}, "cc": {}, "other": {}}
    shapes = {layer: {nkey(n): n for n in d} for layer, d in geo["layers"].items()}
    for (layer, k), x in agg.items():
        if not x["c"]:                        # gone before the latest year: dissolved or merged
            continue
        name = sorted(x["names"])[0]
        typ = sorted(x["types"])[0]
        if layer == "other":
            label = TYPE_LABEL[typ]
            if typ == "MISC. DIST.":
                label = next((lab for p, lab in MISC_LABEL if name.startswith(p)), "District")
            disp = title(name)
            if typ == "FIRE DIST.":
                disp += " Fire District"
            elif typ == "TOWNSHIP":
                disp += " Township"
            item = {"n": disp, "t": label}
        else:
            disp = {"esu": name.replace("ESU", "ESU"), "nrd": title(name) + " NRD", "cc": title(name) + " Community College",
                    "city": title(name)}[layer]
            if layer == "esu":
                disp = "Educational Service Unit " + name.split()[-1]
            item = {"n": disp, "geo": shapes.get(layer, {}).get(k)}
        item["h"] = [[y, round(x["y"][y][0]), round(x["y"][y][1])] for y in years if y in x["y"]]
        item["c"] = sorted([[f, round(v)] for f, v in x["c"].items()], key=lambda t: -t[1])
        out[layer][k] = item
    for layer in ("city", "nrd", "esu", "cc"):            # every mapped shape has an overview
        missing = [n for n in geo["layers"][layer] if nkey(n) not in out[layer]]
        if missing:
            raise ValueError(f"local map: {layer} shapes with no levy: {missing[:5]}")
    unmapped = sorted(k for k, it in out["city"].items() if not it["geo"])
    return {"layers": out, "years": [years[0], last], "unmapped_cities": unmapped,
            "geo_vb": geo["viewBox"]}
