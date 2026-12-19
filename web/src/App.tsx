import { useEffect, useState } from 'react'

function exploitAdvice(e: any, team: string): string {
  const ch = e.champion || ''
  const pct = e.rate ? Math.round(e.rate * 100) : 0
  switch (e.kind) {
    case 'firstpick':
      return `Their draft starts with ${ch} in ${pct}% of games — you know their opener before the draft begins. Prep level-1 around it and aim first bans at its best partners.`
    case 'targetban':
      return `${ch} is already banned against them ${pct}% of the time — their best weapon is usually gone for free. Spend your bans elsewhere.`
    case 'early':
      return `${ch} comes early in their drafts — read the comp by pick 2-3 and counter-ban the pieces that complete it.`
    case 'late':
      return `${ch} is their saved counter — never blind-pick the matchup that triggers it.`
    default:
      return 'A repeated habit is a free edge — prep the punish.'
  }
}

// data source: live API locally, precomputed aggregate JSON when deployed static.
// only aggregate statistics ship in the static build — never raw match data.
const slug = (name: string) => name.toLowerCase().replace(/ /g, '-')
async function fetchJSON(path: string, staticPath: string) {
  try {
    const r = await fetch(path)
    if (r.ok) return await r.json()
    throw new Error('api unavailable')
  } catch {
    const r2 = await fetch(staticPath)
    if (!r2.ok) throw new Error('no data')
    return r2.json()
  }
}

type Exposure = { severity: string; what: string; enemy_plan: string; fix: string }
type FirstPick = {
  drafts: number; top_first_pick: string; top_rate: number; entropy: number;
  distinct: number; top5: [string, number][];
  evidence?: { champion: string; series: string; game: string; side: string }[]
}
type Report = {
  team: string; unpredictability_index: number; verdict: string; drafts_analyzed: number;
  first_pick: FirstPick;
  targeted_bans: { games: number; most_targeted: [string, number, number][] };
  pick_positions: Record<string, { games: number; avg_pick_slot: number; early_rate: number; late_rate: number }>;
  exposures: Exposure[];
  fearless_collapse: Record<string, { series: number; new_champion_rate: number; avg_comfort_depth: number }>;
  shallow_pools: { player: string; games: number; distinct_champions: number; pool_ratio: number; signal: string; top_picks: string[] }[];
  ban_habits?: { champion: string; games: number; rate: number }[];
}

function coachAnswers(report: Report): { q: string; a: string }[] {
  const out: { q: string; a: string }[] = []
  const fp = report.first_pick
  out.push({
    q: `What is ${report.team}'s opening move?`,
    a: fp.top_rate >= 0.15
      ? `${fp.top_first_pick}, ${(fp.top_rate * 100).toFixed(0)}% of the time across ${fp.drafts} drafts. That's a bankable tell — prep around it.`
      : `No bankable tell — ${fp.distinct} distinct first picks across ${fp.drafts} drafts (most common: ${fp.top_first_pick}, only ${(fp.top_rate * 100).toFixed(0)}%). Their openings are close to random.`
  })
  if (report.ban_habits && report.ban_habits.length) {
    const b = report.ban_habits[0]
    out.push({
      q: `What does ${report.team} fear?`,
      a: `They ban ${b.champion} in ${(b.rate * 100).toFixed(0)}% of their drafts${report.ban_habits.length > 1 ? `, then ${report.ban_habits[1].champion} (${(report.ban_habits[1].rate * 100).toFixed(0)}%)` : ''}. A team's bans are its fears — their preferred comps can't handle these.`
    })
  }
  const tb = report.targeted_bans.most_targeted[0]
  if (tb) {
    out.push({
      q: `What is ${report.team}'s most feared weapon?`,
      a: `${tb[0]} — opponents spend a ban on it in ${(tb[2] * 100).toFixed(0)}% of games (${tb[1]} times). The whole league has voted: that's the thing they don't want to play against.`
    })
  }
  if (report.shallow_pools.length) {
    const p = report.shallow_pools[0]
    out.push({
      q: `Who collapses first in a long series?`,
      a: `${p.player} — only ${p.distinct_champions} distinct champions across ${p.games} games. In a fearless series that goes to game 4-5, the pool is empty and the enemy already knows what's left: ${p.top_picks.join(', ')}.`
    })
  }
  const deep = report.fearless_collapse['game5'] || report.fearless_collapse['game4']
  if (deep) {
    out.push({
      q: `How badly does fearless hurt ${report.team}?`,
      a: `By game ${report.fearless_collapse['game5'] ? '5' : '4'}, the average pick is a player's #${deep.avg_comfort_depth.toFixed(0)} comfort champion — deep into unfamiliar territory. Every long series is a pool-depth test.`
    })
  }
  return out
}
type Teams = { teams: { name: string; series: number }[] }

const VERDICT_COPY: Record<string, string> = {
  GHOST: 'Your first-pick patterns are close to random. Enemy scouts have almost nothing on your opening move.',
  SLIPPERY: 'You mix up your opening picks well. A few habits exist, but nothing a scout can bank on.',
  PATTERNED: 'Clear habits in your opening picks. A prepared opponent can read your draft before it starts.',
  TELEGRAPHED: 'Your first picks are highly predictable. Enemy coaches already know how your drafts begin.',
}

function Gauge({ value }: { value: number }) {
  const r = 62, c = 2 * Math.PI * r
  const frac = value / 100
  const color = value > 85 ? '#3ddc97' : value > 70 ? '#4aa3ff' : value > 50 ? '#ffb454' : '#ff5470'
  return (
    <div className="gauge">
      <svg width="150" height="150">
        <circle cx="75" cy="75" r={r} fill="none" stroke="#1c2745" strokeWidth="11" />
        <circle cx="75" cy="75" r={r} fill="none" stroke={color} strokeWidth="11"
          strokeDasharray={`${frac * c} ${c}`} strokeLinecap="round" />
      </svg>
      <div className="gauge-center">
        <div className="gauge-num" style={{ color }}>{value}</div>
        <div className="gauge-label">unpredictable</div>
      </div>
    </div>
  )
}

function Slots({ avg }: { avg: number }) {
  const active = Math.round(avg)
  return (
    <div className="slotbar">
      {[1, 2, 3, 4, 5].map(i => <div key={i} className={`slot ${i === active ? 'on' : ''}`} />)}
      <span style={{ fontSize: 12, color: 'var(--dim)', marginLeft: 6 }}>{avg.toFixed(1)}</span>
    </div>
  )
}

export default function App() {
  const [teams, setTeams] = useState<{ name: string; series: number }[]>([])
  const [team, setTeam] = useState('Cloud9 Kia')
  const [opp, setOpp] = useState('')
  const [mode, setMode] = useState<'mirror' | 'h2h'>('mirror')
  const [report, setReport] = useState<Report | null>(null)
  const [oppReport, setOppReport] = useState<Report | null>(null)
  const [deception, setDeception] = useState<{ dropped_first_picks: { champion: string; baseline_first_picks: number; signal: string }[] } | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchJSON('/api/teams', '/data/teams.json').then((d: Teams) => setTeams(d.teams)).catch(() => {})
  }, [])

  useEffect(() => {
    setLoading(true)
    fetchJSON(`/api/mirror/${encodeURIComponent(team)}`, `/data/mirror-${slug(team)}.json`)
      .then(d => { setReport(d); setLoading(false) })
      .catch(() => setLoading(false))
    fetchJSON(`/api/deception/${encodeURIComponent(team)}`, `/data/deception-${slug(team)}.json`)
      .then(setDeception).catch(() => {})
  }, [team])

  useEffect(() => {
    if (!opp) { setOppReport(null); return }
    fetchJSON(`/api/mirror/${encodeURIComponent(opp)}`, `/data/mirror-${slug(opp)}.json`)
      .then(setOppReport).catch(() => {})
  }, [opp])

  const positions = report
    ? Object.entries(report.pick_positions).sort((a, b) => b[1].games - a[1].games).slice(0, 10)
    : []

  return (
    <>
      <header>
        <svg className="logo" viewBox="0 0 32 32"><rect width="32" height="32" rx="7" fill="#0a0e1a"/><path d="M16 5v22M16 5l9 5v12l-9 5M16 5L7 10v12l9 5" stroke="#4aa3ff" strokeWidth="2" fill="none" strokeLinejoin="round"/></svg>
        <div className="brand">Mirror<span>Draft</span></div>
        <div className="tagline">the scouting report your opponent would write about you — before they write it</div>
        <div className="header-right">
          {mode === 'h2h' && (
            <select value={opp} onChange={e => setOpp(e.target.value)}>
              <option value="">choose opponent…</option>
              {teams.filter(t => t.name !== team && t.series >= 5).map(t => <option key={t.name} value={t.name}>{t.name}</option>)}
            </select>
          )}
          <select value={team} onChange={e => setTeam(e.target.value)}>
            {[team, ...teams.map(t => t.name).filter(n => n !== team)].map(n => <option key={n} value={n}>{n}</option>)}
          </select>
          <select value={mode} onChange={e => setMode(e.target.value as 'mirror' | 'h2h')}>
            <option value="mirror">self-scout</option>
            <option value="h2h">series prep</option>
          </select>
        </div>
      </header>
      <main>
        {loading && <div className="loading">Scouting {team} the way their opponents do…</div>}
        {!loading && report && mode === 'h2h' && (
          <>
            {!opp && <div className="loading">Choose an opponent above — the series prep writes itself.</div>}
            {opp && !oppReport && <div className="loading">Scouting {opp}…</div>}
            {opp && oppReport && (
              <>
                <div className="section-title">Series prep — {report.team} vs {oppReport.team}</div>
                <div className="hero-row">
                  {[{ r: report, label: 'you' }, { r: oppReport, label: 'them' }].map(({ r, label }) => (
                    <div key={label} className="gauge-card">
                      <Gauge value={r.unpredictability_index} />
                      <div>
                        <div className="verdict" style={{ fontSize: 20 }}>{r.team}</div>
                        <div className="verdict-sub">
                          {label === 'you' ? `${r.verdict} — this is what they see when they scout you`
                            : `${r.verdict} — this is what you see when you scout them`}
                          {' '}· {r.drafts_analyzed} drafts
                        </div>
                      </div>
                    </div>
                  ))}
                </div>

                <div className="section-title">The exchange — what they attack in you vs what you attack in them</div>
                <div className="exposure-grid">
                  <div>
                    <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--red)', marginBottom: 10 }}>THEIR READ ON YOU</div>
                    {report.exposures.slice(0, 3).map((e, i) => (
                      <div key={i} className={`exposure ${e.severity}`} style={{ marginBottom: 10 }}>
                        <div className="exposure-what" style={{ fontSize: 14 }}>{e.what}</div>
                        <div className="exposure-fix"><b>Deny it:</b> {e.fix}</div>
                      </div>
                    ))}
                  </div>
                  <div>
                    <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--green)', marginBottom: 10 }}>YOUR READ ON THEM</div>
                    {oppReport.exposures.slice(0, 3).map((e, i) => (
                      <div key={i} className={`exposure ${e.severity}`} style={{ marginBottom: 10, borderLeftColor: 'var(--green)' }}>
                        <div className="exposure-what" style={{ fontSize: 14 }}>{e.what.replace(/against you/g, `against ${oppReport.team}`).replace(/When you pick/g, `When they pick`).replace(/your counter-pick/g, 'their counter-pick')}</div>
                        <div className="exposure-fix" style={{ background: '#4aa3ff12', color: 'var(--blue)' }}><b>Exploit it:</b> {exploitAdvice(e, oppReport.team)}</div>
                      </div>
                    ))}
                    {oppReport.shallow_pools.slice(0, 2).map(p => (
                      <div key={p.player} className="exposure high" style={{ marginBottom: 10 }}>
                        <span className="sev high">fearless target</span>
                        <div className="exposure-what" style={{ fontSize: 14 }}>{p.player}: {p.signal}</div>
                        <div className="exposure-fix" style={{ background: '#ff547012', color: 'var(--red)' }}><b>Series plan:</b> drag it to game 4-5 — their pool empties first. Top picks: {p.top_picks.join(', ')}</div>
                      </div>
                    ))}
                  </div>
                </div>
              </>
            )}
          </>
        )}
        {!loading && report && mode === 'mirror' && (
          <>
            <div className="hero-row">
              <div className="gauge-card">
                <Gauge value={report.unpredictability_index} />
                <div>
                  <div className="verdict">{report.verdict}</div>
                  <div className="verdict-sub">{VERDICT_COPY[report.verdict]}</div>
                </div>
              </div>
            </div>

            <div className="stat-strip">
              <div className="stat"><div className="stat-num">{report.drafts_analyzed}</div><div className="stat-label">pro drafts analyzed</div></div>
              <div className="stat"><div className="stat-num">{report.first_pick.distinct}</div><div className="stat-label">distinct first picks</div></div>
              <div className="stat"><div className="stat-num">{report.first_pick.top_first_pick}</div><div className="stat-label">most common opener ({(report.first_pick.top_rate * 100).toFixed(0)}%)</div></div>
              <div className="stat"><div className="stat-num">{report.targeted_bans.most_targeted[0]?.[0] ?? '—'}</div><div className="stat-label">most banned against you</div></div>
            </div>

            <div className="section-title">Where you're exposed — what the enemy report already says</div>
            <div className="exposure-grid">
              {report.exposures.map((e, i) => (
                <div key={i} className={`exposure ${e.severity}`}>
                  <span className={`sev ${e.severity}`}>{e.severity}</span>
                  <div className="exposure-what">{e.what}</div>
                  <div className="exposure-enemy">🎯 Enemy plan: {e.enemy_plan}</div>
                  <div className="exposure-fix"><b>Break the pattern:</b> {e.fix}</div>
                </div>
              ))}
            </div>

            <div className="section-title">What the league bans against you — their collective scouting report</div>
            <div className="ban-row">
              {report.targeted_bans.most_targeted.slice(0, 6).map(([ch, n, rate]) => (
                <div key={ch} className="ban-chip">
                  <div className="ban-champ">{ch}</div>
                  <div className="ban-rate">{(rate * 100).toFixed(0)}%</div>
                  <div className="ban-note">{n} bans</div>
                </div>
              ))}
            </div>

            <div className="section-title">Pick-position habits — when in the draft each champion appears</div>
            <table className="champ-table">
              <thead><tr><th>Champion</th><th>Games</th><th>Typical slot</th><th>Habit</th></tr></thead>
              <tbody>
                {positions.map(([ch, d]) => {
                  const habit = d.early_rate >= 0.6 ? 'early' : d.late_rate >= 0.6 ? 'late' : 'flex'
                  return (
                    <tr key={ch}>
                      <td className="champ-name">{ch}</td>
                      <td>{d.games}</td>
                      <td><Slots avg={d.avg_pick_slot} /></td>
                      <td><span className={`tag ${habit}`}>{habit === 'early' ? 'early-first tell' : habit === 'late' ? 'saved counter' : 'flex'}</span></td>
                    </tr>
                  )
                })}
              </tbody>
            </table>

            <div className="section-title">The fearless collapse — how deep your pool runs as series go long</div>
            <div className="ban-row">
              {Object.entries(report.fearless_collapse).filter(([, d]) => d.series >= 3).map(([g, d]) => (
                <div key={g} className="ban-chip">
                  <div className="ban-champ">{g.replace('game', 'Game ')}</div>
                  <div className="ban-rate" style={{ color: d.avg_comfort_depth > 7 ? 'var(--red)' : d.avg_comfort_depth > 6 ? 'var(--amber)' : 'var(--green)' }}>
                    #{d.avg_comfort_depth.toFixed(1)}
                  </div>
                  <div className="ban-note">avg comfort pick depth · {d.series} series</div>
                </div>
              ))}
            </div>

            {report.shallow_pools.length > 0 && (
              <>
                <div className="section-title">Shallow pools — who gets exposed in long series</div>
                <table className="champ-table">
                  <thead><tr><th>Player</th><th>Games</th><th>Champion pool</th><th>Top picks</th><th>Exposure</th></tr></thead>
                  <tbody>
                    {report.shallow_pools.map(p => (
                      <tr key={p.player}>
                        <td className="champ-name">{p.player}</td>
                        <td>{p.games}</td>
                        <td>{p.distinct_champions} champions</td>
                        <td style={{ color: 'var(--dim)', fontSize: 13 }}>{p.top_picks.join(', ')}</td>
                        <td><span className={`tag ${p.pool_ratio < 0.2 ? 'early' : 'late'}`}>{p.pool_ratio < 0.2 ? 'shallow' : 'narrow'}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </>
            )}

            {deception && deception.dropped_first_picks.length > 0 && (
              <>
                <div className="section-title">Ask the mirror — the questions coaches actually ask</div>
            <div className="exposure-grid">
              {coachAnswers(report).map((qa, i) => (
                <div key={i} className="exposure" style={{ borderLeftColor: 'var(--blue)' }}>
                  <div className="exposure-what" style={{ fontSize: 14, color: 'var(--blue)' }}>{qa.q}</div>
                  <div className="exposure-enemy" style={{ color: 'var(--text)', fontSize: 13.5 }}>{qa.a}</div>
                </div>
              ))}
            </div>

            <div className="section-title">Deception watch — patterns {report.team} just abandoned</div>
                <div className="exposure-grid">
                  {deception.dropped_first_picks.map(d => (
                    <div key={d.champion} className="exposure medium">
                      <span className="sev medium">pattern break</span>
                      <div className="exposure-what">{d.champion}: {d.signal}</div>
                      <div className="exposure-enemy">If this scan were on your opponent, a dropped pattern means one thing: they know you know. Something new is coming.</div>
                    </div>
                  ))}
                </div>
              </>
            )}

            {report.first_pick.evidence && report.first_pick.evidence.length > 0 && (
              <div className="evidence">
                <details>
                  <summary>Evidence: recent drafts where {report.first_pick.top_first_pick} opened</summary>
                  <table className="ev-table">
                    <tbody>
                      {report.first_pick.evidence.map((ev, i) => (
                        <tr key={i}><td>series {ev.series}</td><td>{ev.game}</td><td>{ev.side} side</td><td>{ev.champion}</td></tr>
                      ))}
                    </tbody>
                  </table>
                </details>
              </div>
            )}
          </>
        )}
        <div className="footer-note">Built on official GRID match data · Cloud9 x JetBrains "Sky's The Limit" Hackathon 2026</div>
      </main>
    </>
  )
}
