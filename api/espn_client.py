import json
import logging
import re
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Optional, Tuple, Any

from models.game_state import GameSummary, Team, Play

logger = logging.getLogger("ESPNClient")

NFL_SCOREBOARD_URL = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"
CFB_SCOREBOARD_URL = "https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard?groups=80"
NFL_SUMMARY_URL = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event={}"
CFB_SUMMARY_URL = "https://site.api.espn.com/apis/site/v2/sports/football/college-football/summary?event={}"

def _fetch_json(url: str, timeout: float = 6.0) -> Optional[Dict[str, Any]]:
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
                "Accept": "application/json"
            }
        )
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except Exception as e:
        logger.error(f"Error fetching {url}: {e}")
        return None

def _parse_play(raw_play: Dict[str, Any], home_team: Team, away_team: Team) -> Play:
    text = raw_play.get("text", "")
    play_type = raw_play.get("type", {}).get("text", "Play")
    stat_yards = raw_play.get("statYardage", 0)
    score_val = raw_play.get("scoreValue", 0)
    is_scoring = raw_play.get("scoringPlay", False) or score_val > 0
    period = raw_play.get("period", {}).get("number", 1)
    clock = raw_play.get("clock", {}).get("displayValue", "")
    p_id = str(raw_play.get("id", ""))

    team_data = raw_play.get("team", {})
    possession_team_id = str(team_data.get("id", ""))

    # Determine start / end yards
    start_info = raw_play.get("start", {})
    end_info = raw_play.get("end", {})
    start_yard = start_info.get("yardLine")
    end_yard = end_info.get("yardLine")

    # Classify highlight tag
    tag = ""
    upper_text = text.upper()
    if "TOUCHDOWN" in upper_text or (is_scoring and score_val == 6):
        tag = "TOUCHDOWN"
    elif "INTERCEPTED" in upper_text:
        tag = "INTERCEPTION"
    elif "FUMBLE" in upper_text and "RECOVERED" in upper_text:
        tag = "TURNOVER"
    elif "FIELD GOAL" in upper_text:
        if "GOOD" in upper_text:
            tag = "FIELD GOAL GOOD"
        else:
            tag = "FIELD GOAL MISSED"
    elif "SAFETY" in upper_text:
        tag = "SAFETY"
    elif "SACKED" in upper_text:
        tag = "SACK"
    elif "1ST DOWN" in upper_text or "FIRST DOWN" in upper_text:
        tag = "1ST DOWN"
    elif stat_yards >= 20:
        tag = f"+{stat_yards} YARDS"
    elif stat_yards < 0:
        tag = f"LOSS OF {abs(stat_yards)}"

    return Play(
        id=p_id,
        text=text,
        play_type=play_type,
        start_yard=start_yard,
        end_yard=end_yard,
        stat_yards=stat_yards,
        period=period,
        clock=clock,
        is_scoring=is_scoring,
        score_value=score_val,
        possession_team_id=possession_team_id,
        highlight_tag=tag
    )

# Cache of last known valid game situation states to avoid jarring drops or ball resetting to 50
_last_known_game_states: Dict[str, Dict[str, Any]] = {}

def _parse_game_event(event: Dict[str, Any], sport: str) -> Optional[GameSummary]:
    try:
        e_id = str(event.get("id", ""))
        name = event.get("name", "")
        short_name = event.get("shortName", name)
        
        competitions = event.get("competitions", [])
        if not competitions:
            return None
        comp = competitions[0]

        status_obj = comp.get("status", {}).get("type", {})
        status_state = status_obj.get("state", "pre")  # 'pre', 'in', 'post'
        status_detail = status_obj.get("detail", status_obj.get("description", ""))
        period = comp.get("status", {}).get("period", 0)
        clock = comp.get("status", {}).get("displayClock", "")

        competitors = comp.get("competitors", [])
        home_team = None
        away_team = None

        for c in competitors:
            t = c.get("team", {})
            t_id = str(t.get("id", ""))
            t_name = t.get("displayName", "")
            t_short = t.get("shortDisplayName", t.get("name", t_name))
            t_abbr = t.get("abbreviation", t_short[:3].upper())
            score = int(c.get("score", 0) or 0)
            logo = t.get("logo", "")
            color = f"#{t.get('color', '1e293b')}"
            alt_color = f"#{t.get('alternateColor', '334155')}"
            records = c.get("records", [])
            record = records[0].get("summary", "") if records else ""
            rank = None
            if "curatedRank" in c and "current" in c["curatedRank"]:
                r_val = c["curatedRank"]["current"]
                if 1 <= r_val <= 25:
                    rank = r_val

            team_obj = Team(
                id=t_id,
                name=t_name,
                short_name=t_short,
                abbreviation=t_abbr,
                score=score,
                logo_url=logo,
                color=color,
                alt_color=alt_color,
                record=record,
                rank=rank,
                has_possession=c.get("possession", False),
                timeouts=3
            )

            if c.get("homeAway") == "home":
                home_team = team_obj
            else:
                away_team = team_obj

        if not home_team or not away_team:
            return None

        # Situation
        sit = comp.get("situation", {})
        down = sit.get("down", 0) or 0
        distance = sit.get("distance", 0) or 0
        yard_line = sit.get("yardLine", 50) or 50
        down_dist_text = sit.get("downDistanceText", "") or ""
        poss_text = sit.get("possessionText", "") or ""
        poss_id = str(sit.get("possession", "") or "")
        is_red_zone = bool(sit.get("isRedZone", False))
        h_timeouts = sit.get("homeTimeouts", 3)
        a_timeouts = sit.get("awayTimeouts", 3)
        if h_timeouts is not None:
            home_team.timeouts = h_timeouts
        if a_timeouts is not None:
            away_team.timeouts = a_timeouts

        # Last play
        last_play = None
        if "lastPlay" in sit:
            last_play = _parse_play(sit["lastPlay"], home_team, away_team)

        # Detect if play is in progress or situation data is temporarily blanked by ESPN
        is_in_prog = False
        if status_state == "in":
            lower_dd = down_dist_text.lower()
            if "in progress" in lower_dd or not down_dist_text or (down == 0 and not poss_id):
                is_in_prog = True

        prev_state = _last_known_game_states.get(e_id, {})

        # Retain previous stable possession and field position if in progress
        if is_in_prog and prev_state:
            poss_id = poss_id or prev_state.get("possession_team_id", "")
            poss_text = poss_text or prev_state.get("possession_text", "")
            down = down or prev_state.get("down", 1)
            distance = distance or prev_state.get("distance", 10)
            if yard_line == 50 and prev_state.get("yard_line", 50) != 50:
                yard_line = prev_state.get("yard_line", 50)
            if not down_dist_text or "in progress" in down_dist_text.lower():
                prev_dd = prev_state.get("down_distance_text", "")
                down_dist_text = f"Play in progress ({prev_dd})" if prev_dd else "Play in progress"

        if poss_id:
            home_team.has_possession = (home_team.id == poss_id)
            away_team.has_possession = (away_team.id == poss_id)

        prev_play_start_yard = prev_state.get("prev_play_start_yard")
        prev_play_end_yard = prev_state.get("prev_play_end_yard")
        prev_play_stat_yards = prev_state.get("prev_play_stat_yards", 0)

        # Broadcast
        broadcasts = comp.get("broadcasts", [])
        broadcast_str = ""
        if broadcasts:
            names = broadcasts[0].get("names", [])
            if names:
                broadcast_str = names[0]

        # Venue
        venue_str = comp.get("venue", {}).get("fullName", "")

        game = GameSummary(
            id=e_id,
            sport=sport,
            name=name,
            short_name=short_name,
            status_state=status_state,
            status_detail=status_detail,
            home_team=home_team,
            away_team=away_team,
            broadcast=broadcast_str,
            period=period,
            clock=clock,
            down=down,
            distance=distance,
            yard_line=yard_line,
            down_distance_text=down_dist_text,
            possession_text=poss_text,
            possession_team_id=poss_id,
            is_red_zone=is_red_zone,
            home_timeouts=home_team.timeouts,
            away_timeouts=away_team.timeouts,
            last_play=last_play,
            venue=venue_str,
            is_play_in_progress=is_in_prog,
            prev_play_start_yard=prev_play_start_yard,
            prev_play_end_yard=prev_play_end_yard,
            prev_play_stat_yards=prev_play_stat_yards
        )

        cur_abs_pos = game.absolute_field_position()

        # If a new play completed, compute its start and end on the 0-100 scale
        if last_play and (not prev_state or prev_state.get("last_play_id") != last_play.id):
            stat_yds = last_play.stat_yards or 0
            is_home_poss = (poss_id == home_team.id)
            drive_dir = 1.0 if is_home_poss else -1.0
            
            calc_start = max(1.0, min(99.0, cur_abs_pos - (drive_dir * stat_yds)))
            game.prev_play_start_yard = calc_start
            game.prev_play_end_yard = cur_abs_pos
            game.prev_play_stat_yards = stat_yds

        # Update cache of last known good state
        if not is_in_prog and (poss_id or yard_line != 50):
            _last_known_game_states[e_id] = {
                "possession_team_id": poss_id,
                "possession_text": poss_text,
                "down": down,
                "distance": distance,
                "yard_line": yard_line,
                "down_distance_text": down_dist_text,
                "absolute_field_position": cur_abs_pos,
                "last_play_id": last_play.id if last_play else "",
                "prev_play_start_yard": game.prev_play_start_yard,
                "prev_play_end_yard": game.prev_play_end_yard,
                "prev_play_stat_yards": game.prev_play_stat_yards
            }

        return game
    except Exception as e:
        logger.error(f"Error parsing event: {e}", exc_info=True)
        return None

def fetch_scoreboard(sport: str) -> List[GameSummary]:
    url = NFL_SCOREBOARD_URL if sport == "nfl" else CFB_SCOREBOARD_URL
    data = _fetch_json(url)
    if not data or "events" not in data:
        return []
    
    games = []
    for event in data["events"]:
        parsed = _parse_game_event(event, sport)
        if parsed:
            games.append(parsed)
    return games

def fetch_all_games() -> Dict[str, List[GameSummary]]:
    """
    Fetches NFL and FBS games concurrently.
    Returns:
    {
        'live': [...],
        'upcoming': [...],
        'final': [...],
        'nfl': [...],
        'fbs': [...],
        'all': [...]
    }
    """
    with ThreadPoolExecutor(max_workers=2) as executor:
        f_nfl = executor.submit(fetch_scoreboard, "nfl")
        f_cfb = executor.submit(fetch_scoreboard, "college-football")
        nfl_games = f_nfl.result() or []
        cfb_games = f_cfb.result() or []

    all_games = nfl_games + cfb_games
    live = [g for g in all_games if g.is_live]
    upcoming = [g for g in all_games if g.is_upcoming]
    final = [g for g in all_games if g.is_final]

    # Sort live games by period/clock if available
    return {
        "live": live,
        "upcoming": upcoming,
        "final": final,
        "nfl": nfl_games,
        "fbs": cfb_games,
        "all": live + upcoming + final
    }

def fetch_game_detail(game_id: str, sport: str) -> Optional[Tuple[GameSummary, List[Play]]]:
    """
    Fetches the deep game summary with drive history and play-by-play.
    Returns (GameSummary, list_of_recent_plays)
    """
    base_url = NFL_SUMMARY_URL if sport == "nfl" else CFB_SUMMARY_URL
    url = base_url.format(game_id)
    data = _fetch_json(url)
    if not data:
        return None

    header = data.get("header", {})
    competitions = header.get("competitions", [])
    if not competitions:
        return None
    comp = competitions[0]

    # Reconstruct event for parse_game_event
    event_dict = {
        "id": game_id,
        "name": header.get("name", ""),
        "shortName": header.get("shortName", ""),
        "competitions": [comp]
    }
    summary = _parse_game_event(event_dict, sport)
    if not summary:
        return None

    # Extract all plays from current and previous drives
    plays: List[Play] = []
    drives = data.get("drives", {})
    
    # Previous drives
    prev_drives = drives.get("previous", [])
    for d in prev_drives[-3:]:  # last 3 drives
        for p in d.get("plays", []):
            plays.append(_parse_play(p, summary.home_team, summary.away_team))

    # Current drive
    cur_drive = drives.get("current", {})
    if cur_drive:
        for p in cur_drive.get("plays", []):
            plays.append(_parse_play(p, summary.home_team, summary.away_team))

    if plays and not summary.last_play:
        summary.last_play = plays[-1]

    return summary, plays
