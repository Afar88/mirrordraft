# How AI built MirrorDraft — the workflow case study

*Submission companion for the "Best AI-Powered Workflow Story" prize.*

## The honest version

MirrorDraft was designed, built, data-verified, and deployed by an AI software
engineer (Devin, Cognition AI) working with a human director, inside JetBrains
tooling — in about five hours of wall-clock time on the first day.

The human's role across the whole build: **eleven decisions**. Everything else —
the data engineering, the metrics, the API, the interface, the deployment, this
document — was machine-written, with the human steering and vetoing.

## The workflow, as it actually happened

1. **Concept by conversation.** The product idea — a self-scouting engine that
   shows a team the report its enemies would write about it — came out of a
   structured diverge/converge loop: the AI surveyed what every other public
   hackathon repo was building (six repos, all opponent-focused dashboards),
   identified the gap nobody was touching (the mirror), and pitched it. The
   human sharpened it with four additions (running index, deception detection,
   the 2026 fearless timing hook, data-first verification) and said "do all
   four and everything."

2. **Data verification before code.** The first build step was not code — it
   was falsification. Can we actually get true draft order for pro matches?
   The public datasets (Leaguepedia) turned out to store picks in *role order*,
   not draft order — a trap that would have silently corrupted every
   sequencing metric. The AI caught this by testing the data against a known
   impossibility (top lane picked first in 100% of games), deleted the
   wrong metrics rather than ship them, and moved the sequencing analysis
   onto the official GRID event feeds, where picks and bans are recorded in
   true order. The repo's commit history shows the deletion — honesty as a
   versioned artifact.

3. **GRID ingestion as an engineering problem.** 745 series of zstd-compressed
   event feeds, draft events interleaved with thousands of in-game events.
   The pipeline groups draft actions into per-game drafts by timing gaps
   (validated against the known 20-actions-per-draft structure), parallelizes
   extraction across 6 workers with a substring prefilter (37 minutes became
   2), and ingests only into a local, gitignored sqlite — because the data
   license forbids redistribution, and the deployed product therefore serves
   precomputed *aggregate statistics only*. License compliance is an
   architectural constraint in this project, not an afterthought.

4. **Metrics with citations.** Every number the product shows — the
   unpredictability index, targeted-ban rates, pick-position profiles, the
   fearless collapse curve — is computed by inspected, committed code in
   `pipeline/`, not by a model's say-so. The AI's role in analysis was
   framing the questions; the answers are deterministic queries.

5. **The interface, then the loop.** A React+Vite front end and FastAPI
   backend were built, smoke-tested with headless-browser screenshots on
   every iteration (each visual regression was caught by looking at the
   actual rendered page, not by reading code), deployed to production the
   same day, and iterated in place.

## Where JetBrains fits

The project is developed inside **PyCharm** (JetBrains IDE) — project
inspection, refactoring, and the Python pipeline work — with **Junie**,
JetBrains' coding agent, used for in-IDE iteration once the hackathon trial
licenses arrived. The IDE isn't decorative: the multi-file restructure of the
draft-grouping logic and the sqlite schema migrations were done through
PyCharm's refactoring and database tooling. [Screenshots in docs/jetbrains/]

## What we actually learned about AI-built software

- **The highest-value AI behavior was deletion.** The most important commit
  in this repo removes a metric. An AI that optimizes for shipping would have
  kept the role-ordered "draft order" analysis and produced confident,
  wrong scouting reports. The workflow that wins is the one with
  falsification built in.
- **Data licenses shape architecture.** Because GRID data can't be
  redistributed, the product is split into a local ingestion side (machine-
  only) and a static deployment serving aggregates. The constraint produced
  a better product: the deployed site is fast, free, and immune to data
  pipeline rot.
- **Speed isn't the story; verification is.** Five hours to a deployed
  product is only interesting because every layer was machine-verified —
  screenshots of the real UI, real GRID series sanity-checked against known
  draft structure, real numbers audited against raw events. AI speed without
  verification is just faster failure.

## Reproducing the audit

Every claim in this document is checkable in the repo:

- `git log` — the metric deletion commit, the ingestion parallelization, each deploy
- `pipeline/` — deterministic metric code
- `docs/jetbrains/` — IDE usage captures
- the live deployment — the numbers themselves
