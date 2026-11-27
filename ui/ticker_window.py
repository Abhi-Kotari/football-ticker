import math
import queue
import random
import threading
import time
import tkinter as tk
from typing import Optional, Callable, Dict, Any, List

from models.game_state import GameSummary, Team, Play
from ui.field_canvas import FootballFieldCanvas
from api.espn_client import fetch_game_detail, fetch_scoreboard

class FootballTickerOverlay(tk.Toplevel):
    """
    Sleek, frameless, translucent floating HUD ticker overlay for football games.
    Floats on top of all windows at bottom/top of screen.
    Includes live scoreboard, mini football field with ball position,
    and automatic play animation engine.
    """

    def __init__(self, master=None, initial_game: Optional[GameSummary] = None, on_request_change_game: Optional[Callable[[], None]] = None):
        super().__init__(master)
        self.game = initial_game
        self.on_request_change_game = on_request_change_game
        
        # Window attributes
        self.overrideredirect(True)      # Frameless
        self.attributes("-topmost", True) # Always on top
        # Note: Do NOT set -alpha on macOS Tk 8.5 because Cocoa ignores Canvas/Label drawing under alpha!

        self.configure(bg="#090d16")

        # Dimensions
        self.ticker_width = 880
        self.ticker_height = 142
        self.dock_position = "bottom"  # 'bottom', 'top', 'floating'
        self.minsize(self.ticker_width, self.ticker_height)
        self.maxsize(self.ticker_width, self.ticker_height)
        self.resizable(False, False)

        # Dragging support
        self._drag_start_x = 0
        self._drag_start_y = 0

        # Polling thread
        self.polling_active = True
        self.last_seen_play_id: Optional[str] = None
        self.last_home_score = self.game.home_team.score if self.game else 0
        self.last_away_score = self.game.away_team.score if self.game else 0

        # Build UI
        self._build_ui()
        self._apply_dock_position()

        # Bind dragging on root window and header
        self.bind("<ButtonPress-1>", self._start_drag)
        self.bind("<B1-Motion>", self._on_drag)

        # Right-click context menu (Button-2 and Button-3 for macOS)
        self.bind("<Button-2>", self._show_context_menu)
        self.bind("<Button-3>", self._show_context_menu)
        self.container.bind("<Button-2>", self._show_context_menu)
        self.container.bind("<Button-3>", self._show_context_menu)

        # Double click matchup to open game selector
        self.header_frame.bind("<Double-Button-1>", lambda e: self._on_switch_clicked())
        self.center_frame.bind("<Double-Button-1>", lambda e: self._on_switch_clicked())
        self.clock_lbl.bind("<Double-Button-1>", lambda e: self._on_switch_clicked())
        self.situation_lbl.bind("<Double-Button-1>", lambda e: self._on_switch_clicked())

        self.poll_queue = queue.Queue()

        # Start live polling thread if real game
        if self.game and self.game.id != "demo_game":
            self.poll_thread = threading.Thread(target=self._live_poll_loop, daemon=True)
            self.poll_thread.start()
            self.after(500, self._check_poll_queue)

    def _apply_dock_position(self):
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        
        x = (screen_w - self.ticker_width) // 2
        
        if self.dock_position == "bottom":
            # Leave space above macOS Dock (~40px)
            y = screen_h - self.ticker_height - 35
        elif self.dock_position == "top":
            # Leave space below macOS Menu bar (~35px)
            y = 35
        else:
            # Floating / center-ish
            y = (screen_h - self.ticker_height) // 2

        self.geometry(f"{self.ticker_width}x{self.ticker_height}+{x}+{y}")
        self.lift()

    def _start_drag(self, event):
        self._drag_start_x = event.x
        self._drag_start_y = event.y

    def _on_drag(self, event):
        deltax = event.x - self._drag_start_x
        deltay = event.y - self._drag_start_y
        new_x = self.winfo_x() + deltax
        new_y = self.winfo_y() + deltay
        # Always maintain fixed ticker dimensions during drag!
        self.geometry(f"{self.ticker_width}x{self.ticker_height}+{new_x}+{new_y}")
        self.dock_position = "floating"

    def _toggle_dock(self):
        if self.dock_position == "bottom":
            self.dock_position = "top"
            self.btn_dock.configure(text="⬇️ Bottom")
        elif self.dock_position == "top":
            self.dock_position = "bottom"
            self.btn_dock.configure(text="⬆️ Top")
        else:
            self.dock_position = "bottom"
            self.btn_dock.configure(text="⬆️ Top")
        self._apply_dock_position()

    def _build_ui(self):
        # Main outer container with thin border
        self.container = tk.Frame(self, bg="#090d16", highlightthickness=1, highlightbackground="#334155")
        self.container.pack(fill="both", expand=True)

        # ----------------- 1. TOP HEADER / SCOREBOARD BAR -----------------
        self.header_frame = tk.Frame(self.container, bg="#0f172a", height=38)
        self.header_frame.pack(fill="x", side="top", padx=1, pady=1)

        # Left: Away Team Box
        self.away_frame = tk.Frame(self.header_frame, bg="#0f172a")
        self.away_frame.pack(side="left", padx=10, pady=4)

        self.away_color_bar = tk.Label(self.away_frame, text="", bg="#991b1b", width=1, height=1)
        self.away_color_bar.pack(side="left", fill="y", padx=(0, 6))

        self.away_rank_lbl = tk.Label(self.away_frame, text="", bg="#0f172a", fg="#94a3b8", font=("Helvetica", 9, "bold"))
        self.away_rank_lbl.pack(side="left")

        self.away_name_lbl = tk.Label(self.away_frame, text="AWAY", bg="#0f172a", fg="#f8fafc", font=("Helvetica", 11, "bold"))
        self.away_name_lbl.pack(side="left", padx=3)

        self.away_timeouts_lbl = tk.Label(self.away_frame, text="●●●", bg="#0f172a", fg="#f59e0b", font=("Helvetica", 7))
        self.away_timeouts_lbl.pack(side="left", padx=4)

        self.away_score_lbl = tk.Label(self.away_frame, text="0", bg="#0f172a", fg="#38bdf8", font=("Helvetica", 15, "bold"))
        self.away_score_lbl.pack(side="left", padx=6)

        # Center: Game Status & Situation
        self.center_frame = tk.Frame(self.header_frame, bg="#0f172a")
        self.center_frame.pack(side="left", expand=True)

        self.clock_lbl = tk.Label(self.center_frame, text="🔴 LIVE  Q1 15:00", bg="#0f172a", fg="#f87171", font=("Helvetica", 9, "bold"))
        self.clock_lbl.pack(side="top")

        self.situation_lbl = tk.Label(self.center_frame, text="1st & 10 at 50", bg="#0f172a", fg="#facc15", font=("Helvetica", 9, "bold"))
        self.situation_lbl.pack(side="top")

        # Right: Home Team Box
        self.home_frame = tk.Frame(self.header_frame, bg="#0f172a")
        self.home_frame.pack(side="left", padx=10, pady=4)

        self.home_score_lbl = tk.Label(self.home_frame, text="0", bg="#0f172a", fg="#38bdf8", font=("Helvetica", 15, "bold"))
        self.home_score_lbl.pack(side="left", padx=6)

        self.home_timeouts_lbl = tk.Label(self.home_frame, text="●●●", bg="#0f172a", fg="#f59e0b", font=("Helvetica", 7))
        self.home_timeouts_lbl.pack(side="left", padx=4)

        self.home_rank_lbl = tk.Label(self.home_frame, text="", bg="#0f172a", fg="#94a3b8", font=("Helvetica", 9, "bold"))
        self.home_rank_lbl.pack(side="left")

        self.home_name_lbl = tk.Label(self.home_frame, text="HOME", bg="#0f172a", fg="#f8fafc", font=("Helvetica", 11, "bold"))
        self.home_name_lbl.pack(side="left", padx=3)

        self.home_color_bar = tk.Label(self.home_frame, text="", bg="#1e3a8a", width=1, height=1)
        self.home_color_bar.pack(side="left", fill="y", padx=(6, 0))

        # Actions / Controls Bar (Right edge)
        self.ctrl_frame = tk.Frame(self.header_frame, bg="#0f172a")
        self.ctrl_frame.pack(side="right", padx=8)

        # Switch / Choose Game button (Prominent)
        btn_switch = tk.Button(
            self.ctrl_frame, text="🏈 Change Game", bg="#0284c7", fg="#ffffff",
            activebackground="#0369a1", activeforeground="#ffffff",
            relief="flat", padx=8, pady=3, font=("Helvetica", 9, "bold"),
            cursor="hand2", command=self._on_switch_clicked
        )
        btn_switch.pack(side="left", padx=4)

        # Replay Animation button
        btn_replay = tk.Button(
            self.ctrl_frame, text="⚡ Replay", bg="#1e293b", fg="#facc15",
            activebackground="#334155", activeforeground="#ffffff",
            relief="flat", padx=6, pady=3, font=("Helvetica", 8, "bold"),
            cursor="hand2", command=self._on_replay_clicked
        )
        btn_replay.pack(side="left", padx=2)

        # Demo Play button
        btn_demo = tk.Button(
            self.ctrl_frame, text="🎮 Test Play", bg="#1e293b", fg="#a78bfa",
            activebackground="#334155", activeforeground="#ffffff",
            relief="flat", padx=6, pady=3, font=("Helvetica", 8),
            cursor="hand2", command=self._simulate_test_play
        )
        btn_demo.pack(side="left", padx=2)

        # Dock Toggle button
        self.btn_dock = tk.Button(
            self.ctrl_frame, text="⬆️ Top", bg="#1e293b", fg="#94a3b8",
            activebackground="#334155", activeforeground="#ffffff",
            relief="flat", padx=5, pady=3, font=("Helvetica", 8),
            cursor="hand2", command=self._toggle_dock
        )
        self.btn_dock.pack(side="left", padx=2)

        # Close button
        btn_close = tk.Button(
            self.ctrl_frame, text="✕", bg="#1e293b", fg="#ef4444",
            activebackground="#dc2626", activeforeground="#ffffff",
            relief="flat", padx=6, pady=3, font=("Helvetica", 8, "bold"),
            cursor="hand2", command=self._on_close_clicked
        )
        btn_close.pack(side="left", padx=2)

        # ----------------- 2. FOOTBALL FIELD CANVAS -----------------
        self.field = FootballFieldCanvas(self.container, width=self.ticker_width - 16, height=52, bg="#090d16")
        self.field.pack(fill="x", padx=8, pady=(2, 1))

        # ----------------- 3. PLAY DESCRIPTION TICKER -----------------
        self.play_frame = tk.Frame(self.container, bg="#090d16", height=24)
        self.play_frame.pack(fill="x", side="bottom", padx=10, pady=(0, 4))

        self.play_tag_lbl = tk.Label(
            self.play_frame, text="LAST PLAY", bg="#2563eb", fg="#ffffff",
            font=("Helvetica", 7, "bold"), padx=4, pady=1
        )
        self.play_tag_lbl.pack(side="left", padx=(0, 6))

        self.play_text_lbl = tk.Label(
            self.play_frame, text="Waiting for kickoff...", bg="#090d16", fg="#cbd5e1",
            font=("Helvetica", 8), anchor="w"
        )
        self.play_text_lbl.pack(side="left", fill="x", expand=True)

        if self.game:
            self.update_display(self.game)

    def update_display(self, game: GameSummary):
        self.game = game

        # Score changes flash
        if game.home_team.score != self.last_home_score:
            self._flash_score(self.home_score_lbl)
            self.last_home_score = game.home_team.score
        if game.away_team.score != self.last_away_score:
            self._flash_score(self.away_score_lbl)
            self.last_away_score = game.away_team.score

        # Away team info
        self.away_name_lbl.configure(text=game.away_team.abbreviation or game.away_team.short_name)
        self.away_score_lbl.configure(text=str(game.away_team.score))
        self.away_color_bar.configure(bg=game.away_team.color)
        if game.away_team.rank and game.away_team.rank <= 25:
            self.away_rank_lbl.configure(text=f"#{game.away_team.rank}")
        else:
            self.away_rank_lbl.configure(text="")
        
        # Home team info
        self.home_name_lbl.configure(text=game.home_team.abbreviation or game.home_team.short_name)
        self.home_score_lbl.configure(text=str(game.home_team.score))
        self.home_color_bar.configure(bg=game.home_team.color)
        if game.home_team.rank and game.home_team.rank <= 25:
            self.home_rank_lbl.configure(text=f"#{game.home_team.rank}")
        else:
            self.home_rank_lbl.configure(text="")

        # Timeouts remaining
        a_dots = "●" * game.away_team.timeouts + "○" * (3 - game.away_team.timeouts)
        h_dots = "●" * game.home_team.timeouts + "○" * (3 - game.home_team.timeouts)
        self.away_timeouts_lbl.configure(text=a_dots)
        self.home_timeouts_lbl.configure(text=h_dots)

        # Status & Situation
        if game.is_live:
            self.clock_lbl.configure(text=f"🔴 LIVE  {game.status_detail}", fg="#f87171")
        elif game.is_final:
            self.clock_lbl.configure(text=f"🏁 FINAL", fg="#94a3b8")
        else:
            self.clock_lbl.configure(text=f"⏰ {game.status_detail}", fg="#fbbf24")

        sit_str = game.down_distance_text if game.down_distance_text else ""
        if game.is_red_zone:
            sit_str += "  [RED ZONE]"
            self.situation_lbl.configure(text=sit_str, fg="#ef4444")
        else:
            self.situation_lbl.configure(text=sit_str or "Game in progress", fg="#facc15")

        # Update Play text
        if game.last_play:
            p = game.last_play
            tag = p.highlight_tag or p.play_type or "PLAY"
            self.play_tag_lbl.configure(text=tag)
            
            # Badge color
            if "TOUCHDOWN" in tag:
                self.play_tag_lbl.configure(bg="#dc2626")
            elif "TURNOVER" in tag or "INTERCEPTION" in tag:
                self.play_tag_lbl.configure(bg="#b91c1c")
            elif "1ST DOWN" in tag:
                self.play_tag_lbl.configure(bg="#ca8a04")
            elif "FIELD GOAL" in tag:
                self.play_tag_lbl.configure(bg="#16a34a")
            else:
                self.play_tag_lbl.configure(bg="#2563eb")

            self.play_text_lbl.configure(text=p.text)
        else:
            self.play_tag_lbl.configure(text="STATUS", bg="#475569")
            self.play_text_lbl.configure(text=game.status_detail or "Awaiting play")

        # Update field graphic and trigger animation if new
        self.field.update_game(game, animate_if_new=True)

    def _flash_score(self, lbl: tk.Label):
        lbl.configure(fg="#facc15")
        self.after(500, lambda: lbl.configure(fg="#ffffff"))
        self.after(1000, lambda: lbl.configure(fg="#38bdf8"))

    def _show_context_menu(self, event):
        menu = tk.Menu(self, tearoff=0, bg="#1e293b", fg="#f8fafc", activebackground="#2563eb", activeforeground="#ffffff")
        menu.add_command(label="🏈 Choose / Switch Game...", font=("Helvetica", 10, "bold"), command=self._on_switch_clicked)
        menu.add_command(label="⚡ Replay Play Animation", command=self._on_replay_clicked)
        menu.add_command(label="🎮 Test / Simulate Play", command=self._simulate_test_play)
        menu.add_separator()
        menu.add_command(label="⬆️ Move to Top" if self.dock_position != "top" else "⬇️ Move to Bottom", command=self._toggle_dock)
        menu.add_separator()
        menu.add_command(label="✕ Close Ticker", command=self._on_close_clicked)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _on_switch_clicked(self):
        if self.on_request_change_game:
            self.on_request_change_game()

    def _on_replay_clicked(self):
        if self.game and self.game.last_play:
            self.field.trigger_play_animation(self.game.last_play)
        else:
            self._simulate_test_play()

    def _simulate_test_play(self):
        """Generates exciting simulated plays to test the animation engine on demand."""
        if not self.game:
            return

        sample_plays = [
            Play(
                id=f"test_{random.randint(1000, 9999)}",
                text=f"Shotgun pass complete deep middle to wide receiver caught at the 25 for a 42-yard gain! 1ST DOWN!",
                play_type="Pass",
                start_yard=30,
                end_yard=72,
                stat_yards=42,
                period=4,
                clock="2:30",
                is_scoring=False,
                highlight_tag="1ST DOWN"
            ),
            Play(
                id=f"test_{random.randint(1000, 9999)}",
                text=f"TOUCHDOWN! Running back powers through the middle for a 12-yard score! 🏈",
                play_type="Rush",
                start_yard=88,
                end_yard=100,
                stat_yards=12,
                period=4,
                clock="1:45",
                is_scoring=True,
                score_value=6,
                highlight_tag="TOUCHDOWN"
            ),
            Play(
                id=f"test_{random.randint(1000, 9999)}",
                text=f"INTERCEPTED! Pass picked off at the 15-yard line and returned for 20 yards!",
                play_type="Interception",
                start_yard=85,
                end_yard=65,
                stat_yards=-20,
                period=3,
                clock="5:12",
                is_scoring=False,
                highlight_tag="INTERCEPTION"
            ),
            Play(
                id=f"test_{random.randint(1000, 9999)}",
                text=f"SACK! Quarterback sacked for a loss of 8 yards by defensive end!",
                play_type="Sack",
                start_yard=50,
                end_yard=42,
                stat_yards=-8,
                period=2,
                clock="8:00",
                is_scoring=False,
                highlight_tag="SACK"
            ),
            Play(
                id=f"test_{random.randint(1000, 9999)}",
                text=f"FIELD GOAL! 48-yard field goal attempt is GOOD!",
                play_type="Field Goal",
                start_yard=31,
                end_yard=100,
                stat_yards=48,
                period=2,
                clock="0:03",
                is_scoring=True,
                score_value=3,
                highlight_tag="FIELD GOAL GOOD"
            )
        ]

        test_p = random.choice(sample_plays)
        self.game.last_play = test_p
        
        # If TD or FG, add score to home team for fun
        if test_p.is_scoring:
            self.game.home_team.score += test_p.score_value
        
        self.update_display(self.game)
        self.field.trigger_play_animation(test_p, force_start_yard=test_p.start_yard, force_end_yard=test_p.end_yard)

    def _live_poll_loop(self):
        """Background thread polling ESPN API every 8-12 seconds for updates."""
        while self.polling_active:
            try:
                time.sleep(10)
                if not self.polling_active or not self.game:
                    break
                
                # Fetch fresh game data
                detail = fetch_game_detail(self.game.id, self.game.sport)
                if detail:
                    summary, plays = detail
                    # Safely enqueue to thread-safe queue
                    self.poll_queue.put(summary)
            except Exception as e:
                time.sleep(5)

    def _check_poll_queue(self):
        """Thread-safe queue receiver running strictly on main thread."""
        try:
            while not self.poll_queue.empty():
                summary = self.poll_queue.get_nowait()
                self.update_display(summary)
        except Exception:
            pass
        if self.polling_active:
            self.after(500, self._check_poll_queue)

    def _on_close_clicked(self):
        self.polling_active = False
        self.destroy()
        if self.master:
            self.master.destroy()
