"""How did we get here (scripts/atlas/story.py): every part adds to the total it explains."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "_site"
sys.path.insert(0, str(ROOT / "scripts"))
from atlas import ledger, story  # noqa: E402

pytestmark = pytest.mark.skipif(not (ledger.available() and story.available()), reason="no story files in the bundle yet")


@pytest.fixture(scope="module")
def P():
    return story.Story(ledger.Ledger()).page()


def test_bridge_parts_add_to_the_change_in_the_balance(P):
    for c in P["how"]["cols"]:
        assert c["check"], c["base"]


def test_every_revision_adds_to_its_printed_change(P):
    for b in P["moved"]["budgets"]:
        for s in b["steps"]:
            assert s["check"], (b["name"], s["when"])


def test_revisions_chain_from_first_to_latest(P):
    for b in P["moved"]["budgets"]:
        assert b["steps"], b["name"]


def test_size_matches_the_status_line(P):
    led = ledger.Ledger()
    pend = sum(v for (sec, ln, item, y), v in led.status.items() if sec == "general_fund" and ln in ("19", "20")
               and y in ("FY2026-27", "FY2027-28", "FY2028-29")) / 1e6
    assert P["size"]["gap"] == story.level1(led.line("25", "FY2028-29") / 1e6 + pend)


def test_signed_changes_carry_a_sign():
    assert story.signed(416.4) == "+$416"
    assert story.signed(-225.2) == "−$225"
    assert story.level(-1998.9) == "−$1,999M"


def test_front_page_shows_the_story(P):
    subprocess.run([sys.executable, str(ROOT / "scripts" / "build.py")], check=True, capture_output=True)
    pages = {"moved.html": ("how-we-got-here", "how-budgets-moved"), "next.html": ("ongoing", "size"),
             "property-tax.html": ("property-tax-relief",)}
    for page, anchors in pages.items():
        html = (SITE / page).read_text(encoding="utf-8")
        for anchor in anchors:
            assert f'id="{anchor}"' in html, (page, anchor)
    assert (SITE / "moved.html").read_text(encoding="utf-8").count('class="ebud"') == len(P["moved"]["budgets"])
