
import json
import os
import re
import html
import urllib.request
import xml.etree.ElementTree as ET

from datetime import datetime, timezone
from email.utils import format_datetime

API_URL = (
    "https://news.blizzard.com/en-us/api/news/blizzard"
    "?feedCxpProductIds%5B%5D=world-of-warcraft-forever"
)

def get_news():
    request = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "LeBistrot-WoWForever-RSS/1.0"}
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))

    feed = payload.get("feed")
    if not feed:
        feed = payload.get("data", {}).get("feed")

    if not feed:
        raise ValueError("Format de réponse Blizzard inattendu.")

    return feed.get("contentItems", [])

def clean_text(value):
    value = re.sub(r"<[^>]+>", " ", str(value or ""))
    return html.unescape(value).strip()

def parse_date(value):
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value / 1000, timezone.utc)

    if value:
        try:
            date = datetime.fromisoformat(
                str(value).replace("Z", "+00:00")
            )
            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)
            return date
        except ValueError:
            pass

    return datetime.now(timezone.utc)

def build_rss(items):
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")

    ET.SubElement(channel, "title").text = (
        "Le Crieur du Bistrot - WoW Forever"
    )
    ET.SubElement(channel, "link").text = (
        "https://news.blizzard.com/en-us/"
    )
    ET.SubElement(channel, "description").text = (
        "Actualités officielles de World of Warcraft: Forever"
    )
    ET.SubElement(channel, "language").text = "en-us"

    count = 0

    for article in items:
        props = article.get("properties", article)

        title = clean_text(props.get("title"))
        link = props.get("newsUrl")
        summary = clean_text(props.get("summary"))
        article_id = props.get("newsId") or link

        if not title or not link or not article_id:
            continue

        # Ne conserver que les actualités importantes
        important_keywords = (
            "hotfix",
            "patch",
            "class tuning",
            "class adjustment",
            "maintenance",
            "known issues",
            "server downtime",
            "release notes",
        )

        if not any(keyword in title.lower() for keyword in important_keywords):
            continue

        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = title
        ET.SubElement(item, "link").text = link
        ET.SubElement(item, "guid", isPermaLink="false").text = str(article_id)
        ET.SubElement(item, "description").text = summary

        date = parse_date(props.get("lastUpdated"))
        ET.SubElement(item, "pubDate").text = format_datetime(date)

        category = props.get("category")
        if category:
            ET.SubElement(item, "category").text = clean_text(category)

        count += 1

    return ET.ElementTree(rss), count

def main():
    items = get_news()

    os.makedirs("site", exist_ok=True)

    tree, count = build_rss(items)
    tree.write(
        "site/feed.xml",
        encoding="utf-8",
        xml_declaration=True
    )

    print(f"Flux RSS généré : {count} publications.")

if __name__ == "__main__":
    main()
