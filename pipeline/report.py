"""The mirror report — the scouting report your opponent would write about you.

Generates a structured analysis: what a rival scout knows, how much of your game
is readable, where you're exploitable, and what to deliberately change.
Every claim carries evidence.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from .metrics import (ban_habit, comfort_dependency, deception_scan,
                      first_pick_tell, load_games, pick_order_habit,
                      player_pools, side_split, unpredictability_index)


def mirror_report(conn: sqlite3.Connection, team: str, since: str | None = None) -> dict:
    games = load_games(conn, team)
    if since:
        games = [g for g in games if (g["dt"] or "") >= since]
    if len(games) < 10:
        return {"error": f"only {len(games)} games — need at least 10 for credible scouting"}

    fp = first_pick_tell(games)
    bh = ban_habit(games)
    pools = player_pools(conn, team, since=since)
    sides = side_split(games)
    order = pick_order_habit(games, conn, team)
    dep = comfort_dependency(games, conn, team, since=since)
    decep = deception_scan(games)
    idx = unpredictability_index(games, conn, team)

    exposures = []
    if fp.get("top_rate", 0) > 0.25:
        exposures.append({
            "severity": "high",
            "what": f"first-pick tell: {fp['top_first_pick']} opens your draft {fp['top_rate']:.0%} of the time",
            "enemy_plan": "they pre-build the counter-tree for that pick before the series starts",
            "fix": "rotate first picks across roles for two series straight — even at a small comfort cost",
        })
    for name, p in pools.items():
        if p["comfort_rate"] > 0.3 and p["games"] >= 8:
            exposures.append({
                "severity": "high" if p["comfort_rate"] > 0.4 else "medium",
                "what": f"{name} plays {p['comfort_pick']} in {p['comfort_rate']:.0%} of games",
                "enemy_plan": f"one ban removes {p['comfort_pick']}; under Fearless rules the pool collapses further each game",
                "fix": f"{name} needs two more stage-ready picks at {p['comfort_pick']}'s comfort level",
            })
    if dep and dep.get("winrate_when_picked") is not None and dep.get("winrate_when_banned_away") is not None:
        delta = dep["winrate_when_picked"] - dep["winrate_when_banned_away"]
        if delta > 0.15 and dep["games_banned"] >= 4:
            exposures.append({
                "severity": "high",
                "what": f"team winrate drops {delta:.0%} when {dep['champion']} is banned away "
                        f"({dep['winrate_when_picked']:.0%} with it, {dep['winrate_when_banned_away']:.0%} without)",
                "enemy_plan": f"{dep['champion']} is a free ban against you — opponents already ban it in {dep['banned_away_rate']:.0%} of games",
                "fix": "practice the fallback compositions until the drop-off disappears, or the ban is free value for them",
            })
    # NOTE: draft-order exposures require true pick order (GRID event data).
    # Leaguepedia stores picks in role order — deriving sequencing from it is wrong.

    return {
        "team": team,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "games_analyzed": len(games),
        "window": f"{games[0]['dt'][:10]} → {games[-1]['dt'][:10]}",
        "unpredictability": idx,
        "first_pick": fp,
        "bans": bh,
        "players": pools,
        "sides": sides,
        "pick_order": order,
        "comfort_dependency": dep,
        "pattern_breaks": decep,
        "exposures": sorted(exposures, key=lambda e: 0 if e["severity"] == "high" else 1),
    }


def render_text(report: dict) -> str:
    """Human-readable mirror report — the deliverable a coach reads."""
    if "error" in report:
        return report["error"]
    r = report
    lines = [
        f"MIRROR REPORT — {r['team']}",
        f"the scouting report your opponent would write about you",
        f"{r['games_analyzed']} games · {r['window']}",
        "",
        f"UNPREDICTABILITY INDEX: {r['unpredictability']['score']}/100 — {r['unpredictability']['verdict']}",
        "",
        "WHAT THEY KNOW ABOUT YOU",
    ]
    fp = r["first_pick"]
    lines.append(f"· most-opened role pick: {fp['top_first_pick']} appears in {fp['top_rate']:.0%} of games "
                 f"(entropy {fp['entropy']}) — rotation: "
                 + ", ".join(f"{c} {n}x" for c, n in fp["top5"][:3]))
    for name, p in list(r["players"].items()):
        lines.append(f"· {name} ({p['role']}): pool {p['pool_size']} champs over {p['games']} games, "
                     f"{p['comfort_pick']} at {p['comfort_rate']:.0%} "
                     f"(winrate on it {p['comfort_winrate']:.0%})")
    dep = r.get("comfort_dependency") or {}
    if dep.get("winrate_when_picked") is not None:
        lines.append(f"· ban leverage: {dep['champion']} banned away in {dep['banned_away_rate']:.0%} of games — "
                     f"you win {dep['winrate_when_picked']:.0%} with it, {dep['winrate_when_banned_away']:.0%} without")
    lines += ["", "WHERE YOU'RE EXPOSED"]
    if not r["exposures"]:
        lines.append("· nothing structural — you're harder to read than most")
    for e in r["exposures"]:
        lines.append(f"[{e['severity'].upper()}] {e['what']}")
        lines.append(f"   their plan: {e['enemy_plan']}")
        lines.append(f"   your move: {e['fix']}")
    if r["pattern_breaks"]:
        lines += ["", "YOUR RECENT PATTERN BREAKS (what a sharp scout notices)"]
        for f in r["pattern_breaks"]:
            lines.append(f"· {f['detail']}")
    return "\n".join(lines)


def main() -> None:
    from .dataset import DB
    conn = sqlite3.connect(DB)
    report = mirror_report(conn, "Cloud9", since="2026-01-01")
    print(render_text(report))


if __name__ == "__main__":
    main()
