#!/usr/bin/env python3
"""
bluesky_scout.py — Read-only scout bot.

Logs into a Bluesky account (app password), reads its home timeline,
converts new posts into JSON entries, and appends them to its own
output file in the repo (default: bluesky-posts.json). Set the
SCOUT_OUTPUT env var to use a different filename.

The scout account follows the accounts you want to aggregate.
Everything is read-only on Bluesky: it never posts, likes, or follows.

Run locally:  BLUESKY_HANDLE=... BLUESKY_APP_PASSWORD=... python bluesky_scout.py
In CI:        same env vars come from GitHub Actions secrets.

Categories: edit categories.json next to this script
({"handle.bsky.social": "IT", ...}). Unmapped handles get DEFAULT_CATEGORY.
"""

import json
import os
import sys
from pathlib import Path

try:
    import requests
except ImportError:
    sys.exit("Missing dependency. Run:  pip install requests")

BSKY_API = "https://bsky.social/xrpc"
POSTS_FILE = Path(os.environ.get("SCOUT_OUTPUT", "bluesky-posts.json"))
CATEGORIES_FILE = Path(__file__).resolve().parent / "categories.json"
DEFAULT_CATEGORY = "Misc"
PAGES = 3  # timeline pages per run (30 posts each)


def load_categories() -> dict:
    if CATEGORIES_FILE.exists():
        return json.loads(CATEGORIES_FILE.read_text(encoding="utf-8"))
    return {}


def get_session(handle: str, app_password: str) -> str:
    resp = requests.post(
        f"{BSKY_API}/com.atproto.server.createSession",
        json={"identifier": handle, "password": app_password},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["accessJwt"]


def get_timeline(token: str, cursor: str | None = None) -> dict:
    params = {"limit": 30}
    if cursor:
        params["cursor"] = cursor
    resp = requests.get(
        f"{BSKY_API}/app.bsky.feed.getTimeline",
        params=params,
        headers={"Authorization": f"Bearer {token}"},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def post_url(post: dict) -> str:
    """at://did:.../app.bsky.feed.post/<rkey> -> https://bsky.app/profile/<handle>/post/<rkey>"""
    uri = post["uri"]
    rkey = uri.rsplit("/", 1)[-1]
    handle = post["author"].get("handle", uri.split("/")[2])
    return f"https://bsky.app/profile/{handle}/post/{rkey}"


def detect_content(item: dict) -> list[str]:
    """Map embed types to the Content labels used by aggregate.mk."""
    post = item["post"]
    record = post.get("record", {})
    content = []
    embed = record.get("embed") or {}
    etype = embed.get("$type", "")

    if etype == "app.bsky.embed.images":
        content.append("Image")
    elif etype == "app.bsky.embed.video":
        content.append("Video")
    elif etype == "app.bsky.embed.external":
        content.append("Link")
    elif etype == "app.bsky.embed.recordWithMedia":
        content.append("Link")
        media = embed.get("media", {}).get("$type", "")
        if media == "app.bsky.embed.images":
            content.append("Image")
        elif media == "app.bsky.embed.video":
            content.append("Video")
    elif etype == "app.bsky.embed.record":
        content.append("Link")

    if not content:
        content = ["Text"]
    return content


def convert(item: dict, categories: dict) -> dict | None:
    """Turn a timeline item into a posts.json entry, or None to skip."""
    post = item["post"]
    record = post.get("record", {})
    if record.get("$type") != "app.bsky.feed.post":
        return None  # skip non-posts
    handle = post["author"].get("handle", "")
    return {
        "SN": "Bluesky",
        "postURL": post_url(post),
        "category": categories.get(handle, DEFAULT_CATEGORY),
        "Date": record.get("createdAt", ""),
        "Content": detect_content(item),
    }


def main() -> None:
    handle = os.environ.get("BLUESKY_HANDLE")
    app_password = os.environ.get("BLUESKY_APP_PASSWORD")
    if not handle or not app_password:
        sys.exit("Set BLUESKY_HANDLE and BLUESKY_APP_PASSWORD.")

    token = get_session(handle, app_password)
    categories = load_categories()

    # Collect timeline entries
    new_entries = []
    cursor = None
    for _ in range(PAGES):
        data = get_timeline(token, cursor)
        for item in data.get("feed", []):
            entry = convert(item, categories)
            if entry:
                new_entries.append(entry)
        cursor = data.get("cursor")
        if not cursor:
            break

    # Load the output file if it exists, dedupe, merge
    posts_doc = json.loads(POSTS_FILE.read_text(encoding="utf-8")) if POSTS_FILE.exists() else {"posts": []}
    known = {p["postURL"] for p in posts_doc["posts"]}
    fresh = [e for e in new_entries if e["postURL"] not in known]

    if fresh:
        posts_doc["posts"] = sorted(
            posts_doc["posts"] + fresh,
            key=lambda p: p["Date"],
            reverse=True,
        )
        POSTS_FILE.write_text(json.dumps(posts_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Scout done: {len(fresh)} new posts added, {len(new_entries) - len(fresh)} already known.")


if __name__ == "__main__":
    main()
