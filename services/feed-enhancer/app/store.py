"""SQLite storage: items (with lineage of the profile that rewrote them) and eval results."""
import os
import sqlite3

DB_PATH = os.environ.get("DB_PATH", "/data/feed-enhancer.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY,
    feed TEXT NOT NULL,
    guid TEXT NOT NULL,
    link TEXT NOT NULL,
    orig_title TEXT NOT NULL,
    text TEXT,
    image TEXT,
    published TEXT,
    seen_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',   -- pending | done | skipped
    title TEXT,
    summary TEXT,
    profile TEXT,
    model TEXT,
    profile_hash TEXT,
    latency_ms INTEGER,
    fallback INTEGER,
    error TEXT,
    posted INTEGER NOT NULL DEFAULT 0,        -- 0 not yet, 1 posted, -1 gave up
    post_attempts INTEGER NOT NULL DEFAULT 0,
    UNIQUE (feed, guid)
);
CREATE TABLE IF NOT EXISTS evals (
    id INTEGER PRIMARY KEY,
    run_id TEXT NOT NULL,
    profile TEXT NOT NULL,
    model TEXT NOT NULL,
    profile_hash TEXT NOT NULL,
    item_id INTEGER NOT NULL,
    title TEXT,
    summary TEXT,
    latency_ms INTEGER,
    fallback INTEGER,
    error TEXT
);
"""


def connect():
    con = sqlite3.connect(DB_PATH, timeout=30)
    con.row_factory = sqlite3.Row
    return con


def init():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with connect() as con:
        con.executescript(SCHEMA)
