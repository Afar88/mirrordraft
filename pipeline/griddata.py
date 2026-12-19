"""GRID event-feed ingestion — true draft order, straight from the official data.

Reads series files from a local clone of the hackathon data repo (never committed
anywhere — path via STL_DATA_DIR, default ../grid-data) and extracts ordered
pick/ban sequences per game into the local sqlite cache (which is gitignored).
"""
from __future__ import annotations

import csv
import json
import os
import sqlite3
from pathlib import Path

import zstandard

DATA_DIR = Path(os.environ.get("STL_DATA_DIR", Path(__file__).resolve().parent.parent.parent / "grid-data"))
DB = Path(__file__).resolve().parent.parent / "data" / "mirrordraft.db"


def init_grid_tables(conn: sqlite3.Connection) -> None:
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS grid_series(
      series_id TEXT PRIMARY KEY, event TEXT, stage TEXT, dt TEXT, teams TEXT, file TEXT
    );
    CREATE TABLE IF NOT EXISTS grid_drafts(
      series_id TEXT, game_id TEXT, seq INTEGER, action TEXT,
      team_name TEXT, side TEXT, character TEXT,
      PRIMARY KEY(series_id, game_id, seq)
    );
    CREATE INDEX IF NOT EXISTS idx_drafts_team ON grid_drafts(team_name);
    """)


def series_index() -> list[dict]:
    path = DATA_DIR / "lol" / "series.csv"
    with open(path) as f:
        return list(csv.DictReader(f))


def extract_drafts(series_id: str) -> list[dict]:
    """Stream one series file, return ordered draft actions with game context."""
    path = DATA_DIR / "lol" / f"events_{series_id}_grid.jsonl.zst"
    if not path.exists():
        return []
    raw = []
    with zstandard.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            if "picked-character" not in line and "banned-character" not in line:
                continue
            env = json.loads(line)
            occurred = env.get("occurredAt", "")
            for ev in env.get("events", []):
                t = ev.get("type", "")
                if t in ("team-picked-character", "team-banned-character"):
                    actor = ev.get("actor") or {}
                    target = ev.get("target") or {}
                    astate = actor.get("state") or {}
                    tstate = target.get("state") or {}
                    raw.append({
                        "action": "pick" if t == "team-picked-character" else "ban",
                        "team_name": astate.get("name", ""),
                        "side": astate.get("side", ""),
                        "character": tstate.get("name", ""),
                        "at": occurred,
                    })
    # group into per-game drafts by time: games take 25-45 min, a draft takes
    # ~3 min, so any gap over 5 minutes between draft actions is a new game.
    # the 20-action cap is a backstop for clockskew-free files.
    from datetime import datetime

    def ts(s: str) -> float:
        try:
            return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
        except Exception:
            return 0.0

    out = []
    game_no = 1
    group_len = 0
    last_at = 0.0
    seq = 0
    for r in raw:
        cur = ts(r["at"])
        boundary = (last_at and cur - last_at > 300) or group_len >= 20
        if boundary:
            game_no += 1
            group_len = 0
        last_at = cur
        seq += 1
        group_len += 1
        r["game_id"] = f"g{game_no}"
        r["seq"] = seq
        out.append(r)
    return out


def _work(args):
    sid, meta = args
    return sid, meta, extract_drafts(sid)


def ingest_all(conn: sqlite3.Connection, only_series: set[str] | None = None) -> tuple[int, int]:
    init_grid_tables(conn)
    rows = series_index()
    todo = []
    for row in rows:
        sid = row["series_id"]
        if only_series and sid not in only_series:
            continue
        if conn.execute("SELECT 1 FROM grid_series WHERE series_id=?", (sid,)).fetchone():
            continue
        todo.append((sid, row))
    from multiprocessing import Pool
    n_series = 0
    n_actions = 0
    with Pool(6) as pool:
        for sid, row, drafts in pool.imap_unordered(_work, todo, chunksize=4):
            with conn:
                conn.execute(
                    "INSERT OR REPLACE INTO grid_series VALUES(?,?,?,?,?,?)",
                    (sid, row.get("event"), row.get("stage"), row.get("scheduled_start"),
                     row.get("teams"), row.get("file")))
                conn.executemany(
                    "INSERT OR REPLACE INTO grid_drafts VALUES(?,?,?,?,?,?,?)",
                    [(sid, d["game_id"], d["seq"], d["action"], d["team_name"], d["side"], d["character"])
                     for d in drafts])
            n_series += 1
            n_actions += len(drafts)
            if n_series % 100 == 0:
                print(f"  {n_series}/{len(todo)} series, {n_actions} actions", flush=True)
    return n_series, n_actions


def main() -> None:
    conn = sqlite3.connect(DB)
    ns, na = ingest_all(conn)
    print(f"ingested {ns} series, {na} draft actions")


if __name__ == "__main__":
    main()
