
import json
import os
import re
import html
import time
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET

from datetime import datetime, timezone
from email.utils import format_datetime

API_URL = (
    "https://news.blizzard.com/en-us/api/news/blizzard"
    "?feedCxpProductIds%5B%5D=world-of-warcraft-forever"
)

CACHE_FILE = "translations.json"

IMPORTANT_KEYWORDS = (
    "hotfix",
    "patch",
    "class tuning",
    "class adjustment",
    "maintenance",
    "known issues",
    "server downtime",
    "release notes",
)

def clean_text(value):
    value = re.sub(r"<[^>]+>", " ", str(value or ""))
    return html.unescape(value).strip()

def load_cache():
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as file:
                return json.load(file)
        except (json.JSONDecodeError, OSError):
            pass
    return {}

def save_cache(cache):
    with open(CACHE_FILE, "w", encoding="utf-8") as file:
        json.dump(cache, file, ensure_ascii=False, indent=2)

def translate_chunk(text):
    params = urllib.parse.urlencode({
        "q": text,
        "langpair": "en|fr"
    })

    url = "https://api.mymemory.translated.net/get?" + params
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "LeCrieurDuBistrot/1.0"}
    )

    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))

        if result.get("responseStatus") == 200:
            translated = result.get("responseData", {}).get("translatedText")
            if translated:
                return html.unescape(translated)

    except Exception as error:
        print(f"Traduction indisponible : {error}")

    return text

def translate_text(text):
    if not text:
        return text

    # MyMemory accepte au maximum 500 octets par requête.
    words = text.split()
    chunks = []
    current = ""

    for word in words:
        candidate = (current + " " + word).strip()

        if len(candidate.encode("utf-8")) > 450:
            if current:
                chunks.append(current)
            current = word
        else:
            current = candidate

    if current:
        chunks.append(current)

    translated_chunks = []

    for chunk in chunks:
        translated_chunks.append(translate_chunk(chunk))
        time.sleep(0.3)

    return " ".join(translated_chunks)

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

def build_rss(items, cache):
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")

    ET.SubElement(channel, "title").text = (
        "Le Crieur du Bistrot - WoW Forever"
    )
    ET.SubElement(channel, "link").text = (
        "https://news.blizzard.com/en-us/"
    )
    ET.SubElement(channel, "description").text = (
        "Actualités officielles de WoW Forever en français"
    )
    ET.SubElement(channel, "language").text = "fr"

    count = 0

    for article in items:
        props = article.get("properties", article)

        original_title = clean_text(props.get("title"))
        link = props.get("newsUrl")
        original_summary = clean_text(props.get("summary"))
        article_id = props.get("newsId") or link

        if not original_title or not link or not article_id:
            continue

        if not any(
            keyword in original_title.lower()
            for keyword in IMPORTANT_KEYWORDS
        ):
            continue

        article_id = str(article_id)

        if article_id not in cache:
            print(f"Nouvel article à traduire : {original_title}")

            cache[article_id] = {
                "title": translate_text(original_title),
                "summary": translate_text(original_summary)
            }

        translated = cache[article_id]

        item = ET.SubElement(channel, "item")

        ET.SubElement(item, "title").text = (
            translated.get("title") or original_title
        )
        ET.SubElement(item, "link").text = link
        ET.SubElement(item, "guid", isPermaLink="false").text = article_id
        ET.SubElement(item, "description").text = (
            translated.get("summary") or original_summary
        )

        date = parse_date(props.get("lastUpdated"))
        ET.SubElement(item, "pubDate").text = format_datetime(date)

        ET.SubElement(item, "category").text = "Correctifs et mises à jour"

        count += 1

    return ET.ElementTree(rss), count

def main():
    cache = load_cache()
    items = get_news()

    os.makedirs("site", exist_ok=True)

    tree, count = build_rss(items, cache)

    tree.write(
        "site/feed.xml",
        encoding="utf-8",
        xml_declaration=True
    )

    save_cache(cache)

    print(f"Flux RSS généré : {count} publications.")
    print(f"Articles mémorisés : {len(cache)}")

if __name__ == "__main__":
    main()
