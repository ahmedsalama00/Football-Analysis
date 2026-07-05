import json
import sqlite3
from pathlib import Path
import pandas as pd
import numpy as np

def discover_match_dirs(workspace_path: Path):
    """
    Finds all folders matching the pattern 'match_*' in the workspace.
    Returns a sorted list of tuple (match_id, path).
    """
    match_dirs = []
    for path in workspace_path.iterdir():
        if path.is_dir() and path.name.startswith("match_"):
            try:
                match_id = int(path.name.split("_")[1])
                match_dirs.append((match_id, path))
            except ValueError:
                print(f"Warning: Folder {path.name} does not have a valid numeric match ID suffix.")
    
    # Sort by match ID
    match_dirs.sort(key=lambda x: x[0])
    return match_dirs

def parse_event(match_dir: Path, match_id: int):
    """
    Parses event.json to extract match-level metadata.
    """
    file_path = match_dir / "event.json"
    if not file_path.exists():
        print(f"Warning: {file_path.name} not found in {match_dir.name}.")
        return {}

    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    event = data.get("event", {})
    if not event:
        return {}

    status = event.get("status", {})
    tournament = event.get("tournament", {})
    season = event.get("season", {})
    round_info = event.get("roundInfo", {})
    venue = event.get("venue", {})
    referee = event.get("referee", {})
    home_team = event.get("homeTeam", {})
    away_team = event.get("awayTeam", {})
    home_score = event.get("homeScore", {})
    away_score = event.get("awayScore", {})

    match_data = {
        "match_id": match_id,
        "slug": event.get("slug"),
        "start_timestamp": event.get("startTimestamp"),
        "attendance": event.get("attendance"),
        "winner_code": event.get("winnerCode"),
        "status_code": status.get("code"),
        "status_desc": status.get("description"),
        "status_type": status.get("type"),
        "tournament_name": tournament.get("name"),
        "tournament_slug": tournament.get("slug"),
        "season_name": season.get("name"),
        "season_year": season.get("year"),
        "round_number": round_info.get("round"),
        "round_name": round_info.get("name"),
        "venue_name": venue.get("name"),
        "venue_city": venue.get("city", {}).get("name") if isinstance(venue.get("city"), dict) else None,
        "referee_name": referee.get("name"),
        "home_team_id": home_team.get("id"),
        "home_team_name": home_team.get("name"),
        "home_team_slug": home_team.get("slug"),
        "away_team_id": away_team.get("id"),
        "away_team_name": away_team.get("name"),
        "away_team_slug": away_team.get("slug"),
        "home_score_current": home_score.get("current"),
        "home_score_period1": home_score.get("period1"),
        "home_score_period2": home_score.get("period2"),
        "home_score_overtime": home_score.get("overtime"),
        "home_score_penalties": home_score.get("penalties"),
        "away_score_current": away_score.get("current"),
        "away_score_period1": away_score.get("period1"),
        "away_score_period2": away_score.get("period2"),
        "away_score_overtime": away_score.get("overtime"),
        "away_score_penalties": away_score.get("penalties")
    }

    return match_data

def parse_statistics(match_dir: Path, match_id: int):
    """
    Parses statistics.json to extract aggregate statistics per period.
    """
    file_path = match_dir / "statistics.json"
    if not file_path.exists():
        print(f"Warning: {file_path.name} not found in {match_dir.name}.")
        return []

    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    stat_records = []
    statistics_list = data.get("statistics", [])
    if not isinstance(statistics_list, list):
        return []

    for stat_period in statistics_list:
        period = stat_period.get("period")
        groups = stat_period.get("groups", [])
        for group in groups:
            group_name = group.get("groupName")
            items = group.get("statisticsItems", [])
            for item in items:
                stat_records.append({
                    "match_id": match_id,
                    "period": period,
                    "group_name": group_name,
                    "stat_key": item.get("key"),
                    "stat_name": item.get("name"),
                    "home_value": item.get("homeValue"),
                    "away_value": item.get("awayValue"),
                    "home_total": item.get("homeTotal"),
                    "away_total": item.get("awayTotal")
                })
    
    return stat_records

def parse_lineups(match_dir: Path, match_id: int):
    """
    Parses lineups.json to extract dynamic player statistics and basic lineup listings.
    """
    file_path = match_dir / "lineups.json"
    if not file_path.exists():
        print(f"Warning: {file_path.name} not found in {match_dir.name}.")
        return []

    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    player_records = []
    for team_type in ["home", "away"]:
        team_data = data.get(team_type, {})
        team_id = None
        
        players = team_data.get("players", [])
        if not isinstance(players, list):
            continue

        for p in players:
            player_info = p.get("player", {})
            player_id = player_info.get("id")
            player_name = player_info.get("name")
            position = p.get("position")
            jersey_number = p.get("jerseyNumber")
            substitute = p.get("substitute", False)
            t_id = p.get("teamId") or team_id
            
            # Setup player base metadata
            player_meta = {
                "match_id": match_id,
                "team_id": t_id,
                "team_type": team_type,
                "player_id": player_id,
                "player_name": player_name,
                "position": position,
                "jersey_number": jersey_number,
                "is_substitute": 1 if substitute else 0
            }
            
            # Extract individual stats and merge them into metadata dict
            stats_dict = p.get("statistics", {})
            if not isinstance(stats_dict, dict):
                stats_dict = {}

            # Build wide stats dict
            # Ratings are sometimes nested or simple floats; handle ratingVersions if it exists
            stats_record = {**player_meta}
            for k, v in stats_dict.items():
                if k == "ratingVersions":
                    stats_record[k] = json.dumps(v, ensure_ascii=False)
                else:
                    stats_record[k] = v

            player_records.append(stats_record)

    return player_records

def parse_incidents(match_dir: Path, match_id: int):
    """
    Parses incidents.json to extract flat representation of match events.
    """
    file_path = match_dir / "incidents.json"
    if not file_path.exists():
        print(f"Warning: {file_path.name} not found in {match_dir.name}.")
        return []

    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    inc_records = []
    incidents_list = data.get("incidents", [])
    if not isinstance(incidents_list, list):
        return []

    for inc in incidents_list:
        inc_type = inc.get("incidentType")
        record = {
            "match_id": match_id,
            "incident_id": inc.get("id"),
            "incident_type": inc_type,
            "time": inc.get("time"),
            "added_time": inc.get("addedTime"),
            "time_seconds": inc.get("timeSeconds"),
            "is_home": 1 if inc.get("isHome") else (0 if inc.get("isHome") is False else None),
            "incident_class": inc.get("incidentClass"),
            "player_id": None,
            "player_name": None,
            "player_in_id": None,
            "player_in_name": None,
            "player_out_id": None,
            "player_out_name": None,
            "home_score": inc.get("homeScore"),
            "away_score": inc.get("awayScore"),
            "detail_text": None,
            "raw_details": json.dumps(inc, ensure_ascii=False)
        }

        if inc_type == "card":
            player = inc.get("player", {})
            record["player_id"] = player.get("id")
            record["player_name"] = player.get("name") or inc.get("playerName")
            record["detail_text"] = inc.get("reason")
        elif inc_type == "goal":
            player = inc.get("player", {})
            record["player_id"] = player.get("id")
            record["player_name"] = player.get("name")
            record["detail_text"] = f"from:{inc.get('from')} | type:{inc.get('goalType')}"
        elif inc_type == "substitution":
            p_in = inc.get("playerIn", {})
            p_out = inc.get("playerOut", {})
            record["player_in_id"] = p_in.get("id")
            record["player_in_name"] = p_in.get("name")
            record["player_out_id"] = p_out.get("id")
            record["player_out_name"] = p_out.get("name")
        elif inc_type == "period":
            record["detail_text"] = inc.get("text")
        elif inc_type == "injuryTime":
            record["detail_text"] = f"length:{inc.get('length')}"

        inc_records.append(record)

    return inc_records

def parse_shotmap(match_dir: Path, match_id: int):
    """
    Parses shotmap.json to extract details of all shots.
    """
    file_path = match_dir / "shotmap.json"
    if not file_path.exists():
        print(f"Warning: {file_path.name} not found in {match_dir.name}.")
        return []

    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    shot_records = []
    shotmap_list = data.get("shotmap", [])
    if not isinstance(shotmap_list, list):
        return []

    for shot in shotmap_list:
        player = shot.get("player", {})
        goalkeeper = shot.get("goalkeeper", {})
        p_coords = shot.get("playerCoordinates", {})
        gm_coords = shot.get("goalMouthCoordinates", {})

        shot_records.append({
            "match_id": match_id,
            "shot_id": shot.get("id"),
            "player_id": player.get("id"),
            "player_name": player.get("name"),
            "is_home": 1 if shot.get("isHome") else (0 if shot.get("isHome") is False else None),
            "shot_type": shot.get("shotType"),
            "situation": shot.get("situation"),
            "body_part": shot.get("bodyPart"),
            "xg": shot.get("xg"),
            "xgot": shot.get("xgot"),
            "goalkeeper_id": goalkeeper.get("id"),
            "goalkeeper_name": goalkeeper.get("name"),
            "time": shot.get("time"),
            "added_time": shot.get("addedTime"),
            "time_seconds": shot.get("timeSeconds"),
            "player_coord_x": p_coords.get("x") if isinstance(p_coords, dict) else None,
            "player_coord_y": p_coords.get("y") if isinstance(p_coords, dict) else None,
            "player_coord_z": p_coords.get("z") if isinstance(p_coords, dict) else None,
            "goal_mouth_x": gm_coords.get("x") if isinstance(gm_coords, dict) else None,
            "goal_mouth_y": gm_coords.get("y") if isinstance(gm_coords, dict) else None,
            "goal_mouth_z": gm_coords.get("z") if isinstance(gm_coords, dict) else None,
            "draw_json": json.dumps(shot.get("draw"), ensure_ascii=False) if shot.get("draw") else None
        })

    return shot_records

def parse_graph(match_dir: Path, match_id: int):
    """
    Parses graph.json to extract minute-by-minute momentum graph points.
    """
    file_path = match_dir / "graph.json"
    if not file_path.exists():
        print(f"Warning: {file_path.name} not found in {match_dir.name}.")
        return []

    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    graph_records = []
    points = data.get("graphPoints", [])
    if not isinstance(points, list):
        return []

    for pt in points:
        graph_records.append({
            "match_id": match_id,
            "minute": pt.get("minute"),
            "value": pt.get("value")
        })

    return graph_records

def stringify_nested_columns(df: pd.DataFrame):
    """
    Scans DataFrame columns and serializes dict or list structures to JSON strings
    to ensure smooth SQLite loading.
    """
    if df.empty:
        return df
    df_copy = df.copy()
    for col in df_copy.columns:
        # Check if any element in the column is a dict or list
        has_nested = df_copy[col].apply(lambda x: isinstance(x, (dict, list))).any()
        if has_nested:
            df_copy[col] = df_copy[col].apply(
                lambda x: json.dumps(x, ensure_ascii=False) if isinstance(x, (dict, list)) else x
            )
    return df_copy

def run_pipeline(workspace_path: Path, output_dir: Path):
    """
    Main ETL Orchestrator.
    Scans the workspace, parses JSONs, creates DataFrames, exports to CSV and SQLite.
    """
    print("Starting World Cup Match Data Transformation Pipeline...")
    
    # 1. Discover matches
    match_dirs = discover_match_dirs(workspace_path)
    print(f"Discovered {len(match_dirs)} match directories to process.")
    if not match_dirs:
        print("No match directories found. Exiting.")
        return

    # Lists to accumulate records
    matches_list = []
    match_stats_list = []
    player_stats_list = []
    incidents_list = []
    shotmap_list = []
    graph_points_list = []

    # 2. Extract and Transform
    for match_id, match_dir in match_dirs:
        print(f"Processing Match ID: {match_id} (Folder: {match_dir.name})...")
        
        # Parse files
        event_data = parse_event(match_dir, match_id)
        if event_data:
            matches_list.append(event_data)
        
        match_stats_list.extend(parse_statistics(match_dir, match_id))
        player_stats_list.extend(parse_lineups(match_dir, match_id))
        incidents_list.extend(parse_incidents(match_dir, match_id))
        shotmap_list.extend(parse_shotmap(match_dir, match_id))
        graph_points_list.extend(parse_graph(match_dir, match_id))

    # 3. Create Pandas DataFrames
    print("\nCreating Pandas DataFrames and structuring tables...")
    
    df_matches = pd.DataFrame(matches_list) if matches_list else pd.DataFrame()
    df_match_stats = pd.DataFrame(match_stats_list) if match_stats_list else pd.DataFrame()
    df_player_stats = pd.DataFrame(player_stats_list) if player_stats_list else pd.DataFrame()
    df_incidents = pd.DataFrame(incidents_list) if incidents_list else pd.DataFrame()
    df_shotmap = pd.DataFrame(shotmap_list) if shotmap_list else pd.DataFrame()
    df_graph_points = pd.DataFrame(graph_points_list) if graph_points_list else pd.DataFrame()

    # Output shapes for diagnostic logs
    print(f"  Matches: {df_matches.shape}")
    print(f"  Match Stats: {df_match_stats.shape}")
    print(f"  Player Stats (Wide): {df_player_stats.shape}")
    print(f"  Incidents: {df_incidents.shape}")
    print(f"  Shotmap: {df_shotmap.shape}")
    print(f"  Graph Points: {df_graph_points.shape}")

    # Create output directories
    csv_dir = output_dir / "csv"
    csv_dir.mkdir(parents=True, exist_ok=True)
    db_dir = output_dir / "db"
    db_dir.mkdir(parents=True, exist_ok=True)

    # 4. Load: Export to CSV
    print(f"\nExporting tables to CSV files inside {csv_dir.relative_to(workspace_path)}...")
    
    if not df_matches.empty:
        df_matches.to_csv(csv_dir / "matches.csv", index=False, encoding="utf-8")
    if not df_match_stats.empty:
        df_match_stats.to_csv(csv_dir / "match_stats.csv", index=False, encoding="utf-8")
    if not df_player_stats.empty:
        df_player_stats.to_csv(csv_dir / "player_stats.csv", index=False, encoding="utf-8")
    if not df_incidents.empty:
        df_incidents.to_csv(csv_dir / "incidents.csv", index=False, encoding="utf-8")
    if not df_shotmap.empty:
        df_shotmap.to_csv(csv_dir / "shotmap.csv", index=False, encoding="utf-8")
    if not df_graph_points.empty:
        df_graph_points.to_csv(csv_dir / "graph_points.csv", index=False, encoding="utf-8")

    # 5. Load: Export to SQLite Database
    db_path = db_dir / "world_cup.db"
    print(f"Loading tables into SQLite database at {db_path.relative_to(workspace_path)}...")
    
    # Stringify any dict or list column in our DataFrames to prevent SQLite insertion type errors
    df_matches_sql = stringify_nested_columns(df_matches)
    df_match_stats_sql = stringify_nested_columns(df_match_stats)
    df_player_stats_sql = stringify_nested_columns(df_player_stats)
    df_incidents_sql = stringify_nested_columns(df_incidents)
    df_shotmap_sql = stringify_nested_columns(df_shotmap)
    df_graph_points_sql = stringify_nested_columns(df_graph_points)

    # Connect and save
    conn = sqlite3.connect(db_path)
    try:
        if not df_matches_sql.empty:
            df_matches_sql.to_sql("matches", conn, if_exists="replace", index=False)
        if not df_match_stats_sql.empty:
            df_match_stats_sql.to_sql("match_stats", conn, if_exists="replace", index=False)
        if not df_player_stats_sql.empty:
            df_player_stats_sql.to_sql("player_stats", conn, if_exists="replace", index=False)
        if not df_incidents_sql.empty:
            df_incidents_sql.to_sql("incidents", conn, if_exists="replace", index=False)
        if not df_shotmap_sql.empty:
            df_shotmap_sql.to_sql("shotmap", conn, if_exists="replace", index=False)
        if not df_graph_points_sql.empty:
            df_graph_points_sql.to_sql("graph_points", conn, if_exists="replace", index=False)
        
        print("[SUCCESS] Database loading successful!")
    except Exception as e:
        print(f"[ERROR] Error loading database: {e}")
    finally:
        conn.close()

    print("\nETL Pipeline completed successfully! All data structured tabularly.")

if __name__ == "__main__":
    workspace = Path("D:/World Cup Projects/Egypt Data")
    output = workspace / "output"
    run_pipeline(workspace, output)
