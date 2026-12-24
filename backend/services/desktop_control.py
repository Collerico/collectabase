"""Coordination between the desktop launcher and the shutdown endpoint."""

from __future__ import annotations

import threading

stop_event = threading.Event()


def request_shutdown() -> None:
    """Ask the launcher to stop Uvicorn gracefully."""
    stop_event.set()
