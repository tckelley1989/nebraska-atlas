from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "_site"


def test_every_chart_page_loads_the_exporter():
    """Any page with a chart loads assets/export.js, which adds its PNG and SVG downloads."""
    assert (SITE / "assets" / "export.js").exists()
    pages = [p for p in SITE.rglob("*.html") if 'class="dchart' in (t := p.read_text(encoding="utf-8"))
             or 'class="rsvg' in t or 'class="chartcard' in t]
    assert pages
    for p in pages:
        assert "assets/export.js" in p.read_text(encoding="utf-8"), p.name


def test_story_page_bar_charts_are_marked_for_export():
    """The HTML bar charts on the story pages carry role="img", which is how the exporter finds and traces them."""
    import re
    for name, cls in [("moved.html", "dbars"), ("next.html", "vbars"), ("next.html", "bars"), ("property-tax.html", "pbars")]:
        t = (SITE / name).read_text(encoding="utf-8")
        assert re.search(r'<div class="%s" role="img" aria-label="[^"]+"' % cls, t), (name, cls)
        assert "assets/export.js" in t, name
