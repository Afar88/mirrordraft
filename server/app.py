"""MirrorDraft API — the mirror report, deception scan, and H2H prep."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.gridmetrics import (true_first_pick, targeted_bans,
                                  pick_position_profile, drafts_for_team,
                                  fearless_collapse, player_fearless_exposure)
from pipeline.griddata import DB

app = FastAPI(title="MirrorDraft")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def conn() -> sqlite3.Connection:
    return sqlite3.connect(DB)


@app.get("/api/teams")
def teams() -> dict:
    c = conn()
    rows = c.execute(
        "SELECT team_name, COUNT(DISTINCT series_id) n FROM grid_drafts "
        "WHERE action='pick' GROUP BY team_name ORDER BY n DESC").fetchall()
    return {"teams": [{"name": r[0], "series": r[1]} for r in rows]}


def pick_entropy_parts(c: sqlite3.Connection, team: str) -> dict:
    fp = true_first_pick(c, team)
    tb = targeted_bans(c, team)
    pp = pick_position_profile(c, team)
    return fp, tb, pp


def ban_habits(c: sqlite3.Connection, team: str) -> list:
    """What the team itself bans most often — a team's bans reveal what it fears."""
    games = drafts_for_team(c, team)
    from collections import Counter
    bc: Counter = Counter()
    total = 0
    for g in games:
        total += 1
        bc.update(b["champion"] for b in g["my_bans"])
    return [{"champion": ch, "games": n, "rate": round(n / total, 3)}
            for ch, n in bc.most_common(8)] if total else []


def habits_report(c: sqlite3.Connection, team: str) -> dict:
    fp, tb, pp = pick_entropy_parts(c, team)
    if "error" in fp:
        raise HTTPException(404, f"no grid data for {team}")
    # unpredictability index: first-pick entropy drives it, adjusted for diversity
    idx = round(fp["entropy"] * 100)
    verdict = ("GHOST" if idx > 85 else "SLIPPERY" if idx > 70 else
               "PATTERNED" if idx > 50 else "TELEGRAPHED")
    # exposure list: things the enemy scouts know
    exposures = []
    if fp["top_rate"] >= 0.15:
        exposures.append({
            "severity": "high" if fp["top_rate"] >= 0.25 else "medium",
            "what": f"Your first pick is {fp['top_first_pick']} in {fp['top_rate']*100:.0f}% of drafts",
            "enemy_plan": f"They can prep level-1 and invade plans around {fp['top_first_pick']} before the draft even starts",
            "fix": "First-pick a flex champion for two series straight — make the old scouting reports worthless",
            "kind": "firstpick", "champion": fp["top_first_pick"], "rate": fp["top_rate"],
        })
    for ch, n, rate in tb["most_targeted"][:2]:
        if rate >= 0.15:
            exposures.append({
                "severity": "high" if rate >= 0.25 else "medium",
                "what": f"The league bans {ch} against you in {rate*100:.0f}% of games ({n} times)",
                "enemy_plan": f"Respect-bans are free information: opponents have decided {ch} is your most dangerous weapon and will keep spending a ban on it",
                "fix": f"Bait it: leave {ch} open in scrims on a second look, so when they stop banning it you punish them — or let them keep paying the tax while your real carries go untouched",
                "kind": "targetban", "champion": ch, "rate": rate,
            })
    early = [(ch, d) for ch, d in pp.items() if d["early_rate"] >= 0.6 and d["games"] >= 8]
    for ch, d in early[:2]:
        exposures.append({
            "severity": "medium",
            "what": f"When you pick {ch}, it comes early — avg slot {d['avg_pick_slot']} over {d['games']} games",
            "enemy_plan": f"By pick 2-3 they already know the comp you're building — their remaining bans hit the pieces that complete it",
            "fix": f"Run {ch} as a late pick for a series. Same champion, broken timing tell — their counter-bans land on nothing",
            "kind": "early", "champion": ch, "rate": d["early_rate"],
        })
    late = [(ch, d) for ch, d in pp.items() if d["late_rate"] >= 0.6 and d["games"] >= 8]
    for ch, d in late[:1]:
        exposures.append({
            "severity": "low",
            "what": f"{ch} is your saved counter-pick — slot {d['avg_pick_slot']} avg over {d['games']} games",
            "enemy_plan": "They know you hold it for last, so they can bait the matchup that triggers it and prep the answer",
            "fix": "Blind-pick it once early — the scout report says it never happens, and wrong-footed enemies draft badly",
            "kind": "late", "champion": ch, "rate": d["late_rate"],
        })
    return {
        "team": team,
        "unpredictability_index": idx,
        "verdict": verdict,
        "drafts_analyzed": fp["drafts"],
        "first_pick": fp,
        "targeted_bans": tb,
        "pick_positions": pp,
        "exposures": exposures,
        "fearless_collapse": fearless_collapse(c, team),
        "shallow_pools": player_fearless_exposure(c, team),
        "ban_habits": ban_habits(c, team),
    }


@app.get("/api/mirror/{team}")
def mirror(team: str) -> dict:
    c = conn()
    return habits_report(c, team)


@app.get("/api/deception/{team}")
def deception(team: str) -> dict:
    """Pattern-break detection: what did this team abandon in their last 5 series?"""
    c = conn()
    games = drafts_for_team(c, team)
    if len(games) < 10:
        raise HTTPException(404, "not enough grid data")
    # order games by series; split recent vs baseline by series_id order
    series_order = sorted({g["series_id"] for g in games})
    recent_series = set(series_order[-5:])
    from collections import Counter
    base_firsts, recent_firsts = Counter(), Counter()
    base_bans, recent_bans = Counter(), Counter()
    for g in games:
        picks = sorted(g["my_picks"], key=lambda a: a["seq"])
        if not picks:
            continue
        first = picks[0]["champion"]
        bans = [b["champion"] for b in g["my_bans"]]
        if g["series_id"] in recent_series:
            recent_firsts[first] += 1
            recent_bans.update(bans)
        else:
            base_firsts[first] += 1
            base_bans.update(bans)
    dropped = []
    for champ, n in base_firsts.most_common(8):
        if n >= 4 and recent_firsts.get(champ, 0) == 0:
            dropped.append({"champion": champ, "baseline_first_picks": n,
                            "signal": f"first-picked {n}x historically, zero times in last 5 series"})
    return {"team": team, "dropped_first_picks": dropped,
            "window": "last 5 series", "note": "a dropped pattern is a prepared one — they know you know"}


@app.get("/api/h2h/{team}/{opp}")
def h2h(team: str, opp: str) -> dict:
    c = conn()
    return {"self": habits_report(c, team), "opponent_mirror": habits_report(c, opp)}


web_dist = Path(__file__).resolve().parent.parent / "web" / "dist"
if web_dist.exists():
    app.mount("/", StaticFiles(directory=web_dist, html=True), name="web")
