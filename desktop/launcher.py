"""Portable Windows launcher: chooses the data folder, port and starts the app.

Usage:
    Collectabase.exe [--data-dir DIR] [--port 1337] [--no-browser]
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from urllib.request import Request
import webbrowser
from pathlib import Path

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

DEFAULT_PORT = 1337
PORT_SCAN_LIMIT = 10
DESKTOP_APP_NAME = "Collectabase"
PATHS_FILE = "collectabase.paths"


def default_data_dir() -> Path:
    local = os.getenv("LOCALAPPDATA")
    if local:
        return Path(local) / DESKTOP_APP_NAME
    return Path.home() / DESKTOP_APP_NAME


def installed_data_dir() -> Path | None:
    """Data folder chosen by the installer, stored next to the executable."""
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / PATHS_FILE)
    candidates.append(Path(__file__).resolve().parents[1] / PATHS_FILE)
    for path in candidates:
        if not path.exists():
            continue
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError:
            continue
        configured = ""
        try:
            configured = json.loads(raw).get("data_dir", "")
        except ValueError:
            for line in raw.splitlines():
                key, _, value = line.partition("=")
                if key.strip().lower() == "data_dir":
                    configured = value.strip()
                    break
        if configured:
            return Path(configured)
    return None


def resolve_data_dir(argument: str) -> Path:
    if argument:
        return Path(argument).expanduser().resolve()
    installed = installed_data_dir()
    if installed:
        return installed.expanduser().resolve()
    return default_data_dir().resolve()


def tray_image():
    from PIL import Image

    for candidate in (
        app_root() / "frontend" / "dist" / "icons" / "android-chrome-192x192.png",
        app_root() / "frontend" / "public" / "icons" / "android-chrome-192x192.png",
    ):
        if candidate.exists():
            return Image.open(candidate)
    return Image.new("RGBA", (64, 64), (32, 32, 40, 255))


def start_tray(port: int) -> None:
    """Show a tray icon with Open and Quit; Quit stops the local server."""
    try:
        import pystray
        from pystray import MenuItem as Item
    except Exception as exc:  # pragma: no cover - depends on the desktop bundle
        logging.getLogger("collectabase").warning("Tray unavailable: %s", exc)
        return

    url = f"http://127.0.0.1:{port}/"

    def open_app(icon, item):
        webbrowser.open(url)

    def quit_app(icon, item):
        try:
            request = Request(url + "api/system/shutdown", method="POST")
            urllib.request.urlopen(request, timeout=5).read()
        except Exception:
            os._exit(0)
        icon.stop()

    icon = pystray.Icon(
        DESKTOP_APP_NAME,
        tray_image(),
        f"{DESKTOP_APP_NAME} (127.0.0.1:{port})",
        menu=pystray.Menu(Item("Apri Collectabase", open_app), Item("Esci", quit_app)),
    )
    threading.Thread(target=icon.run, name="collectabase-tray", daemon=True).start()


def app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parents[1]


def is_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def is_collectabase(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1) as response:
            return response.status == 200
    except (urllib.error.URLError, OSError, ValueError):
        return False


def pick_port(requested: int) -> int:
    if is_free(requested):
        return requested
    for candidate in range(requested + 1, requested + 1 + PORT_SCAN_LIMIT):
        if is_free(candidate):
            return candidate
    for candidate in range(49152, 65535):
        if is_free(candidate):
            return candidate
    raise SystemExit(f"No free local port found for {DESKTOP_APP_NAME}.")


def read_instance(data_dir: Path) -> dict:
    path = data_dir / "instance.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write_instance(data_dir: Path, port: int, data_path: Path) -> None:
    payload = {
        "app": DESKTOP_APP_NAME,
        "version": app_version(),
        "port": port,
        "url": f"http://127.0.0.1:{port}/",
        "data_dir": str(data_dir),
        "database": str(data_path),
        "pid": os.getpid(),
    }
    (data_dir / "instance.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")


def app_version() -> str:
    try:
        from backend.version import APP_VERSION

        return APP_VERSION
    except Exception:
        return "unknown"


def configure_environment(data_dir: Path) -> Path:
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "uploads").mkdir(exist_ok=True)
    (data_dir / "backups").mkdir(exist_ok=True)
    database = data_dir / "games.db"
    os.environ["DATABASE_URL"] = "sqlite:///" + database.as_posix()
    os.environ["UPLOADS_DIR"] = str(data_dir / "uploads")
    os.environ["COLLECTABASE_BACKUP_DIR"] = str(data_dir / "backups")
    os.environ["COLLECTABASE_DESKTOP"] = "1"
    return database


def configure_logging(data_dir: Path) -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(data_dir / "collectabase.log", encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog=DESKTOP_APP_NAME)
    parser.add_argument("--data-dir", default="")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--version", action="store_true")
    args = parser.parse_args(argv)

    if args.version:
        print(app_version())
        return 0

    data_dir = resolve_data_dir(args.data_dir)
    database = configure_environment(data_dir)
    configure_logging(data_dir)

    previous = read_instance(data_dir)
    previous_port = int(previous.get("port") or 0)
    if previous_port and is_collectabase(previous_port):
        url = previous.get("url") or f"http://127.0.0.1:{previous_port}/"
        logging.getLogger("collectabase").info("Already running at %s", url)
        if not args.no_browser:
            webbrowser.open(url)
        return 0

    port = pick_port(args.port)
    write_instance(data_dir, port, database)
    url = f"http://127.0.0.1:{port}/"

    from backend.database import init_db

    init_db()

    if not args.no_browser:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
        start_tray(port)

    logging.getLogger("collectabase").info("Starting %s at %s", DESKTOP_APP_NAME, url)
    import uvicorn

    from backend.main import app

    uvicorn.run(app, host="127.0.0.1", port=port, log_config=None, access_log=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
