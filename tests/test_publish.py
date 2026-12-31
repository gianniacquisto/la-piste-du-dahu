"""Checks on what search engines, link previews and home screens read."""
import json, re
from pathlib import Path
from urllib.parse import urlsplit
from skigraph.export import SITE
from skigraph.resorts import RESORTS

DOCS = Path(__file__).resolve().parent.parent / "docs"
PAGE = (DOCS / "index.html").read_text()
START = PAGE[:PAGE.index("const ALL=")]


def test_the_start_of_the_page_stands_on_its_own():
    assert len(START.encode()) < 200_000  # Google stops at 2 MB, and previews much sooner
    assert "<!--" not in START
    for k in RESORTS:
        assert f'href="#{k}"' in START
    for credit in ("openstreetmap.org/copyright", "camptocamp.org", "by-sa/3.0"):
        assert credit in START


def test_every_address_is_the_public_one_and_every_file_exists():
    assert f'<link rel="canonical" href="{SITE}">' in START
    image = re.search(r'og:image" content="([^"]+)', START)[1]
    assert image.startswith(SITE) and (DOCS / image[len(SITE):]).stat().st_size < 600_000
    for f in re.findall(r'<link rel="(?:icon|apple-touch-icon|manifest)" href="([^"]+)', START):
        assert (DOCS / f).exists()
    for i in json.loads((DOCS / "site.webmanifest").read_text())["icons"]:
        assert (DOCS / i["src"]).exists()
    assert SITE in (DOCS / "sitemap.xml").read_text() and SITE in (DOCS / "robots.txt").read_text()
    host = urlsplit(SITE).hostname
    assert (DOCS / "CNAME").exists() != host.endswith(".github.io")
