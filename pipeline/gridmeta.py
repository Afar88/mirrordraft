"""Ingest GRID meta CSVs (games, rosters) into sqlite — results + player-champion
mapping without opening a single feed file."""
from __future__ import annotations

import csv
import sqlite3

from .griddata import DATA_DIR, DB


def init_meta_tables(conn: sqlite3.Connection) -> None:
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS grid_games(
      series_id TEXT, game_id TEXT, game_number INTEGER, patch TEXT, started_at TEXT,
      winner_team_id TEXT, team1_id TEXT, team1_name TEXT, team1_side TEXT, team1_score INTEGER,
      team2_id TEXT, team2_name TEXT, team2_side TEXT, team2_score INTEGER, session_valid INTEGER,
      PRIMARY KEY(series_id, game_id)
    );
    CREATE TABLE IF NOT EXISTS grid_rosters(
      series_id TEXT, game_id TEXT, game_number INTEGER, team_id TEXT, team_name TEXT,
      side TEXT, player_id TEXT, player_name TEXT, character_name TEXT,
      PRIMARY KEY(series_id, game_id, player_id)
    );
    CREATE INDEX IF NOT EXISTS idx_rosters_player ON grid_rosters(player_name);
    CREATE INDEX IF NOT EXISTS idx_rosters_team ON grid_rosters(team_name);
    """)


def ingest_meta(conn: sqlite3.Connection) -> tuple[int, int]:
    init_meta_tables(conn)
    ng = np = 0
    games_csv = DATA_DIR / "meta" / "games.csv"
    rosters_csv = DATA_DIR / "meta" / "rosters.csv"
    with conn:
        if games_csv.exists():
            rows = list(csv.DictReader(open(games_csv)))
            have = conn.execute("SELECT COUNT(*) FROM grid_games").fetchone()[0]
            if have == 0:
                for r in rows:
                    if r.get("title") != "lol":
                        continue
                    conn.execute(
                        "INSERT OR REPLACE INTO grid_games VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (r["series_id"], r["game_id"], int(r.get("game_number") or 0),
                         r.get("patch"), r.get("started_at"), r.get("winner_team_id"),
                         r.get("team1_id"), r.get("team1_name"), r.get("team1_side"),
                         int(r.get("team1_score") or 0),
                         r.get("team2_id"), r.get("team2_name"), r.get("team2_side"),
                         int(r.get("team2_score") or 0),
                         1 if str(r.get("session_valid", "")).lower() in ("true", "1", "yes") else 0))
                    ng += 1
        if rosters_csv.exists():
            rows = list(csv.DictReader(open(rosters_csv)))
            have = conn.execute("SELECT COUNT(*) FROM grid_rosters").fetchone()[0]
            if have == 0:
                for r in rows:
                    if r.get("title") != "lol":
                        continue
                    conn.execute(
                        "INSERT OR REPLACE INTO grid_rosters VALUES(?,?,?,?,?,?,?,?,?)",
                        (r["series_id"], r["game_id"], int(r.get("game_number") or 0),
                         r.get("team_id"), r.get("team_name"), r.get("side"),
                         r.get("player_id"), r.get("player_name"), r.get("character_name")))
                    np += 1
    return ng, np


def main() -> None:
    conn = sqlite3.connect(DB)
    ng, np_ = ingest_meta(conn)
    print(f"meta: {ng} game rows, {np_} roster rows")


if __name__ == "__main__":
    main()
