"""Local web server for the ForexReplay browser app (Python standard library only).

    python -m forex_replay app

On start it (1) rebuilds the market-data files if an MT5 export is newer,
(2) downloads the TradingView Lightweight Charts file once if it is missing,
(3) serves web/ on http://127.0.0.1:8765 and opens it in your browser.

It also stores backtests for the app (see backtests.py):

    GET    /api/backtests                    list saved backtests
    GET    /api/backtests/<journal>/<id>     one backtest
    PUT    /api/backtests/<journal>/<id>     save it, and add its closed trades to the journal
    DELETE /api/backtests/<journal>/<id>     remove it (its journal rows stay)
    GET / PUT / DELETE /api/screenshots/<journal>/<name>.png   chart pictures for trades
    GET    /api/journals                     journal folders that have a trades.csv
    GET    /api/journal/<journal>            the rows of a journal, for the analytics page
    GET    /api/strategies                   every strategy folder, its sessions and its log (strategy_folders.py)
    PUT    /api/strategies/<name>            create a strategy, or change its name or log

Writes must be sent as application/json (screenshots as image/png). A web page on another site cannot
send that to this server without the browser asking first, and the server
never says yes, so only the app itself can write files.
"""

from __future__ import annotations

import json
import mimetypes
import threading
import urllib.request
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import __version__
from . import backtests, strategy_folders
from .config import JOURNALS_DIR, PROJECT_ROOT

WEB_ROOT = PROJECT_ROOT / "web"
MARKED_ZONES = PROJECT_ROOT / "backtester" / "marked_zones.json"
SETUP_DECISIONS = PROJECT_ROOT / "backtester" / "setup_decisions.jsonl"
VENDOR_DIR = WEB_ROOT / "vendor"
CHART_LIB = VENDOR_DIR / "lightweight-charts.standalone.production.js"
CHART_LIB_URL = ("https://cdn.jsdelivr.net/npm/lightweight-charts@5/dist/"
                 "lightweight-charts.standalone.production.js")
DEFAULT_PORT = 8765

# Windows can map .js to text/plain through the registry, which stops browsers
# from running ES modules. Fix the types we serve explicitly.
MIME_TYPES = {
    ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
    ".html": "text/html", ".json": "application/json", ".svg": "image/svg+xml",
    ".bin": "application/octet-stream", ".png": "image/png", ".ico": "image/x-icon",
}
for ext, mime in MIME_TYPES.items():
    mimetypes.add_type(mime, ext)


def chart_library_version(path: Path = CHART_LIB) -> str | None:
    """Read the version from the library's licence banner, e.g. 'v5.0.8'."""
    if not path.exists():
        return None
    head = path.read_text(encoding="utf-8", errors="replace")[:400]
    for word in head.split():
        if word.startswith("v") and word[1:2].isdigit():
            return word.rstrip(",")
    return "unknown"


def ensure_chart_library() -> str | None:
    if CHART_LIB.exists():
        return chart_library_version()
    VENDOR_DIR.mkdir(parents=True, exist_ok=True)
    print("Downloading TradingView Lightweight Charts (one time)...")
    try:
        with urllib.request.urlopen(CHART_LIB_URL, timeout=30) as response:
            CHART_LIB.write_bytes(response.read())
    except OSError as err:
        print(f"  Could not download it ({err}).\n"
              f"  Download {CHART_LIB_URL}\n  and save it as {CHART_LIB}")
        return None
    version = chart_library_version()
    print(f"  Saved {CHART_LIB.name} ({version})")
    return version


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, **MIME_TYPES}
    journals_root = JOURNALS_DIR

    def do_GET(self):  # noqa: N802 (http.server naming)
        route = self.path.split("?")[0]
        if route == "/api/health":
            self._json({"ok": True, "version": __version__,
                        "chart_library": chart_library_version()})
        elif route == "/api/marked-zones":
            self._json({"zones": json.loads(MARKED_ZONES.read_text(encoding="utf-8"))["zones"] if MARKED_ZONES.exists() else []})
        elif route == "/api/backtests":
            self._json({"backtests": backtests.list_backtests(self.journals_root)})
        elif route.startswith("/api/backtests/"):
            self._backtest("GET")
        elif route.startswith("/api/screenshots/"):
            self._screenshot("GET")
        elif route == "/api/strategies":
            self._json({"strategies": strategy_folders.list_strategies(self.journals_root)})
        elif route == "/api/journals":
            self._json({"journals": backtests.list_journals(self.journals_root)})
        elif route.startswith("/api/journal/"):
            try:
                self._json({"rows": backtests.journal_rows(route.split("/")[3], self.journals_root)})
            except FileNotFoundError as err:
                self._json({"error": str(err)}, 404)
            except backtests.BacktestError as err:
                self._json({"error": str(err)}, 400)
        else:
            super().do_GET()

    def do_PUT(self):  # noqa: N802
        if self.path == "/api/marked-zones":
            self._marked_zones()
        elif self.path == "/api/setup-decisions":
            self._setup_decision()
        elif self.path.startswith("/api/screenshots/"):
            self._screenshot("PUT")
        elif self.path.startswith("/api/strategies/"):
            self._strategy()
        else:
            self._backtest("PUT")

    def do_DELETE(self):  # noqa: N802
        if self.path.startswith("/api/screenshots/"):
            self._screenshot("DELETE")
        else:
            self._backtest("DELETE")

    def _screenshot(self, method: str) -> None:
        parts = self.path.split("?")[0].split("/")  # ['', 'api', 'screenshots', journal, name]
        if len(parts) != 5:
            self._json({"error": "Not found."}, 404)
            return
        journal, name = parts[3], parts[4]
        try:
            if method == "GET":
                body = backtests.load_image(journal, name, self.journals_root)
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif method == "DELETE":
                backtests.delete_image(journal, name, self.journals_root)
                self._json({"ok": True})
            else:
                if self.headers.get("Content-Type", "").split(";")[0].strip() != "image/png":
                    raise backtests.BacktestError("Send the screenshot as image/png.")
                length = int(self.headers.get("Content-Length") or 0)
                if length <= 0 or length > backtests.MAX_IMAGE_BYTES:
                    raise backtests.BacktestError("The screenshot is empty or too large.")
                self._json(backtests.save_image(journal, name, self.rfile.read(length), self.journals_root))
        except FileNotFoundError as err:
            self._json({"error": str(err)}, 404)
        except backtests.BacktestError as err:
            self._json({"error": str(err)}, 400)

    def _strategy(self) -> None:
        parts = self.path.split("?")[0].split("/")  # ['', 'api', 'strategies', name]
        if len(parts) != 4:
            self._json({"error": "Not found."}, 404)
            return
        try:
            self._json(strategy_folders.save_strategy(parts[3], self._read_json(), self.journals_root))
        except (backtests.BacktestError, ValueError) as err:
            self._json({"error": str(err)}, 400)

    def _backtest(self, method: str) -> None:
        parts = self.path.split("?")[0].split("/")  # ['', 'api', 'backtests', journal, id]
        if len(parts) != 5 or parts[:3] != ["", "api", "backtests"]:
            self._json({"error": "Not found."}, 404)
            return
        journal, backtest_id = parts[3], parts[4]
        try:
            if method == "GET":
                self._json(backtests.load(journal, backtest_id, self.journals_root))
            elif method == "DELETE":
                backtests.delete(journal, backtest_id, self.journals_root)
                self._json({"ok": True})
            else:
                self._json(backtests.save(journal, backtest_id, self._read_json(), self.journals_root))
        except FileNotFoundError as err:
            self._json({"error": str(err)}, 404)
        except (backtests.BacktestError, ValueError) as err:
            self._json({"error": str(err)}, 400)

    def _marked_zones(self) -> None:
        """The Mark zone tool's zones, for the backtester's comparison (backtester/compare_zones.py)."""
        try:
            data = self._read_json()
            if not isinstance(data.get("zones"), list):
                raise ValueError("zones must be a list")
            MARKED_ZONES.write_text(json.dumps(data, indent=1), encoding="utf-8")
            self._json({"ok": True})
        except (backtests.BacktestError, ValueError) as err:
            self._json({"error": str(err)}, 400)

    def _setup_decision(self) -> None:
        """One take or skip from the Next setup button, added to backtester/setup_decisions.jsonl."""
        try:
            line = json.dumps(self._read_json())
            with open(SETUP_DECISIONS, "a", encoding="utf-8") as f:
                f.write(line + "\n")
            self._json({"ok": True})
        except (backtests.BacktestError, ValueError) as err:
            self._json({"error": str(err)}, 400)

    def _read_json(self):
        if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
            raise backtests.BacktestError("Send the backtest as application/json.")
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > backtests.MAX_BYTES:
            raise backtests.BacktestError("The backtest is empty or too large to save.")
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def end_headers(self):
        # Always serve fresh files while developing: no stale JavaScript after an update.
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):  # keep the console quiet except for errors
        if args and str(args[1]).startswith(("4", "5")):
            super().log_message(fmt, *args)


def make_server(port: int = DEFAULT_PORT, root: Path = WEB_ROOT,
                journals_root: Path = JOURNALS_DIR) -> ThreadingHTTPServer:
    """Bind to localhost only; if the port is busy, try the next few."""
    handler = partial(type("AppHandler", (Handler,), {"journals_root": journals_root}), directory=str(root))
    last_error = None
    for candidate in range(port, port + 10):
        try:
            return ThreadingHTTPServer(("127.0.0.1", candidate), handler)
        except OSError as err:
            last_error = err
    raise OSError(f"No free port between {port} and {port + 9}: {last_error}")


def run(port: int = DEFAULT_PORT, open_browser: bool = True, rebuild: bool = False) -> None:
    from .datapipe import build_all, summary

    built = build_all(only_stale=not rebuild)  # every symbol with an MT5 export in data/, rebuilt when out of date
    if built:
        print("Built market data from your MT5 exports:")
    for manifest, report in built:
        print("  " + summary(manifest, report).replace("\n", "\n  "))
    ensure_chart_library()

    server = make_server(port)
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"\nForexReplay v{__version__} running at {url}")
    print("Keep this window open while you use the app. Press Ctrl+C to stop.\n")
    if open_browser:
        threading.Timer(0.8, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")
    finally:
        server.server_close()
