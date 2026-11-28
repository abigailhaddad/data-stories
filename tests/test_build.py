import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import feedparser
import pytest

from data_stories import build as B
from data_stories.topics import HOSTED, TOPICS

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_site  # noqa: E402

TAGS = [
    "J&A digest", "RFP Watch", "OPM data releases", "Regulations.gov weekly", "OTA Watch", "Senior tech jobs",
    "Schedule Policy/Career jobs", "Weird jobs", "Blink-and-you-missed-it jobs", "Still Not Plain Language Job Titles", "Worst-edited job postings",
    "Jones Act", "Paperwork Reduction Act", "EEOC decisions", "Federal union contracts",
    "OIRA meetings", "USAspending awards", "DoD contract announcements", "Board decisions this week", "Federal budget execution (SF-133)",
    "AI safety in the Federal Register", "AI safety in Congress", "Federal hiring in Congress",
]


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
    assert sorted(HOSTED) == sorted(["senior-tech", "spc", "weird", "short", "titles", "edits", "jones-act", "pra", "opm", "eeoc", "cba", "oira", "usaspending", "dod", "boards", "sf133", "fr-ai", "congress-ai", "congress-hiring"])
    assert {s: t.cadence for s, t in HOSTED.items() if t.cadence != "weekly"} == {"opm": "monthly", "usaspending": "monthly", "sf133": "monthly"}
    for t in TOPICS:
        assert t.hosted != bool(t.site), t.tag
        assert t.description


def test_empty_site(tmp_path):
    out = site(tmp_path)
    for slug in HOSTED:
        page = (out / slug / "index.html").read_text()
        assert "First edition coming." in page
        d = feed_ok(out / slug / "feed.xml")
        assert d.entries == [] and d.feed.title == f"Federal Data Stories: {HOSTED[slug].tag}"
        assert d.feed.link == f"https://data-stories.abigailhaddad.com/{slug}/"
    assert feed_ok(out / "feed.xml").entries == []
    home = (out / "index.html").read_text()
    assert home.count("First edition coming.") == len(HOSTED)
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
    write(a, "weird", "2026-11-09", "W 9", "b", "2026-11-16T15:00:00Z")
    write(a, "weird", "2026-11-23", "W 23", "b", "2026-11-30T15:00:00Z")
    write(a, "weird", "2026-11-16", "W 16", "b", "2026-11-23T15:00:00Z")
    write(b, "pra", "2026-11-16", "P 16", "b", "2026-11-23T16:00:00Z")
    out = site(tmp_path, a, b)
    page = (out / "weird/index.html").read_text()
    assert page.index("W 23") < page.index("W 16") < page.index("W 9")
    assert [e.title for e in feed_ok(out / "weird/feed.xml").entries] == ["W 23", "W 16", "W 9"]
    assert [e.title for e in feed_ok(out / "feed.xml").entries] == ["W 23", "P 16", "W 16", "W 9"]
    # prev/next on an edition page
    mid = (out / "weird/2026-11-16/index.html").read_text()
    assert 'href="../2026-11-09/">← Previous' in mid and 'href="../2026-11-23/">Next' in mid
    assert "First edition coming." in (out / "spc/index.html").read_text()
    assert check_site.check_internal(out) == []


def test_escaping_and_absolute_links(tmp_path):
    posts = tmp_path / "posts"
    body = ("Hi <script>alert(1)</script> & <b>bold</b> <img src=x onerror=alert(2)>\n\n"
            "[bad](javascript:alert(3)) [rel](../other) [root](/x) [ok](https://www.usajobs.gov/job/1)\n\n"
            "![pic](img.png)\n")
    write(posts, "edits", "2026-11-16", 'Subj <i>&"x"', body, "2026-11-23T15:02:11Z")
    out = site(tmp_path, posts)
    page = (out / "edits/2026-11-16/index.html").read_text()
    assert "<script>alert" not in page and "&lt;script&gt;alert(1)&lt;/script&gt;" in page
    assert "<b>bold" not in page and "<img src=x" not in page
    assert "javascript:" not in page.split("<article")[1].split("</article>")[0].replace("[bad](javascript:", "")
    assert 'href="javascript:' not in page
    assert "<h1>Subj &lt;i&gt;&amp;&quot;x&quot;</h1>" in page
    assert 'href="https://data-stories.abigailhaddad.com/edits/other"' in page
    assert 'href="https://data-stories.abigailhaddad.com/x"' in page
    assert 'src="https://data-stories.abigailhaddad.com/edits/2026-11-16/img.png"' in page
    d = feed_ok(out / "edits/feed.xml")
    assert d.entries[0].title == 'Subj <i>&"x"'
    assert d.entries[0].link == "https://data-stories.abigailhaddad.com/edits/2026-11-16/"
    desc = ET.parse(out / "edits/feed.xml").getroot().find("channel/item/description").text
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
    """OPM data releases is monthly: week is the first of the release month, not a Monday."""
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


def test_example_edition_is_labelled_not_sent(tmp_path):
    posts = tmp_path / "posts"
    p = write(posts, "fr-ai", "2026-11-16", "AI safety in the Federal Register: week of Nov 16",
              "*Example edition: built from the week of Nov 16–22 before the first email went out.*\n\nBody.",
              "2026-11-28T15:00:00Z")
    p.write_text(p.read_text().replace("sent_at: 2026-11-28T15:00:00Z\n", "sent_at: 2026-11-28T15:00:00Z\nexample: true\n"))
    write(posts, "weird", "2026-11-16", "W 16", "b", "2026-11-23T15:00:00Z")
    out = site(tmp_path, posts)
    topic = (out / "fr-ai/index.html").read_text()
    edition = (out / "fr-ai/2026-11-16/index.html").read_text()
    assert '<span class="date">Example edition</span>' in topic and "Sent November 28" not in topic
    assert "· Example edition</p>" in edition and "Sent November 28" not in edition
    assert "Sent November 23, 2026" in (out / "weird/index.html").read_text()   # other topics unchanged


def test_example_flag_must_be_true_or_false(tmp_path):
    posts = tmp_path / "posts"
    p = write(posts, "fr-ai", "2026-11-16", "S", "b", "2026-11-28T15:00:00Z")
    p.write_text(p.read_text().replace("---\nb", "---\nb").replace("sent_at: 2026-11-28T15:00:00Z\n", "sent_at: 2026-11-28T15:00:00Z\nexample: yes\n"))
    import pytest
    with pytest.raises(SystemExit):
        B.load_posts([posts])
