#!/usr/bin/env python3
"""Posts a published Fafalium release to the project's Discord channel.

Run by the discord-announce workflow whenever a GitHub release is published.
Everything it needs comes from the environment, and the only network call is
one POST to Discord's REST API — no third-party service, no AI, and nothing
that shares anyone's rate limits.

Environment:
  DISCORD_TOKEN   the announcement bot's token (the workflow's secret)
  CHANNEL_ID      the channel to post into
  RELEASE_TAG     the release's tag name, e.g. fafalium-v0.1.5-build.42
  RELEASE_NAME    the release's title
  RELEASE_URL     the release's page URL
  RELEASE_BODY    the release notes, as markdown
  DRY_RUN         set to 1 to print the payload instead of posting it
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

API = "https://discord.com/api/v10"
USER_AGENT = "Fafalium-Announcer (https://github.com/ykrHositukir/Fafalium)"
BRAND_COLOR = 0x58A6FF
MAX_ITEMS = 8


def lines_of(body: str) -> list[str]:
    """Up to MAX_ITEMS non-empty, meaningful lines of the release notes."""
    picked: list[str] = []
    for line in body.splitlines():
        text = line.strip()
        if not text or text.startswith(("#", "---")):
            continue
        text = text.lstrip("-*").strip()
        text = text.replace("**", "")
        if len(text) > 160:
            text = text[:157].rstrip() + "…"
        picked.append(text)
        if len(picked) == MAX_ITEMS:
            break
    return picked


def payload(tag: str, name: str, url: str, body: str) -> dict:
    at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    embed = {
        "title": f"{name or tag}",
        "url": url,
        "description": "\n".join(lines_of(body)) or "*（リリースノートは空です）*",
        "color": BRAND_COLOR,
        "footer": {"text": "Fafalium — a browser of one's own"},
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "fields": [
            {"name": "バージョン", "value": f"`{tag}`", "inline": True},
            {"name": "投稿時刻", "value": at, "inline": True},
            {"name": "リリースページ", "value": url},
        ],
    }
    return {"content": "**Fafalium の新しいリリースが公開されました**", "embeds": [embed]}


def post(data: dict, token: str, channel: str) -> int:
    request = urllib.request.Request(
        f"{API}/channels/{channel}/messages",
        data=json.dumps(data).encode(),
        headers={
            "Authorization": f"Bot {token}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as answer:
            return answer.status
    except urllib.error.HTTPError as error:
        if error.code == 429:
            retry = float(error.headers.get("Retry-After", "2") or 2)
            time.sleep(min(retry, 10))
            with urllib.request.urlopen(request, timeout=15) as answer:
                return answer.status
        raise


def main() -> int:
    token = os.environ.get("DISCORD_TOKEN", "")
    channel = os.environ.get("CHANNEL_ID", "")
    tag = os.environ.get("RELEASE_TAG", "")
    url = os.environ.get("RELEASE_URL", "")
    name = os.environ.get("RELEASE_NAME", "")
    body = os.environ.get("RELEASE_BODY", "")
    missing = [
        label
        for label, value in (
            ("DISCORD_TOKEN", token),
            ("CHANNEL_ID", channel),
            ("RELEASE_TAG", tag),
            ("RELEASE_URL", url),
        )
        if not value
    ]
    if missing:
        print(f"missing environment: {', '.join(missing)}", file=sys.stderr)
        return 1
    data = payload(tag, name, url, body)
    if os.environ.get("DRY_RUN") == "1":
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    status = post(data, token, channel)
    print(f"posted: {status}")
    return 0 if status in (200, 201) else 1


if __name__ == "__main__":
    sys.exit(main())
