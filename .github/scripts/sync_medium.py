#!/usr/bin/env python3
"""Add new Medium articles from the RSS feed to PROFILE.writing in index.html.

Run from the repository root. Exits 0 with no change when nothing is new.
Usage: python3 .github/scripts/sync_medium.py [feed.xml]
"""
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

FEED_URL = "https://medium.com/feed/@ravi.baskaran1987"
INDEX = "index.html"
CONTENT_NS = "{http://purl.org/rss/1.0/modules/content/}encoded"


def load_feed(path=None):
    if path:
        with open(path, "rb") as f:
            return f.read()
    req = urllib.request.Request(FEED_URL, headers={"User-Agent": "site-sync/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def clean_url(url):
    return url.split("?", 1)[0].rstrip("/")


def text_of(fragment):
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def summary_from(content):
    # Prefer the subtitle (first h4), else the first paragraph.
    for tag in ("h4", "p"):
        m = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", content, re.S)
        if m and text_of(m.group(1)):
            s = text_of(m.group(1))
            if len(s) > 180:
                s = s[:177].rsplit(" ", 1)[0] + "..."
            return s
    return ""


def main():
    feed = load_feed(sys.argv[1] if len(sys.argv) > 1 else None)
    items = ET.fromstring(feed).findall("./channel/item")

    with open(INDEX, encoding="utf-8") as f:
        page = f.read()

    known = {clean_url(u) for u in re.findall(r'url:\s*"([^"]+)"', page)}
    new = []
    for it in items:  # feed is newest first
        url = clean_url(it.findtext("link", ""))
        if not url or url in known:
            continue
        title = it.findtext("title", "").strip()
        date = parsedate_to_datetime(it.findtext("pubDate")).strftime("%b %Y")
        summary = summary_from(it.findtext(CONTENT_NS, "") or it.findtext("description", ""))
        new.append(
            "    { type: \"medium\", title: %s, date: %s,\n      summary: %s,\n      url: %s },\n"
            % tuple(json.dumps(v, ensure_ascii=False) for v in (title, date, summary, url))
        )

    if not new:
        print("No new Medium articles.")
        return

    # Insert after the featured entry (if it is first), so newest posts lead the list.
    start = page.index("writing: [")
    end = page.index("\n  ],", start)
    block = page[start:end]
    entries = list(re.finditer(r"\n    \{ type:", block))
    first = entries[0].start() + 1
    insert_at = first
    if "featured: true" in block[first:entries[1].start() if len(entries) > 1 else len(block)]:
        insert_at = entries[1].start() + 1 if len(entries) > 1 else len(block)
    block = block[:insert_at] + "".join(new) + block[insert_at:]
    page = page[:start] + block + page[end:]

    # Keep the "Articles, posts & papers" count in step with the list.
    count = len(re.findall(r"\n    \{ type:", block))
    page = re.sub(
        r'\{ value: "\d+",(\s*)label: "Articles, posts & papers" \}',
        lambda m: '{ value: "%d",%slabel: "Articles, posts & papers" }' % (count, m.group(1)),
        page,
    )

    with open(INDEX, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"Added {len(new)} article(s):")
    for n in new:
        print(" ", re.search(r'title: (".*?"),', n).group(1))


if __name__ == "__main__":
    main()
