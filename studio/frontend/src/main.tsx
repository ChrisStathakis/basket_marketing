import React, { useEffect, useMemo, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { M5DashboardPage, M5MatchupCenterPage, M5ProjectEditorPage } from './m5'
import { M6CalendarPage, M6ExportHistoryPanel, M6ProjectsPage } from './m6'
import { M7SundayPage, M7WednesdayPage } from './m7'
import { M98PackagesPage } from './m9_8'
import { M99ExportCenter } from './export_center'
import { M9VideoDashboardPage, M9VideoEditorPage } from './video'
import { M9VideoTemplatesPage } from './video_templates'
import { M9AudioLibraryPage } from './audio_library'
import './styles.css'

type ApiState = 'loading' | 'ready' | 'error'

interface Dashboard {
  season: string | null
  api: { connected: boolean; message: string; base: string }
  snapshot: {
    id: number; created_at: string; season: string; status: string;
    counts: Record<string, number>; quality: { issues?: string[] }; raw_dir: string;
  } | null
  counts: {
    teams: number; players: number; qualified_players: number;
    completed_games: number; upcoming_games: number; fixtures_next_week: number;
  }
  last_sync: string | null
  last_run: { status: string; message: string; started_at: string | null; finished_at: string | null }
  next_week: {
    start: string; end: string;
    games: Array<{ id: number; date: string; round: string; home: string; away: string }>
  }
  warnings: string[]
  prototypes: Prototype[]
}

interface Prototype {
  name: string; slug: string; series: string; relpath: string; url: string; bytes: number
}

interface Asset {
  name: string; kind: string; relpath: string; url: string; bytes: number
}

interface Fixture {
  id: number; date: string; round: string; home: string; away: string;
  home_mark: string; away_mark: string; is_played: boolean
}

interface AppSettings {
  season: { id: number; title: string } | null
  timezone: string
  api_base: string
  snapshot: Dashboard['snapshot']
  paths: Record<string, string>
  features: Record<string, string | boolean>
}

interface M3Control {
  key: string
  type: string
  label: string
  min?: number
  max?: number
  step?: number
  default?: unknown
  help?: string
  choices?: Array<[string, string]>
}

interface M3Template {
  key: string
  name: string
  series: 'wednesday' | 'sunday'
  issue: string
  kicker: string
  description: string
  controls: M3Control[]
}

interface M3TeamOption {
  id: number
  name: string
  short: string
  mark: string
  games_played: number
  wins: number
  losses: number
  ppp_diff: number | null
}

interface M3PlayerOption {
  id: number
  name: string
  last: string
  team: string
  team_id: number
  team_short: string
  mark: string
  position: string
  qualified: boolean
  usage: number | null
  ts: number | null
  minutes: number | null
  attempts: number | null
  pct: number | null
}

interface M3Fixture {
  id: number
  date: string
  round: string
  home: string
  away: string
  home_id: number
  away_id: number
  home_short: string
  away_short: string
  home_mark: string
  away_mark: string
}

interface M3Week {
  start: string
  end: string
  label: string
  rounds: string[]
  is_double_round: boolean
  games: M3Fixture[]
  game_count: number
  defaults: Record<string, number>
}

interface M3MetricOption { key: string; label: string }

interface M3Options {
  teams: M3TeamOption[]
  players: M3PlayerOption[]
  weeks: M3Week[]
  metrics: M3MetricOption[]
  data: {
    season: { api_id: number; title: string; code: string; label: string } | null
    snapshot: Dashboard['snapshot']
    source: { label: string; data_date: string; season_label: string; snapshot_id: number | null }
    generated_at: string
  }
  templates?: M3Template[]
  status?: {
    api: { connected: boolean; message: string }
    snapshot: Dashboard['snapshot']
    season: { api_id: number; title: string; code: string; label: string } | null
    last_run: { started_at: string | null; finished_at: string | null; status: string; message: string }
    cached: boolean
    data_date: string
    message: string
  }
}

interface M3Evidence {
  template_key: string
  template_name: string
  series: 'wednesday' | 'sunday'
  issue: string
  kicker: string
  available: boolean
  headline: string
  subtitle: string
  source: { label: string; data_date: string; season_label: string; snapshot_id: number | null; snapshot_created_at: string | null }
  filters: { items: Array<{ label: string; value: string }>; summary: string }
  sample: string
  sample_text: string
  units: string
  qualifications: string[]
  warnings: string[]
  findings: string[]
  config: Record<string, any>
  signature: string
  captions: { instagram: string; facebook: string }
  resolved: Record<string, any>
  unavailable_message?: string
}

interface M3Export {
  id: number
  url: string | null
  path: string
  phone_url: string | null
  phone_path: string | null
  html_path: string | null
  width: number
  height: number
  created_at: string | null
  metadata: Record<string, any>
}

interface M3Stale {
  is_stale: boolean
  reasons: string[]
  snapshot_changed: boolean
  claims_flagged: boolean
  signature_changed: boolean
  project_snapshot_id: number | null
  current_snapshot_id: number | null
}

interface M3Project {
  id: number
  name: string
  template_key: string
  template: M3Template
  series: 'wednesday' | 'sunday'
  snapshot_id: number | null
  config: Record<string, any>
  headline: string
  subtitle: string
  captions: { instagram: string; facebook: string }
  suggestions: { headline: string; subtitle: string; captions: { instagram: string; facebook: string } }
  captions_edited: { instagram: boolean; facebook: boolean }
  custom: { headline: boolean; subtitle: boolean }
  evidence: M3Evidence
  evidence_signature: string
  warnings: string[]
  available: boolean
  claims_stale: boolean
  stale: M3Stale
  render_error: string
  preview_url: string
  created_at: string | null
  updated_at: string | null
  exports: M3Export[]
  options?: M3Options
}

interface M3ProjectSummary {
  id: number
  name: string
  kind?: 'single' | 'carousel'
  slide_count?: number
  template_key: string
  template_name: string
  series: 'wednesday' | 'sunday'
  headline: string
  snapshot_id: number | null
  snapshot_date: string | null
  updated_at: string | null
  claims_stale: boolean
  stale: M3Stale
  export_count: number
  preview_url: string
}

interface M3Preview {
  html: string
  config: Record<string, any>
  evidence: M3Evidence
  suggestions: { headline: string; subtitle: string; captions: { instagram: string; facebook: string } }
  captions: { instagram: string; facebook: string }
  captions_current: { instagram: string; facebook: string }
  custom: { headline: boolean; subtitle: boolean; captions: { instagram: boolean; facebook: boolean } }
  warnings: string[]
  available: boolean
  stale: M3Stale
  signature: string
  draft_signature_changed: boolean
}

interface M4Counts {
  registered: number
  canonical: number
  custom: number
  available: number
  partial: number
  blocked: number
  missing_source?: number
  missing_ingestion?: number
  implementation_gaps: number
  favorites: number
  rendered?: number
  rendered_ok?: number
  render_failures?: number
}

interface M4ChartType {
  key: string
  name: string
  clarity: number
  description: string
}

interface M4RenderRow {
  rendered?: boolean
  overflow_ok?: boolean
  chart_nodes?: number
  render_error?: string
  png?: string | null
  phone?: string | null
}

interface M4Idea {
  id: number
  db_id: number | null
  title: string
  series: 'wednesday' | 'sunday'
  metric: string
  chart_type: string
  chart_name: string
  entity_type: string
  required_data: string[]
  filters: M3Control[]
  data_status: string
  status: string
  status_label: string
  status_note: string
  blocked_reason: string
  visual_clarity: number
  temporal_scope: string
  is_custom: boolean
  base_id: number | null
  favorite: boolean
  headline: string | null
  subtitle: string | null
  findings: string[]
  sample_text: string | null
  units: string | null
  config: Record<string, any>
  selected_fixture: Record<string, any> | null
  distinctiveness: number
  reliability: number
  preview_url: string
  open_url: string
  can_preview: boolean
  can_create: boolean
  render?: M4RenderRow | null
}

interface M4LibraryResponse {
  count: number
  returned: number
  counts: M4Counts
  filters: { q: string; series: string; chart_type: string; entity: string; status: string; favorite: boolean; custom: boolean }
  data: {
    season: M3Options['data']['season']
    snapshot: M3Options['data']['snapshot']
    source: M3Options['data']['source']
    league: Record<string, number> | null
  }
  chart_types: M4ChartType[]
  render_matrix: string | null
  results: M4Idea[]
}

interface M4HistoryRow {
  kind: string
  created_at: string | null
  metadata: Record<string, any>
}

interface M4DetailResponse {
  idea: M4Idea
  evidence: M3Evidence
  config: Record<string, any>
  history: M4HistoryRow[]
  favorite: boolean
  can_preview: boolean
  can_create: boolean
  data: {
    season: M3Options['data']['season']
    snapshot: M3Options['data']['snapshot']
    source: M3Options['data']['source']
  }
}

interface M4PreviewResponse {
  html: string
  evidence: M3Evidence
  status: string
  available: boolean
  reason: string
  config: Record<string, any>
  headline: string
  subtitle: string
  captions: { instagram: string; facebook: string }
  warnings: string[]
}

interface M4DiscoveryCandidate {
  id: number
  db_id: number | null
  title: string
  series: 'wednesday' | 'sunday'
  metric: string
  chart_type: string
  chart_name: string
  entity_type: string
  status: string
  status_note: string
  headline: string | null
  subtitle: string | null
  findings: string[]
  sample_text: string | null
  units: string | null
  config: Record<string, any>
  selected_fixture: Record<string, any> | null
  scores: Record<'distinctiveness' | 'reliability' | 'novelty' | 'timeliness' | 'visual_clarity', number>
  weights: Record<string, number>
  total: number
  explanations: Record<string, string>
  summary: string
  saved: boolean
  suppressed: string | null
  open_url: string
  favorite?: boolean
}

interface M4DiscoveryResponse {
  weights: Record<string, number>
  counts: { registered: number; active: number; ranked: number; suppressed: number; returned: number }
  candidates: M4DiscoveryCandidate[]
  suppressed: M4DiscoveryCandidate[]
  series: string | null
}

const NAV = [
  ['/', 'Dashboard'],
  ['/create', 'Create Content'],
  ['/generate/wednesday', 'Generate Wednesday'],
  ['/generate/sunday', 'Generate Sunday'],
  ['/packages', 'Reel Packages'],
  ['/video', 'Video Studio'],
  ['/video/templates', 'Video Templates'],
  ['/video/audio', 'Audio Library'],
  ['/discover', 'Discover Insights'],
  ['/ideas', 'Ideas Library'],
  ['/matchups', 'Matchup Center'],
  ['/projects', 'My Projects'],
  ['/calendar', 'Content Calendar'],
  ['/asset-library', 'Asset Library'],
  ['/exports', 'Export Center'],
  ['/data', 'Data Manager'],
  ['/settings', 'Settings'],
] as const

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

async function postJSON<T>(path: string): Promise<T> {
  const response = await fetch(path, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'X-CSRFToken': getCookie('csrftoken'), 'Content-Type': 'application/json' },
    body: '{}',
  })
  const text = await response.text()
  let data: any = null
  try { data = text ? JSON.parse(text) : null } catch { data = { error: text } }
  if (!response.ok) throw new Error(data?.error || data?.message || `HTTP ${response.status}`)
  return data as T
}

async function sendJSON<T>(path: string, method: string, payload: unknown): Promise<T> {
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

function seriesName(series: string): string {
  return series === 'wednesday' ? 'Wednesday · Stat Drop' : 'Sunday · Matchup Watch'
}

function athensDate(value: string | null): string {
  if (!value) return 'Never'
  try {
    return new Date(value).toLocaleString('en-GB', { timeZone: 'Europe/Athens', dateStyle: 'medium', timeStyle: 'short' })
  } catch { return value }
}

function bytes(value: number): string {
  if (value > 1024 * 1024) return `${(value / 1024 / 1024).toFixed(1)} MB`
  if (value > 1024) return `${(value / 1024).toFixed(0)} KB`
  return `${value} B`
}

function navigate(path: string) {
  window.history.pushState({}, '', path)
  window.dispatchEvent(new PopStateEvent('popstate'))
}

function Link({ href, children, className = '' }: { href: string; children: React.ReactNode; className?: string }) {
  return <a href={href} className={className} onClick={(event) => { event.preventDefault(); navigate(href) }}>{children}</a>
}

function PageHeader({ eyebrow, title, description, action }: { eyebrow: string; title: string; description: string; action?: React.ReactNode }) {
  return (
    <div className="page-head">
      <div>
        <div className="eyebrow">{eyebrow}</div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {action && <div className="page-action">{action}</div>}
    </div>
  )
}

function Card({ label, value, detail, tone = '' }: { label: string; value: React.ReactNode; detail?: string; tone?: string }) {
  return (
    <div className={`metric-card ${tone}`}>
      <div className="metric-label">{label}</div>
      <div className="metric-value">{value}</div>
      {detail && <div className="metric-detail">{detail}</div>}
    </div>
  )
}

function Loading() { return <div className="state-card">Loading validated snapshot…</div> }
function ErrorState({ message, retry }: { message: string; retry?: () => void }) {
  return <div className="state-card error"><strong>Could not load data.</strong><p>{message}</p>{retry && <button onClick={retry}>Retry</button>}</div>
}

function useDashboard() {
  const [state, setState] = useState<ApiState>('loading')
  const [data, setData] = useState<Dashboard | null>(null)
  const [error, setError] = useState('')
  const load = () => {
    setState('loading')
    getJSON<Dashboard>('/studio-api/v1/dashboard/')
      .then((payload) => { setData(payload); setState('ready') })
      .catch((exc: Error) => { setError(exc.message); setState('error') })
  }
  useEffect(load, [])
  return { state, data, error, reload: load }
}

function DashboardPage() {
  const { state, data, error, reload } = useDashboard()
  if (state === 'loading') return <Loading />
  if (state === 'error' || !data) return <ErrorState message={error} retry={reload} />
  return (
    <>
      <PageHeader
        eyebrow="Catch & Stats Studio"
        title="Wednesday and Sunday, without the scramble."
        description="A local production desk for validated EuroLeague statistics, editorial graphics and carousels."
        action={<div className="action-row"><Link href="/create" className="button primary">Create content</Link><Link href="/ideas" className="button">90 ideas</Link><Link href="/data" className="button">Data Manager</Link></div>}
      />
      {data.warnings.length > 0 && (
        <div className="warning-stack">
          {data.warnings.map((warning) => <div className="warning" key={warning}>{warning}</div>)}
        </div>
      )}
      <div className="metrics-grid">
        <Card label="API status" value={<span className={data.api.connected ? 'status ok' : 'status bad'}>{data.api.connected ? 'Connected' : 'Unreachable'}</span>} detail={data.api.message} />
        <Card label="Active season" value={data.season || '—'} detail="Resolved dynamically from the API" />
        <Card label="Teams" value={data.counts.teams} detail="Current team-season rows" />
        <Card label="Players" value={data.counts.players} detail={`${data.counts.qualified_players} qualified at min 5 GP`} />
        <Card label="Completed games" value={data.counts.completed_games} detail="Excluded from upcoming fixtures" />
        <Card label="Upcoming games" value={data.counts.upcoming_games} detail={`${data.counts.fixtures_next_week} in the next Mon–Sun window`} />
        <Card label="Last synchronization" value={data.last_sync ? athensDate(data.last_sync) : 'Never'} detail={data.snapshot?.status || 'No snapshot'} tone="wide" />
      </div>
      <div className="split-grid">
        <section className="panel">
          <div className="panel-head"><h2>Next confirmed window</h2><span>{data.next_week.start} → {data.next_week.end}</span></div>
          {data.next_week.games.length === 0 ? <div className="state-card">No confirmed fixtures in this window.</div> : (
            <div className="fixture-list">
              {data.next_week.games.map((game) => (
                <div className="fixture" key={game.id}>
                  <div className="fixture-date">{game.date}<span>R{game.round}</span></div>
                  <div className="fixture-teams">{game.home}<b>vs</b>{game.away}</div>
                </div>
              ))}
            </div>
          )}
          <Link href="/matchups" className="text-link">Open Matchup Center →</Link>
        </section>
        <section className="panel">
          <div className="panel-head"><h2>M2.2 approved archive</h2><span>{data.prototypes.length} real-data exports</span></div>
          {data.prototypes.length === 0 ? <div className="state-card">No prototype exports yet. Run the export command.</div> : (
            <div className="prototype-grid">
              {data.prototypes.map((prototype) => (
                <a className="prototype" href={prototype.url} target="_blank" rel="noreferrer" key={prototype.slug}>
                  <img src={prototype.url} alt={prototype.name} />
                  <span>{prototype.series} · {prototype.name}</span>
                </a>
              ))}
            </div>
          )}
          <Link href="/ideas/archive" className="text-link">Inspect the approved M2.2 archive →</Link>
        </section>
      </div>
      <div className="panel">
        <div className="panel-head"><h2>M3 workflows are live</h2><span>Six editable, snapshot-bound templates</span></div>
        <p className="muted">Start from any approved direction, change the inputs, edit the English copy, save the project and export a 1080×1350 PNG. Saved projects keep their frozen evidence when global data refreshes.</p>
        <div className="m3-quick-grid">
          {M3_TEMPLATE_LINKS.map(([key, label, series], index) => (
            <Link href="/create" className={`m3-quick-card ${series}`} key={key}>
              <span className="m3-quick-index">{String(index + 1).padStart(2, '0')}</span>
              <b>{label}</b>
              <small>{seriesName(series)}</small>
            </Link>
          ))}
        </div>
        <Link href="/create" className="text-link">Open Create Content →</Link>
      </div>
      <div className="panel">
        <div className="panel-head"><h2>M4 idea library is live</h2><span>90 ideas · 20 visualization types</span></div>
        <p className="muted">Every canonical Wednesday and Sunday idea is registered with its exact metric, required data, filters, chart type and honest availability. Preview real evidence, favorite or duplicate ideas, and create snapshot-bound projects from anything the data supports.</p>
        <div className="m3-action-row"><Link href="/ideas" className="button">Browse the 90 ideas</Link><Link href="/discover" className="button">Open discovery</Link><Link href="/ideas/archive" className="text-link">M2.2 archive →</Link></div>
      </div>
      <div className="panel">
        <div className="panel-head"><h2>Quality gate</h2><span>{data.snapshot?.quality?.issues?.length ? 'Issues recorded' : 'No recorded issues'}</span></div>
        {data.snapshot?.quality?.issues?.length ? (
          <ul className="issue-list">{data.snapshot.quality.issues.map((issue) => <li key={issue}>{issue}</li>)}</ul>
        ) : <p className="muted">The current snapshot passed the recorded count, completion, duplicate, positional-sum and percentage-range checks.</p>}
        <p className="muted small">Raw snapshot: {data.snapshot?.raw_dir || '—'}</p>
      </div>
    </>
  )
}

function DataManagerPage() {
  const { state, data, error, reload } = useDashboard()
  const [syncing, setSyncing] = useState(false)
  const [syncMessage, setSyncMessage] = useState('')
  const [syncError, setSyncError] = useState('')
  const [quality, setQuality] = useState<{ issues?: string[] } | null>(null)

  const sync = async () => {
    setSyncing(true); setSyncError(''); setSyncMessage('')
    try {
      const result = await postJSON<{ ok: boolean; snapshot: Dashboard['snapshot'] }>('/studio-api/v1/sync/')
      setSyncMessage(result.ok ? `Synchronization completed: ${result.snapshot?.season || ''}` : 'Unknown response')
      setQuality(result.snapshot?.quality || null)
      reload()
    } catch (exc: any) {
      setSyncError(exc.message || 'Synchronization failed')
    } finally {
      setSyncing(false)
    }
  }

  if (state === 'loading') return <Loading />
  if (state === 'error' || !data) return <ErrorState message={error} retry={reload} />
  const qualityIssues = (quality || data.snapshot?.quality)?.issues ?? []

  return (
    <>
      <PageHeader eyebrow="Data Manager" title="Every number has a source." description="Explicit read-only Catch & Stats live synchronization, snapshot status and the checks that protect the editorial output. Refresh validated data in the M7 wizards only re-validates the frozen local snapshot; Sync data here is the explicit live fetch and only affects new projects after validation." action={<button className="button primary" disabled={syncing} onClick={sync}>{syncing ? 'Synchronizing…' : 'Sync data'}</button>} />
      <div className="m7-sync-distinction"><b>Current action:</b> “Sync data” performs an explicit live read-only fetch from Catch &amp; Stats and writes a new validated snapshot; previous snapshots and all frozen project bundles remain unchanged. The M7 “Refresh validated data (local)” control makes zero external calls.</div>
      {(syncMessage || syncError) && <div className={syncError ? 'warning error' : 'warning'}>{syncError || syncMessage}</div>}
      <div className="metrics-grid">
        <Card label="API" value={<span className={data.api.connected ? 'status ok' : 'status bad'}>{data.api.connected ? 'Connected' : 'Unreachable'}</span>} detail={data.api.base} />
        <Card label="Active season" value={data.season || '—'} detail={`Snapshot ${data.snapshot?.season || '—'}`} />
        <Card label="Teams" value={data.counts.teams} detail="Current season" />
        <Card label="Players" value={data.counts.players} detail={`${data.counts.qualified_players} min-5-GP qualified`} />
        <Card label="Completed games" value={data.counts.completed_games} detail="Completed only" />
        <Card label="Upcoming games" value={data.counts.upcoming_games} detail="Not used for performance" />
        <Card label="Last sync" value={data.last_sync ? athensDate(data.last_sync) : 'Never'} detail={data.last_run.status} tone="wide" />
      </div>
      {data.warnings.length > 0 && <div className="warning-stack">{data.warnings.map((warning) => <div className="warning" key={warning}>{warning}</div>)}</div>}
      <div className="split-grid">
        <section className="panel">
          <div className="panel-head"><h2>Snapshot ledger</h2><span>Read-only source</span></div>
          <dl className="detail-list">
            <dt>Season</dt><dd>{data.snapshot?.season || '—'}</dd>
            <dt>Snapshot status</dt><dd>{data.snapshot?.status || '—'}</dd>
            <dt>Raw directory</dt><dd className="mono">{data.snapshot?.raw_dir || '—'}</dd>
            <dt>Last run</dt><dd>{data.last_run.started_at ? athensDate(data.last_run.started_at) : 'Never'}</dd>
            <dt>Run message</dt><dd>{data.last_run.message || '—'}</dd>
          </dl>
        </section>
        <section className="panel">
          <div className="panel-head"><h2>Quality checks</h2><span>Stored with the snapshot</span></div>
          {qualityIssues.length ? (
            <ul className="issue-list">{qualityIssues.map((issue: string) => <li key={issue}>{issue}</li>)}</ul>
          ) : <p className="muted">No issues recorded. The sync gate validates counts, duplicate ids, completed/upcoming separation, two team rows per game, positional sums and percentage ranges.</p>}
          <p className="muted small">If the API is unavailable, the last validated snapshot remains available and the sync error is shown without replacing it.</p>
        </section>
      </div>
    </>
  )
}

function AssetLibraryPage() {
  const [state, setState] = useState<ApiState>('loading')
  const [assets, setAssets] = useState<Asset[]>([])
  const [error, setError] = useState('')
  useEffect(() => {
    getJSON<{ results: Asset[] }>('/studio-api/v1/assets/')
      .then((payload) => { setAssets(payload.results); setState('ready') })
      .catch((exc: Error) => { setError(exc.message); setState('error') })
  }, [])
  if (state === 'loading') return <Loading />
  if (state === 'error') return <ErrorState message={error} />
  const brand = assets.filter((asset) => asset.kind === 'branding')
  const teams = assets.filter((asset) => asset.kind === 'teams')
  const players = assets.filter((asset) => asset.kind === 'players')
  return (
    <>
      <PageHeader eyebrow="Asset Library" title="Brand first. Marks second." description="The official Catch & Stats mark is preserved. Team and player imagery uses identifiable fallbacks until licensed assets are uploaded." />
      <div className="split-grid">
        <section className="panel">
          <div className="panel-head"><h2>Official branding</h2><span>{brand.length} files</span></div>
          {brand.length === 0 ? <div className="state-card">No branding assets found.</div> : (
            <div className="asset-grid">
              {brand.map((asset) => (
                <a className="asset" href={asset.url} target="_blank" rel="noreferrer" key={asset.relpath}>
                  <img src={asset.url} alt={asset.name} />
                  <div><strong>{asset.name}</strong><span>{bytes(asset.bytes)}</span></div>
                </a>
              ))}
            </div>
          )}
        </section>
        <section className="panel">
          <div className="panel-head"><h2>Fallback policy</h2><span>No invented identity</span></div>
          <div className="policy">
            <div><b>Team mark</b><span>Use the API team code/tv code in a branded badge.</span></div>
            <div><b>Player mark</b><span>Use initials when no licensed photograph exists.</span></div>
            <div><b>Team color</b><span>Do not invent it. Use the series palette.</span></div>
            <div><b>Upload path</b><span><code>data/assets/teams/&lt;id&gt;/</code> and <code>data/assets/players/&lt;id&gt;/</code></span></div>
          </div>
        </section>
      </div>
      <div className="split-grid">
        <section className="panel"><div className="panel-head"><h2>Team assets</h2><span>{teams.length}</span></div>{teams.length ? <AssetList assets={teams} /> : <p className="muted">No team logo uploads. Identifiable abbreviation marks are used in the M2 prototypes.</p>}</section>
        <section className="panel"><div className="panel-head"><h2>Player assets</h2><span>{players.length}</span></div>{players.length ? <AssetList assets={players} /> : <p className="muted">No player photographs. Initials/position fallbacks are used; no external scraping.</p>}</section>
      </div>
    </>
  )
}

function AssetList({ assets }: { assets: Asset[] }) {
  return <div className="asset-list">{assets.map((asset) => <a href={asset.url} target="_blank" rel="noreferrer" key={asset.relpath}><span>{asset.relpath}</span><small>{bytes(asset.bytes)}</small></a>)}</div>
}

function ArchivePage() {
  const [prototypes, setPrototypes] = useState<Prototype[]>([])
  const [state, setState] = useState<ApiState>('loading')
  const [error, setError] = useState('')
  useEffect(() => {
    getJSON<{ results: Prototype[] }>('/studio-api/v1/prototypes/')
      .then((payload) => { setPrototypes(payload.results); setState('ready') })
      .catch((exc: Error) => { setError(exc.message); setState('error') })
  }, [])
  if (state === 'loading') return <Loading />
  if (state === 'error') return <ErrorState message={error} />
  return (
    <>
      <PageHeader eyebrow="M2.2 archive" title="Six approved directions. Preserved exactly." description="The approved M2.2 visuals remain available here and in the export history. The current Ideas Library is the 90-idea M4 registry." action={<div className="action-row"><Link href="/ideas" className="button primary">Open the 90-idea library</Link><Link href="/create" className="button">Create content</Link></div>} />
      <div className="prototype-grid large">
        {prototypes.map((prototype) => (
          <a className="prototype" href={prototype.url} target="_blank" rel="noreferrer" key={prototype.slug}>
            <img src={prototype.url} alt={prototype.name} />
            <span>{prototype.series} · {prototype.name}</span>
          </a>
        ))}
      </div>
      <div className="panel">
        <div className="panel-head"><h2>Archive status</h2><span>Unchanged</span></div>
        <p className="muted">These six M2.2 designs are preserved. M3 turned the same directions into editable, snapshot-bound projects with live controls, deterministic captions and export history. M4 adds the 90-idea library and evidence-based discovery without replacing this archive.</p>
        <div className="m3-action-row"><Link href="/create" className="text-link">Open the six M3 workflows →</Link><Link href="/ideas" className="text-link">Open the M4 registry →</Link><Link href="/exports" className="text-link">Open export history →</Link></div>
      </div>
    </>
  )
}

function MatchupsPage() {
  const [state, setState] = useState<ApiState>('loading')
  const [data, setData] = useState<{ week: { start: string; end: string }; count: number; results: Fixture[] } | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    getJSON<{ week: { start: string; end: string }; count: number; results: Fixture[] }>('/studio-api/v1/games/?week=upcoming')
      .then((payload) => { setData(payload); setState('ready') })
      .catch((exc: Error) => { setError(exc.message); setState('error') })
  }, [])
  if (state === 'loading') return <Loading />
  if (state === 'error' || !data) return <ErrorState message={error} />
  return (
    <>
      <PageHeader eyebrow="Matchup Center" title="The next Monday–Sunday." description={`Confirmed fixtures only. ${data.count} games in the window, including double rounds.`} />
      <div className="metrics-grid">
        <Card label="Window start" value={data.week.start} />
        <Card label="Window end" value={data.week.end} />
        <Card label="Confirmed fixtures" value={data.count} detail="Completed games excluded" />
      </div>
      <div className="panel">
        <div className="panel-head"><h2>Fixtures</h2><span>Europe/Athens</span></div>
        <div className="fixture-list">
          {data.results.map((game) => (
            <div className="fixture" key={game.id}>
              <div className="fixture-date">{game.date}<span>R{game.round}</span></div>
              <div className="fixture-teams"><b className="mark">{game.home_mark}</b>{game.home}<span>vs</span><b className="mark">{game.away_mark}</b>{game.away}</div>
            </div>
          ))}
        </div>
      </div>
      <div className="panel">
        <div className="panel-head"><h2>Sunday M3 workflows</h2><span>Editable projects</span></div>
        <p className="muted">Team Matchup, Positional Matchup and Recent Form Comparison are now live M3 workflows. Choose a week; double rounds such as Rounds 17–18 are supported, then pick any confirmed fixture.</p>
        <Link href="/create" className="text-link">Create a Sunday matchup project →</Link>
      </div>
    </>
  )
}

function ExportsPage() {
  const [state, setState] = useState<ApiState>('loading')
  const [prototypes, setPrototypes] = useState<Prototype[]>([])
  const [m3Exports, setM3Exports] = useState<Array<M3Export & { project_name: string; project_id: number; template_key: string; series: string; snapshot_id: number | null; created_at: string | null }>>([])
  const [error, setError] = useState('')
  const load = () => {
    setState('loading')
    Promise.all([
      getJSON<{ results: Prototype[] }>('/studio-api/v1/prototypes/'),
      getJSON<{ results: Array<M3Export & { project_name: string; project_id: number; template_key: string; series: string; snapshot_id: number | null; created_at: string | null }> }>('/studio-api/v1/m3/exports/'),
    ])
      .then(([prototypePayload, m3Payload]) => {
        setPrototypes(prototypePayload.results)
        setM3Exports(m3Payload.results)
        setState('ready')
      })
      .catch((exc: Error) => { setError(exc.message); setState('error') })
  }
  useEffect(load, [])
  if (state === 'loading') return <Loading />
  if (state === 'error') return <ErrorState message={error} retry={load} />
  return (
    <>
      <PageHeader
        eyebrow="M9.9 Render Queue - Export Center &amp; History"
        title="Every export is inspectable and recoverable."
        description="The persistent local render queue (one worker, default concurrency 1) shows live status, real progress/ETA, preview, cancel/retry, MP4 downloads and ZIP bundles for M9.4?M9.8 renders. M6 responsive image packages and M3/M2.2 history remain below."
        action={<Link href="/create" className="button primary">Create content</Link>}
      />
      <M99ExportCenter />
      <M6ExportHistoryPanel />
      <div className="panel">
        <div className="panel-head"><h2>M3 project exports</h2><span>{m3Exports.length} files</span></div>
        {m3Exports.length === 0 ? (
          <div className="state-card"><strong>No M3 exports yet.</strong><p>Create a project and use Export PNG. Each export appears here with its frozen snapshot and phone preview.</p><Link href="/create" className="button primary">Open Create Content</Link></div>
        ) : (
          <div className="export-list">
            {m3Exports.map((row) => (
              <div className="export-row" key={row.id}>
                <div>
                  <strong>{row.project_name}</strong>
                  <span>{row.width}×{row.height} · snapshot #{row.snapshot_id ?? '—'} · {row.created_at ? athensDate(row.created_at) : '—'} · {row.template_key}</span>
                </div>
                <div className="m3-export-links">
                  <Link href={`/projects/${row.project_id}`} className="button">Open project</Link>
                  {row.url && <a className="button" href={row.url} target="_blank" rel="noreferrer">Open PNG</a>}
                  {row.phone_url && <a className="button" href={row.phone_url} target="_blank" rel="noreferrer">Phone 390</a>}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
      <div className="panel">
        <div className="panel-head"><h2>Approved M2.2 archive</h2><span>{prototypes.length} files</span></div>
        {prototypes.length === 0 ? <div className="state-card">No archive exports found.</div> : <div className="export-list">{prototypes.map((prototype) => (
          <div className="export-row" key={prototype.slug}>
            <div><strong>{prototype.name}</strong><span>{prototype.series} · {bytes(prototype.bytes)}</span></div>
            <div className="m3-export-links"><a className="button" href={prototype.url} target="_blank" rel="noreferrer">Open PNG</a></div>
          </div>
        ))}</div>}
      </div>
    </>
  )
}

const M3_TEMPLATE_LINKS = [
  ['pace_vs_ppp', 'Pace vs PPP Differential', 'wednesday'],
  ['usage_vs_ts', 'Usage vs True Shooting', 'wednesday'],
  ['three_point_snipers', 'Three-Point Snipers', 'wednesday'],
  ['team_matchup', 'Team Matchup', 'sunday'],
  ['positional_matchup', 'Positional Matchup', 'sunday'],
  ['recent_form', 'Recent Form Comparison', 'sunday'],
] as const

function SeriesBadge({ series }: { series: string }) {
  return <span className={`m3-series-badge ${series}`}>{seriesName(series)}</span>
}

function StaleNotice({ stale, extra = [] }: { stale?: M3Stale; extra?: string[] }) {
  const reasons = [...(stale?.reasons ?? []), ...extra].filter(Boolean)
  if (reasons.length === 0) return null
  return (
    <div className="warning-stack m3-warning-stack">
      {reasons.map((reason, index) => <div className="warning" key={`${index}-${reason}`}>{reason}</div>)}
    </div>
  )
}

function PreviewFrame({ html, device }: { html: string; device: 'feed' | 'phone' }) {
  const hostRef = useRef<HTMLDivElement>(null)
  const [scale, setScale] = useState(0.5)
  useEffect(() => {
    const host = hostRef.current
    if (!host) return
    const update = () => setScale(Math.max(0.1, host.clientWidth / 1080))
    update()
    const observer = new ResizeObserver(update)
    observer.observe(host)
    return () => observer.disconnect()
  }, [device])
  return (
    <div className={`m3-preview-shell ${device}`}>
      <div className="m3-preview-viewport" ref={hostRef} style={{ height: `${Math.round(1350 * scale)}px` }}>
        {html ? (
          <iframe
            title="Graphic preview"
            srcDoc={html}
            style={{ width: '1080px', height: '1350px', transform: `scale(${scale})`, transformOrigin: 'top left' }}
          />
        ) : <div className="m3-preview-placeholder">Preparing preview…</div>}
      </div>
    </div>
  )
}

function NumberField({ control, value, onChange }: { control: M3Control; value: any; onChange: (value: number) => void }) {
  return (
    <label className="m3-field">
      <span>{control.label}</span>
      <input
        type="number"
        min={control.min}
        max={control.max}
        step={control.step}
        value={value ?? ''}
        onChange={(event) => onChange(event.target.value === '' ? 0 : Number(event.target.value))}
      />
      {control.help && <small>{control.help}</small>}
    </label>
  )
}

function ToggleField({ control, value, onChange }: { control: M3Control; value: any; onChange: (value: boolean) => void }) {
  return (
    <label className="m3-toggle">
      <input type="checkbox" checked={!!value} onChange={(event) => onChange(event.target.checked)} />
      <span>{control.label}</span>
      {control.help && <small>{control.help}</small>}
    </label>
  )
}

function SelectField({ control, value, onChange }: { control: M3Control; value: any; onChange: (value: string) => void }) {
  return (
    <label className="m3-field">
      <span>{control.label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value)}>
        {(control.choices ?? []).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </select>
      {control.help && <small>{control.help}</small>}
    </label>
  )
}

function TeamPicker({ control, value, options, onChange }: { control: M3Control; value: any; options: M3Options; onChange: (value: number[]) => void }) {
  const selected: number[] = Array.isArray(value) ? value.map(Number) : []
  const max = control.max ?? 3
  const toggle = (id: number) => {
    if (selected.includes(id)) onChange(selected.filter((item) => item !== id))
    else if (selected.length < max) onChange([...selected, id])
  }
  return (
    <div className="m3-picker">
      <div className="m3-picker-head"><span>{control.label}</span><small>{selected.length}/{max} selected</small></div>
      {selected.length > 0 && (
        <div className="m3-chips">
          {selected.map((id) => {
            const team = options.teams.find((item) => item.id === id)
            return <button type="button" className="m3-chip" key={id} onClick={() => toggle(id)}>{team?.short ?? id} ×</button>
          })}
        </div>
      )}
      <div className="m3-picker-list">
        {options.teams.map((team) => (
          <label className={`m3-pick-row ${selected.includes(team.id) ? 'selected' : ''}`} key={team.id}>
            <input type="checkbox" checked={selected.includes(team.id)} onChange={() => toggle(team.id)} />
            <span className="m3-pick-mark">{team.mark}</span>
            <span className="m3-pick-copy">
              <b>{team.short}</b>
              <small>{team.games_played} GP · {team.wins}–{team.losses} · {team.ppp_diff == null ? 'N/A' : `${(team.ppp_diff * 100).toFixed(1)} per 100`}</small>
            </span>
          </label>
        ))}
      </div>
      <small className="m3-help">{control.help || 'Leave empty for the data-driven top three.'}</small>
    </div>
  )
}

function PlayerPicker({ control, value, options, onChange }: { control: M3Control; value: any; options: M3Options; onChange: (value: number[]) => void }) {
  const selected: number[] = Array.isArray(value) ? value.map(Number) : []
  const [query, setQuery] = useState('')
  const max = control.max ?? 3
  const toggle = (id: number) => {
    if (selected.includes(id)) onChange(selected.filter((item) => item !== id))
    else if (selected.length < max) onChange([...selected, id])
  }
  const filtered = options.players.filter((player) => {
    if (!query.trim()) return true
    const text = `${player.name} ${player.team} ${player.team_short} ${player.position}`.toLowerCase()
    return text.includes(query.trim().toLowerCase())
  }).slice(0, 60)
  return (
    <div className="m3-picker">
      <div className="m3-picker-head"><span>{control.label}</span><small>{selected.length}/{max} selected</small></div>
      {selected.length > 0 && (
        <div className="m3-chips">
          {selected.map((id) => {
            const player = options.players.find((item) => item.id === id)
            return <button type="button" className="m3-chip" key={id} onClick={() => toggle(id)}>{player?.last ?? id} ×</button>
          })}
        </div>
      )}
      <input className="m3-search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search player, team or position…" />
      <div className="m3-picker-list">
        {filtered.map((player) => (
          <label className={`m3-pick-row ${selected.includes(player.id) ? 'selected' : ''}`} key={player.id}>
            <input type="checkbox" checked={selected.includes(player.id)} onChange={() => toggle(player.id)} />
            <span className="m3-pick-copy">
              <b>{player.name}</b>
              <small>
                {player.team_short} · {player.position || '—'}
                {player.usage != null ? ` · ${player.usage.toFixed(1)}% usage` : ''}
                {player.attempts != null ? ` · ${player.attempts.toFixed(0)} 3PA` : ''}
                {!player.qualified ? ' · unqualified' : ''}
              </small>
            </span>
          </label>
        ))}
        {filtered.length === 0 && <div className="muted small">No players match this search.</div>}
      </div>
      <small className="m3-help">{control.help || 'Leave empty for the evidence leaders.'}</small>
    </div>
  )
}

function MetricsPicker({ control, value, options, onChange }: { control: M3Control; value: any; options: M3Options; onChange: (value: string[]) => void }) {
  const selected: string[] = Array.isArray(value) ? value.map(String) : []
  const max = control.max ?? 4
  const toggle = (key: string) => {
    if (selected.includes(key)) {
      if (selected.length > 1) onChange(selected.filter((item) => item !== key))
    } else if (selected.length < max) {
      onChange([...selected, key])
    }
  }
  return (
    <div className="m3-metrics">
      <div className="m3-picker-head"><span>{control.label}</span><small>{selected.length}/{max}</small></div>
      {options.metrics.map((metric) => (
        <label className={`m3-metric ${selected.includes(metric.key) ? 'selected' : ''}`} key={metric.key}>
          <input type="checkbox" checked={selected.includes(metric.key)} onChange={() => toggle(metric.key)} />
          <span>{metric.label}</span>
        </label>
      ))}
      <small className="m3-help">Keep at least one metric. Four fits the canvas comfortably.</small>
    </div>
  )
}

function WeekField({ control, value, options, onChange }: { control: M3Control; value: string; options: M3Options; onChange: (value: string) => void }) {
  return (
    <label className="m3-field">
      <span>{control.label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value)}>
        {options.weeks.map((week) => (
          <option key={week.start} value={week.start}>
            {week.label} · {week.game_count} games{week.is_double_round ? ` · double round (${week.rounds.join(', ')})` : ''}
          </option>
        ))}
      </select>
      <small>{control.help || 'Weeks come from confirmed, unplayed fixtures. Double rounds are supported.'}</small>
    </label>
  )
}

function FixtureField({ control, value, options, weekStart, onChange }: { control: M3Control; value: number; options: M3Options; weekStart: string; onChange: (value: number) => void }) {
  const week = options.weeks.find((item) => item.start === weekStart) ?? options.weeks[0]
  if (!week) return <div className="m3-field"><span>{control.label}</span><small className="muted">No confirmed upcoming fixtures in the bundle.</small></div>
  return (
    <label className="m3-field">
      <span>{control.label}</span>
      <select value={value} onChange={(event) => onChange(Number(event.target.value))}>
        {week.games.map((game) => (
          <option key={game.id} value={game.id}>
            {game.home_short} vs {game.away_short} · {game.date} · R{game.round}
          </option>
        ))}
      </select>
      <small>{control.help || 'Confirmed upcoming fixtures only.'}</small>
    </label>
  )
}

function ControlPanel({ template, config, options, onChange }: { template: M3Template; config: Record<string, any>; options: M3Options; onChange: (next: Record<string, any>) => void }) {
  const set = (key: string, value: any) => onChange({ ...config, [key]: value })
  const week = options.weeks.find((item) => item.start === config.week_start) ?? options.weeks[0]
  const updateWeek = (start: string) => {
    const nextWeek = options.weeks.find((item) => item.start === start)
    const defaultGame = nextWeek?.defaults?.[template.key] ?? nextWeek?.games?.[0]?.id ?? 0
    onChange({ ...config, week_start: start, game_id: defaultGame })
  }
  return (
    <div className="m3-controls">
      {template.controls.map((control) => {
        if (control.type === 'number') {
          return <NumberField key={control.key} control={control} value={config[control.key]} onChange={(value) => set(control.key, value)} />
        }
        if (control.type === 'boolean') {
          return <ToggleField key={control.key} control={control} value={config[control.key]} onChange={(value) => set(control.key, value)} />
        }
        if (control.type === 'team_multi') {
          return <TeamPicker key={control.key} control={control} value={config[control.key]} options={options} onChange={(value) => set(control.key, value)} />
        }
        if (control.type === 'player_multi') {
          return <PlayerPicker key={control.key} control={control} value={config[control.key]} options={options} onChange={(value) => set(control.key, value)} />
        }
        if (control.type === 'metrics') {
          return <MetricsPicker key={control.key} control={control} value={config[control.key]} options={options} onChange={(value) => set(control.key, value)} />
        }
        if (control.type === 'week') {
          return <WeekField key={control.key} control={control} value={config.week_start} options={options} onChange={updateWeek} />
        }
        if (control.type === 'fixture') {
          return <FixtureField key={control.key} control={control} value={config.game_id} options={options} weekStart={week?.start ?? ''} onChange={(value) => set(control.key, value)} />
        }
        if (control.type === 'select') {
          return <SelectField key={control.key} control={control} value={config[control.key]} onChange={(value) => set(control.key, value)} />
        }
        return null
      })}
      <div className="m3-control-note">
        <span>Data date</span><b>{options.data.source?.data_date || '—'}</b>
        <span>Snapshot</span><b>#{options.data.snapshot?.id ?? '—'}</b>
      </div>
    </div>
  )
}

function CopyPanel({
  headline, subtitle, captions, headlineCustom, subtitleCustom, captionsCustom,
  suggestions, captionsCurrent, findings,
  onHeadline, onSubtitle, onCaption, onResetCopy, onRegenerateCaptions,
}: {
  headline: string
  subtitle: string
  captions: { instagram: string; facebook: string }
  headlineCustom: boolean
  subtitleCustom: boolean
  captionsCustom: boolean
  suggestions: { headline: string; subtitle: string; captions: { instagram: string; facebook: string } } | null
  captionsCurrent: { instagram: string; facebook: string } | null
  findings: string[]
  onHeadline: (value: string) => void
  onSubtitle: (value: string) => void
  onCaption: (key: 'instagram' | 'facebook', value: string) => void
  onResetCopy: () => void
  onRegenerateCaptions: () => void
}) {
  return (
    <div className="m3-copy">
      <div className="m3-copy-head">
        <div><h3>Editorial copy</h3><p>Headline and subtitle are editable English copy. Suggestions come from the frozen evidence.</p></div>
        <button type="button" className="button" onClick={onResetCopy} disabled={!suggestions}>Use evidence copy</button>
      </div>
      <label className="m3-field">
        <span>Headline {headlineCustom && <em className="m3-custom-badge">Custom</em>}</span>
        <textarea rows={3} maxLength={220} value={headline} onChange={(event) => onHeadline(event.target.value)} />
        <small>{headline.length}/220 · {suggestions?.headline ? `Evidence: ${suggestions.headline}` : 'No evidence suggestion.'}</small>
      </label>
      <label className="m3-field">
        <span>Subtitle {subtitleCustom && <em className="m3-custom-badge">Custom</em>}</span>
        <textarea rows={3} maxLength={420} value={subtitle} onChange={(event) => onSubtitle(event.target.value)} />
        <small>{subtitle.length}/420 · {suggestions?.subtitle ? `Evidence: ${suggestions.subtitle}` : 'No evidence suggestion.'}</small>
      </label>
      <div className="m3-findings">
        <span className="m3-section-label">Evidence facts</span>
        {findings.map((finding) => <div className="m3-finding" key={finding}>{finding}</div>)}
      </div>
      <div className="m3-caption-head">
        <div><h3>Instagram &amp; Facebook captions</h3><p>Deterministic drafts from the current evidence, editable before export.</p></div>
        <button type="button" className="button" onClick={onRegenerateCaptions} disabled={!captionsCurrent}>Regenerate captions</button>
      </div>
      {(['instagram', 'facebook'] as const).map((key) => (
        <label className="m3-field" key={key}>
          <span>
            {key === 'instagram' ? 'Instagram caption' : 'Facebook caption'}
            {captionsCustom && <em className="m3-custom-badge">Custom / review</em>}
          </span>
          <textarea
            rows={key === 'instagram' ? 10 : 11}
            maxLength={key === 'instagram' ? 2200 : 5000}
            value={captions[key]}
            onChange={(event) => onCaption(key, event.target.value)}
          />
          <small>{captions[key].length}/{key === 'instagram' ? 2200 : 5000}</small>
        </label>
      ))}
    </div>
  )
}

function EvidencePanel({ evidence, project, preview }: { evidence: M3Evidence | null; project: M3Project; preview: M3Preview | null }) {
  const current = preview?.evidence ?? evidence
  return (
    <div className="m3-evidence">
      <div className="m3-evidence-card">
        <h3>Source &amp; sample</h3>
        <dl className="detail-list">
          <dt>Dataset</dt><dd>{current?.source?.label || 'Catch & Stats'}</dd>
          <dt>Data date</dt><dd>{current?.source?.data_date || '—'}</dd>
          <dt>Season</dt><dd>{current?.source?.season_label || '—'}</dd>
          <dt>Project snapshot</dt><dd>#{project.snapshot_id ?? '—'} (frozen)</dd>
          <dt>Sample</dt><dd>{current?.sample_text || '—'}</dd>
          <dt>Units</dt><dd>{current?.units || '—'}</dd>
        </dl>
      </div>
      <div className="m3-evidence-card">
        <h3>Filters applied</h3>
        <dl className="detail-list">
          {(current?.filters?.items ?? []).map((item) => <React.Fragment key={`${item.label}-${item.value}`}><dt>{item.label}</dt><dd>{item.value}</dd></React.Fragment>)}
        </dl>
      </div>
      <div className="m3-evidence-card">
        <h3>Qualifications</h3>
        <ul className="issue-list">{(current?.qualifications ?? []).map((item) => <li key={item}>{item}</li>)}</ul>
      </div>
      {(current?.warnings?.length ?? 0) > 0 && (
        <div className="m3-evidence-card">
          <h3>Evidence warnings</h3>
          <div className="warning-stack m3-warning-stack">{current!.warnings.map((warning) => <div className="warning" key={warning}>{warning}</div>)}</div>
        </div>
      )}
      <div className="m3-evidence-card">
        <h3>Snapshot policy</h3>
        <p className="muted small">
          This project reads its frozen bundle. Refreshing global data changes the snapshot used by new projects,
          not the evidence or copy in saved projects. Duplicate or create a new project if you want the new data.
        </p>
        <Link href="/data" className="text-link">Open Data Manager →</Link>
      </div>
    </div>
  )
}

function ExportsPanel({ project }: { project: M3Project }) {
  return (
    <div className="m3-exports">
      <div className="m3-copy-head">
        <div><h3>Project exports</h3><p>Every export writes a new filename. Previous PNGs are never overwritten.</p></div>
        <span className="m3-export-count">{project.exports.length} export{project.exports.length === 1 ? '' : 's'}</span>
      </div>
      {project.exports.length === 0 ? (
        <div className="state-card">No exports yet. Use <b>Export PNG</b> above; the current draft is saved first.</div>
      ) : (
        <div className="export-list">
          {project.exports.map((row) => (
            <div className="export-row m3-export-row" key={row.id}>
              <div>
                <strong>{row.metadata?.headline || project.headline || 'Export'}</strong>
                <span>{row.width}×{row.height} · {row.created_at ? athensDate(row.created_at) : '—'} · snapshot #{row.metadata?.snapshot_id ?? project.snapshot_id ?? '—'}</span>
              </div>
              <div className="m3-export-links">
                {row.url && <a className="button" href={row.url} target="_blank" rel="noreferrer">Open PNG</a>}
                {row.phone_url && <a className="button" href={row.phone_url} target="_blank" rel="noreferrer">Phone 390</a>}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function CreatePage() {
  const [state, setState] = useState<ApiState>('loading')
  const [options, setOptions] = useState<M3Options | null>(null)
  const [error, setError] = useState('')
  const [creating, setCreating] = useState('')
  const [createError, setCreateError] = useState('')
  const [syncing, setSyncing] = useState(false)
  const [syncMessage, setSyncMessage] = useState('')
  const [syncError, setSyncError] = useState('')
  const [m5Creating, setM5Creating] = useState('')

  const load = () => {
    setState('loading')
    setError('')
    getJSON<M3Options>('/studio-api/v1/m3/options/')
      .then((payload) => { setOptions(payload); setState('ready') })
      .catch((exc: Error) => { setError(exc.message); setState('error') })
  }
  useEffect(load, [])

  const create = async (templateKey: string) => {
    setCreating(templateKey)
    setCreateError('')
    try {
      const result = await sendJSON<{ project: M3Project }>('/studio-api/v1/m3/projects/', 'POST', { template_key: templateKey })
      navigate(`/projects/${result.project.id}`)
    } catch (exc: any) {
      setCreateError(exc.message || 'Could not create the project.')
    } finally {
      setCreating('')
    }
  }

  const sync = async () => {
    setSyncing(true)
    setSyncError('')
    setSyncMessage('')
    try {
      const result = await postJSON<{ ok: boolean; snapshot: Dashboard['snapshot'] }>('/studio-api/v1/sync/')
      setSyncMessage(result.ok ? `Data refreshed. New projects will use snapshot #${result.snapshot?.id ?? '—'}.` : 'Unknown sync response.')
      load()
    } catch (exc: any) {
      setSyncError(exc.message || 'Refresh failed; the cached validated snapshot remains available.')
    } finally {
      setSyncing(false)
    }
  }

  const createM5 = async (single: boolean) => {
    setM5Creating(single ? 'single' : 'carousel')
    setCreateError('')
    try {
      const result = await sendJSON<{ editor_url: string }>('/studio-api/v1/m5/carousels/', 'POST', { series: 'wednesday', single })
      navigate(result.editor_url)
    } catch (exc: any) {
      setCreateError(exc.message || 'Could not create the M5 project.')
      setM5Creating('')
    }
  }

  if (state === 'loading') return <Loading />
  if (state === 'error' || !options) return <ErrorState message={error} retry={load} />
  const templates = options.templates ?? []
  const wednesday = templates.filter((template) => template.series === 'wednesday')
  const sunday = templates.filter((template) => template.series === 'sunday')
  const status = options.status
  const canCreate = (template: M3Template) => template.series === 'wednesday' ? options.players.length > 0 : options.weeks.length > 0
  return (
    <>
      <PageHeader
        eyebrow="Create Content · M7"
        title="Generate from validated data or build manually."
        description="On-demand generation evaluates all Wednesday or Sunday concepts and saves an editable Draft. Manual M3/M4/M5 creation paths and the approved visual language remain available."
        action={<div className="action-row"><Link href="/ideas" className="button">90-idea library</Link><Link href="/projects" className="button">My Projects</Link><Link href="/matchups" className="button">Matchup Center</Link></div>}
      />
      {(syncMessage || syncError) && <div className={syncError ? 'warning error' : 'warning'}>{syncError || syncMessage}</div>}
      {createError && <div className="warning error">{createError}</div>}
      <div className="panel m7-create-panel">
        <div className="panel-head"><h2>M7 · On-demand generation</h2><span>Local Draft only · nothing published or scheduled</span></div>
        <div className="m7-create-grid">
          <article className="m7-create-card wednesday">
            <span className="m5-chip wednesday">Wednesday</span>
            <h3>Generate Wednesday Content</h3>
            <p>Evaluate all 60 Wednesday ideas, suppress recent repeats, preview up to five distinct candidates and choose a format before generating: Post, Carousel, editable vertical Reel or All Formats connected package (one pinned lineage, real MP4, captions, story and thumbnail).</p>
            <Link href="/generate/wednesday" className="button primary">Generate Wednesday Content</Link>
          </article>
          <article className="m7-create-card sunday">
            <span className="m5-chip sunday">Sunday</span>
            <h3>Generate Sunday Preview</h3>
            <p>Select a publication Sunday and following Monday–Sunday window, verify fixtures, confirm ranked matchups, evaluate 30 concepts per game and choose angles, then generate a Single Matchup Reel, Three Games to Watch, Carousel or All Formats connected package.</p>
            <Link href="/generate/sunday" className="button primary">Generate Sunday Preview</Link>
          </article>
        </div>
        <div className="m7-row-actions" style={{ marginTop: 10 }}><a className="button" href="/packages" data-testid="open-reel-packages">Open saved M9.8 Reel Packages</a><span className="muted small">Local packages: Post, Carousel, editable Reel + real MP4, Story, captions, thumbnail and complete ZIP from one pinned snapshot lineage. Silent export by default; optional M9.7 local audio is opt-in.</span></div>
      </div>
      <div className="m3-status-grid">
        <Card label="Active season" value={options.data.season?.title || '—'} detail="Resolved from the active data layer" />
        <Card label="Validated snapshot" value={`#${options.data.snapshot?.id ?? '—'}`} detail={options.data.source?.data_date || 'No data date'} />
        <Card label="API status" value={<span className={status?.api.connected ? 'status ok' : 'status bad'}>{status?.api.connected ? 'Connected' : 'Cached'}</span>} detail={status?.api?.message || 'Manual refresh available'} />
        <Card label="Upcoming weeks" value={options.weeks.length} detail={`${options.weeks.filter((week) => week.is_double_round).length} double-round weeks`} />
      </div>
      <div className="panel m5-create-panel">
        <div className="panel-head"><h2>M5 · Carousel and designed post</h2><span>Real multi-slide projects</span></div>
        <div className="m5-create-grid">
          <article className="m5-create-card wednesday">
            <span className="m5-chip wednesday">Wednesday</span>
            <h3>Stat Drop story</h3>
            <p>A cover, real idea charts, a statistical highlight and a takeaway. Fully editable, reorderable and exportable as ordered 1080×1350 PNGs.</p>
            <div className="m5-action-row"><button className="button primary" onClick={() => createM5(false)} disabled={!!m5Creating}>{m5Creating === 'carousel' ? 'Building…' : 'Build 5-slide story'}</button><button className="button" onClick={() => createM5(true)} disabled={!!m5Creating}>{m5Creating === 'single' ? 'Building…' : 'Single image'}</button></div>
          </article>
          <article className="m5-create-card sunday">
            <span className="m5-chip sunday">Sunday</span>
            <h3>Matchup Watch carousel</h3>
            <p>Select one to three upcoming games in the Matchup Center. The builder adds two complementary matchup slides per game plus a cover and closing question.</p>
            <div className="m5-action-row"><Link href="/matchups" className="button primary">Choose fixtures</Link><Link href="/discover" className="text-link">Find an idea first →</Link></div>
          </article>
          <article className="m5-create-card">
            <span className="m5-chip">Ideas</span>
            <h3>Start from any ready idea</h3>
            <p>Open the 90-idea library and use <b>Build carousel</b> on a ready or partial idea. Blocked ideas stay blocked; no unsafe share/CV estimate is revived.</p>
            <div className="m5-action-row"><Link href="/ideas" className="button">Open Ideas Library</Link><Link href="/discover" className="text-link">Discovery console →</Link></div>
          </article>
        </div>
      </div>
      <div className="panel m3-data-panel">
        <div className="panel-head"><h2>Data status</h2><span>{status?.cached ? 'Validated cache' : 'Live'}</span></div>
        <div className="m3-data-row">
          <div>
            <p className="muted">{status?.message || 'New projects use the current validated snapshot. Saved projects remain frozen to their own snapshot.'}</p>
            <p className="muted small">Last sync: {status?.last_run?.started_at ? athensDate(status.last_run.started_at) : 'Never'} · Data date: {options.data.source?.data_date || '—'} · {options.data.snapshot?.counts?.completed_games ?? '—'} completed games, {options.data.snapshot?.counts?.upcoming_games ?? '—'} upcoming.</p>
          </div>
          <button className="button" onClick={sync} disabled={syncing}>{syncing ? 'Refreshing…' : 'Refresh global data'}</button>
        </div>
      </div>
      <div className="m3-section-head"><h2>Wednesday · Stat Drop</h2><span>Orange editorial series</span></div>
      <div className="m3-template-grid">
        {wednesday.map((template, index) => (
          <article className="m3-template-card wednesday" key={template.key}>
            <div className="m3-template-top"><SeriesBadge series={template.series} /><span className="m3-template-index">{String(index + 1).padStart(2, '0')}</span></div>
            <h2>{template.name}</h2>
            <p>{template.description}</p>
            <div className="m3-template-controls">{template.controls.slice(0, 3).map((control) => <span key={control.key}>{control.label}</span>)}</div>
            <button className="button primary" onClick={() => create(template.key)} disabled={!!creating || !canCreate(template)}>
              {creating === template.key ? 'Creating…' : 'Use this template'}
            </button>
          </article>
        ))}
      </div>
      <div className="m3-section-head"><h2>Sunday · Matchup Watch</h2><span>Blue / turquoise matchup series</span></div>
      <div className="m3-template-grid">
        {sunday.map((template, index) => (
          <article className="m3-template-card sunday" key={template.key}>
            <div className="m3-template-top"><SeriesBadge series={template.series} /><span className="m3-template-index">{String(index + 1).padStart(2, '0')}</span></div>
            <h2>{template.name}</h2>
            <p>{template.description}</p>
            <div className="m3-template-controls">{template.controls.slice(0, 3).map((control) => <span key={control.key}>{control.label}</span>)}</div>
            <button className="button primary" onClick={() => create(template.key)} disabled={!!creating || !canCreate(template)}>
              {creating === template.key ? 'Creating…' : 'Use this template'}
            </button>
            {!canCreate(template) && <small className="m3-help">No confirmed upcoming fixtures in the current snapshot.</small>}
          </article>
        ))}
      </div>
      <div className="panel m3-policy-panel">
        <div className="panel-head"><h2>What is live now</h2><span>Scope guard</span></div>
        <p className="muted">These six M3 workflows remain the fast path for recurring single graphics. The M4 idea library, M4.1 historical evidence and the M5 carousel builder are live alongside them. Calendar scheduling, ZIP export-center workflows and publishing remain later milestones.</p>
        <div className="m3-action-row"><Link href="/ideas" className="text-link">Browse the 90-idea library →</Link><Link href="/discover" className="text-link">Open discovery →</Link></div>
      </div>
    </>
  )
}

function ProjectsPage() {
  const [state, setState] = useState<ApiState>('loading')
  const [projects, setProjects] = useState<M3ProjectSummary[]>([])
  const [error, setError] = useState('')
  const load = () => {
    setState('loading')
    getJSON<{ results: M3ProjectSummary[] }>('/studio-api/v1/m3/projects/')
      .then((payload) => { setProjects(payload.results); setState('ready') })
      .catch((exc: Error) => { setError(exc.message); setState('error') })
  }
  useEffect(load, [])
  if (state === 'loading') return <Loading />
  if (state === 'error') return <ErrorState message={error} retry={load} />
  return (
    <>
      <PageHeader
        eyebrow="My Projects"
        title={projects.length ? `${projects.length} project${projects.length === 1 ? '' : 's'} saved.` : 'No projects yet.'}
        description="Saved projects keep their frozen data bundle, evidence, headline, subtitle and captions. Refreshing global data does not change them."
        action={<Link href="/create" className="button primary">Create content</Link>}
      />
      {projects.length === 0 ? (
        <div className="state-card">
          <strong>Start from one of the six approved workflows.</strong>
          <p>Every project is editable, previewable and exportable at 1080×1350. Prior exports are never overwritten.</p>
          <Link href="/create" className="button primary">Open Create Content</Link>
        </div>
      ) : (
        <div className="m3-project-grid">
          {projects.map((project) => (
            <Link href={`/projects/${project.id}`} className="m3-project-card" key={project.id}>
              <div className="m3-project-top"><SeriesBadge series={project.series} />{project.stale.is_stale && <span className="m3-stale-pill">Stale claim warning</span>}{project.kind === 'carousel' && <span className="m5-kind-pill">{project.slide_count ?? 0} slides</span>}</div>
              <h2>{project.name}</h2>
              <p className="m3-project-headline">{project.headline}</p>
              <div className="m3-project-meta">
                <span>{project.template_name}</span>
                <span>Snapshot #{project.snapshot_id ?? '—'} · {project.snapshot_date || '—'}</span>
                <span>{project.export_count} export{project.export_count === 1 ? '' : 's'} · updated {project.updated_at ? athensDate(project.updated_at) : '—'}</span>
              </div>
              <span className="m3-open-link">Open editor →</span>
            </Link>
          ))}
        </div>
      )}
    </>
  )
}

function ProjectEditorPage({ id }: { id: number }) {
  const [state, setState] = useState<ApiState>('loading')
  const [project, setProject] = useState<M3Project | null>(null)
  const [error, setError] = useState('')
  const [reloadKey, setReloadKey] = useState(0)
  const [config, setConfig] = useState<Record<string, any>>({})
  const [headline, setHeadline] = useState('')
  const [subtitle, setSubtitle] = useState('')
  const [captions, setCaptions] = useState<{ instagram: string; facebook: string }>({ instagram: '', facebook: '' })
  const [name, setName] = useState('')
  const [headlineCustom, setHeadlineCustom] = useState(false)
  const [subtitleCustom, setSubtitleCustom] = useState(false)
  const [captionsCustom, setCaptionsCustom] = useState(false)
  const [activeTab, setActiveTab] = useState<'controls' | 'copy' | 'evidence' | 'exports'>('controls')
  const [device, setDevice] = useState<'feed' | 'phone'>('feed')
  const [previewHtml, setPreviewHtml] = useState('')
  const [previewMeta, setPreviewMeta] = useState<M3Preview | null>(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [previewError, setPreviewError] = useState('')
  const [saving, setSaving] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [message, setMessage] = useState('')
  const [actionError, setActionError] = useState('')
  const [lastExport, setLastExport] = useState<M3Export | null>(null)
  const savedStateRef = useRef('')
  const lastPreviewKey = useRef('')
  const requestSeq = useRef(0)

  const savedKeyFor = (payload: M3Project) => JSON.stringify({
    name: payload.name,
    config: payload.config,
    headline: payload.custom.headline ? (payload.headline || '') : '',
    subtitle: payload.custom.subtitle ? (payload.subtitle || '') : '',
    captions: (payload.captions_edited.instagram || payload.captions_edited.facebook) ? payload.captions : {},
    autoCaptions: !(payload.captions_edited.instagram || payload.captions_edited.facebook),
  })

  const applySavedProject = (payload: M3Project) => {
    setProject(payload)
    setConfig(payload.config)
    setHeadline(payload.headline || payload.suggestions.headline)
    setSubtitle(payload.subtitle || payload.suggestions.subtitle)
    setCaptions({ instagram: payload.captions.instagram || '', facebook: payload.captions.facebook || '' })
    setName(payload.name)
    setHeadlineCustom(payload.custom.headline)
    setSubtitleCustom(payload.custom.subtitle)
    setCaptionsCustom(payload.captions_edited.instagram || payload.captions_edited.facebook)
    savedStateRef.current = savedKeyFor(payload)
    lastPreviewKey.current = ''
  }

  useEffect(() => {
    let cancelled = false
    setState('loading')
    setError('')
    getJSON<{ project: M3Project }>(`/studio-api/v1/m3/projects/${id}/`)
      .then((payload) => {
        if (cancelled) return
        applySavedProject(payload.project)
        setState('ready')
      })
      .catch((exc: Error) => {
        if (cancelled) return
        setError(exc.message)
        setState('error')
      })
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, reloadKey])

  useEffect(() => {
    if (state !== 'ready' || !project) return
    const effectiveHeadline = headlineCustom ? headline : ''
    const effectiveSubtitle = subtitleCustom ? subtitle : ''
    const effectiveCaptions = captionsCustom ? captions : {}
    const key = JSON.stringify({
      config,
      headline: effectiveHeadline,
      subtitle: effectiveSubtitle,
      captions: effectiveCaptions,
      autoCaptions: !captionsCustom,
    })
    if (key === lastPreviewKey.current) return
    const timer = window.setTimeout(async () => {
      lastPreviewKey.current = key
      const seq = ++requestSeq.current
      setPreviewLoading(true)
      setPreviewError('')
      try {
        const result = await sendJSON<M3Preview>(`/studio-api/v1/m3/projects/${id}/preview/`, 'POST', {
          config,
          headline: effectiveHeadline,
          subtitle: effectiveSubtitle,
          captions: effectiveCaptions,
          auto_captions: !captionsCustom,
        })
        if (seq !== requestSeq.current) return
        setPreviewHtml(result.html)
        setPreviewMeta(result)
        if (!headlineCustom) setHeadline(result.suggestions.headline)
        if (!subtitleCustom) setSubtitle(result.suggestions.subtitle)
        if (!captionsCustom) setCaptions(result.captions_current)
      } catch (exc: any) {
        if (seq === requestSeq.current) setPreviewError(exc.message || 'Preview failed.')
      } finally {
        if (seq === requestSeq.current) setPreviewLoading(false)
      }
    }, 350)
    return () => window.clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state, project, config, headline, subtitle, captions, headlineCustom, subtitleCustom, captionsCustom, id])

  const payloadFor = () => ({
    name,
    config,
    headline: headlineCustom ? headline : '',
    subtitle: subtitleCustom ? subtitle : '',
    captions: captionsCustom ? captions : {},
    auto_captions: !captionsCustom,
  })

  const save = async () => {
    setSaving(true)
    setActionError('')
    setMessage('')
    try {
      const result = await sendJSON<{ project: M3Project }>(`/studio-api/v1/m3/projects/${id}/save/`, 'POST', payloadFor())
      applySavedProject(result.project)
      setMessage('Project saved. Reopening will restore this snapshot, evidence and copy.')
    } catch (exc: any) {
      setActionError(exc.message || 'Save failed.')
    } finally {
      setSaving(false)
    }
  }

  const exportPng = async () => {
    setExporting(true)
    setActionError('')
    setMessage('')
    try {
      const result = await sendJSON<{ ok: boolean; export: M3Export; project: M3Project }>(`/studio-api/v1/m3/projects/${id}/export/`, 'POST', payloadFor())
      applySavedProject(result.project)
      setLastExport(result.export)
      setActiveTab('exports')
      setMessage(`Exported ${result.export.width}×${result.export.height} PNG. A new filename was created; earlier exports stay untouched.`)
    } catch (exc: any) {
      setActionError(exc.message || 'Export failed.')
    } finally {
      setExporting(false)
    }
  }

  if (state === 'loading') return <Loading />
  if (state === 'error' || !project) return <ErrorState message={error} retry={() => setReloadKey((value) => value + 1)} />
  const options = project.options
  if (!options) return <ErrorState message="Project options are unavailable." retry={() => setReloadKey((value) => value + 1)} />
  const draftKey = JSON.stringify({
    name,
    config,
    headline: headlineCustom ? headline : '',
    subtitle: subtitleCustom ? subtitle : '',
    captions: captionsCustom ? captions : {},
    autoCaptions: !captionsCustom,
  })
  const dirty = draftKey !== savedStateRef.current
  const staleExtras: string[] = []
  if (previewMeta?.draft_signature_changed && (headlineCustom || subtitleCustom || captionsCustom)) {
    staleExtras.push('Evidence inputs changed while custom copy is in use. Review the copy before saving or exporting.')
  }
  const previewWarnings = previewMeta?.warnings ?? project.warnings ?? []

  return (
    <div className="m3-editor">
      <div className="m3-editor-head">
        <div className="m3-editor-title-block">
          <Link href="/projects" className="text-link m3-back">← My Projects</Link>
          <div className="m3-editor-meta">
            <SeriesBadge series={project.series} />
            <span>{project.template.name}</span>
            <span className={`m3-save-state ${dirty ? 'dirty' : 'saved'}`}>{dirty ? 'Unsaved changes' : 'Saved'}</span>
          </div>
          <input className="m3-project-title" value={name} onChange={(event) => setName(event.target.value)} aria-label="Project name" />
        </div>
        <div className="m3-editor-actions">
          <button className="button" onClick={save} disabled={saving || exporting}>{saving ? 'Saving…' : 'Save'}</button>
          <button className="button primary" onClick={exportPng} disabled={saving || exporting || previewMeta?.available === false}>{exporting ? 'Exporting…' : 'Export PNG'}</button>
        </div>
      </div>
      {message && <div className="warning m3-success">{message}</div>}
      {actionError && <div className="warning error">{actionError}</div>}
      {previewError && <div className="warning error">Preview: {previewError}</div>}
      <StaleNotice stale={project.stale} extra={staleExtras} />
      {previewWarnings.length > 0 && (
        <div className="warning-stack m3-warning-stack">
          {previewWarnings.map((warning) => <div className="warning" key={warning}>{warning}</div>)}
        </div>
      )}
      <div className="m3-editor-grid">
        <section className="m3-editor-panel">
          <div className="m3-tabs">
            {(['controls', 'copy', 'evidence', 'exports'] as const).map((tab) => (
              <button key={tab} className={activeTab === tab ? 'active' : ''} onClick={() => setActiveTab(tab)}>
                {tab === 'controls' ? 'Controls' : tab === 'copy' ? 'Copy' : tab === 'evidence' ? 'Evidence' : 'Exports'}
              </button>
            ))}
          </div>
          {activeTab === 'controls' && (
            <ControlPanel template={project.template} config={config} options={options} onChange={setConfig} />
          )}
          {activeTab === 'copy' && (
            <CopyPanel
              headline={headline}
              subtitle={subtitle}
              captions={captions}
              headlineCustom={headlineCustom}
              subtitleCustom={subtitleCustom}
              captionsCustom={captionsCustom}
              suggestions={previewMeta?.suggestions ?? project.suggestions}
              captionsCurrent={previewMeta?.captions_current ?? null}
              findings={previewMeta?.evidence?.findings ?? project.evidence.findings ?? []}
              onHeadline={(value) => { setHeadline(value); setHeadlineCustom(value.trim() !== '' && value !== (previewMeta?.suggestions.headline ?? '')) }}
              onSubtitle={(value) => { setSubtitle(value); setSubtitleCustom(value.trim() !== '' && value !== (previewMeta?.suggestions.subtitle ?? '')) }}
              onCaption={(key, value) => { setCaptions({ ...captions, [key]: value }); setCaptionsCustom(true) }}
              onResetCopy={() => {
                const suggestions = previewMeta?.suggestions ?? project.suggestions
                setHeadline(suggestions.headline)
                setSubtitle(suggestions.subtitle)
                setHeadlineCustom(false)
                setSubtitleCustom(false)
              }}
              onRegenerateCaptions={() => {
                if (previewMeta?.captions_current) {
                  setCaptions(previewMeta.captions_current)
                  setCaptionsCustom(false)
                }
              }}
            />
          )}
          {activeTab === 'evidence' && <EvidencePanel evidence={project.evidence} project={project} preview={previewMeta} />}
          {activeTab === 'exports' && <ExportsPanel project={project} />}
        </section>
        <section className="m3-preview-column">
          <div className="m3-preview-card">
            <div className="m3-preview-head">
              <div><span className="eyebrow">Live draft preview</span><h2>{project.template.name}</h2></div>
              <div className="m3-device-toggle">
                <button className={device === 'feed' ? 'active' : ''} onClick={() => setDevice('feed')}>Feed 1080</button>
                <button className={device === 'phone' ? 'active' : ''} onClick={() => setDevice('phone')}>Phone 390</button>
              </div>
            </div>
            <PreviewFrame html={previewHtml} device={device} />
            {previewLoading && <div className="m3-preview-updating">Updating preview…</div>}
            <div className="m3-preview-foot">
              <span>Preview and PNG use the same renderer.</span>
              <a href={project.preview_url} target="_blank" rel="noreferrer">Open saved full size →</a>
            </div>
          </div>
          <div className="m3-preview-notes">
            <span>Source {previewMeta?.evidence?.source?.data_date ?? project.evidence.source?.data_date ?? '—'}</span>
            <span>{previewMeta?.evidence?.sample_text ?? project.evidence.sample_text ?? '—'}</span>
          </div>
          {lastExport?.url && (
            <div className="m3-last-export">
              <span>Last export</span>
              <a href={lastExport.url} target="_blank" rel="noreferrer">Open 1080×1350 PNG →</a>
              {lastExport.phone_url && <a href={lastExport.phone_url} target="_blank" rel="noreferrer">Phone 390 →</a>}
            </div>
          )}
        </section>
      </div>
    </div>
  )
}

function m4Tone(status: string): 'ok' | 'partial' | 'blocked' {
  if (status === 'available') return 'ok'
  if (status === 'partial') return 'partial'
  return 'blocked'
}

function M4StatusPill({ status, label }: { status: string; label?: string }) {
  const fallback = status === 'available' ? 'Available'
    : status === 'partial' ? 'Partial data'
      : status === 'blocked_missing_source' ? 'Blocked: missing source field'
        : status === 'blocked_missing_ingestion' ? 'Blocked: missing ingestion'
          : status === 'blocked_implementation_gap' ? 'Implementation gap'
            : 'Blocked: missing data'
  return <span className={`m4-status ${m4Tone(status)}`}>{label || fallback}</span>
}

function M4IdeaCard({ idea, onPreview, onFavorite, favoriteBusy }: {
  idea: M4Idea
  onPreview: (idea: M4Idea) => void
  onFavorite: (idea: M4Idea) => void
  favoriteBusy: boolean
}) {
  return (
    <article className={`m4-idea-card ${idea.series}`}>
      <div className="m4-idea-top">
        <span className="m4-idea-number">{String(idea.id).padStart(2, '0')}</span>
        <div className="m4-idea-badges">
          <span className={`m4-series ${idea.series}`}>{idea.series === 'wednesday' ? 'Wed · Stat Drop' : 'Sun · Matchup'}</span>
          {idea.is_custom && <span className="m4-custom">Custom</span>}
        </div>
      </div>
      <Link href={`/ideas/${idea.id}`} className="m4-idea-title-link"><h2>{idea.title}</h2></Link>
      <p className="m4-idea-metric">{idea.metric}</p>
      <div className="m4-idea-pills">
        <M4StatusPill status={idea.status} label={idea.status_label} />
        <span className="m4-chip">{idea.chart_name}</span>
        <span className="m4-chip">{idea.entity_type}</span>
        {idea.render?.overflow_ok && <span className="m4-chip ok">Render gate ✓</span>}
      </div>
      <p className={`m4-idea-headline ${idea.can_preview ? '' : 'muted'}`}>
        {idea.headline || idea.blocked_reason || 'No calculation performed in this snapshot.'}
      </p>
      <div className="m4-idea-meta">
        <span>{idea.sample_text || 'Sample not available'}</span>
        <span>{idea.temporal_scope} · clarity {idea.visual_clarity}</span>
      </div>
      <div className="m4-idea-actions">
        <button className="button" onClick={() => onPreview(idea)}>{idea.can_preview ? 'Preview' : 'Why blocked?'}</button>
        <Link href={`/video/templates?idea=${idea.id}`} className="button">Video templates</Link>
        <Link href={`/ideas/${idea.id}`} className="button">Details</Link>
        <button
          type="button"
          className={`m4-star ${idea.favorite ? 'active' : ''}`}
          onClick={() => onFavorite(idea)}
          disabled={favoriteBusy}
          aria-label={idea.favorite ? `Remove idea ${idea.id} from favorites` : `Favorite idea ${idea.id}`}
          title={idea.favorite ? 'Remove from favorites' : 'Add to favorites'}
        >{favoriteBusy ? '…' : idea.favorite ? '★' : '☆'}</button>
      </div>
    </article>
  )
}

function M4PreviewModal({ idea, preview, loading, error, creating, onCreate, onClose }: {
  idea: M4Idea
  preview: M4PreviewResponse | null
  loading: boolean
  error: string
  creating: boolean
  onCreate: () => void
  onClose: () => void
}) {
  const [device, setDevice] = useState<'feed' | 'phone'>('feed')
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => { if (event.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])
  const evidence = preview?.evidence
  const warnings = preview?.warnings ?? []
  return (
    <div className="m4-modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}>
      <section className="m4-modal" role="dialog" aria-modal="true" aria-label={`${idea.title} preview`}>
        <header className="m4-modal-head">
          <div className="m4-modal-title">
            <span className="eyebrow">Idea {String(idea.id).padStart(2, '0')} · {seriesName(idea.series)}</span>
            <h2>{idea.title}</h2>
            <p>{idea.metric}</p>
          </div>
          <div className="m4-modal-controls">
            <div className="m3-device-toggle">
              <button className={device === 'feed' ? 'active' : ''} onClick={() => setDevice('feed')}>Feed 1080</button>
              <button className={device === 'phone' ? 'active' : ''} onClick={() => setDevice('phone')}>Phone 390</button>
            </div>
            <button className="m4-close" onClick={onClose} aria-label="Close preview">×</button>
          </div>
        </header>
        <div className="m4-modal-grid">
          <div className="m4-modal-preview">
            {loading ? (
              <div className="state-card">Rendering the current evidence preview…</div>
            ) : error ? (
              <div className="state-card error"><strong>Preview failed.</strong><p>{error}</p></div>
            ) : preview?.available ? (
              <PreviewFrame html={preview.html} device={device} />
            ) : (
              <div className="m4-blocked-panel">
                <span className="eyebrow">No calculation performed</span>
                <h3>This idea is blocked by missing data.</h3>
                <p>{preview?.reason || idea.blocked_reason || idea.status_note || 'The required dataset is not normalized.'}</p>
                <div className="m4-required-list">
                  {idea.required_data.map((item) => <span key={item}>{item}</span>)}
                </div>
              </div>
            )}
          </div>
          <aside className="m4-modal-side">
            <div className="m4-side-head">
              <M4StatusPill status={idea.status} label={idea.status_label} />
              <span className="m4-chip">{idea.chart_name}</span>
            </div>
            <dl className="detail-list m4-detail-list">
              <dt>Sample</dt><dd>{evidence?.sample_text || idea.sample_text || '—'}</dd>
              <dt>Units</dt><dd>{evidence?.units || idea.units || '—'}</dd>
              <dt>Data date</dt><dd>{evidence?.source?.data_date || '—'}</dd>
              <dt>Visualization</dt><dd>{idea.chart_name}</dd>
            </dl>
            {warnings.length > 0 && <div className="warning-stack m4-side-warnings">{warnings.map((warning) => <div className="warning" key={warning}>{warning}</div>)}</div>}
            <div className="m4-side-findings">
              <span className="m3-section-label">Evidence facts</span>
              {(evidence?.findings || idea.findings).slice(0, 4).map((finding) => <div className="m3-finding" key={finding}>{finding}</div>)}
            </div>
            <div className="m4-modal-actions">
              <Link href={`/ideas/${idea.id}`} className="button">Open idea</Link>
              <button className="button primary" onClick={onCreate} disabled={!idea.can_create || !preview?.available || creating}>
                {creating ? 'Creating…' : 'Create project'}
              </button>
            </div>
            <p className="muted small">Preview, saved project and PNG export use the same renderer. Blocked ideas never substitute a different metric.</p>
          </aside>
        </div>
      </section>
    </div>
  )
}

function M4IdeasPage() {
  const [data, setData] = useState<M4LibraryResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [query, setQuery] = useState('')
  const [debouncedQuery, setDebouncedQuery] = useState('')
  const [series, setSeries] = useState('')
  const [chartType, setChartType] = useState('')
  const [entity, setEntity] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [favoritesOnly, setFavoritesOnly] = useState(false)
  const [customOnly, setCustomOnly] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)
  const [favoriteBusy, setFavoriteBusy] = useState<number | null>(null)
  const [previewIdea, setPreviewIdea] = useState<M4Idea | null>(null)
  const [preview, setPreview] = useState<M4PreviewResponse | null>(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [previewError, setPreviewError] = useState('')
  const [creating, setCreating] = useState(false)

  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedQuery(query), 250)
    return () => window.clearTimeout(timer)
  }, [query])

  const queryKey = useMemo(() => {
    const params = new URLSearchParams()
    if (debouncedQuery.trim()) params.set('q', debouncedQuery.trim())
    if (series) params.set('series', series)
    if (chartType) params.set('chart_type', chartType)
    if (entity) params.set('entity', entity)
    if (statusFilter) params.set('status', statusFilter)
    if (favoritesOnly) params.set('favorite', '1')
    if (customOnly) params.set('custom', '1')
    params.set('limit', '200')
    return params.toString()
  }, [debouncedQuery, series, chartType, entity, statusFilter, favoritesOnly, customOnly])

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError('')
    getJSON<M4LibraryResponse>(`/studio-api/v1/m4/ideas/?${queryKey}`)
      .then((payload) => { if (!cancelled) setData(payload) })
      .catch((exc: Error) => { if (!cancelled) setError(exc.message) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [queryKey, reloadKey])

  const resetFilters = () => {
    setQuery('')
    setDebouncedQuery('')
    setSeries('')
    setChartType('')
    setEntity('')
    setStatusFilter('')
    setFavoritesOnly(false)
    setCustomOnly(false)
  }

  const toggleFavorite = async (idea: M4Idea) => {
    setFavoriteBusy(idea.id)
    setActionError('')
    try {
      const result = await postJSON<{ favorite: boolean }>(`/studio-api/v1/m4/ideas/${idea.id}/favorite/`)
      setData((prev) => prev ? {
        ...prev,
        counts: { ...prev.counts, favorites: Math.max(0, prev.counts.favorites + (result.favorite ? 1 : -1)) },
        results: prev.results.map((item) => item.id === idea.id ? { ...item, favorite: result.favorite } : item),
      } : prev)
      if (favoritesOnly && !result.favorite) setReloadKey((value) => value + 1)
    } catch (exc: any) {
      setActionError(exc.message || 'Could not update the favorite.')
    } finally {
      setFavoriteBusy(null)
    }
  }

  const openPreview = (idea: M4Idea) => {
    setPreviewIdea(idea)
    setPreview(null)
    setPreviewError('')
    if (!idea.can_preview) {
      setPreviewLoading(false)
      return
    }
    setPreviewLoading(true)
    sendJSON<M4PreviewResponse>(`/studio-api/v1/m4/ideas/${idea.id}/preview/`, 'POST', { config: idea.config })
      .then((payload) => setPreview(payload))
      .catch((exc: any) => setPreviewError(exc.message || 'Preview failed.'))
      .finally(() => setPreviewLoading(false))
  }

  const closePreview = () => {
    setPreviewIdea(null)
    setPreview(null)
    setPreviewError('')
    setPreviewLoading(false)
  }

  const createProject = async () => {
    if (!previewIdea) return
    setCreating(true)
    setPreviewError('')
    try {
      const result = await sendJSON<{ project: { id: number } }>(
        `/studio-api/v1/m4/ideas/${previewIdea.id}/create/`,
        'POST',
        { config: preview?.config ?? previewIdea.config },
      )
      closePreview()
      navigate(`/projects/${result.project.id}`)
    } catch (exc: any) {
      setPreviewError(exc.message || 'Could not create the project.')
    } finally {
      setCreating(false)
    }
  }

  if (!data && loading) return <Loading />
  if (!data && error) return <ErrorState message={error} retry={() => setReloadKey((value) => value + 1)} />
  const counts = data?.counts
  const results = data?.results ?? []
  return (
    <>
      <PageHeader
        eyebrow="Ideas Library · M4"
        title="90 ideas. Every one accounted for."
        description="Search the exact Wednesday and Sunday registry, inspect the evidence, change the filters, favorite or duplicate an idea, preview the real graphic and create a snapshot-bound project. Blocked ideas state the missing dataset instead of substituting a metric."
        action={<div className="action-row"><Link href="/video/templates" className="button primary">Video Templates</Link><Link href="/discover" className="button">Discover ideas</Link><Link href="/ideas/archive" className="button">M2.2 archive</Link></div>}
      />
      <div className="m4-count-grid">
        <div className="m4-count"><span>Registered</span><b>{counts?.registered ?? '—'}</b><small>{counts ? `${counts.canonical} canonical · ${counts.custom} custom` : 'M4 registry'}</small></div>
        <div className="m4-count ok"><span>Available</span><b>{counts?.available ?? '—'}</b><small>Calculation + render</small></div>
        <div className="m4-count partial"><span>Partial data</span><b>{counts?.partial ?? '—'}</b><small>Labelled coverage</small></div>
        <div className="m4-count blocked"><span>Blocked</span><b>{counts?.blocked ?? '—'}</b><small>{counts ? `${counts.missing_source ?? 0} source · ${counts.missing_ingestion ?? 0} ingestion` : 'Honest blockers'}</small></div>
        <div className="m4-count"><span>Implementation gaps</span><b>{counts?.implementation_gaps ?? '—'}</b><small>No calculator missing</small></div>
        <div className="m4-count"><span>Favorites</span><b>{counts?.favorites ?? '—'}</b><small>Saved in this workspace</small></div>
      </div>
      <div className="m4-chart-strip" aria-label="Visualization type filters">
        <button className={`m4-chart-chip ${chartType === '' ? 'active' : ''}`} onClick={() => setChartType('')}>All 20 types</button>
        {(data?.chart_types ?? []).map((chart) => (
          <button
            key={chart.key}
            className={`m4-chart-chip ${chartType === chart.key ? 'active' : ''}`}
            onClick={() => setChartType(chartType === chart.key ? '' : chart.key)}
            title={chart.description}
          >{chart.name}</button>
        ))}
      </div>
      <div className="m4-toolbar">
        <label className="m4-search-field">
          <span>Search</span>
          <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Title, metric, chart or required data…" />
        </label>
        <label className="m4-filter-field"><span>Series</span>
          <select value={series} onChange={(event) => setSeries(event.target.value)}>
            <option value="">All series</option>
            <option value="wednesday">Wednesday · Stat Drop</option>
            <option value="sunday">Sunday · Matchup Watch</option>
          </select>
        </label>
        <label className="m4-filter-field"><span>Entity</span>
          <select value={entity} onChange={(event) => setEntity(event.target.value)}>
            <option value="">All entities</option>
            <option value="team">Team</option>
            <option value="player">Player</option>
            <option value="league">League</option>
          </select>
        </label>
        <label className="m4-filter-field"><span>Status</span>
          <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
            <option value="">All statuses</option>
            <option value="available">Available</option>
            <option value="partial">Partial data</option>
            <option value="blocked">Blocked (all)</option>
            <option value="missing_source">Missing source field</option>
            <option value="missing_ingestion">Missing ingestion</option>
            <option value="implementation_gap">Implementation gap</option>
          </select>
        </label>
        <label className="m4-check"><input type="checkbox" checked={favoritesOnly} onChange={(event) => setFavoritesOnly(event.target.checked)} /><span>Favorites only</span></label>
        <label className="m4-check"><input type="checkbox" checked={customOnly} onChange={(event) => setCustomOnly(event.target.checked)} /><span>Custom only</span></label>
        <button className="button" onClick={resetFilters}>Reset filters</button>
      </div>
      {actionError && <div className="warning error">{actionError}</div>}
      {error && <div className="warning error">Library refresh failed: {error}</div>}
      <div className="m4-results-head">
        <span>{data ? `${data.count} matching idea${data.count === 1 ? '' : 's'}` : 'Loading registry…'}</span>
        <span>{loading ? 'Updating…' : data?.render_matrix ? 'Latest render matrix attached' : 'Run the M4 render matrix to attach render evidence'}</span>
      </div>
      {results.length === 0 && !loading ? (
        <div className="state-card">
          <strong>No idea matches these filters.</strong>
          <p>The registry is not hidden; clear a filter or search a different metric.</p>
          <button className="button" onClick={resetFilters}>Reset filters</button>
        </div>
      ) : (
        <div className={`m4-idea-grid ${loading ? 'updating' : ''}`}>
          {results.map((idea) => (
            <M4IdeaCard
              idea={idea}
              key={idea.id}
              onPreview={openPreview}
              onFavorite={toggleFavorite}
              favoriteBusy={favoriteBusy === idea.id}
            />
          ))}
        </div>
      )}
      <div className="panel m4-library-note">
        <div className="panel-head"><h2>How the registry stays honest</h2><span>80 available · 2 partial · 8 blocked</span></div>
        <p className="muted">Available ideas calculate from the frozen snapshot and have a supported visualization. Partial ideas disclose the missing or derived field. Blocked ideas separate a missing source field from missing ingestion or cache. The count of absent calculators is reported separately and is zero in this build.</p>
        <p className="muted small">Canonical titles and metric mappings come from <code>data/social-series.html</code>. The runtime registry is committed as <code>studio/content/idea_registry.json</code>. Sunday ideas always resolve a confirmed upcoming fixture from the selected week.</p>
        <div className="m3-action-row"><Link href="/discover" className="text-link">Open the discovery console →</Link><Link href="/ideas/archive" className="text-link">M2.2 archive →</Link></div>
      </div>
      {previewIdea && (
        <M4PreviewModal
          idea={previewIdea}
          preview={preview}
          loading={previewLoading}
          error={previewError}
          creating={creating}
          onCreate={createProject}
          onClose={closePreview}
        />
      )}
    </>
  )
}

function M4HistoryPanel({ history }: { history: M4HistoryRow[] }) {
  const labels: Record<string, string> = {
    view: 'Viewed', preview: 'Previewed', open: 'Opened', favorite: 'Favorited',
    unfavorite: 'Unfavorited', saved_candidate: 'Saved from discovery', dismiss: 'Dismissed',
    create: 'Created a project', export: 'Exported', duplicate: 'Duplicated as custom',
  }
  return (
    <div className="m4-history">
      {history.length === 0 ? <div className="state-card">No activity recorded yet.</div> : history.map((row, index) => (
        <div className="m4-history-row" key={`${row.kind}-${row.created_at}-${index}`}>
          <span className={`m4-history-dot ${row.kind}`} />
          <div><b>{labels[row.kind] || row.kind.replace(/_/g, ' ')}</b><small>{athensDate(row.created_at)}</small></div>
          {Object.keys(row.metadata || {}).length > 0 && <code>{JSON.stringify(row.metadata)}</code>}
        </div>
      ))}
    </div>
  )
}

function M4EvidencePanel({ idea, evidence, history }: { idea: M4Idea; evidence: M3Evidence | null; history: M4HistoryRow[] }) {
  return (
    <div className="m3-evidence m4-evidence">
      {!evidence?.available && (
        <div className="m3-evidence-card m4-blocked-card">
          <h3>Why this idea is blocked</h3>
          <p>{idea.blocked_reason || evidence?.unavailable_message || idea.status_note || 'The required dataset is not available.'}</p>
          <div className="m4-required-list">{idea.required_data.map((item) => <span key={item}>{item}</span>)}</div>
          <p className="muted small">The renderer is not shown because no honest calculation can be produced from the current snapshot.</p>
        </div>
      )}
      <div className="m3-evidence-card">
        <h3>Source &amp; sample</h3>
        <dl className="detail-list">
          <dt>Dataset</dt><dd>{evidence?.source?.label || 'Catch &amp; Stats'}</dd>
          <dt>Data date</dt><dd>{evidence?.source?.data_date || '—'}</dd>
          <dt>Season</dt><dd>{evidence?.source?.season_label || '—'}</dd>
          <dt>Snapshot</dt><dd>#{evidence?.source?.snapshot_id ?? '—'} (frozen)</dd>
          <dt>Sample</dt><dd>{evidence?.sample_text || idea.sample_text || '—'}</dd>
          <dt>Units</dt><dd>{evidence?.units || idea.units || '—'}</dd>
          <dt>Temporal scope</dt><dd>{idea.temporal_scope}</dd>
        </dl>
      </div>
      <div className="m3-evidence-card">
        <h3>Filters applied</h3>
        <dl className="detail-list">
          {(evidence?.filters?.items ?? []).map((item) => <React.Fragment key={`${item.label}-${item.value}`}><dt>{item.label}</dt><dd>{item.value}</dd></React.Fragment>)}
        </dl>
      </div>
      <div className="m3-evidence-card">
        <h3>Evidence facts</h3>
        <div className="m3-findings m4-findings-list">
          {(evidence?.findings || idea.findings).map((finding) => <div className="m3-finding" key={finding}>{finding}</div>)}
        </div>
      </div>
      <div className="m3-evidence-card">
        <h3>Qualifications</h3>
        <ul className="issue-list">{(evidence?.qualifications ?? []).map((item) => <li key={item}>{item}</li>)}</ul>
      </div>
      {(evidence?.warnings?.length ?? 0) > 0 && (
        <div className="m3-evidence-card">
          <h3>Evidence warnings</h3>
          <div className="warning-stack m3-warning-stack">{(evidence?.warnings ?? []).map((warning) => <div className="warning" key={warning}>{warning}</div>)}</div>
        </div>
      )}
      <div className="m3-evidence-card">
        <h3>Required data</h3>
        <div className="m4-required-list">{(idea.required_data.length ? idea.required_data : evidence?.qualifications ?? []).map((item) => <span key={item}>{item}</span>)}</div>
      </div>
      <div className="m3-evidence-card">
        <h3>History</h3>
        <M4HistoryPanel history={history} />
      </div>
    </div>
  )
}

function openHtmlDocument(html: string) {
  const blob = new Blob([html], { type: 'text/html' })
  const url = URL.createObjectURL(blob)
  window.open(url, '_blank', 'noopener,noreferrer')
  window.setTimeout(() => URL.revokeObjectURL(url), 60000)
}

function M4IdeaDetailPage({ id }: { id: number }) {
  const [state, setState] = useState<ApiState>('loading')
  const [detail, setDetail] = useState<M4DetailResponse | null>(null)
  const [options, setOptions] = useState<M3Options | null>(null)
  const [optionsError, setOptionsError] = useState('')
  const [error, setError] = useState('')
  const [config, setConfig] = useState<Record<string, any>>({})
  const [configReady, setConfigReady] = useState(false)
  const [tab, setTab] = useState<'controls' | 'evidence' | 'history'>('controls')
  const [device, setDevice] = useState<'feed' | 'phone'>('feed')
  const [previewHtml, setPreviewHtml] = useState('')
  const [preview, setPreview] = useState<M4PreviewResponse | null>(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [previewError, setPreviewError] = useState('')
  const [creating, setCreating] = useState(false)
  const [favoriteBusy, setFavoriteBusy] = useState(false)
  const [duplicateOpen, setDuplicateOpen] = useState(false)
  const [duplicateTitle, setDuplicateTitle] = useState('')
  const [duplicating, setDuplicating] = useState(false)
  const [message, setMessage] = useState('')
  const [actionError, setActionError] = useState('')
  const [reloadKey, setReloadKey] = useState(0)
  const previewSeq = useRef(0)

  useEffect(() => {
    let cancelled = false
    setState('loading')
    setError('')
    setOptionsError('')
    setConfigReady(false)
    Promise.allSettled([
      getJSON<M4DetailResponse>(`/studio-api/v1/m4/ideas/${id}/`),
      getJSON<M3Options>('/studio-api/v1/m3/options/'),
    ]).then(([detailResult, optionsResult]) => {
      if (cancelled) return
      if (detailResult.status === 'rejected') {
        setError(detailResult.reason?.message || 'Could not load the idea.')
        setState('error')
        return
      }
      setDetail(detailResult.value)
      setConfig(detailResult.value.config)
      setConfigReady(true)
      if (optionsResult.status === 'fulfilled') setOptions(optionsResult.value)
      else setOptionsError(optionsResult.reason?.message || 'Control options are unavailable.')
      setState('ready')
    })
    return () => { cancelled = true }
  }, [id, reloadKey])

  useEffect(() => {
    if (!detail || !detail.can_preview || !configReady) return
    let cancelled = false
    const timer = window.setTimeout(() => {
      const seq = ++previewSeq.current
      setPreviewLoading(true)
      setPreviewError('')
      sendJSON<M4PreviewResponse>(`/studio-api/v1/m4/ideas/${id}/preview/`, 'POST', { config })
        .then((payload) => {
          if (cancelled || seq !== previewSeq.current) return
          setPreview(payload)
          setPreviewHtml(payload.html)
        })
        .catch((exc: any) => {
          if (!cancelled && seq === previewSeq.current) setPreviewError(exc.message || 'Preview failed.')
        })
        .finally(() => {
          if (!cancelled && seq === previewSeq.current) setPreviewLoading(false)
        })
    }, 300)
    return () => { cancelled = true; window.clearTimeout(timer) }
  }, [id, config, configReady, detail?.can_preview, reloadKey])

  const toggleFavorite = async () => {
    if (!detail) return
    setFavoriteBusy(true)
    setActionError('')
    try {
      const result = await postJSON<{ favorite: boolean }>(`/studio-api/v1/m4/ideas/${id}/favorite/`)
      setDetail({ ...detail, favorite: result.favorite, idea: { ...detail.idea, favorite: result.favorite } })
    } catch (exc: any) {
      setActionError(exc.message || 'Could not update the favorite.')
    } finally {
      setFavoriteBusy(false)
    }
  }

  const createProject = async () => {
    setCreating(true)
    setActionError('')
    try {
      const result = await sendJSON<{ project: { id: number } }>(`/studio-api/v1/m4/ideas/${id}/create/`, 'POST', { config })
      navigate(`/projects/${result.project.id}`)
    } catch (exc: any) {
      setActionError(exc.message || 'Could not create the project.')
    } finally {
      setCreating(false)
    }
  }

  const createCarousel = async () => {
    setCreating(true)
    setActionError('')
    try {
      const payload: Record<string, any> = { series: detail?.idea.series || 'wednesday', idea_id: id, config }
      if (detail?.idea.series === 'sunday' && config.game_id) payload.game_ids = [config.game_id]
      const result = await sendJSON<{ editor_url: string }>('/studio-api/v1/m5/carousels/', 'POST', payload)
      navigate(result.editor_url)
    } catch (exc: any) {
      setActionError(exc.message || 'Could not create the carousel.')
    } finally {
      setCreating(false)
    }
  }

  const startDuplicate = () => {
    if (!detail) return
    setDuplicateTitle(`${detail.idea.title} (custom)`)
    setDuplicateOpen(true)
    setMessage('')
    setActionError('')
  }

  const duplicate = async () => {
    setDuplicating(true)
    setActionError('')
    try {
      const result = await sendJSON<{ idea: { id: number } }>(`/studio-api/v1/m4/ideas/${id}/duplicate/`, 'POST', { title: duplicateTitle.trim() })
      navigate(`/ideas/${result.idea.id}`)
    } catch (exc: any) {
      setActionError(exc.message || 'Could not duplicate the idea.')
    } finally {
      setDuplicating(false)
    }
  }

  if (state === 'loading') return <Loading />
  if (state === 'error' || !detail) return <ErrorState message={error} retry={() => setReloadKey((value) => value + 1)} />
  const idea = detail.idea
  const evidence = preview?.evidence ?? detail.evidence
  const canPreview = detail.can_preview
  const canCreate = detail.can_create
  const template: M3Template = {
    key: `idea:${idea.id}`,
    name: idea.title,
    series: idea.series,
    issue: `IDEA ${idea.id}`,
    kicker: idea.metric,
    description: idea.subtitle || idea.metric,
    controls: idea.filters,
  }
  return (
    <>
      <div className="m4-detail-head">
        <div className="m4-detail-title-block">
          <Link href="/ideas" className="text-link m3-back">← Ideas Library</Link>
          <div className="m4-detail-kicker">
            <span className="m4-idea-number">{String(idea.id).padStart(2, '0')}</span>
            <SeriesBadge series={idea.series} />
            <M4StatusPill status={idea.status} label={idea.status_label} />
            {idea.is_custom && <span className="m4-custom">Custom idea{idea.base_id ? ` · base ${idea.base_id}` : ''}</span>}
            {detail.favorite && <span className="m4-fav-mark">★ Favorite</span>}
          </div>
          <h1>{idea.title}</h1>
          <p>{idea.metric}</p>
        </div>
        <div className="m4-detail-actions">
          <button className={`m4-star button ${detail.favorite ? 'active' : ''}`} onClick={toggleFavorite} disabled={favoriteBusy}>{favoriteBusy ? 'Updating…' : detail.favorite ? '★ Favorited' : '☆ Favorite'}</button>
          <Link href={`/video/templates?idea=${idea.id}`} className="button" data-testid="idea-video-templates-link">Video templates</Link>
          <button className="button" onClick={startDuplicate}>Duplicate as custom</button>
          <button className="button" onClick={createCarousel} disabled={!canCreate || creating}>{creating ? 'Creating…' : 'Build carousel'}</button>
          <button className="button primary" onClick={createProject} disabled={!canCreate || creating}>{creating ? 'Creating…' : 'Create project'}</button>
        </div>
      </div>
      {message && <div className="warning m3-success">{message}</div>}
      {actionError && <div className="warning error">{actionError}</div>}
      {duplicateOpen && (
        <div className="panel m4-duplicate-panel">
          <div className="panel-head"><h2>Duplicate as a custom idea</h2><span>Inherits the base calculation</span></div>
          <p className="muted">The custom idea keeps the canonical calculation, chart and data status, but gets its own title and workspace history. It does not invent a new metric.</p>
          <label className="m3-field"><span>Custom title</span><input value={duplicateTitle} maxLength={240} onChange={(event) => setDuplicateTitle(event.target.value)} /></label>
          <div className="m3-action-row"><button className="button primary" onClick={duplicate} disabled={duplicating || !duplicateTitle.trim()}>{duplicating ? 'Duplicating…' : 'Create custom idea'}</button><button className="button" onClick={() => setDuplicateOpen(false)}>Cancel</button></div>
        </div>
      )}
      <div className="m4-detail-status">
        <span>{idea.chart_name}</span>
        <span>{idea.entity_type}</span>
        <span>{idea.sample_text || evidence.sample_text || 'Sample not stated'}</span>
        <span>{idea.temporal_scope}</span>
        <span>Distinctiveness {idea.distinctiveness}</span>
        <span>Reliability {idea.reliability}</span>
        <span>Visual clarity {idea.visual_clarity}</span>
      </div>
      <div className="m4-detail-grid">
        <section className="m4-detail-panel">
          <div className="m3-tabs">
            {(['controls', 'evidence', 'history'] as const).map((item) => (
              <button key={item} className={tab === item ? 'active' : ''} onClick={() => setTab(item)}>
                {item === 'controls' ? 'Controls' : item === 'evidence' ? 'Evidence' : 'History'}
              </button>
            ))}
          </div>
          {tab === 'controls' && (
            options ? (
              <ControlPanel template={template} config={config} options={options} onChange={setConfig} />
            ) : (
              <div className="state-card">{optionsError || 'Control options are unavailable.'}</div>
            )
          )}
          {tab === 'evidence' && <M4EvidencePanel idea={idea} evidence={evidence} history={detail.history} />}
          {tab === 'history' && <M4HistoryPanel history={detail.history} />}
        </section>
        <section className="m4-detail-preview">
          <div className="m4-preview-head">
            <div><span className="eyebrow">Live evidence preview</span><h2>{canPreview ? 'Rendered from the frozen snapshot' : 'Blocked by missing data'}</h2></div>
            <div className="m3-device-toggle">
              <button className={device === 'feed' ? 'active' : ''} onClick={() => setDevice('feed')}>Feed 1080</button>
              <button className={device === 'phone' ? 'active' : ''} onClick={() => setDevice('phone')}>Phone 390</button>
            </div>
          </div>
          {previewLoading && <div className="m4-inline-state">Updating preview from the current controls…</div>}
          {previewError && <div className="warning error">Preview: {previewError}</div>}
          {canPreview ? (
            previewHtml ? <PreviewFrame html={previewHtml} device={device} /> : <div className="state-card">Preparing the first render…</div>
          ) : (
            <div className="m4-blocked-panel">
              <span className="eyebrow">No calculation performed</span>
              <h3>This idea cannot be rendered honestly yet.</h3>
              <p>{idea.blocked_reason || idea.status_note || evidence.unavailable_message || 'The required dataset is missing.'}</p>
              <div className="m4-required-list">{idea.required_data.map((item) => <span key={item}>{item}</span>)}</div>
            </div>
          )}
          <div className="m4-preview-foot">
            <div className="m3-preview-notes">
              <span>Source {evidence.source?.data_date || '—'}</span>
              <span>{evidence.sample_text || '—'}</span>
            </div>
            <div className="m3-action-row">
              <button className="button" onClick={() => openHtmlDocument(previewHtml)} disabled={!previewHtml}>Open full size</button>
              {canCreate && <button className="button primary" onClick={createProject} disabled={creating}>{creating ? 'Creating…' : 'Create project'}</button>}
            </div>
          </div>
          {idea.status === 'partial' && <div className="warning m4-partial-note">{idea.status_note || 'Partial data coverage; see evidence warnings.'}</div>}
          {idea.status_note && idea.status !== 'partial' && <div className="m4-status-note">{idea.status_note}</div>}
        </section>
      </div>
    </>
  )
}

const M4_SCORE_LABELS = [
  ['distinctiveness', 'Distinctiveness'],
  ['reliability', 'Reliability'],
  ['novelty', 'Novelty'],
  ['timeliness', 'Timeliness'],
  ['visual_clarity', 'Visual clarity'],
] as const

function M4DiscoverPage() {
  const [data, setData] = useState<M4DiscoveryResponse | null>(null)
  const [state, setState] = useState<ApiState>('loading')
  const [error, setError] = useState('')
  const [series, setSeries] = useState('')
  const [includeSaved, setIncludeSaved] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)
  const [busy, setBusy] = useState('')
  const [message, setMessage] = useState('')
  const [actionError, setActionError] = useState('')

  useEffect(() => {
    let cancelled = false
    setState('loading')
    setError('')
    const params = new URLSearchParams({ limit: '20' })
    if (series) params.set('series', series)
    if (includeSaved) params.set('include_saved', '1')
    getJSON<M4DiscoveryResponse>(`/studio-api/v1/m4/discovery/?${params.toString()}`)
      .then((payload) => { if (!cancelled) { setData(payload); setState('ready') } })
      .catch((exc: Error) => { if (!cancelled) { setError(exc.message); setState('error') } })
    return () => { cancelled = true }
  }, [series, includeSaved, reloadKey])

  const act = async (candidate: M4DiscoveryCandidate, kind: 'save' | 'dismiss') => {
    setBusy(`${kind}-${candidate.id}`)
    setMessage('')
    setActionError('')
    try {
      await postJSON(`/studio-api/v1/m4/discovery/${candidate.id}/${kind}/`)
      setMessage(kind === 'save' ? `Saved idea ${candidate.id}. It stays in your favorites and is suppressed from discovery until you include saved ideas.` : `Dismissed idea ${candidate.id}. It is suppressed from discovery for 14 days.`)
      setReloadKey((value) => value + 1)
    } catch (exc: any) {
      setActionError(exc.message || `Could not ${kind} the candidate.`)
    } finally {
      setBusy('')
    }
  }

  if (state === 'loading' && !data) return <Loading />
  if (state === 'error' && !data) return <ErrorState message={error} retry={() => setReloadKey((value) => value + 1)} />
  const weights = data?.weights ?? { distinctiveness: 0.3, reliability: 0.2, novelty: 0.2, timeliness: 0.15, visual_clarity: 0.15 }
  return (
    <>
      <PageHeader
        eyebrow="Discover Insights · M4"
        title="Evidence first. Then the idea."
        description="Ranked from the real 90-idea evidence pool. Distinctiveness and reliability outrank novelty by design; repeat dismissals and recently created projects are suppressed. Every candidate opens its real calculation, sample and preview."
        action={<Link href="/ideas" className="button">Open Ideas Library</Link>}
      />
      <div className="m4-weight-panel">
        <div>
          <span className="eyebrow">Score weights</span>
          <div className="m4-weight-chips">
            {M4_SCORE_LABELS.map(([key, label]) => <span key={key}><b>{Math.round((weights[key] ?? 0) * 100)}%</b>{label}</span>)}
          </div>
        </div>
        <div className="m4-discovery-filters">
          <label className="m4-filter-field"><span>Series</span>
            <select value={series} onChange={(event) => setSeries(event.target.value)}>
              <option value="">Both series</option>
              <option value="wednesday">Wednesday · Stat Drop</option>
              <option value="sunday">Sunday · Matchup Watch</option>
            </select>
          </label>
          <label className="m4-check"><input type="checkbox" checked={includeSaved} onChange={(event) => setIncludeSaved(event.target.checked)} /><span>Include saved</span></label>
          <button className="button" onClick={() => setReloadKey((value) => value + 1)}>Refresh ranking</button>
        </div>
      </div>
      <div className="m4-discovery-counts">
        <Card label="Ranked candidates" value={data?.counts.ranked ?? '—'} detail={`${data?.counts.active ?? '—'} active ideas in the pool`} />
        <Card label="Returned now" value={data?.counts.returned ?? '—'} detail="Diversity-limited to the best evidence" />
        <Card label="Suppressed" value={data?.counts.suppressed ?? '—'} detail="Recent dismissals, creations or saved items" />
        <Card label="Registry" value={data?.counts.registered ?? '—'} detail="Canonical + custom ideas" />
      </div>
      {message && <div className="warning m3-success">{message}</div>}
      {actionError && <div className="warning error">{actionError}</div>}
      {error && <div className="warning error">Discovery refresh failed: {error}</div>}
      {state === 'ready' && (data?.candidates.length ?? 0) === 0 ? (
        <div className="state-card">
          <strong>No unsuppressed candidates in this series.</strong>
          <p>Dismissed ideas return after 14 days; created projects after 7 days. Include saved ideas or switch series.</p>
        </div>
      ) : (
        <div className="m4-discovery-list">
          {(data?.candidates ?? []).map((candidate, index) => (
            <article className={`m4-candidate ${candidate.series}`} key={candidate.id}>
              <div className="m4-candidate-rank">
                <span>{String(index + 1).padStart(2, '0')}</span>
                <b>{candidate.total.toFixed(1)}</b>
                <small>weighted score</small>
              </div>
              <div className="m4-candidate-body">
                <div className="m4-candidate-top">
                  <div className="m4-candidate-kicker">
                    <span className="m4-idea-number">{String(candidate.id).padStart(2, '0')}</span>
                    <span className={`m4-series ${candidate.series}`}>{candidate.series === 'wednesday' ? 'Wed · Stat Drop' : 'Sun · Matchup'}</span>
                    <span className="m4-chip">{candidate.chart_name}</span>
                    <M4StatusPill status={candidate.status} />
                  </div>
                  <Link href={`/ideas/${candidate.id}`} className="button">Open idea</Link>
                </div>
                <Link href={`/ideas/${candidate.id}`} className="m4-candidate-title"><h2>{candidate.title}</h2></Link>
                <p className="m4-candidate-headline">{candidate.headline || candidate.subtitle || candidate.metric}</p>
                <p className="m4-candidate-summary">{candidate.summary}</p>
                <div className="m4-candidate-findings">
                  {candidate.findings.slice(0, 3).map((finding) => <span key={finding}>{finding}</span>)}
                </div>
                <div className="m4-score-grid">
                  {M4_SCORE_LABELS.map(([key, label]) => (
                    <div className="m4-score-row" key={key}>
                      <div className="m4-score-label"><span>{label}</span><em>{Math.round((weights[key] ?? 0) * 100)}% weight</em></div>
                      <div className="m4-score-bar"><i style={{ width: `${Math.max(0, Math.min(100, candidate.scores[key] ?? 0))}%` }} /></div>
                      <b>{candidate.scores[key] ?? 0}</b>
                    </div>
                  ))}
                </div>
                <details className="m4-explain">
                  <summary>Why this candidate ranks here</summary>
                  <ul>
                    {M4_SCORE_LABELS.map(([key, label]) => <li key={key}><b>{label}:</b> {candidate.explanations[key]}</li>)}
                  </ul>
                </details>
                <div className="m4-candidate-meta">
                  <span>{candidate.sample_text || 'Sample not stated'}</span>
                  <span>{candidate.units || candidate.metric}</span>
                  {candidate.selected_fixture && <span>{candidate.selected_fixture.home_short} vs {candidate.selected_fixture.away_short} · {candidate.selected_fixture.date}</span>}
                </div>
                <div className="m4-candidate-actions">
                  <button className="button" onClick={() => act(candidate, 'save')} disabled={!!busy || candidate.saved}>{candidate.saved ? 'Saved ★' : busy === `save-${candidate.id}` ? 'Saving…' : 'Save candidate'}</button>
                  <button className="button" onClick={() => act(candidate, 'dismiss')} disabled={!!busy}>{busy === `dismiss-${candidate.id}` ? 'Dismissing…' : 'Dismiss'}</button>
                  <Link href={`/ideas/${candidate.id}`} className="button">Read the evidence</Link>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
      {(data?.suppressed.length ?? 0) > 0 && (
        <details className="panel m4-suppressed">
          <summary>{data?.suppressed.length} suppressed candidate{data?.suppressed.length === 1 ? '' : 's'} — repeat suppression</summary>
          <div className="m4-suppressed-list">
            {(data?.suppressed ?? []).map((candidate) => (
              <div className="m4-suppressed-row" key={candidate.id}>
                <span>{String(candidate.id).padStart(2, '0')}</span>
                <b>{candidate.title}</b>
                <small>{candidate.suppressed === 'saved' ? 'Saved or favorited; use Include saved to show it.' : candidate.summary}</small>
                <Link href={`/ideas/${candidate.id}`} className="text-link">Open →</Link>
              </div>
            ))}
          </div>
        </details>
      )}
      <div className="panel m4-discovery-note">
        <div className="panel-head"><h2>How repeat suppression works</h2><span>14-day dismissals · 7-day creations</span></div>
        <p className="muted">A dismissal suppresses the idea for 14 days. A created project suppresses it for 7 days. Previews and views lower novelty for three days rather than hiding the idea. Saved candidates are excluded unless you explicitly include saved ideas. The ranking never invents a candidate: only ideas with a real calculation enter the pool.</p>
      </div>
    </>
  )
}

function EmptyPage({ eyebrow, title, description, next }: { eyebrow: string; title: string; description: string; next: string }) {
  return (
    <>
      <PageHeader eyebrow={eyebrow} title={title} description={description} />
      <div className="state-card"><strong>Not available in M1/M2.</strong><p>{next}</p><p className="muted small">No placeholder data or fake interactions are shown.</p></div>
    </>
  )
}

function SettingsPage() {
  const [state, setState] = useState<ApiState>('loading')
  const [data, setData] = useState<AppSettings | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    getJSON<AppSettings>('/studio-api/v1/settings/')
      .then((payload) => { setData(payload); setState('ready') })
      .catch((exc: Error) => { setError(exc.message); setState('error') })
  }, [])
  if (state === 'loading') return <Loading />
  if (state === 'error' || !data) return <ErrorState message={error} />
  return (
    <>
      <PageHeader eyebrow="Settings" title="Local by default." description="No external publishing, no credentials in responses, no mandatory paid service." />
      <div className="split-grid">
        <section className="panel">
          <div className="panel-head"><h2>Runtime</h2><span>Read-only</span></div>
          <dl className="detail-list">
            <dt>Season</dt><dd>{data.season?.title || '—'}</dd>
            <dt>Timezone</dt><dd>{data.timezone}</dd>
            <dt>API base</dt><dd className="mono">{data.api_base}</dd>
            <dt>Data root</dt><dd className="mono">{data.paths.data_root}</dd>
            <dt>Assets root</dt><dd className="mono">{data.paths.assets_root}</dd>
          </dl>
        </section>
        <section className="panel">
          <div className="panel-head"><h2>Feature gates</h2><span>Honest state</span></div>
          <dl className="detail-list">
            {Object.entries(data.features).map(([key, value]) => <React.Fragment key={key}><dt>{key}</dt><dd>{String(value)}</dd></React.Fragment>)}
          </dl>
          <p className="muted small">Legacy publishing remains under <code>/legacy/</code>. It is not connected to the new Studio workflow.</p>
        </section>
      </div>
    </>
  )
}

function App() {
  const [path, setPath] = useState(window.location.pathname.replace(/\/+$/, '') || '/')
  useEffect(() => {
    const onPop = () => setPath(window.location.pathname.replace(/\/+$/, '') || '/')
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [])
  const page = useMemo(() => {
    const projectMatch = path.match(/^\/projects\/(\d+)$/)
    if (projectMatch) return <M5ProjectEditorPage id={Number(projectMatch[1])} key={projectMatch[1]} />
    const videoMatch = path.match(/^\/video\/(\d+)$/)
    if (videoMatch) return <M9VideoEditorPage id={Number(videoMatch[1])} key={videoMatch[1]} />
    const ideaMatch = path.match(/^\/ideas\/(\d+)$/)
    if (ideaMatch) return <M4IdeaDetailPage id={Number(ideaMatch[1])} key={ideaMatch[1]} />
    switch (path) {
      case '/': return <M5DashboardPage />
      case '/video': return <M9VideoDashboardPage />
      case '/video/templates': return <M9VideoTemplatesPage key={typeof window !== 'undefined' ? window.location.search : ''} />
      case '/video/audio': return <M9AudioLibraryPage />
      case '/create': return <CreatePage />
      case '/data': return <DataManagerPage />
      case '/asset-library': return <AssetLibraryPage />
      case '/ideas': return <M4IdeasPage />
      case '/ideas/archive': return <ArchivePage />
      case '/matchups': return <M5MatchupCenterPage />
      case '/generate/wednesday': return <M7WednesdayPage />
      case '/generate/sunday': return <M7SundayPage />
      case '/packages': return <M98PackagesPage />
      case '/projects': return <M6ProjectsPage />
      case '/exports': return <ExportsPage />
      case '/settings': return <SettingsPage />
      case '/discover': return <M4DiscoverPage />
      case '/calendar': return <M6CalendarPage />
      default: return <EmptyPage eyebrow="Studio" title="Route not found." description={path} next="Use the navigation to return to the Dashboard." />
    }
  }, [path])
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Link href="/" className="brand">
          <img src="/static/studio/branding/logo.png" alt="Catch & Stats" />
          <span>CATCH<b>&amp;</b>STATS<em>STUDIO</em></span>
        </Link>
        <nav>
          {NAV.map(([href, label]) => <Link key={href} href={href} className={path === href ? 'active' : ''}>{label}</Link>)}
        </nav>
        <div className="sidebar-foot">
          <span>LOCAL · READ-ONLY API</span>
          <Link href="/legacy/">Legacy Studio →</Link>
        </div>
      </aside>
      <main className="main">{page}</main>
    </div>
  )
}

createRoot(document.getElementById('root')!).render(<React.StrictMode><App /></React.StrictMode>)
