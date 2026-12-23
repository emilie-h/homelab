"""Fetch feeds, rewrite new items with the active profile, deliver them."""
import json
import os
import time
from datetime import datetime, timezone

import feedparser
import yaml

from . import deals, discord, llm, store, text

CONFIG_FILE = os.environ.get("CONFIG_FILE", "/config/config.yaml")
EXAMPLE_CONFIG = os.path.join(llm.APP_DIR, "config.example.yaml")
DRY_RUN = os.environ.get("DRY_RUN", "") not in ("", "0", "false")
USER_AGENT = "feed-enhancer (+self-hosted RSS reader)"
MAX_POST_ATTEMPTS = 5


def load_config():
    path = CONFIG_FILE if os.path.exists(CONFIG_FILE) else EXAMPLE_CONFIG
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    cfg.setdefault("poll_minutes", 15)
    cfg.setdefault("max_items_per_run", 10)
    cfg.setdefault("default_profile", "v2")
    cfg["_source"] = "private config" if path == CONFIG_FILE else "example config"
    for feed in cfg.get("feeds", []):
        feed.setdefault("profile", cfg["default_profile"])
        feed.setdefault("outputs", ["page"])
        feed.setdefault("keep_source_tag", True)
        feed.setdefault("backfill", 0)
    return cfg


def _iso(struct):
    if not struct:
        return ""
    return datetime(*struct[:6], tzinfo=timezone.utc).isoformat()


def ingest(feed):
    """Store entries not seen before. First time a feed is seen, only the newest `backfill` stay pending."""
    parsed = feedparser.parse(feed["url"], agent=USER_AGENT)
    now = datetime.now(timezone.utc).isoformat()
    with store.connect() as con:
        first_time = con.execute("SELECT 1 FROM items WHERE feed=? LIMIT 1", (feed["name"],)).fetchone() is None
        new_ids = []
        for entry in reversed(parsed.entries):  # oldest first
            link = entry.get("link", "")
            guid = entry.get("id") or link
            if not guid or not link:
                continue
            description = entry.get("summary") or (entry.get("content") or [{}])[0].get("value", "")
            thumb = (entry.get("media_thumbnail") or [{}])[0].get("url", "")
            cur = con.execute(
                "INSERT OR IGNORE INTO items (feed, guid, link, orig_title, text, image, published, seen_at)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (feed["name"], guid, link, text.clean_html(entry.get("title", ""))[:500],
                 text.clean_html(description)[:4000], text.pick_image(description, thumb),
                 _iso(entry.get("published_parsed") or entry.get("updated_parsed")), now),
            )
            if cur.rowcount:
                new_ids.append(cur.lastrowid)
        if first_time and new_ids:
            keep = set(new_ids[-feed["backfill"]:]) if feed["backfill"] > 0 else set()
            skip = [i for i in new_ids if i not in keep]
            con.executemany("UPDATE items SET status='skipped' WHERE id=?", [(i,) for i in skip])
    return len(new_ids)


def process(cfg, profiles):
    """Rewrite pending items, oldest first, with each feed's profile."""
    feeds = {f["name"]: f for f in cfg.get("feeds", [])}
    with store.connect() as con:
        pending = con.execute(
            "SELECT id, feed, orig_title, text FROM items WHERE status='pending' ORDER BY id LIMIT ?",
            (cfg["max_items_per_run"],),
        ).fetchall()
    done = fallbacks = 0
    for item in pending:
        feed = feeds.get(item["feed"])
        if not feed:
            continue
        if feed.get("format") == "deals":
            parsed = deals.parse_deals(item["orig_title"], item["text"])
            if parsed:  # deterministic, no model; unparsable items fall through to the normal rewrite
                with store.connect() as con:
                    con.execute("UPDATE items SET status='done', title=?, summary=?, profile='deals' WHERE id=?",
                                (item["orig_title"], deals.format_summary(parsed), item["id"]))
                done += 1
                continue
        profile = profiles[feed["profile"]]
        tag, rest = text.split_tag(item["orig_title"])
        result = llm.rewrite(profile, rest, tag, item["text"] or rest)
        with store.connect() as con:
            con.execute(
                "UPDATE items SET status='done', title=?, summary=?, profile=?, model=?, profile_hash=?,"
                " latency_ms=?, fallback=?, error=? WHERE id=?",
                (text.full_title(tag, result["title"], feed["keep_source_tag"]), result["summary"],
                 profile["name"], profile["model"], profile["hash"], result["latency_ms"],
                 result["fallback"], result["error"], item["id"]),
            )
        done += 1
        fallbacks += result["fallback"]
    return done, fallbacks


def webhook_for(feed, env=os.environ):
    """Webhook URL for a feed: from the env var named in discord_webhook_env (preferred, keeps the
    credential out of config files), else a literal discord_webhook. Empty string if neither is set."""
    name = feed.get("discord_webhook_env")
    if name:
        return env.get(name, "")
    return feed.get("discord_webhook", "")


def deliver(cfg):
    """Post rewritten items to Discord for feeds that have the discord output. Retries on later runs."""
    posted = 0
    for feed in cfg.get("feeds", []):
        if "discord" not in feed["outputs"]:
            continue
        webhook = webhook_for(feed)
        if not webhook and not DRY_RUN:
            print(f"feed {feed['name']}: discord output but no webhook set, skipped", flush=True)
            continue
        with store.connect() as con:
            rows = con.execute(
                "SELECT * FROM items WHERE feed=? AND status='done' AND posted=0 ORDER BY id", (feed["name"],)
            ).fetchall()
        for row in rows:
            payload = discord.build_embed(row["title"], row["link"], row["summary"], row["image"],
                                          feed["name"], row["published"] or None)
            if DRY_RUN:  # print only; leave posted=0 so a later real run still delivers
                print("DRY RUN embed:", json.dumps(payload, ensure_ascii=False), flush=True)
                continue
            try:
                discord.post(webhook, payload)
                time.sleep(1)  # stay well under Discord's webhook rate limit
                result = 1
                posted += 1
            except Exception as exc:
                print(f"discord post failed for item {row['id']}: {exc}", flush=True)
                result = -1 if row["post_attempts"] + 1 >= MAX_POST_ATTEMPTS else 0
            with store.connect() as con:
                con.execute("UPDATE items SET posted=?, post_attempts=post_attempts+1 WHERE id=?",
                            (result, row["id"]))
    return posted


def run_once():
    cfg = load_config()
    profiles = llm.load_profiles()
    new = sum(ingest(feed) for feed in cfg.get("feeds", []))
    done, fallbacks = process(cfg, profiles)
    posted = deliver(cfg)
    return f"{new} new, {done} rewritten ({fallbacks} fallback), {posted} delivered"
