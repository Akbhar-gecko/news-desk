import json
import re
import time

STORY_FILE = "stories.json"
KEEP_HOURS = 24

# Headlines containing these are ignored. Edit to taste.
JUNK = r"\b(deals?|% off|best|review|how to|gift|cheap|newsletter|podcast|streaming live|screenplay)\b|% off"
# Headlines containing these are sent on the first report. Edit to taste.
HOT = (r"\b(breaking|dies|dead|death|killed|attacks?|strikes?|blast|explosion|war|ceasefire|"
       r"invades?|coup|resigns?|arrested|charged|guilty|indictment|lawsuit|sues|bans?|"
       r"launch(es)?|unveils?|announces?|acquires?|acquisition|layoffs|hack(ed|ers)?|breach|"
       r"openai|anthropic|google|apple|nvidia|cancel(s|led|ed)?|renews|trailer|split|divorce)\b")

# Outlets with the same owner count as one source
SAME_OWNER = {"Variety": "PMC", "Deadline": "PMC"}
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


def process(name, title, link, send):
    if re.search(JUNK, title, re.IGNORECASE):
        return
    stories = [s for s in load() if time.time() - s["time"] < KEEP_HOURS * 3600]
    new_words = words(title)
    owner = SAME_OWNER.get(name, name)
    story = next((s for s in stories if similar(new_words, set(s["words"]))), None)
    if story is None:
        story = {"time": time.time(), "words": list(new_words), "owners": [], "level": 0}
        stories.append(story)
    if owner not in story["owners"]:
        story["owners"].append(owner)

    text = name + ": " + title + "\n" + link
    if len(story["owners"]) >= 2 and story["level"] < 2:
        send("✅ 2+ OUTLETS\n" + text)
        story["level"] = 2
    elif story["level"] == 0 and re.search(HOT, title, re.IGNORECASE):
        send("⚠️ UNCONFIRMED (one outlet)\n" + text)
        story["level"] = 1

    with open(STORY_FILE, "w", encoding="utf-8") as file:
        json.dump(stories, file)
