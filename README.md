# MirrorDraft

**The scouting report your opponent would write about you — before they write it.**

**Live: [mirrordraft.vercel.app](https://mirrordraft.vercel.app)** — landing · the tool itself is at **[/app](https://mirrordraft.vercel.app/app)**

Cloud9 x JetBrains "Sky's The Limit" Hackathon 2026 — Category 2: LoL Macro Scouting & Draft Management.

## What it does

Every scouting tool tells you about the enemy. MirrorDraft inverts the mirror: it generates the exact report the enemy coach would write about *your* team — where you're predictable, what the league already bans against you, which players run out of champion pool in long fearless series — and tells you where to deliberately break pattern.

- **Unpredictability index** — a running 0-100 score on how scoutable your draft openings are
- **Exposures** — the habits the enemy report already contains, each with a pattern-break fix
- **Targeted bans** — the league's collective scouting report on you, quantified
- **Fearless collapse** — the 2026 Fearless Draft signature: comfort-pick depth rises from ~5th-best in game 1 to ~9th-best by game 5. Teams with shallow pools get exposed; now you know which of your players that is
- **Deception watch** — inverted onto opponents: when a team abandons a long-standing pattern, they're counter-scouting. A dropped pattern is a prepared one
- **Series prep** — H2H view: what they attack in you vs what you attack in them, in one screen

Built on official GRID match data (745 pro series, true draft order). Per the hackathon data license, no raw data ships with the app — the deployed build serves aggregate statistics only.


## Judge it in 2 minutes

1. Open **[mirrordraft.vercel.app/app](https://mirrordraft.vercel.app/app)** — Cloud9 Kia's mirror report loads by default (149 real drafts).
2. Read the top exposure card — every claim is computed from official GRID draft-order data, not a model's say-so.
3. Switch the mode selector (top right) to **series prep**, pick **FlyQuest** — the exchange view writes itself: their read on you vs your read on them, with fearless-target flags on shallow-pool players.
4. Scroll to **the fearless collapse** — the killer stat: comfort-pick depth rises from #5.3 in game 1 to #9.0 by game 5 across 745 pro series.

## Run it locally

The live deployment is static and license-safe (aggregates only). The full pipeline requires a local clone of the hackathon GRID data repo (the license forbids redistribution — it is never committed here):

```bash
git clone <the stl-hackathon-2026-grid-starter repo> ../grid-data   # sparse: lol/ + meta/
pip install zstandard fastapi uvicorn
python -m pipeline.griddata    # ingest 745 series (~2 min, parallel)
python -m pipeline.gridmeta    # meta tables
uvicorn server.app:app --port 8321
cd web && npm install && npm run dev   # frontend on :5173, proxying the API
```

## Architecture

```
pipeline/   data ingestion: Leaguepedia (public) + GRID event feeds (official, local-only)
server/     FastAPI — /api/mirror /api/deception /api/h2h
web/        React+vite — the mirror interface (deployed static with precomputed aggregates)
```

