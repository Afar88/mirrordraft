"""Precompute aggregate mirror reports for every team into web/public/data/.

License-safe deployment: only aggregate statistics (rates, counts, percentages —
the same numbers a scouting report would publish) leave this machine. No raw
event data, no series files, no player-level feed excerpts are included.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server.app import habits_report, conn as make_conn
from pipeline.gridmetrics import drafts_for_team
from collections import Counter

OUT = Path(__file__).resolve().parent.parent / "web" / "public" / "data"


def deception_payload(c: sqlite3.Connection, team: str) -> dict:
    games = drafts_for_team(c, team)
    if len(games) < 10:
        return {"dropped_first_picks": []}
    series_order = sorted({g["series_id"] for g in games})
    recent_series = set(series_order[-5:])
    base_firsts, recent_firsts = Counter(), Counter()
    for g in games:
        picks = sorted(g["my_picks"], key=lambda a: a["seq"])
        if not picks:
            continue
        first = picks[0]["champion"]
        if g["series_id"] in recent_series:
            recent_firsts[first] += 1
        else:
            base_firsts[first] += 1
    dropped = []
    for champ, n in base_firsts.most_common(8):
        if n >= 4 and recent_firsts.get(champ, 0) == 0:
            dropped.append({"champion": champ, "baseline_first_picks": n,
                            "signal": f"first-picked {n}x historically, zero times in last 5 series"})
    return {"team": team, "dropped_first_picks": dropped}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    c = make_conn()
    rows = c.execute(
        "SELECT team_name, COUNT(DISTINCT series_id) n FROM grid_drafts "
        "WHERE action='pick' GROUP BY team_name HAVING n >= 5 ORDER BY n DESC").fetchall()
    index = []
    for team, n in rows:
        try:
            report = habits_report(c, team)
        except Exception:
            continue
        # strip series-level evidence ids: replace with count only (no raw references)
        report["first_pick"].pop("evidence", None)
        slug = team.lower().replace(" ", "-")
        (OUT / f"mirror-{slug}.json").write_text(json.dumps(report))
        dec = deception_payload(c, team)
        (OUT / f"deception-{slug}.json").write_text(json.dumps(dec))
        index.append({"name": team, "series": n, "slug": slug})
        print(f"  {team}: {n} series")
    (OUT / "teams.json").write_text(json.dumps({"teams": index}))
    print(f"precomputed {len(index)} teams -> {OUT}")


if __name__ == "__main__":
    main()
