"""Build the Federal Data Stories hub, https://data-stories.abigailhaddad.com

    python -m data_stories.build --posts ../usajobs-weekly/posts --posts ../tracker-weekly/posts --out dist

Reads posts/<slug>/<YYYY-MM-DD>.md from each --posts folder (each file: front matter, then the email body in
Markdown exactly as sent) and writes, all paths lowercase:

    index.html                    what the list is, sign-up form with a checkbox per topic and a card per topic,
                                  both under site.yaml's group headings
    <slug>/index.html             one hosted source's editions, newest first (a topic has one source, or several
                                  under one tag: e.g. AI news has congress-ai and fr-ai)
    <slug>/<week>/index.html      one edition
    <slug>/feed.xml               RSS 2.0 per hosted topic (valid and empty until the first edition)
    feed.xml                      RSS 2.0, every hosted topic
    style.css, signup.js, 404.html, _headers, _redirects
    preview/<name>/index.html     with --previews: one page per previews/<name>.md (front matter: title). Drafts to
                                  show someone by link: noindex (meta tag and X-Robots-Tag header), and linked from
                                  no other page or feed.

A post that breaks the contract (unknown slug, topic that isn't the slug's Buttondown tag, week that isn't the
file name (topic must be the tag of the topic that owns the slug), week that isn't a Monday (the 1st of a month for a monthly topic), bad sent_at, "[Example]" subject, duplicate week) stops the build with every problem
listed. Nothing is skipped silently.
"""
from __future__ import annotations

import argparse
import datetime as dt
import email.utils
import html
import json
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

from markdown_it import MarkdownIt

from .topics import COPY, GROUPS, HOSTED, TOPIC_OF, TOPICS, Group, Source, Topic

SITE_URL = "https://data-stories.abigailhaddad.com"
TITLE = "Federal Data Stories"
SUBSCRIBE_FORM_URL = "https://buttondown.com/api/emails/embed-subscribe/abigailhaddad"
REPO_URL = "https://github.com/abigailhaddad/data-stories"
FEED_ITEMS = 50          # per-topic feed
ALL_FEED_ITEMS = 100     # combined feed
EASTERN = ZoneInfo("America/New_York")
REQUIRED = ("topic", "slug", "week", "subject", "sent_at")
FILE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}\.md$")


class PostError(Exception):
    pass


@dataclass(frozen=True)
class Post:
    topic: Source           # the source (slug) it was read from; topic.tag is its Buttondown tag
    week: dt.date
    subject: str
    sent_at: dt.datetime
    body: str
    source: str
    example: bool = False   # front matter `example: true`: an example edition, never emailed
    period: str = ""        # front matter `period`: the week an edition covers, as its pipeline words it (boards)

    @property
    def path(self) -> str:
        return f"{self.topic.slug}/{self.week.isoformat()}/"


# ---------- reading posts ----------

def parse_front_matter(text: str) -> tuple[dict, str]:
    """`key: value` lines between --- fences. A value in double quotes is a JSON string (the pipelines write it
    with json.dumps); anything else is taken as-is."""
    text = text.lstrip("﻿").replace("\r\n", "\n")
    if not text.startswith("---\n"):
        raise PostError("does not start with a --- front-matter line")
    end = text.find("\n---\n", 3)
    if end < 0:
        raise PostError("front matter has no closing --- line")
    meta: dict[str, str] = {}
    for line in text[4:end].split("\n"):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            raise PostError(f"front-matter line is not key: value: {line!r}")
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if k in meta:
            raise PostError(f"front-matter key {k!r} appears twice")
        if v.startswith('"'):
            try:
                v = json.loads(v)
            except json.JSONDecodeError as exc:
                raise PostError(f"{k}: quoted value is not a valid JSON string: {exc}") from None
            if not isinstance(v, str):
                raise PostError(f"{k}: quoted value is not a string")
        meta[k] = v
    return meta, text[end + 5:]


def parse_sent_at(s: str) -> dt.datetime:
    try:
        t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        raise PostError(f"sent_at is not an ISO timestamp: {s!r}") from None
    if t.tzinfo is None:
        raise PostError(f"sent_at has no time zone: {s!r}")
    return t.astimezone(dt.timezone.utc)


def read_post(path: Path) -> Post:
    slug_dir = path.parent.name
    if slug_dir not in HOSTED:
        raise PostError(f"folder {slug_dir!r} is not a hosted topic slug ({', '.join(sorted(HOSTED))})")
    if not FILE_RE.match(path.name):
        raise PostError("file name is not YYYY-MM-DD.md")
    meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
    missing = [k for k in REQUIRED if not meta.get(k)]
    if missing:
        raise PostError(f"front matter is missing {', '.join(missing)}")
    topic = HOSTED[slug_dir]
    if meta["slug"] != slug_dir:
        raise PostError(f"slug {meta['slug']!r} is not the folder name {slug_dir!r}")
    if meta["topic"] != topic.tag:
        raise PostError(f"topic {meta['topic']!r} is not the Buttondown tag for {slug_dir!r}: {topic.tag!r}")
    try:
        week = dt.date.fromisoformat(meta["week"])
    except ValueError:
        raise PostError(f"week is not a date: {meta['week']!r}") from None
    if meta["week"] != path.stem:
        raise PostError(f"week {meta['week']} is not the file name {path.name}")
    if topic.cadence == "monthly":
        if week.day != 1:
            raise PostError(f"week {week} is not the first of a month (monthly topic)")
    elif week.weekday() != 0:
        raise PostError(f"week {week} is not a Monday")
    subject = meta["subject"].strip()
    if subject.lower().startswith("[example]"):
        raise PostError("subject starts with [Example]: examples are never published")
    if not body.strip():
        raise PostError("body is empty")
    ex = meta.get("example", "false").strip().lower()
    if ex not in ("true", "false"):
        raise PostError(f"example must be true or false: {meta['example']!r}")
    return Post(topic, week, subject, parse_sent_at(meta["sent_at"]), body.strip("\n") + "\n", str(path),
                example=ex == "true", period=(meta.get("period") or "").strip())


def edition_label(p: Post) -> str:
    """'Sent November 23, 2026'; for a post never emailed (front matter example: true) the week it covers,
    'Week of Nov 16–22', or for a monthly topic the month, 'November 2026'."""
    if not p.example:
        return f"Sent {sent_label(p.sent_at)}"
    if p.topic.cadence == "monthly":
        return f"{p.week:%B %Y}"
    if p.topic.period_from_post and p.period:
        return p.period[:1].upper() + p.period[1:]
    end = p.week + dt.timedelta(days=6)
    span = f"{p.week:%b} {p.week.day}–{end.day}" if end.month == p.week.month else f"{p.week:%b} {p.week.day}–{end:%b} {end.day}"
    return f"Week of {span}"


def load_posts(folders: list[Path]) -> tuple[list[Post], list[str]]:
    """Every post under each folder's <slug>/*.md. Returns (posts, notes); raises SystemExit listing every
    broken post. A missing folder is a note, not an error: the pipelines create posts/ on their first send."""
    posts, errors, notes = [], [], []
    seen: dict[tuple[str, dt.date], str] = {}
    for folder in folders:
        if not folder.is_dir():
            notes.append(f"{folder}: no posts folder yet")
            continue
        for entry in sorted(folder.iterdir()):
            if entry.name.startswith("."):
                continue
            if not entry.is_dir():
                errors.append(f"{entry}: expected only <slug>/ folders in posts/")
                continue
            files = sorted(p for p in entry.iterdir() if not p.name.startswith("."))
            for p in files:
                try:
                    post = read_post(p)
                except PostError as exc:
                    errors.append(f"{p}: {exc}")
                    continue
                key = (post.topic.slug, post.week)
                if key in seen:
                    errors.append(f"{p}: same topic and week as {seen[key]}")
                    continue
                seen[key] = str(p)
                posts.append(post)
    if errors:
        raise SystemExit("Posts that break the contract:\n  " + "\n  ".join(errors))
    return posts, notes


def source_problems(folders: list[Path], posts: list[Post]) -> list[str]:
    """Every hosted source needs posts: a repo checked out without posts/ (renamed repo, wrong branch, a sparse
    checkout of a missing path) would otherwise drop its editions from the archive and feeds with a green deploy.
    A source marked awaiting_first_send in site.yaml is the one exception, and it must have none (remove the mark
    when its first post lands)."""
    counts: dict[str, int] = {}
    for p in posts:
        counts[p.topic.slug] = counts.get(p.topic.slug, 0) + 1
    problems = []
    for slug, src in HOSTED.items():
        n = counts.get(slug, 0)
        repo = src.repo.split("/")[-1]
        folder = next((f for f in folders if f.parent.name == repo), None)
        if src.awaiting_first_send:
            if n:
                problems.append(f"{slug}: has {n} posts, so remove awaiting_first_send from site.yaml")
        elif n == 0:
            if folder is None:
                why = f"no --posts folder was given for its repo {src.repo}"
            elif not folder.is_dir():
                why = f"{folder} is missing (is {src.repo} checked out, with a posts/ folder?)"
            else:
                why = f"{folder / slug} has no posts"
            problems.append(f"{slug}: {why}")
    return problems


def newest_first(posts: list[Post]) -> list[Post]:
    return sorted(posts, key=lambda p: (p.week, p.sent_at, p.topic.slug), reverse=True)


# ---------- Markdown ----------

def render_markdown(md: str, base_url: str) -> str:
    """CommonMark with raw HTML off: any HTML in the email shows as text. markdown-it drops javascript:, vbscript:,
    file: and non-image data: links. Every link and image is made absolute against base_url, so the same HTML
    works on the page and in feed readers."""
    parser = MarkdownIt("commonmark", {"html": False, "linkify": False, "typographer": False})

    def link_open(renderer, tokens, idx, options, env):
        tok = tokens[idx]
        tok.attrSet("href", urljoin(base_url, tok.attrGet("href") or ""))
        return renderer.renderToken(tokens, idx, options, env)

    def image(renderer, tokens, idx, options, env):
        tok = tokens[idx]
        tok.attrSet("src", urljoin(base_url, tok.attrGet("src") or ""))
        return type(renderer).image(renderer, tokens, idx, options, env)

    parser.add_render_rule("link_open", link_open)
    parser.add_render_rule("image", image)
    return parser.render(md)


# ---------- HTML ----------

def e(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


_INLINE = MarkdownIt("commonmark", {"html": False, "linkify": False, "typographer": False})


def copy(key: str, root: str = "") -> str:
    """A sentence from site.yaml's copy, as HTML: Markdown links allowed, {root} and {repo} filled in."""
    return _INLINE.renderInline(COPY[key].replace("{root}", root).replace("{repo}", REPO_URL))


def date_label(d: dt.date) -> str:
    return f"{d:%B} {d.day}, {d.year}"


def sent_label(t: dt.datetime) -> str:
    return date_label(t.astimezone(EASTERN).date())


def page(title: str, body: str, *, depth: int, description: str = "", feed: tuple[str, str] | None = None,
         noindex: bool = False) -> str:
    root = "../" * depth
    robots = '<meta name="robots" content="noindex, nofollow">\n' if noindex else ""
    feed_title, feed_href = feed or (f"{TITLE}: all hosted topics", f"{root}feed.xml")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(description or COPY['meta_description'])}">
<meta name="referrer" content="no-referrer">
{robots}<link rel="stylesheet" href="{root}style.css">
<link rel="alternate" type="application/rss+xml" title="{e(feed_title)}" href="{e(feed_href)}">
</head>
<body>
<header class="site"><a class="brand" href="{root or './'}">{e(TITLE)}</a>
<nav><a href="{root or './'}#topics">Topics</a> <a href="{root or './'}#subscribe">Subscribe</a> <a href="{root}feed.xml">RSS</a></nav>
</header>
<main>
{body}
</main>
<footer class="site"><p>{copy("footer", root)}</p></footer>
</body>
</html>
"""


def source_name(s: Source) -> str:
    """The topic's tag, plus the source's label when the topic has more than one: '<tag> · <label>'."""
    return f"{s.tag} · {COPY[s.label]}" if s.label else s.tag


def group_topics(g: Group) -> list[Topic]:
    return [t for t in TOPICS if t.group == g.id]


def multi_signup_form(root: str) -> str:
    groups = "\n".join(
        f'<fieldset class="group"><legend>{e(g.heading)}</legend>\n<ul class="boxes">\n'
        + "\n".join(f'<li><label><input type="checkbox" name="tag" value="{e(t.tag)}"> {e(t.tag)}</label></li>'
                    for t in group_topics(g))
        + "\n</ul></fieldset>" for g in GROUPS)
    return f"""<form class="signup topics" id="subscribe" action="{SUBSCRIBE_FORM_URL}" method="post">
<fieldset><legend>{copy('pick_legend')}</legend>
{groups}
</fieldset>
<label for="bd-email">Email address</label>
<input type="email" name="email" id="bd-email" required autocomplete="email" placeholder="you@example.com">
<input type="hidden" name="embed" value="1">
<button type="submit">Subscribe</button>
<p class="note" id="pick-one" role="alert" hidden>{copy('pick_one')}</p>
</form>
<script src="{root}signup.js"></script>"""


def single_signup_form(t: Source) -> str:
    note = f'<p class="note">{copy("both_emails")}</p>' if t.label else ""
    return (f'<form class="signup" id="subscribe-topic" action="{SUBSCRIBE_FORM_URL}" method="post">'
            f'<label for="bd-email">Get {e(t.tag)} by email</label> '
            '<input type="email" name="email" id="bd-email" required autocomplete="email" placeholder="you@example.com"> '
            '<input type="hidden" name="embed" value="1">'
            f'<input type="hidden" name="tag" value="{e(t.tag)}">'
            f'<button type="submit">Subscribe</button>{note}</form>')


def source_links(s: Source) -> str:
    return " · ".join([f'<a href="{s.slug}/">Archive</a>', f'<a href="{s.slug}/feed.xml">RSS</a>']
                      + [f'<a href="{e(u)}">{e(x)}</a>' for x, u in s.extra])


def card(t: Topic, by_slug: dict[str, list[Post]]) -> str:
    if t.hosted:
        posts = newest_first([p for s in t.sources for p in by_slug.get(s.slug, [])])
        status = (f'<p class="meta">Latest: <a href="{posts[0].path}">{e(posts[0].subject)}</a></p>' if posts
                  else f'<p class="meta">{copy("no_editions")}</p>')
        if len(t.sources) == 1:
            title = f'<a href="{t.sources[0].slug}/">{e(t.tag)}</a>'
            links = f'<p class="links">{source_links(t.sources[0])}</p>'
        else:
            title = e(t.tag)
            links = "\n".join(f'<p class="links">{e(COPY[s.label])}: {source_links(s)}</p>' for s in t.sources)
    else:
        title = f'<a href="{e(t.site)}">{e(t.tag)}</a>'
        ls = [f'<a href="{e(t.site)}">{"Site" if "abigailhaddad.com" in t.site else "Data"}</a>']
        if t.feed:
            ls.append(f'<a href="{e(t.feed)}">RSS</a>')
        ls += [f'<a href="{e(u)}">{e(x)}</a>' for x, u in t.extra]
        status, links = "", f'<p class="links">{" · ".join(ls)}</p>'
    return f'<li class="card"><h4>{title}</h4>\n<p>{e(t.description)}</p>\n{status}\n{links}</li>'


def home_page(by_topic: dict[str, list[Post]]) -> str:
    cards = "\n".join(
        f'<h3 id="{e(g.id)}">{e(g.heading)}</h3>\n<ul class="cards">\n'
        + "\n".join(card(t, by_topic) for t in group_topics(g)) + "\n</ul>" for g in GROUPS)
    body = f"""<h1>{e(TITLE)}</h1>
{multi_signup_form("")}
<h2 id="topics">Topics</h2>
<p class="note">{copy("topics_note")}</p>
{cards}"""
    return page(TITLE, body, depth=0)


def load_methods(folders: list[Path]) -> dict[str, str]:
    """methods/<slug>.md from each pipeline repo: how that topic's list is made. Each email links to
    /<slug>/#how instead of repeating it, so a hosted topic without one stops the build."""
    out = {}
    for folder in folders:
        for f in sorted(Path(folder).glob("*.md")) if Path(folder).is_dir() else []:
            out[f.stem] = f.read_text(encoding="utf-8")
    missing = sorted(set(HOSTED) - set(out))
    if missing:
        raise SystemExit("no methods/<slug>.md for: " + ", ".join(missing) + " (the emails link to /<slug>/#how)")
    return out


def topic_page(t: Source, posts: list[Post], method: str = "") -> str:
    if posts:
        items = "\n".join(
            f'<li><a href="{p.week.isoformat()}/">{e(p.subject)}</a>'
            f'<span class="date">{edition_label(p)}</span></li>' for p in posts)
        lst = f'<ol class="weeks" reversed>\n{items}\n</ol>'
    else:
        lst = f'<p class="empty">{copy("no_editions")}</p>'
    name = source_name(t)
    others = "".join(f' · <a href="../{o.slug}/">{e(source_name(o))}</a>'
                     for o in TOPIC_OF[t.slug].sources if o.slug != t.slug)
    body = f"""<h1>{e(name)}</h1>
<p>{e(t.description)}</p>
<p class="meta"><a href="feed.xml">RSS feed for {e(name)}</a>{"".join(f' · <a href="{e(u)}">{e(x)}</a>' for x, u in t.extra)}{others} · <a href="../">All topics</a></p>
{single_signup_form(t)}
<h2>Editions</h2>
{lst}
<h2 id="how">How this is made</h2>
{render_markdown(method, f"{SITE_URL}/{t.slug}/") if method else f'<p class="empty">{copy("no_method")}</p>'}"""
    return page(f"{name} · {TITLE}", body, depth=1, description=t.description,
                feed=(f"{TITLE}: {name}", "feed.xml"))


def edition_page(p: Post, newer: Post | None, older: Post | None) -> str:
    t = p.topic
    nav = []
    if older:
        nav.append(f'<a href="../{older.week.isoformat()}/">← Previous edition</a>')
    nav.append(f'<a href="../">All {e(source_name(t))} editions</a>')
    if newer:
        nav.append(f'<a href="../{newer.week.isoformat()}/">Next edition →</a>')
    body = f"""<p class="dateline"><a href="../">{e(source_name(t))}</a> · {edition_label(p)}</p>
<h1>{e(p.subject)}</h1>
<article class="edition">
{render_markdown(p.body, SITE_URL + "/" + p.path)}
</article>
<p class="pager">{" · ".join(nav)}</p>
{single_signup_form(t)}"""
    return page(f"{p.subject} · {TITLE}", body, depth=2, description=t.description,
                feed=(f"{TITLE}: {source_name(t)}", "../feed.xml"))


PREVIEW_NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def load_previews(folder: Path) -> dict[str, tuple[str, str]]:
    """previews/<name>.md -> {name: (title, Markdown body)}. A bad name or missing title stops the build."""
    out, problems = {}, []
    for f in sorted(Path(folder).glob("*.md")):
        if f.name == "README.md":
            continue
        if not PREVIEW_NAME.match(f.stem):
            problems.append(f"{f}: name must be lowercase letters, digits and hyphens")
            continue
        try:
            meta, md = parse_front_matter(f.read_text(encoding="utf-8"))
        except PostError as exc:
            problems.append(f"{f}: {exc}")
            continue
        if not meta.get("title"):
            problems.append(f"{f}: no title in the front matter")
            continue
        out[f.stem] = (meta["title"], md)
    if problems:
        raise SystemExit("bad preview files:\n" + "\n".join(problems))
    return out


def preview_page(name: str, title: str, md: str) -> str:
    body = f"""<h1>{e(title)}</h1>
<article class="edition">
{render_markdown(md, f"{SITE_URL}/preview/{name}/")}
</article>"""
    return page(f"{title} · {TITLE}", body, depth=2, noindex=True)


# ---------- RSS ----------

def x(s) -> str:
    """Escape for XML text and attributes (also strips characters XML 1.0 forbids)."""
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]", "", "" if s is None else str(s))
    return html.escape(s, quote=True)


def rss(title: str, link: str, description: str, self_url: str, posts: list[Post]) -> str:
    """Examples are never emailed, so they stay out of feeds (they are on the site, marked as examples)."""
    posts = [p for p in posts if not p.example]
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">', "<channel>",
           f"<title>{x(title)}</title>", f"<link>{x(link)}</link>", f"<description>{x(description)}</description>",
           "<language>en-us</language>", f'<atom:link href="{x(self_url)}" rel="self" type="application/rss+xml"/>']
    if posts:
        out.append(f"<lastBuildDate>{email.utils.format_datetime(max(p.sent_at for p in posts))}</lastBuildDate>")
    for p in posts:
        url = f"{SITE_URL}/{p.path}"
        out += ["<item>", f"<title>{x(p.subject)}</title>", f"<link>{x(url)}</link>",
                f'<guid isPermaLink="true">{x(url)}</guid>',
                f"<pubDate>{email.utils.format_datetime(p.sent_at)}</pubDate>",
                f"<category>{x(p.topic.tag)}</category>",
                f"<description>{x(render_markdown(p.body, url))}</description>", "</item>"]
    return "\n".join(out + ["</channel>", "</rss>"]) + "\n"


# ---------- static files ----------

SIGNUP_JS = """// Buttondown subscribes people with no topic when no box is ticked, and they would get nothing.
(function () {
  var f = document.getElementById("subscribe");
  if (!f) return;
  f.addEventListener("submit", function (ev) {
    if (!f.querySelector('input[name="tag"]:checked')) {
      ev.preventDefault();
      document.getElementById("pick-one").hidden = false;
    }
  });
})();
"""

# Cloudflare Pages redirects for renamed topics: old URLs keep working.
REDIRECTS = """/congress-hiring /congress-workforce/ 301
/congress-hiring/ /congress-workforce/ 301
/congress-hiring/* /congress-workforce/:splat 301
"""

HEADERS = """/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: no-referrer
  X-Frame-Options: DENY
  Content-Security-Policy: default-src 'self'; img-src 'self' https:; script-src 'self'; style-src 'self'; form-action https://buttondown.com; base-uri 'none'; frame-ancestors 'none'
/*.xml
  Content-Type: application/rss+xml; charset=utf-8
/preview/*
  X-Robots-Tag: noindex, nofollow
"""

CSS = """:root{--bg:#fbfbf8;--fg:#1d1d1f;--muted:#5f6368;--line:#e2e1da;--accent:#0f6b5c;--quote:#f1f1ec}
@media (prefers-color-scheme: dark){:root{--bg:#141414;--fg:#e8e6e1;--muted:#a3a19c;--line:#2e2d2a;--accent:#5fc7b0;--quote:#1f1e1c}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:17px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif}
header.site,main,footer.site{max-width:46rem;margin:0 auto;padding:0 16px}
header.site{display:flex;flex-wrap:wrap;gap:.5rem 1.5rem;align-items:baseline;justify-content:space-between;padding-top:1rem;padding-bottom:.75rem;border-bottom:1px solid var(--line)}
.brand{font-weight:800;font-size:1.2rem;text-decoration:none;color:var(--fg)}
nav a{margin-right:1rem;color:var(--muted)}
a{color:var(--accent);overflow-wrap:anywhere}
h1{font-size:1.6rem;line-height:1.25;margin:1.5rem 0 .75rem}
h2{font-size:1.2rem;line-height:1.3;margin:2rem 0 .5rem}
h3{font-size:1.1rem;margin:1.75rem 0 .25rem}
h4{font-size:1.05rem;margin:0 0 .25rem}
.meta,.dateline,.note,.date,.empty{color:var(--muted)}
.meta,.note{font-size:.95rem}
.dateline{margin:1.5rem 0 0;font-size:.95rem}
blockquote{margin:.75rem 0;padding:.5rem 1rem;background:var(--quote);border-left:3px solid var(--accent)}
form.signup{margin:1.25rem 0;padding:.75rem 1rem;border:1px solid var(--line);display:flex;flex-wrap:wrap;gap:.5rem;align-items:center}
form.signup label[for]{flex-basis:100%;font-weight:600}
form.signup input[type=email]{flex:1;min-width:12rem;padding:.4rem .5rem;font:inherit;border:1px solid var(--line);background:var(--bg);color:var(--fg)}
form.signup button{padding:.4rem .9rem;font:inherit;border:0;background:var(--accent);color:var(--bg);cursor:pointer}
form.topics fieldset{border:0;margin:0;padding:0;flex-basis:100%}
form.topics legend{font-weight:600;padding:0}
form.topics fieldset.group{margin-top:.75rem}
form.topics fieldset.group legend{font-weight:600;font-size:.95rem;color:var(--muted)}
ul.boxes{list-style:none;margin:.25rem 0 0;padding:0;columns:2 14rem;column-gap:1.5rem}
ul.boxes li{margin:0;padding:.15rem 0;break-inside:avoid}
ul.boxes label{font-weight:400}
.note[hidden]{display:none}
form.signup p.note{flex-basis:100%;margin:0}
ul.cards{list-style:none;padding:0;margin:0}
li.card{border-top:1px solid var(--line);padding:1rem 0}
li.card p{margin:.3rem 0}
.links a{white-space:nowrap}
.weeks{padding-left:1.3rem}
.weeks li{margin:.6rem 0}
.date{display:block;font-size:.9rem}
.edition{overflow-wrap:anywhere}
.edition li{margin:.3rem 0}
.pager{margin:2rem 0}
footer.site{margin-top:3rem;padding-top:1rem;padding-bottom:2rem;border-top:1px solid var(--line);color:var(--muted);font-size:.9rem}
"""


def not_found_page() -> str:
    # Root-absolute links: Pages serves this file for any missing path, at any depth.
    body = '<h1>Not found</h1><p><a href="/">Federal Data Stories: all topics</a></p>'
    return page(f"Not found · {TITLE}", body, depth=0).replace('href="style.css"', 'href="/style.css"') \
        .replace('href="./', 'href="/').replace('href="feed.xml"', 'href="/feed.xml"') \
        .replace('src="signup.js"', 'src="/signup.js"')


# ---------- build ----------

def build(posts: list[Post], out: Path, methods: dict[str, str] | None = None,
          previews: dict[str, tuple[str, str]] | None = None) -> list[str]:
    out = Path(out)
    if out.name != "dist":
        raise SystemExit(f"refusing to wipe {out}: the output directory must be named dist")
    if out.exists():
        shutil.rmtree(out)
    by_topic: dict[str, list[Post]] = {s: [] for s in HOSTED}
    for p in newest_first(posts):
        by_topic[p.topic.slug].append(p)
    files = {"index.html": home_page(by_topic), "style.css": CSS, "signup.js": SIGNUP_JS, "_headers": HEADERS, "_redirects": REDIRECTS,
             "404.html": not_found_page(),
             "feed.xml": rss(f"{TITLE}: all hosted topics", SITE_URL + "/",
                             COPY["all_feed_description"],
                             SITE_URL + "/feed.xml", newest_first([p for p in posts if not p.example])[:ALL_FEED_ITEMS])}
    for slug, t in HOSTED.items():
        ps = by_topic[slug]
        files[f"{slug}/index.html"] = topic_page(t, ps, (methods or {}).get(slug, ""))
        files[f"{slug}/feed.xml"] = rss(f"{TITLE}: {source_name(t)}", f"{SITE_URL}/{slug}/", t.description,
                                        f"{SITE_URL}/{slug}/feed.xml", [p for p in ps if not p.example][:FEED_ITEMS])
        for i, p in enumerate(ps):
            files[f"{p.path}index.html"] = edition_page(p, ps[i - 1] if i > 0 else None,
                                                        ps[i + 1] if i + 1 < len(ps) else None)
    for name, (title, md) in (previews or {}).items():
        files[f"preview/{name}/index.html"] = preview_page(name, title, md)
    for rel, text in files.items():
        if rel != rel.lower():
            raise SystemExit(f"path has uppercase letters (Cloudflare Pages is case-sensitive): {rel}")
        f = out / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    return sorted(files)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--posts", type=Path, action="append", default=[],
                    help="a posts/ folder holding <slug>/<YYYY-MM-DD>.md (repeatable)")
    ap.add_argument("--methods", type=Path, action="append", default=[],
                    help="a methods/ folder holding <slug>.md: how each topic is made (repeatable)")
    ap.add_argument("--previews", type=Path, help="a folder of <name>.md drafts, each built to preview/<name>/ (noindex, unlinked)")
    ap.add_argument("--out", type=Path, default=Path("dist"))
    a = ap.parse_args(argv)
    posts, notes = load_posts(a.posts)
    for n in notes:
        print(n)
    problems = source_problems(a.posts, posts)
    if problems:
        raise SystemExit("Hosted topics with no posts (a missing repo or posts/ folder would otherwise deploy green "
                         "with the editions gone):\n  " + "\n  ".join(problems))
    files = build(posts, a.out, load_methods(a.methods) if a.methods else None,
                  load_previews(a.previews) if a.previews else None)
    counts = {s: sum(1 for p in posts if p.topic.slug == s) for s in HOSTED}
    print(f"{len(posts)} editions ({', '.join(f'{s} {n}' for s, n in counts.items())}); {len(files)} files in {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
