from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any

@dataclass
class Team:
    id: str
    name: str
    short_name: str
    abbreviation: str
    score: int = 0
    logo_url: str = ""
    color: str = "#333333"
    alt_color: str = "#666666"
    record: str = ""
    rank: Optional[int] = None
    has_possession: bool = False
    timeouts: int = 3

    @property
    def display_name(self) -> str:
        if self.rank and self.rank <= 25:
            return f"#{self.rank} {self.short_name}"
        return self.short_name or self.name

@dataclass
class Play:
    id: str
    text: str
    play_type: str = "Play"
    start_yard: Optional[int] = None  # 0 to 100 relative to offense (0 = own goal line, 100 = opponent goal line)
    end_yard: Optional[int] = None    # 0 to 100 relative to offense
    stat_yards: int = 0
    period: int = 1
    clock: str = ""
    is_scoring: bool = False
    score_value: int = 0
    possession_team_id: str = ""
    highlight_tag: str = ""  # e.g., 'TOUCHDOWN', 'TURNOVER', '1ST DOWN', 'SACK', 'BIG PLAY', 'FIELD GOAL'

@dataclass
class GameSummary:
    id: str
    sport: str  # 'nfl' or 'college-football'
    name: str
    short_name: str
    status_state: str  # 'pre', 'in', 'post'
    status_detail: str  # e.g., 'Final', '2nd - 4:12', 'Sun 1:00 PM'
    home_team: Team
    away_team: Team
    broadcast: str = ""
    period: int = 0
    clock: str = ""
    down: int = 0
    distance: int = 0
    yard_line: int = 0  # 1 to 50
    down_distance_text: str = ""  # e.g. "3rd & 4 at UCLA 28"
    possession_text: str = ""     # e.g. "UCLA 28"
    possession_team_id: str = ""
    is_red_zone: bool = False
    home_timeouts: int = 3
    away_timeouts: int = 3
    last_play: Optional[Play] = None
    venue: str = ""
    is_play_in_progress: bool = False
    prev_play_start_yard: Optional[float] = None
    prev_play_end_yard: Optional[float] = None
    prev_play_stat_yards: int = 0

    @property
    def is_live(self) -> bool:
        return self.status_state == "in"

    @property
    def is_final(self) -> bool:
        return self.status_state == "post"

    @property
    def is_upcoming(self) -> bool:
        return self.status_state == "pre"

    @property
    def possession_team(self) -> Optional[Team]:
        if self.possession_team_id == self.home_team.id:
            return self.home_team
        elif self.possession_team_id == self.away_team.id:
            return self.away_team
        return None

    @property
    def defending_team(self) -> Optional[Team]:
        if self.possession_team_id == self.home_team.id:
            return self.away_team
        elif self.possession_team_id == self.away_team.id:
            return self.home_team
        return None

    def absolute_field_position(self) -> float:
        """
        Returns ball position on a 0-100 scale from home team's goal line (0) to away team's goal line (100).
        If Illinois is away and driving into UCLA's endzone (home):
        Illinois has possession. possessionText = UCLA 18.
        Distance to UCLA goal line = 18 yards.
        Home goal line = 0 -> position = 18.
        """
        if not self.down_distance_text and not self.possession_text:
            return 50.0

        p_text = self.possession_text.upper()
        h_abbr = self.home_team.abbreviation.upper()
        a_abbr = self.away_team.abbreviation.upper()

        # Check if yard line is in home or away territory
        yard = self.yard_line if self.yard_line > 0 else 50
        if yard > 50:
            yard = 100 - yard

        if h_abbr in p_text:
            # In home team's side of 50
            # 0 is Home endzone, 50 is midfield
            return float(yard)
        elif a_abbr in p_text:
            # In away team's side of 50
            # 100 is Away endzone, 50 is midfield
            return float(100 - yard)
        else:
            return 50.0
