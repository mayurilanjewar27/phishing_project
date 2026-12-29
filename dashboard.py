import email, html, webbrowser
from email import policy
from http.server import BaseHTTPRequestHandler, HTTPServer
from detector import score, INBOX

STYLE = """
:root{color-scheme:light dark;--bg:#eef1f4;--card:#fff;--ink:#17212b;--line:#d5dbe1}
@media(prefers-color-scheme:dark){:root{--bg:#141b22;--card:#1d2731;--ink:#e8edf2;--line:#34414e}}
body{font-family:'Segoe UI',sans-serif;background:var(--bg);color:var(--ink);margin:0 auto;padding:24px;max-width:900px}
.counts{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:20px}
.counts div{flex:1;background:var(--card);padding:14px;border-top:6px solid var(--c)}
.counts b{font-size:32px;display:block}
article{background:var(--card);border-left:8px solid var(--c);padding:12px 16px;margin-bottom:10px}
article header{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
.bar{height:8px;background:var(--c);margin:6px 0}
small{display:block}
.QUARANTINE{--c:#c62f3b}.WARN{--c:#d68a00}.DELIVER{--c:#23845a}
"""

def results():
    rows = []
    for path in sorted(INBOX.glob("*.eml"), key=lambda p: p.stat().st_birthtime, reverse=True):
        try:
            msg = email.message_from_bytes(path.read_bytes(), policy=policy.default)
            total, reasons = score(msg)
            sender = str(msg["From"] or "Unknown sender")
        except Exception:
            continue  # file is still being copied or is broken
        action = "QUARANTINE" if total >= 60 else "WARN" if total >= 30 else "DELIVER"
        rows.append((path.name, sender, total, action, reasons))
    return rows

def page():
    rows = results()
    e = html.escape
    counts = "".join(
        f'<div class="{a}"><b>{sum(r[3] == a for r in rows)}</b>{a.title()}</div>'
        for a in ("QUARANTINE", "WARN", "DELIVER"))
    cards = "".join(
        f'<article class="{action}"><header><strong>{e(name)}</strong>'
        f'<strong>{action.title()}, score {total}</strong></header>'
                f'<small>{e(sender)}</small><div class="bar" style="width:{min(total, 100)}%"></div>'
        + "".join(f"<small>+{p} {e(why)}</small>" for p, why in reasons)
        + "</article>"
        for name, sender, total, action, reasons in rows)
    return ('<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="3">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>Phishing dashboard</title><style>{STYLE}</style>"
            f"<h1>Phishing email dashboard</h1><p>{len(rows)} emails checked. Updates every 3 seconds.</p>"
            f'<div class="counts">{counts}</div>{cards or "<p>Add an .eml file to the inbox folder.</p>"}')

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        data = page().encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass

if __name__ == "__main__":
    INBOX.mkdir(exist_ok=True)
    server = HTTPServer(("127.0.0.1", 8000), Handler)
    print("Dashboard: http://127.0.0.1:8000  (press Ctrl+C to stop)", flush=True)
    webbrowser.open("http://127.0.0.1:8000")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped safely.")