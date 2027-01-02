import json
import os
import re
import time

import publish
import rewrite

STORY_FILE = "stories.json"

# Most X posts per 24 hours for each niche (Buffer's free plan allows about 33 a day)
LIMITS = {"entertainment": 19, "world": 12}
# Shortest wait in minutes between two posts in the same niche
GAPS = {"entertainment": 20, "world": 45}

# Telegram topic for each niche (empty means the main chat)
TOPICS = {niche: os.environ.get("TOPIC_" + niche.upper(), "").strip() for niche in LIMITS}

# Any source not listed here counts as entertainment
WORLD = {"BBC World", "Al Jazeera", "The Guardian World",
         "France 24", "NPR World", "Foreign Policy"}

# Never alert on these
JUNK = (r"\b(deals?|best|review|how to|gift|cheap|newsletter|podcast|streaming live|screenplay|"
        r"recap|ranked|photos|gallery|interview|opinion)\b|% off")
# World news must contain one of these
HOT = (r"\b(breaking|war|ceasefire|attacks?|strikes?|invades?|coup|resigns?|election|sanctions|"
       r"summit|missiles?|nuclear|explosion|blast)\b")
# These go to Telegram only, for you to check and post yourself
SENSITIVE = (r"\b(dies|died|dead|death|killed|suicide|overdose|arrested|charged|accus\w+|alleg\w+|"
             r"rumou?rs?|rape|assault|abuse|shooting|murder)\b")
HOLD_SOURCES = {"TMZ", "Page Six"}

# Entertainment headlines that are lists or features, not events
ARTICLE = (r"^(the\s+)?\d+\s+(\S+\s+){0,3}(movies|films|shows|series|things|reasons|times|"
           r"characters|moments|performances|songs|albums|episodes)\b|"
           r"\b(ranked|rankings?|explained|of all time|things you|you need to|you should|"
           r"what to watch|where to (watch|stream)|how to)\b")

STOP = set("a an the of to in on for and or with at by from is are as it its new after over "
           "how why what says said will be has have his her their this that more".split())


def words(title):
    found = re.findall(r"[a-z0-9]+", title.lower().replace("’s", "").replace("'s", ""))
    return {word for word in found if word not in STOP and len(word) > 1}


def similar(a, b):
    shared = len(a & b)
    return shared >= 3 and shared / min(len(a), len(b)) >= 0.5


def load():
    try:
        with open(STORY_FILE, encoding="utf-8") as file:
            return json.load(file)
    except (OSError, ValueError):
        return []


def save(stories):
    with open(STORY_FILE, "w", encoding="utf-8") as file:
        json.dump(stories, file)


def read_topics():
    mode, lists, current = "prefer", {"[follow]": [], "[block]": []}, None
    try:
        with open("topics.txt", encoding="utf-8-sig") as file:
            for line in file:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if line.lower().startswith("mode"):
                    mode = line.split("=")[-1].strip().lower()
                elif line.lower() in lists:
                    current = line.lower()
                elif current:
                    lists[current].append(line)
    except OSError:
        pass
    return mode, lists["[follow]"], lists["[block]"]


def matches(title, topics):
    """Whole words or phrases, ignoring capitals."""
    return any(re.search(r"(?<!\w)" + r"\s*".join(map(re.escape, topic.split())) + r"(?!\w)",
                         title, re.IGNORECASE) for topic in topics)


def process(name, title, link, send):
    now = time.time()
    stories = [s for s in load() if now - s["time"] < 86400]
    new_words = words(title)
    niche = "world" if name in WORLD else "entertainment"

    mode, follow, block = read_topics()
    followed = matches(title, follow)
    checked = title
    if name.startswith("Screen Rant"):  # let its reviews through
        checked = re.sub(r"\breview\b", "", title, flags=re.IGNORECASE)
    box_office = "box office" in title.lower()  # always wanted, even with "best"
    if matches(title, block) or (not box_office and re.search(JUNK, checked, re.IGNORECASE)):
        return
    if niche == "entertainment" and not box_office and re.search(ARTICLE, title, re.IGNORECASE):
        return
    if mode == "only" and not followed:
        return
    if niche == "world" and not followed and not re.search(HOT + "|" + SENSITIVE, title, re.IGNORECASE):
        return
    if any(similar(new_words, set(s["words"])) for s in stories):
        return  # already covered

    story = {"time": now, "words": list(new_words), "niche": niche, "posted": 0}
    posted = [s["posted"] for s in stories if s.get("niche") == niche and s.get("posted")]

    if name in HOLD_SOURCES or re.search(SENSITIVE, title, re.IGNORECASE):
        status = "✋ HELD: check and post yourself"
    elif not (publish.KEY and publish.CHANNEL):
        status = "Not posted: Buffer is not set up"
    elif (len(posted) >= (LIMITS[niche] if followed or not follow or mode == "only"
                          else LIMITS[niche] * 2 // 3)  # keep slots for followed topics
          or now - max(posted, default=0) < (5 if followed else GAPS[niche]) * 60):
        status = "Not posted: limit for now"
    elif (niche == "entertainment" and not box_office and checked == title
          and not rewrite.is_news(title)):
        status = "Skipped: looks like an article"
    else:
        text = rewrite.tweet(title, link)
        try:
            publish.post(text + "\n" + link)
            story["posted"] = now
            status = "✅ Posted to X"
        except Exception as error:
            status = "❌ Buffer failed: " + str(error)[:200]

    if not story["posted"]:
        send(status + "\n" + name + ": " + title + "\n" + link, TOPICS[niche])
        save(stories + [story])
        return
    save(stories + [story])  # saved first, so a Telegram error can't cause a double post
    try:
        send(status + "\n" + text + "\n" + link, TOPICS[niche])
    except Exception as error:
        print("Could not send:", error)
