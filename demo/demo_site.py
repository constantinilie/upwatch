"""Demo website for the presentation: the site UpWatch monitors live.

Serves a page with HTTP 200 on http://127.0.0.1:8765/. While demo/site_down.flag exists
(created by simulate_site_down.bat) it answers HTTP 503, so the next check marks the monitor DOWN
and the alerts go out; when the file is removed the site is UP again.

Run: .venv\\Scripts\\python.exe demo\\demo_site.py   (start.bat does this)
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOST, PORT = "127.0.0.1", 8765
DOWN_FLAG = Path(__file__).with_name("site_down.flag")

UP_PAGE = """<!doctype html><html lang="ro"><meta charset="utf-8"><title>Magazin demo</title>
<body style="font-family:sans-serif;text-align:center;padding:4rem">
<h1>&#x1F6D2; Magazin demo</h1><p>Site-ul funcționează. UpWatch îl verifică automat.</p></body></html>"""
DOWN_PAGE = """<!doctype html><html lang="ro"><meta charset="utf-8"><title>Indisponibil</title>
<body style="font-family:sans-serif;text-align:center;padding:4rem">
<h1>503 – Serviciu indisponibil</h1><p>Site-ul este căzut (simulare).</p></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        is_down = DOWN_FLAG.exists()
        body = (DOWN_PAGE if is_down else UP_PAGE).encode("utf-8")
        self.send_response(503 if is_down else 200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        state = "DOWN" if DOWN_FLAG.exists() else "UP"
        print(f"[{self.log_date_time_string()}] {state} {format % args}")


if __name__ == "__main__":
    print(f"Site demo pornit: http://{HOST}:{PORT}/  (Ctrl+C pentru oprire)")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
