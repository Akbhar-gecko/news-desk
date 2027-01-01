import re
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
    # More tech and AI
    "Engadget": "https://www.engadget.com/rss.xml",
    "TechCrunch AI": "https://techcrunch.com/category/artificial-intelligence/feed/",
    "MIT Tech Review": "https://www.technologyreview.com/feed/",
    "OpenAI": "https://openai.com/news/rss.xml",
    "Google AI": "https://blog.google/technology/ai/rss/",
    # Hollywood and entertainment
    "Hollywood Reporter": "https://www.hollywoodreporter.com/feed/",
    "Rolling Stone": "https://www.rollingstone.com/feed/",
    "Billboard": "https://www.billboard.com/feed/",
    "IndieWire": "https://www.indiewire.com/feed/",
    "Variety": "https://variety.com/feed/",
    "Deadline": "https://deadline.com/feed/",
    "TMZ": "https://www.tmz.com/rss.xml",
    "Screen Rant Movies": "https://screenrant.com/feed/movies/",
    "Screen Rant TV": "https://screenrant.com/feed/tv-news/",
}

PER_FEED = 5
SUMMARIES = {}  # link -> the feed's own short description


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 NewsDesk/0.1"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read()


def clean(text):
    return " ".join(re.sub(r"<[^>]+>", " ", text or "").split())[:1000]


def parse(data):
    atom = "{http://www.w3.org/2005/Atom}"
    root = ET.fromstring(data.strip())
    stories = []
    for item in root.iter("item"):  # RSS feeds
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if title:
            stories.append((title, link))
            SUMMARIES[link] = clean(item.findtext("description"))
    for entry in root.iter(atom + "entry"):  # Atom feeds, such as The Verge
        title = (entry.findtext(atom + "title") or "").strip()
        link = ""
        for tag in entry.findall(atom + "link"):
            if tag.get("rel", "alternate") == "alternate":
                link = tag.get("href", "")
        if title:
            stories.append((title, link))
            SUMMARIES[link] = clean(entry.findtext(atom + "summary")
                                    or entry.findtext(atom + "content"))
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
