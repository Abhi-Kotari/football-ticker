# Gridiron Live

A desktop screen overlay and live football ticker for macOS. Gridiron Live floats on top of your desktop to display real-time scores, field position, and play animations for NFL and NCAA College Football games.

Designed with Apple’s **Liquid Glass** aesthetic, native macOS vibrancy, and high-legibility typography.

---

## Features

### Scoreboard Overlay
* **Real-time game data**: Continuous live score, quarter, time remaining, and down-and-distance updates powered by ESPN.
* **Tabular typography**: Formatted with San Francisco tabular numerals to ensure numbers remain stable during live score updates.
* **Team branding & timeouts**: Team colors, rankings, and active timeout indicators.
* **Red Zone alerts**: Highlights critical scoring opportunities when teams reach the opponent’s 20-yard line.

### Interactive 100-Yard Field
* **Accurate field markings**: 100-yard turf with 5-yard stripes, hash marks, and custom team-branded endzones.
* **Dynamic lines**: High-contrast cyan line of scrimmage and golden first-down marker with shaded yards-to-gain corridor.
* **Previous play corridor**: Visualizes the previous play’s snap position, ball movement, and net yardage gain or loss.
* **Play in progress indicator**: Retains the last confirmed yard line during live plays and reviews, preventing the ball from jumping to midfield.

### Picture in Picture & Space Persistence
* **Picture in Picture mode**: Click **Float** to create a native macOS Picture in Picture window that stays visible across all macOS Spaces and floats over full-screen applications.
* **Screen docking**: Toggle between bottom docking (above the macOS Dock) and top docking (below the menu bar).
* **Space assignment**: Compatible with macOS Mission Control for assignment to all desktop spaces.

### Game Selector
* **Category filters**: Browse live matchups, NFL games, NCAA FBS games, or view all scheduled contests.
* **Search field**: Filter games instantly by school, mascot, or city.
* **Simulated matchup**: Test plays and animations at any time using the built-in Kansas City vs. Baltimore demo matchup.

---

## Getting Started

### Requirements
* macOS 12.0 or later
* Python 3.9 or later
* Google Chrome

### Quick Start

1. Clone the repository:
   ```bash
   git clone https://github.com/Abhi-Kotari/football-ticker.git
   cd football-ticker
   ```

2. Launch the application:
   ```bash
   ./run.sh
   ```

### Options

* **Start docked to screen top**:
  ```bash
  python3 app.py --top
  ```

* **Launch demo matchup directly**:
  ```bash
  python3 app.py --demo
  ```

---

## Controls

| Control | Function |
| :--- | :--- |
| **Switch Game** | Open the game selector dialog to browse active games |
| **Replay** | Replay the animation of the previous play across the field |
| **Test Play** | Simulate an offensive play (touchdown, completion, sack, or rush) |
| **Float** | Open the ticker in a floating Picture in Picture window |
| **Top / Bottom** | Dock the overlay to the top or bottom of the screen |
| **Close** | Close the overlay and stop the local backend server |

---

## Repository Structure

```
football-ticker/
├── app.py                 # Application launcher and window manager
├── server.py              # Local HTTP API server and ESPN data pipeline
├── run.sh                 # Executable startup script
├── sync.sh                # GitHub auto-sync script
├── watch_and_sync.py      # Background change detection and sync watcher
├── api/
│   └── espn_client.py     # ESPN API client for scoreboards and play summaries
├── models/
│   └── game_state.py      # Data structures and field positioning logic
├── web/
│   └── index.html         # Liquid Glass interface and field rendering engine
├── native/
│   └── GridironHUD.m      # Native Cocoa and WebKit window host
└── assets/
    ├── Gridiron.icns      # macOS application icon bundle
    └── icon_512.png       # Retina application icon
```

---

## License

Distributed under the MIT License. See `LICENSE` for details.
