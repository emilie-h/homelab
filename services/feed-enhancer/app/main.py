"""Web page (LAN), health endpoint and the poll loop."""
import html
import json
import os
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import pipeline, store

PORT = int(os.environ.get("PORT", "8020"))
lock = threading.Lock()
state = {"last_run": None, "last_result": "not run yet", "running": False}

STYLE = ("<meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><style>"
         "body{font:15px/1.5 system-ui;max-width:52rem;margin:2rem auto;padding:0 1rem}small{color:#666}"
         "article{display:flex;gap:1rem;margin:1rem 0}img{width:120px;height:80px;object-fit:cover;border-radius:4px}"
         "table{border-collapse:collapse}td,th{border:1px solid #ddd;padding:.4rem;vertical-align:top}</style>")


def run_once():
    if not lock.acquire(blocking=False):
        return
    state["running"] = True
    try:
        state["last_result"] = pipeline.run_once()
    except Exception as exc:
        state["last_result"] = f"error: {exc}"
        print(f"run failed: {exc}", flush=True)
    finally:
        state["last_run"] = datetime.now().isoformat(timespec="seconds")
        state["running"] = False
        lock.release()


def loop():
    while True:
        run_once()
        time.sleep(int(pipeline.load_config()["poll_minutes"]) * 60)


def esc(value):
    return html.escape(str(value or ""), quote=True)


def items_page():
    cfg = pipeline.load_config()
    with store.connect() as con:
        rows = con.execute("SELECT * FROM items WHERE status='done' ORDER BY id DESC LIMIT 100").fetchall()
    out = [STYLE, "<title>feed-enhancer</title><h1>feed-enhancer</h1>",
           f"<small>{esc(cfg['_source'])} · {len(cfg.get('feeds', []))} feeds · last run {esc(state['last_run'])}"
           f" ({esc(state['last_result'])}){' · running' if state['running'] else ''} · <a href=/eval>eval</a></small>",
           "<form method=post action=/refresh><p><button>Run now</button></p></form>"]
    for r in rows:
        img = f"<img src='{esc(r['image'])}' alt='' loading=lazy>" if r["image"] else ""
        marks = f"{esc(r['feed'])} · {esc(r['profile'])} ({esc(r['model'])}, {(r['latency_ms'] or 0) / 1000:.0f}s)"
        marks += " · fallback" if r["fallback"] else ""
        marks += {1: " · posted", -1: " · post failed"}.get(r["posted"], "")
        out.append(f"<article>{img}<div><a href='{esc(r['link'])}' rel=noopener><b>{esc(r['title'])}</b></a>"
                   f"<br>{esc(r['summary'])}<br><small>{marks}</small></div></article>")
    return "\n".join(out)


def eval_page():
    with store.connect() as con:
        run = con.execute("SELECT run_id FROM evals ORDER BY id DESC LIMIT 1").fetchone()
        if not run:
            return STYLE + "<p>No eval yet. Run: <code>docker exec feed-enhancer python -m app.evaluate --profiles v1</code>"
        rows = con.execute(
            "SELECT e.*, i.orig_title FROM evals e JOIN items i ON i.id=e.item_id WHERE run_id=? ORDER BY item_id, profile",
            (run["run_id"],)).fetchall()
    profiles = sorted({r["profile"] for r in rows})
    by_item = {}
    for r in rows:
        by_item.setdefault(r["item_id"], {"orig": r["orig_title"]})[r["profile"]] = r
    out = [STYLE, f"<title>eval</title><h1>Eval {esc(run['run_id'])}</h1><p><a href=/>back</a></p><table>",
           "<tr><th>original</th>" + "".join(f"<th>{esc(p)}</th>" for p in profiles) + "</tr>"]
    for item in by_item.values():
        cells = []
        for p in profiles:
            r = item.get(p)
            cells.append("<td></td>" if not r else
                         f"<td><b>{esc(r['title'])}</b><br>{esc(r['summary'])}<br>"
                         f"<small>{r['latency_ms'] / 1000:.0f}s{' · fallback' if r['fallback'] else ''}</small></td>")
        out.append(f"<tr><td>{esc(item['orig'])}</td>{''.join(cells)}</tr>")
    return "\n".join(out) + "</table>"


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="text/html; charset=utf-8", headers=None):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        try:
            if self.path == "/health":
                self._send(200, json.dumps({"status": "ok", **state}), "application/json")
            elif self.path == "/":
                self._send(200, items_page())
            elif self.path == "/eval":
                self._send(200, eval_page())
            else:
                self._send(404, "not found", "text/plain")
        except Exception as exc:
            self._send(500, f"error: {esc(exc)}", "text/plain")

    def do_POST(self):
        if self.path == "/refresh":
            threading.Thread(target=run_once, daemon=True).start()
            self._send(303, "", headers={"Location": "/"})
        else:
            self._send(404, "not found", "text/plain")

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    store.init()
    threading.Thread(target=loop, daemon=True).start()
    print(f"feed-enhancer on :{PORT} ({pipeline.load_config()['_source']}, dry run={pipeline.DRY_RUN})", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
