"""The Local section: local property taxes and the state credits on them."""
import csv
from pathlib import Path

from atlas import local

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "_site"
BUNDLE = ROOT / "data" / "bundle"


def test_county_rows_add_to_the_statewide_row():
    L = local.Local()
    for y in L.years:
        counties = sum(r["total"] for (f, yy), r in L.rows.items() if yy == y and f != local.STATE)
        assert abs(counties - L.row(local.STATE, y)["total"]) < 1.0, y


def test_latest_year_groups_add_to_the_total():
    L = local.Local()
    for (f, y), r in L.rows.items():
        if y == L.last:
            assert abs(sum(r["groups"].values()) - r["total"]) < 1.0, f


def test_credits_never_exceed_taxes_levied():
    L = local.Local()
    assert all(r["credits"] <= r["total"] for r in L.rows.values())


def test_statewide_credits_are_the_county_sum_of_credits_csv():
    L = local.Local()
    with open(BUNDLE / "credits.csv", newline="") as fh:
        tot = sum(float(r["amount"]) for r in csv.DictReader(fh) if int(r["tax_year"]) == L.last)
    assert abs(tot - L.row(local.STATE, L.last)["credits"]) < 1.0


def test_page_is_built_and_in_the_nav():
    t = (SITE / "local.html").read_text(encoding="utf-8")
    assert "Local governments levied" in t and 'id="ctab"' in t
    assert t.count('href="county/') == local.Local().page()["n_counties"]
    front = (SITE / "index.html").read_text(encoding="utf-8")
    assert 'href="local.html"' in front


def test_every_year_adds_up_by_type():
    """2024: the history workbook's school column falls short of its total; the subdivision list fills it."""
    L = local.Local()
    assert not L.mismatch
    for y in L.years:
        r = L.row(local.STATE, y)
        assert abs(sum(r["groups"].values()) - r["total"]) < 1.0, y
