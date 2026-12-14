"""Entry point for the packaged app and for development.

Reads host/port from config.json, opens the browser once uvicorn is up, and
runs the FastAPI app. If the port is already serving, it just opens the browser
(a second double-click should not start a second server).
"""
import os
import socket
import sys
import threading
import time
import webbrowser

import uvicorn

from app.config import HOST, PORT
from app.main import app

_url = f"http://{HOST}:{PORT}/"


def _serving(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.4)
        return sock.connect_ex((host, port)) == 0


def _open_when_ready(host: str, port: int, delay: float = 0.4, budget: float = 8.0):
    waited = 0.0
    while waited < budget:
        if _serving(host, port):
            webbrowser.open(_url)
            return
        time.sleep(delay)
        waited += delay
    webbrowser.open(_url)


def main() -> int:
    if _serving(HOST, PORT):
        print(f"Уже запущено на {HOST}:{PORT} — открываю браузер.")
        webbrowser.open(_url)
        return 0
    threading.Thread(target=_open_when_ready, args=(HOST, PORT), daemon=True).start()
    uvicorn.run(app, host=HOST, port=PORT, log_level="info")
    return 0


if __name__ == "__main__":
    sys.exit(main())
