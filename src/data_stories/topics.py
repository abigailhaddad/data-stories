"""The topics of the Federal Data Stories Buttondown list, loaded from site.yaml.

site.yaml holds every topic's tag, group, description and source, the group headings (GROUPS), and the site's own
sentences (COPY), so the text lives in one place. scripts/sync_buttondown.py pushes the descriptions to Buttondown's public descriptions.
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
class Topic:
    tag: str
    description: str
    group: str = ""                  # a Group id
    slug: str | None = None          # hosted here
    repo: str | None = None          # GitHub repo whose posts/<slug>/ holds the editions
    site: str | None = None          # its own site
    feed: str | None = None          # its own site's RSS feed
    extra: tuple[tuple[str, str], ...] = ()   # other links: (text, url)
    cadence: str = "weekly"          # "weekly": week is a Monday; "monthly": week is the 1st of the month

    @property
    def hosted(self) -> bool:
        return self.slug is not None


SITE_YAML = Path(__file__).with_name("site.yaml")


def load(data: dict) -> tuple[tuple[Group, ...], tuple[Topic, ...]]:
    """Groups and topics from site.yaml's data. Raises ValueError, listing every problem, if a topic has no group,
    names a group that isn't listed, or is out of group order, or if a group has no topics."""
    groups = tuple(Group(g["id"], g["heading"]) for g in data["groups"])
    topics = tuple(
        Topic(d["tag"], d["description"], group=d.get("group") or "", slug=d.get("slug"), repo=d.get("repo"),
              site=d.get("site"), feed=d.get("feed"),
              extra=tuple((x["text"], x["url"]) for x in d.get("links", ())), cadence=d.get("cadence", "weekly"))
        for d in data["topics"])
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
    for g in groups:
        if not any(t.group == g.id for t in topics):
            problems.append(f"group {g.id!r} has no topics")
    if problems:
        raise ValueError(f"{SITE_YAML.name}: " + "; ".join(problems))
    return groups, topics


_DATA = yaml.safe_load(SITE_YAML.read_text(encoding="utf-8"))
COPY: dict[str, str] = _DATA["copy"]
GROUPS, TOPICS = load(_DATA)

HOSTED = {t.slug: t for t in TOPICS if t.hosted}
