"""All public text lives in site.yaml: no topic description or site sentence is typed into the code too."""
import re
from pathlib import Path

from data_stories.topics import COPY, HOSTED, TOPICS

ROOT = Path(__file__).resolve().parents[1]
CODE = {p: p.read_text(encoding="utf-8") for p in [*(ROOT / "src").rglob("*.py"), *(ROOT / "scripts").rglob("*.py")]}


def test_tags_and_slugs_unique():
    assert len({t.tag for t in TOPICS}) == len(TOPICS)
    assert len(HOSTED) == sum(t.hosted for t in TOPICS)


def test_every_copy_key_is_used():
    build = (ROOT / "src/data_stories/build.py").read_text()
    for k in COPY:
        assert re.search(rf"""COPY\[["']{k}["']\]|copy\(["']{k}["']""", build), k


def test_no_text_typed_into_code():
    sentences = [t.description for t in TOPICS] + list(COPY.values())
    for s in sentences:
        head = s[:40]
        for p, text in CODE.items():
            assert head not in text, f"{p.name} repeats site.yaml text: {head!r}"
