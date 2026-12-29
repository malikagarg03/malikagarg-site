#!/usr/bin/env python3
"""Fetch the latest Substack posts (and, once configured, Goodreads shelves) for the homepage.

Writes data/writing.json and data/reading.json. Run daily by .github/workflows/feeds.yml.
A feed that fails leaves its old file in place, so the homepage never goes blank.
"""
import html
import json
import os
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUBSTACK_FEED = "https://malikagarg03.substack.com/feed"
# Goodreads private feed link (with key=), kept OUT of the repository: it comes from the
# GOODREADS_RSS secret in GitHub Actions. Not set = the Reading section stays hidden.
GOODREADS_RSS = os.environ.get("GOODREADS_RSS", "").strip()
GOODREADS_SHELVES = [("currently-reading", "Reading now"), ("read", "Recently read")]
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36 (malikagarg.xyz feed updater)",
      "Accept": "application/rss+xml, application/xml, application/json, text/xml, */*"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read()


def clean(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def writing(limit=6):
    try:
        return writing_rss(limit)
    except Exception as e:
        print(f"Substack feed failed ({type(e).__name__} {getattr(e, 'code', '')}); trying the archive API")
        return writing_api(limit)


def writing_rss(limit):
    root = ET.fromstring(get(SUBSTACK_FEED))
    posts = []
    for item in root.iter("item"):
        when = parsedate_to_datetime(item.findtext("pubDate"))
        posts.append({"title": clean(item.findtext("title")), "url": item.findtext("link"),
                      "date": when.strftime("%d %b %Y").lstrip("0"), "summary": clean(item.findtext("description"))})
    return posts[:limit]


def writing_api(limit):
    from datetime import datetime
    data = json.loads(get(SUBSTACK_FEED.replace("/feed", f"/api/v1/archive?sort=new&limit={limit}")))
    return [{"title": clean(p.get("title")), "url": p.get("canonical_url"),
             "date": datetime.fromisoformat(p["post_date"].replace("Z", "+00:00")).strftime("%d %b %Y").lstrip("0"),
             "summary": clean(p.get("subtitle") or p.get("description"))} for p in (data.get("posts", []) if isinstance(data, dict) else data)][:limit]


def reading(per_shelf=6):
    books = []
    for shelf, label in GOODREADS_SHELVES:
        u = urllib.parse.urlsplit(GOODREADS_RSS)
        q = [(k, v) for k, v in urllib.parse.parse_qsl(u.query) if k != "shelf"] + [("shelf", shelf)]
        root = ET.fromstring(get(urllib.parse.urlunsplit(u._replace(query=urllib.parse.urlencode(q)))))
        for item in list(root.iter("item"))[:per_shelf]:
            books.append({"shelf": label, "title": clean(item.findtext("title")), "author": clean(item.findtext("author_name")),
                          "cover": item.findtext("book_large_image_url") or item.findtext("book_image_url"),
                          "url": item.findtext("link")})
    return books


def save(name, fn):
    try:
        data = fn()
    except Exception as e:  # keep the last good copy; print only the error type so no feed key reaches the logs
        print(f"{name}: kept old file ({type(e).__name__} {getattr(e, 'code', '')})")
        return
    (ROOT / "data" / name).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{name}: {len(data)} items")


if __name__ == "__main__":
    (ROOT / "data").mkdir(exist_ok=True)
    save("writing.json", writing)
    if GOODREADS_RSS:
        save("reading.json", reading)
