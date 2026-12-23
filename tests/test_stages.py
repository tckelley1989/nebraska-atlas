"""The budget by stage: the order stages run in, each stage's statement adding up, agency tables matching the
statement where the Fiscal Office prints both, and the pages that show them."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from atlas import stages  # noqa: E402

pytestmark = pytest.mark.skipif(not stages.available(), reason="no stage files in the bundle")
SITE = ROOT / "_site"


@pytest.fixture(scope="module")
def S():
    return stages.Stages()


def money(s):
    v = float(s.replace("$", "").replace(",", "").replace("M", "").replace("−", "").replace("+", "").strip())
    return -v if s.strip().startswith("−") else v


@pytest.mark.parametrize("session", [2023, 2024, 2025, 2026])
def test_every_stage_adds_up(S, session):
    B = S.session(session)
    assert B["cols"], session
    order = [stages.ORDER.index(c["stage"]) for c in B["cols"]]
    assert order == sorted(order)
    for c in B["cols"]:
        v = {l[0]: l[3] for l in c["lines"]}      # as printed; the operator column carries the sign
        end = v["Beginning balance"] + v["Net receipts"] + v["Transfers and other"] - v["Appropriations"]
        assert abs(end - v["Ending balance"]) < 0.5
        assert abs(v["Ending balance"] - v["Minimum reserve"] - c["result"]) < 0.5


def test_rehearsal_2025(S):
    B = S.session(2025)
    assert [c["stage"] for c in B["cols"]] == ["governor", "committee_preliminary", "after_vetoes"]
    assert [b["value"] for b in B["bars"]] == ["$62.4M", "−$261.9M", "$4.1M"]
    assert B["upcoming"] == []


def test_report_agency_tables_match_their_statements(S):
    """The Fiscal Office's committee and enacted agency tables add to the appropriations its statement prints."""
    for session in (2025, 2026):
        B = S.session(session)
        A = B["agencies"]
        for c in B["cols"]:
            if c["stage"] == "governor" or c["name"] not in A["heads"]:
                continue
            total = money(A["total"][A["heads"].index(c["name"])])
            assert abs(total - c["approps"]) < 0.2, (session, c["name"])


def test_session_ahead_waits_for_the_governor(S):
    B = S.session(2027, law=dict(variance_law=-1149.7, variance_sheet=-1998.9, pending=849.2, as_of="December 4, 2026"))
    assert B["cols"] == [] and B["stmt"] is None and B["agencies"] is None
    assert [b["name"] for b in B["bars"]] == ["Current law", "With pending requests"]
    assert B["upcoming"][0] == "Governor's proposal" and B["governor_due"] == "January 15, 2027"
    assert stages.front(B) is None and stages.updates(B) == []


def test_pages():
    nxt = (SITE / "next.html").read_text(encoding="utf-8")
    assert 'id="stages"' in nxt and "The 2027 budget" in nxt and "January 15, 2027" in nxt
    t = (SITE / "test" / "budget-2025.html").read_text(encoding="utf-8")
    assert 'name="robots" content="noindex' in t and "$261.9M" in t
    assert "test/budget-2025" not in (SITE / "index.html").read_text(encoding="utf-8")
