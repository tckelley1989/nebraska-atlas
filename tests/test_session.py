import csv
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "_site"
BUNDLE = ROOT / "data" / "bundle"
pytestmark = pytest.mark.skipif(not (BUNDLE / "bills.csv").exists(), reason="no bill files in the bundle")


def page():
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    from atlas import session

    return session.page()


def test_counts_come_from_the_bill_files():
    p = page()
    rows = [r for r in csv.DictReader(open(BUNDLE / "bills.csv", encoding="utf-8")) if int(r["legislature"]) == p["legislature"]]
    acted = {a["bill"] for a in csv.DictReader(open(BUNDLE / "bill_actions.csv", encoding="utf-8"))
             if a["date"].startswith(str(p["year"]))}
    rows = [r for r in rows if r["bill"] in acted]
    assert p["total"] == len(rows) == sum(g["n"] for g in p["groups"])
    assert p["law"] == sum(r["stage"] in ("signed", "law without signature", "veto overridden") for r in rows)
    assert f"{p['law']:,} became law" in p["lead"]


def test_largest_effects_are_quoted_not_summed():
    p = page()
    rows = {r["bill"]: r for r in csv.DictReader(open(BUNDLE / "bills.csv", encoding="utf-8"))}
    col = f"gf_net_{p['fy']}"
    effects = [abs(float(rows[b["bill"]][col])) for b in p["largest"]]
    assert effects == sorted(effects, reverse=True) and all(e > 0 for e in effects)
    html = (SITE / "session.html").read_text(encoding="utf-8")
    assert "These amounts are not added up" in html
    assert not re.search(r"(?i)\btotal\b[^<]{0,40}\$", html.split('id="effects"')[1].split("</section>")[0])


def test_every_bill_links_to_the_legislature():
    p = page()
    for b in p["largest"]:
        assert b["url"].startswith("https://nebraskalegislature.gov/bills/search_by_number.php?DocumentNumber=" + b["bill"])
