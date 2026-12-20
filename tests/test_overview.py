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
    assert abs(cur["end_sheet"] * 1e6 - led.line("23", overview.CUR)) < 2e5
    # the site shows current law: the sheet's ending balance plus the pending requests not yet law
    assert abs(cur["end"] - (cur["end_sheet"] + cur["pending_run"])) < 0.01
    assert abs(cur["netrev"] * 1e6 - led.line("14", overview.CUR)) < 2e5
    assert abs(cur["approps_sheet"] * 1e6 - led.line("21", overview.CUR)) < 2e5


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
    assert html.count('class="sline') == 8 and 'class="stmt"' in html


def test_department_drilldown(O):
    x = O.dept_extra("025")
    assert x["areas"] and x["sessions"]
    html = (SITE / "spending" / "dept-025.html").read_text(encoding="utf-8")
    assert 'id="areas"' in html and 'id="sessions"' in html


def test_current_law_gap_leaves_out_pending_requests(O):
    nxt = O.year("FY2028-29")
    pend = sum(y["pending"] for y in O.years if y["status"] != "closed" and overview.fy_start(y["fy"]) <= 2028)
    assert abs(nxt["variance_law"] - (nxt["variance_sheet"] + pend)) < 0.01
    assert nxt["variance"] == nxt["variance_law"]
    html = (SITE / "index.html").read_text(encoding="utf-8")
    assert overview.m1(nxt["variance_law"]).lstrip("−") in html and "pending agency requests" in html


def test_closed_year_uses_actual_receipts(O):
    y = O.year("FY2025-26")
    assert abs(y["receipts"] - 6741.0) < 0.1 and y["actual_note"]
    assert abs(y["begin"] + y["netrev"] - y["approps"] - y["end"]) < 0.01


def test_revenue_page(O):
    from atlas import revenue
    if not revenue.available():
        pytest.skip("no revenue files in the bundle yet")
    V = revenue.Revenue(O).page()
    R = revenue.Revenue(O)
    for r in R.rows:
        assert abs(r["total"] - sum(r[k] for k, _, _ in revenue.TAXES)) < 0.01, r["fy"]
    assert [r["fy"] for r in R.rows] == [y["fy"] for y in O.years]
    assert len(V["sessions"]) >= 25
    html = (SITE / "revenue.html").read_text(encoding="utf-8")
    assert html.count('data-rchart=') == 4 and 'id="laws"' in html


def test_transfers_page(O):
    from atlas import transfers
    if not transfers.available():
        pytest.skip("no transfer files in the bundle yet")
    T = transfers.Transfers(O)
    for r in T.rows:
        assert abs(r["sptr"] + r["ptc"] + r["ccff"] + r["eff"] + r["other"] - r["total"]) < 0.05, r["fy"]
    for a, b in zip(T.cr, T.cr[1:]):
        assert abs(a["end"] - b["begin"]) < 0.001, b["fiscal_year"]
    html = (SITE / "transfers.html").read_text(encoding="utf-8")
    assert 'id="cash-reserve"' in html and html.count("fundcard ") == 4
    ed = (SITE / "spending" / "dept-013.html").read_text(encoding="utf-8")
    assert 'id="two-doors"' in ed and "Education Future Fund" in ed


def test_department_growth(O):
    g = O.dept_growth("FY2018-19")
    total = sum(float(r["chg"].replace("−", "-").replace("$", "").replace("M", "").replace(",", "")) for r in g["rows"])
    assert abs(total - float(g["tot"]["chg"].replace("−", "-").replace("$", "").replace("M", "").replace(",", ""))) < 1
    html = (SITE / "spending.html").read_text(encoding="utf-8")
    assert 'id="growth"' in html and html.count("data-gtable=") == 2


def test_fix_levers(O):
    from atlas import fix
    if not fix.available():
        pytest.skip("no lever files in the bundle yet")
    L = fix.levers(O)
    b = L["base"]
    pend = sum(sum(r["by"]) for r in L["requests"])
    assert abs(b["variance_law"] - (b["variance_sheet"] + pend)) < 0.2
    assert abs(sum(d["share"] for d in L["depts"]) - 1) < 1e-9
    for i in range(2):
        assert abs(sum(d["by"][i] for d in L["depts"]) - b["approps_law"][i]) < 0.5
        assert abs(sum(t["by"][i] for t in L["taxes"]) + float(fix._read("ledger_revenue.csv")[-2 + i]["misc"]) / 1e6 - b["receipts"][i]) < 0.5
    assert (SITE / "fix.html").exists() and (SITE / "data" / "fix_levers.json").exists()
