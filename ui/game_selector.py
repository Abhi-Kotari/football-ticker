import queue
import threading
import tkinter as tk
from typing import List, Optional, Callable, Dict, Any

from models.game_state import GameSummary, Team, Play
from api.espn_client import fetch_all_games

class GameSelectorDialog(tk.Toplevel):
    """
    Rock-solid macOS game selection dialog.
    Uses standard Tk Listbox with formatted monospace columns and a live preview card.
    100% immune to Tk 8.5 theme and layer-backed rendering bugs on macOS.
    """

    def __init__(self, parent=None, on_game_selected: Optional[Callable[[GameSummary], None]] = None):
        super().__init__(parent)
        self.title("🏈 Gridiron Live - Select Football Game")
        self.geometry("880x580")
        self.minsize(800, 500)
        self.configure(bg="#0f172a")
        self.on_game_selected = on_game_selected

        # Center on screen
        self.update_idletasks()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = max(20, (sw - 880) // 2)
        y = max(40, (sh - 580) // 2)
        self.geometry(f"880x580+{x}+{y}")

        self.data_queue = queue.Queue()
        self.all_games_data: Dict[str, List[GameSummary]] = {
            "all": [], "live": [], "upcoming": [], "final": [], "nfl": [], "fbs": []
        }
        self.current_tab = "all"
        self.filtered_games: List[GameSummary] = []
        self.selected_game: Optional[GameSummary] = None

        self._build_ui()
        self._start_async_load()

    def _build_ui(self):
        # 1. Header Banner
        header = tk.Frame(self, bg="#0f172a")
        header.pack(fill="x", side="top", padx=18, pady=(12, 6))

        title_frame = tk.Frame(header, bg="#0f172a")
        title_frame.pack(side="left")

        tk.Label(
            title_frame, text="🏈 SELECT A FOOTBALL GAME",
            fg="#f8fafc", bg="#0f172a", font=("Helvetica", 15, "bold")
        ).pack(anchor="w")

        tk.Label(
            title_frame, text="Real-time scores & field position across NFL & NCAA College Football (FBS)",
            fg="#94a3b8", bg="#0f172a", font=("Helvetica", 9)
        ).pack(anchor="w")

        # Refresh button
        btn_refresh = tk.Button(
            header, text="🔄 Refresh Scores", bg="#1e293b", fg="#e2e8f0",
            relief="flat", padx=12, pady=4, font=("Helvetica", 10, "bold"),
            command=self._start_async_load
        )
        btn_refresh.pack(side="right", padx=4)

        # 2. Filter Tabs & Search Box
        ctrl_frame = tk.Frame(self, bg="#0f172a")
        ctrl_frame.pack(fill="x", padx=18, pady=6)

        self.tab_buttons = {}
        tabs = [
            ("all", "📋 All Games"),
            ("live", "🔴 Live Now"),
            ("nfl", "🛡️ NFL"),
            ("fbs", "🎓 College FBS")
        ]
        tabs_box = tk.Frame(ctrl_frame, bg="#0f172a")
        tabs_box.pack(side="left")

        for key, text in tabs:
            btn = tk.Button(
                tabs_box, text=text, bg="#1e293b", fg="#cbd5e1",
                relief="flat", padx=10, pady=4, font=("Helvetica", 9, "bold"),
                command=lambda k=key: self._set_tab(k)
            )
            btn.pack(side="left", padx=2)
            self.tab_buttons[key] = btn

        # Search bar
        search_box = tk.Frame(ctrl_frame, bg="#1e293b", padx=6, pady=2)
        search_box.pack(side="right")

        tk.Label(search_box, text="🔍", bg="#1e293b", fg="#94a3b8", font=("Helvetica", 10)).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace("w", lambda *args: self._filter_and_render())
        self.search_entry = tk.Entry(
            search_box, textvariable=self.search_var, bg="#1e293b", fg="#ffffff",
            insertbackground="#ffffff", relief="flat", width=22, font=("Helvetica", 10)
        )
        self.search_entry.pack(side="left", padx=4)

        # 3. Main Listbox Container with Scrollbar
        list_frame = tk.Frame(self, bg="#0f172a")
        list_frame.pack(fill="both", expand=True, padx=18, pady=4)

        scrollbar = tk.Scrollbar(list_frame, orient="vertical")
        scrollbar.pack(side="right", fill="y")

        self.listbox = tk.Listbox(
            list_frame,
            bg="#1e293b",
            fg="#f8fafc",
            selectbackground="#0284c7",
            selectforeground="#ffffff",
            font=("Menlo", 11),
            activestyle="none",
            relief="flat",
            highlightthickness=1,
            highlightbackground="#334155",
            yscrollcommand=scrollbar.set
        )
        scrollbar.config(command=self.listbox.yview)
        self.listbox.pack(side="left", fill="both", expand=True)

        self.listbox.bind("<<ListboxSelect>>", self._on_select)
        self.listbox.bind("<Double-Button-1>", lambda e: self._confirm_selection())
        self.listbox.bind("<Return>", lambda e: self._confirm_selection())

        # 4. Selected Game Preview Card
        self.preview_card = tk.Frame(self, bg="#162235", padx=14, pady=8, highlightthickness=1, highlightbackground="#334155")
        self.preview_card.pack(fill="x", padx=18, pady=(4, 6))

        top_prev = tk.Frame(self.preview_card, bg="#162235")
        top_prev.pack(fill="x")

        self.prev_matchup_lbl = tk.Label(
            top_prev, text="Select a game from the list above",
            fg="#f8fafc", bg="#162235", font=("Helvetica", 12, "bold")
        )
        self.prev_matchup_lbl.pack(side="left")

        self.prev_score_lbl = tk.Label(
            top_prev, text="",
            fg="#38bdf8", bg="#162235", font=("Helvetica", 13, "bold")
        )
        self.prev_score_lbl.pack(side="left", padx=16)

        self.prev_status_lbl = tk.Label(
            top_prev, text="",
            fg="#facc15", bg="#162235", font=("Helvetica", 10, "bold")
        )
        self.prev_status_lbl.pack(side="right")

        self.prev_sit_lbl = tk.Label(
            self.preview_card, text="",
            fg="#94a3b8", bg="#162235", font=("Helvetica", 9), anchor="w"
        )
        self.prev_sit_lbl.pack(fill="x", pady=(2, 0))

        # 5. Bottom Action Bar
        bottom_bar = tk.Frame(self, bg="#0f172a", height=50)
        bottom_bar.pack(fill="x", side="bottom", padx=18, pady=(2, 10))

        self.status_lbl = tk.Label(
            bottom_bar, text="⚡ Fetching real-time scores from ESPN...",
            bg="#0f172a", fg="#38bdf8", font=("Helvetica", 10)
        )
        self.status_lbl.pack(side="left", pady=8)

        # Demo Button
        btn_demo = tk.Button(
            bottom_bar, text="🎮 Try Demo Matchup", bg="#334155", fg="#f1f5f9",
            relief="flat", padx=14, pady=6, font=("Helvetica", 10),
            command=self._select_demo_game
        )
        btn_demo.pack(side="right", padx=6)

        # Launch Button
        self.btn_launch = tk.Button(
            bottom_bar, text="🚀 Watch Selected Game", bg="#2563eb", fg="#ffffff",
            relief="flat", padx=18, pady=6, font=("Helvetica", 10, "bold"),
            state="disabled", command=self._confirm_selection
        )
        self.btn_launch.pack(side="right", padx=6)

    def _set_tab(self, tab_key: str):
        self.current_tab = tab_key
        for k, btn in self.tab_buttons.items():
            if k == self.current_tab:
                btn.configure(bg="#2563eb", fg="#ffffff")
            else:
                btn.configure(bg="#1e293b", fg="#cbd5e1")
        self._filter_and_render()

    def _start_async_load(self):
        self.status_lbl.configure(text="⚡ Connecting to ESPN live feed...", fg="#38bdf8")

        def worker():
            try:
                data = fetch_all_games()
                self.data_queue.put(("success", data))
            except Exception as e:
                self.data_queue.put(("error", str(e)))

        threading.Thread(target=worker, daemon=True).start()
        self.after(50, self._check_data_queue)

    def _check_data_queue(self):
        try:
            msg_type, payload = self.data_queue.get_nowait()
            if msg_type == "success":
                self._on_data_loaded(payload)
            else:
                self.status_lbl.configure(text=f"Error loading: {payload}", fg="#ef4444")
        except queue.Empty:
            self.after(50, self._check_data_queue)

    def _on_data_loaded(self, data: Dict[str, List[GameSummary]]):
        self.all_games_data = data
        n_live = len(data["live"])
        n_nfl = len(data["nfl"])
        n_cfb = len(data["fbs"])
        n_all = len(data["all"])

        self.tab_buttons["all"].configure(text=f"📋 All ({n_all})")
        self.tab_buttons["live"].configure(text=f"🔴 Live Now ({n_live})")
        self.tab_buttons["nfl"].configure(text=f"🛡️ NFL ({n_nfl})")
        self.tab_buttons["fbs"].configure(text=f"🎓 College ({n_cfb})")

        self.status_lbl.configure(
            text=f"✓ Loaded {n_live} live, {len(data['upcoming'])} upcoming, {len(data['final'])} final games.",
            fg="#86efac"
        )
        self._set_tab(self.current_tab)

    def _filter_and_render(self):
        self.listbox.delete(0, "end")

        games_pool = self.all_games_data.get(self.current_tab, [])
        query = self.search_var.get().strip().lower()

        if query:
            self.filtered_games = [
                g for g in games_pool
                if query in g.name.lower() or query in g.home_team.name.lower() or query in g.away_team.name.lower() or query in g.home_team.abbreviation.lower() or query in g.away_team.abbreviation.lower()
            ]
        else:
            self.filtered_games = games_pool

        if not self.filtered_games:
            self.listbox.insert("end", "  No games match your current filter. Try 'All Games' or clear search.")
            self.btn_launch.configure(state="disabled")
            return

        for idx, g in enumerate(self.filtered_games):
            # Status icon
            if g.is_live:
                status_str = f"🔴 {g.status_detail:<18}"
            elif g.is_final:
                status_str = f"🏁 FINAL{'':<13}"
            else:
                status_str = f"⏰ {g.status_detail[:18]:<18}"

            league_str = f"[{'NFL' if g.sport=='nfl' else 'FBS':^3}]"

            # Teams & scores
            away_str = f"{g.away_team.display_name} ({g.away_team.score})"
            home_str = f"{g.home_team.display_name} ({g.home_team.score})"
            matchup_str = f"{away_str:>20} @ {home_str:<20}"

            tv_str = f"TV: {g.broadcast}" if g.broadcast else ""
            line = f" {status_str}  {league_str}  {matchup_str}   {tv_str}"
            self.listbox.insert("end", line)

        # Select first item by default
        self.listbox.selection_set(0)
        self.listbox.activate(0)
        self._update_preview(self.filtered_games[0])

    def _on_select(self, event):
        sel = self.listbox.curselection()
        if not sel or sel[0] >= len(self.filtered_games):
            return
        game = self.filtered_games[sel[0]]
        self._update_preview(game)

    def _update_preview(self, game: GameSummary):
        self.selected_game = game
        away_name = game.away_team.display_name
        home_name = game.home_team.display_name
        self.prev_matchup_lbl.configure(text=f"{away_name} @ {home_name}")
        self.prev_score_lbl.configure(text=f"{game.away_team.score} — {game.home_team.score}")

        if game.is_live:
            self.prev_status_lbl.configure(text=f"🔴 LIVE  {game.status_detail}", fg="#f87171")
        elif game.is_final:
            self.prev_status_lbl.configure(text="🏁 FINAL", fg="#94a3b8")
        else:
            self.prev_status_lbl.configure(text=f"⏰ {game.status_detail}", fg="#fbbf24")

        sit_parts = []
        if game.down_distance_text:
            sit_parts.append(f"⚡ {game.down_distance_text}")
        if game.broadcast:
            sit_parts.append(f"📺 {game.broadcast}")
        if game.venue:
            sit_parts.append(f"🏟️ {game.venue}")
        if game.last_play:
            sit_parts.append(f"Play: {game.last_play.text}")

        self.prev_sit_lbl.configure(text="  |  ".join(sit_parts) or "Scheduled Matchup")
        self.btn_launch.configure(
            state="normal",
            text=f"🚀 Watch: {game.away_team.abbreviation} @ {game.home_team.abbreviation}"
        )

    def _select_demo_game(self):
        home = Team(
            id="12", name="Kansas City Chiefs", short_name="Chiefs", abbreviation="KC",
            score=27, color="#e31837", alt_color="#ffb81c", record="9-1", rank=1, has_possession=True, timeouts=3
        )
        away = Team(
            id="33", name="Baltimore Ravens", short_name="Ravens", abbreviation="BAL",
            score=24, color="#241773", alt_color="#000000", record="8-2", rank=2, has_possession=False, timeouts=2
        )
        demo_play = Play(
            id="demo_999",
            text="(01:15) Shotgun #15 P.Mahomes pass complete deep right to #87 T.Kelce for 32 yards to the BAL 18, 1ST DOWN! ⚡",
            play_type="Pass Reception",
            start_yard=50,
            end_yard=18,
            stat_yards=32,
            period=4,
            clock="1:15",
            is_scoring=False,
            possession_team_id="12",
            highlight_tag="1ST DOWN"
        )
        self.selected_game = GameSummary(
            id="demo_game",
            sport="nfl",
            name="Baltimore Ravens at Kansas City Chiefs",
            short_name="BAL @ KC",
            status_state="in",
            status_detail="4th Qtr - 1:15",
            home_team=home,
            away_team=away,
            broadcast="NBC",
            period=4,
            clock="1:15",
            down=1,
            distance=10,
            yard_line=18,
            down_distance_text="1st & 10 at BAL 18",
            possession_text="BAL 18",
            possession_team_id="12",
            is_red_zone=True,
            home_timeouts=3,
            away_timeouts=2,
            last_play=demo_play,
            venue="GEHA Field at Arrowhead Stadium"
        )
        self._confirm_selection()

    def _confirm_selection(self):
        if not self.selected_game:
            return
        if self.on_game_selected:
            self.on_game_selected(self.selected_game)
        self.destroy()
