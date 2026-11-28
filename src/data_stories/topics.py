"""The topics of the Federal Data Stories Buttondown list, loaded from site.yaml.

site.yaml holds every topic's tag, description and source, and the site's own sentences (COPY), so the text lives in
one place. scripts/sync_buttondown.py pushes the descriptions to Buttondown's public descriptions.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Topic:
    tag: str
    description: str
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
_DATA = yaml.safe_load(SITE_YAML.read_text(encoding="utf-8"))
COPY: dict[str, str] = _DATA["copy"]

TOPICS: tuple[Topic, ...] = tuple(
    Topic(d["tag"], d["description"], slug=d.get("slug"), repo=d.get("repo"), site=d.get("site"), feed=d.get("feed"),
          extra=tuple((x["text"], x["url"]) for x in d.get("links", ())), cadence=d.get("cadence", "weekly"))
    for d in _DATA["topics"])

HOSTED = {t.slug: t for t in TOPICS if t.hosted}
