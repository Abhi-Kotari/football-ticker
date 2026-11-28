#!/usr/bin/env python3
"""
Gridiron Live - Local HTTP Backend & Window Manager
===================================================
Serves the web HUD and provides REST APIs for live ESPN football data,
window resizing, and screen docking.
"""

import os
import sys
import json
import time
import urllib.parse
import subprocess
from dataclasses import asdict
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn
import threading

# Add parent directory to path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from api.espn_client import fetch_all_games, fetch_game_detail

PORT = 8765
HOST = "127.0.0.1"

# In-memory cache for game scoreboard
_cache_lock = threading.Lock()
_games_cache = None
_last_games_fetch = 0.0
CACHE_TTL = 8.0  # seconds

# Screen and dock state
_current_dock = "bottom"  # "top" or "bottom"


def get_screen_bounds():
    """Queries display resolution via macOS AppleScript."""
    try:
        cmd = "osascript -e 'tell application \"Finder\" to bounds of window of desktop'"
        out = subprocess.check_output(cmd, shell=True).decode("utf-8").strip()
        parts = [int(p.strip()) for p in out.split(",") if p.strip()]
        if len(parts) == 4:
            sw = parts[2] - parts[0]
            sh = parts[3] - parts[1]
            return sw, sh
    except Exception:
        pass
    return 1440, 900


def set_window_bounds(mode: str, dock_pos: str = None):
    """
    Resizes and repositions the Gridiron Chrome window via AppleScript.
    mode: 'picker' (startup dialog) or 'ticker' (floating bottom/top HUD)
    """
    global _current_dock
    if dock_pos:
        _current_dock = dock_pos

    sw, sh = get_screen_bounds()

    if mode == "picker":
        w, h = 920, 540
        x = (sw - w) // 2
        y = max(35, (sh - h) // 2)
    else:  # ticker
        w, h = 960, 230
        x = (sw - w) // 2
        if _current_dock == "top":
            y = 35
        else:  # bottom
            # macOS Dock height is typically ~70-75px; place directly above it
            y = max(35, sh - h - 75)

    script = f'''
    tell application "Google Chrome"
        repeat with w in windows
            if name of w contains "Gridiron" then
                set bounds of w to {{{x}, {y}, {x + w}, {y + h}}}
                return
            end if
        end repeat
    end tell
    '''
    try:
        subprocess.run(["osascript", "-e", script], capture_output=True, timeout=2.0)
    except Exception:
        pass


def serialize_game(g):
    """Serializes a GameSummary dataclass to a JSON-ready dictionary."""
    d = asdict(g)
    abs_pos = g.absolute_field_position()
    if (g.is_play_in_progress or abs_pos == 50.0) and g.prev_play_end_yard is not None:
        abs_pos = g.prev_play_end_yard
    d["absolute_field_position"] = abs_pos
    d["is_live"] = g.is_live
    d["is_final"] = g.is_final
    d["is_upcoming"] = g.is_upcoming
    return d


DISK_CACHE_PATH = "/tmp/gridiron_games_cache.json"
_is_fetching = False

def _fetch_in_background():
    global _games_cache, _last_games_fetch, _is_fetching
    if _is_fetching:
        return
    _is_fetching = True
    try:
        data = fetch_all_games()
        result = {
            "all": [serialize_game(g) for g in data["all"]],
            "live": [serialize_game(g) for g in data["live"]],
            "nfl": [serialize_game(g) for g in data["nfl"]],
            "fbs": [serialize_game(g) for g in data["fbs"]]
        }
        with _cache_lock:
            _games_cache = result
            _last_games_fetch = time.time()
        try:
            with open(DISK_CACHE_PATH, "w") as f:
                json.dump(result, f)
        except Exception:
            pass
    except Exception as e:
        pass
    finally:
        _is_fetching = False

def get_cached_games():
    global _games_cache, _last_games_fetch
    now = time.time()

    # Load from disk if memory cache is empty
    if _games_cache is None and os.path.exists(DISK_CACHE_PATH):
        try:
            with open(DISK_CACHE_PATH, "r") as f:
                _games_cache = json.load(f)
                _last_games_fetch = now - (CACHE_TTL / 2)
        except Exception:
            pass

    # If cache exists and is expired, trigger background refresh without blocking
    if _games_cache:
        if now - _last_games_fetch >= CACHE_TTL:
            threading.Thread(target=_fetch_in_background, daemon=True).start()
        return _games_cache

    # First run without cache: fetch synchronously once
    _fetch_in_background()
    return _games_cache or {"all": [], "live": [], "nfl": [], "fbs": []}


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True


class GridironHTTPHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Suppress noisy HTTP request logging
        return

    def send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        # 0. Fast Health Check
        if path == "/api/health" or path == "/health":
            self.send_json({"ok": True, "status": "healthy"})
            return

        # 1. Main HTML HUD
        if path == "/" or path == "/index.html":
            html_file = os.path.join(BASE_DIR, "web", "index.html")
            if os.path.exists(html_file):
                with open(html_file, "rb") as f:
                    content = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
            else:
                self.send_error(404, "index.html not found")
            return

        # 2. All Games (Scoreboard)
        if path == "/api/games":
            games_dict = get_cached_games()
            self.send_json(games_dict)
            return

        # 3. Game Detail / Play-by-play
        if path.startswith("/api/game/"):
            game_id = path.replace("/api/game/", "").strip()
            sport = query.get("sport", ["nfl"])[0]
            res = fetch_game_detail(game_id, sport)
            if res:
                g, plays = res
                self.send_json({
                    "game": serialize_game(g),
                    "plays": [asdict(p) for p in plays]
                })
            else:
                self.send_json({"error": "Game not found"}, status=404)
            return

        # 4. Mode toggle (picker <-> ticker)
        if path == "/api/mode":
            mode = query.get("mode", ["picker"])[0]
            threading.Thread(target=set_window_bounds, args=(mode,), daemon=True).start()
            self.send_json({"ok": True, "mode": mode})
            return

        # 5. Dock position toggle (top <-> bottom)
        if path == "/api/dock":
            pos = query.get("pos", ["bottom"])[0]
            threading.Thread(target=set_window_bounds, args=("ticker", pos), daemon=True).start()
            self.send_json({"ok": True, "dock": pos})
            return

        # 6. Close App
        if path == "/api/close":
            self.send_json({"ok": True})
            def shutdown():
                time.sleep(0.5)
                os._exit(0)
            threading.Thread(target=shutdown, daemon=True).start()
            return

        # 7. Minimize Window (Yellow Traffic Light)
        if path == "/api/minimize":
            def do_min():
                script = '''
                tell application "Google Chrome"
                    repeat with w in windows
                        if name of w contains "Gridiron" then
                            set miniaturized of w to true
                            return
                        end if
                    end repeat
                end tell
                '''
                try:
                    subprocess.run(["osascript", "-e", script], capture_output=True, timeout=1.0)
                except Exception:
                    pass
            threading.Thread(target=do_min, daemon=True).start()
            self.send_json({"ok": True})
            return

        # Fallback 404
        self.send_error(404, "Not Found")


def find_available_port(start_port=8765):
    import socket
    for p in range(start_port, start_port + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex((HOST, p)) != 0:
                return p
    return start_port

def run_server(port=None):
    if port is None:
        if len(sys.argv) > 1 and sys.argv[1].isdigit():
            port = int(sys.argv[1])
        else:
            port = find_available_port(8765)
    
    server = ThreadedHTTPServer((HOST, port), GridironHTTPHandler)
    with open("/tmp/gridiron_port.txt", "w") as f:
        f.write(str(port))
    print(f"GRIDIRON_PORT:{port}", flush=True)
    print(f"Starting Gridiron Live server on http://{HOST}:{port}", flush=True)
    # Start pre-fetching games in background immediately so first UI load is instant
    threading.Thread(target=_fetch_in_background, daemon=True).start()
    server.serve_forever()


if __name__ == "__main__":
    run_server()
