"""The topics of the Federal Data Stories Buttondown list, loaded from site.yaml.

site.yaml holds every topic's tag, group, description and sources, the group headings (GROUPS), and the site's own
sentences (COPY), so the text lives in one place. scripts/sync_buttondown.py pushes the descriptions to Buttondown's
public descriptions.

A topic is one Buttondown tag: one checkbox and one card. A hosted topic has one or more sources, each a separate
email with its own slug (pages at /<slug>/, posts/<slug>/ and methods/<slug>.md in its repo). Every source's posts
carry the topic's tag.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Group:
    id: str
    heading: str


@dataclass(frozen=True)
class Source:
    """One email of a hosted topic: its pages, feed and posts live under its slug."""
    tag: str                         # the topic's Buttondown tag (shared by every source of the topic)
    description: str                 # the topic's description
    slug: str
    repo: str                        # GitHub repo whose posts/<slug>/ holds the editions
    label: str = ""                  # a COPY key naming the source; set only when the topic has more than one source
    extra: tuple[tuple[str, str], ...] = ()   # other links: (text, url)
    cadence: str = "weekly"          # "weekly": week is a Monday; "monthly": week is the 1st of the month
    awaiting_first_send: bool = False  # site.yaml `awaiting_first_send: true`: no edition has been sent yet, so its
                                     # repo may have no posts/<slug>/. Without it, a source with no posts fails the build.
    period_from_post: bool = False   # an example's period label is the post's front-matter `period` (boards: its
                                     # window ends on a Friday, so "Week of <Mon>–<Sun>" would be wrong)

    hosted = True


@dataclass(frozen=True)
class Topic:
    tag: str
    description: str
    group: str = ""                  # a Group id
    sources: tuple[Source, ...] = ()  # hosted here
    site: str | None = None          # or its own site
    feed: str | None = None          # its own site's RSS feed
    extra: tuple[tuple[str, str], ...] = ()   # other links (own-site topics): (text, url)

    @property
    def hosted(self) -> bool:
        return bool(self.sources)


SITE_YAML = Path(__file__).with_name("site.yaml")


def _links(d: dict) -> tuple[tuple[str, str], ...]:
    return tuple((x["text"], x["url"]) for x in d.get("links", ()))


def _topic(d: dict) -> Topic:
    tag, desc = d["tag"], d["description"]
    if "sources" in d:
        srcs = tuple(Source(tag, desc, s["slug"], s["repo"], label=s.get("label") or "", extra=_links(s),
                            cadence=s.get("cadence", "weekly"),
                            awaiting_first_send=bool(s.get("awaiting_first_send"))) for s in d["sources"])
        return Topic(tag, desc, group=d.get("group") or "", sources=srcs)
    if d.get("slug"):
        src = Source(tag, desc, d["slug"], d["repo"], extra=_links(d), cadence=d.get("cadence", "weekly"),
                     period_from_post=bool(d.get("period_from_post")),
                     awaiting_first_send=bool(d.get("awaiting_first_send")))
        return Topic(tag, desc, group=d.get("group") or "", sources=(src,))
    return Topic(tag, desc, group=d.get("group") or "", site=d.get("site"), feed=d.get("feed"), extra=_links(d))


def load(data: dict) -> tuple[tuple[Group, ...], tuple[Topic, ...]]:
    """Groups and topics from site.yaml's data. Raises ValueError, listing every problem, if a topic has no group,
    names a group that isn't listed, or is out of group order; if a group has no topics; if a tag or slug appears
    twice; or if a topic with more than one source has a source without a label from copy."""
    groups = tuple(Group(g["id"], g["heading"]) for g in data["groups"])
    topics = tuple(_topic(d) for d in data["topics"])
    order = {g.id: i for i, g in enumerate(groups)}
    problems = []
    if len(order) != len(groups):
        problems.append("group ids repeat")
    last = 0
    for t in topics:
        if not t.group:
            problems.append(f"{t.tag!r} has no group")
        elif t.group not in order:
            problems.append(f"{t.tag!r} names group {t.group!r}, which is not in groups ({', '.join(order)})")
        elif order[t.group] < last:
            problems.append(f"{t.tag!r} (group {t.group!r}) comes after a topic in a later group")
        else:
            last = order[t.group]
        if len(t.sources) > 1:
            for s in t.sources:
                if s.label not in data["copy"]:
                    problems.append(f"{t.tag!r} source {s.slug!r} needs a label that is a copy key, not {s.label!r}")
        if not t.sources and not t.site:
            problems.append(f"{t.tag!r} has neither sources nor a site")
    for g in groups:
        if not any(t.group == g.id for t in topics):
            problems.append(f"group {g.id!r} has no topics")
    tags = [t.tag for t in topics]
    slugs = [s.slug for t in topics for s in t.sources]
    for kind, xs in (("tag", tags), ("slug", slugs)):
        for v in sorted({v for v in xs if xs.count(v) > 1}):
            problems.append(f"{kind} {v!r} appears more than once")
    if problems:
        raise ValueError(f"{SITE_YAML.name}: " + "; ".join(problems))
    return groups, topics


_DATA = yaml.safe_load(SITE_YAML.read_text(encoding="utf-8"))
COPY: dict[str, str] = _DATA["copy"]
GROUPS, TOPICS = load(_DATA)

HOSTED: dict[str, Source] = {s.slug: s for t in TOPICS for s in t.sources}
TOPIC_OF: dict[str, Topic] = {s.slug: t for t in TOPICS for s in t.sources}
SOURCE_LABELS = sorted({s.label for t in TOPICS for s in t.sources if s.label})   # copy keys used as labels
