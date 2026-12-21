import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { CopyStudioPanel, M6ExportPanel, M6PlanBar, copyDraftFromProject } from './m6'
import { ConvertToReelModal } from './convert'

/* M5 local UI. The existing M3/M4 surfaces remain in main.tsx; this module owns
   the Dashboard, Matchup Center and the unified single/carousel editor. */

type Json = Record<string, any>

interface Design {
  accent?: string
  accent2?: string
  background?: string
  surface?: string
  font?: string
  headline_scale?: number
  layout?: string
  branding?: string
  show_numbering?: boolean
  footer_note?: string
  annotation?: string
  kicker?: string
  issue?: string
}

interface Preview {
  id?: string
  index: number
  kind: string
  headline?: string
  html: string
  error?: string
}

interface Slide {
  id: string
  kind: string
  template_key?: string
  config: Json
  headline?: string
  subtitle?: string
  headline_custom?: boolean
  subtitle_custom?: boolean
  design?: Design
  locked?: boolean
  evidence?: Json
  signature?: string
  available?: boolean
  status?: string
  answer?: string
  pair_id?: string
  items?: any[]
  bullets?: any[]
  paragraphs?: string[]
  stats?: Array<{ value: string; label: string }>
  question?: string
  sample?: string
  index?: number
  preview?: Preview
  [key: string]: any
}

interface M5Project {
  id: number
  name: string
  kind: 'single' | 'carousel'
  is_carousel: boolean
  template_key: string
  template: { key: string; name: string; series: string; issue: string; kicker: string; description: string; controls: any[] }
  series: 'wednesday' | 'sunday'
  snapshot_id: number | null
  snapshot_date: string | null
  config: Json
  design: Design
  headline: string
  subtitle: string
  captions: { instagram: string; facebook: string }
  copy_data?: Json
  copy_meta?: any
  headline_alternatives?: string[]
  status?: string
  status_label?: string
  planned_date?: string | null
  archived_at?: string | null
  previous_status?: string
  is_archived?: boolean
  export_versions?: any[]
  suggestions: { headline: string; subtitle: string; captions: { instagram: string; facebook: string } }
  captions_edited: { instagram: boolean; facebook: boolean }
  custom: { headline: boolean; subtitle: boolean }
  evidence: Json
  warnings: string[]
  available: boolean
  claims_stale: boolean
  stale: { is_stale: boolean; reasons: string[]; project_snapshot_id: number | null; current_snapshot_id: number | null }
  render_error: string
  preview_url: string
  created_at: string | null
  updated_at: string | null
  slides: Slide[]
  slide_count: number
  previews: Record<string, Preview | string>
  revisions: Array<{ id: number; kind: string; kind_label: string; note: string; created_at: string | null; headline: string; slide_count: number }>
  exports: Array<{ id: number; url: string | null; path: string; slide_index: number | null; slide_id: string | null; created_at: string | null }>
  options: {
    teams: Array<any>
    players: Array<any>
    weeks: Array<any>
    metrics: Array<{ key: string; label: string }>
    data: Json
  }
}

interface M5SlideMeta {
  id: string
  kind: string
  template_key: string
  headline: string
  locked: boolean
}

const M5_API = '/studio-api/v1/m5'

function getCookie(name: string): string {
  const value = document.cookie.split('; ').find(row => row.startsWith(name + '='))
  return value ? decodeURIComponent(value.split('=').slice(1).join('=')) : ''
}

async function getJSON<T>(path: string): Promise<T> {
  const response = await fetch(path, { credentials: 'same-origin', cache: 'no-store' })
  const text = await response.text()
  let data: any = null
  try { data = text ? JSON.parse(text) : null } catch { data = { error: text } }
  if (!response.ok) throw new Error(data?.error || data?.message || `HTTP ${response.status}`)
  return data as T
}

async function sendJSON<T>(path: string, method: string, payload?: unknown): Promise<T> {
  const response = await fetch(path, {
    method,
    credentials: 'same-origin',
    headers: { 'X-CSRFToken': getCookie('csrftoken'), 'Content-Type': 'application/json' },
    body: JSON.stringify(payload ?? {}),
  })
  const text = await response.text()
  let data: any = null
  try { data = text ? JSON.parse(text) : null } catch { data = { error: text } }
  if (!response.ok) throw new Error(data?.error || data?.message || `HTTP ${response.status}`)
  return data as T
}

const postJSON = <T,>(path: string, payload?: unknown) => sendJSON<T>(path, 'POST', payload || {})

function navigate(path: string) {
  window.history.pushState({}, '', path)
  window.dispatchEvent(new PopStateEvent('popstate'))
}

function Link({ href, children, className = '' }: { href: string; children: React.ReactNode; className?: string }) {
  return <a href={href} className={className} onClick={(event) => { event.preventDefault(); navigate(href) }}>{children}</a>
}

function athensDate(value: string | null | undefined): string {
  if (!value) return 'Never'
  try {
    return new Date(value).toLocaleString('en-GB', { timeZone: 'Europe/Athens', dateStyle: 'medium', timeStyle: 'short' })
  } catch { return value }
}

function athensShort(value: string | null | undefined): string {
  if (!value) return '—'
  try {
    return new Date(value).toLocaleString('en-GB', { timeZone: 'Europe/Athens', dateStyle: 'medium' })
  } catch { return value }
}

function seriesName(series: string): string {
  return series === 'wednesday' ? 'Wednesday · Stat Drop' : 'Sunday · Matchup Watch'
}

function num(value: any, digits = 1, fallback = '—'): string {
  if (value === null || value === undefined || value === '') return fallback
  const number = Number(value)
  return Number.isFinite(number) ? number.toFixed(digits) : fallback
}

function pct(value: any, digits = 1): string {
  if (value === null || value === undefined || value === '') return '—'
  const number = Number(value)
  return Number.isFinite(number) ? `${(number * 100).toFixed(digits)}%` : '—'
}

function signed(value: any, digits = 1): string {
  if (value === null || value === undefined || value === '') return '—'
  const number = Number(value)
  return Number.isFinite(number) ? `${number >= 0 ? '+' : ''}${number.toFixed(digits)}` : '—'
}

function compactNumber(value: any, digits = 1): string {
  if (value === null || value === undefined || value === '') return '—'
  return String(Number(value).toFixed(digits))
}

function useNow() {
  const [now, setNow] = useState(Date.now())
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 60000)
    return () => window.clearInterval(timer)
  }, [])
  return now
}

function StatusDot({ ok, label }: { ok: boolean; label: string }) {
  return <span className={ok ? 'status ok' : 'status bad'}>{label}</span>
}

function SeriesPill({ series }: { series: string }) {
  return <span className={`m5-series-pill ${series}`}>{seriesName(series)}</span>
}

function Panel({ title, meta, children, action }: { title: string; meta?: React.ReactNode; children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <section className="panel">
      <div className="panel-head"><h2>{title}</h2>{action || (meta ? <span>{meta}</span> : null)}</div>
      {children}
    </section>
  )
}

function Empty({ title, children }: { title: string; children?: React.ReactNode }) {
  return <div className="state-card"><strong>{title}</strong>{children && <p>{children}</p>}</div>
}

function ScaledFrame({ html, phone = false, className = '' }: { html: string; phone?: boolean; className?: string }) {
  const hostRef = useRef<HTMLDivElement>(null)
  const [scale, setScale] = useState(0.4)
  useEffect(() => {
    const host = hostRef.current
    if (!host) return
    const update = () => setScale(Math.max(0.08, host.clientWidth / 1080))
    update()
    const observer = new ResizeObserver(update)
    observer.observe(host)
    return () => observer.disconnect()
  }, [])
  if (!html) return <div className={`m5-frame-empty ${className}`}>Preparing preview…</div>
  return (
    <div className={`m5-frame ${phone ? 'phone' : ''} ${className}`} ref={hostRef} style={{ height: `${Math.round(1350 * scale)}px` }}>
      <iframe title="M5 preview" srcDoc={html} style={{ width: 1080, height: 1350, transform: `scale(${scale})`, transformOrigin: 'top left' }} />
    </div>
  )
}

function MiniSlide({ html, label, active, onClick, index, kind }: { html?: string; label: string; active: boolean; onClick: () => void; index: number; kind: string }) {
  return (
    <button type="button" className={`m5-thumb ${active ? 'active' : ''}`} onClick={onClick} title={`${index}. ${label}`}>
      <span className="m5-thumb-canvas">
        {html ? <iframe title={`Thumb ${index}`} srcDoc={html} tabIndex={-1} style={{ width: 1080, height: 1350, transform: 'scale(0.082)', transformOrigin: 'top left' }} /> : <span className="m5-thumb-empty">No preview</span>}
      </span>
      <span className="m5-thumb-meta"><b>{String(index).padStart(2, '0')}</b><span>{kind}</span></span>
      <span className="m5-thumb-label">{label}</span>
    </button>
  )
}

function Spinner({ label = 'Loading…' }: { label?: string }) {
  return <div className="state-card"><span className="m5-spinner" /> {label}</div>
}

function ErrorState({ message, retry }: { message: string; retry?: () => void }) {
  return <div className="state-card error"><strong>Could not load M5 data.</strong><p>{message}</p>{retry && <button className="button" onClick={retry}>Retry</button>}</div>
}

/* --------------------------------------------------------------------------- */
/* Dashboard                                                                   */
/* --------------------------------------------------------------------------- */

interface DashboardPayload {
  season: string | null
  season_label: string | null
  api: { connected: boolean; message: string }
  snapshot: any
  counts: Record<string, number>
  last_sync: string | null
  last_run: { status: string; message: string; started_at: string | null; finished_at: string | null }
  today: string
  next_week: { start: string; end: string; games: MatchupFixture[] }
  warnings: string[]
  stale_notices: string[]
  discoveries: { weights: Record<string, number>; counts: Record<string, number>; candidates: any[] }
  favorites: any[]
  recent_projects: any[]
  actions: Record<string, string>
  content_calendar?: any
}

interface MatchupTeam {
  id: number
  name: string
  short: string
  mark: string
  record: string
  form: string
  win_pct: number | null
  ppp_diff: number | null
}

interface MatchupFixture {
  id: number
  date: string
  date_label: string
  weekday: string
  time_label: string
  round: string
  status: string
  home: MatchupTeam
  away: MatchupTeam
  notes: string[]
  suggested_rank?: number
  ranking?: RankingPayload
}

interface RankingPayload {
  score: number
  components: Record<string, { key: string; label: string; available: boolean; score: number | null; value: string; explanation: string }>
  weights: Record<string, number>
  effective_weights: Record<string, number>
  available_weight: number
}

interface MatchupPayload {
  week: any
  weeks: any[]
  fixtures: MatchupFixture[]
  suggestions: MatchupFixture[]
  unplaced: any[]
  weights: Record<string, number>
  weight_labels: Record<string, string>
  weight_help: Record<string, string>
  notes: string[]
  data: any
}

function DashboardPage() {
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [data, setData] = useState<DashboardPayload | null>(null)
  const [creating, setCreating] = useState('')
  const [actionError, setActionError] = useState('')
  const now = useNow()

  const load = () => {
    setLoading(true); setError('')
    getJSON<DashboardPayload>(`${M5_API}/dashboard/`)
      .then((payload) => { setData(payload); setLoading(false) })
      .catch((exc: Error) => { setError(exc.message); setLoading(false) })
  }
  useEffect(load, [])

  const create = async (single: boolean) => {
    setCreating(single ? 'single' : 'carousel'); setActionError('')
    try {
      const result = await postJSON<{ editor_url: string }>(`${M5_API}/carousels/`, { series: 'wednesday', single })
      navigate(result.editor_url)
    } catch (exc: any) {
      setActionError(exc.message || 'Could not create the Wednesday project.')
      setCreating('')
    }
  }

  if (loading) return <Spinner label="Loading the Studio dashboard…" />
  if (error || !data) return <ErrorState message={error} retry={load} />

  const snapshotAge = data.snapshot?.created_at ? Math.max(0, (now - new Date(data.snapshot.created_at).getTime()) / 3600000) : null
  const offline = !data.api.connected
  return (
    <>
      <div className="page-head m5-dashboard-head">
        <div>
          <div className="eyebrow">Catch &amp; Stats Studio · M7</div>
          <h1>Two series. One evidence desk.</h1>
          <p>Wednesday Stat Drops and Sunday Matchup Watch, built from the frozen validated snapshot. Generate an editable Draft on demand or open a manual workflow below.</p>
        </div>
        <div className="action-row m5-hero-actions">
          <Link href="/generate/wednesday" className="button primary">Generate Wednesday Content</Link>
          <Link href="/generate/sunday" className="button">Generate Sunday Preview</Link>
          <button className="button" onClick={() => create(false)} disabled={!!creating}>{creating === 'carousel' ? 'Building…' : 'Build Wednesday story'}</button>
          <Link href="/matchups" className="button">Matchup Center</Link>
          <Link href="/calendar" className="button">Calendar</Link>
          <Link href="/exports" className="button">Export Center</Link>
        </div>
      </div>
      {actionError && <div className="warning error">{actionError}</div>}
      {data.warnings.length > 0 && <div className="warning-stack">{data.warnings.map((warning) => <div className="warning" key={warning}>{warning}</div>)}</div>}

      <div className="m5-status-grid">
        <div className={`m5-status-card ${offline ? 'bad' : 'ok'}`}>
          <span>API status</span><b>{offline ? 'Cached / offline' : 'Connected'}</b><small>{data.api.message}</small>
        </div>
        <div className="m5-status-card">
          <span>Active season</span><b>{data.season || '—'}</b><small>Resolved from the local data layer</small>
        </div>
        <div className="m5-status-card">
          <span>Last successful sync</span><b>{athensDate(data.last_sync)}</b><small>{data.last_run.status} · snapshot #{data.snapshot?.id ?? '—'}</small>
        </div>
        <div className={`m5-status-card ${snapshotAge !== null && snapshotAge > 24 ? 'warn' : ''}`}>
          <span>Snapshot age</span><b>{snapshotAge === null ? '—' : `${snapshotAge.toFixed(1)}h`}</b><small>{data.snapshot?.quality?.issues?.length ? `${data.snapshot.quality.issues.length} quality issue(s)` : 'No recorded quality issues'}</small>
        </div>
      </div>

      <div className="m5-dashboard-actions">
        <article className="m5-action-card wednesday">
          <span className="m5-action-kicker">Wednesday · Stat Drop</span>
          <h2>Build the weekly story</h2>
          <p>A flexible five-slide story from real Wednesday ideas, or a single image when one chart is enough.</p>
          <div className="m5-action-row">
            <Link href="/generate/wednesday" className="button primary">Generate Wednesday Content</Link>
            <button className="button" onClick={() => create(false)} disabled={!!creating}>{creating === 'carousel' ? 'Building…' : 'Build carousel'}</button>
            <button className="button" onClick={() => create(true)} disabled={!!creating}>{creating === 'single' ? 'Building…' : 'Single image'}</button>
            <Link href="/ideas" className="text-link">Browse ideas →</Link>
          </div>
        </article>
        <article className="m5-action-card sunday">
          <span className="m5-action-kicker">Sunday · Matchup Watch</span>
          <h2>Choose the games first</h2>
          <p>Upcoming Monday–Sunday fixtures, verified ranking evidence and two matchup slides per selected game.</p>
          <div className="m5-action-row">
            <Link href="/generate/sunday" className="button primary">Generate Sunday Preview</Link>
            <Link href="/matchups" className="button">Open Matchup Center</Link>
            <Link href="/create" className="text-link">All creation paths →</Link>
          </div>
        </article>
      </div>

      {data.content_calendar && (
        <div className="m5-dashboard-grid">
          <Panel title="Content calendar · upcoming" meta={`${data.content_calendar.timezone || 'Europe/Athens'} · ${data.content_calendar.today || ''}`} action={<Link href="/calendar" className="text-link">Open calendar →</Link>}>
            {data.content_calendar.upcoming_projects?.length ? (
              <div className="m5-simple-list">
                {data.content_calendar.upcoming_projects.map((project: any) => (
                  <Link href={`/projects/${project.id}`} className="m5-simple-row" key={project.id}>
                    <span className={`m5-chip ${project.series}`}>{project.series === 'wednesday' ? 'Wed' : 'Sun'}</span>
                    <div><b>{project.name}</b><small>{project.planned_date} · {project.status_label} · {project.kind}</small></div>
                    <span>Open →</span>
                  </Link>
                ))}
              </div>
            ) : <Empty title="No scheduled projects yet.">Open the Content Calendar to assign active projects to Wednesday or Sunday slots.</Empty>}
            {data.content_calendar.upcoming_slots?.length > 0 && (
              <div className="m6-dashboard-slots">
                {data.content_calendar.upcoming_slots.slice(0, 4).map((slot: any) => (
                  <span className={`m6-dashboard-slot ${slot.series}`} key={`${slot.date}-${slot.series}`}>{slot.weekday} {slot.date} · {slot.projects.length ? slot.projects.map((p: any) => p.name).join(', ') : 'open'}</span>
                ))}
              </div>
            )}
          </Panel>
          <Panel title="Workflow &amp; export center" meta={`${data.content_calendar.unscheduled_count} unscheduled · ${data.content_calendar.conflicts_count} warning(s)`} action={<Link href="/projects" className="text-link">My Projects →</Link>}>
            <div className="m6-dashboard-statuses">
              {Object.entries(data.content_calendar.status_counts || {}).map(([key, value]) => (
                <Link href={`/projects?status=${key}`} className="m6-dashboard-status" key={key}><b>{String(value)}</b><span>{key.replace('_', ' ')}</span></Link>
              ))}
            </div>
            {data.content_calendar.conflicts?.length > 0 && <div className="warning-stack">{data.content_calendar.conflicts.slice(0, 3).map((row: any) => <div className="warning" key={row.key}><b>{row.title}:</b> {row.message}</div>)}</div>}
            <div className="m6-row-actions"><Link href="/calendar" className="button">Content calendar</Link><Link href="/exports" className="button">Export Center</Link><Link href="/projects" className="button">All projects</Link></div>
          </Panel>
        </div>
      )}

      <div className="m5-dashboard-grid">
        <Panel title="Next Monday–Sunday" meta={`${data.next_week.start} → ${data.next_week.end}`} action={<Link href="/matchups" className="text-link">Open Matchup Center →</Link>}>
          {data.next_week.games.length === 0 ? <Empty title="No confirmed fixtures in this window.">The Matchup Center will show the empty week honestly and let you select another week.</Empty> : (
            <div className="m5-fixture-compact">
              {data.next_week.games.slice(0, 7).map((game) => (
                <div className="m5-fixture-compact-row" key={game.id}>
                  <div className="m5-fixture-date"><b>{game.weekday}</b><span>{game.date_label}</span><small>Round {game.round} · {game.time_label}</small></div>
                  <div className="m5-fixture-teams"><span className="m5-mark">{game.home.mark}</span><b>{game.home.short}</b><em>vs</em><span className="m5-mark away">{game.away.mark}</span><b>{game.away.short}</b></div>
                  <div className="m5-fixture-record"><span>{game.home.record}</span><span>{game.away.record}</span></div>
                </div>
              ))}
            </div>
          )}
        </Panel>
        <Panel title="Discoveries with evidence" meta={`${data.discoveries.counts?.ranked ?? 0} ranked`} action={<Link href="/discover" className="text-link">Discovery console →</Link>}>
          {data.discoveries.candidates.length === 0 ? <Empty title="No discovery candidates yet.">Add data or open the discovery console.</Empty> : (
            <div className="m5-discovery-list">
              {data.discoveries.candidates.map((candidate) => (
                <Link href={candidate.open_url} className="m5-discovery-card" key={candidate.id}>
                  <div className="m5-discovery-top"><span className={`m5-chip ${candidate.series}`}>{candidate.series === 'wednesday' ? 'Stat Drop' : 'Matchup Watch'}</span><b>{candidate.total}</b></div>
                  <h3>{candidate.headline}</h3>
                  <p>{candidate.summary || candidate.subtitle}</p>
                  <div className="m5-discovery-scores">
                    {Object.entries(candidate.scores || {}).slice(0, 3).map(([key, value]) => <span key={key}>{key.replace('_', ' ')} <b>{String(value)}</b></span>)}
                  </div>
                </Link>
              ))}
            </div>
          )}
        </Panel>
      </div>

      <div className="m5-dashboard-grid threes">
        <Panel title="Favorites" meta={`${data.favorites.length}`}>
          {data.favorites.length === 0 ? <Empty title="No favorites yet.">Save an idea from the library or discovery console.</Empty> : (
            <div className="m5-simple-list">
              {data.favorites.map((idea) => (
                <Link href={idea.open_url} className="m5-simple-row" key={idea.id}>
                  <span className={`m5-chip ${idea.series}`}>{idea.series === 'wednesday' ? 'WD' : 'SUN'}</span>
                  <div><b>{idea.title}</b><small>{idea.status.replace(/_/g, ' ')}</small></div>
                  <span>Open →</span>
                </Link>
              ))}
            </div>
          )}
        </Panel>
        <Panel title="Recent projects" meta={`${data.recent_projects.length}`}>
          {data.recent_projects.length === 0 ? <Empty title="No projects yet.">Build a Wednesday story or a Sunday matchup carousel.</Empty> : (
            <div className="m5-simple-list">
              {data.recent_projects.map((project) => (
                <Link href={project.resume_url} className="m5-simple-row" key={project.id}>
                  <span className={`m5-chip ${project.series}`}>{project.kind === 'carousel' ? `${project.slide_count} slides` : 'Single'}</span>
                  <div><b>{project.name}</b><small>Updated {athensDate(project.updated_at)} · snapshot #{project.snapshot_id ?? '—'}</small></div>
                  <span>{project.stale ? 'Review →' : 'Resume →'}</span>
                </Link>
              ))}
            </div>
          )}
        </Panel>
        <Panel title="Data & quality" meta={data.snapshot ? `Snapshot #${data.snapshot.id}` : 'No snapshot'}>
          <dl className="detail-list m5-compact-detail">
            <dt>Teams</dt><dd>{data.counts.teams}</dd>
            <dt>Players</dt><dd>{data.counts.players} · {data.counts.qualified_players} qualified</dd>
            <dt>Completed games</dt><dd>{data.counts.completed_games}</dd>
            <dt>Upcoming</dt><dd>{data.counts.upcoming_games}</dd>
            <dt>Last run</dt><dd>{data.last_run.status} · {athensDate(data.last_run.started_at)}</dd>
          </dl>
          <p className="muted small">{data.last_run.message || 'The validated snapshot remains available if the public API is offline.'}</p>
          <Link href="/data" className="text-link">Open Data Manager →</Link>
        </Panel>
      </div>
    </>
  )
}

/* --------------------------------------------------------------------------- */
/* Matchup Center                                                              */
/* --------------------------------------------------------------------------- */

interface AnalysisPayload {
  ok: boolean
  fixture: MatchupFixture
  ranking: RankingPayload | null
  teams: { home: any; away: any }
  positional_matchups: any[]
  head_to_head: { verified: boolean; meetings: any[]; note: string }
  notes: string[]
}

function ComponentBars({ ranking }: { ranking: RankingPayload }) {
  return (
    <div className="m5-component-grid">
      {Object.entries(ranking.components).map(([key, component]) => (
        <div className={`m5-component ${component.available ? '' : 'unavailable'}`} key={key}>
          <div className="m5-component-head"><span>{component.label}</span><b>{component.score === null ? '—' : `${component.score.toFixed(0)}`}</b></div>
          <div className="m5-component-bar"><i style={{ width: `${component.score ?? 0}%` }} /></div>
          <small>{component.value} · weight {(ranking.effective_weights[key] * 100).toFixed(1)}%</small>
          <p>{component.explanation}</p>
        </div>
      ))}
    </div>
  )
}

function MatchupTeamCard({ team, side }: { team: any; side: 'home' | 'away' }) {
  const formText = Array.isArray(team.form)
    ? team.form.map((row: any) => (row?.opponent_short ? `${row.opponent_short} ${row.ppp_diff >= 0 ? 'W' : 'L'}` : '')).join(' · ')
    : (team.form || '—')
  return (
    <div className={`m5-match-team ${side}`}>
      <div className="m5-match-team-top"><span className="m5-mark">{team.mark}</span><div><b>{team.short}</b><small>{team.name}</small></div></div>
      <div className="m5-match-team-meta"><span>{team.record}</span><span>{formText}</span><span>PPP diff {signed(team.ppp_diff_per100)}</span></div>
      <div className="m5-stat-rows">
        <div><span>Pace</span><b>{num(team.pace, 1)}</b></div>
        <div><span>Points / possession</span><b>{num(team.ppp, 3)}</b></div>
        <div><span>Allowed / possession</span><b>{num(team.allowed_ppp, 3)}</b></div>
        <div><span>Effective FG</span><b>{pct(team.efg)}</b></div>
        <div><span>True shooting</span><b>{pct(team.ts_pct)}</b></div>
        <div><span>Turnover rate</span><b>{pct(team.tov_pct)}</b></div>
        <div><span>Offensive rebound</span><b>{pct(team.orb_pct)}</b></div>
        <div><span>Three-point rate</span><b>{pct(team.three_rate)}</b></div>
        <div><span>Points / game</span><b>{num(team.ppg, 1)}</b></div>
        <div><span>Assists / turnover</span><b>{team.topg ? num(team.apg / team.topg, 2) : '—'}</b></div>
      </div>
    </div>
  )
}

function AnalysisPanel({ data }: { data: AnalysisPayload }) {
  const home = data.teams.home
  const away = data.teams.away
  return (
    <div className="m5-analysis">
      <div className="m5-analysis-head">
        <div className="m5-analysis-fixture">{data.fixture.home.mark} {data.fixture.home.short} <span>vs</span> {data.fixture.away.mark} {data.fixture.away.short}</div>
        <div className="m5-analysis-meta">{data.fixture.date_label} · Round {data.fixture.round} · {data.fixture.time_label}</div>
      </div>
      <div className="m5-match-grid">
        <MatchupTeamCard team={home} side="home" />
        <MatchupTeamCard team={away} side="away" />
      </div>
      <div className="m5-analysis-columns">
        <section>
          <h4>Positional matchups</h4>
          <div className="m5-mini-table">
            <div className="head"><span>Position</span><span>Home offense</span><span>Away allows</span><span>Away offense</span><span>Home allows</span></div>
            {data.positional_matchups.map((row) => (
              <div key={row.position}><b>{row.position}</b><span>{num(row.home_offense, 3)}</span><span>{num(row.away_allowance, 3)}</span><span>{num(row.away_offense, 3)}</span><span>{num(row.home_allowance, 3)}</span></div>
            ))}
          </div>
        </section>
        <section>
          <h4>Home / road splits</h4>
          <div className="m5-mini-table splits">
            <div className="head"><span>Team</span><span>Split</span><span>Record</span><span>PPG</span><span>Opp PPG</span></div>
            {(['home', 'away'] as const).map((key) => (
              <React.Fragment key={key}>
                <div><b>{home.short}</b><span>{key}</span><span>{home.splits[key].record}</span><span>{num(home.splits[key].ppg, 1)}</span><span>{num(home.splits[key].opp_ppg, 1)}</span></div>
                <div><b>{away.short}</b><span>{key}</span><span>{away.splits[key].record}</span><span>{num(away.splits[key].ppg, 1)}</span><span>{num(away.splits[key].opp_ppg, 1)}</span></div>
              </React.Fragment>
            ))}
          </div>
        </section>
      </div>
      <div className="m5-analysis-columns">
        <section>
          <h4>Quarter scoring (season average)</h4>
          <div className="m5-quarter-grid">
            <div className="head"><span>Team</span><span>Q1</span><span>Q2</span><span>Q3</span><span>Q4</span></div>
            {[home, away].map((team) => (
              <div key={team.id}><b>{team.short}</b>{[0, 1, 2, 3].map((period) => <span key={period}>{num((team.quarters.find((row: any) => row.period === period + 1) || {}).team, 1)}</span>)}</div>
            ))}
            <div className="head"><span>Opponent</span><span>Q1</span><span>Q2</span><span>Q3</span><span>Q4</span></div>
            {[home, away].map((team) => (
              <div key={`${team.id}-opp`}><b>{team.short}</b>{[0, 1, 2, 3].map((period) => <span key={period}>{num((team.quarters.find((row: any) => row.period === period + 1) || {}).opponent, 1)}</span>)}</div>
            ))}
          </div>
        </section>
        <section>
          <h4>Key players</h4>
          <div className="m5-key-players">
            {[home, away].map((team) => (
              <div key={team.id}>
                <b className="m5-key-team">{team.short}</b>
                {team.key_players.map((player: any) => (
                  <div className="m5-key-player" key={`${team.id}-${player.name}`}><span>{player.last}</span><small>{num(player.score, 1)} PPG · {num(player.usage, 1)}% USG · {num(player.minutes, 1)} MPG</small></div>
                ))}
              </div>
            ))}
          </div>
        </section>
      </div>
      <div className="m5-analysis-columns">
        <section>
          <h4>Recent form · last 5</h4>
          <div className="m5-form-lines">
            {[home, away].map((team) => (
              <div key={team.id}><b>{team.short}</b>{team.form.map((row: any) => <span key={row.game_id} className={row.ppp_diff >= 0 ? 'win' : 'loss'}>{row.opponent_short} {signed(row.ppp_diff, 3)}</span>)}</div>
            ))}
          </div>
        </section>
        <section>
          <h4>Head-to-head</h4>
          {data.head_to_head.verified ? (
            <div className="m5-h2h">
              {data.head_to_head.meetings.map((meeting) => (
                <div key={meeting.game_id}><b>{meeting.date_label}</b><span>Round {meeting.round} · {meeting.win ? 'W' : 'L'} {meeting.points}–{meeting.allowed}</span></div>
              ))}
            </div>
          ) : <p className="muted small">{data.head_to_head.note} No rivalry label or historical series is invented.</p>}
          <p className="muted small">{data.notes.join(' ')}</p>
        </section>
      </div>
    </div>
  )
}

function MatchupCenterPage() {
  const [payload, setPayload] = useState<MatchupPayload | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [weekStart, setWeekStart] = useState('')
  const [selected, setSelected] = useState<number[]>([])
  const [analysis, setAnalysis] = useState<Record<number, AnalysisPayload | null>>({})
  const [openId, setOpenId] = useState<number | null>(null)
  const [busy, setBusy] = useState('')
  const [actionError, setActionError] = useState('')
  const [template, setTemplate] = useState('team_matchup')

  const load = (start = '') => {
    setLoading(true); setError(''); setActionError('')
    const path = `${M5_API}/matchups/${start ? `?week_start=${encodeURIComponent(start)}` : ''}`
    getJSON<MatchupPayload>(path)
      .then((data) => {
        setPayload(data)
        setWeekStart(data.week.start)
        setSelected((current) => current.filter((id) => data.fixtures.some((fixture) => fixture.id === id)))
        setLoading(false)
      })
      .catch((exc: Error) => { setError(exc.message); setLoading(false) })
  }
  useEffect(() => load(), [])

  const selectedFixtures = useMemo(() => {
    if (!payload) return []
    return selected.map((id) => payload.fixtures.find((fixture) => fixture.id === id)).filter(Boolean) as MatchupFixture[]
  }, [payload, selected])

  const toggle = (id: number) => {
    setSelected((current) => current.includes(id) ? current.filter((value) => value !== id) : [...current, id])
  }
  const move = (id: number, direction: -1 | 1) => {
    setSelected((current) => {
      const index = current.indexOf(id)
      if (index < 0) return current
      const target = index + direction
      if (target < 0 || target >= current.length) return current
      const next = [...current]
      ;[next[index], next[target]] = [next[target], next[index]]
      return next
    })
  }
  const expand = async (id: number) => {
    if (openId === id) { setOpenId(null); return }
    setOpenId(id)
    if (analysis[id]) return
    setAnalysis((current) => ({ ...current, [id]: null }))
    try {
      const result = await getJSON<AnalysisPayload>(`${M5_API}/matchups/${id}/analysis/`)
      setAnalysis((current) => ({ ...current, [id]: result }))
    } catch (exc: any) {
      setAnalysis((current) => ({ ...current, [id]: { ok: false, error: exc.message } as any }))
    }
  }
  const createCarousel = async () => {
    if (selected.length === 0) { setActionError('Select at least one confirmed fixture.'); return }
    setBusy('carousel'); setActionError('')
    try {
      const result = await postJSON<{ editor_url: string }>(`${M5_API}/carousels/`, { series: 'sunday', game_ids: selected })
      navigate(result.editor_url)
    } catch (exc: any) {
      setActionError(exc.message || 'Could not create the Sunday carousel.')
      setBusy('')
    }
  }
  const openEditor = async (gameId: number) => {
    setBusy(`open-${gameId}`); setActionError('')
    try {
      const result = await postJSON<{ editor_url: string }>(`${M5_API}/matchups/${gameId}/open/`, { template_key: template })
      navigate(result.editor_url)
    } catch (exc: any) {
      setActionError(exc.message || 'Could not open the matchup in the editor.')
      setBusy('')
    }
  }

  if (loading) return <Spinner label="Loading the Matchup Center…" />
  if (error || !payload) return <ErrorState message={error} retry={() => load()} />

  const week = payload.week
  const weekIndex = payload.weeks.findIndex((row) => row.start === weekStart)
  const publicationSunday = weekStart ? (() => {
    const day = new Date(`${weekStart}T12:00:00Z`)
    day.setUTCDate(day.getUTCDate() - 1)
    return day.toISOString().slice(0, 10)
  })() : ''
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">Matchup Center · Sunday</div>
          <h1>The upcoming Monday–Sunday.</h1>
          <p>Confirmed fixtures only, deduplicated by date/round/teams. Select, remove and reorder games, then open the analysis in the editor, build a manual Sunday carousel or open the M7 Generate Sunday Preview wizard for this publication week.</p>
        </div>
        <div className="m5-week-actions">
          <Link href={`/generate/sunday${publicationSunday ? `?publication_sunday=${publicationSunday}` : ''}`} className="button primary">Generate Sunday Preview</Link>
          <button className="button" onClick={() => weekIndex > 0 && load(payload.weeks[weekIndex - 1].start)} disabled={weekIndex <= 0}>← Previous</button>
          <button className="button" onClick={() => weekIndex >= 0 && weekIndex < payload.weeks.length - 1 && load(payload.weeks[weekIndex + 1].start)} disabled={weekIndex < 0 || weekIndex >= payload.weeks.length - 1}>Next →</button>
        </div>
      </div>
      {actionError && <div className="warning error">{actionError}</div>}
      <div className="m5-week-bar">
        <label>
          <span>Week</span>
          <select value={weekStart} onChange={(event) => load(event.target.value)}>
            {payload.weeks.map((row) => <option value={row.start} key={row.start}>{row.label} · {row.game_count} game{row.game_count === 1 ? '' : 's'}{row.is_double_round ? ' · double round' : ''}{row.empty ? ' · empty' : ''}</option>)}
          </select>
        </label>
        <div className="m5-week-meta">
          <span>{week.start} → {week.end}</span>
          <span>{week.rounds.length ? `Round${week.rounds.length > 1 ? 's' : ''} ${week.rounds.join(' + ')}` : 'Round TBC'}</span>
          <span>{week.game_count} confirmed</span>
          {week.is_double_round && <b>Double round</b>}
          {week.empty && <b className="warn">Empty week</b>}
        </div>
      </div>
      {week.empty ? (
        <Empty title="No confirmed fixtures in this window.">The source has no confirmed upcoming fixtures in this Monday–Sunday window. Pick another week; no placeholder game is added.</Empty>
      ) : (
        <div className="m5-matchup-layout">
          <div className="m5-matchup-main">
            <section className="panel m5-suggestions">
              <div className="panel-head"><h2>Suggested three</h2><span>Ranked from available evidence</span></div>
              <p className="muted small">Standings strength 30% · style contrast 25% · recent form 20% · positional differences 15% · verified rivalry/history 10%. Missing components are removed and the weights renormalized.</p>
              <div className="m5-suggestion-grid">
                {payload.suggestions.map((fixture) => {
                  const ranking = fixture.ranking!
                  return (
                    <article className="m5-suggestion-card" key={fixture.id}>
                      <div className="m5-suggestion-top"><span>#{fixture.suggested_rank}</span><b>{num(ranking.score, 1)}</b></div>
                      <h3>{fixture.home.short} <em>vs</em> {fixture.away.short}</h3>
                      <p>{fixture.date_label} · Round {fixture.round} · {fixture.time_label}</p>
                      <div className="m5-suggestion-tags">{Object.values(ranking.components).map((component) => <span className={component.available ? '' : 'off'} key={component.key}>{component.label.replace(' / history', '')} {component.score === null ? '—' : component.score.toFixed(0)}</span>)}</div>
                      <div className="m5-suggestion-actions">
                        <button className="button" onClick={() => toggle(fixture.id)}>{selected.includes(fixture.id) ? 'Remove' : 'Select'}</button>
                        <button className="button" onClick={() => expand(fixture.id)}>{openId === fixture.id ? 'Hide analysis' : 'Analyse'}</button>
                      </div>
                      <details className="m5-ranking-details"><summary>Why this ranking</summary><ComponentBars ranking={ranking} /></details>
                    </article>
                  )
                })}
              </div>
            </section>

            <section className="panel">
              <div className="panel-head"><h2>All confirmed fixtures</h2><span>{payload.fixtures.length} games · click analysis for evidence</span></div>
              <div className="m5-fixture-list">
                {payload.fixtures.map((fixture) => (
                  <div className={`m5-fixture-card ${selected.includes(fixture.id) ? 'selected' : ''}`} key={fixture.id}>
                    <div className="m5-fixture-main">
                      <button type="button" className={`m5-check ${selected.includes(fixture.id) ? 'on' : ''}`} onClick={() => toggle(fixture.id)} aria-label={selected.includes(fixture.id) ? 'Remove fixture' : 'Select fixture'}>{selected.includes(fixture.id) ? '✓' : ''}</button>
                      <div className="m5-fixture-when"><b>{fixture.weekday}</b><span>{fixture.date_label}</span><small>R{fixture.round} · {fixture.time_label}</small></div>
                      <div className="m5-fixture-matchup"><span className="m5-mark">{fixture.home.mark}</span><b>{fixture.home.short}</b><em>vs</em><span className="m5-mark away">{fixture.away.mark}</span><b>{fixture.away.short}</b></div>
                      <div className="m5-fixture-records"><span>{fixture.home.record} <i className={fixture.home.form.includes('L') ? 'm5-form-mixed' : ''}>{fixture.home.form}</i></span><span>{fixture.away.record} <i className={fixture.away.form.includes('L') ? 'm5-form-mixed' : ''}>{fixture.away.form}</i></span></div>
                      <div className="m5-fixture-rank">{fixture.suggested_rank ? <span>#{fixture.suggested_rank} <b>{num(fixture.ranking?.score, 1)}</b></span> : null}</div>
                    </div>
                    <div className="m5-fixture-actions">
                      <button className="button" onClick={() => expand(fixture.id)}>{openId === fixture.id ? 'Hide analysis' : 'Opponent analysis'}</button>
                      <button className="button" onClick={() => openEditor(fixture.id)} disabled={!!busy}>{busy === `open-${fixture.id}` ? 'Opening…' : 'Open in editor'}</button>
                    </div>
                    {openId === fixture.id && (
                      <div className="m5-analysis-wrap">
                        {!analysis[fixture.id] ? <Spinner label="Building opponent analysis…" /> : analysis[fixture.id]?.ok ? <AnalysisPanel data={analysis[fixture.id] as AnalysisPayload} /> : <div className="warning error">{(analysis[fixture.id] as any)?.error || 'Analysis unavailable.'}</div>}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </section>
          </div>

          <aside className="m5-selection-panel">
            <div className="panel-head"><h2>Your Sunday order</h2><span>{selected.length} selected</span></div>
            {selectedFixtures.length === 0 ? <p className="muted small">Select fixtures to build the running order. The first selected game appears first in the carousel.</p> : (
              <div className="m5-selected-list">
                {selectedFixtures.map((fixture, index) => (
                  <div className="m5-selected-row" key={fixture.id}>
                    <span className="m5-selected-index">{index + 1}</span>
                    <div><b>{fixture.home.short} vs {fixture.away.short}</b><small>R{fixture.round} · {fixture.date_label}</small></div>
                    <div className="m5-selected-actions">
                      <button className="button small" onClick={() => move(fixture.id, -1)} disabled={index === 0} aria-label="Move up">↑</button>
                      <button className="button small" onClick={() => move(fixture.id, 1)} disabled={index === selected.length - 1} aria-label="Move down">↓</button>
                      <button className="button small danger" onClick={() => toggle(fixture.id)} aria-label="Remove">×</button>
                    </div>
                  </div>
                ))}
              </div>
            )}
            <label className="m5-field">
              <span>Open selected game as</span>
              <select value={template} onChange={(event) => setTemplate(event.target.value)}>
                <option value="team_matchup">Team Matchup</option>
                <option value="positional_matchup">Positional Matchup</option>
                <option value="recent_form">Recent Form Comparison</option>
              </select>
            </label>
            <button className="button primary m5-wide" onClick={createCarousel} disabled={!!busy || selected.length === 0}>{busy === 'carousel' ? 'Building…' : `Build Sunday carousel (${selected.length})`}</button>
            <p className="muted small">Two complementary slides per selected game, plus a cover and closing question. No game is added unless you select it.</p>
            <div className="m5-weight-note">
              <b>Ranking weights</b>
              {Object.entries(payload.weight_labels).map(([key, label]) => <span key={key}>{label} <b>{(payload.weights[key] * 100).toFixed(0)}%</b></span>)}
            </div>
          </aside>
        </div>
      )}
      {payload.unplaced.length > 0 && (
        <Panel title="Unplaced / date not confirmed" meta={`${payload.unplaced.length}`}>
          <p className="muted small">The normalized source exposes no postponement status. Undated or incomplete fixtures stay here and are never inserted into a week or ranked.</p>
          <div className="m5-unplaced">
            {payload.unplaced.map((game) => <div key={game.id}><span>{game.home_mark} {game.home} vs {game.away} {game.away_mark}</span><small>Round {game.round} · {game.reason}</small></div>)}
          </div>
        </Panel>
      )}
      <div className="panel m5-notes-panel">
        <div className="panel-head"><h2>Evidence notes</h2><span>No invented metadata</span></div>
        <ul className="issue-list">{payload.notes.map((note) => <li key={note}>{note}</li>)}</ul>
      </div>
    </>
  )
}


/* --------------------------------------------------------------------------- */
/* Shared editor primitives                                                    */
/* --------------------------------------------------------------------------- */

interface SingleDraft {
  name: string
  config: Json
  design: Design
  headline: string
  subtitle: string
  captions: { instagram: string; facebook: string }
  copyData: Json
  headlineAlternatives: string[]
  headlineCustom: boolean
  subtitleCustom: boolean
  captionsCustom: boolean
}

interface CarouselDraft {
  name: string
  design: Design
  slides: Slide[]
  captions: { instagram: string; facebook: string }
  copyData: Json
  headlineAlternatives: string[]
}

function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value))
}

function singleDraft(project: M5Project): SingleDraft {
  const copy = copyDraftFromProject(project)
  const captionsCustom = !!(project.copy_data?.manual?.instagram || project.copy_data?.manual?.facebook || project.captions_edited?.instagram || project.captions_edited?.facebook)
  return {
    name: project.name,
    config: clone(project.config || {}),
    design: clone(project.design || {}),
    headline: project.custom?.headline ? project.headline : '',
    subtitle: project.custom?.subtitle ? project.subtitle : '',
    captions: copy.captions,
    copyData: copy.copyData,
    headlineAlternatives: copy.headlineAlternatives,
    headlineCustom: !!project.custom?.headline,
    subtitleCustom: !!project.custom?.subtitle,
    captionsCustom,
  }
}

function singlePayload(draft: SingleDraft) {
  return {
    name: draft.name,
    config: draft.config,
    design: draft.design,
    headline: draft.headlineCustom ? draft.headline : '',
    subtitle: draft.subtitleCustom ? draft.subtitle : '',
    captions: draft.captions,
    copy_data: draft.copyData,
    headline_alternatives: draft.headlineAlternatives,
    auto_captions: false,
  }
}

function carouselDraft(project: M5Project): CarouselDraft {
  const copy = copyDraftFromProject(project)
  return {
    name: project.name,
    design: clone(project.design || {}),
    slides: (project.slides || []).map((slide) => {
      const next = clone(slide) as Slide
      delete next.preview
      delete next.index
      return next
    }),
    captions: copy.captions,
    copyData: copy.copyData,
    headlineAlternatives: copy.headlineAlternatives,
  }
}

function slideRequest(slide: Slide): Slide {
  const next = clone(slide)
  delete next.preview
  delete next.index
  delete next.evidence
  delete next.answer
  return next
}

function carouselPayload(draft: CarouselDraft) {
  return {
    name: draft.name,
    design: draft.design,
    slides: draft.slides.map(slideRequest),
    captions: draft.captions,
    copy_data: draft.copyData,
    headline_alternatives: draft.headlineAlternatives,
  }
}

function useHistoryState<T>(initial: T) {
  const [state, setState] = useState<T>(initial)
  const [, setVersion] = useState(0)
  const historyRef = useRef<T[]>([initial])
  const indexRef = useRef(0)
  const timerRef = useRef<number | null>(null)
  const pendingRef = useRef<T | null>(null)

  const commit = useCallback((value: T) => {
    const current = historyRef.current[indexRef.current]
    if (JSON.stringify(current) === JSON.stringify(value)) return
    const trimmed = historyRef.current.slice(0, indexRef.current + 1)
    trimmed.push(value)
    if (trimmed.length > 70) trimmed.shift()
    historyRef.current = trimmed
    indexRef.current = trimmed.length - 1
    setVersion((value) => value + 1)
  }, [])

  const flush = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current)
      timerRef.current = null
    }
    if (pendingRef.current !== null) {
      commit(pendingRef.current)
      pendingRef.current = null
    }
  }, [commit])

  const update = useCallback((value: T, immediate = false) => {
    setState(value)
    pendingRef.current = value
    if (timerRef.current !== null) window.clearTimeout(timerRef.current)
    if (immediate) {
      flush()
    } else {
      timerRef.current = window.setTimeout(() => {
        commit(value)
        pendingRef.current = null
        timerRef.current = null
      }, 500)
    }
  }, [commit, flush])

  const reset = useCallback((value: T) => {
    if (timerRef.current !== null) window.clearTimeout(timerRef.current)
    timerRef.current = null
    pendingRef.current = null
    historyRef.current = [value]
    indexRef.current = 0
    setState(value)
    setVersion((value) => value + 1)
  }, [])

  const undo = useCallback(() => {
    flush()
    if (indexRef.current <= 0) return
    indexRef.current -= 1
    setState(historyRef.current[indexRef.current])
    setVersion((value) => value + 1)
  }, [flush])

  const redo = useCallback(() => {
    flush()
    if (indexRef.current >= historyRef.current.length - 1) return
    indexRef.current += 1
    setState(historyRef.current[indexRef.current])
    setVersion((value) => value + 1)
  }, [flush])

  return {
    state,
    update,
    reset,
    undo,
    redo,
    flush,
    canUndo: indexRef.current > 0,
    canRedo: indexRef.current < historyRef.current.length - 1,
  }
}

function useUndoKeyboard(undo: () => void, redo: () => void) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null
      if (target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)) return
      if (!(event.ctrlKey || event.metaKey) || event.key.toLowerCase() !== 'z') return
      event.preventDefault()
      if (event.shiftKey) redo(); else undo()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [undo, redo])
}

function useDraftRecovery<T>(key: string, current: T, serverUpdatedAt: string | null) {
  const [recovery, setRecovery] = useState<{ draft: T; savedAt: number } | null>(null)
  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(key)
      if (!raw) return
      const parsed = JSON.parse(raw)
      if (!parsed || typeof parsed.savedAt !== 'number') return
      if (JSON.stringify(parsed.draft) === JSON.stringify(current)) {
        window.localStorage.removeItem(key)
        return
      }
      const serverTime = serverUpdatedAt ? new Date(serverUpdatedAt).getTime() : 0
      if (parsed.savedAt > serverTime) setRecovery({ draft: parsed.draft, savedAt: parsed.savedAt })
    } catch { /* ignore corrupt local drafts */ }
    // Only attempt recovery once per project mount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key])
  const saveDraft = useCallback((value: T) => {
    try { window.localStorage.setItem(key, JSON.stringify({ draft: value, savedAt: Date.now() })) } catch { /* storage may be unavailable */ }
  }, [key])
  const clearDraft = useCallback(() => {
    try { window.localStorage.removeItem(key) } catch { /* ignore */ }
    setRecovery(null)
  }, [key])
  return { recovery, saveDraft, clearDraft, dismissRecovery: () => setRecovery(null) }
}

function DesignPanel({ value, onChange, title = 'Design' }: { value: Design; onChange: (next: Design) => void; title?: string }) {
  const set = (key: keyof Design, next: any) => onChange({ ...value, [key]: next })
  const accentOn = !!value.accent
  const accent2On = !!value.accent2
  const backgroundOn = !!value.background
  return (
    <div className="m5-design-panel">
      <div className="m5-panel-title"><h3>{title}</h3><p>Controls apply to this project unless a slide override is set.</p></div>
      <div className="m5-design-grid">
        <label className="m5-field">
          <span>Typography</span>
          <select value={value.font || 'bahnschrift'} onChange={(event) => set('font', event.target.value)}>
            <option value="bahnschrift">Bahnschrift / condensed</option>
            <option value="segoe">Segoe UI / neutral</option>
            <option value="georgia">Georgia / serif</option>
          </select>
        </label>
        <label className="m5-field">
          <span>Layout</span>
          <select value={value.layout || 'standard'} onChange={(event) => set('layout', event.target.value)}>
            <option value="standard">Standard editorial</option>
            <option value="compact">Compact</option>
            <option value="poster">Poster</option>
          </select>
        </label>
        <label className="m5-field">
          <span>Headline scale ? {Number(value.headline_scale ?? 1).toFixed(2)}?</span>
          <input type="range" min={0.78} max={1.22} step={0.02} value={Number(value.headline_scale ?? 1)} onChange={(event) => set('headline_scale', Number(event.target.value))} />
        </label>
        <label className="m5-field">
          <span>Branding</span>
          <select value={value.branding || 'full'} onChange={(event) => set('branding', event.target.value)}>
            <option value="full">Logo + wordmark</option>
            <option value="wordmark">Wordmark only</option>
            <option value="none">No brand block</option>
          </select>
        </label>
        <label className="m5-check-field"><input type="checkbox" checked={value.show_numbering !== false} onChange={(event) => set('show_numbering', event.target.checked)} /><span>Automatic slide numbering</span></label>
        <div className="m5-color-field">
          <label className="m5-check-field"><input type="checkbox" checked={accentOn} onChange={() => set('accent', accentOn ? '' : '#F97316')} /><span>Custom accent</span></label>
          {accentOn && <input type="color" value={value.accent} onChange={(event) => set('accent', event.target.value.toUpperCase())} aria-label="Accent color" />}
        </div>
        <div className="m5-color-field">
          <label className="m5-check-field"><input type="checkbox" checked={accent2On} onChange={() => set('accent2', accent2On ? '' : '#FBBF24')} /><span>Custom highlight</span></label>
          {accent2On && <input type="color" value={value.accent2} onChange={(event) => set('accent2', event.target.value.toUpperCase())} aria-label="Highlight color" />}
        </div>
        <div className="m5-color-field">
          <label className="m5-check-field"><input type="checkbox" checked={backgroundOn} onChange={() => set('background', backgroundOn ? '' : '#0B1120')} /><span>Custom background</span></label>
          {backgroundOn && <input type="color" value={value.background} onChange={(event) => set('background', event.target.value.toUpperCase())} aria-label="Background color" />}
        </div>
      </div>
      <label className="m5-field">
        <span>Footer note ? optional</span>
        <input value={value.footer_note || ''} maxLength={120} onChange={(event) => set('footer_note', event.target.value)} placeholder="Editorial note shown under the source" />
      </label>
      <label className="m5-field">
        <span>Annotation ? optional</span>
        <textarea rows={2} maxLength={180} value={value.annotation || ''} onChange={(event) => set('annotation', event.target.value)} placeholder="A short note above the footer" />
      </label>
      <div className="m5-design-grid">
        <label className="m5-field"><span>Kicker override</span><input value={value.kicker || ''} maxLength={60} onChange={(event) => set('kicker', event.target.value)} placeholder="Evidence kicker by default" /></label>
        <label className="m5-field"><span>Issue override</span><input value={value.issue || ''} maxLength={60} onChange={(event) => set('issue', event.target.value)} placeholder="Evidence issue by default" /></label>
      </div>
    </div>
  )
}

function SlideDesignPanel({ value, onChange }: { value: Design; onChange: (next: Design) => void }) {
  const set = (key: keyof Design, next: any) => {
    const copy: Record<string, any> = { ...value }
    if (next === undefined || next === '') delete copy[key]
    else copy[key] = next
    onChange(copy)
  }
  return (
    <div className="m5-slide-design">
      <h4>This slide only</h4>
      <div className="m5-design-grid">
        <label className="m5-field"><span>Accent</span><input type="color" value={value.accent || '#F97316'} onChange={(event) => set('accent', event.target.value.toUpperCase())} /><button type="button" className="text-link" onClick={() => set('accent', undefined)}>Inherit</button></label>
        <label className="m5-field"><span>Layout</span><select value={value.layout || ''} onChange={(event) => set('layout', event.target.value)}><option value="">Inherit global</option><option value="standard">Standard</option><option value="compact">Compact</option><option value="poster">Poster</option></select></label>
        <label className="m5-field"><span>Font</span><select value={value.font || ''} onChange={(event) => set('font', event.target.value)}><option value="">Inherit global</option><option value="bahnschrift">Bahnschrift</option><option value="segoe">Segoe UI</option><option value="georgia">Georgia</option></select></label>
        <label className="m5-field"><span>Headline scale</span><input type="range" min={0.78} max={1.22} step={0.02} value={Number(value.headline_scale ?? 1)} onChange={(event) => set('headline_scale', Number(event.target.value))} /><button type="button" className="text-link" onClick={() => set('headline_scale', undefined)}>Inherit</button></label>
      </div>
      <label className="m5-field"><span>Footer note</span><input value={value.footer_note || ''} maxLength={120} onChange={(event) => set('footer_note', event.target.value)} placeholder="Optional note under the source" /></label>
      <label className="m5-field"><span>Annotation</span><textarea rows={2} maxLength={180} value={value.annotation || ''} onChange={(event) => set('annotation', event.target.value)} placeholder="Optional note above the footer" /></label>
    </div>
  )
}

function MultiPicker({ label, value, options, onChange, help }: { label: string; value: any; options: Array<{ value: any; label: string }>; onChange: (next: any[]) => void; help?: string }) {
  const selected = Array.isArray(value) ? value.map(String) : []
  return (
    <label className="m5-field">
      <span>{label}</span>
      <select multiple size={Math.min(6, Math.max(3, options.length > 0 ? 4 : 3))} value={selected} onChange={(event) => {
        const next = Array.from(event.target.selectedOptions).map((option) => {
          const raw = option.value
          return /^-?\d+$/.test(raw) ? Number(raw) : raw
        })
        onChange(next)
      }}>
        {options.map((option) => <option key={String(option.value)} value={String(option.value)}>{option.label}</option>)}
      </select>
      {help && <small>{help}</small>}
    </label>
  )
}

function ControlPanel({ template, config, options, onChange }: { template: M5Project['template']; config: Json; options: M5Project['options']; onChange: (next: Json) => void }) {
  const set = (key: string, value: any) => onChange({ ...config, [key]: value })
  const week = options.weeks.find((row: any) => row.start === config.week_start) || options.weeks[0]
  const updateWeek = (start: string) => {
    const nextWeek = options.weeks.find((row: any) => row.start === start)
    const defaultGame = nextWeek?.defaults?.[template.key] ?? nextWeek?.games?.[0]?.id ?? 0
    onChange({ ...config, week_start: start, game_id: defaultGame })
  }
  const controls = template.controls || []
  if (!controls.length) return <p className="muted small">This template has no data controls.</p>
  return (
    <div className="m3-controls m5-controls">
      {controls.map((control: any) => {
        if (control.type === 'number') return <label className="m5-field" key={control.key}><span>{control.label}</span><input type="number" min={control.min} max={control.max} step={control.step} value={config[control.key] ?? ''} onChange={(event) => set(control.key, event.target.value === '' ? 0 : Number(event.target.value))} />{control.help && <small>{control.help}</small>}</label>
        if (control.type === 'boolean') return <label className="m5-check-field" key={control.key}><input type="checkbox" checked={!!config[control.key]} onChange={(event) => set(control.key, event.target.checked)} /><span>{control.label}</span>{control.help && <small>{control.help}</small>}</label>
        if (control.type === 'select') return <label className="m5-field" key={control.key}><span>{control.label}</span><select value={config[control.key] ?? ''} onChange={(event) => set(control.key, event.target.value)}>{(control.choices || []).map((choice: any[]) => <option key={choice[0]} value={choice[0]}>{choice[1]}</option>)}</select>{control.help && <small>{control.help}</small>}</label>
        if (control.type === 'team_multi') return <MultiPicker key={control.key} label={control.label} value={config[control.key]} options={options.teams.map((team: any) => ({ value: team.id, label: `${team.mark} ? ${team.short}` }))} onChange={(value) => set(control.key, value)} help={control.help} />
        if (control.type === 'player_multi') return <MultiPicker key={control.key} label={control.label} value={config[control.key]} options={options.players.map((player: any) => ({ value: player.id, label: `${player.last} ? ${player.team_short}` }))} onChange={(value) => set(control.key, value)} help={control.help} />
        if (control.type === 'metrics') return <div className="m5-field" key={control.key}><span>{control.label}</span><div className="m5-metric-grid">{(options.metrics || []).map((metric) => { const active = Array.isArray(config[control.key]) ? config[control.key].includes(metric.key) : false; return <label key={metric.key} className="m5-check-field"><input type="checkbox" checked={active} onChange={() => { const current = Array.isArray(config[control.key]) ? config[control.key] : []; set(control.key, active ? current.filter((key: string) => key !== metric.key) : [...current, metric.key]) }} /><span>{metric.label}</span></label> })}</div></div>
        if (control.type === 'week') return <label className="m5-field" key={control.key}><span>{control.label}</span><select value={config.week_start || ''} onChange={(event) => updateWeek(event.target.value)}>{options.weeks.map((row: any) => <option key={row.start} value={row.start}>{row.label}{row.is_double_round ? ' ? double' : ''}</option>)}</select></label>
        if (control.type === 'fixture') return <label className="m5-field" key={control.key}><span>{control.label}</span><select value={config.game_id || 0} onChange={(event) => set(control.key, Number(event.target.value))}>{(week?.games || []).map((game: any) => <option key={game.id} value={game.id}>{game.date} ? R{game.round} ? {game.home_short} vs {game.away_short}</option>)}</select></label>
        return null
      })}
      <div className="m5-control-note"><span>Data date</span><b>{options.data?.source?.data_date || '?'}</b><span>Snapshot</span><b>#{options.data?.snapshot?.id ?? '?'}</b></div>
    </div>
  )
}

function EvidencePanel({ evidence, project }: { evidence: any; project: M5Project }) {
  const current = evidence || project.evidence || {}
  return (
    <div className="m5-evidence-cards">
      <div className="m3-evidence-card"><h3>Source &amp; sample</h3><dl className="detail-list"><dt>Dataset</dt><dd>{current?.source?.label || 'Catch & Stats'}</dd><dt>Data date</dt><dd>{current?.source?.data_date || '?'}</dd><dt>Season</dt><dd>{current?.source?.season_label || '?'}</dd><dt>Project snapshot</dt><dd>#{project.snapshot_id ?? '?'} (frozen)</dd><dt>Sample</dt><dd>{current?.sample_text || '?'}</dd><dt>Units</dt><dd>{current?.units || '?'}</dd></dl></div>
      <div className="m3-evidence-card"><h3>Filters applied</h3><dl className="detail-list">{(current?.filters?.items || []).map((item: any) => <React.Fragment key={`${item.label}-${item.value}`}><dt>{item.label}</dt><dd>{item.value}</dd></React.Fragment>)}</dl></div>
      <div className="m3-evidence-card"><h3>Qualifications</h3><ul className="issue-list">{(current?.qualifications || []).map((item: string) => <li key={item}>{item}</li>)}</ul></div>
      {(current?.warnings || []).length > 0 && <div className="m3-evidence-card"><h3>Warnings</h3><div className="warning-stack m3-warning-stack">{current.warnings.map((warning: string) => <div className="warning" key={warning}>{warning}</div>)}</div></div>}
      <div className="m3-evidence-card"><h3>Snapshot policy</h3><p className="muted small">Saved work keeps its frozen bundle. Update Project Data is explicit: review the diff, cancel or confirm. A global refresh does not silently change this project.</p></div>
    </div>
  )
}

function RevisionPanel({ project, onRestore, busy }: { project: M5Project; onRestore: (revisionId: number) => void; busy: boolean }) {
  return (
    <div className="m5-revision-list">
      <p className="muted small">Manual saves, autosaves, data updates and restores are recorded. Restore is explicit and itself creates a revision.</p>
      {project.revisions.length === 0 ? <Empty title="No revisions yet.">Save the project to create the first recoverable revision.</Empty> : project.revisions.map((revision) => (
        <div className="m5-revision-row" key={revision.id}>
          <div><b>{revision.kind_label}</b><span>{athensDate(revision.created_at)} ? {revision.slide_count || 1} slide{(revision.slide_count || 1) === 1 ? '' : 's'}</span>{revision.note && <small>{revision.note}</small>}</div>
          <button className="button" onClick={() => onRestore(revision.id)} disabled={busy}>Restore</button>
        </div>
      ))}
    </div>
  )
}

function UpdateDataModal({ diff, onClose, onApply, busy }: { diff: any; onClose: () => void; onApply: () => void; busy: boolean }) {
  if (!diff) return null
  const changes = diff.changes || []
  return (
    <div className="m4-modal-backdrop" role="dialog" aria-modal="true">
      <div className="m4-modal m5-modal">
        <div className="m4-modal-head">
          <div className="m4-modal-title"><div className="eyebrow">Update Project Data</div><h2>Review the snapshot diff</h2><p>Snapshot #{diff.project_snapshot_id ?? '?'} ? #{diff.current_snapshot_id ?? '?'}{diff.current_snapshot_date ? ` ? ${diff.current_snapshot_date}` : ''}. Nothing changes until you confirm.</p></div>
          <div className="m4-modal-controls"><button className="button" onClick={onClose} disabled={busy}>Cancel</button><button className="button primary" onClick={onApply} disabled={busy || !diff.current_snapshot_id}>{busy ? 'Applying?' : 'Confirm update'}</button></div>
        </div>
        <div className="m5-modal-body">
          {!diff.data_changed && <div className="warning">The global snapshot id is unchanged. Applying still re-normalizes controls and rebuilds evidence against the current frozen bundle.</div>}
          {(diff.warnings || []).map((warning: string) => <div className="warning" key={warning}>{warning}</div>)}
          {diff.unsupported?.length > 0 && <div className="warning error">Unsupported after update: {diff.unsupported.join(' ')}</div>}
          <div className="m5-diff-table">
            <div className="head"><span>#</span><span>Status</span><span>Before</span><span>After</span><span>Sample</span></div>
            {changes.map((change: any) => (
              <div key={`${change.slide_id || 'single'}-${change.index}`} className={`m5-diff-row ${change.status}`}>
                <span>{change.index}</span>
                <b>{change.status}{change.locked ? ' ? locked' : ''}</b>
                <span>{change.headline_before || '?'}<small>{change.subtitle_before || ''}</small></span>
                <span>{change.headline_after || '?'}<small>{change.subtitle_after || ''}</small></span>
                <span>{change.sample_before || '?'}<small>{change.sample_after || ''}</small></span>
              </div>
            ))}
          </div>
          <p className="muted small">Locked/approved slides keep their evidence and are called out; manual copy is preserved. Unsupported slides keep a labelled blocked state rather than borrowing another metric.</p>
        </div>
      </div>
    </div>
  )
}

function SequencePreviewModal({ project, previews, order, initial, onClose }: { project: M5Project; previews: Record<string, Preview>; order: string[]; initial: number; onClose: () => void }) {
  const [index, setIndex] = useState(initial)
  const [device, setDevice] = useState<'feed' | 'phone'>('feed')
  const ids = order.filter((id) => previews[id])
  const safeIndex = Math.min(index, Math.max(0, ids.length - 1))
  const current = previews[ids[safeIndex]]
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
      if (event.key === 'ArrowRight') setIndex((value) => Math.min(value + 1, ids.length - 1))
      if (event.key === 'ArrowLeft') setIndex((value) => Math.max(value - 1, 0))
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [ids.length, onClose])
  if (!current) return null
  return (
    <div className="m4-modal-backdrop" role="dialog" aria-modal="true">
      <div className="m4-modal m5-sequence-modal">
        <div className="m4-modal-head"><div className="m4-modal-title"><div className="eyebrow">Full sequence ? {project.name}</div><h2>{safeIndex + 1} / {ids.length} ? {current.kind}</h2><p>{current.headline || ''}</p></div><div className="m4-modal-controls"><div className="m3-device-toggle"><button className={device === 'feed' ? 'active' : ''} onClick={() => setDevice('feed')}>Feed 1080</button><button className={device === 'phone' ? 'active' : ''} onClick={() => setDevice('phone')}>Phone 390</button></div><button className="button" onClick={onClose}>Close</button></div></div>
        <div className="m5-sequence-body">
          <div className="m5-sequence-stage"><ScaledFrame html={current.html} phone={device === 'phone'} /></div>
          <div className="m5-sequence-strip">
            <button className="button" onClick={() => setIndex(Math.max(0, safeIndex - 1))} disabled={safeIndex === 0}>? Previous</button>
            {ids.map((id, idx) => <button key={id} className={`m5-sequence-dot ${idx === safeIndex ? 'active' : ''}`} onClick={() => setIndex(idx)} aria-label={`Open slide ${idx + 1}`}>{String(idx + 1).padStart(2, '0')}</button>)}
            <button className="button" onClick={() => setIndex(Math.min(ids.length - 1, safeIndex + 1))} disabled={safeIndex === ids.length - 1}>Next ?</button>
          </div>
        </div>
      </div>
    </div>
  )
}


/* --------------------------------------------------------------------------- */
/* Single-post editor                                                          */
/* --------------------------------------------------------------------------- */

function SingleEditor({ initial }: { initial: M5Project }) {
  const [project, setProject] = useState<M5Project>(initial)
  const hist = useHistoryState<SingleDraft>(singleDraft(initial))
  const draft = hist.state
  const [baseline, setBaseline] = useState(() => JSON.stringify(singlePayload(singleDraft(initial))))
  const draftKey = JSON.stringify(singlePayload(draft))
  const dirty = draftKey !== baseline
  const [convertOpen, setConvertOpen] = useState(false)
  const [tab, setTab] = useState<'controls' | 'copy' | 'design' | 'evidence' | 'revisions' | 'exports'>('controls')
  const [device, setDevice] = useState<'feed' | 'phone'>('feed')
  const [previewHtml, setPreviewHtml] = useState(() => {
    const raw: any = initial.previews?.single
    return typeof raw === 'string' ? raw : (raw?.html || '')
  })
  const [previewMeta, setPreviewMeta] = useState<any>(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [previewError, setPreviewError] = useState('')
  const [saving, setSaving] = useState(false)
  const [autosaving, setAutosaving] = useState(false)
  const [lastAutosave, setLastAutosave] = useState<number | null>(null)
  const [exporting, setExporting] = useState(false)
  const [message, setMessage] = useState('')
  const [actionError, setActionError] = useState('')
  const [diff, setDiff] = useState<any>(null)
  const [diffBusy, setDiffBusy] = useState(false)
  const [revisionBusy, setRevisionBusy] = useState(false)

  const recovery = useDraftRecovery<SingleDraft>(`m5:single:${initial.id}`, singleDraft(initial), initial.updated_at)
  const previewKeyRef = useRef('')
  const lastSavedRef = useRef(baseline)
  lastSavedRef.current = baseline
  useUndoKeyboard(hist.undo, hist.redo)

  const effectiveHeadline = draft.headlineCustom ? draft.headline : (previewMeta?.suggestions?.headline ?? project.suggestions?.headline ?? project.headline)
  const effectiveSubtitle = draft.subtitleCustom ? draft.subtitle : (previewMeta?.suggestions?.subtitle ?? project.suggestions?.subtitle ?? project.subtitle)
  const updatePlanMeta = (next: any) => setProject((current) => ({
    ...current,
    status: next.status ?? current.status,
    status_label: next.status_label ?? current.status_label,
    planned_date: next.planned_date ?? null,
    archived_at: next.archived_at ?? null,
    previous_status: next.previous_status ?? current.previous_status,
    is_archived: next.is_archived ?? current.is_archived,
  }))
  const refreshProject = () => {
    getJSON<{ project: M5Project }>(`${M5_API}/projects/${initial.id}/`).then((payload) => {
      applyProject(payload.project)
    }).catch(() => { /* keep current editor state */ })
  }

  const applyProject = (next: M5Project, options: { resetDraft?: boolean } = {}) => {
    setProject({ ...next, options: next.options || project.options })
    const raw: any = next.previews?.single
    const html = typeof raw === 'string' ? raw : (raw?.html || '')
    if (html) setPreviewHtml(html)
    if (options.resetDraft !== false) {
      const nextDraft = singleDraft(next)
      hist.reset(nextDraft)
      setBaseline(JSON.stringify(singlePayload(nextDraft)))
    }
  }

  useEffect(() => {
    recovery.saveDraft(draft)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [draftKey])

  useEffect(() => {
    const key = JSON.stringify({ config: draft.config, design: draft.design, headline: draft.headlineCustom ? draft.headline : '', subtitle: draft.subtitleCustom ? draft.subtitle : '', id: initial.id })
    if (key === previewKeyRef.current) return
    const timer = window.setTimeout(async () => {
      previewKeyRef.current = key
      setPreviewLoading(true); setPreviewError('')
      try {
        const result = await postJSON<any>(`${M5_API}/projects/${initial.id}/preview/`, {
          config: draft.config,
          design: draft.design,
          headline: draft.headlineCustom ? draft.headline : '',
          subtitle: draft.subtitleCustom ? draft.subtitle : '',
        })
        setPreviewHtml(result.html)
        setPreviewMeta(result)
      } catch (exc: any) {
        setPreviewError(exc.message || 'Preview failed.')
      } finally {
        setPreviewLoading(false)
      }
    }, 320)
    return () => window.clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [draftKey])

  const save = async (autosave = false) => {
    if (autosave) setAutosaving(true); else setSaving(true)
    setActionError('')
    if (!autosave) setMessage('')
    const payload = singlePayload(draft)
    try {
      const result = await postJSON<{ project: M5Project; autosaved: boolean }>(`${M5_API}/projects/${initial.id}/save/`, { ...payload, autosave })
      setProject({ ...result.project, options: result.project.options || project.options })
      if (!autosave) {
        const raw: any = result.project.previews?.single
        const html = typeof raw === 'string' ? raw : (raw?.html || '')
        if (html) setPreviewHtml(html)
        setBaseline(JSON.stringify(singlePayload(singleDraft(result.project))))
        hist.reset(singleDraft(result.project))
        setMessage(result.autosaved ? 'Autosaved.' : 'Project saved. Reopening restores this frozen snapshot, evidence and copy.')
        setLastAutosave(null)
        recovery.clearDraft()
      } else {
        setBaseline(JSON.stringify(payload))
        setLastAutosave(Date.now())
      }
      return true
    } catch (exc: any) {
      setActionError(exc.message || (autosave ? 'Autosave failed; the local recovery draft is kept.' : 'Save failed.'))
      return false
    } finally {
      if (autosave) setAutosaving(false); else setSaving(false)
    }
  }
  const saveRef = useRef(save)
  saveRef.current = save

  useEffect(() => {
    if (!dirty || saving || exporting) return
    const timer = window.setTimeout(() => saveRef.current(true), 3800)
    return () => window.clearTimeout(timer)
  }, [draftKey, dirty, saving, exporting])

  const duplicate = async () => {
    setActionError('')
    try {
      const result = await postJSON<{ editor_url: string }>(`${M5_API}/projects/${initial.id}/duplicate/`)
      navigate(result.editor_url)
    } catch (exc: any) { setActionError(exc.message || 'Duplicate failed.') }
  }

  const openUpdate = async () => {
    setDiffBusy(true); setActionError(''); setMessage('')
    try {
      const result = await getJSON<any>(`${M5_API}/projects/${initial.id}/update-data/diff/`)
      setDiff(result.diff)
    } catch (exc: any) { setActionError(exc.message || 'Could not build the update diff.') }
    finally { setDiffBusy(false) }
  }
  const applyUpdate = async () => {
    if (!diff) return
    setDiffBusy(true); setActionError('')
    try {
      const result = await postJSON<any>(`${M5_API}/projects/${initial.id}/update-data/apply/`, { expected_snapshot_id: diff.current_snapshot_id })
      setDiff(null)
      applyProject(result.project)
      setMessage((result.warnings || []).join(' ') || 'Project data updated after explicit confirmation.')
    } catch (exc: any) { setActionError(exc.message || 'Update failed.') }
    finally { setDiffBusy(false) }
  }

  const exportPng = async () => {
    setExporting(true); setActionError(''); setMessage('')
    try {
      const result = await postJSON<any>(`${M5_API}/projects/${initial.id}/export/`, singlePayload(draft))
      setBaseline(JSON.stringify(singlePayload(draft)))
      setProject({ ...result.project, options: result.project.options || project.options })
      setTab('exports')
      setMessage(`Exported ${result.exports.length} slide PNG at 1080?1350. A new sequence filename was created; earlier exports stay untouched.`)
      setLastAutosave(null)
    } catch (exc: any) { setActionError(exc.message || 'Export failed.') }
    finally { setExporting(false) }
  }

  const restore = async (revisionId: number) => {
    setRevisionBusy(true); setActionError(''); setMessage('')
    try {
      const result = await postJSON<any>(`${M5_API}/projects/${initial.id}/revisions/${revisionId}/restore/`)
      applyProject(result.project)
      setMessage(`Restored revision #${revisionId}.`)
    } catch (exc: any) { setActionError(exc.message || 'Restore failed.') }
    finally { setRevisionBusy(false) }
  }

  const recover = () => {
    if (!recovery.recovery) return
    hist.reset(recovery.recovery.draft)
    recovery.dismissRecovery()
    setMessage('Recovered the newer local draft.')
  }
  const discardRecovery = () => { recovery.clearDraft() }

  const previewWarnings = previewMeta?.warnings ?? project.warnings ?? []
  return (
    <div className="m5-editor">
      <div className="m3-editor-head">
        <div className="m3-editor-title-block">
          <Link href="/projects" className="text-link m3-back">? My Projects</Link>
          <div className="m3-editor-meta"><SeriesPill series={project.series} /><span>{project.template.name}</span><span className={`m3-save-state ${dirty ? 'dirty' : 'saved'}`}>{autosaving ? 'Autosaving?' : lastAutosave ? `Autosaved ${new Date(lastAutosave).toLocaleTimeString('en-GB', { timeZone: 'Europe/Athens', hour: '2-digit', minute: '2-digit' })}` : dirty ? 'Unsaved changes' : 'Saved'}</span><span className="m5-kind-pill">Single image</span></div>
          <input className="m3-project-title" value={draft.name} onChange={(event) => hist.update({ ...draft, name: event.target.value })} aria-label="Project name" />
        </div>
        <div className="m3-editor-actions">
          <button className="button" onClick={hist.undo} disabled={!hist.canUndo} title="Undo (Ctrl+Z)">? Undo</button>
          <button className="button" onClick={hist.redo} disabled={!hist.canRedo} title="Redo (Ctrl+Shift+Z)">? Redo</button>
          <button className="button" onClick={duplicate}>Duplicate</button>
          <button className="button" onClick={openUpdate} disabled={diffBusy}>{diffBusy ? 'Diffing?' : 'Update data'}</button>
          <button className="button" onClick={() => save(false)} disabled={saving || exporting}>{saving ? 'Saving?' : 'Save'}</button>
          <button className="button primary" onClick={() => setConvertOpen(true)} disabled={saving || exporting} data-testid="convert-to-reel-button">Convert to Reel</button>
          <button className="button" onClick={() => setTab('exports')} disabled={saving || exporting}>Export package</button>
          <button className="button" onClick={exportPng} disabled={saving || exporting || previewMeta?.available === false}>{exporting ? 'Exporting?' : 'M5 PNG'}</button>
        </div>
      </div>
      <M6PlanBar project={project} onUpdated={updatePlanMeta} />
      {recovery.recovery && <div className="warning m5-recovery"><b>Recovered draft available.</b> A local draft newer than the saved project exists ({athensDate(new Date(recovery.recovery.savedAt).toISOString())}). <button className="button" onClick={recover}>Recover draft</button><button className="button" onClick={discardRecovery}>Discard</button></div>}
      {message && <div className="warning m3-success">{message}</div>}
      {actionError && <div className="warning error">{actionError}</div>}
      {previewError && <div className="warning error">Preview: {previewError}</div>}
      {project.stale.is_stale && <div className="warning-stack m3-warning-stack">{project.stale.reasons.map((reason) => <div className="warning" key={reason}>{reason}</div>)}</div>}
      {previewWarnings.length > 0 && <div className="warning-stack m3-warning-stack">{previewWarnings.map((warning: string) => <div className="warning" key={warning}>{warning}</div>)}</div>}
      <div className="m5-editor-grid">
        <section className="m3-editor-panel">
          <div className="m3-tabs">
            {(['controls', 'copy', 'design', 'evidence', 'revisions', 'exports'] as const).map((key) => <button key={key} className={tab === key ? 'active' : ''} onClick={() => setTab(key)}>{key === 'controls' ? 'Data controls' : key === 'copy' ? 'Copy' : key === 'design' ? 'Design' : key === 'evidence' ? 'Evidence' : key === 'revisions' ? 'Revisions' : 'Exports'}</button>)}
          </div>
          {tab === 'controls' && <ControlPanel template={project.template} config={draft.config} options={project.options} onChange={(config) => hist.update({ ...draft, config })} />}
          {tab === 'copy' && (
            <div className="m3-copy">
              <div className="m3-copy-head"><div><h3>Editorial copy</h3><p>Headline, subtitle and captions are editable English copy. Suggestions come from the frozen evidence.</p></div><button className="button" onClick={() => hist.update({ ...draft, headline: '', subtitle: '', headlineCustom: false, subtitleCustom: false }, true)}>Use evidence copy</button></div>
              <label className="m5-field"><span>Headline {draft.headlineCustom && <em className="m3-custom-badge">Custom</em>}</span><textarea rows={3} maxLength={220} value={effectiveHeadline} onChange={(event) => hist.update({ ...draft, headline: event.target.value, headlineCustom: true })} /><small>{effectiveHeadline.length}/220 ? {previewMeta?.suggestions?.headline ? `Evidence: ${previewMeta.suggestions.headline}` : 'Evidence suggestion available after preview.'}</small></label>
              <label className="m5-field"><span>Subtitle {draft.subtitleCustom && <em className="m3-custom-badge">Custom</em>}</span><textarea rows={3} maxLength={420} value={effectiveSubtitle} onChange={(event) => hist.update({ ...draft, subtitle: event.target.value, subtitleCustom: true })} /><small>{effectiveSubtitle.length}/420</small></label>
              <div className="m3-findings"><span className="m3-section-label">Evidence facts</span>{(previewMeta?.evidence?.findings ?? project.evidence?.findings ?? []).map((finding: string) => <div className="m3-finding" key={finding}>{finding}</div>)}</div>
              <CopyStudioPanel
                projectId={initial.id}
                kind="single"
                slides={[]}
                value={{ captions: draft.captions, copyData: draft.copyData, headlineAlternatives: draft.headlineAlternatives }}
                onChange={(copy) => hist.update({ ...draft, captions: copy.captions, copyData: copy.copyData, headlineAlternatives: copy.headlineAlternatives }, true)}
                onApplyHeadline={(text) => hist.update({ ...draft, headline: text, headlineCustom: true }, true)}
                copyMeta={project.copy_meta}
              />
            </div>
          )}
          {tab === 'design' && <DesignPanel value={draft.design} onChange={(design) => hist.update({ ...draft, design })} />}
          {tab === 'evidence' && <EvidencePanel evidence={previewMeta?.evidence || project.evidence} project={project} />}
          {tab === 'revisions' && <RevisionPanel project={project} onRestore={restore} busy={revisionBusy} />}
          {tab === 'exports' && (
            <div className="m6-exports-tab">
              <M6ExportPanel
                project={project}
                savePayload={() => singlePayload(draft)}
                previewPayload={() => ({ config: draft.config, design: draft.design, headline: draft.headlineCustom ? draft.headline : '', subtitle: draft.subtitleCustom ? draft.subtitle : '' })}
                onProjectChanged={refreshProject}
              />
              <div className="m6-legacy-export"><h4>Legacy M5 quick PNG</h4><M5ExportsPanel project={project} /></div>
            </div>
          )}
        </section>
        <section className="m3-preview-column">
          <div className="m3-preview-card">
            <div className="m3-preview-head"><div><span className="eyebrow">Live draft preview</span><h2>{project.template.name}</h2></div><div className="m3-device-toggle"><button className={device === 'feed' ? 'active' : ''} onClick={() => setDevice('feed')}>Feed 1080</button><button className={device === 'phone' ? 'active' : ''} onClick={() => setDevice('phone')}>Phone 390</button></div></div>
            <ScaledFrame html={previewHtml} phone={device === 'phone'} />
            {previewLoading && <div className="m3-preview-updating">Updating preview?</div>}
            <div className="m3-preview-foot"><span>Preview and PNG use the same M5 renderer.</span><a href={`${M5_API}/projects/${initial.id}/render/`} target="_blank" rel="noreferrer">Open saved full size ?</a></div>
          </div>
          <div className="m3-preview-notes"><span>Source {previewMeta?.evidence?.source?.data_date ?? project.evidence?.source?.data_date ?? '?'}</span><span>{previewMeta?.evidence?.sample_text ?? project.evidence?.sample_text ?? '?'}</span></div>
          {project.exports.length > 0 && <div className="m3-last-export"><span>Latest sequence export</span><a href={project.exports[0].url || '#'} target="_blank" rel="noreferrer">Open 1080?1350 PNG ?</a></div>}
        </section>
      </div>
      {diff && <UpdateDataModal diff={diff} onClose={() => setDiff(null)} onApply={applyUpdate} busy={diffBusy} />}
      {convertOpen && <ConvertToReelModal projectId={project.id} projectName={project.name} projectKind={project.kind} dirty={dirty} latestRevision={project.revisions?.[0] || null} onSave={() => save(false)} onClose={() => setConvertOpen(false)} />}
    </div>
  )
}

function M5ExportsPanel({ project }: { project: M5Project }) {
  if (!project.exports.length) return <Empty title="No M5 exports yet.">Use Export PNG. Every export writes a new ordered sequence and never overwrites prior files.</Empty>
  return (
    <div className="m5-export-list">
      {project.exports.map((row) => (
        <div className="m5-export-row" key={row.id}>
          <div><b>Slide {row.slide_index ?? 1}</b><span>{athensDate(row.created_at)} ? 1080?1350</span></div>
          <div className="m3-export-links">{row.url && <a className="button" href={row.url} target="_blank" rel="noreferrer">Open PNG</a>}</div>
        </div>
      ))}
    </div>
  )
}

/* --------------------------------------------------------------------------- */
/* Carousel editor                                                             */
/* --------------------------------------------------------------------------- */

function extractPreviews(project: M5Project): Record<string, Preview> {
  const map: Record<string, Preview> = {}
  const raw = project.previews || {}
  Object.entries(raw).forEach(([key, value]) => {
    if (typeof value === 'string') {
      map[key] = { index: 0, kind: 'slide', html: value }
    } else if (value && typeof value === 'object') {
      const preview = value as Preview
      if (preview.html) map[preview.id || key] = preview
    }
  })
  ;(project.slides || []).forEach((slide) => {
    if (slide.preview?.html) map[slide.id] = slide.preview
  })
  return map
}

function itemsToText(items: any[] | undefined): string {
  return (items || []).map((item) => typeof item === 'string' ? item : [item.mark, item.title, item.detail].filter(Boolean).join(' | ')).join('\n')
}

function textToItems(text: string): any[] {
  return text.split('\n').map((line) => line.trim()).filter(Boolean).map((line) => {
    const parts = line.split('|').map((part) => part.trim())
    if (parts.length >= 3) return { mark: parts[0], title: parts[1], detail: parts.slice(2).join(' | ') }
    if (parts.length === 2) return { mark: '', title: parts[0], detail: parts[1] }
    return { mark: '', title: line, detail: '' }
  })
}

function statsToText(stats: any[] | undefined): string {
  return (stats || []).map((item) => `${item.value || ''} | ${item.label || ''}`).join('\n')
}

function textToStats(text: string): any[] {
  return text.split('\n').map((line) => line.trim()).filter(Boolean).map((line) => {
    const parts = line.split('|').map((part) => part.trim())
    return { value: parts[0] || '', label: parts.slice(1).join(' | ') || '' }
  })
}

function CarouselEditor({ initial }: { initial: M5Project }) {
  const [project, setProject] = useState<M5Project>(initial)
  const hist = useHistoryState<CarouselDraft>(carouselDraft(initial))
  const draft = hist.state
  const [baseline, setBaseline] = useState(() => JSON.stringify(carouselPayload(carouselDraft(initial))))
  const draftKey = JSON.stringify(carouselPayload(draft))
  const dirty = draftKey !== baseline
  const [convertOpen, setConvertOpen] = useState(false)
  const [previews, setPreviews] = useState<Record<string, Preview>>(() => extractPreviews(initial))
  const [selectedId, setSelectedId] = useState<string>(() => initial.slides?.[0]?.id || '')
  const [tab, setTab] = useState<'slide' | 'data' | 'copy' | 'design' | 'evidence' | 'revisions' | 'exports'>('slide')
  const [device, setDevice] = useState<'feed' | 'phone'>('feed')
  const [saving, setSaving] = useState(false)
  const [autosaving, setAutosaving] = useState(false)
  const [lastAutosave, setLastAutosave] = useState<number | null>(null)
  const [exporting, setExporting] = useState(false)
  const [message, setMessage] = useState('')
  const [actionError, setActionError] = useState('')
  const [previewBusy, setPreviewBusy] = useState(false)
  const [diff, setDiff] = useState<any>(null)
  const [diffBusy, setDiffBusy] = useState(false)
  const [revisionBusy, setRevisionBusy] = useState(false)
  const [previewOpen, setPreviewOpen] = useState(false)
  const [previewIndex, setPreviewIndex] = useState(0)
  const [addOpen, setAddOpen] = useState(false)
  const [ideas, setIdeas] = useState<any[]>([])
  const [addIdeaId, setAddIdeaId] = useState('')
  const [addQuizId, setAddQuizId] = useState('')
  const [regenSelected, setRegenSelected] = useState<string[]>([])
  const [dragId, setDragId] = useState<string | null>(null)
  const [busyAction, setBusyAction] = useState('')

  const recovery = useDraftRecovery<CarouselDraft>(`m5:carousel:${initial.id}`, carouselDraft(initial), initial.updated_at)
  const selectedSlide = draft.slides.find((slide) => slide.id === selectedId) || draft.slides[0]
  const selectedPreview = selectedSlide ? previews[selectedSlide.id] : undefined
  const orderIds = draft.slides.map((slide) => slide.id)
  const previewKeyRef = useRef('')
  const designKeyRef = useRef(JSON.stringify(initial.design || {}))
  const orderKeyRef = useRef(orderIds.join(','))
  const saveRef = useRef<(autosave?: boolean) => Promise<boolean>>(async () => false)
  useUndoKeyboard(hist.undo, hist.redo)

  useEffect(() => {
    recovery.saveDraft(draft)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [draftKey])

  useEffect(() => {
    getJSON<{ results: any[] }>('/studio-api/v1/m4/ideas/?limit=200')
      .then((payload) => setIdeas(payload.results || []))
      .catch(() => setIdeas([]))
  }, [])

  const seriesIdeas = useMemo(() => ideas.filter((idea) => idea.series === initial.series && ['available', 'partial'].includes(idea.status || idea.data_status)), [ideas, initial.series])
  const chartIdeas = useMemo(() => seriesIdeas.filter((idea) => !['quiz_reveal', 'clue_reveal'].includes(idea.chart_type)), [seriesIdeas])
  const quizIdeas = useMemo(() => seriesIdeas.filter((idea) => ['quiz_reveal', 'clue_reveal'].includes(idea.chart_type)), [seriesIdeas])

  const applyProject = (next: M5Project, resetDraft = true) => {
    setProject({ ...next, options: next.options || project.options })
    const nextPreviews = extractPreviews(next)
    if (Object.keys(nextPreviews).length) setPreviews(nextPreviews)
    if (resetDraft) {
      const nextDraft = carouselDraft(next)
      hist.reset(nextDraft)
      setBaseline(JSON.stringify(carouselPayload(nextDraft)))
      const stillThere = nextDraft.slides.some((slide) => slide.id === selectedId)
      if (!stillThere) setSelectedId(nextDraft.slides[0]?.id || '')
    }
  }

  const reload = async (selectId?: string) => {
    const result = await getJSON<{ project: M5Project }>(`${M5_API}/projects/${initial.id}/`)
    applyProject(result.project)
    if (selectId) setSelectedId(selectId)
    return result.project
  }

  const refreshSequence = async (slides = draft.slides, design = draft.design) => {
    if (!slides.length) return
    try {
      const result = await postJSON<{ previews: Preview[] }>(`${M5_API}/projects/${initial.id}/preview-sequence/`, { slides: slides.map(slideRequest), design })
      const next: Record<string, Preview> = {}
      result.previews.forEach((preview) => { next[preview.id || ''] = preview })
      setPreviews(next)
    } catch (exc: any) {
      setActionError(exc.message || 'Sequence preview failed.')
    }
  }

  useEffect(() => {
    if (!selectedSlide) return
    const key = JSON.stringify({ slide: slideRequest(selectedSlide), design: draft.design, index: draft.slides.findIndex((slide) => slide.id === selectedSlide.id) })
    if (key === previewKeyRef.current) return
    const timer = window.setTimeout(async () => {
      previewKeyRef.current = key
      setPreviewBusy(true)
      try {
        const index = draft.slides.findIndex((slide) => slide.id === selectedSlide.id) + 1
        const result = await postJSON<{ html: string; slide: any; available: boolean }>(`${M5_API}/projects/${initial.id}/preview-slide/`, {
          slide: slideRequest(selectedSlide),
          index,
          total: draft.slides.length,
          design: draft.design,
        })
        setPreviews((current) => ({ ...current, [selectedSlide.id]: { id: selectedSlide.id, index, kind: selectedSlide.kind, headline: result.slide?.headline || selectedSlide.headline, html: result.html } }))
      } catch (exc: any) {
        setActionError(exc.message || 'Slide preview failed.')
      } finally {
        setPreviewBusy(false)
      }
    }, 320)
    return () => window.clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [JSON.stringify(selectedSlide ? slideRequest(selectedSlide) : {}), JSON.stringify(draft.design), selectedId, draft.slides.length])

  useEffect(() => {
    const key = JSON.stringify(draft.design || {})
    if (key === designKeyRef.current) return
    designKeyRef.current = key
    const timer = window.setTimeout(() => { void refreshSequence(draft.slides, draft.design) }, 700)
    return () => window.clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [JSON.stringify(draft.design)])

  useEffect(() => {
    const key = orderIds.join(',')
    if (key === orderKeyRef.current) return
    orderKeyRef.current = key
    const timer = window.setTimeout(() => { void refreshSequence(draft.slides, draft.design) }, 500)
    return () => window.clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [orderIds.join(',')])

  const updateSlide = (id: string, patch: Partial<Slide>, immediate = false) => {
    hist.update({ ...draft, slides: draft.slides.map((slide) => slide.id === id ? { ...slide, ...patch } : slide) }, immediate)
  }
  const updateSelected = (patch: Partial<Slide>, immediate = false) => {
    if (selectedSlide) updateSlide(selectedSlide.id, patch, immediate)
  }

  const save = async (autosave = false) => {
    if (autosave) setAutosaving(true); else setSaving(true)
    setActionError('')
    if (!autosave) setMessage('')
    const payload = carouselPayload(draft)
    try {
      const result = await postJSON<{ project: M5Project; autosaved: boolean }>(`${M5_API}/projects/${initial.id}/save/`, { ...payload, autosave })
      setProject({ ...result.project, options: result.project.options || project.options })
      if (!autosave) {
        applyProject(result.project, true)
        setMessage('Carousel saved. Reopening restores the exact slide order, evidence and copy.')
        setLastAutosave(null)
        recovery.clearDraft()
      } else {
        setBaseline(JSON.stringify(payload))
        setLastAutosave(Date.now())
      }
      return true
    } catch (exc: any) {
      setActionError(exc.message || (autosave ? 'Autosave failed; the local recovery draft is kept.' : 'Save failed.'))
      return false
    } finally {
      if (autosave) setAutosaving(false); else setSaving(false)
    }
  }
  saveRef.current = save

  useEffect(() => {
    if (!dirty || saving || exporting) return
    const timer = window.setTimeout(() => { void saveRef.current(true) }, 3800)
    return () => window.clearTimeout(timer)
  }, [draftKey, dirty, saving, exporting])

  const duplicateProject = async () => {
    setActionError('')
    try {
      const result = await postJSON<{ editor_url: string }>(`${M5_API}/projects/${initial.id}/duplicate/`)
      navigate(result.editor_url)
    } catch (exc: any) { setActionError(exc.message || 'Duplicate failed.') }
  }

  const openUpdate = async () => {
    setDiffBusy(true); setActionError('')
    try {
      const result = await getJSON<any>(`${M5_API}/projects/${initial.id}/update-data/diff/`)
      setDiff(result.diff)
    } catch (exc: any) { setActionError(exc.message || 'Could not build the update diff.') }
    finally { setDiffBusy(false) }
  }
  const applyUpdate = async () => {
    if (!diff) return
    setDiffBusy(true); setActionError('')
    try {
      const result = await postJSON<any>(`${M5_API}/projects/${initial.id}/update-data/apply/`, { expected_snapshot_id: diff.current_snapshot_id })
      setDiff(null)
      applyProject(result.project)
      setMessage((result.warnings || []).join(' ') || 'Carousel data updated after explicit confirmation.')
    } catch (exc: any) { setActionError(exc.message || 'Update failed.') }
    finally { setDiffBusy(false) }
  }

  const restore = async (revisionId: number) => {
    setRevisionBusy(true); setActionError('')
    try {
      const result = await postJSON<any>(`${M5_API}/projects/${initial.id}/revisions/${revisionId}/restore/`)
      applyProject(result.project)
      setMessage(`Restored revision #${revisionId}.`)
    } catch (exc: any) { setActionError(exc.message || 'Restore failed.') }
    finally { setRevisionBusy(false) }
  }

  const addSlide = async (payload: any, selectFirst = true) => {
    setBusyAction('add'); setActionError('')
    try {
      const result = await postJSON<{ slides: M5SlideMeta[] }>(`${M5_API}/projects/${initial.id}/slides/new/`, payload)
      const selected = result.slides?.[0]?.id
      await reload(selectFirst ? selected : undefined)
      setAddOpen(false)
      setMessage('Slide added.')
    } catch (exc: any) { setActionError(exc.message || 'Could not add slide.') }
    finally { setBusyAction('') }
  }

  const changeTemplate = async (value: string) => {
    if (!selectedSlide || !value) return
    setBusyAction('template'); setActionError('')
    try {
      const payload = value.startsWith('text:') ? { kind: value.slice(5) } : { template_key: value }
      await postJSON(`${M5_API}/projects/${initial.id}/slides/${selectedSlide.id}/template/`, payload)
      await reload(selectedSlide.id)
      setMessage('Slide template changed and evidence rebuilt from the frozen bundle.')
    } catch (exc: any) { setActionError(exc.message || 'Could not change the template.') }
    finally { setBusyAction('') }
  }

  const regenerate = async (ids: string[] = []) => {
    setBusyAction('regen'); setActionError('')
    try {
      const result = await postJSON<{ warnings: string[] }>(`${M5_API}/projects/${initial.id}/regenerate/`, { slide_ids: ids })
      await reload(selectedId)
      setMessage((result.warnings || []).join(' ') || 'Selected slides regenerated.')
      setRegenSelected([])
    } catch (exc: any) { setActionError(exc.message || 'Regeneration failed.') }
    finally { setBusyAction('') }
  }

  const moveSlide = (id: string, direction: -1 | 1) => {
    const index = draft.slides.findIndex((slide) => slide.id === id)
    const target = index + direction
    if (index < 0 || target < 0 || target >= draft.slides.length) return
    const next = [...draft.slides]
    ;[next[index], next[target]] = [next[target], next[index]]
    hist.update({ ...draft, slides: next }, true)
    setTimeout(() => { void refreshSequence(next, draft.design) }, 300)
  }
  const dropOn = (targetId: string) => {
    if (!dragId || dragId === targetId) return
    const from = draft.slides.findIndex((slide) => slide.id === dragId)
    const to = draft.slides.findIndex((slide) => slide.id === targetId)
    if (from < 0 || to < 0) return
    const next = [...draft.slides]
    const [moved] = next.splice(from, 1)
    next.splice(to, 0, moved)
    hist.update({ ...draft, slides: next }, true)
    setDragId(null)
    setTimeout(() => { void refreshSequence(next, draft.design) }, 300)
  }
  const duplicateSlide = (id: string) => {
    const index = draft.slides.findIndex((slide) => slide.id === id)
    if (index < 0) return
    const copy = clone(draft.slides[index])
    copy.id = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`
    delete copy.pair_id
    copy.headline = copy.headline ? `${copy.headline} (copy)` : copy.headline
    const next = [...draft.slides]
    next.splice(index + 1, 0, copy)
    hist.update({ ...draft, slides: next }, true)
    setSelectedId(copy.id)
    setTimeout(() => { void refreshSequence(next, draft.design) }, 300)
  }
  const deleteSlide = (id: string) => {
    if (draft.slides.length <= 1) { setActionError('A carousel needs at least one slide.'); return }
    const next = draft.slides.filter((slide) => slide.id !== id)
    hist.update({ ...draft, slides: next }, true)
    if (selectedId === id) setSelectedId(next[0]?.id || '')
    setTimeout(() => { void refreshSequence(next, draft.design) }, 300)
  }

  const exportSequence = async () => {
    setExporting(true); setActionError(''); setMessage('')
    try {
      const result = await postJSON<any>(`${M5_API}/projects/${initial.id}/export/`, carouselPayload(draft))
      setProject({ ...result.project, options: result.project.options || project.options })
      setBaseline(JSON.stringify(carouselPayload(draft)))
      setTab('exports')
      setMessage(`Exported ${result.exports.length} ordered slides at 1080×1350. Sequence ${result.sequence_id} is new; earlier files stay untouched.`)
      setLastAutosave(null)
    } catch (exc: any) { setActionError(exc.message || 'Export failed.') }
    finally { setExporting(false) }
  }

  const openFullPreview = async () => {
    setBusyAction('preview')
    try {
      await refreshSequence()
      setPreviewIndex(Math.max(0, draft.slides.findIndex((slide) => slide.id === selectedId)))
      setPreviewOpen(true)
    } finally { setBusyAction('') }
  }

  const recover = () => {
    if (!recovery.recovery) return
    hist.reset(recovery.recovery.draft)
    recovery.dismissRecovery()
    setMessage('Recovered the newer local carousel draft.')
  }
  const discardRecovery = () => recovery.clearDraft()

  const selectedIndex = selectedSlide ? draft.slides.findIndex((slide) => slide.id === selectedSlide.id) : 0
  const templateOptions = [
    { value: '', label: 'Choose a template…' },
    { value: 'text:cover', label: 'Text · Cover' },
    { value: 'text:closing', label: 'Text · Closing question' },
    { value: 'text:takeaway', label: 'Text · Takeaway' },
    { value: 'text:highlight', label: 'Text · Statistical highlight' },
    { value: 'text:custom', label: 'Text · Custom' },
    ...(initial.series === 'sunday' ? [
      { value: 'team_matchup', label: 'Sunday · Team Matchup' },
      { value: 'positional_matchup', label: 'Sunday · Positional Matchup' },
      { value: 'recent_form', label: 'Sunday · Recent Form Comparison' },
    ] : []),
    ...chartIdeas.map((idea) => ({ value: `idea:${idea.id}`, label: `${idea.title} · ${idea.chart_type.replace('_', ' ')}` })),
  ]

  return (
    <div className="m5-editor m5-carousel-editor">
      <div className="m3-editor-head">
        <div className="m3-editor-title-block">
          <Link href="/projects" className="text-link m3-back">← My Projects</Link>
          <div className="m3-editor-meta"><SeriesPill series={project.series} /><span className="m5-kind-pill">Carousel · {draft.slides.length} slides</span><span className={`m3-save-state ${dirty ? 'dirty' : 'saved'}`}>{autosaving ? 'Autosaving…' : lastAutosave ? `Autosaved ${new Date(lastAutosave).toLocaleTimeString('en-GB', { timeZone: 'Europe/Athens', hour: '2-digit', minute: '2-digit' })}` : dirty ? 'Unsaved changes' : 'Saved'}</span></div>
          <input className="m3-project-title" value={draft.name} onChange={(event) => hist.update({ ...draft, name: event.target.value })} aria-label="Carousel name" />
        </div>
        <div className="m3-editor-actions">
          <button className="button" onClick={hist.undo} disabled={!hist.canUndo} title="Undo (Ctrl+Z)">↶ Undo</button>
          <button className="button" onClick={hist.redo} disabled={!hist.canRedo} title="Redo (Ctrl+Shift+Z)">↷ Redo</button>
          <button className="button" onClick={duplicateProject}>Duplicate</button>
          <button className="button" onClick={openUpdate} disabled={diffBusy}>{diffBusy ? 'Diffing…' : 'Update data'}</button>
          <button className="button" onClick={() => save(false)} disabled={saving || exporting}>{saving ? 'Saving…' : 'Save'}</button>
          <button className="button primary" onClick={() => setConvertOpen(true)} disabled={saving || exporting} data-testid="convert-to-reel-button">Convert to Reel</button>
          <button className="button" onClick={openFullPreview} disabled={busyAction === 'preview'}>{busyAction === 'preview' ? 'Preparing…' : 'Full preview'}</button>
          <button className="button" onClick={() => setTab('exports')} disabled={saving || exporting}>Export package</button>
          <button className="button primary" onClick={exportSequence} disabled={saving || exporting}>{exporting ? 'Exporting…' : 'M5 sequence'}</button>
        </div>
      </div>
      <M6PlanBar
        project={project}
        onUpdated={(next) => setProject((current) => ({
          ...current,
          status: next.status ?? current.status,
          status_label: next.status_label ?? current.status_label,
          planned_date: next.planned_date ?? null,
          archived_at: next.archived_at ?? null,
          previous_status: next.previous_status ?? current.previous_status,
          is_archived: next.is_archived ?? current.is_archived,
        }))}
      />
      {recovery.recovery && <div className="warning m5-recovery"><b>Recovered draft available.</b> A local draft newer than the saved carousel exists ({athensDate(new Date(recovery.recovery.savedAt).toISOString())}). <button className="button" onClick={recover}>Recover draft</button><button className="button" onClick={discardRecovery}>Discard</button></div>}
      {message && <div className="warning m3-success">{message}</div>}
      {actionError && <div className="warning error">{actionError}</div>}
      {project.stale.is_stale && <div className="warning-stack m3-warning-stack">{project.stale.reasons.map((reason) => <div className="warning" key={reason}>{reason}</div>)}</div>}
      {project.warnings.length > 0 && <div className="warning-stack m3-warning-stack">{project.warnings.map((warning) => <div className="warning" key={warning}>{warning}</div>)}</div>}

      <div className="m5-carousel-toolbar">
        <div className="m5-add-wrap">
          <button className="button primary" onClick={() => setAddOpen((value) => !value)}>+ Add slide</button>
          {addOpen && (
            <div className="m5-add-menu">
              <div className="m5-add-section"><b>Text slides</b><div className="m5-add-buttons">
                {['cover', 'closing', 'takeaway', 'highlight', 'custom'].map((kind) => <button className="button" key={kind} onClick={() => addSlide({ kind, headline: kind === 'custom' ? 'Custom slide' : kind.replace(/_/g, ' ').replace(/\b\w/g, (char) => char.toUpperCase()), subtitle: kind === 'closing' ? 'Write the closing question in the slide inspector.' : '' })}>{kind}</button>)}
              </div></div>
              <div className="m5-add-section"><b>Chart from an idea</b><div className="m5-add-row"><select value={addIdeaId} onChange={(event) => setAddIdeaId(event.target.value)}><option value="">Choose idea…</option>{chartIdeas.map((idea) => <option key={idea.id} value={idea.id}>{idea.title}</option>)}</select><button className="button" disabled={!addIdeaId || busyAction === 'add'} onClick={() => addIdeaId && addSlide({ template_key: `idea:${addIdeaId}` })}>Add chart</button></div></div>
              {quizIdeas.length > 0 && <div className="m5-add-section"><b>Quiz + separate reveal</b><div className="m5-add-row"><select value={addQuizId} onChange={(event) => setAddQuizId(event.target.value)}><option value="">Choose quiz…</option>{quizIdeas.map((idea) => <option key={idea.id} value={idea.id}>{idea.title}</option>)}</select><button className="button" disabled={!addQuizId || busyAction === 'add'} onClick={() => addQuizId && addSlide({ template_key: `idea:${addQuizId}` })}>Add pair</button></div><small>The question slide is saved without the answer; the reveal is a separate slide.</small></div>}
            </div>
          )}
        </div>
        <div className="m5-toolbar-group">
          <button className="button" onClick={() => regenerate(regenSelected)} disabled={busyAction === 'regen'}>{busyAction === 'regen' ? 'Regenerating…' : regenSelected.length ? `Regenerate selected (${regenSelected.length})` : 'Regenerate unlocked slides'}</button>
          <button className="button" onClick={() => { setRegenSelected([]) }} disabled={regenSelected.length === 0}>Clear selection</button>
          <span className="muted small">Locked/approved slides are retained. {regenSelected.length > 0 ? 'Checked slides only.' : 'All unlocked chart slides.'}</span>
        </div>
      </div>

      <div className="m5-carousel-layout">
        <aside className="m5-slide-rail">
          <div className="m5-rail-head"><h2>Slides</h2><span>{draft.slides.length}</span></div>
          <div className="m5-rail-list">
            {draft.slides.map((slide, index) => (
              <div className={`m5-rail-item ${slide.id === selectedSlide?.id ? 'active' : ''}`} key={slide.id} draggable onDragStart={() => setDragId(slide.id)} onDragOver={(event) => event.preventDefault()} onDrop={() => dropOn(slide.id)}>
                <div className="m5-rail-tools">
                  <input type="checkbox" aria-label={`Select slide ${index + 1} for regeneration`} checked={regenSelected.includes(slide.id)} onChange={(event) => setRegenSelected((current) => event.target.checked ? [...current, slide.id] : current.filter((id) => id !== slide.id))} />
                  <span className="m5-drag-handle" title="Drag to reorder">⋮⋮</span>
                  <button className="m5-mini-button" onClick={() => moveSlide(slide.id, -1)} disabled={index === 0} aria-label="Move slide up">↑</button>
                  <button className="m5-mini-button" onClick={() => moveSlide(slide.id, 1)} disabled={index === draft.slides.length - 1} aria-label="Move slide down">↓</button>
                </div>
                <MiniSlide html={previews[slide.id]?.html} label={slide.headline || slide.kind} active={slide.id === selectedSlide?.id} onClick={() => setSelectedId(slide.id)} index={index + 1} kind={slide.locked ? `${slide.kind} · locked` : slide.kind} />
                <div className="m5-rail-actions"><button className="m5-mini-button" onClick={() => duplicateSlide(slide.id)}>Duplicate</button><button className="m5-mini-button danger" onClick={() => deleteSlide(slide.id)}>Delete</button></div>
              </div>
            ))}
          </div>
          <button className="button m5-wide" onClick={() => setAddOpen(true)}>+ Add slide</button>
        </aside>

        <section className="m5-carousel-stage">
          <div className="m5-stage-head"><div><span className="eyebrow">Selected slide {selectedIndex + 1} / {draft.slides.length}</span><h2>{selectedSlide?.headline || selectedSlide?.kind || 'No slide'}</h2></div><div className="m3-device-toggle"><button className={device === 'feed' ? 'active' : ''} onClick={() => setDevice('feed')}>Feed 1080</button><button className={device === 'phone' ? 'active' : ''} onClick={() => setDevice('phone')}>Phone 390</button></div></div>
          <div className="m5-stage-frame">
            {selectedSlide ? <ScaledFrame html={selectedPreview?.html || ''} phone={device === 'phone'} /> : <Empty title="No slide selected." />}
          </div>
          {previewBusy && <div className="m3-preview-updating">Updating slide preview…</div>}
          <div className="m5-stage-actions">
            <button className="button" onClick={() => selectedSlide && duplicateSlide(selectedSlide.id)} disabled={!selectedSlide}>Duplicate slide</button>
            <button className="button" onClick={() => selectedSlide && deleteSlide(selectedSlide.id)} disabled={!selectedSlide || draft.slides.length <= 1}>Delete slide</button>
            <button className="button" onClick={() => setPreviewOpen(true)} disabled={!selectedSlide}>Preview sequence</button>
            <a className="button" href={`${M5_API}/projects/${initial.id}/render/?slide_id=${selectedSlide?.id || ''}`} target="_blank" rel="noreferrer">Open slide full size</a>
          </div>
        </section>

        <aside className="m5-inspector">
          <div className="m3-tabs">
            {(['slide', 'data', 'copy', 'design', 'evidence', 'revisions', 'exports'] as const).map((key) => <button key={key} className={tab === key ? 'active' : ''} onClick={() => setTab(key)}>{key === 'slide' ? 'Slide' : key === 'data' ? 'Data controls' : key === 'copy' ? 'Copy' : key === 'design' ? 'Design' : key === 'evidence' ? 'Evidence' : key === 'revisions' ? 'Revisions' : 'Exports'}</button>)}
          </div>
          {!selectedSlide ? <Empty title="Add a slide to begin." /> : (
            <>
              {tab === 'slide' && (
                <div className="m5-inspector-body">
                  <div className="m5-slide-kind-row"><span className="m5-kind-pill">{selectedSlide.kind}</span>{selectedSlide.locked && <span className="m5-lock-pill">Approved / locked</span>}</div>
                  <label className="m5-field"><span>Template</span><select value={selectedSlide.template_key || ''} onChange={(event) => changeTemplate(event.target.value)} disabled={busyAction === 'template' || ['quiz', 'reveal'].includes(selectedSlide.kind)}>{templateOptions.map((option) => <option value={option.value} key={option.value}>{option.label}</option>)}</select><small>{['quiz', 'reveal'].includes(selectedSlide.kind) ? 'Quiz/reveal pairs are managed together from the Add slide menu.' : 'Changing the template rebuilds evidence on the frozen bundle.'}</small></label>
                  <div className="m5-design-grid">
                    <label className="m5-field"><span>Kicker / label</span><input value={selectedSlide.kicker || ''} maxLength={60} onChange={(event) => updateSelected({ kicker: event.target.value })} placeholder="Evidence kicker by default" /></label>
                    <label className="m5-field"><span>Issue label</span><input value={selectedSlide.issue || ''} maxLength={60} onChange={(event) => updateSelected({ issue: event.target.value })} placeholder="Evidence issue by default" /></label>
                  </div>
                  <label className="m5-field"><span>Headline {selectedSlide.headline_custom && <em className="m3-custom-badge">Custom</em>}</span><textarea rows={3} maxLength={220} value={selectedSlide.headline_custom ? (selectedSlide.headline || '') : (selectedSlide.evidence?.headline || selectedSlide.headline || '')} onChange={(event) => updateSelected({ headline: event.target.value, headline_custom: true })} /></label>
                  {!['cover', 'closing', 'highlight', 'takeaway', 'custom'].includes(selectedSlide.kind) && <label className="m5-field"><span>Subtitle {selectedSlide.subtitle_custom && <em className="m3-custom-badge">Custom</em>}</span><textarea rows={2} maxLength={420} value={selectedSlide.subtitle_custom ? (selectedSlide.subtitle || '') : (selectedSlide.evidence?.subtitle || selectedSlide.subtitle || '')} onChange={(event) => updateSelected({ subtitle: event.target.value, subtitle_custom: true })} /></label>}
                  {selectedSlide.kind === 'closing' && <label className="m5-field"><span>Closing question</span><textarea rows={3} value={selectedSlide.question || selectedSlide.subtitle || ''} onChange={(event) => updateSelected({ question: event.target.value, subtitle: event.target.value })} /></label>}
                  {['cover', 'closing'].includes(selectedSlide.kind) && <label className="m5-field"><span>Items · one per line: MARK | Title | Detail</span><textarea rows={4} value={itemsToText(selectedSlide.items)} onChange={(event) => updateSelected({ items: textToItems(event.target.value) })} /></label>}
                  {['takeaway', 'highlight'].includes(selectedSlide.kind) && <label className="m5-field"><span>Bullets · one per line</span><textarea rows={5} value={(selectedSlide.bullets || []).map((item: any) => typeof item === 'string' ? item : item.title || '').join('\n')} onChange={(event) => updateSelected({ bullets: event.target.value.split('\n').map((line) => line.trim()).filter(Boolean) })} /></label>}
                  {selectedSlide.kind === 'highlight' && <label className="m5-field"><span>Stat tiles · one per line: Value | Label</span><textarea rows={4} value={statsToText(selectedSlide.stats)} onChange={(event) => updateSelected({ stats: textToStats(event.target.value) })} /></label>}
                  {selectedSlide.kind === 'custom' && <label className="m5-field"><span>Paragraphs · one per line</span><textarea rows={6} value={(selectedSlide.paragraphs || []).join('\n')} onChange={(event) => updateSelected({ paragraphs: event.target.value.split('\n').map((line) => line.trim()).filter(Boolean) })} /></label>}
                  <label className="m5-check-field"><input type="checkbox" checked={!!selectedSlide.locked} onChange={(event) => updateSelected({ locked: event.target.checked }, true)} /><span>Approved / locked — keep this slide out of regeneration</span></label>
                  <div className="m5-danger-row"><button className="button" onClick={() => duplicateSlide(selectedSlide.id)}>Duplicate slide</button><button className="button danger" onClick={() => deleteSlide(selectedSlide.id)} disabled={draft.slides.length <= 1}>Delete slide</button></div>
                  <SlideDesignPanel value={selectedSlide.design || {}} onChange={(design) => updateSelected({ design })} />
                </div>
              )}
              {tab === 'data' && (
                <div className="m5-inspector-body">
                  {['cover', 'closing', 'highlight', 'takeaway', 'custom'].includes(selectedSlide.kind) ? <p className="muted small">This is a text slide. Data controls apply to chart slides.</p> : <ControlPanel template={{ key: selectedSlide.template_key || '', name: selectedSlide.headline || '', series: initial.series, issue: '', kicker: '', description: '', controls: (ideas.find((idea) => `idea:${idea.id}` === selectedSlide.template_key)?.filters || project.template?.controls || []) }} config={selectedSlide.config || {}} options={project.options} onChange={(config) => updateSelected({ config })} />}
                </div>
              )}
              {tab === 'design' && <div className="m5-inspector-body"><DesignPanel value={draft.design} onChange={(design) => hist.update({ ...draft, design })} title="Global theme" /><SlideDesignPanel value={selectedSlide.design || {}} onChange={(design) => updateSelected({ design })} /></div>}
              {tab === 'copy' && (
                <div className="m5-inspector-body">
                  <CopyStudioPanel
                    projectId={initial.id}
                    kind="carousel"
                    slides={draft.slides.map((slide, index) => ({ id: slide.id, index: index + 1, kind: slide.kind, headline: slide.headline, locked: slide.locked }))}
                    value={{ captions: draft.captions, copyData: draft.copyData, headlineAlternatives: draft.headlineAlternatives }}
                    onChange={(copy) => hist.update({ ...draft, captions: copy.captions, copyData: copy.copyData, headlineAlternatives: copy.headlineAlternatives }, true)}
                    onApplyHeadline={(text) => hist.update({
                      ...draft,
                      slides: draft.slides.map((slide) => slide.kind === 'cover' ? { ...slide, headline: text, headline_custom: true } : slide),
                    }, true)}
                    copyMeta={project.copy_meta}
                  />
                </div>
              )}
              {tab === 'evidence' && <div className="m5-inspector-body"><EvidencePanel evidence={selectedSlide.evidence} project={project} /></div>}
              {tab === 'revisions' && <div className="m5-inspector-body"><RevisionPanel project={project} onRestore={restore} busy={revisionBusy} /></div>}
              {tab === 'exports' && (
                <div className="m5-inspector-body">
                  <M6ExportPanel
                    project={project}
                    savePayload={() => carouselPayload(draft)}
                    previewPayload={() => ({ slides: draft.slides.map(slideRequest), design: draft.design })}
                    onProjectChanged={() => {
                      getJSON<{ project: M5Project }>(`${M5_API}/projects/${initial.id}/`).then((payload) => applyProject(payload.project)).catch(() => {})
                    }}
                  />
                  <div className="m6-legacy-export"><h4>Legacy M5 quick PNG sequence</h4><M5ExportsPanel project={project} /></div>
                </div>
              )}
            </>
          )}
        </aside>
      </div>
      {diff && <UpdateDataModal diff={diff} onClose={() => setDiff(null)} onApply={applyUpdate} busy={diffBusy} />}
      {previewOpen && <SequencePreviewModal project={project} previews={previews} order={orderIds} initial={previewIndex} onClose={() => setPreviewOpen(false)} />}
      {convertOpen && <ConvertToReelModal projectId={project.id} projectName={project.name} projectKind={project.kind} dirty={dirty} latestRevision={project.revisions?.[0] || null} onSave={() => save(false)} onClose={() => setConvertOpen(false)} />}
    </div>
  )
}

/* --------------------------------------------------------------------------- */
/* Entry point                                                                 */
/* --------------------------------------------------------------------------- */

export function M5ProjectEditorPage({ id }: { id: number }) {
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [project, setProject] = useState<M5Project | null>(null)
  const load = () => {
    setLoading(true); setError('')
    getJSON<{ project: M5Project }>(`${M5_API}/projects/${id}/`)
      .then((payload) => { setProject(payload.project); setLoading(false) })
      .catch((exc: Error) => { setError(exc.message); setLoading(false) })
  }
  useEffect(load, [id])
  if (loading) return <Spinner label="Loading the M5 editor…" />
  if (error || !project) return <ErrorState message={error} retry={load} />
  return project.kind === 'carousel' ? <CarouselEditor initial={project} key={`${project.id}-${project.updated_at}`} /> : <SingleEditor initial={project} key={`${project.id}-${project.updated_at}`} />
}

export { DashboardPage as M5DashboardPage, MatchupCenterPage as M5MatchupCenterPage }
