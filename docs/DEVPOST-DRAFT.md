# MirrorDraft — Devpost submission draft
# (paste-ready; video + final links get inserted before submit)

## Tagline (60 chars)
The scouting report your opponent would write about you — first.

## Elevator pitch
Every scouting tool answers "what does the enemy do?" MirrorDraft inverts the mirror: it shows you exactly what the enemy's scouting report on YOU already says — and where to break pattern before they exploit it.

## Inspiration
In 2026, LoL went fearless: champions can't repeat within a series, so games 3–5 force players off their comfort picks onto their 4th, 5th, 9th-best. Being predictable always cost you; now it compounds. Pro teams employ analysts to answer one question — "what do they know about us?" — and every scouting tool ever built answers the other one. We built the mirror.

## What it does
Feed it a pro team's match history (official GRID event data, true pick/ban order) and it generates the scouting report an enemy coach would write:

- **Unpredictability index** (0–100): how scoutable your draft openings are, in one number a coach can track series over series
- **Exposures**: the habits the enemy report already contains — first-pick tells, pick-timing leaks, respect-ban taxes — each with a concrete pattern-break fix
- **Targeted bans**: what the whole league bans against you, quantified. That's their collective scouting report on you, free
- **Fearless collapse**: per-player champion-pool depth as series lengthen. We measured it: comfort depth rises from ~5th-best in game 1 to ~9th-best by game 5 — and the tool names which of your players empties first
- **Deception watch**: inverted onto opponents — when a team abandons a long-standing pattern, they're counter-scouting. A dropped pattern is a prepared one
- **Series prep**: H2H view — what they attack in you vs what you attack in them, in one screen
- **Ask the mirror**: the questions coaches actually ask, answered with the evidence attached — not another dashboard to decode

## How we built it
Data engineering first: 745 pro series from the official GRID feeds (zstd-compressed event streams), extracting true draft order from team-picked/team-banned events, grouped per game by timing-gap analysis and validated against the 20-actions-per-draft structure. Leaguepedia for breadth — after catching (and deleting metrics over) the fact that public datasets store picks in role order, not draft order. FastAPI backend computing deterministic metrics — entropy, concentration, pool-depth curves — React frontend, deployed with aggregate statistics only, because the GRID license forbids data redistribution and we take that seriously enough to make it architecture.

## JetBrains in the workflow
PyCharm Professional: project inspection with SQL-in-Python validation against the live schema, database tooling connected to the GRID sqlite ingest (query console + introspection), and IDE-driven refactoring of the draft-grouping logic. A Junie agent iteration wrote the pipeline's pytest suite and, in the write-run-fix loop, found and fixed two real bugs in the hand-built pipeline (draft-ordering and cross-game contamination) — tests green, full session captures committed. `.idea/` config, query console artifacts, and screenshots are committed as evidence — full story in the AI-workflow case study (repo: docs/AI-WORKFLOW.md).

## Challenges
The central one was epistemic: the most important commit in the repo *deletes* a metric, because the data behind it couldn't support it. A scouting tool that's wrong about draft order is worse than none. Second: turning zstd event feeds into per-game draft sequences when draft events interleave with thousands of gameplay events — solved with timing-gap grouping validated against known draft structure. Third: license-compliant deployment — the app ships zero raw data, only the aggregates a scouting report would publish.

## What we learned
Being unpredictable is measurable, improvable, and now — under fearless rules — decisive. Also: the league's ban patterns against you are a free mirror; most teams never look at their own reflection.

## Built with
Python, FastAPI, React, TypeScript, SQLite, GRID open data, Leaguepedia, PyCharm, Vercel — and Devin (AI software engineer) as the primary implementer, documented in the case study.

## Links
- Live app: https://mirrordraft.vercel.app
- Repo: https://github.com/Afar88/mirrordraft
- Video: [insert]
