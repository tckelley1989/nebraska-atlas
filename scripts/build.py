"""Render the v2 site into _site/.

Reads the measures bundle (data/bundle), the registry, crosswalks and design tokens,
and renders one template per page type with Jinja.
"""
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

sys.path.insert(0, str(Path(__file__).resolve().parent))
import json
from atlas import county_detail, profile_detail, statewide, pages, maps, facts, findings, about, dive, landing, ledger, session, story, overview, revenue, transfers, fix  # noqa: E402
from atlas.data import Atlas  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "_site"
DRAFT = os.environ.get("ATLAS_DRAFT", "1") == "1"  # stays on until launch day

QUILT = ('<svg width="28" height="28" viewBox="0 0 30 30" aria-hidden="true">'
         '<path d="M0 0H15V15Z" fill="#c1432e"/><path d="M0 0V15H15Z" fill="#ce9e62"/>'
         '<path d="M15 0H30V15Z" fill="#4b6777"/><path d="M15 0L15 15H30Z" fill="#f3eee6"/>'
         '<path d="M0 15H15V30Z" fill="#f3eee6"/><path d="M0 15V30H15Z" fill="#4b6777"/>'
         '<path d="M15 15H30V30Z" fill="#ce9e62"/><path d="M15 15V30H30Z" fill="#c1432e"/></svg>')
NAV = [("The Ledger", "index.html", "ledger"), ("This budget", "budget.html", "budget"), ("Next budget", "next.html", "next"),
       ("Every year", "years/FY2026-27.html", "years"), ("Revenue", "revenue.html", "revenue"), ("Transfers", "transfers.html", "transfers"),
       ("Departments", "spending.html", "spending"), ("Fix the budget", "fix.html", "fix"),
       ("The Legislature", "session.html", "session")]
FOOT = [("Findings", "findings.html"), ("School aid explained", "how.html"), ("About", "about.html")]


def main():
    a = Atlas()
    if OUT.exists():
        shutil.rmtree(OUT)
    for d in ("assets", "system", "county", "schools", "counties", "dive/system", "dive/county", "spending", "years"):
        (OUT / d).mkdir(parents=True)
    shutil.copy(ROOT / "design" / "tokens.css", OUT / "assets" / "tokens.css")
    shutil.copy(ROOT / "templates" / "site.css", OUT / "assets" / "site.css")
    shutil.copy(ROOT / "templates" / "search.js", OUT / "assets" / "search.js")
    shutil.copy(ROOT / "templates" / "dive.js", OUT / "assets" / "dive.js")
    shutil.copy(ROOT / "templates" / "measure.js", OUT / "assets" / "measure.js")
    shutil.copy(ROOT / "templates" / "ledger-chart.js", OUT / "assets" / "ledger-chart.js")
    shutil.copy(ROOT / "templates" / "export.js", OUT / "assets" / "export.js")
    shutil.copy(ROOT / "templates" / "fix.js", OUT / "assets" / "fix.js")

    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html"]),
                      trim_blocks=True, lstrip_blocks=True)
    built = datetime.fromisoformat(a.manifest["built_utc"]).strftime("%B %-d, %Y")
    common = dict(draft=DRAFT, quilt=QUILT, nav=NAV, foot=FOOT, built=built)

    def write(path, template, **ctx):
        depth = path.count("/")
        html = env.get_template(template).render(root="../" * depth, **common, **ctx)
        (OUT / path).write_text(html, encoding="utf-8")

    f = facts.build(a)
    fl = findings.load(f)
    synth = next(x for x in fl if x["synthesis"])
    synth["headline_hero"] = "Since 2019, Nebraska has lowered property tax bills mainly by paying part of them"
    hero_lead = (f"Credits now cover {f['credit_share_state']} of all property taxes. Certified formula aid "
                 f"grew {f['aid_change_dollars']} from 2019-20 to {f['aid_year']}.")
    state = a.county_js["tiers"]["state"]
    state_tiles = []
    for r in a.key_eight("county"):
        v = state["v"].get(r["key"]) if "v" in state else None
        state_tiles.append({"short": r["short"], "value": state["d"].get(r["key"]) or "", "tone": pages.tone(r, v) if v is not None else
                            ("up" if (state["d"].get(r["key"]) or "").startswith("+") else "down" if (state["d"].get(r["key"]) or "").startswith("\u2212") else ""),
                            "pos": None, "tier": "", "state": "", "rank": r["period"], "median": None, "cat_note": ""})
    write("findings.html", "findings.html", title="Findings", section="findings", f=f, findings=fl, synthesis=synth,
          hero_lead=hero_lead, state_tiles=state_tiles)

    # The front page is the state's ledger; the Spending section sits under it. Until the pipeline's bundle
    # carries the state budget files, the front page is the Findings page.
    if ledger.available():
        led = ledger.Ledger()
        econ = [x for x in fl if x["topic"] == "economy"]
        schools_ctx = {"findings": [x for x in fl if x["topic"] == "schools" and not x["synthesis"]]}
        econ_tiles = [t for t, r in zip(state_tiles, a.key_eight("county")) if r["key"] != "sch_aid_ps"]   # school aid lives under Education
        P = story.Story(led).page() if story.available() else None
        O = overview.Overview(led) if overview.available() else None
        if O:
            tiles = [
                dict(href="moved.html", title="How we got here", fig=P["moved"]["median"] if P else "", cls="rust",
                     text="What changed the balance. The figure is the typical move in a two-year budget's balance from its first estimate to its last, since 1997."),
                dict(href="years/FY2026-27.html", title="Every year since 1997", fig=f"{len(O.years)} years", cls="rust",
                     text="Each fiscal year's ledger, line by line, and what changed between it and today."),
                dict(href="budget.html", title="This budget, line by line", fig=O.budget_page()["compare"][3]["now"], cls="ink",
                     text="FY2026-27 appropriations, every line of the latest status, and receipts so far."),
                dict(href="next.html", title="The next budget", fig=O.next_page()["short"], cls="ink",
                     text="The FY2027-29 forecasts, line by line, and how big the gap is."),
                dict(href="revenue.html", title="Where the money comes from", fig=revenue.Revenue(O).page()["cards"][1]["v"] + " income tax" if revenue.available() else "", cls="slate",
                     text="Receipts by tax since 1997, growth from the economy and from law changes, and every session's revenue bills."),
                dict(href="transfers.html", title="Sent to other funds", fig=overview.m1(O.year("FY2026-27")["transfers"]), cls="ink",
                     text="Cash the law moves out of the General Fund for property tax credits and aid, and the Cash Reserve."),
                dict(href="spending.html", title="Where the money goes", fig=f"{len(overview.DEPTS)} largest agencies", cls="slate",
                     text="Each department: what it spends on, its programs and what each session changed."),
                dict(href="property-tax.html", title="Property tax relief", fig=P["ptax"]["now_share"] if P else "", cls="tan",
                     text="State credits as a share of all local property taxes levied, read as spending and as a tax cut."),
                dict(href="spending/dept-013.html", title="Education and state aid to schools", fig="244 systems", cls="teal",
                     text="TEEOSA, special education and each school system's page."),
                dict(href="session.html", title="The Legislature", fig="Jan. 6, 2027", cls="ink",
                     text="Bills, their General Fund effect, and the key dates of the 2027 session."),
                dict(href="counties.html", title="The economy that pays for it", fig="93 counties", cls="slate",
                     text="Population, jobs, wages, income and property taxes for every county.")]
            write("index.html", "ledger.html", title="The state's ledger", section="ledger", L=led.front(), O=O.front(), tiles=tiles)
            write("budget.html", "budget.html", title="This budget, line by line", section="budget", B=O.budget_page())
            if revenue.available():
                write("revenue.html", "revenue.html", title="Where the money comes from", section="revenue", V=revenue.Revenue(O).page())
            if fix.available():
                F = fix.page(O)
                write("fix.html", "fix.html", title="Fix the budget", section="fix", F=F)
                (OUT / "data").mkdir(parents=True, exist_ok=True)
                (OUT / "data" / "fix_levers.json").write_text(F["json"], encoding="utf-8")
            if transfers.available():
                write("transfers.html", "transfers.html", title="Sent to other funds", section="transfers", T=transfers.Transfers(O).page())
            write("next.html", "next.html", title="The next budget", section="next", N=O.next_page(), P=P)
            for y_ in O.years:
                write(f"years/{y_['fy']}.html", "year.html", title=y_["fy"], section="years", Y=O.year_page(y_["fy"]))
            if P:
                write("moved.html", "moved.html", title="How we got here", section="ledger", P=P)
                write("property-tax.html", "ptax.html", title="Property tax relief, counted both ways", section="ledger", P=P)
        else:
            write("index.html", "ledger.html", title="The state's ledger", section="ledger", L=led.front(), O=None, tiles=[])
        TR = transfers.Transfers(O) if O and transfers.available() else None
        DG = [O.dept_growth(b, transfers.dept_xfers(TR)) for b in ("FY2018-19", "FY2008-09")] if O else None
        write("spending.html", "spending.html", title="Departments", section="spending", S=led.spending(), DL=O.dept_list() if O else None, DG=DG)
        if session.available():
            write("session.html", "session.html", title="The Legislature", section="session", P=session.page(), W=overview.WATCH,
                  description="Every bill in the Nebraska Legislature's latest session: where it stands, who introduced it "
                              "and its General Fund effect from the fiscal note.")
        for a_ in led.areas()[0]:
            write(f"spending/{a_['slug']}.html", "area.html", title=a_["name"], section="spending", A=led.area_page(a_["name"]),
                  schools=schools_ctx if a_["slug"] == "education" else None)
        for d_ in led.departments():
            write(f"spending/dept-{d_['id']}.html", "department.html", title=d_["name"], section="spending", D=led.department_page(d_["id"]),
                  X=O.dept_extra(d_["id"]) if O else None,
                  XF=transfers.dept_xfer(TR, d_["id"], O._agency(d_["id"], "Gen").get("FY2026-27", 0.0)) if O and TR else None,
                  schools=schools_ctx if d_["id"] == "013" else None)
    else:
        write("index.html", "findings.html", title="Findings", section="findings", f=f, findings=fl, synthesis=synth,
              hero_lead=hero_lead, state_tiles=state_tiles)

    detail = profile_detail.Detail(a)
    cdetail = county_detail.Detail(a)
    for code in a.formula:
        ctx = pages.system_page(a, code)
        ctx.update(detail.system(code))
        write(f"system/{code}.html", "system.html", title=ctx["name"], section="schools",
              description=ctx["desc"][:300], **ctx)
        (OUT / "system" / f"{code}.csv").write_text(about.profile_csv(a, "system", code, ctx["name"]), encoding="utf-8")
    for fips in a.counties_xw:
        ctx = pages.county_page(a, fips)
        ctx.update(cdetail.county(fips))
        write(f"county/{fips}.html", "county.html", title=ctx["name"], section="counties",
              description=ctx["desc"][:300], **ctx)
        (OUT / "county" / f"{fips}.csv").write_text(about.profile_csv(a, "county", fips, ctx["name"]), encoding="utf-8")
    # One page per measure: map, table and relationships (methods 5). The section front is the first key measure's page,
    # with the index of every measure and, for schools, the Statewide picture.
    ptax = dive.Ptax(a)
    for lvl in ("system", "county"):
        for fn, body in dive.shared_places(a, lvl, ptax).items():
            (OUT / "assets" / fn).write_text(body, encoding="utf-8")
        (OUT / "assets" / f"dive-values-{lvl}.js").write_text(dive.shared_values(a, lvl), encoding="utf-8")
        (OUT / "assets" / f"geo-{lvl}.js").write_text(maps.geo_js(a, lvl), encoding="utf-8")
    redirect = env.get_template("redirect.html")
    for lvl in ("system", "county"):
        sect = maps.section(lvl)
        ix = maps.index(a, lvl)
        first = a.key_eight(lvl)[0]["key"]
        for r in (x for x in a.registry if x["level"] == lvl and maps.has_page(x)):
            ctx = {"level": lvl, "key": r["key"], "label": r["label"], "short": r["short"], "note": r["note"], "group": r["group"],
                   "period": r["period"], "source": r["source"], "plain": dive.plain(r), "short_lc": dive.lc(r["short"]), "sect": sect, "ix": ix, "dv": False}
            ctx.update(maps.measure_map(a, lvl, r))
            if r["format"] != "category":
                ctx.update(dive.page(a, lvl, r["key"], ptax))
                ctx["dv"] = True
            write(f"{sect}/{r['key']}.html", "measure.html", title=r["label"], section=sect, description=ctx["plain"][:300], **ctx)
            if r["key"] == first:
                front = dict(ctx, front=True, **(statewide.build(a) if lvl == "system" else {}))
                write(f"{sect}.html", "measure.html", title="School systems" if lvl == "system" else "Counties", section=sect,
                      description=ctx["plain"][:300], **front)
            if r["format"] != "category":  # the old Deeper dive address
                (OUT / "dive" / lvl / f"{r['key']}.html").write_text(
                    redirect.render(target=f"../../{sect}/{r['key']}.html", title=r["label"]), encoding="utf-8")
    write("how.html", "how.html", title="How school money and property taxes work", section="how", **landing.build(a))
    (OUT / "dive" / "index.html").write_text(redirect.render(target="../how.html", title="How it works"), encoding="utf-8")

    files = about.downloads(OUT)
    shutil.copy(ROOT / "data" / "bundle" / "manifest.json", OUT / "data" / "manifest.json")
    write("about.html", "about.html", title="About", section="about", corrections=about.corrections(), glossary=about.glossary(a), terms=about.terms(),
          methods=about.methods_html(), files=files, sources=about.sources(a), commit=a.manifest["source_commit"])
    (OUT / "assets" / "search-index.js").write_text(
        "window.LEDGER_SEARCH=" + json.dumps(about.search_index(a), ensure_ascii=False, separators=(",", ":")) + ";", encoding="utf-8")

    (OUT / "robots.txt").write_text("User-agent: *\nDisallow: /\n" if DRAFT else "User-agent: *\nAllow: /\n")
    (OUT / ".nojekyll").write_text("")
    n = sum(1 for _ in OUT.rglob("*.html"))
    print(f"Built {OUT}: {n} pages (draft={DRAFT})")


if __name__ == "__main__":
    main()
