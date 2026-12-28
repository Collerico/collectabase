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
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

DEFAULT_PORT = 1337
PORT_SCAN_LIMIT = 10
DESKTOP_APP_NAME = "Collectabase"
PATHS_FILE = "collectabase.paths"
LOCK_FILE = ".collectabase.lock"


def logger():
    return logging.getLogger("collectabase")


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
            decoded = json.loads(raw)
            if isinstance(decoded, dict):
                configured = decoded.get("data_dir", "")
        except ValueError:
            for line in raw.splitlines():
                key, _, value = line.partition("=")
                if key.strip().lower() == "data_dir":
                    configured = value.strip()
                    break
        if isinstance(configured, str) and configured.strip():
            return Path(configured.strip())
    return None


def resolve_data_dir(argument: str) -> Path:
    if argument:
        return Path(argument).expanduser().resolve()
    installed = installed_data_dir()
    if installed:
        return installed.expanduser().resolve()
    return default_data_dir().resolve()


def app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parents[1]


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
        from backend.services import desktop_control
    except Exception as exc:  # pragma: no cover - depends on the desktop bundle
        logger().warning("Tray unavailable: %s", exc)
        return

    url = f"http://127.0.0.1:{port}/"

    def open_app(icon, item):
        webbrowser.open(url)

    def quit_app(icon, item):
        desktop_control.request_shutdown()
        icon.stop()

    try:
        image = tray_image()
        icon = pystray.Icon(
            DESKTOP_APP_NAME,
            image,
            f"{DESKTOP_APP_NAME} (127.0.0.1:{port})",
            menu=pystray.Menu(Item("Apri Collectabase", open_app), Item("Esci", quit_app)),
        )
    except Exception as exc:  # pragma: no cover
        logger().warning("Tray could not be created: %s", exc)
        return

    def run_icon():
        try:
            icon.run()
        except Exception as exc:  # pragma: no cover
            logger().warning("Tray stopped unexpectedly: %s", exc)

    threading.Thread(target=run_icon, name="collectabase-tray", daemon=True).start()


def is_free(port: int) -> bool:
    if port < 1 or port > 65535:
        return False
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def is_collectabase(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/system/info", timeout=1) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return bool(payload.get("desktop")) and bool(payload.get("version"))
    except (urllib.error.URLError, OSError, ValueError, AttributeError):
        return False


def pick_port(requested: int) -> int:
    if requested < 1 or requested > 65535:
        raise SystemExit(f"Invalid port {requested}; use a value between 1 and 65535.")
    if is_free(requested):
        return requested
    upper = min(requested + PORT_SCAN_LIMIT, 65535)
    for candidate in range(requested + 1, upper + 1):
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
        payload = json.loads(path.read_text(encoding="utf-8"))
        return payload if isinstance(payload, dict) else {}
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


def attach_console() -> None:
    """Attach to the parent console so prompts work from a windowed build."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        if not ctypes.windll.kernel32.AttachConsole(-1):
            return
        sys.stdin = open("CONIN$", "r", encoding="utf-8", errors="replace")
        sys.stdout = open("CONOUT$", "w", encoding="utf-8", errors="replace")
        sys.stderr = open("CONOUT$", "w", encoding="utf-8", errors="replace")
    except Exception:
        pass


def acquire_lock(data_dir: Path) -> Path | None:
    path = data_dir / LOCK_FILE
    try:
        descriptor = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return None
    except OSError as exc:
        logger().warning("Instance lock unavailable: %s", exc)
        return path
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(str(os.getpid()))
    return path


def release_lock(path: Path | None) -> None:
    if path is None:
        return
    try:
        path.unlink()
    except OSError:
        pass


def open_when_ready(port: int, timeout: int = 90) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if is_collectabase(port):
            webbrowser.open(f"http://127.0.0.1:{port}/")
            return
        time.sleep(1)
    logger().warning("Server did not become ready in %s seconds", timeout)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog=DESKTOP_APP_NAME)
    parser.add_argument("--data-dir", default="")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--reset-password", action="store_true")
    parser.add_argument("--version", action="store_true")
    args = parser.parse_args(argv)

    if args.version:
        print(app_version())
        return 0

    data_dir = resolve_data_dir(args.data_dir)
    database = configure_environment(data_dir)
    configure_logging(data_dir)

    if args.reset_password:
        attach_console()
        from backend.cli import reset_password

        return reset_password()

    lock = acquire_lock(data_dir)
    if lock is None:
        previous = read_instance(data_dir)
        previous_port = int(previous.get("port") or 0)
        if previous_port and is_collectabase(previous_port):
            url = previous.get("url") or f"http://127.0.0.1:{previous_port}/"
            logger().info("Already running at %s", url)
            if not args.no_browser:
                webbrowser.open(url)
            return 0
        # Stale lock from a crashed or closed instance: wait briefly, then take over.
        time.sleep(1.5)
        try:
            (data_dir / LOCK_FILE).unlink()
        except OSError:
            pass
        lock = acquire_lock(data_dir)
        if lock is None:
            logger().error("Another Collectabase instance is starting in %s", data_dir)
            return 1

    port = pick_port(args.port)
    write_instance(data_dir, port, database)
    url = f"http://127.0.0.1:{port}/"
    logger().info("Preparing %s in %s", DESKTOP_APP_NAME, data_dir)

    from backend.database import init_db

    init_db()

    import uvicorn

    from backend.main import app
    from backend.services import desktop_control

    if not args.no_browser:
        threading.Thread(target=open_when_ready, args=(port,), daemon=True).start()
        start_tray(port)

    logger().info("Starting %s at %s", DESKTOP_APP_NAME, url)
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_config=None, access_log=False)
    server = uvicorn.Server(config)
    server_thread = threading.Thread(target=server.run, name="collectabase-server")
    server_thread.start()

    while server_thread.is_alive():
        if desktop_control.stop_event.wait(0.5):
            break

    if not server_thread.is_alive():
        logger().error("Server exited unexpectedly; see collectabase.log")
        release_lock(lock)
        return 1

    logger().info("Stopping %s", DESKTOP_APP_NAME)
    server.should_exit = True
    server_thread.join(timeout=15)
    release_lock(lock)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
