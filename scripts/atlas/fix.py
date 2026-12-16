"""Fix the budget: every lever's price, in one dataset, and the page that runs on it.

Everything is priced from files already in the bundle, so the tool and the rest of the site always agree:
  the latest status sheet (receipts, transfers, appropriations, pending agency requests, the reserve test),
  ledger_revenue.csv (the current forecast by tax), ledger_agencies.csv (each department's share of General Fund
  appropriations), ledger_transfers.csv (each fund's scheduled transfer) and ledger_cash_reserve.csv (what the
  Cash Reserve holds).

The tool is static: a 1% change in a tax is 1% of that tax's forecast, with no change in behavior; a department cut
is a share of the forecast appropriations; the minimum reserve stays at the sheet's amount. The page says so.

Writes the dataset into the page and as fix_levers.json for download.
"""
import json

from .overview import BUNDLE, CUR, DEPTS, _read, m1

YEARS = ["FY2027-28", "FY2028-29"]
TAXES = [("individual", "Individual income tax", "Income taxpayers"), ("sales", "Sales and use tax", "Shoppers and sellers"),
         ("corporate", "Corporate income tax", "Corporations")]
FUNDS = [("School Property Tax Relief Fund", "School District Property Tax Relief Credit Fund", "Property owners (school tax credit)"),
         ("Property Tax Credit Fund", "Property Tax Credit Fund", "Property owners (property tax credit)"),
         ("Community College Future Fund", "Community College Future Fund", "Community colleges"),
         ("Education Future Fund", "Education Future Fund", "School districts")]
REQUEST_WHO = {"DHHS": "Health and Human Services clients", "Special Education": "School districts (special education)"}


def available() -> bool:
    return all((BUNDLE / n).exists() for n in ("ledger_revenue.csv", "ledger_transfers.csv", "ledger_cash_reserve.csv"))


def levers(O):
    """The whole dataset: the baseline and every lever's price by year, in $M."""
    ys = {y["fy"]: y for y in O.years}
    cur, y1, y2 = ys[CUR], ys[YEARS[0]], ys[YEARS[1]]
    sheet = O.latest_sheet

    # pending agency requests, by line on the sheet, for this year and the two budget years
    req = {}
    for fy in [CUR] + YEARS:
        for r in O.by.get((fy, sheet), []):
            if r["category"] == "pending_requests":
                req.setdefault(r["label"], {})[fy] = float(r["value"]) / 1e6
    requests = []
    for lab, by in req.items():
        who = next((w for k, w in REQUEST_WHO.items() if k.lower() in lab.lower()), "Agency clients")
        requests.append({"key": "r" + str(len(requests)), "name": lab.split("(")[0].strip(), "sub": lab,
                         "by": [round(by.get(f, 0.0), 1) for f in [CUR] + YEARS], "who": who})
    pend = [sum(r["by"][i] for r in requests) for i in range(3)]

    # the baseline under current law: the sheet without the pending requests
    variance = y2["variance"]
    base = {
        "sheet": sheet, "variance_sheet": round(variance, 1), "variance_law": round(variance + sum(pend), 1),
        "ongoing_law": round(y2["netrev"] - (y2["approps"] - pend[2]), 1),
        "receipts": [round(y1["receipts"], 1), round(y2["receipts"], 1)],
        "transfers": [round(y1["transfers"], 1), round(y2["transfers"], 1)],
        "approps_law": [round(y1["approps"] - pend[1], 1), round(y2["approps"] - pend[2], 1)],
        "reserve_need": round(y2["end"] - variance, 1),
    }

    rev = {r["fiscal_year"]: r for r in _read("ledger_revenue.csv")}
    taxes = [{"key": "t_" + k, "name": lab, "who": who,
              "by": [round(float(rev[f][k]) / 1e6, 1) for f in YEARS]} for k, lab, who in TAXES]

    tot = O._agency("0", "Gen").get(CUR, 0.0)
    depts, named = [], 0.0
    for no, name, _, _ in DEPTS:
        v = O._agency(no, "Gen").get(CUR, 0.0)
        named += v
        depts.append({"key": "d_" + no, "name": name, "now": round(v, 1), "share": v / tot,
                      "by": [round(a * v / tot, 1) for a in base["approps_law"]], "who": name})
    other = tot - named
    depts.append({"key": "d_other", "name": "All other agencies", "now": round(other, 1), "share": other / tot,
                  "by": [round(a * other / tot, 1) for a in base["approps_law"]], "who": "Other agencies"})

    tr = {}
    for r in _read("ledger_transfers.csv"):
        tr.setdefault(r["fund"], {})[r["fiscal_year"]] = float(r["value"]) / 1e6
    funds = [{"key": "f_" + str(i), "name": name, "who": who, "by": [round(tr.get(f, {}).get(y, 0.0), 1) for y in YEARS]}
             for i, (f, name, who) in enumerate(FUNDS)]

    # the Cash Reserve as the latest status sheet projects it (newer than the budget report's Table 5)
    cr = {r["fiscal_year"]: r for r in _read("ledger_cash_reserve.csv")}
    sheet_cr = O.led.line("6", YEARS[1], "cash_reserve")
    reserve = round((sheet_cr if sheet_cr is not None else float(cr[YEARS[1]]["end"])) / 1e6, 1)
    reserve_src = (f"Fiscal Office status sheet, {O.led.as_of_text()}, Cash Reserve section" if sheet_cr is not None
                   else cr[YEARS[1]]["source"])

    return {"base": base, "years": YEARS, "cur": CUR, "requests": requests, "taxes": taxes, "depts": depts,
            "funds": funds, "reserve": reserve,
            "sources": {"sheet": f"Fiscal Office status sheet, {O.led.as_of_text()}", "taxes": rev[YEARS[0]]["source"].split(" http")[0],
                        "depts": "Fiscal Office agency appropriations, FY2026-27, as enacted",
                        "funds": "Fiscal Office 2026 budget report, Table 13", "reserve": reserve_src}}


def page(O):
    L = levers(O)
    return {"L": L, "json": json.dumps(L, separators=(",", ":")), "gap_law": m1(L["base"]["variance_law"]),
            "gap_sheet": m1(L["base"]["variance_sheet"]), "pending": m1(L["base"]["variance_law"] - L["base"]["variance_sheet"])}
