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
           FROM grid_drafts WHERE (series_id, game_id) IN (
             SELECT DISTINCT series_id, game_id FROM grid_drafts WHERE team_name=?)
           ORDER BY series_id, game_id, seq""", (team_name,)).fetchall()
    games: dict[tuple, list] = defaultdict(list)
    for series_id, game_id, seq, action, row_team, side, char in rows:
        games[(series_id, game_id)].append(
            {"seq": seq, "action": action, "team": row_team, "side": side, "champion": char})
    out = []
    for (series_id, game_id), actions in sorted(games.items()):
        actions.sort(key=lambda a: a["seq"])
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
        picks = g["my_picks"]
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
        picks = g["my_picks"] # these are already from drafts_for_team which sorts actions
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
    """The fearless-draft signature metric, player-level: as a series goes deeper,
    which players get forced onto champions they barely play?

    Uses grid_rosters (player-champion per game) joined over game_number within
    each series. For every player we measure, per game number, how often their
    champion is one they had not yet played in that series — pool exhaustion —
    and how deep into their season-wide pool the pick sits (comfort rank).
    """
    rows = conn.execute(
        """SELECT series_id, game_number, player_name, character_name
           FROM grid_rosters WHERE team_name=? ORDER BY series_id, game_number""",
        (team_name,)).fetchall()
    if not rows:
        return {"error": "no roster rows"}
    # season-wide frequency per player = their comfort ranking
    season: dict[str, Counter] = defaultdict(Counter)
    for _s, _g, player, champ in rows:
        season[player][champ] += 1
    rank: dict[tuple[str, str], int] = {}
    for player, c in season.items():
        for i, (champ, _n) in enumerate(c.most_common()):
            rank[(player, champ)] = i + 1  # 1 = most-played comfort pick

    # per series: walk games in order, track each player's pool exhaustion
    per_series: dict[str, list[tuple[int, str, str]]] = defaultdict(list)
    for series_id, game_number, player, champ in rows:
        per_series[series_id].append((game_number, player, champ))

    exhaustion: dict[int, list[float]] = defaultdict(list)   # game_no -> fraction of first-time-in-series picks
    depth: dict[int, list[float]] = defaultdict(list)        # game_no -> avg comfort rank forced
    for series_id, games in per_series.items():
        seen: dict[str, set] = defaultdict(set)
        by_game: dict[int, list[tuple[str, str]]] = defaultdict(list)
        for game_number, player, champ in sorted(games):
            by_game[game_number].append((player, champ))
        for game_number, pcs in sorted(by_game.items()):
            firsts, total, ranks = 0, 0, []
            for player, champ in pcs:
                total += 1
                if champ not in seen[player]:
                    firsts += 1
                seen[player].add(champ)
                r = rank.get((player, champ))
                if r:
                    ranks.append(r)
            if total:
                exhaustion[game_number].append(firsts / total)
            if ranks:
                depth[game_number].append(sum(ranks) / len(ranks))

    out = {}
    for g in sorted(set(exhaustion) | set(depth)):
        out[f"game{g}"] = {
            "series": len(exhaustion.get(g, [])),
            "new_champion_rate": round(sum(exhaustion.get(g, [0])) / max(len(exhaustion.get(g, [0])), 1), 3),
            "avg_comfort_depth": round(sum(depth.get(g, [0])) / max(len(depth.get(g, [0])), 1), 2),
        }
    return out


def player_fearless_exposure(conn: sqlite3.Connection, team_name: str) -> list[dict]:
    """Which specific players collapse hardest: compares each player's champion
    variety in games 1-2 vs games 3+ — the ones with narrow pools get exposed
    in fearless series, and enemies know it."""
    rows = conn.execute(
        """SELECT series_id, game_number, player_name, character_name
           FROM grid_rosters WHERE team_name=? ORDER BY series_id, game_number""",
        (team_name,)).fetchall()
    per_player: dict[str, dict[str, Counter]] = defaultdict(lambda: {"early": Counter(), "late": Counter()})
    for series_id, game_number, player, champ in rows:
        bucket = "early" if game_number <= 2 else "late"
        per_player[player][bucket][champ] += 1
    out = []
    for player, buckets in per_player.items():
        early_games = sum(buckets["early"].values())
        late_games = sum(buckets["late"].values())
        if early_games < 8 or late_games < 4:
            continue
        season_total = sum(buckets["early"].values()) + sum(buckets["late"].values())
        distinct = len(set(buckets["early"]) | set(buckets["late"]))
        # shallow pool = few distinct champions across many games
        shallow = distinct / season_total if season_total else 1
        if shallow < 0.45:
            top = (set(buckets["early"]) | set(buckets["late"]))
            out.append({
                "player": player, "games": season_total, "distinct_champions": distinct,
                "pool_ratio": round(shallow, 2),
                "signal": f"only {distinct} distinct champions across {season_total} games — by game 3 the pool is empty and the enemy knows exactly what's left",
                "top_picks": [c for c, _ in (buckets['early'] + buckets['late']).most_common(4)],
            })
    return sorted(out, key=lambda x: x["pool_ratio"])
