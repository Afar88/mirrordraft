"""Build the local match dataset for a team (default Cloud9) plus league-wide context.

Pulls two cargo tables:
- ScoreboardGames: one row per game — teams, bans, picks, winner, tournament, patch
- ScoreboardPlayers: one row per player per game — champion, role, KDA etc.

Everything lands in data/mirrordraft.db (sqlite) for the metrics engine.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from .leaguepedia import cargo_all

DB = Path(__file__).resolve().parent.parent / "data" / "mirrordraft.db"

GAME_FIELDS = ("GameId,Team1,Team2,Team1Bans,Team2Bans,Team1Picks,Team2Picks,Winner,"
               "DateTime_UTC,Tournament,Gamename,Patch")
PLAYER_FIELDS = ("Name,Champion,Role,Team,Side,Kills,Deaths,Assists,DateTime_UTC,GameId")


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS games(
      gamekey TEXT PRIMARY KEY,
      team1 TEXT, team2 TEXT,
      team1bans TEXT, team2bans TEXT, team1picks TEXT, team2picks TEXT,
      winner INTEGER, dt TEXT, tournament TEXT, gamename TEXT, patch TEXT
    );
    CREATE TABLE IF NOT EXISTS players(
      gamekey TEXT, name TEXT, champion TEXT, role TEXT, team TEXT,
      side INTEGER, dt TEXT,
      PRIMARY KEY(gamekey, name)
    );
    CREATE INDEX IF NOT EXISTS idx_games_teams ON games(team1, team2);
    CREATE INDEX IF NOT EXISTS idx_players_name ON players(name);
    CREATE INDEX IF NOT EXISTS idx_players_team ON players(team);
    """)


def gamekey(row: dict) -> str:
    return row.get("GameId") or f"{row.get('Tournament','')}|{row.get('Gamename','')}|{row.get('DateTime UTC','')}"


def pull_team(conn: sqlite3.Connection, team: str) -> tuple[int, int]:
    """Pull every game + player row involving `team`. Returns counts."""
    esc = team.replace("'", "''")
    games = cargo_all("ScoreboardGames", GAME_FIELDS,
                      where=f"Team1='{esc}' OR Team2='{esc}'", order="DateTime_UTC")
    # player rows for this team across all games
    players = cargo_all("ScoreboardPlayers", PLAYER_FIELDS,
                        where=f"Team='{esc}'", order="DateTime_UTC")
    with conn:
        for g in games:
            conn.execute(
                "INSERT OR REPLACE INTO games VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (gamekey(g), g.get("Team1"), g.get("Team2"),
                 g.get("Team1Bans"), g.get("Team2Bans"),
                 g.get("Team1Picks"), g.get("Team2Picks"),
                 int(g["Winner"]) if str(g.get("Winner", "")).isdigit() else None,
                 g.get("DateTime UTC"), g.get("Tournament"),
                 g.get("Gamename"), g.get("Patch")))
        for p in players:
            key = p.get("GameId")
            if not key:
                continue
            conn.execute(
                "INSERT OR REPLACE INTO players VALUES(?,?,?,?,?,?,?)",
                (key, p.get("Name"), p.get("Champion"), p.get("Role"),
                 p.get("Team"),
                 int(p["Side"]) if str(p.get("Side", "")).isdigit() else None,
                 p.get("DateTime UTC")))
    return len(games), len(players)


def main() -> None:
    DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB)
    init_db(conn)
    ng, np_ = pull_team(conn, "Cloud9")
    print(f"Cloud9: {ng} games, {np_} player rows in db")


if __name__ == "__main__":
    main()
