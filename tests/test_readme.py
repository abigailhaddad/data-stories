"""The README links the site and site.yaml and holds nothing that goes stale (topic counts, times, dates)."""
import re
from pathlib import Path

TEXT = (Path(__file__).resolve().parents[1] / "README.md").read_text()
PROSE = re.sub(r"```.*?```", "", TEXT, flags=re.S)
PROSE = re.sub(r"\]\([^)]*\)", "]", PROSE)
PROSE = re.sub(r"`[^`]*`", "", PROSE)
PROSE = re.sub(r"https?://\S+", "", PROSE)
PROSE = re.sub(r"^\d+\. ", "", PROSE, flags=re.M)   # numbered steps


def test_no_model_ids_money_or_numbers():
    assert "claude-" not in TEXT
    assert not re.search(r"\$\s*\d", TEXT)
    assert not re.search(r"\d", PROSE), re.findall(r".{20}\d.{20}", PROSE)


def test_links_site_and_topics():
    assert "https://data-stories.abigailhaddad.com/" in TEXT
    assert "(src/data_stories/site.yaml)" in TEXT
