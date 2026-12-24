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
import hashlib
import re
from atlas import statement, updates, art, local, local_map  # noqa: E402
from atlas import county_detail, profile_detail, statewide, pages, maps, facts, findings, about, dive, landing, ledger, session, story, overview, revenue, transfers, fix, stages  # noqa: E402
from atlas.data import Atlas  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "_site"
DRAFT = os.environ.get("ATLAS_DRAFT", "1") == "1"  # stays on until launch day

QUILT = ('<svg width="28" height="28" viewBox="0 0 30 30" aria-hidden="true">'
         '<path d="M0 0H15V15Z" fill="#c1432e"/><path d="M0 0V15H15Z" fill="#ce9e62"/>'
         '<path d="M15 0H30V15Z" fill="#4b6777"/><path d="M15 0L15 15H30Z" fill="#f3eee6"/>'
         '<path d="M0 15H15V30Z" fill="#f3eee6"/><path d="M0 15V30H15Z" fill="#4b6777"/>'
         '<path d="M15 15H30V30Z" fill="#ce9e62"/><path d="M15 15V30H30Z" fill="#c1432e"/></svg>')
# Four sections and one tool. Every other page sits under one of them (base.html maps each page's section to its parent).
NAV = [("Budget", "index.html", "ledger"), ("Revenue", "revenue.html", "revenue"), ("Spending", "spending.html", "spending"),
       ("The Legislature", "session.html", "session"), ("Local", "local.html", "local")]
CTA = ("Balance the Budget", "fix.html", "fix")
ASSET_LINK = re.compile(r'(assets/[^"?]+\.(?:css|js))"')
SITE_URL = "https://thenebraskaledger.com/"
# Link-preview crawlers. While the site is a draft, search engines stay out, but these may fetch a page so a shared
# link shows its card. They build previews; they don't index.
PREVIEW_BOTS = ["Twitterbot", "facebookexternalhit", "LinkedInBot", "Slackbot-LinkExpanding"]
FOOT = [("Findings", "findings.html"), ("School aid explained", "how.html"), ("About", "about.html"), ("Methods and data", "methods.html")]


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
    shutil.copy(ROOT / "templates" / "local-map.js", OUT / "assets" / "local-map.js")

    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html"]),
                      trim_blocks=True, lstrip_blocks=True)
    built = datetime.fromisoformat(a.manifest["built_utc"]).strftime("%B %-d, %Y")
    FAQ = {}                      # figures the About page's common questions quote, filled as the pages are built
    common = dict(draft=DRAFT, quilt=QUILT, nav=NAV, cta=CTA, foot=FOOT, built=built)

    # Every stylesheet and script link carries a version stamp, so a browser holding an older copy fetches the new one.
    stamp = hashlib.sha1()
    for f in sorted(list((ROOT / "templates").glob("*.css")) + list((ROOT / "templates").glob("*.js")) + [ROOT / "design" / "tokens.css"]):
        stamp.update(f.read_bytes())
    stamp.update(a.manifest["built_utc"].encode())
    asset_v = stamp.hexdigest()[:10]

    def write(path, template, **ctx):
        depth = path.count("/")
        page_url = SITE_URL + ("" if path == "index.html" else path)
        html = env.get_template(template).render(root="../" * depth, page_url=page_url, site_url=SITE_URL, **common, **ctx)
        html = ASSET_LINK.sub(lambda m: f'{m.group(1)}?v={asset_v}"', html)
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
        O = overview.Overview(led) if overview.available() else None
        P = story.Story(led, O).page() if story.available() else None   # current year from the same status as O
        if O:
            tiles = [   # the front page's table of contents
                dict(href="moved.html", title="How we got here",
                     text="What changed the yearly balance since FY2018-19, and how far each budget's estimate has moved since 1997."),
                dict(href="budget.html", title="This budget, line by line",
                     text="The Fiscal Office's latest status for FY2026-27, with receipts so far this year."),
                dict(href="next.html", title="The next budget",
                     text="The forecast for FY2027-28 and FY2028-29, and the size of the gap."),
                dict(href="years/FY2026-27.html", title="Year by year",
                     text=f"The ledger for each of the {len(O.years)} fiscal years since 1997."),
                dict(href="revenue.html", title="Where the money comes from",
                     text="Receipts by tax since 1997, and the revenue bills passed in each session."),
                dict(href="transfers.html", title="Transfers out",
                     text="Money the law moves out of the General Fund, most of it for property tax credits."),
                dict(href="spending.html", title="Where the money goes",
                     text=f"The {len(overview.DEPTS)} largest agencies, their programs and what each session changed."),
                dict(href="property-tax.html", title="Property tax relief",
                     text="The state's credits counted two ways, as spending and as a tax cut."),
                dict(href="spending/dept-013.html", title="Education and state aid to schools",
                     text="School aid through TEEOSA, with a page for each of the 244 school systems."),
                dict(href="session.html", title="The Legislature",
                     text="The 2027 session's bills and what each one does to the General Fund."),
                dict(href="local.html", title="Local property taxes",
                     text="What local governments levy, and the share the state's credits pay, statewide and by county."),
                dict(href="counties.html", title="County economies",
                     text="Population and jobs in each of the 93 counties, with income and property taxes alongside.")]
            B = O.budget_page()
            S = statement.build(B)              # fails the build if the status lines stop adding up
            OF = O.front()
            OF["reserve_year"] = int(B["fy"][2:6]) + 1
            law, pend = statement.money(B["short_law"]), statement.money(B["short"])
            G = dict(law=f"${abs(law):,.1f}M", pending=f"${abs(pend):,.1f}M", law_w=round(100 * law / pend, 1))
            L = dict(kicker=f"This budget · ends June 30, {OF['reserve_year']}",
                     headline=f"Nebraska’s budget is ${abs(law):,.1f} million short of its minimum reserve",
                     lead=(f"That is the gap under current law. Funding pending agency requests of {B['pending']} "
                           f"would push it to ${abs(pend):,.1f} million."))
            C = [dict(href="revenue.html", art=art.svg("revenue"), kick="Revenue", title="Money coming in",
                      text="Taxes and receipts, the forecast, and the bills that change them."),
                 dict(href="spending.html", art=art.svg("spending"), kick="Spending · Appropriations", title="Money budgeted for departments",
                      text="What each department gets, over time, with state aid to schools under Education."),
                 dict(href="transfers.html", art=art.svg("transfers"), kick="Spending · Transfers", title="Money moved in and out of the General Fund",
                      text="Transfers both ways, kept apart from appropriations.")]
            Q = session.page() if session.available() else None
            nx = O.year("FY2028-29")
            BS = PH = None
            if stages.available():      # the 2027 session's budget by stage; the front box follows the newest stage
                ST_ = stages.Stages()
                BS = ST_.session(2027, law=dict(variance_law=nx["variance_law"], variance_sheet=nx["variance_sheet"],
                                                pending=nx["pending_run"], as_of=O.led.as_of_text()))
                OF["stage"] = stages.front(BS)
                PH = stages.history(ST_)
                # rehearsal on the 2025-27 budget, unlinked and not indexed
                B25 = ST_.session(2025)
                (OUT / "test").mkdir(exist_ok=True)
                write("test/budget-2025.html", "stages-test.html", title="Rehearsal: the 2025 budget", section="next", noindex=True,
                      B=B25, U=updates.load(n=6, extra=stages.updates(B25)), F=stages.front(B25))
            FAQ["next_law"], FAQ["as_of"] = f"${abs(nx['variance_law']):,.1f} million", O.led.as_of_text()
            if nx["pending_run"]:
                FAQ["pending"], FAQ["next_sheet"] = f"${nx['pending_run']:,.1f} million", f"${abs(nx['variance_sheet']):,.1f} million"
            write("index.html", "ledger.html", title="The state's ledger", section="ledger", L=L, O=OF, S=S, G=G, C=C,
                  U=updates.load(extra=stages.updates(BS) if BS else None), Q=Q, tiles=tiles)
            write("budget.html", "budget.html", title="This budget, line by line", section="budget", B=B)
            if local.available():
                LO = local.Local()
                r = LO.row(local.STATE, LO.last)
                FAQ["credit_share"], FAQ["credits"], FAQ["credit_year"] = f"{100 * r['credits'] / r['total']:.1f}%", f"${r['credits'] / 1e6:,.1f} million", LO.last
                write("local.html", "local.html", title="Local property taxes", section="local",
                      description="What Nebraska's local governments levy in property taxes and how much the state's credits pay, by type of government and county, since 2015.", LP=local.Local().page(), ST=S)
                LM = local_map.build(a, maps)
                (OUT / "local").mkdir(parents=True, exist_ok=True)
                (OUT / "assets" / "local-map-data.js").write_text(LM["js"], encoding="utf-8")
                if "sub_js" in LM:
                    (OUT / "assets" / "local-sub-data.js").write_text(LM["sub_js"], encoding="utf-8")
                    (OUT / "assets" / "local-other-data.js").write_text(LM["other_js"], encoding="utf-8")
                    (OUT / "assets" / "geo-local.js").write_text(LM["geo_local"], encoding="utf-8")
                write("local/map.html", "local-map.html", title="Local map", section="local", LM=LM,
                      description="Find any Nebraska local government that levies property taxes, from counties and school districts to fire districts, and see its levy, taxable valuation and rate since 2015.")
            if revenue.available():
                write("revenue.html", "revenue.html", title="Where the money comes from", section="revenue", V=revenue.Revenue(O).page(), ST=S)
            if fix.available():
                F = fix.page(O)
                write("fix.html", "fix.html", title="Balance the Budget", section="fix", F=F)
                (OUT / "data").mkdir(parents=True, exist_ok=True)
                (OUT / "data" / "fix_levers.json").write_text(F["json"], encoding="utf-8")
            if transfers.available():
                write("transfers.html", "transfers.html", title="Sent to other funds", section="transfers", T=transfers.Transfers(O).page(), ST=S)
            write("next.html", "next.html", title="The next budget", section="next", N=O.next_page(), P=P, BS=BS, PH=PH)
            for y_ in O.years:
                write(f"years/{y_['fy']}.html", "year.html", title=y_["fy"], section="years", Y=O.year_page(y_["fy"]))
            if P:
                write("moved.html", "moved.html", title="How we got here", section="ledger", P=P)
                write("property-tax.html", "ptax.html", title="Property tax relief, counted both ways", section="ptax", P=P)
        else:
            write("index.html", "ledger.html", title="The state's ledger", section="ledger", L=led.front(), O=None, tiles=[])
        TR = transfers.Transfers(O) if O and transfers.available() else None
        DG = [O.dept_growth(b, transfers.dept_xfers(TR)) for b in ("FY2018-19", "FY2008-09")] if O else None
        write("spending.html", "spending.html", title="Departments", section="spending", S=led.spending(), DL=O.dept_list() if O else None, DG=DG,
              ST=statement.build(O.budget_page()) if O else None)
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
    write("about.html", "about.html", title="About", section="about", corrections=about.corrections(), FAQ=FAQ)
    write("methods.html", "methods.html", title="Methods and data", section="about", glossary=about.glossary(a), terms=about.terms(),
          methods=about.methods_html(), files=files, sources=about.sources(a), commit=a.manifest["source_commit"])
    (OUT / "assets" / "search-index.js").write_text(
        "window.LEDGER_SEARCH=" + json.dumps(about.search_index(a), ensure_ascii=False, separators=(",", ":")) + ";", encoding="utf-8")

    for f in ("og-card.png", "favicon.svg", "apple-touch-icon.png"):
        shutil.copy(ROOT / "templates" / f, OUT / "assets" / f)
    previews = "".join(f"User-agent: {b}\nAllow: /\n\n" for b in PREVIEW_BOTS)
    (OUT / "robots.txt").write_text(previews + "User-agent: *\nDisallow: /\n" if DRAFT else "User-agent: *\nAllow: /\n")
    (OUT / ".nojekyll").write_text("")
    n = sum(1 for _ in OUT.rglob("*.html"))
    print(f"Built {OUT}: {n} pages (draft={DRAFT})")


if __name__ == "__main__":
    main()
