"""Predictability metrics — the heart of MirrorDraft.

Every metric answers one question a real scout would write down, and returns
evidence (the games behind the number) so every claim is checkable.
"""
from __future__ import annotations

import math
import sqlite3
from collections import Counter, defaultdict


def entropy(counts: list[int]) -> float:
    """Shannon entropy in bits, normalized to [0,1] by dividing by log2(n_outcomes).

    0.0 = totally predictable (always the same outcome).
    1.0 = maximally unpredictable (uniform over outcomes).
    """
    total = sum(counts)
    if total == 0 or len(counts) <= 1:
        return 0.0
    h = 0.0
    for c in counts:
        if c:
            p = c / total
            h -= p * math.log2(p)
    return h / math.log2(len(counts))


def concentration(counts: list[int]) -> float:
    """Share of the single most common outcome. 1.0 = always the same."""
    total = sum(counts)
    return max(counts) / total if total else 0.0


def load_games(conn: sqlite3.Connection, team: str) -> list[dict]:
    """All games for team, oldest first, with per-team pick/ban orientation."""
    rows = conn.execute(
        "SELECT * FROM games WHERE team1=? OR team2=? ORDER BY dt", (team, team)
    ).fetchall()
    cols = [c[1] for c in conn.execute("PRAGMA table_info(games)")]
    games = []
    for r in rows:
        g = dict(zip(cols, r))
        mine = g["team1"] == team
        g["my_side"] = 1 if mine else 2
        g["my_bans"] = (g["team1bans"] if mine else g["team2bans"] or "").split(",")
        g["my_picks"] = (g["team1picks"] if mine else g["team2picks"] or "").split(",")
        g["opp_bans"] = (g["team2bans"] if mine else g["team1bans"] or "").split(",")
        g["opp_picks"] = (g["team2picks"] if mine else g["team1picks"] or "").split(",")
        g["opp"] = g["team2"] if mine else g["team1"]
        g["win"] = 1 if g["winner"] == g["my_side"] else 0
        g["my_bans"] = [b for b in g["my_bans"] if b]
        g["my_picks"] = [p for p in g["my_picks"] if p]
        games.append(g)
    return games


def first_pick_tell(games: list[dict]) -> dict:
    """How predictable is the first champion a team picks?

    The strongest draft tell: if a scout can guess your first pick, they can
    pre-plan the entire counter-tree.
    """
    firsts = [g["my_picks"][0] for g in games if g["my_picks"]]
    c = Counter(firsts)
    if not firsts:
        return {"error": "no data"}
    top, n = c.most_common(1)[0]
    ev = [{"dt": g["dt"], "opp": g["opp"], "pick": g["my_picks"][0], "win": g["win"]}
          for g in games if g["my_picks"] and g["my_picks"][0] == top][:10]
    return {
        "games": len(firsts),
        "top_first_pick": top,
        "top_rate": round(n / len(firsts), 3),
        "entropy": round(entropy(list(c.values())), 3),
        "distinct_firsts": len(c),
        "top5": c.most_common(5),
        "evidence": ev,
    }


def ban_habit(games: list[dict]) -> dict:
    """Does the team always ban the same champions? Recurring bans are free info."""
    bans = [b for g in games for b in g["my_bans"]]
    c = Counter(bans)
    total = len(games)
    top = [(champ, n, round(n / total, 3)) for champ, n in c.most_common(8)]
    return {"games": total, "top_bans": top,
            "entropy": round(entropy([n for _, n in c.most_common(30)]), 3)}


def player_pools(conn: sqlite3.Connection, team: str, since: str | None = None) -> dict:
    """Champion pool entropy per player — the fearlessness metric.

    Under Fearless Draft rules a shallow pool is a series-losing liability:
    by game 3-4 a predictable player's comfort picks are simply gone.
    """
    sql = """SELECT p.name, p.champion, p.role,
                  CASE WHEN p.side = g.winner THEN 1 ELSE 0 END AS win
           FROM players p JOIN games g ON g.gamekey = p.gamekey
           WHERE p.team=? AND p.champion != ''"""
    args: list = [team]
    if since:
        sql += " AND g.dt >= ?"
        args.append(since)
    rows = conn.execute(sql, args).fetchall()
    per: dict[str, Counter] = defaultdict(Counter)
    wins: dict[str, Counter] = defaultdict(Counter)
    games_played: dict[str, int] = Counter()
    roles: dict[str, str] = {}
    for name, champ, role, win in rows:
        per[name][champ] += 1
        games_played[name] += 1
        if win:
            wins[name][champ] += 1
        roles[name] = role
    out = {}
    for name, counter in sorted(per.items(), key=lambda kv: -games_played[kv[0]])[:7]:
        counts = list(counter.values())
        top, n = counter.most_common(1)[0]
        out[name] = {
            "role": roles[name],
            "games": games_played[name],
            "pool_size": len(counter),
            "entropy": round(entropy(counts), 3),
            "comfort_pick": top,
            "comfort_rate": round(n / games_played[name], 3),
            "comfort_winrate": round(wins[name][top] / n, 3) if n else 0,
            "top5": counter.most_common(5),
        }
    return out


def side_split(games: list[dict]) -> dict:
    """Blue/red side winrate — plus how often the team even plays each side."""
    by_side = {1: [0, 0], 2: [0, 0]}  # side -> [wins, games]
    for g in games:
        by_side[g["my_side"]][1] += 1
        by_side[g["my_side"]][0] += g["win"]
    return {f"side{s}": {"games": v[1], "winrate": round(v[0] / v[1], 3) if v[1] else 0}
            for s, v in by_side.items()}


def pick_order_habit(games: list[dict], conn: sqlite3.Connection, team: str) -> dict:
    """Which roles does the team pick early vs late?

    Always picking bot early (or mid last) is draft-order information a scout
    exploits to time their counter-picks.
    """
    # role per champion per game from players table, joined by order in pick list
    role_rows = conn.execute(
        "SELECT gamekey, name, champion, role FROM players WHERE team=?", (team,)
    ).fetchall()
    champ_role: dict[tuple, str] = {}
    for gk, name, champ, role in role_rows:
        champ_role[(gk, champ)] = role
    # pick slot position (1-5) -> role counter
    slot_roles: dict[int, Counter] = defaultdict(Counter)
    n = 0
    for g in games:
        for i, pick in enumerate(g["my_picks"][:5]):
            role = champ_role.get((g["gamekey"], pick))
            if role:
                slot_roles[i + 1][role] += 1
        n += 1
    out = {}
    for slot in sorted(slot_roles):
        c = slot_roles[slot]
        total = sum(c.values())
        top, cnt = c.most_common(1)[0]
        out[f"slot{slot}"] = {"top_role": top, "rate": round(cnt / total, 3),
                              "entropy": round(entropy(list(c.values())), 3),
                              "dist": c.most_common(5)}
    return out


def comfort_dependency(games: list[dict], conn: sqlite3.Connection, team: str, since: str | None = None) -> dict:
    """Winrate when the star player's comfort pick is banned away vs available.

    The single most exploitable dependency a scout looks for.
    """
    pools = player_pools(conn, team, since=since)
    if not pools:
        return {}
    star = max(pools.items(), key=lambda kv: kv[1]["games"] * kv[1]["comfort_rate"])
    name, info = star
    comfort = info["comfort_pick"]
    with_c = [g for g in games if comfort in g["my_picks"]]
    banned = [g for g in games if comfort in g["opp_bans"]]
    neither = [g for g in games if comfort not in g["my_picks"] and comfort not in g["opp_bans"]]
    def wr(gs):
        return round(sum(g["win"] for g in gs) / len(gs), 3) if gs else None
    return {
        "player": name, "champion": comfort,
        "winrate_when_picked": wr(with_c), "games_picked": len(with_c),
        "winrate_when_banned_away": wr(banned), "games_banned": len(banned),
        "winrate_otherwise": wr(neither), "games_neither": len(neither),
        "banned_away_rate": round(len(banned) / len(games), 3) if games else 0,
    }


def deception_scan(games: list[dict], window: int = 12) -> list[dict]:
    """Recent-pattern breaks: what did the team suddenly stop / start doing?

    Inverted, this same scan on an OPPONENT flags when *they* are hiding
    something — the deception detector.
    """
    if len(games) < window * 2:
        return []
    recent, baseline = games[-window:], games[:-window]
    flags = []
    base_firsts = Counter(g["my_picks"][0] for g in baseline if g["my_picks"])
    if base_firsts:
        habit, _ = base_firsts.most_common(1)[0]
        recent_firsts = Counter(g["my_picks"][0] for g in recent if g["my_picks"])
        if habit in (g["my_picks"][0] for g in baseline if g["my_picks"]):
            base_rate = base_firsts[habit] / len(baseline)
            rec_rate = recent_firsts.get(habit, 0) / len(recent)
            if base_rate > 0.2 and rec_rate < base_rate * 0.4:
                flags.append({
                    "type": "abandoned_first_pick",
                    "detail": f"first-picked {habit} in {base_rate:.0%} of all games but "
                              f"{rec_rate:.0%} of the last {window}",
                    "champion": habit,
                })
    base_bans = Counter(b for g in baseline for b in g["my_bans"])
    recent_bans = Counter(b for g in recent for b in g["my_bans"])
    for champ, n in base_bans.most_common(15):
        base_rate = n / len(baseline)
        rec_rate = recent_bans.get(champ, 0) / len(recent)
        if base_rate > 0.25 and rec_rate < base_rate * 0.3:
            flags.append({"type": "abandoned_ban",
                          "detail": f"stopped banning {champ}: {base_rate:.0%} of games "
                                    f"historically, {rec_rate:.0%} recently",
                          "champion": champ})
    return flags


def unpredictability_index(games: list[dict], conn: sqlite3.Connection, team: str) -> dict:
    """The composite score: 0-100, higher = harder to scout. Tracked over windows."""
    fp = first_pick_tell(games)
    bh = ban_habit(games)
    pools = player_pools(conn, team)
    if "error" in fp:
        return {"error": "insufficient data"}
    parts = {
        "first_pick_entropy": fp["entropy"],
        "ban_entropy": bh["entropy"],
        "pool_entropy_avg": round(sum(p["entropy"] for p in pools.values()) / max(len(pools), 1), 3),
    }
    score = round(100 * (0.4 * parts["first_pick_entropy"]
                         + 0.25 * parts["ban_entropy"]
                         + 0.35 * parts["pool_entropy_avg"]), 1)
    return {"score": score, "parts": parts,
            "verdict": ("largely unpredictable" if score > 65
                        else "readable with effort" if score > 45
                        else "a scout's dream — predictable")}
