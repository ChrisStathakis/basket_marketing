import React, { useCallback, useEffect, useState } from 'react'

/* M9.9 Render Queue & Export Center UI (local only):
   persistent queue status, worker status, profiles, live progress/ETA,
   cancellation, retry, preview, MP4 downloads and ZIP export bundles. */

type Json = Record<string, any>
const API = '/studio-api/v1/m9/export-center'
const ACTIVE_STATUSES = ['queued', 'preparing', 'rendering', 'encoding', 'validating']
const STATUS_ORDER = ['queued', 'preparing', 'rendering', 'encoding', 'validating', 'completed', 'failed', 'cancelled']

function getCookie(name: string): string {
  const value = document.cookie.split('; ').find((row) => row.startsWith(name + '='))
  return value ? decodeURIComponent(value.split('=').slice(1).join('=')) : ''
}
async function getJSON<T = any>(path: string): Promise<T> {
  const res = await fetch(path, { credentials: 'same-origin', cache: 'no-store' })
  const text = await res.text()
  let data: any = null
  try { data = text ? JSON.parse(text) : null } catch { data = { error: text.slice(0, 300) } }
  if (!res.ok) throw new Error(data?.error || `HTTP ${res.status}`)
  return data as T
}
async function postRaw(path: string, body: Json = {}): Promise<{ ok: boolean; status: number; data: any }> {
  const res = await fetch(path, {
    method: 'POST', credentials: 'same-origin',
    headers: { 'X-CSRFToken': getCookie('csrftoken'), 'Content-Type': 'application/json' },
    body: JSON.stringify(body || {}),
  })
  const text = await res.text()
  let data: any = null
  try { data = text ? JSON.parse(text) : null } catch { data = { error: text.slice(0, 300) } }
  return { ok: res.ok, status: res.status, data }
}
function when(value: string | null | undefined): string {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return value
  return d.toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit' })
}
function fmtEta(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined) return ''
  const total = Math.max(0, Math.round(Number(seconds) || 0))
  const m = Math.floor(total / 60)
  const s = total % 60
  return `${m}:${String(s).padStart(2, '0')}`
}
function fmtBytes(bytes: number | null | undefined): string {
  const b = Number(bytes || 0)
  if (!b) return '—'
  if (b >= 1048576) return `${(b / 1048576).toFixed(2)} MiB`
  if (b >= 1024) return `${(b / 1024).toFixed(1)} KiB`
  return `${b} B`
}
function isActive(status: string | null | undefined): boolean {
  return Boolean(status && ACTIVE_STATUSES.includes(status))
}
function statusClass(status: string): string {
  if (status === 'completed') return 'ok'
  if (status === 'failed') return 'bad'
  if (status === 'cancelled') return 'muted'
  return 'warn'
}

export function M99ExportCenter() {
  const [data, setData] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [profileFilter, setProfileFilter] = useState('')

  const load = useCallback(async (silent = false) => {
    try {
      const params = new URLSearchParams()
      if (statusFilter) params.set('status', statusFilter)
      if (profileFilter) params.set('profile', profileFilter)
      const payload = await getJSON<any>(`${API}/?${params.toString()}`)
      setData(payload)
      setError('')
    } catch (exc: any) {
      if (!silent) setError(String(exc?.message || exc))
    } finally {
      setLoading(false)
    }
  }, [statusFilter, profileFilter])

  useEffect(() => {
    void load(false)
    const timer = window.setInterval(() => { void load(true) }, 650)
    return () => window.clearInterval(timer)
  }, [load])

  const act = async (key: string, path: string, okMessage: string) => {
    setBusy(key); setError(''); setNotice('')
    try {
      const res = await postRaw(path, {})
      if (!res.ok || !res.data?.ok) throw new Error(res.data?.error || `HTTP ${res.status}`)
      setNotice(res.data.message || okMessage)
      await load(false)
    } catch (exc: any) {
      setError(String(exc?.message || exc))
    } finally { setBusy('') }
  }

  if (loading && !data) return <div className="panel m99-export-center" id="render-queue" data-testid="m9-export-center"><div className="muted small">Loading render queue &amp; Export Center…</div></div>
  const worker = data?.worker || {}
  const counts = data?.counts || {}
  const renders: any[] = data?.renders || []
  const profiles: any[] = data?.profiles || []
  const active = Number(counts.active || 0)

  return (
    <section className="panel m99-export-center" id="render-queue" data-testid="m9-export-center">
      <div className="m99-head">
        <div>
          <div className="eyebrow">M9.9 · Persistent local render queue</div>
          <h2>Render Queue &amp; Export Center</h2>
          <p className="muted small">
            One local worker (default concurrency 1) started through Studio processes queued renders in priority/FIFO order:
            queued → preparing → rendering → encoding → validating → completed / failed / cancelled. Real progress, frames/s and ETA appear after enough frames.
            Outputs go to fresh timestamped folders and never overwrite completed exports. Local only — nothing is published or uploaded.
          </p>
        </div>
        <div className="m99-worker-box">
          <span className={`m99-status-badge ${worker.running ? 'ok' : 'warn'}`} data-testid="m9-worker-status" data-running={worker.running ? 'true' : 'false'}>
            Worker: {worker.running ? 'running' : (worker.thread_alive ? 'starting / standby' : 'idle')}
          </span>
          <span className="muted small">concurrency {worker.concurrency ?? 1} · pid {worker.pid ?? '—'} · heartbeat {worker.heartbeat_at ? when(worker.heartbeat_at) : '—'}</span>
          {worker.worker_id && <code className="m99-worker-id">{worker.worker_id}</code>}
          <div className="m99-row-actions">
            <button type="button" className="button small" onClick={() => void load(false)} data-testid="m9-export-refresh">Refresh</button>
            {!worker.running && <button type="button" className="button small primary" disabled={busy === 'start'} onClick={() => void act('start', `${API}/worker/start/`, 'Local render worker started.')} data-testid="m9-start-worker">{busy === 'start' ? 'Starting…' : 'Start worker'}</button>}
          </div>
        </div>
      </div>

      {error && <div className="warning error" data-testid="m9-export-error">{error}</div>}
      {notice && <div className="warning m3-success" data-testid="m9-export-notice">{notice}</div>}

      <div className="m99-counts" data-testid="m9-queue-counts">
        <div className="m99-count active"><span>Active</span><b>{active}</b></div>
        {STATUS_ORDER.map((key) => (
          <div className={`m99-count ${key}`} key={key} data-testid={`m9-count-${key}`}><span>{key}</span><b>{Number(counts[key] || 0)}</b></div>
        ))}
      </div>

      <div className="m99-profiles" data-testid="m9-export-profiles">
        <b>Output profiles</b>
        <div className="m99-profile-chips">
          {profiles.map((p: any) => (
            <span className={`m99-profile-chip ${profileFilter === p.key ? 'selected' : ''}`} key={p.key} title={p.description} data-testid={`m9-profile-chip-${p.key}`} onClick={() => setProfileFilter(profileFilter === p.key ? '' : p.key)} role="button" tabIndex={0}>
              <b>{p.width}×{p.height} @ {p.fps}fps</b> · CRF {p.crf} · {p.fit}{p.audio === 'optional_aac_48k_stereo_silent_default' ? ' · silent default / AAC opt-in' : ''}
            </span>
          ))}
        </div>
      </div>

      <div className="m99-filters">
        <label className="m6-plan-field"><span>Status filter</span>
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} data-testid="m9-render-status-filter">
            <option value="">All statuses</option>
            {STATUS_ORDER.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </label>
        <label className="m6-plan-field"><span>Profile filter</span>
          <select value={profileFilter} onChange={(e) => setProfileFilter(e.target.value)} data-testid="m9-render-profile-filter">
            <option value="">All profiles</option>
            {profiles.map((p: any) => <option key={p.key} value={p.key}>{p.label}</option>)}
          </select>
        </label>
        <span className="muted small">{renders.length} render{renders.length === 1 ? '' : 's'} shown · queue depth {counts.queued || 0}</span>
      </div>

      {renders.length === 0 ? (
        <div className="state-card" data-testid="m9-export-empty">
          <strong>No {statusFilter || profileFilter ? 'matching ' : ''}renders in the queue yet.</strong>
          <p>Open any video composition in Video Studio and export an MP4, or generate a M9.8 Reel / All Formats package. Exports appear here with live status, ETA, preview, MP4 &amp; ZIP downloads and retry/cancel controls.</p>
        </div>
      ) : (
        <div className="m99-render-list" data-testid="m9-render-list">
          {renders.map((r: any) => {
            const activeRow = isActive(r.status)
            const completed = r.status === 'completed'
            const failed = r.status === 'failed' || r.status === 'cancelled'
            const pm = r.progress_metrics || {}
            const pct = completed ? 100 : Math.max(0, Math.min(99, Number(r.progress || 0)))
            return (
              <article className={`m99-render-card ${r.status}`} key={r.id} data-testid={`m9-render-row-${r.id}`} data-status={r.status} data-render-id={r.id}>
                <div className="m99-render-head">
                  <div className="m99-render-title">
                    <div className="m99-render-top">
                      <span className="m99-seq">#{r.id} · {r.sequence_id}</span>
                      <span className={`m99-status-badge ${statusClass(r.status)}`} data-testid={`m9-render-status-${r.id}`}>{r.status_label || r.status}</span>
                      {r.profile_spec?.label && <span className="m99-pill">{r.profile_spec.label}</span>}
                      {r.audio_mode === 'audio' && <span className="m99-pill warn">AAC 48 kHz audio</span>}
                      {r.audio_mode !== 'audio' && <span className="m99-pill">Silent default</span>}
                    </div>
                    <a className="m99-comp-link" href={`/video/${r.composition_id}`} data-testid={`m9-render-editor-link-${r.id}`}>
                      {r.composition_name || `Composition #${r.composition_id}`} <span className="muted small">· {r.series || 'video'} · comp #{r.composition_id}</span>
                    </a>
                    <span className="muted small">
                      {r.width}×{r.height} @ {r.fps} fps · CRF {r.crf} · {r.profile_label || r.profile} · created {when(r.created_at)}
                      {r.started_at ? ` · started ${when(r.started_at)}` : ''}{r.completed_at ? ` · finished ${when(r.completed_at)}` : ''}
                      {r.retry_of ? ` · retry of #${r.retry_of}` : ''}
                    </span>
                  </div>
                  <div className="m99-row-actions">
                    <a className="button small" href={`/video/${r.composition_id}`} data-testid={`m9-render-open-editor-${r.id}`}>Open editor</a>
                    {isActive(r.status) && (
                      <button type="button" className="button small danger" disabled={busy === `cancel-${r.id}` || r.cancel_requested} onClick={() => void act(`cancel-${r.id}`, `${API}/renders/${r.id}/cancel/`, `Render #${r.id} cancelled.`)} data-testid={`m9-render-cancel-${r.id}`}>
                        {r.cancel_requested ? 'Cancelling…' : r.status === 'queued' ? 'Cancel queued' : 'Cancel render'}
                      </button>
                    )}
                    {failed && (
                      <button type="button" className="button small primary" disabled={busy === `retry-${r.id}`} onClick={() => void act(`retry-${r.id}`, `${API}/renders/${r.id}/retry/`, `Retry queued as a new render; original #${r.id} preserved.`)} data-testid={`m9-render-retry-${r.id}`}>
                        {busy === `retry-${r.id}` ? 'Queueing…' : 'Retry safely'}
                      </button>
                    )}
                  </div>
                </div>

                {(activeRow) && (
                  <div className="m99-progress-block">
                    <div className="m99-progress-head">
                      <b data-testid={`m9-render-progress-text-${r.id}`}>{pct}%</b>
                      <span className="m99-stage" data-testid={`m9-render-stage-${r.id}`}>{r.stage || r.status_label}</span>
                      {r.status === 'queued' && r.queue_position && <span className="m99-pill" data-testid={`m9-render-queue-position-${r.id}`}>queue position #{r.queue_position}</span>}
                    </div>
                    <div className="m99-progress" aria-label={`Render ${r.id} progress`}>
                      <div className={`m99-progress-bar ${r.status}`} style={{ width: `${Math.max(pct, r.status === 'queued' ? 2 : 4)}%` }} data-testid={`m9-render-progress-${r.id}`} data-progress={pct} />
                    </div>
                    <div className="m99-progress-meta">
                      <span data-testid={`m9-render-frames-${r.id}`}>frames {Number(r.frames_done || 0)}/{r.frames_total ?? '—'}</span>
                      {r.render_fps && <span data-testid={`m9-render-fps-${r.id}`}>{Number(r.render_fps).toFixed(1)} fps</span>}
                      {r.eta_seconds !== null && r.eta_seconds !== undefined && <span data-testid={`m9-render-eta-${r.id}`}>ETA {fmtEta(r.eta_seconds)}</span>}
                      {r.elapsed_seconds !== null && r.elapsed_seconds !== undefined && <span>elapsed {Number(r.elapsed_seconds).toFixed(1)}s</span>}
                      {r.eta_seconds === null && activeRow && r.status === 'rendering' && <span className="muted">ETA available after enough frames</span>}
                    </div>
                  </div>
                )}

                {failed && (
                  <div className={`warning ${r.status === 'failed' ? 'error' : ''}`} data-testid={`m9-render-error-${r.id}`}>
                    <b>{r.status === 'cancelled' ? 'Cancelled:' : 'Failed:'}</b> {r.error || (r.status === 'cancelled' ? 'Render cancelled before completion; no output was published.' : 'Render failed.')}
                    <div className="muted small">The original attempt is kept in history. Retry queues a new render in a new output folder without overwriting anything.</div>
                  </div>
                )}

                {completed && (
                  <div className="m99-completed-grid">
                    <div className="m99-preview-col">
                      <video controls muted={r.audio_mode !== 'audio'} playsInline preload="metadata" src={r.mp4_url} poster={r.frame_urls?.start || undefined} data-testid={`m9-render-video-${r.id}`} />
                      <div className="m99-frames">
                        {(['start', 'mid', 'end'] as const).map((label) => r.frame_urls?.[label] ? (
                          <a key={label} href={r.frame_urls[label]} target="_blank" rel="noreferrer" title={`${label} frame · ${Number(r.sample_times?.[label] || 0).toFixed(2)}s`}>
                            <img src={r.frame_urls[label]} alt={`${label} frame`} loading="lazy" />
                          </a>
                        ) : null)}
                      </div>
                    </div>
                    <div className="m99-detail-col">
                      <div className="m99-stats">
                        <div><span>Duration</span><b>{Number(r.duration || 0).toFixed(2)}s</b></div>
                        <div><span>Frames</span><b>{r.frames} @ {r.fps} fps</b></div>
                        <div><span>Output</span><b>{r.width}×{r.height} · CRF {r.crf}</b></div>
                        <div><span>Size</span><b>{fmtBytes(r.bytes)}</b></div>
                        <div><span>Render time</span><b>{Number(r.render_seconds || 0).toFixed(1)}s</b></div>
                        <div><span>Audio</span><b>{r.audio_mode === 'audio' ? `AAC 48 kHz · ${r.audio_tracks_count || 0} track(s)` : 'Silent · 0 audio streams'}</b></div>
                      </div>
                      <div className="m9v-export-checks">
                        {Object.entries(r.validation?.checks || {}).filter(([, v]) => v).length}/{Object.keys(r.validation?.checks || {}).length} validation checks passed · faststart {r.validation?.faststart?.ok ? 'OK' : 'FAIL'} · full decode {r.validation?.decode?.ok ? 'OK' : 'FAIL'} · duration within 1 frame {r.validation?.duration_within_one_frame ? 'OK' : 'FAIL'}
                      </div>
                      <div className="m99-download-row">
                        <a className="button primary" href={r.download_url} data-testid={`m9-render-download-${r.id}`}>Download MP4</a>
                        <a className="button" href={r.zip_url} data-testid={`m9-render-zip-${r.id}`}>Download ZIP bundle</a>
                        <a className="button" href={r.mp4_url} target="_blank" rel="noreferrer" data-testid={`m9-render-open-mp4-${r.id}`}>Open MP4</a>
                      </div>
                      <code className="m99-mp4-path" data-testid={`m9-render-path-${r.id}`}>{r.mp4_path}</code>
                    </div>
                  </div>
                )}
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}
