"""The Local map: every mapped county and school district has an overview, and its figures match the bundle."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "_site"
BUNDLE = ROOT / "data" / "bundle"


def _js(name, prefix):
    s = (SITE / "assets" / name).read_text(encoding="utf-8").strip()
    assert s.startswith(prefix) and s.endswith(";")
    return json.loads(s[len(prefix):-1])


def data():
    return _js("local-map-data.js", "window.LOCAL_MAP=")


def test_every_county_on_the_map_has_an_overview():
    G, D = _js("geo-county.js", "window.LEDGER_GEO="), data()
    assert set(G["ids"]) == set(D["county"])
    assert len(D["county"]) == 93


def test_school_districts_without_figures_are_few_and_named():
    G, D = _js("geo-system.js", "window.LEDGER_GEO="), data()
    missing = [i for i in G["ids"] if i not in D["system"]]
    assert len(missing) <= 3, missing
    assert set(D["system"]) <= set(G["ids"])


def test_county_latest_year_matches_property_taxes_csv():
    D = data()
    tot = {r["fips"]: float(r["taxes_levied"]) for r in csv.DictReader(open(BUNDLE / "property_taxes.csv"))
           if r["authority"] == "total" and int(r["tax_year"]) == D["county"]["31055"]["h"][-1][0]}
    for fips, X in D["county"].items():
        assert abs(X["h"][-1][1] - tot[fips]) <= 1, fips
    # the counties add to the statewide total
    assert abs(sum(X["h"][-1][1] for X in D["county"].values()) - D["state"]["h"][-1][1]) <= 93


def test_county_rows_hold_together():
    for fips, X in data()["county"].items():
        for y, levied, credits, net, taxable, rate in X["h"]:
            assert credits <= levied and abs(levied - credits - net) <= 1, (fips, y)
            if taxable:
                assert abs(rate - 100 * levied / taxable) < 0.001, (fips, y)


def test_school_latest_year_matches_the_filings():
    D = data()
    rows = {}
    for r in csv.DictReader(open(BUNDLE / "school_property_taxes.csv")):
        rows[(r["system"], r["school_year"])] = float(r["taxes_billed_with_credits"])
    for code, X in D["system"].items():
        sy, billed = X["h"][-1][0], X["h"][-1][1]
        assert abs(billed - rows[(code, sy)]) <= 1, code


def test_map_page_loads_its_scripts_with_a_stamp():
    html = (SITE / "local" / "map.html").read_text(encoding="utf-8")
    for a in ("local-map-data.js", "local-map.js", "geo-county.js", "geo-system.js"):
        assert f"assets/{a}?v=" in html, a
    assert 'href="../local.html"' in html
    assert "local/map.html" in (SITE / "local.html").read_text(encoding="utf-8")


def sub():
    return _js("local-sub-data.js", "window.LOCAL_SUB="), _js("local-other-data.js", "window.LOCAL_OTHER=")


def test_every_boundary_has_an_overview_and_every_shape_is_drawn():
    S, _ = sub()
    G = _js("geo-local.js", "window.GEOLOCAL = ")
    for layer in ("city", "nrd", "esu", "cc"):
        shapes = set(G["layers"][layer])
        drawn = {it["geo"] for it in S["layers"][layer].values() if it["geo"]}
        assert shapes == drawn, layer
    assert len(S["layers"]["nrd"]) == 23 and len(S["layers"]["esu"]) == 17 and len(S["layers"]["cc"]) == 6
    assert [k for k, it in S["layers"]["city"].items() if not it["geo"]] == S["unmapped_cities"]


def test_layers_and_list_add_to_the_types_in_property_taxes_csv():
    S, O = sub()
    y = S["years"][1]
    pub = {r["authority"]: float(r["taxes_levied"]) for r in csv.DictReader(open(BUNDLE / "property_taxes.csv"))
           if r["fips"] == "31000" and int(r["tax_year"]) == y}
    got = {a: sum(it["h"][-1][1] for it in S["layers"][k].values() if it["h"][-1][0] == y)
           for a, k in (("cities", "city"), ("nrd", "nrd"), ("esu", "esu"), ("community_college", "cc"))}
    got["fire+townships+misc"] = sum(it["h"][-1][1] for it in O.values() if it["h"][-1][0] == y)
    pub["fire+townships+misc"] = pub["fire"] + pub["townships"] + pub["misc"]
    for a, v in got.items():
        assert abs(v - pub[a]) <= 0.5 * 1500, (a, v, pub[a])   # whole-dollar rounding of each item


def test_county_breakdown_adds_to_each_total():
    S, O = sub()
    for it in list(O.values()) + [x for L in S["layers"].values() for x in L.values()]:
        assert abs(sum(c[1] for c in it["c"]) - it["h"][-1][1]) <= len(it["c"]), it["n"]
