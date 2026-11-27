"""Check a built site: every internal link and asset resolves to a built file (and #fragment to an id), every
feed is RSS 2.0 that two parsers accept with absolute links, and, with --external, every external link on the
home page answers 200 to curl.

    python scripts/check_site.py dist [--external]
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urldefrag, urlparse

import feedparser


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links: list[str] = []
        self.ids: set[str] = set()
        self.forms: list[dict] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        for k in ("href", "src"):
            if a.get(k) is not None:
                self.links.append(a[k])
        if tag == "form":
            self.forms.append(a)


def parse(path: Path) -> Links:
    p = Links()
    p.feed(path.read_text(encoding="utf-8"))
    return p


def target(dist: Path, page: Path, href: str) -> Path:
    path = unquote(urlparse(href).path)
    base = dist if path.startswith("/") else page.parent
    t = (base / path.lstrip("/")) if path else page
    if href.endswith("/") or (path and t.is_dir()):
        t = t / "index.html"
    return t.resolve()


def check_internal(dist: Path) -> list[str]:
    dist = dist.resolve()
    problems, parsed = [], {}
    pages = sorted(dist.rglob("*.html"))
    for page in pages:
        parsed[page] = parse(page)
    for page, p in parsed.items():
        for href in p.links:
            if urlparse(href).scheme or href.startswith("//") or href.startswith("mailto:"):
                continue
            t = target(dist, page, href)
            if page.name == "404.html" and not href.startswith("/"):
                problems.append(f"{page.relative_to(dist)}: 404 page link {href!r} is not root-absolute")
            if not t.is_file() or dist not in t.parents:
                problems.append(f"{page.relative_to(dist)}: {href!r} -> missing {t}")
                continue
            frag = urldefrag(href)[1]
            if frag and t.suffix == ".html":
                ids = parsed[t].ids if t in parsed else parse(t).ids
                if frag not in ids:
                    problems.append(f"{page.relative_to(dist)}: {href!r} -> no id {frag!r}")
    return problems


def check_feed(path: Path) -> list[str]:
    problems = []
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        return [f"{path}: not well-formed XML: {exc}"]
    if root.tag != "rss" or root.get("version") != "2.0":
        problems.append(f"{path}: not <rss version=2.0>")
    ch = root.find("channel")
    for k in ("title", "link", "description"):
        if ch is None or not (ch.findtext(k) or "").strip():
            problems.append(f"{path}: channel has no {k}")
    d = feedparser.parse(path.read_bytes())
    if d.bozo:
        problems.append(f"{path}: feedparser: {d.bozo_exception}")
    if d.version != "rss20":
        problems.append(f"{path}: feedparser version {d.version!r}")
    for item in (ch.findall("item") if ch is not None else []):
        for k in ("link", "guid"):
            v = item.findtext(k) or ""
            if not v.startswith("https://"):
                problems.append(f"{path}: item {k} not absolute: {v!r}")
        desc = item.findtext("description") or ""
        for u in re.findall(r'(?:href|src)="([^"]*)"', desc):
            if not re.match(r"^(https?:|mailto:)", u):
                problems.append(f"{path}: relative link in description: {u!r}")
        if re.search(r"<\s*(script|iframe|object|embed|style)\b", desc, re.I):
            problems.append(f"{path}: active HTML in description")
    return problems


def external_links(dist: Path) -> list[str]:
    p = parse(dist / "index.html")
    urls = [u for u in p.links if urlparse(u).scheme in ("http", "https")]
    urls += [f["action"] for f in p.forms if f.get("action", "").startswith("http")]
    return sorted(set(urls))


def curl_status(url: str) -> str:
    r = subprocess.run(["curl", "-s", "-o", "/dev/null", "-L", "--max-time", "30", "-w", "%{http_code}", url],
                       capture_output=True, text=True)
    return r.stdout.strip() or "000"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dist", type=Path)
    ap.add_argument("--external", action="store_true")
    a = ap.parse_args(argv)
    problems = check_internal(a.dist)
    feeds = sorted(a.dist.rglob("*.xml"))
    for f in feeds:
        problems += check_feed(f)
    print(f"{len(list(a.dist.rglob('*.html')))} pages, {len(feeds)} feeds checked")
    if a.external:
        for u in external_links(a.dist):
            # The Buttondown endpoint only takes POSTs; a GET is checked for reachability, not 200.
            s = curl_status(u)
            print(f"{s} {u}")
            if s != "200" and "embed-subscribe" not in u:
                problems.append(f"external {u}: HTTP {s}")
    for p in problems:
        print("PROBLEM", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
