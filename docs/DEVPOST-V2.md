# MirrorDraft — Devpost submission v2 (killer-stat-first)

## Tagline
The scouting report your opponent would write about you — first. Measured on 745 real pro series.

## The one number that explains everything

**#9.0.**

By game 5 of a professional series, the average pro is playing their **9th-best champion** — up from 5th-best in game 1. We know because we measured every one of the 745 pro series in the official GRID data, in true draft order. Under 2026 fearless rules — champions can't repeat within a series — being predictable doesn't just cost you; it compounds, game by game, until your shallowest player is standing there empty-handed. And every team can now see exactly which of their players that is.

Every scouting tool ever built answers "what does the enemy do?" MirrorDraft inverts the mirror: it shows you what the enemy's scouting report on **you** already says — and where to break pattern before they exploit it.

## Inspiration

Pro teams employ analysts to answer one question — "what do they know about us?" — yet every public tool answers the other one. Meanwhile the fearless format turned predictability from a weakness into a countdown. We built the mirror.

## What it does

Feed it a pro team's match history (official GRID event data, true pick/ban order) and it writes the report the enemy coach already has:

- **Unpredictability index** (0–100): how scoutable your draft openings are — one number a coach tracks series over series
- **Exposures**: the habits the enemy report already contains — first-pick tells, pick-timing leaks, respect-ban taxes — each with a concrete pattern-break fix
- **Targeted bans**: what the whole league bans against you, quantified — their collective scouting report, free
- **Fearless collapse**: per-player champion-pool depth as series lengthen — names which of your players empties first
- **Deception watch**: inverted onto opponents — when a team abandons a long-standing pattern, they're counter-scouting. A dropped pattern is a prepared one
- **Series prep**: H2H — what they attack in you vs what you attack in them, one screen
- **Ask the mirror**: the questions coaches actually ask, answered with evidence attached

## Proof, not promises

| Claim | Evidence |
|---|---|
| Real data, real scale | 745 pro series ingested from official GRID feeds — true draft order reconstructed and validated against the 20-actions-per-draft structure |
| The killer stat is reproducible | Comfort-pick depth curve (5th-best → 9th-best across games 1–5) computed deterministically, visible on the live app |
| Honesty over features | The most important commit **deletes a metric** — public datasets store picks in role order, not draft order; a scouting tool wrong about draft order is worse than none, so the metric built on it died |
| License-compliant by architecture | GRID license forbids redistribution — so the deployed app serves aggregate statistics only. Zero raw data ships |
| Judge it yourself in 2 minutes | Live app loads Cloud9 Kia's mirror report (149 real drafts) by default — link below |

## JetBrains in the workflow

PyCharm Professional: SQL-in-Python validation against the live schema, database tooling on the GRID sqlite ingest, IDE-driven refactoring of the draft-grouping logic. A **Junie agent iteration wrote the pipeline's pytest suite and found two real bugs** in the hand-built pipeline — draft-ordering and cross-game contamination — in its own write-run-fix loop. Tests green, full session captures committed: `.idea/` config, query console artifacts, screenshots — the whole evidence chain is in the repo (docs/AI-WORKFLOW.md).

## How we built it

Data engineering first: zstd-compressed GRID event streams → true draft order via team-picked/team-banned events, grouped per game by timing-gap analysis, validated against known draft structure. Leaguepedia for breadth. FastAPI backend computing deterministic metrics — entropy, concentration, pool-depth curves — React frontend deployed with aggregates only.

## Challenges

Epistemic honesty: killing a metric whose data couldn't support it. Parsing: draft events interleave with thousands of gameplay events — timing-gap grouping solved it. Licensing: making compliance architecture rather than policy.

## What we learned

Being unpredictable is measurable, improvable, and under fearless rules, decisive. Also: the league's ban patterns against you are a free mirror; most teams never look at their own reflection.

## Built with

Python, FastAPI, React, TypeScript, SQLite, GRID open data, Leaguepedia, PyCharm, Junie, Vercel — and Devin (AI software engineer) as primary implementer, documented in the case study.

## Links
- Live app: https://mirrordraft.vercel.app
- Repo: https://github.com/Afar88/mirrordraft
