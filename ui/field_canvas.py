import math
import tkinter as tk
from typing import Optional, Callable, Dict, Any
from models.game_state import GameSummary, Play

class FootballFieldCanvas(tk.Canvas):
    """
    A custom Tkinter Canvas rendering a detailed American Football field:
    - 10-yard endzones with team colors and abbreviations
    - 100-yard field with 10-yard lines, numbers, and hash marks
    - Red zone shading on defense's end
    - Line of Scrimmage (LOS) in blue
    - First Down Line in bright yellow
    - Ball position indicator with possession drive arrow
    - Smooth ball trajectory animation for plays
    - Celebratory play result badges (TOUCHDOWN, 1ST DOWN, SACK, etc.)
    """

    def __init__(self, parent, width: int = 700, height: int = 58, bg: str = "#0b1320", **kwargs):
        super().__init__(parent, width=width, height=height, bg=bg, highlightthickness=0, **kwargs)
        self.width = width
        self.height = height
        
        # Field layout margins
        self.margin_x = 10
        self.margin_y = 6
        self.field_top = self.margin_y
        self.field_bottom = self.height - self.margin_y
        self.field_h = self.field_bottom - self.field_top
        
        self.field_left = self.margin_x
        self.field_right = self.width - self.margin_x
        self.field_w = self.field_right - self.field_left
        
        # 120 total yards: 10 left EZ + 100 field + 10 right EZ
        self.yard_px = self.field_w / 120.0
        self.ez_left_end = self.field_left + 10 * self.yard_px
        self.ez_right_start = self.field_left + 110 * self.yard_px
        
        self.game: Optional[GameSummary] = None
        
        # Animation state
        self.is_animating = False
        self.anim_step = 0
        self.total_anim_steps = 30
        self.anim_start_x = 0.0
        self.anim_end_x = 0.0
        self.anim_ball_x = 0.0
        self.anim_ball_y = 0.0
        self.anim_play: Optional[Play] = None
        self.after_id = None
        self.confetti_particles = []
        
        # Last known play id to detect new plays
        self.last_play_id: Optional[str] = None

    def yard_to_x(self, abs_yard: float) -> float:
        """
        Converts an absolute yard line (0 to 100, where 0 = Home goal line, 100 = Away goal line)
        to canvas X pixel coordinates.
        """
        # Clamp to 0..100
        clamped = max(0.0, min(100.0, abs_yard))
        return self.ez_left_end + (clamped / 100.0) * (100 * self.yard_px)

    def draw_field(self):
        """Draws static field elements: turf, endzones, yard lines, numbers, hash marks."""
        self.delete("field_bg")
        self.delete("lines")
        
        # 1. Base turf background (alternating shades for 5-yard stripes)
        for i in range(20):
            stripe_y_start = self.ez_left_end + (i * 5) * self.yard_px
            stripe_y_end = stripe_y_start + (5 * self.yard_px)
            fill_color = "#154726" if i % 2 == 0 else "#19512c"
            self.create_rectangle(
                stripe_y_start, self.field_top, stripe_y_end, self.field_bottom,
                fill=fill_color, outline="", tags="field_bg"
            )
            
        # 2. Team Endzones
        h_color = self.game.home_team.color if self.game else "#1e3a8a"
        a_color = self.game.away_team.color if self.game else "#991b1b"
        h_abbr = self.game.home_team.abbreviation if self.game else "HOME"
        a_abbr = self.game.away_team.abbreviation if self.game else "AWAY"
        
        # Left Endzone (Home)
        self.create_rectangle(
            self.field_left, self.field_top, self.ez_left_end, self.field_bottom,
            fill=h_color, outline="#334155", width=1, tags="field_bg"
        )
        self.create_text(
            self.field_left + (self.ez_left_end - self.field_left) / 2,
            self.field_top + self.field_h / 2,
            text=h_abbr, fill="#ffffff", font=("Helvetica", 9, "bold"), tags="lines"
        )
        
        # Right Endzone (Away)
        self.create_rectangle(
            self.ez_right_start, self.field_top, self.field_right, self.field_bottom,
            fill=a_color, outline="#334155", width=1, tags="field_bg"
        )
        self.create_text(
            self.ez_right_start + (self.field_right - self.ez_right_start) / 2,
            self.field_top + self.field_h / 2,
            text=a_abbr, fill="#ffffff", font=("Helvetica", 9, "bold"), tags="lines"
        )

        # 3. Outer boundary border
        self.create_rectangle(
            self.field_left, self.field_top, self.field_right, self.field_bottom,
            outline="#ffffff", width=1, tags="lines"
        )

        # 4. Red zone highlighting if in game
        if self.game and self.game.possession_team:
            # If home has possession, away endzone (right side, 80-100) is red zone
            if self.game.possession_team.id == self.game.home_team.id:
                rz_start = self.yard_to_x(80)
                rz_end = self.yard_to_x(100)
            else:
                # Away has possession, home endzone (left side, 0-20) is red zone
                rz_start = self.yard_to_x(0)
                rz_end = self.yard_to_x(20)
                
            self.create_rectangle(
                min(rz_start, rz_end), self.field_top, max(rz_start, rz_end), self.field_bottom,
                fill="#450a0a", outline="#ef4444", width=1, tags="lines"
            )

        # 5. Goal lines (thick white)
        self.create_line(self.ez_left_end, self.field_top, self.ez_left_end, self.field_bottom, fill="#ffffff", width=2, tags="lines")
        self.create_line(self.ez_right_start, self.field_top, self.ez_right_start, self.field_bottom, fill="#ffffff", width=2, tags="lines")

        # 6. Yard lines and Numbers
        for y in range(5, 100, 5):
            x = self.yard_to_x(y)
            is_ten = (y % 10 == 0)
            line_color = "#ffffff" if is_ten else "#86efac"
            line_w = 1
            dash = () if is_ten else (2, 4)
            self.create_line(x, self.field_top, x, self.field_bottom, fill=line_color, width=line_w, dash=dash, tags="lines")
            
            # Yard Numbers (10, 20, 30, 40, 50, 40, 30, 20, 10)
            if is_ten:
                num = y if y <= 50 else (100 - y)
                self.create_text(x, self.field_bottom - 7, text=str(num), fill="#dcfce7", font=("Helvetica", 6, "bold"), tags="lines")
                self.create_text(x, self.field_top + 7, text=str(num), fill="#dcfce7", font=("Helvetica", 6, "bold"), tags="lines")

        # 7. Hash marks along center
        hash_top = self.field_top + self.field_h * 0.42
        hash_bot = self.field_top + self.field_h * 0.58
        for y in range(1, 100):
            if y % 5 != 0:
                hx = self.yard_to_x(y)
                self.create_line(hx, hash_top, hx, hash_top + 2, fill="#ffffff", tags="lines")
                self.create_line(hx, hash_bot, hx, hash_bot - 2, fill="#ffffff", tags="lines")

    def update_game(self, game: GameSummary, animate_if_new: bool = True):
        self.game = game
        self.draw_field()
        
        # Check if new play occurred
        if game.last_play:
            new_play = game.last_play
            if animate_if_new and (self.last_play_id != new_play.id):
                self.last_play_id = new_play.id
                self.trigger_play_animation(new_play)
                return
            self.last_play_id = new_play.id
            
        if not self.is_animating:
            self.draw_markers()

    def draw_markers(self, ball_override_x: Optional[float] = None, ball_override_y: Optional[float] = None):
        """Draws Line of Scrimmage, 1st Down line, and Ball marker."""
        self.delete("markers")
        if not self.game:
            return

        ball_abs_yard = self.game.absolute_field_position()
        ball_x = ball_override_x if ball_override_x is not None else self.yard_to_x(ball_abs_yard)
        ball_y = ball_override_y if ball_override_y is not None else (self.field_top + self.field_h / 2)

        # Determine drive direction:
        # If Home has possession: driving right towards 100 (Away endzone) -> direction = +1
        # If Away has possession: driving left towards 0 (Home endzone) -> direction = -1
        is_home_possession = (self.game.possession_team_id == self.game.home_team.id)
        drive_dir = 1.0 if is_home_possession else -1.0

        # Line of Scrimmage (LOS) - Blue
        self.create_line(
            ball_x, self.field_top, ball_x, self.field_bottom,
            fill="#38bdf8", width=2, tags="markers"
        )
        self.create_text(
            ball_x, self.field_top + 8, text="LOS", fill="#38bdf8", font=("Helvetica", 6, "bold"), tags="markers"
        )

        # 1st Down Line - Bright Yellow
        dist = self.game.distance
        if dist and dist > 0:
            first_down_yard = ball_abs_yard + (drive_dir * dist)
            fd_x = self.yard_to_x(first_down_yard)
            
            # Yellow tint between LOS and 1st Down
            min_x = min(ball_x, fd_x)
            max_x = max(ball_x, fd_x)
            self.create_rectangle(
                min_x, self.field_top + 1, max_x, self.field_bottom - 1,
                fill="#854d0e", outline="", stipple="gray25", tags="markers"
            )
            
            self.create_line(
                fd_x, self.field_top, fd_x, self.field_bottom,
                fill="#facc15", width=2, tags="markers"
            )
            self.create_text(
                fd_x, self.field_top + 8, text="1ST", fill="#facc15", font=("Helvetica", 6, "bold"), tags="markers"
            )

        # Draw Ball Indicator
        # Outer glow
        self.create_oval(
            ball_x - 9, ball_y - 9, ball_x + 9, ball_y + 9,
            fill="#f59e0b", outline="#fbbf24", width=1, tags="markers"
        )
        # Football oval
        self.create_oval(
            ball_x - 7, ball_y - 4, ball_x + 7, ball_y + 4,
            fill="#78350f", outline="#fef3c7", width=1, tags="markers"
        )
        # Laces
        self.create_line(
            ball_x - 3, ball_y, ball_x + 3, ball_y,
            fill="#ffffff", width=1, tags="markers"
        )
        self.create_line(
            ball_x, ball_y - 2, ball_x, ball_y + 2,
            fill="#ffffff", width=1, tags="markers"
        )

        # Direction arrow pointing to defense endzone
        arrow_x = ball_x + (drive_dir * 14)
        arrow_char = "▶" if drive_dir > 0 else "◀"
        self.create_text(
            arrow_x, ball_y, text=arrow_char, fill="#fef08a", font=("Helvetica", 8, "bold"), tags="markers"
        )

    def trigger_play_animation(self, play: Play, force_start_yard: Optional[int] = None, force_end_yard: Optional[int] = None):
        """Animates the ball from start yard to end yard with trajectory and result badge."""
        if not self.game:
            return

        # Cancel any ongoing animation
        if self.after_id:
            self.after_cancel(self.after_id)
            self.after_id = None

        self.is_animating = True
        self.anim_play = play
        self.anim_step = 0
        self.confetti_particles = []

        # Determine start / end coordinate
        is_home_poss = (play.possession_team_id == self.game.home_team.id) if play.possession_team_id else (self.game.possession_team_id == self.game.home_team.id)
        drive_dir = 1.0 if is_home_poss else -1.0

        current_abs = self.game.absolute_field_position()
        
        # Calculate start and end X in pixels
        if force_start_yard is not None and force_end_yard is not None:
            self.anim_start_x = self.yard_to_x(force_start_yard)
            self.anim_end_x = self.yard_to_x(force_end_yard)
        else:
            # Use play stat yards
            stat_yards = play.stat_yards
            if play.start_yard is not None and play.end_yard is not None:
                # ESPN start/end yard lines
                # If start_yard is e.g. 36 and end_yard is 18 (driving into opponent endzone)
                start_abs = current_abs - (drive_dir * stat_yards)
                end_abs = current_abs
            else:
                start_abs = max(1.0, min(99.0, current_abs - (drive_dir * stat_yards)))
                end_abs = current_abs

            self.anim_start_x = self.yard_to_x(start_abs)
            self.anim_end_x = self.yard_to_x(end_abs)

        self._run_anim_step()

    def _run_anim_step(self):
        if not self.is_animating:
            return

        t = self.anim_step / float(self.total_anim_steps)  # 0.0 to 1.0
        # Smooth ease-in-out easing
        ease_t = 0.5 - 0.5 * math.cos(t * math.pi)

        # Current ball position
        cur_x = self.anim_start_x + (self.anim_end_x - self.anim_start_x) * ease_t
        # Parabolic arc for passes or kicks
        arc_height = 14.0 * math.sin(t * math.pi)
        base_y = self.field_top + self.field_h / 2
        cur_y = base_y - arc_height

        # Redraw
        self.draw_markers(ball_override_x=cur_x, ball_override_y=cur_y)

        # Draw trajectory flight trail
        self.delete("trail")
        self.create_line(
            self.anim_start_x, base_y, cur_x, cur_y,
            fill="#facc15", width=2, dash=(3, 3), tags="trail"
        )

        self.anim_step += 1
        if self.anim_step <= self.total_anim_steps:
            self.after_id = self.after(25, self._run_anim_step)  # ~40 fps
        else:
            # Animation reached destination: show badge celebration
            self._show_play_celebration()

    def _show_play_celebration(self):
        self.delete("trail")
        self.draw_markers(ball_override_x=self.anim_end_x)
        
        # Display badge pop-up
        tag = self.anim_play.highlight_tag if self.anim_play else ""
        if not tag and self.anim_play:
            tag = f"{self.anim_play.stat_yards:+d} YDS" if self.anim_play.stat_yards != 0 else "NO GAIN"

        badge_bg = "#2563eb"
        badge_text_color = "#ffffff"
        
        if "TOUCHDOWN" in tag:
            badge_bg = "#dc2626"
            tag = "🏈 TOUCHDOWN!"
            self._spawn_confetti()
        elif "INTERCEPTION" in tag or "TURNOVER" in tag:
            badge_bg = "#b91c1c"
            tag = "⚠️ TURNOVER!"
        elif "SACK" in tag:
            badge_bg = "#7c2d12"
            tag = "💥 SACK!"
        elif "FIELD GOAL" in tag:
            badge_bg = "#16a34a" if "GOOD" in tag else "#dc2626"
        elif "1ST DOWN" in tag:
            badge_bg = "#eab308"
            badge_text_color = "#000000"
            tag = "⚡ 1ST DOWN!"

        # Create pop-up badge on canvas
        badge_x = max(70, min(self.width - 70, self.anim_end_x))
        badge_y = self.field_top + self.field_h / 2
        
        self.delete("celebration")
        # Glow / shadow
        self.create_rectangle(
            badge_x - 52, badge_y - 14, badge_x + 52, badge_y + 14,
            fill="#000000", outline="#fbbf24", width=2, tags="celebration"
        )
        self.create_rectangle(
            badge_x - 50, badge_y - 12, badge_x + 50, badge_y + 12,
            fill=badge_bg, outline="", tags="celebration"
        )
        self.create_text(
            badge_x, badge_y,
            text=tag, fill=badge_text_color, font=("Helvetica", 9, "bold"), tags="celebration"
        )

        # Clear badge after 2.8 seconds
        self.after(2800, self._finish_animation)

    def _spawn_confetti(self):
        """Draws celebratory confetti sparkles around the touchdown area."""
        import random
        for _ in range(24):
            cx = self.anim_end_x + random.randint(-40, 40)
            cy = (self.field_top + self.field_h / 2) + random.randint(-20, 20)
            color = random.choice(["#facc15", "#f43f5e", "#38bdf8", "#4ade80", "#a855f7", "#ffffff"])
            size = random.randint(2, 4)
            self.create_rectangle(cx, cy, cx + size, cy + size, fill=color, outline="", tags="celebration")

    def _finish_animation(self):
        self.delete("celebration")
        self.is_animating = False
        self.draw_markers()
