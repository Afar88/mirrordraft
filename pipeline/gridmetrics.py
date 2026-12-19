"""Draft-order truth metrics, built on GRID event data — the things Leaguepedia
can't tell you because it stores picks in role order.
"""
from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict

from .metrics import entropy


def team_names_in_grid(conn: sqlite3.Connection, like: str = "Cloud9") -> list[str]:
    rows = conn.execute(
        "SELECT DISTINCT team_name FROM grid_drafts WHERE team_name LIKE ?",
        (f"%{like}%",)).fetchall()
    return sorted(r[0] for r in rows)


def drafts_for_team(conn: sqlite3.Connection, team_name: str) -> list[dict]:
    """Every game draft involving the team, ordered, with both sides' actions."""
    rows = conn.execute(
        """SELECT series_id, game_id, seq, action, team_name, side, character
           FROM grid_drafts WHERE series_id IN (
             SELECT DISTINCT series_id FROM grid_drafts WHERE team_name=?)
           ORDER BY series_id, game_id, seq""", (team_name,)).fetchall()
    games: dict[tuple, list] = defaultdict(list)
    for series_id, game_id, seq, action, tn, side, char in rows:
        games[(series_id, game_id)].append(
            {"seq": seq, "action": action, "team": tn, "side": side, "champion": char})
    out = []
    for (series_id, game_id), actions in sorted(games.items()):
        mine = [a for a in actions if a["team"] == team_name]
        if not mine:
            continue
        my_side = mine[0]["side"]
        out.append({
            "series_id": series_id, "game_id": game_id,
            "actions": actions,
            "my_picks": [a for a in actions if a["team"] == team_name and a["action"] == "pick"],
            "my_bans": [a for a in actions if a["team"] == team_name and a["action"] == "ban"],
            "opp_picks": [a for a in actions if a["team"] != team_name and a["action"] == "pick"],
            "opp_bans": [a for a in actions if a["team"] != team_name and a["action"] == "ban"],
            "my_side": my_side,
        })
    return out


def true_first_pick(conn: sqlite3.Connection, team_name: str) -> dict:
    """The REAL first-pick tell: the first champion the team picks in each draft."""
    games = drafts_for_team(conn, team_name)
    firsts = []
    for g in games:
        # first pick in true draft order belonging to the team
        picks = sorted(g["my_picks"], key=lambda a: a["seq"])
        if picks:
            firsts.append({"champion": picks[0]["champion"], "series": g["series_id"],
                           "game": g["game_id"], "side": g["my_side"]})
    c = Counter(f["champion"] for f in firsts)
    if not firsts:
        return {"error": "no grid drafts for team"}
    top, n = c.most_common(1)[0]
    return {
        "drafts": len(firsts),
        "top_first_pick": top,
        "top_rate": round(n / len(firsts), 3),
        "entropy": round(entropy(list(c.values())), 3),
        "distinct": len(c),
        "top5": c.most_common(5),
        "evidence": [f for f in firsts if f["champion"] == top][:8],
    }


def pick_position_profile(conn: sqlite3.Connection, team_name: str) -> dict:
    """For each champion the team plays: how early in the draft does it usually come?

    A champion that is always first-picked is a tell; one always saved for last
    is a counter-pick habit. Scouts use both.
    """
    games = drafts_for_team(conn, team_name)
    positions: dict[str, list[int]] = defaultdict(list)
    counts: Counter = Counter()
    for g in games:
        picks = sorted(g["my_picks"], key=lambda a: a["seq"])
        for i, p in enumerate(picks):
            positions[p["champion"]].append(i + 1)  # 1..5 within own pick sequence
            counts[p["champion"]] += 1
    out = {}
    for champ, pos in sorted(positions.items(), key=lambda kv: -counts[kv[0]]):
        if counts[champ] < 3:
            continue
        avg = sum(pos) / len(pos)
        out[champ] = {"games": counts[champ], "avg_pick_slot": round(avg, 2),
                      "early_rate": round(sum(1 for p in pos if p <= 2) / len(pos), 2),
                      "late_rate": round(sum(1 for p in pos if p >= 4) / len(pos), 2)}
    return out


def targeted_bans(conn: sqlite3.Connection, team_name: str) -> dict:
    """What opponents ban against you — the league's collective scouting report, quantified."""
    games = drafts_for_team(conn, team_name)
    banned = Counter()
    for g in games:
        for b in g["opp_bans"]:
            banned[b["champion"]] += 1
    total = len(games)
    return {"games": total,
            "most_targeted": [(ch, n, round(n / total, 3)) for ch, n in banned.most_common(10)]}


def fearless_collapse(conn: sqlite3.Connection, team_name: str) -> dict:
    """The fearless-draft signature metric: how does the champion pool narrow
    as series progress? Compares game-1 pools to game-3+ pools per player."""
    # requires player-level rows: join rosters meta is outside sqlite, so use
    # what's available: per-series game-number champion diversity at team level
    rows = conn.execute(
        """SELECT series_id, game_id, character FROM grid_drafts
           WHERE team_name=? AND action='pick' ORDER BY series_id, game_id""",
        (team_name,)).fetchall()
    per_series: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for series_id, game_id, char in rows:
        per_series[series_id][game_id].append(char)
    diversity_by_gameno: dict[str, list[int]] = defaultdict(list)
    for series_id, games in per_series.items():
        ordered = sorted(games.items())
        seen: set = set()
        for game_id, picks in ordered:
            new_picks = [p for p in picks if p not in seen]
            diversity_by_gameno[game_id].append(len(set(picks)))
            seen.update(picks)
    return {g: {"series_count": len(v), "avg_distinct_champs": round(sum(v) / len(v), 2)}
            for g, v in sorted(diversity_by_gameno.items())}
