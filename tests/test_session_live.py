"""A dress rehearsal for an open session: two days of a made-up 110th Legislature, so the in-session
wording and the bills-in-front table work before real 2027 bills arrive."""
import csv
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from atlas import session  # noqa: E402

BILL_COLS = ["legislature", "bill", "title", "introducer", "at_request_of", "introduced", "committee", "stage",
             "last_action_date", "last_action", "fiscal_note", "fiscal_note_submitted", "fiscal_note_words",
             "gf_net_FY2025-26", "gf_net_FY2026-27", "gf_net_FY2027-28", "gf_net_FY2028-29"]


def _add(path, cols, rows):
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})


def test_open_session(tmp_path, monkeypatch):
    for n in ("bills.csv", "bill_actions.csv", "fiscal_note_values.csv"):
        shutil.copy(session.BUNDLE / n, tmp_path / n)
    bills = [dict(legislature="110", bill="LB1", title="Change income tax rates", introducer="Senator A", introduced="2027-01-07",
                  committee="Revenue", stage="committee", last_action_date="2027-01-08", last_action="Referred to Revenue Committee",
                  fiscal_note="20270108-1", fiscal_note_submitted="2027-01-08 9:00am", **{"gf_net_FY2027-28": "-40000000"}),
             dict(legislature="110", bill="LB2", title="Transfer funds from the Cash Reserve Fund", introducer="Senator B",
                  introduced="2027-01-07", committee="Appropriations", stage="introduced", last_action_date="2027-01-07",
                  last_action="Date of introduction", fiscal_note="20270108-2", fiscal_note_submitted="2027-01-08 9:00am",
                  **{"gf_net_FY2027-28": "25000000"}),
             dict(legislature="110", bill="LB3", title="Adopt the Example Act", introducer="Senator C", introduced="2027-01-07",
                  committee="Judiciary", stage="introduced", last_action_date="2027-01-07", last_action="Date of introduction")]
    _add(tmp_path / "bills.csv", BILL_COLS, bills)
    _add(tmp_path / "bill_actions.csv", ["legislature", "bill", "date", "description", "journal_page", "vote"],
         [dict(legislature="110", bill=b, date="2027-01-07", description="Date of introduction") for b in ("LB1", "LB2", "LB3")]
         + [dict(legislature="110", bill="LB1", date="2027-01-08", description="Referred to Revenue Committee")])
    _add(tmp_path / "fiscal_note_values.csv", ["legislature", "bill", "version", "direction", "fy", "fund", "amount", "note"],
         [dict(legislature="110", bill="LB1", version="20270108-1", direction="revenue", fy="FY2027-28", fund="general", amount="-40000000"),
          dict(legislature="110", bill="LB2", version="20270108-2", direction="revenue", fy="FY2027-28", fund="general", amount="0")])
    monkeypatch.setattr(session, "BUNDLE", tmp_path)
    P = session.page()
    assert P["legislature"] == 110 and not P["ended"] and P["fy"] == "FY2027-28"
    assert P["lead"].startswith("The 110th Legislature's first session convened January 7, 2027. Through January 8, 2027"), P["lead"]
    assert "met from" not in P["lead"] and "became law" not in P["lead"]
    assert [b["bill"] for b in P["proposed"]] == ["LB1", "LB2"]
    moves = {b["bill"]: b["moves"] for b in P["proposed"]}
    assert moves == {"LB1": ["Revenue"], "LB2": ["Transfers"]}
    assert P["largest"] == []


def test_closed_session_tags_every_priced_law():
    P = session.page()
    assert P["ended"] and P["largest"]
    assert all(b["moves"] for b in P["largest"]), [b["bill"] for b in P["largest"] if not b["moves"]]
