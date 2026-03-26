"""Local HTTP server for the HTML dashboard — re-collects data on each request."""

from __future__ import annotations

import sys
import webbrowser
from functools import partial
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from ai_usage.config import Config
from ai_usage.helpers import safe_json_for_html
from ai_usage.output.html import _build_template_data
from ai_usage.pipeline import run_pipeline

TEMPLATE_DIR = Path(__file__).parent.parent / "templates"


class _DashboardHandler(BaseHTTPRequestHandler):
    """Serves the dashboard HTML, re-collecting data on every GET /."""

    config: Config  # set via class attribute before serving

    def do_GET(self):
        if self.path not in ("/", "/index.html"):
            self.send_error(404)
            return

        try:
            result = run_pipeline(self.config)
            env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)), autoescape=False)
            template = env.get_template("dashboard.html")
            data = _build_template_data(result, self.config)
            html = template.render(data_json=safe_json_for_html(data))

            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html.encode("utf-8"))
        except Exception as exc:
            self.send_response(500)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(f"Error: {exc}".encode("utf-8"))

    def log_message(self, format, *args):
        # Quieter logging — just method and path
        pass


def serve(config: Config, port: int = 9120, open_browser: bool = True) -> None:
    """Start a local dashboard server. Blocks until Ctrl+C."""
    _DashboardHandler.config = config

    server = HTTPServer(("127.0.0.1", port), _DashboardHandler)
    url = f"http://localhost:{port}"

    print(f"Dashboard server running at {url}", file=sys.stderr)
    print("Data refreshes on each page reload. Press Ctrl+C to stop.", file=sys.stderr)

    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.", file=sys.stderr)
        server.server_close()
