import html
import json
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import feedparser
import pytest

from data_stories import build as B
from data_stories import topics as T
from data_stories.topics import GROUPS as SITE_GROUPS, HOSTED, TOPICS

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_site  # noqa: E402

GROUPS = {
    "Issues in Congress and the Federal Register": [
        "AI news", "Federal workforce", "Nuclear energy", "Permitting reform", "Jones Act", "Paperwork Reduction Act",
        "Privacy Act", "Transparency, ethics and congressional capacity"],
    "Federal jobs and workforce": [
        "EHRI data releases", "Federal union contracts", "OPM what's what", "EEOC decisions", "Senior tech jobs",
        "Schedule Policy/Career jobs", "Blink-and-you-missed-it jobs", "USAJobs oddities"],
    "Contracts and spending": [
        "J&A digest", "FAR overhaul and acquisition rules", "RFP Watch", "OTA Watch", "DoD contract announcements", "USAspending awards"],
    "Rules and decisions": ["OMB what's what", "Regulations.gov weekly", "OIRA meetings", "Board decisions this week"],
}
TAGS = [t for tags in GROUPS.values() for t in tags]


def write(root: Path, slug: str, week: str, subject: str, body: str, sent_at: str, topic: str | None = None) -> Path:
    """Same bytes as the pipelines' posts.write_post (usajobs-weekly b80665a, tracker-weekly cf5ef40)."""
    topic = topic if topic is not None else HOSTED[slug].tag
    p = root / slug / f"{week}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    front = "\n".join(["---", f"topic: {json.dumps(topic, ensure_ascii=False)}", f"slug: {slug}", f"week: {week}",
                       f"subject: {json.dumps(subject, ensure_ascii=False)}", f"sent_at: {sent_at}", "---"])
    p.write_text(front + "\n" + body.rstrip("\n") + "\n", encoding="utf-8")
    return p


def site(tmp_path, *folders):
    posts, _ = B.load_posts(list(folders))
    out = tmp_path / "dist"
    B.build(posts, out)
    return out


def feed_ok(path: Path):
    assert check_site.check_feed(path) == []
    return feedparser.parse(path.read_bytes())


def test_topics_match_buttondown_tags():
    assert [t.tag for t in TOPICS] == TAGS
    assert sorted(HOSTED) == sorted(["senior-tech", "spc", "short", "usajobs-oddities", "jones-act", "pra", "opm", "eeoc", "cba", "oira", "usaspending", "dod", "boards", "fr-ai", "congress-ai", "congress-workforce",
                                  "congress-permitting", "congress-nuclear", "fr-permitting", "fr-nuclear", "fr-workforce", "privacy", "fr-privacy", "fr-pra",
                                  "congress-transparency", "fr-transparency"])
    # an issue's Congress and Federal Register emails share one tag; slugs (and so URLs) are unchanged
    two = {t.tag: [(s.slug, s.label) for s in t.sources] for t in TOPICS if len(t.sources) > 1}
    assert two == {tag: [(c, "in_congress"), (f, "in_federal_register")] for tag, c, f in [
        ("AI news", "congress-ai", "fr-ai"), ("Federal workforce", "congress-workforce", "fr-workforce"),
        ("Nuclear energy", "congress-nuclear", "fr-nuclear"), ("Permitting reform", "congress-permitting", "fr-permitting"),
        ("Paperwork Reduction Act", "pra", "fr-pra"), ("Privacy Act", "privacy", "fr-privacy"),
        ("Transparency, ethics and congressional capacity", "congress-transparency", "fr-transparency")]}
    assert HOSTED["jones-act"].tag == "Jones Act" and not HOSTED["jones-act"].label
    assert {s: t.cadence for s, t in HOSTED.items() if t.cadence != "weekly"} == {"opm": "monthly", "usaspending": "monthly"}
    for t in TOPICS:
        assert t.hosted != bool(t.site), t.tag
        assert t.description


def test_groups_in_order():
    assert {g.heading: [t.tag for t in TOPICS if t.group == g.id] for g in SITE_GROUPS} == GROUPS
    assert [g.heading for g in SITE_GROUPS] == list(GROUPS)


def _data(**changes):
    import yaml
    d = yaml.safe_load(T.SITE_YAML.read_text(encoding="utf-8"))
    for i, v in changes.items():
        d["topics"][int(i.removeprefix("t"))].update(v)
    return d


@pytest.mark.parametrize("change,msg", [
    ({"t0": {"group": None}}, "has no group"),
    ({"t0": {"group": "nope"}}, "names group 'nope'"),
    ({"t0": {"group": "rules"}}, "comes after a topic in a later group"),
    ({"t1": {"tag": "AI news"}}, "tag 'AI news' appears more than once"),
    ({"t4": {"slug": "pra"}}, "slug 'pra' appears more than once"),
])
def test_bad_group_stops_the_build(change, msg):
    with pytest.raises(ValueError, match=re.escape(msg)):
        T.load(_data(**change))
    d = _data()
    d["topics"][0].pop("group")
    with pytest.raises(ValueError, match="has no group"):
        T.load(d)
    d = _data()
    d["topics"][0]["sources"][1]["label"] = "nope"
    with pytest.raises(ValueError, match="needs a label that is a copy key"):
        T.load(d)
    d = _data()
    d["groups"].append({"id": "empty", "heading": "Empty"})
    with pytest.raises(ValueError, match="group 'empty' has no topics"):
        T.load(d)


def test_home_page_groups_form_and_cards_the_same_way(tmp_path):
    home = (site(tmp_path) / "index.html").read_text()
    form = home.split('id="subscribe"')[1].split("</form>")[0]
    cards = home.split('id="topics"')[1]
    legends = [html.unescape(x) for x in re.findall(r'<fieldset class="group"><legend>([^<]*)</legend>', form)]
    headings = [html.unescape(x) for x in re.findall(r'<h3 id="[^"]*">([^<]*)</h3>', cards)]
    assert legends == headings == list(GROUPS)
    for chunk, (heading, tags) in zip(form.split('<fieldset class="group">')[1:], GROUPS.items()):
        assert [html.unescape(b) for b in re.findall(r'name="tag" value="([^"]*)"', chunk)] == tags, heading
    for chunk, (heading, tags) in zip(cards.split("<h3 ")[1:], GROUPS.items()):
        assert [html.unescape(b) for b in re.findall(r'<h4>(?:<a href="[^"]*">)?([^<]*)(?:</a>)?</h4>', chunk)] == tags, heading


def test_two_source_topic(tmp_path):
    """AI news: one checkbox and one card; each source keeps its own pages, feed and methods; posts from both carry
    the shared tag; the card shows the latest edition across both."""
    a, b = tmp_path / "a", tmp_path / "b"
    write(a, "congress-ai", "2026-11-16", "C 16", "b", "2026-11-25T21:00:00Z")
    write(b, "fr-ai", "2026-11-16", "F 16", "b", "2026-11-24T14:00:00Z")
    write(b, "fr-ai", "2026-11-23", "F 23", "b", "2026-11-30T14:00:00Z")
    out = site(tmp_path, a, b)
    home = (out / "index.html").read_text()
    form = home.split('id="subscribe"')[1].split("</form>")[0]
    assert form.count('value="AI news"') == 1
    card = home.split("<h4>AI news</h4>")[1].split("</li>")[0]
    assert 'Latest: <a href="fr-ai/2026-11-23/">F 23</a>' in card
    assert '<p class="links">In Congress: <a href="congress-ai/">Archive</a> · <a href="congress-ai/feed.xml">RSS</a></p>' in card
    assert ('<p class="links">In the Federal Register: <a href="fr-ai/">Archive</a> · <a href="fr-ai/feed.xml">RSS</a> · '
            '<a href="https://huggingface.co/datasets/abigailhaddad/federal-register">Data</a></p>') in card
    cong = (out / "congress-ai/index.html").read_text()
    assert "<h1>AI news · In Congress</h1>" in cong and 'href="../fr-ai/">AI news · In the Federal Register</a>' in cong
    assert '<input type="hidden" name="tag" value="AI news">' in cong and "both emails on this topic" in cong
    assert "both emails" not in (out / "jones-act/index.html").read_text()      # single-source topics: no note
    assert [e.title for e in feed_ok(out / "fr-ai/feed.xml").entries] == ["F 23", "F 16"]
    assert feed_ok(out / "congress-ai/feed.xml").feed.title == "Federal Data Stories: AI news · In Congress"
    assert check_site.check_internal(out) == []
    old = tmp_path / "old"
    write(old, "fr-ai", "2026-11-16", "s", "b", "2026-11-24T14:00:00Z", topic="AI news in the Federal Register")
    with pytest.raises(SystemExit, match="is not the Buttondown tag for 'fr-ai': 'AI news'"):
        B.load_posts([old])


def test_empty_site(tmp_path):
    out = site(tmp_path)
    for slug in HOSTED:
        page = (out / slug / "index.html").read_text()
        assert "No editions yet." in page
        d = feed_ok(out / slug / "feed.xml")
        assert d.entries == [] and d.feed.title == f"Federal Data Stories: {B.source_name(HOSTED[slug])}"
        assert d.feed.link == f"https://data-stories.abigailhaddad.com/{slug}/"
    assert feed_ok(out / "feed.xml").entries == []
    home = (out / "index.html").read_text()
    assert home.count("No editions yet.") == sum(t.hosted for t in TOPICS)
    assert check_site.check_internal(out) == []
    assert sorted(p.name for p in out.rglob("*") if p.is_file() and p.parent != out and p.name == "index.html") \
        == ["index.html"] * len(HOSTED)  # topic pages only, no edition pages


def test_signup_form_sends_one_tag_per_ticked_topic(tmp_path):
    out = site(tmp_path)
    home = (out / "index.html").read_text()
    p = check_site.parse(out / "index.html")
    assert [f["action"] for f in p.forms] == ["https://buttondown.com/api/emails/embed-subscribe/abigailhaddad"]
    assert p.forms[0]["method"] == "post" and p.forms[0]["id"] == "subscribe"
    boxes = re.findall(r'<input type="checkbox" name="tag" value="([^"]*)">', home)
    assert [html.unescape(b) for b in boxes] == TAGS
    assert '<input type="hidden" name="embed" value="1">' in home
    assert 'type="email" name="email"' in home
    assert 'type="hidden" name="tag"' not in home.split('id="subscribe"')[1].split("</form>")[0]
    # topic pages subscribe to their own topic only
    assert '<input type="hidden" name="tag" value="Schedule Policy/Career jobs">' in (out / "spc/index.html").read_text()
    assert "querySelector('input[name=\"tag\"]:checked')" in (out / "signup.js").read_text()


def test_home_links_existing_sites_and_feeds(tmp_path):
    home = (site(tmp_path) / "index.html").read_text()
    for u in ("https://woah-jas.abigailhaddad.com/", "https://woah-jas.abigailhaddad.com/feed.xml",
              "https://rfp-watch.abigailhaddad.com/", "https://rfp-watch.abigailhaddad.com/feed.xml",
              "https://reg-comments-weekly.abigailhaddad.com/", "https://reg-comments-weekly.abigailhaddad.com/feed.xml",
              "https://ota-watch.abigailhaddad.com/", "https://ota-watch.abigailhaddad.com/feed.xml",
              "https://huggingface.co/datasets/impactproject/opm-ehri-data", "opm/", "opm/feed.xml"):
        assert f'href="{u}"' in home, u
    for slug in HOSTED:
        assert f'href="{slug}/"' in home and f'href="{slug}/feed.xml"' in home


def test_reads_pipeline_front_matter_exactly(tmp_path):
    posts = tmp_path / "posts"
    subj = 'Senior federal tech jobs: week of November 16–22, 2026 (86) "quoted" \\ back'
    write(posts, "senior-tech", "2026-11-16", subj, "Intro.\n\n## A\n\n- x", "2026-11-23T15:02:11Z")
    (p,), _ = B.load_posts([posts])
    assert p.subject == subj and p.topic.tag == "Senior tech jobs" and str(p.week) == "2026-11-16"
    assert p.sent_at.isoformat() == "2026-11-23T15:02:11+00:00"
    assert p.body == "Intro.\n\n## A\n\n- x\n"


def test_editions_newest_first_across_folders(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    write(a, "usajobs-oddities", "2026-11-09", "W 9", "b", "2026-11-16T15:00:00Z")
    write(a, "usajobs-oddities", "2026-11-23", "W 23", "b", "2026-11-30T15:00:00Z")
    write(a, "usajobs-oddities", "2026-11-16", "W 16", "b", "2026-11-23T15:00:00Z")
    write(b, "pra", "2026-11-16", "P 16", "b", "2026-11-23T16:00:00Z")
    out = site(tmp_path, a, b)
    page = (out / "usajobs-oddities/index.html").read_text()
    assert page.index("W 23") < page.index("W 16") < page.index("W 9")
    assert [e.title for e in feed_ok(out / "usajobs-oddities/feed.xml").entries] == ["W 23", "W 16", "W 9"]
    assert [e.title for e in feed_ok(out / "feed.xml").entries] == ["W 23", "P 16", "W 16", "W 9"]
    # prev/next on an edition page
    mid = (out / "usajobs-oddities/2026-11-16/index.html").read_text()
    assert 'href="../2026-11-09/">← Previous' in mid and 'href="../2026-11-23/">Next' in mid
    assert "No editions yet." in (out / "spc/index.html").read_text()
    assert check_site.check_internal(out) == []


def test_escaping_and_absolute_links(tmp_path):
    posts = tmp_path / "posts"
    body = ("Hi <script>alert(1)</script> & <b>bold</b> <img src=x onerror=alert(2)>\n\n"
            "[bad](javascript:alert(3)) [rel](../other) [root](/x) [ok](https://www.usajobs.gov/job/1)\n\n"
            "![pic](img.png)\n")
    write(posts, "usajobs-oddities", "2026-11-16", 'Subj <i>&"x"', body, "2026-11-23T15:02:11Z")
    out = site(tmp_path, posts)
    page = (out / "usajobs-oddities/2026-11-16/index.html").read_text()
    assert "<script>alert" not in page and "&lt;script&gt;alert(1)&lt;/script&gt;" in page
    assert "<b>bold" not in page and "<img src=x" not in page
    assert "javascript:" not in page.split("<article")[1].split("</article>")[0].replace("[bad](javascript:", "")
    assert 'href="javascript:' not in page
    assert "<h1>Subj &lt;i&gt;&amp;&quot;x&quot;</h1>" in page
    assert 'href="https://data-stories.abigailhaddad.com/usajobs-oddities/other"' in page
    assert 'href="https://data-stories.abigailhaddad.com/x"' in page
    assert 'src="https://data-stories.abigailhaddad.com/usajobs-oddities/2026-11-16/img.png"' in page
    d = feed_ok(out / "usajobs-oddities/feed.xml")
    assert d.entries[0].title == 'Subj <i>&"x"'
    assert d.entries[0].link == "https://data-stories.abigailhaddad.com/usajobs-oddities/2026-11-16/"
    desc = ET.parse(out / "usajobs-oddities/feed.xml").getroot().find("channel/item/description").text
    assert "&lt;script&gt;" in desc and "<script" not in desc
    assert check_site.check_internal(out) == []


@pytest.mark.parametrize("kwargs,folder,msg", [
    (dict(topic="Weird jobs"), "spc", "is not the Buttondown tag"),
    (dict(week="2026-11-17"), "spc", "is not a Monday"),
    (dict(subject="[Example] x"), "spc", "examples are never published"),
    (dict(sent_at="2026-11-23 15:02"), "spc", "no time zone"),
    (dict(), "senior_tech", "not a hosted topic slug"),
])
def test_contract_violations_stop_the_build(tmp_path, kwargs, folder, msg):
    root = tmp_path / "posts"
    args = dict(week="2026-11-16", subject="s", sent_at="2026-11-23T15:02:11Z", topic=None) | kwargs
    slug = "spc"
    p = write(root, slug, args["week"], args["subject"], "body", args["sent_at"], args["topic"])
    if folder != slug:
        p.parent.rename(root / folder)
    with pytest.raises(SystemExit, match=re.escape(msg)):
        B.load_posts([root])


def test_week_must_match_file_name_and_slug_folder(tmp_path):
    root = tmp_path / "posts"
    p = write(root, "spc", "2026-11-16", "s", "b", "2026-11-23T15:02:11Z")
    p.rename(p.with_name("2026-11-09.md"))
    with pytest.raises(SystemExit, match="is not the file name"):
        B.load_posts([root])


def test_duplicate_week_across_folders(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    write(a, "pra", "2026-11-16", "s", "b", "2026-11-23T15:02:11Z")
    write(b, "pra", "2026-11-16", "s", "b", "2026-11-23T15:02:11Z")
    with pytest.raises(SystemExit, match="same topic and week"):
        B.load_posts([a, b])


def test_missing_posts_folder_is_a_note_not_an_error(tmp_path):
    posts, notes = B.load_posts([tmp_path / "nope"])
    assert posts == [] and "no posts folder yet" in notes[0]


def test_paths_lowercase_404_root_absolute_and_dist_guard(tmp_path):
    out = site(tmp_path)
    assert all(str(p.relative_to(out)) == str(p.relative_to(out)).lower() for p in out.rglob("*"))
    nf = (out / "404.html").read_text()
    assert 'href="/style.css"' in nf and 'href="/"' in nf
    assert not re.search(r'(?:href|src)="(?!/|https?:)', nf)
    with pytest.raises(SystemExit, match="must be named dist"):
        B.build([], tmp_path / "site")


def test_topic_page_has_how_section_and_missing_methods_stop_the_build(tmp_path):
    import pytest
    from data_stories import build as b
    m = tmp_path / "methods"
    m.mkdir()
    for slug in b.HOSTED:
        (m / f"{slug}.md").write_text(f"Method for {slug}, with a [link](https://example.org).")
    methods = b.load_methods([m])
    out = tmp_path / "dist"
    b.build([], out, methods)
    page = (out / "senior-tech" / "index.html").read_text()
    assert 'id="how"' in page and "Method for senior-tech" in page
    (m / "pra.md").unlink()
    with pytest.raises(SystemExit):
        b.load_methods([m])


def test_monthly_topic_week_is_the_first_of_the_month(tmp_path):
    """EHRI data releases is monthly: week is the first of the release month, not a Monday."""
    root = tmp_path / "posts"
    write(root, "opm", "2026-09-01", "OPM data for September 2026", "body", "2026-11-05T17:00:00Z")   # a Tuesday
    write(root, "opm", "2026-08-01", "OPM data for August 2026", "body", "2026-10-08T17:00:00Z")      # a Saturday
    out = site(tmp_path, root)
    assert [e.title for e in feed_ok(out / "opm/feed.xml").entries] == ["OPM data for September 2026",
                                                                       "OPM data for August 2026"]
    page = (out / "opm/index.html").read_text()
    assert 'href="https://huggingface.co/datasets/impactproject/opm-ehri-data"' in page
    assert check_site.check_internal(out) == []
    bad = tmp_path / "bad"
    write(bad, "opm", "2026-09-07", "s", "b", "2026-11-05T17:00:00Z")    # a Monday, but not the 1st
    with pytest.raises(SystemExit, match="not the first of a month"):
        B.load_posts([bad])
    weekly = tmp_path / "weekly"
    write(weekly, "spc", "2026-09-01", "s", "b", "2026-11-05T17:00:00Z")  # weekly topics still need a Monday
    with pytest.raises(SystemExit, match="is not a Monday"):
        B.load_posts([weekly])


def test_unsent_edition_shows_its_week_not_sent(tmp_path):
    posts = tmp_path / "posts"
    p = write(posts, "fr-ai", "2026-11-16", "AI news in the Federal Register: week of Nov 16",
              "Body.",
              "2026-11-28T15:00:00Z")
    p.write_text(p.read_text().replace("sent_at: 2026-11-28T15:00:00Z\n", "sent_at: 2026-11-28T15:00:00Z\nexample: true\n"))
    write(posts, "usajobs-oddities", "2026-11-16", "W 16", "b", "2026-11-23T15:00:00Z")
    out = site(tmp_path, posts)
    topic = (out / "fr-ai/index.html").read_text()
    edition = (out / "fr-ai/2026-11-16/index.html").read_text()
    assert '<span class="date">Week of Nov 16–22</span>' in topic
    assert "· Week of Nov 16–22</p>" in edition
    for page in (topic, edition):
        assert "Example edition" not in page and "Sent November 28" not in page
    assert "Sent November 23, 2026" in (out / "usajobs-oddities/index.html").read_text()   # other topics unchanged


def test_example_flag_must_be_true_or_false(tmp_path):
    posts = tmp_path / "posts"
    p = write(posts, "fr-ai", "2026-11-16", "S", "b", "2026-11-28T15:00:00Z")
    p.write_text(p.read_text().replace("---\nb", "---\nb").replace("sent_at: 2026-11-28T15:00:00Z\n", "sent_at: 2026-11-28T15:00:00Z\nexample: yes\n"))
    import pytest
    with pytest.raises(SystemExit):
        B.load_posts([posts])


def test_boards_example_period_comes_from_its_post():
    # 2026-11-30: boards' window ends on a Friday; "Week of Nov 23–29" on the page contradicted "week ending Nov 27".
    # 2026-12-01: subjects have no date, so the period is the post's front-matter `period`, not the subject
    import datetime as dt
    p = B.Post(HOSTED["boards"], dt.date(2026, 11, 23), "Board decisions: Seantoya Hinton v. Department of Agriculture",
               dt.datetime(2026, 11, 28, tzinfo=dt.timezone.utc), "x\n", "x.md", example=True,
               period="Week ending Nov 27")
    assert B.edition_label(p) == "Week ending Nov 27"
    no_period = B.Post(HOSTED["boards"], dt.date(2026, 11, 23), "Board decisions: X v. Y",
                       dt.datetime(2026, 11, 28, tzinfo=dt.timezone.utc), "x\n", "x.md", example=True)
    assert B.edition_label(no_period) == "Week of Nov 23–29"   # never the subject's text


def test_post_period_is_read_from_front_matter(tmp_path):
    p = write(tmp_path, "boards", "2026-11-23", "Board decisions: X v. Y", "b", "2026-11-28T15:00:00Z")
    p.write_text(p.read_text().replace("sent_at: 2026-11-28T15:00:00Z\n",
                                       'sent_at: 2026-11-28T15:00:00Z\nperiod: "Week ending Nov 27"\n'))
    assert B.read_post(p).period == "Week ending Nov 27"


def test_previews_are_noindex_and_unlinked(tmp_path):
    """previews/<name>.md -> preview/<name>/: a draft to share by link, kept out of search and off every other page."""
    folder = tmp_path / "previews"
    folder.mkdir()
    (folder / "draft-layout.md").write_text('---\ntitle: "Draft layout"\n---\nSome **draft** text.\n', encoding="utf-8")
    (folder / "README.md").write_text("not a preview\n", encoding="utf-8")
    out = tmp_path / "dist"
    files = B.build([], out, previews=B.load_previews(folder))
    assert "preview/draft-layout/index.html" in files and not any("readme" in f for f in files)
    page = (out / "preview/draft-layout/index.html").read_text()
    assert '<meta name="robots" content="noindex, nofollow">' in page and "<strong>draft</strong>" in page
    assert "/preview/*\n  X-Robots-Tag: noindex, nofollow" in (out / "_headers").read_text()
    for f in list(out.rglob("*.html")) + list(out.rglob("*.xml")):
        if "preview" not in f.parts:
            assert "preview/" not in f.read_text(), f   # no page or feed links to a preview
    other = (out / "index.html").read_text()
    assert 'name="robots"' not in other


def test_bad_preview_stops_the_build(tmp_path):
    folder = tmp_path / "previews"
    folder.mkdir()
    (folder / "Bad Name.md").write_text('---\ntitle: "x"\n---\nx\n', encoding="utf-8")
    (folder / "no-title.md").write_text("---\nother: x\n---\nx\n", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        B.load_previews(folder)
    assert "Bad Name.md" in str(exc.value) and "no-title.md" in str(exc.value)


def test_examples_stay_out_of_every_feed_but_on_the_site(tmp_path):
    root = tmp_path / "posts"
    write(root, "pra", "2026-11-16", "Real", "b", "2026-11-23T14:00:00Z")
    ex = write(root, "pra", "2026-11-23", "Example edition", "b", "2026-11-30T14:00:00Z")
    ex.write_text(ex.read_text().replace("sent_at: 2026-11-30T14:00:00Z", "sent_at: 2026-11-30T14:00:00Z\nexample: true"))
    out = site(tmp_path, root)
    assert [e.title for e in feed_ok(out / "pra/feed.xml").entries] == ["Real"]
    assert [e.title for e in feed_ok(out / "feed.xml").entries] == ["Real"]
    assert "Example edition" in (out / "pra/index.html").read_text() or (out / "pra/2026-11-23/index.html").exists()


def _every_source_has_a_post(tmp_path):
    posts = []
    for slug, src in HOSTED.items():
        if src.awaiting_first_send:
            continue
        root = tmp_path / src.repo.split("/")[-1] / "posts"
        write(root, slug, "2026-11-16" if src.cadence == "weekly" else "2026-11-01", "S", "b", "2026-11-23T14:00:00Z")
    folders = sorted({tmp_path / s.repo.split("/")[-1] / "posts" for s in HOSTED.values()})
    posts, _ = B.load_posts(folders)
    return folders, posts


def test_every_hosted_source_with_posts_passes(tmp_path):
    folders, posts = _every_source_has_a_post(tmp_path)
    assert B.source_problems(folders, posts) == []


def test_a_source_repo_without_posts_fails_the_build(tmp_path):
    folders, posts = _every_source_has_a_post(tmp_path)
    shutil.rmtree(tmp_path / "dod" / "posts")
    posts, notes = B.load_posts(folders)
    assert any("no posts folder yet" in n for n in notes)            # load_posts alone only notes it
    problems = B.source_problems(folders, posts)
    assert len(problems) == 1 and problems[0].startswith("dod: ") and "is missing" in problems[0]
    with pytest.raises(SystemExit, match="dod"):
        B.main([x for f in folders for x in ("--posts", str(f))] + ["--out", str(tmp_path / "dist")])


def test_a_source_with_an_empty_slug_folder_or_no_folder_given_fails(tmp_path):
    folders, posts = _every_source_has_a_post(tmp_path)
    without_boards = [p for p in posts if p.topic.slug != "boards"]
    others = [f for f in folders if f.parent.name != "boards-weekly"]
    assert "no --posts folder was given" in [m for m in B.source_problems(others, without_boards) if m.startswith("boards")][0]
    msg = [m for m in B.source_problems(folders, without_boards) if m.startswith("boards")]
    assert msg and "has no posts" in msg[0]


def test_awaiting_first_send_is_the_only_exemption_and_must_have_no_posts(tmp_path):
    assert [s for s, v in HOSTED.items() if v.awaiting_first_send] == ["cba"]
    folders, posts = _every_source_has_a_post(tmp_path)
    write(tmp_path / "opm-cba-archive" / "posts", "cba", "2026-11-16", "C", "b", "2026-11-23T14:00:00Z")
    posts, _ = B.load_posts(folders)
    assert any(m.startswith("cba: has 1 posts") for m in B.source_problems(folders, posts))
