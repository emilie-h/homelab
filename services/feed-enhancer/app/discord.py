"""Discord webhook delivery. The webhook URL is a credential: never print or log it."""
import json
import time
import urllib.error
import urllib.request

from .text import truncate

EMBED_TITLE_MAX = 256
EMBED_DESCRIPTION_MAX = 4096
EMBED_FOOTER_MAX = 2048


def build_embed(title, link, summary, image, footer, timestamp=None):
    embed = {
        "title": truncate(title, EMBED_TITLE_MAX),
        "url": link,
        "description": truncate(summary, EMBED_DESCRIPTION_MAX),
        "footer": {"text": truncate(footer, EMBED_FOOTER_MAX)},
    }
    if image:
        embed["image"] = {"url": image}
    if timestamp:
        embed["timestamp"] = timestamp
    # allowed_mentions: never ping @everyone or roles from feed text
    return {"embeds": [embed], "allowed_mentions": {"parse": []}}


def post(webhook_url, payload, attempts=3):
    """POST the payload; on 429 wait retry_after and retry. Raises on final failure."""
    body = json.dumps(payload).encode()
    for attempt in range(attempts):
        req = urllib.request.Request(
            webhook_url, data=body,
            headers={"Content-Type": "application/json", "User-Agent": "feed-enhancer"},
        )
        try:
            with urllib.request.urlopen(req, timeout=30):
                return
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < attempts - 1:
                try:
                    wait = float(json.load(exc).get("retry_after", 2))
                except Exception:
                    wait = 2.0
                time.sleep(min(wait, 60) + 0.5)
                continue
            raise RuntimeError(f"discord webhook returned HTTP {exc.code}") from None
