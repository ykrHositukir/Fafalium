#!/usr/bin/env python3
"""Posts a published Fafalium release to the project's Discord channel.

Run by the discord-announce workflow whenever a GitHub release is published.
Everything it needs comes from the environment, and the only network call is
one POST to Discord's REST API — no third-party service, no AI, and nothing
that shares anyone's rate limits.

Environment:
  DISCORD_TOKEN   the announcement bot's token (the workflow's secret)
  CHANNEL_ID      the channel to post into
  RELEASE_TAG     the release's tag name, e.g. fafalium-v0.3.0-pre.3-build.42
  RELEASE_NAME    the release's title
  RELEASE_URL     the release's page URL
  RELEASE_BODY    the release notes, as markdown
  DRY_RUN         set to 1 to print the payload instead of posting it
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

API = "https://discord.com/api/v10"
USER_AGENT = "Fafalium-Announcer (https://github.com/ykrHositukir/Fafalium)"
BRAND_COLOR = 0x58A6FF
MAX_ITEMS = 8
MAX_ITEM_CHARS = 180


def highlights(body: str) -> list[str]:
    """The release's bullet points as plain words: markdown links collapse to
    their labels, "by @someone" credits drop away, and "Full changelog" lines
    are skipped — the same treatment the browser's own update notice gives."""
    items: list[str] = []
    for line in body.splitlines():
        stripped = line.strip()
        for prefix in ("- ", "* ", "• "):
            if stripped.startswith(prefix):
                stripped = stripped[len(prefix):]
                break
        else:
            continue
        stripped = stripped.split(" by @", 1)[0]
        words = []
        rest = stripped
        while rest:
            opening = rest.find("[")
            if opening < 0:
                words.append(rest)
                break
            label_end = rest.find("](", opening)
            closing = rest.find(")", label_end)
            if label_end < 0 or closing < 0:
                words.append(rest[opening:])
                break
            words.extend((rest[:opening], rest[opening + 1:label_end]))
            rest = rest[closing + 1:]
        item = "".join(words).strip()
        if item and not item.lower().startswith("full changelog"):
            suffix = "…" if len(item) > MAX_ITEM_CHARS else ""
            items.append(item[:MAX_ITEM_CHARS] + suffix)
        if len(items) == MAX_ITEMS:
            break
    return items


def post(url: str, payload: dict, token: str) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bot {token}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        # A 429 carries a retry_after in its body; one polite retry is plenty.
        if error.code == 429:
            retry = json.loads(error.read() or b"{}").get("retry_after", 2)
            time.sleep(float(retry) + 0.5)
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read() or b"{}")
        raise


def main() -> int:
    token = os.environ.get("DISCORD_TOKEN", "").strip()
    channel = os.environ.get("CHANNEL_ID", "").strip()
    tag = os.environ.get("RELEASE_TAG", "").strip()
    name = os.environ.get("RELEASE_NAME", "").strip() or tag
    url = os.environ.get("RELEASE_URL", "").strip()
    body = os.environ.get("RELEASE_BODY", "") or ""
    if os.environ.get("DRY_RUN") == "1":
        token = token or "dry-run"
        channel = channel or "000000000000000000"
        tag = tag or "fafalium-v0.0.0-test"
    if not token or not channel:
        print("discord_announce: DISCORD_TOKEN and CHANNEL_ID are required", file=sys.stderr)
        return 1
    if not tag:
        print("discord_announce: no release context; nothing to announce", file=sys.stderr)
        return 1
    # The build number is the pipeline's own bookkeeping; the person reads
    # the version.
    version = re.sub(r"-build\.\d+$", "", tag.removeprefix("fafalium-v").removeprefix("v")) or name
    items = highlights(body)
    lines = [f"Fafalium **{version}** がリリースされました。", ""]
    if items:
        lines.extend(f"- {item}" for item in items)
        lines.append("")
    lines.append(f"リリースページ: {url}" if url else "リリースページはリポジトリをご覧ください。")
    embed = {
        "title": f"Fafalium {version}",
        "description": "\n".join(lines)[:4096],
        "color": BRAND_COLOR,
        "footer": {"text": "Fafalium update announcements"},
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    if url:
        embed["url"] = url
    payload = {"embeds": [embed], "allowed_mentions": {"parse": []}}
    if os.environ.get("DRY_RUN") == "1":
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    message = post(f"{API}/channels/{channel}/messages", payload, token)
    print(f"discord_announce: posted message {message.get('id', '?')} to {channel}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
