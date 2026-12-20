"""The state's ledger: the front page, Spending, and its area and department pages (scripts/atlas/ledger.py)."""
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "_site"
sys.path.insert(0, str(ROOT / "scripts"))
from atlas import ledger  # noqa: E402

pytestmark = pytest.mark.skipif(not ledger.available(), reason="no state budget files in the bundle yet")


@pytest.fixture(scope="module", autouse=True)
def built():
    subprocess.run([sys.executable, str(ROOT / "scripts" / "build.py")], check=True, capture_output=True)


@pytest.fixture(scope="module")
def led():
    return ledger.Ledger()


def test_short_money_rounds_half_up():
    assert ledger.short(6_805_000_000) == "$6.81B"
    assert ledger.short(-149_617_349) == "−$149.6M"
    assert ledger.short(506_252) == "$506,252"


def test_front_page_tiles_come_from_the_fiscal_office_lines(led):
    t = {x["short"]: x["value"] for x in led.tiles()}
    assert t["Money out"] == ledger.short(led.line("16", led.fy))
    assert t["Cash reserve"] == ledger.short(led.line("6", led.fy, "cash_reserve"))
    assert t["Gap to minimum reserve"] == ledger.short(led.line("25", led.next_biennium_end()))
    assert t["Money in"] == ledger.short(led.line("14", led.fy))


def test_money_in_and_out_cover_the_same_full_year(led):
    meta = {x["short"]: x["meta"] for x in led.tiles()}
    assert led.fy in meta["Money in"] and led.fy in meta["Money out"]
    parts = [led.line(n, led.fy) or 0 for n in ("9", "10", "10a", "12", "13")]
    assert abs(sum(parts) - led.line("14", led.fy)) <= 1


def test_balance_card_adds_up(led):
    assert led.balance()["check"]


def test_receipts_taxes_add_to_the_total(led):
    r = led.receipts
    assert abs(sum(r[(k, "fytd_actual")] for k, _ in ledger.TAXES) - r[("total", "fytd_actual")]) <= 5


def test_department_all_funds_add_to_the_state_total(led):
    gf = sum(r["amount"] for r in led.agency if r["fiscal_year"] == led.fy and r["fund"] == "General")
    assert abs(gf - led.line("16", led.fy)) <= 1, "DAS agency General Fund should match the Fiscal Office's current-law line 16"


def test_editor_words_on_the_front_and_no_placeholders_anywhere():
    front = (SITE / "index.html").read_text(encoding="utf-8")
    assert "Nebraska&#39;s General Fund, from the Fiscal Office&#39;s own reports" in front or ledger.FRONT_HEADLINE in front
    assert ledger.FRONT_LEAD in front
    for p in SITE.rglob("*.html"):
        t = p.read_text(encoding="utf-8")
        assert "[Your headline]" not in t and "[Your one-line lead]" not in t, p.name


def test_every_spending_link_resolves(led):
    pages = [SITE / "index.html", SITE / "spending.html"] + list((SITE / "spending").glob("*.html"))
    for p in pages:
        for href in re.findall(r'href="([^"#?]+\.html)"', p.read_text(encoding="utf-8")):
            assert (p.parent / href).resolve().exists(), (p.name, href)
    assert len(list((SITE / "spending").glob("dept-*.html"))) == len(led.departments())
    assert len(list((SITE / "spending").glob("*.html"))) == len(led.departments()) + len(led.areas()[0])


def test_nav_and_footer():
    t = (SITE / "index.html").read_text(encoding="utf-8")
    nav = re.search(r"<nav[^>]*>(.*?)</nav>", t, re.S).group(1)
    assert re.findall(r">([^<]+)</a>", nav) == ["The Ledger", "This budget", "Next budget", "Year by year", "Revenue", "Transfers out", "Departments", "Fix the budget", "The Legislature"]
    assert 'aria-current="page"' in nav.split("This budget")[0]
    foot = re.search(r"<footer.*?</footer>", t, re.S).group(0)
    assert "An independent project by Tyler Kelley. Not an official source." in foot
    assert 'href="how.html"' in foot and 'href="about.html"' in foot and 'href="findings.html"' in foot


def test_structure_statewide_then_departments():
    """The Ledger leads to Departments, Education holds the school systems, counties sit under the statewide view,
    and every page below the top highlights its parent in the nav."""
    t = (SITE / "index.html").read_text(encoding="utf-8")
    assert 'href="counties.html"' in t and 'href="spending/dept-013.html"' in t and 'href="budget.html"' in t
    edu = (SITE / "spending" / "dept-013.html").read_text(encoding="utf-8")
    assert 'href="../schools.html"' in edu and edu.count('href="../findings.html#') >= 8
    nav = lambda p: re.search(r"<nav[^>]*>(.*?)</nav>", (SITE / p).read_text(encoding="utf-8"), re.S).group(1)
    for p, parent in (("schools.html", "Departments"), ("system/28-0001.html", "Departments"), ("how.html", "Departments"),
                      ("counties.html", "The Ledger"), ("county/31055.html", "The Ledger"), ("findings.html", "The Ledger")):
        cur = re.search(r'aria-current="[^"]+">([^<]+)<', nav(p))
        assert cur and cur.group(1) == parent, p
    crumb = re.search(r'<p class="crumb">(.*?)</p>', (SITE / "schools" / "aid_ps.html").read_text(encoding="utf-8")).group(1)
    assert "Departments" in crumb and "Education" in crumb


def test_state_downloads_listed_on_about():
    t = (SITE / "methods.html").read_text(encoding="utf-8")
    for name in ledger.FILES:
        assert name in t and (SITE / "data" / name).exists(), name
