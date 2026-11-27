#!/usr/bin/env python3
"""
Gridiron Live Football Ticker Overlay
====================================
Main launcher that starts the backend HTTP server and opens the sleek
Gridiron Live HUD window in Chrome app mode.

Usage:
    python3 app.py
"""

import os
import sys
import time
import socket
import urllib.request
import subprocess
import webbrowser
import signal

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

PORT = 8765
URL = f"http://127.0.0.1:{PORT}"
NATIVE_BIN = os.path.join(BASE_DIR, "bin", "GridironHUD")
CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def is_port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


def wait_for_server(url: str, timeout: float = 10.0) -> bool:
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(f"{url}/api/health", timeout=1.0) as res:
                if res.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(0.15)
    return False


def get_screen_bounds():
    try:
        cmd = "osascript -e 'tell application \"Finder\" to bounds of window of desktop'"
        out = subprocess.check_output(cmd, shell=True).decode("utf-8").strip()
        parts = [int(p.strip()) for p in out.split(",") if p.strip()]
        if len(parts) == 4:
            return parts[2] - parts[0], parts[3] - parts[1]
    except Exception:
        pass
    return 1440, 900


def main():
    # Remove old port file if any
    port_file = "/tmp/gridiron_port.txt"
    if os.path.exists(port_file):
        try: os.remove(port_file)
        except Exception: pass

    # Start backend server
    server_script = os.path.join(BASE_DIR, "server.py")
    server_proc = subprocess.Popen(
        [sys.executable, server_script],
        cwd=BASE_DIR,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    # Wait for server to write active port
    active_port = 8766
    for _ in range(30):
        if os.path.exists(port_file):
            try:
                with open(port_file, "r") as f:
                    txt = f.read().strip()
                    if txt.isdigit():
                        active_port = int(txt)
                        break
            except Exception:
                pass
        time.sleep(0.1)

    url = f"http://127.0.0.1:{active_port}"
    print(f"Waiting for Gridiron server on {url}...")
    if not wait_for_server(url):
        print("Error: Gridiron server failed to start.")
        sys.exit(1)

    print(f"Server ready at {url}")

    # Determine initial picker window placement (centered)
    sw, sh = get_screen_bounds()
    init_w, init_h = 920, 540
    init_x = max(20, (sw - init_w) // 2)
    init_y = max(40, (sh - init_h) // 2)

    # Launch in ultra-fast Chrome App mode
    ui_proc = None
    if os.path.exists(CHROME_PATH):
        user_data = "/tmp/gridiron_hud_chrome"
        cmd = [
            CHROME_PATH,
            f"--app={url}",
            f"--user-data-dir={user_data}",
            f"--window-size={init_w},{init_h}",
            f"--window-position={init_x},{init_y}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-extensions",
            "--disable-sync",
            "--disable-background-networking",
            "--disable-component-update",
            "--disable-domain-reliability"
        ]
        print("Launching Gridiron Live in high-speed Chrome App mode...")
        ui_proc = subprocess.Popen(cmd)
        try:
            subprocess.run(["osascript", "-e", 'tell application "Google Chrome" to activate'], capture_output=True, timeout=1.0)
        except Exception:
            pass
    else:
        print("Launching in default web browser...")
        webbrowser.open(url)

    try:
        if ui_proc:
            ui_proc.wait()
        else:
            server_proc.wait()
    except KeyboardInterrupt:
        pass
    finally:
        print("Shutting down Gridiron Live...")
        if ui_proc and ui_proc.poll() is None:
            ui_proc.terminate()
        if server_proc.poll() is None:
            server_proc.terminate()


if __name__ == "__main__":
    main()
