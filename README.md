# 🏈 Gridiron Live - Football Screen Ticker Overlay

A sleek, lightweight desktop HUD overlay for macOS that displays real-time scores, field position, and live play animations for **NFL** and **NCAA College Football (FBS)** games.

Designed to float unobtrusively on the bottom (or top) of your screen so you can glance at the score, see where the ball is on the field, and watch play animations as they happen.

---

## ✨ Features

- **Boot Game Selector**: Prompts you on launch to pick any active, upcoming, or recent NFL or College Football (FBS) game.
  - Filter tabs: `🔴 Live Now`, `🛡️ NFL`, `🎓 College (FBS)`, and `📋 All Games`.
  - Real-time search bar to find teams instantly (e.g., `Chiefs`, `UCLA`, `Alabama`, `Commanders`).
- **Always-on-Top Floating HUD**:
  - Floats above all open windows with smooth glassmorphic styling.
  - Snaps to **Bottom Dock** (just above macOS dock) or **Top Dock** (just below menu bar).
  - Can be **dragged anywhere** on screen by simply clicking and dragging.
- **Accurate Football Field Visualizer**:
  - Full 100-yard field + 10-yard endzones customized with each team's colors and abbreviations.
  - **Blue line**: Line of Scrimmage (LOS).
  - **Yellow line**: 1st Down marker (with yellow highlighted zone for yards to gain).
  - **Red Zone tint**: Highlights the defending 20-yard territory when in the red zone.
  - **Ball marker**: Shows exact ball placement with possession arrow pointing in drive direction.
- **Live Play Animations**:
  - Whenever a new play happens, the ball smoothly animates along its trajectory from start yard to end yard.
  - Celebration badges pop up:
    - 🏈 **TOUCHDOWN!** (with animated confetti)
    - ⚡ **1ST DOWN!**
    - 🎯 **FIELD GOAL GOOD!**
    - ⚠️ **TURNOVER / INTERCEPTION!**
    - 💥 **SACK!**
    - 🚀 **+XX YARDS!**
  - Score numbers flash with a golden glow whenever points change.
- **Interactive Controls (Built into the Ticker)**:
  - 🔄 **Switch**: Re-opens the game picker to switch games anytime without restarting.
  - ⚡ **Replay**: Replays the latest play animation on demand.
  - 🎮 **Test Play**: Simulates exciting plays (Touchdown, 42-yd pass, sack, interception) to test animations at any time (even during halftime or commercials).
  - ⬆️ / ⬇️ **Dock**: Quickly toggles between screen bottom and top.
  - ✕ **Close**: Exits the overlay.

---

## 🚀 Quick Start

### 🖥️ Desktop Shortcut
You can launch the app directly from your Desktop by double-clicking:
- **[Gridiron Live.app](file:///Users/akotari/Desktop/Gridiron%20Live.app)** — Native macOS application with custom football icon.
- Or **[Gridiron Live.command](file:///Users/akotari/Desktop/Gridiron%20Live.command)** — One-click terminal script.

### 💻 Command Line
Run directly from terminal:

```bash
cd /Users/akotari/football-ticker
./run.sh
```

Or using `python3`:

```bash
cd /Users/akotari/football-ticker
python3 app.py
```

### Launch Options

- **Top Dock by default**:
  ```bash
  python3 app.py --top
  ```
- **Instant Demo Mode** (simulated Chiefs vs Ravens matchup):
  ```bash
  python3 app.py --demo
  ```

---

## 📁 Project Structure

```
football-ticker/
├── app.py                  # Main application entry point & coordinator
├── run.sh                  # One-click startup script
├── models/
│   └── game_state.py       # Data structures: GameSummary, Team, Play
├── api/
│   └── espn_client.py      # Real-time ESPN API client (NFL & FBS scoreboard & summary)
├── ui/
│   ├── game_selector.py    # Startup modal game picker (Live/NFL/CFB tabs + search)
│   ├── ticker_window.py    # Floating frameless HUD overlay with auto-polling
│   └── field_canvas.py     # Custom football field vector renderer & animation engine
└── README.md               # Documentation & usage guide
```

---

## ⚙️ Requirements

- **macOS**
- **Python 3.9+** (uses Python's standard library and Tkinter; zero external pip dependencies required for instant startup!)
