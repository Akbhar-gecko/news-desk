import json
import os
import re
import time

import publish
import rewrite

STORY_FILE = "stories.json"

# Most X posts per 24 hours for each niche (Buffer's free plan allows about 33 a day)
LIMITS = {"entertainment": 18, "tech": 10, "world": 3}
# Shortest wait in minutes between two posts in the same niche
GAPS = {"entertainment": 20, "tech": 60, "world": 180}

# Telegram topic for each niche (empty means the main chat)
TOPICS = {niche: os.environ.get("TOPIC_" + niche.upper(), "").strip() for niche in LIMITS}

WORLD = {"BBC World", "Al Jazeera", "The Guardian World"}
ENTERTAINMENT = {"Variety", "Deadline", "TMZ", "Hollywood Reporter",
                 "Rolling Stone", "Billboard", "IndieWire"}

# Never alert on these
JUNK = (r"\b(deals?|best|review|how to|gift|cheap|newsletter|podcast|streaming live|screenplay|"
        r"recap|ranked|photos|gallery|interview|opinion)\b|% off")
# World news must contain one of these
HOT = (r"\b(breaking|war|ceasefire|attacks?|strikes?|invades?|coup|resigns?|election|sanctions|"
       r"summit|missiles?|nuclear|explosion|blast)\b")
# These go to Telegram only, for you to check and post yourself
SENSITIVE = (r"\b(dies|died|dead|death|killed|suicide|overdose|arrested|charged|accus\w+|alleg\w+|"
             r"rumou?rs?|rape|assault|abuse|shooting|murder)\b")
HOLD_SOURCES = {"TMZ"}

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


def process(name, title, link, send):
    now = time.time()
    stories = [s for s in load() if now - s["time"] < 86400]
    new_words = words(title)
    niche = "world" if name in WORLD else "entertainment" if name in ENTERTAINMENT else "tech"

    if re.search(JUNK, title, re.IGNORECASE):
        return
    if niche == "world" and not re.search(HOT + "|" + SENSITIVE, title, re.IGNORECASE):
        return
    if any(similar(new_words, set(s["words"])) for s in stories):
        return  # already covered

    story = {"time": now, "words": list(new_words), "niche": niche, "posted": 0}
    posted = [s["posted"] for s in stories if s.get("niche") == niche and s.get("posted")]

    if name in HOLD_SOURCES or re.search(SENSITIVE, title, re.IGNORECASE):
        status = "✋ HELD: check and post yourself"
    elif not (publish.KEY and publish.CHANNEL):
        status = "Not posted: Buffer is not set up"
    elif len(posted) >= LIMITS[niche] or now - max(posted, default=0) < GAPS[niche] * 60:
        status = "Not posted: limit for now"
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
