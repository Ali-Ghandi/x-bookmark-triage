#!/usr/bin/env python3
"""Start the local X bookmark triage app: python3 app.py"""

from __future__ import annotations

import argparse
import sys
import webbrowser

from bookmark_triage import config
from bookmark_triage.server import make_server


def main(argv: list[str] | None = None) -> int:
    config.load_dotenv()
    parser = argparse.ArgumentParser(description="Triage your X bookmarks in a local web app.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None, help="Port (default: PORT or 8787)")
    parser.add_argument("--no-browser", action="store_true", help="Do not open a browser")
    args = parser.parse_args(argv)

    if not config.client_id() or config.client_id() == "your_client_id_here":
        sys.stderr.write("Create a .env file with your X_CLIENT_ID first. See .env.example.\n")
        return 1

    httpd = make_server(host=args.host, port=args.port)
    host, port = httpd.server_address[:2]
    url = f"http://{host}:{port}"
    sys.stderr.write(f"x-bookmark-triage is running at {url}\nSign in with X in the browser. Press Ctrl+C to stop.\n")
    if not args.no_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        sys.stderr.write("\nStopped.\n")
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
