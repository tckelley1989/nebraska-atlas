"""House style for the reader-facing pages: no em or en dashes and no semicolons in prose.

Covers the pages the first social posts link to. Colons and lists of three are checked by reading,
because a test can't tell a label from a sentence reliably. Extend PAGES as more pages are rewritten."""
import re
from pathlib import Path

from bs4 import BeautifulSoup

SITE = Path(__file__).resolve().parents[1] / "_site"
PAGES = ["index.html", "budget.html", "next.html", "moved.html", "property-tax.html", "about.html", "methods.html"]


def prose(name):
    s = BeautifulSoup((SITE / name).read_text(encoding="utf-8"), "html.parser")
    for t in s(["script", "style", "svg", "table", "nav", "noscript"]):
        t.decompose()
    for el in s.find_all(["h1", "h2", "h3", "p", "li", "summary"]):
        yield re.sub(r"\s+", " ", el.get_text(" ", strip=True))


def test_no_dashes_or_semicolons_in_prose():
    bad = [(n, t[:120]) for n in PAGES[:-1] for t in prose(n) if re.search(r"[—–;]", t)]
    assert not bad, bad


def test_no_bracketed_placeholders():
    for p in SITE.rglob("*.html"):
        assert not re.search(r"\[Your [a-z -]+\]", p.read_text(encoding="utf-8")), p.name
