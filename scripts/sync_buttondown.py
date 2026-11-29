"""Make each Buttondown tag's public description match site.yaml.

    BUTTONDOWN_API_KEY=... uv run python scripts/sync_buttondown.py           # report differences only
    BUTTONDOWN_API_KEY=... uv run python scripts/sync_buttondown.py --apply   # update Buttondown, then re-read

One description per tag: a topic with more than one email (AI news: one on Congress, one on the Federal Register)
is one tag in site.yaml, so it gets one description. Only public_description changes. Tags that aren't in site.yaml are listed and left alone, and a topic whose tag is
missing in Buttondown stops the run (create the tag by hand: subscriber-editable, same name).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request

from data_stories.topics import TOPICS

API = "https://api.buttondown.com/v1/tags"


def call(method: str, url: str, key: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": f"Token {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def tags(key: str) -> dict[str, dict]:
    out, url = {}, f"{API}?page_size=100"
    while url:
        page = call("GET", url, key)
        out.update({t["name"]: t for t in page["results"]})
        url = page.get("next")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--apply", action="store_true", help="update Buttondown (default: report only)")
    a = ap.parse_args(argv)
    key = os.environ.get("BUTTONDOWN_API_KEY") or sys.exit("set BUTTONDOWN_API_KEY")
    have = tags(key)
    missing = [t.tag for t in TOPICS if t.tag not in have]
    if missing:
        sys.exit("no Buttondown tag for: " + ", ".join(missing))
    stale = [t for t in TOPICS if have[t.tag].get("public_description") != t.description]
    for n in sorted(set(have) - {t.tag for t in TOPICS}):
        print(f"not in site.yaml, left alone: {n}")
    for t in stale:
        print(f"{'updating' if a.apply else 'differs'}: {t.tag}")
        if a.apply:
            call("PATCH", f"{API}/{have[t.tag]['id']}", key, {"public_description": t.description})
    if a.apply and stale:
        now = tags(key)
        still = [t.tag for t in TOPICS if now[t.tag].get("public_description") != t.description]
        if still:
            sys.exit("still different after update: " + ", ".join(still))
    print(f"{len(TOPICS) - len(stale)} of {len(TOPICS)} already matched" + ("; the rest updated" if a.apply and stale else ""))
    return 1 if stale and not a.apply else 0


if __name__ == "__main__":
    sys.exit(main())
