"""Front page, year pages, budget and forecast pages, department drill-down (scripts/atlas/overview.py)."""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "_site"
sys.path.insert(0, str(ROOT / "scripts"))
from atlas import ledger, overview  # noqa: E402

pytestmark = pytest.mark.skipif(not (ledger.available() and overview.available()), reason="no overview files in the bundle yet")


@pytest.fixture(scope="module")
def O():
    subprocess.run([sys.executable, str(ROOT / "scripts" / "build.py")], check=True, capture_output=True)
    return overview.Overview(ledger.Ledger())


def test_every_year_adds_up(O):
    for y in O.years:
        assert abs(y["netrev"] - (y["receipts"] - y["transfers"] + y["other"])) < 0.01, y["fy"]
        assert abs(y["begin"] + y["netrev"] - y["approps"] - y["end"]) < 0.01, y["fy"]


def test_current_year_matches_the_status_sheet(O):
    led = O.led
    cur = O.year(overview.CUR)
    assert abs(cur["end"] * 1e6 - led.line("23", overview.CUR)) < 2e5
    assert abs(cur["netrev"] * 1e6 - led.line("14", overview.CUR)) < 2e5
    assert abs(cur["approps"] * 1e6 - led.line("21", overview.CUR)) < 2e5


def test_year_bridge_adds_to_the_yearly_balance(O):
    for y in O.years:
        p = O.year_page(y["fy"])
        nums = [b["value"] for b in p["bridge"]]
        val = lambda s: (-1 if s.startswith("−") else 1) * int(re.sub(r"[^0-9]", "", s) or 0)
        assert abs(sum(val(v) for v in nums[:-1]) - val(nums[-1])) <= 3, y["fy"]


def test_pages_exist(O):
    for page in ("index.html", "budget.html", "next.html", "moved.html", "property-tax.html", "spending.html", "spending/dept-025.html"):
        assert (SITE / page).exists(), page
    for y in O.years:
        assert (SITE / "years" / f"{y['fy']}.html").exists(), y["fy"]


def test_front_page_chart_data(O):
    html = (SITE / "index.html").read_text(encoding="utf-8")
    m = re.search(r'<script id="ledger-data" type="application/json">(.*?)</script>', html, re.S)
    d = json.loads(m.group(1))
    assert len(d["years"]) == len(O.years) and d["years"][d["cur"]]["fy"] == overview.CUR
    assert html.count('class="headcard') == 3


def test_department_drilldown(O):
    x = O.dept_extra("025")
    assert x["areas"] and x["sessions"]
    html = (SITE / "spending" / "dept-025.html").read_text(encoding="utf-8")
    assert 'id="areas"' in html and 'id="sessions"' in html
