"""The Local map: every mapped county and school district has an overview, and its figures match the bundle."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "_site"
BUNDLE = ROOT / "data" / "bundle"


def _js(name, prefix):
    s = (SITE / "assets" / name).read_text(encoding="utf-8")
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
