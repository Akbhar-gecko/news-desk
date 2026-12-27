import json
import os
import urllib.request

KEY = os.environ.get("BUFFER_API_KEY", "").strip()
CHANNEL = os.environ.get("BUFFER_CHANNEL_ID", "").strip()


def ask(query, variables=None):
    request = urllib.request.Request(
        "https://api.buffer.com",
        data=json.dumps({"query": query, "variables": variables or {}}).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY,
                 "User-Agent": "NewsDesk/0.2"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("errors"):
        raise RuntimeError(result["errors"][0]["message"])
    return result["data"]


def post(text):
    data = ask("""mutation Post($input: CreatePostInput!) {
      createPost(input: $input) {
        ... on PostActionSuccess { post { id } }
        ... on MutationError { message }
      }
    }""", {"input": {"text": text, "channelId": CHANNEL,
                     "schedulingType": "automatic", "mode": "shareNow"}})
    if "post" not in data["createPost"]:
        raise RuntimeError(data["createPost"].get("message", "Buffer refused the post"))


def show_channels():
    """Run this file on its own to find your channel ID."""
    for org in ask("query { account { organizations { id } } }")["account"]["organizations"]:
        channels = ask("""query Channels($input: ChannelsInput!) {
          channels(input: $input) { id name service }
        }""", {"input": {"organizationId": org["id"]}})["channels"]
        for channel in channels:
            print(channel["service"], channel["name"], "->", channel["id"])


if __name__ == "__main__":
    show_channels()
