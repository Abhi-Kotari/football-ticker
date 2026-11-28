<div align="center">

# 🏈 Gridiron Live
### Screen Ticker Overlay & Live Game HUD for macOS

[![Platform](https://img.shields.io/badge/Platform-macOS-000000?style=flat-square&logo=apple&logoColor=white)](https://apple.com)
[![Design](https://img.shields.io/badge/Design-Liquid%20Glass-0A84FF?style=flat-square)](https://developer.apple.com/design)
[![Data](https://img.shields.io/badge/Data-Live%20ESPN%20API-FF453A?style=flat-square)](https://espn.com)
[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-30D158?style=flat-square)](LICENSE)

<p align="center">
  A high-performance desktop overlay HUD that brings live football scores, drive-by-drive field visualizers, and play animations right to your macOS desktop. Designed according to Apple’s <b>Liquid Glass</b> design system and the official Apple Style Guide.
</p>

</div>

---

## ✨ Features

### 🏈 Liquid Glass Scoreboard HUD
* **Real-Time Scores & Game Clock**: Instant updates powered by ESPN's live scoreboard API with tabular figures (`tabular-nums`) to prevent text jitter.
* **Team Rankings & Timeouts**: Live AP/CFP ranking pills and color-coded timeout indicators (`#FF9F0A`).
* **Game Situation & Red Zone Alert**: Live down-and-distance with automatic Red Zone indicators.
* **Pulsing Score Animations**: Scores illuminate in golden yellow whenever points change on the field.

### 🏟️ Apple Sports 100-Yard Field Visualizer
* **Dynamic Team Endzones**: Endzones automatically render with each team's authentic colors, logos, and abbreviations.
* **Line of Scrimmage & 1st Down Line**: High-contrast cyan line of scrimmage (`#64D2FF`) and golden first-down marker (`#FFD60A`) with shaded yards-to-gain corridor.
* **Previous Play Tracking**: Dashed snap marker and shaded corridor showing gain/loss yardage (`+18 YDS` in System Green or `-8 YDS` in System Red).
* **Live Play-in-Progress Indicator**: When a play is under review or in progress, the ball holds its position with a pulsing Apple Live Activity aura instead of erroneously snapping to the 50-yard line.

### 📌 Always-on-Top & Full-Screen Float
* **Document Picture in Picture (PiP)**: Click **Float** to pop the ticker into a native macOS Picture-in-Picture window that hovers over all native full-screen applications and persists across Spaces.
* **Screen Docking**: Instantly toggle between **Bottom Dock** (above macOS Dock) and **Top Dock** (below macOS Menu Bar).
* **Space Persistence**: Assignable to all desktops so your football overlay follows you smoothly.

### 🔍 Native Game Selector Dialog
* **Filter Tabs**: Browse `All Games`, `Live Now`, `NFL`, and `College Football (FBS)` with real-time match counters.
* **Instant Search Field**: Filter matchups by team, city, or mascot in real time.
* **Built-in Demo Matchup**: Test exciting plays (touchdowns, sacks, deep passes, turnovers) anytime with one click.

---

## 🚀 Quick Start

### Prerequisites
* **macOS 12.0 or later**
* **Python 3.9+** (uses only standard library and lightweight HTTP server — no bloated dependencies)
* **Google Chrome** (for Chrome App HUD mode and Picture-in-Picture support)

### Installation & Launch

1. **Clone the repository**:
   ```bash
   git clone https://github.com/Abhi-Kotari/football-ticker.git
   cd football-ticker
   ```

2. **Start the application**:
   ```bash
   ./run.sh
   ```
   *Alternatively, run with Python:*
   ```bash
   python3 app.py
   ```

3. **Launch Options**:
   * **Start docked to screen top**:
     ```bash
     python3 app.py --top
     ```
   * **Launch directly into demo matchup**:
     ```bash
     python3 app.py --demo
     ```

---

## 🕹️ Controls & Keyboard Shortcuts

| Control | Description |
| :--- | :--- |
| **Switch Game** | Opens the game selection dialog to choose any active NFL or College game |
| **Replay** | Replays the last play animation across the 100-yard field |
| **Test Play** | Triggers simulated football plays (Touchdown, Sack, 1st Down, Rush) |
| **Float (PiP)** | Converts HUD into an always-on-top Picture in Picture window |
| **Top / Bottom** | Snaps HUD to either the top or bottom edge of your screen |
| **Close (✕)** | Gracefully shuts down the background server and closes overlay |

---

## 📁 Application Architecture

```
football-ticker/
├── app.py                 # Application launcher & macOS window manager
├── server.py              # Lightweight local HTTP API server & cache layer
├── run.sh                 # One-click executable launcher
├── sync.sh                # Instant GitHub auto-sync script
├── watch_and_sync.py      # Background continuous auto-commit watcher
├── api/
│   └── espn_client.py     # Real-time ESPN scoreboard and play-by-play client
├── models/
│   └── game_state.py      # Dataclasses & field position calculations
├── web/
│   └── index.html         # Liquid Glass UI, Apple Sports canvas & animations
├── native/
│   └── GridironHUD.m      # Native Cocoa/WebKit window host with all-spaces support
└── assets/
    ├── Gridiron.icns      # macOS application icon bundle
    └── icon_512.png       # High-resolution retina app icon
```

---

## 🛠️ Design System Compliance

This project is built following the **Apple Style Guide (June 2026)** and Apple Human Interface Guidelines:
* **Liquid Glass Translucency**: Uses `-webkit-backdrop-filter` with specular rim highlights.
* **Apple Typography**: Strict SF Pro font hierarchy and tabular numbers for scores and timers.
* **Inclusive & Clean Terminology**: Respects standard macOS terminology (*search field*, *dialog*, *Picture in Picture*, *dimmed*).
* **Native Feedback**: Traffic lights, segmented control pills, and smooth spring physics animations.

---

## 📄 License

Distributed under the MIT License. See `LICENSE` for more information.
