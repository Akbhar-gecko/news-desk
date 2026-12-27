import json
import os
import sys
import threading
import time
import urllib.parse
import urllib.request

from collect import FEEDS, fetch, parse
from filter import process

CHECK_EVERY = 180  # seconds between checks
SEEN_FILE = "seen.json"
TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")


def telegram(method, **fields):
    url = "https://api.telegram.org/bot" + TOKEN + "/" + method
    data = urllib.parse.urlencode(fields).encode()
    with urllib.request.urlopen(url, data=data, timeout=20) as response:
        return json.load(response)


def send(text, topic=""):
    fields = {"chat_id": CHAT_ID, "text": text}
    if topic:
        fields["message_thread_id"] = topic
    telegram("sendMessage", **fields)
    print("Sent:", text.splitlines()[1])
    time.sleep(3)


def load_seen():
    try:
        with open(SEEN_FILE, encoding="utf-8") as file:
            return json.load(file)
    except (OSError, ValueError):
        return {}


def save_seen(seen):
    with open(SEEN_FILE, "w", encoding="utf-8") as file:
        json.dump(seen, file)


def download_all(wait=30):
    """Read all feeds at once and give up on any that take too long."""
    results = {}

    def work(name, url):
        try:
            results[name] = parse(fetch(url))
        except Exception as error:
            print(name, "failed:", error)

    threads = [threading.Thread(target=work, args=feed, daemon=True) for feed in FEEDS.items()]
    for thread in threads:
        thread.start()
    deadline = time.monotonic() + wait
    for thread in threads:
        thread.join(max(0, deadline - time.monotonic()))
    finished = dict(results)
    print("Read", len(finished), "of", len(FEEDS), "feeds. Missing:",
          [name for name in FEEDS if name not in finished])
    return finished


def check(seen):
    stop_at = time.monotonic() + 240  # leave the rest for the next run
    for name, stories in download_all().items():
        first_time = name not in seen  # don't send a feed's old stories
        known = seen.get(name, [])
        for title, link in reversed(stories):
            if link in known:
                continue
            if not first_time and time.monotonic() > stop_at:
                print("Out of time, continuing next run:", name)
                break
            if not first_time:
                try:
                    process(name, title, link, send)
                except Exception as error:
                    print("Could not send:", error)
                    continue  # try again on the next check
            known.append(link)
        seen[name] = known[-500:]
        save_seen(seen)


def main():
    if not TOKEN:
        sys.exit("Set TELEGRAM_TOKEN first.")
    if not CHAT_ID:
        for update in telegram("getUpdates")["result"]:
            if "message" in update:
                print("Your chat ID:", update["message"]["chat"]["id"])
        print("Set TELEGRAM_CHAT_ID. If no ID is shown, message your bot and run again.")
        return
    once = "--once" in sys.argv  # used by GitHub Actions
    seen = load_seen()
    if not once or not seen:
        telegram("sendMessage", chat_id=CHAT_ID, text="News desk is running.")
    while True:
        check(seen)
        print("Checked at", time.strftime("%H:%M:%S"))
        if once:
            return
        time.sleep(CHECK_EVERY)


if __name__ == "__main__":
    main()
