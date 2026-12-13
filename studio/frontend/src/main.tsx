import React, { useEffect, useMemo, useState } from 'react'
import { createRoot } from 'react-dom/client'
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

const NAV = [
  ['/', 'Dashboard'],
  ['/discover', 'Discover Insights'],
  ['/ideas', 'Ideas Library'],
  ['/matchups', 'Matchup Center'],
  ['/projects', 'My Projects'],
  ['/calendar', 'Content Calendar'],
  ['/asset-library', 'Asset Library'],
  ['/exports', 'Export History'],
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
        action={<Link href="/data" className="button primary">Data Manager</Link>}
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
          <div className="panel-head"><h2>M2 visual prototypes</h2><span>{data.prototypes.length} real-data exports</span></div>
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
          <Link href="/ideas" className="text-link">Inspect the six M2 workflows →</Link>
        </section>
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
      <PageHeader eyebrow="Data Manager" title="Every number has a source." description="Read-only Catch & Stats synchronization, snapshot status and the checks that protect the editorial output." action={<button className="button primary" disabled={syncing} onClick={sync}>{syncing ? 'Synchronizing…' : 'Sync data'}</button>} />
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

function IdeasPage() {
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
      <PageHeader eyebrow="Ideas Library · M2 vertical slice" title="Six real-data workflows before ninety templates." description="The approved M2 gate covers these six visual directions. The full 90-idea registry starts after explicit visual approval." />
      <div className="prototype-grid large">
        {prototypes.map((prototype) => (
          <a className="prototype" href={prototype.url} target="_blank" rel="noreferrer" key={prototype.slug}>
            <img src={prototype.url} alt={prototype.name} />
            <span>{prototype.series} · {prototype.name}</span>
          </a>
        ))}
      </div>
      <div className="panel">
        <div className="panel-head"><h2>Not built yet — deliberately</h2><span>M3+</span></div>
        <p className="muted">The 90-idea registry, automatic discovery, full editor, carousel builder and caption engine are not being faked here. They begin only after the M2 visual approval gate.</p>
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
        <div className="panel-head"><h2>M2 Sunday prototypes</h2><span>Dynamic selection</span></div>
        <p className="muted">The six M2 exports select three distinct fixtures dynamically through the ranking function. The full Matchup Center analysis tabs start in M4.</p>
        <Link href="/ideas" className="text-link">Open the six prototypes →</Link>
      </div>
    </>
  )
}

function ExportsPage() {
  const [state, setState] = useState<ApiState>('loading')
  const [prototypes, setPrototypes] = useState<Prototype[]>([])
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
      <PageHeader eyebrow="Export History" title="Every export is inspectable." description="M2 PNGs are listed from the validated prototype directory. No export is marked complete unless its dimensions and file integrity pass." />
      <div className="panel">
        <div className="panel-head"><h2>Prototype exports</h2><span>{prototypes.length} files</span></div>
        {prototypes.length === 0 ? <div className="state-card">No exports yet.</div> : <div className="export-list">{prototypes.map((prototype) => (
          <div className="export-row" key={prototype.slug}>
            <div><strong>{prototype.name}</strong><span>{prototype.series} · {bytes(prototype.bytes)}</span></div>
            <a className="button" href={prototype.url} target="_blank" rel="noreferrer">Open PNG</a>
          </div>
        ))}</div>}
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
    switch (path) {
      case '/': return <DashboardPage />
      case '/data': return <DataManagerPage />
      case '/asset-library': return <AssetLibraryPage />
      case '/ideas': return <IdeasPage />
      case '/matchups': return <MatchupsPage />
      case '/exports': return <ExportsPage />
      case '/settings': return <SettingsPage />
      case '/discover': return <EmptyPage eyebrow="Discover Insights" title="The discovery engine is the next milestone." description="M3 connects verified statistical findings to the 90-idea registry." next="M3 begins only after the M2 visual approval gate." />
      case '/projects': return <EmptyPage eyebrow="My Projects" title="Projects begin after the visual gate." description="The M3/M4 editor will save snapshot-bound projects, slides, captions and revisions." next="No project records or fake drafts exist yet." />
      case '/calendar': return <EmptyPage eyebrow="Content Calendar" title="Wednesday and Sunday slots come next." description="The calendar will respect Europe/Athens dates and the two editorial series." next="Scheduled content is not simulated in M1/M2." />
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
