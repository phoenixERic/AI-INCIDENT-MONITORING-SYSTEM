"""
webhook_listener.py — Listens for alerts from Alertmanager and triggers
the agent automatically. This is what turns the agent from "something
you run manually" into "something that reacts on its own."

Uses only Python's built-in http.server -- no extra framework needed
for something this small.

Run:
    python webhook_listener.py
    (listens on 0.0.0.0:9000, waiting for POST /alert)
"""

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from agent import run_investigation

PORT = 9000


class AlertHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path == "/alert":
            print("\n[ALERT RECEIVED] Triggering agent investigation...")

            # Run the investigation in a background thread so we can
            # respond to Alertmanager immediately instead of making it wait.
            # interactive=False: no one is here to answer the y/n prompt --
            # this run gets saved automatically and can be reviewed later.
            threading.Thread(
                target=run_investigation, kwargs={"interactive": False}
            ).start()

            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Investigation started")
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        # Keep the default request logging -- useful to see alerts arriving.
        print(f"[webhook] {format % args}")


if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", PORT), AlertHandler)
    print(f"Listening for alerts on port {PORT}...")
    server.serve_forever()
