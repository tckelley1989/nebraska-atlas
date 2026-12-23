"""House style for the reader-facing pages: no em or en dashes and no semicolons in prose.

Covers the pages the first social posts link to. Colons and lists of three are checked by reading,
because a test can't tell a label from a sentence reliably. Extend PAGES as more pages are rewritten."""
import re
from html.parser import HTMLParser
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "_site"
PAGES = ["index.html", "budget.html", "next.html", "moved.html", "property-tax.html", "about.html", "local.html", "local/map.html", "transfers.html"]
SKIP = {"script", "style", "svg", "table", "nav", "noscript"}
PROSE = {"h1", "h2", "h3", "p", "li", "summary"}


class Prose(HTMLParser):
    """Collects the text of each prose element, leaving out scripts, charts, tables and menus."""

    def __init__(self):
        super().__init__()
        self.skip, self.stack, self.out = 0, [], []

    def handle_starttag(self, tag, attrs):
        if tag in SKIP:
            self.skip += 1
        elif tag in PROSE and not self.skip:
            self.stack.append([])

    def handle_endtag(self, tag):
        if tag in SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in PROSE and self.stack and not self.skip:
            self.out.append(re.sub(r"\s+", " ", " ".join(self.stack.pop())).strip())

    def handle_data(self, data):
        if self.stack and not self.skip:
            self.stack[-1].append(data)


def prose(name):
    p = Prose()
    p.feed((SITE / name).read_text(encoding="utf-8"))
    return p.out


def test_no_dashes_or_semicolons_in_prose():
    bad = [(n, t[:120]) for n in PAGES for t in prose(n) if re.search(r"[—–;]", t)]
    assert not bad, bad


def test_the_check_reads_prose():
    assert any("short of its minimum reserve" in t for t in prose("index.html"))


def test_no_bracketed_placeholders():
    for p in SITE.rglob("*.html"):
        assert not re.search(r"\[Your [a-z -]+\]", p.read_text(encoding="utf-8")), p.name
