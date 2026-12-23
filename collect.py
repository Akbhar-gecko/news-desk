import urllib.request
import xml.etree.ElementTree as ET

# Add or remove feeds here
FEEDS = {
    # Geopolitics
    "BBC World": "https://feeds.bbci.co.uk/news/world/rss.xml",
    "Al Jazeera": "https://www.aljazeera.com/xml/rss/all.xml",
    "The Guardian World": "https://www.theguardian.com/world/rss",
    # Tech and AI
    "The Verge": "https://www.theverge.com/rss/index.xml",
    "Ars Technica": "https://feeds.arstechnica.com/arstechnica/index",
    "TechCrunch": "https://techcrunch.com/feed/",
    "Wired AI": "https://www.wired.com/feed/tag/ai/latest/rss",
    # Hollywood and entertainment
    "Variety": "https://variety.com/feed/",
    "Deadline": "https://deadline.com/feed/",
    "TMZ": "https://www.tmz.com/rss.xml",
}

PER_FEED = 5


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 NewsDesk/0.1"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read()


def parse(data):
    atom = "{http://www.w3.org/2005/Atom}"
    root = ET.fromstring(data.strip())
    stories = []
    for item in root.iter("item"):  # RSS feeds
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if title:
            stories.append((title, link))
    for entry in root.iter(atom + "entry"):  # Atom feeds, such as The Verge
        title = (entry.findtext(atom + "title") or "").strip()
        link = ""
        for tag in entry.findall(atom + "link"):
            if tag.get("rel", "alternate") == "alternate":
                link = tag.get("href", "")
        if title:
            stories.append((title, link))
    return stories


def main():
    for name, url in FEEDS.items():
        print("\n=== " + name + " ===")
        try:
            stories = parse(fetch(url))
        except Exception as error:
            print("Could not read this feed:", error)
            continue
        if not stories:
            print("No stories found")
        for title, link in stories[:PER_FEED]:
            print("-", title)
            print(" ", link)


if __name__ == "__main__":
    main()
