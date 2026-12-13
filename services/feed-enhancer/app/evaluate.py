"""Compare profiles (model + prompt) on stored items.

    python -m app.evaluate --profiles v1,v2 --sample 20 [--feed NAME]

Writes eval-<timestamp>.md next to the database and stores rows for the /eval page.
"""
import argparse
import os
from datetime import datetime

from . import llm, store, text


def run(profile_names, sample, feed=None):
    profiles = llm.load_profiles()
    query = "SELECT id, orig_title, text FROM items WHERE text != ''"
    args = []
    if feed:
        query += " AND feed=?"
        args.append(feed)
    query += " ORDER BY id DESC LIMIT ?"
    args.append(sample)
    with store.connect() as con:
        items = con.execute(query, args).fetchall()
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S")
    lines = [f"# Eval {run_id}", "", f"{len(items)} items", "",
             "| profile | model | avg latency s | valid JSON | fallback | caps fixed | summary in range |",
             "|---|---|---|---|---|---|---|"]
    for name in profile_names:
        profile = profiles[name]
        lat, fb, caps, in_range = [], 0, 0, 0
        for item in items:
            tag, rest = text.split_tag(item["orig_title"])
            r = llm.rewrite(profile, rest, tag, item["text"])
            lat.append(r["latency_ms"])
            fb += r["fallback"]
            caps += not text.is_shouting(r["title"])
            in_range += 20 <= len(r["summary"]) <= text.SUMMARY_MAX
            with store.connect() as con:
                con.execute(
                    "INSERT INTO evals (run_id, profile, model, profile_hash, item_id, title, summary,"
                    " latency_ms, fallback, error) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (run_id, name, profile["model"], profile["hash"], item["id"],
                     text.full_title(tag, r["title"]), r["summary"], r["latency_ms"], r["fallback"], r["error"]),
                )
        n = max(len(items), 1)
        lines.append(f"| {name} | {profile['model']} | {sum(lat) / n / 1000:.1f} | {100 - fb * 100 // n}% |"
                     f" {fb * 100 // n}% | {caps * 100 // n}% | {in_range * 100 // n}% |")
    report = os.path.join(os.path.dirname(store.DB_PATH), f"eval-{run_id}.md")
    with open(report, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nreport: {report}  (side by side: /eval)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--profiles", required=True, help="comma-separated profile names from profiles.yaml")
    parser.add_argument("--sample", type=int, default=20)
    parser.add_argument("--feed", default=None)
    a = parser.parse_args()
    store.init()
    run([p.strip() for p in a.profiles.split(",") if p.strip()], a.sample, a.feed)
