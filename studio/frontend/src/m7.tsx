import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { M98FormatChooser, M98JobPackage, M98ReelOptions, defaultReelSettings } from './m9_8'

/* M7 Phase 13: on-demand Wednesday Stat Drop and Sunday Matchup Watch draft
   generation. Local only: validated snapshots, M4 evidence/ranking, M5.1
   editorial output, M6 copy/validation and Export Center. */

type Json = Record<string, any>

const M7_API = '/studio-api/v1/m7'

function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value))
}

function getCookie(name: string): string {
  const value = document.cookie.split('; ').find((row) => row.startsWith(name + '='))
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

async function postRaw(path: string, payload?: unknown, method = 'POST'): Promise<{ ok: boolean; status: number; data: any }> {
  const response = await fetch(path, {
    method,
    credentials: 'same-origin',
    headers: { 'X-CSRFToken': getCookie('csrftoken'), 'Content-Type': 'application/json' },
    body: JSON.stringify(payload ?? {}),
  })
  const text = await response.text()
  let data: any = null
  try { data = text ? JSON.parse(text) : null } catch { data = { error: text } }
  return { ok: response.ok, status: response.status, data }
}

function go(path: string) {
  window.history.pushState({}, '', path)
  window.dispatchEvent(new PopStateEvent('popstate'))
}

function M7Link({ href, className = '', children }: { href: string; className?: string; children: React.ReactNode }) {
  return <a href={href} className={className} onClick={(event) => { event.preventDefault(); go(href) }}>{children}</a>
}

function uniqueKey(): string {
  try {
    if (typeof crypto !== 'undefined' && (crypto as any).randomUUID) return `m7-${(crypto as any).randomUUID()}`
  } catch { /* fallback below */ }
  return `m7-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
}

/* ---------------------------------------------------------------------------
   Shared job runner (progress, failures, retries, cancellation, idempotency)
--------------------------------------------------------------------------- */

function useM7Job() {
  const [job, setJob] = useState<any>(null)
  const [running, setRunning] = useState(false)
  const [cancelling, setCancelling] = useState(false)
  const [error, setError] = useState('')
  const busyRef = useRef(false)
  const jobIdRef = useRef<number | null>(null)
  const attemptKeyRef = useRef<string | null>(null)
  const lastRequestRef = useRef<{ series: string; request: Json } | null>(null)

  const pollJob = (id: number) => {
    let stopped = false
    const poll = window.setInterval(async () => {
      if (stopped) return
      try {
        const payload = await getJSON<{ job: any }>(`${M7_API}/jobs/${id}/`)
        if (!stopped && payload?.job) setJob(payload.job)
      } catch { /* keep current progress */ }
    }, 220)
    return () => { stopped = true; window.clearInterval(poll) }
  }

  const execute = async (id: number) => {
    busyRef.current = true
    setRunning(true)
    setError('')
    setCancelling(false)
    const stopPolling = pollJob(id)
    try {
      const result = await postRaw(`${M7_API}/jobs/${id}/run/`, {})
      stopPolling()
      const nextJob = result.data?.job
      if (nextJob) {
        setJob(nextJob)
        jobIdRef.current = nextJob.id
      }
      if (nextJob?.status === 'completed') {
        attemptKeyRef.current = null
      } else if (nextJob?.status === 'cancelled') {
        setError('')
      } else {
        setError(result.data?.error || nextJob?.error || 'Generation failed.')
      }
    } catch (exc: any) {
      stopPolling()
      setError(exc?.message || 'Generation request failed.')
    } finally {
      setRunning(false)
      setCancelling(false)
      busyRef.current = false
    }
  }

  const start = async (series: 'wednesday' | 'sunday', request: Json) => {
    if (busyRef.current) return
    if (!attemptKeyRef.current) attemptKeyRef.current = uniqueKey()
    const key = attemptKeyRef.current
    lastRequestRef.current = { series, request }
    setError('')
    setJob(null)
    jobIdRef.current = null
    busyRef.current = true
    setRunning(true)
    try {
      const created = await postRaw(`${M7_API}/jobs/`, { series, idempotency_key: key, request })
      if (!created.ok) throw new Error(created.data?.error || 'Could not create the generation job.')
      const createdJob = created.data.job
      jobIdRef.current = createdJob.id
      setJob(createdJob)
      busyRef.current = false
      await execute(createdJob.id)
    } catch (exc: any) {
      setError(exc?.message || 'Could not start generation.')
      setRunning(false)
      busyRef.current = false
    }
  }

  const cancel = async () => {
    const id = jobIdRef.current
    if (!id) return
    setCancelling(true)
    try {
      const result = await postRaw(`${M7_API}/jobs/${id}/cancel/`, {})
      if (result.ok && result.data?.job) setJob(result.data.job)
    } catch { /* the run response will surface final status */ }
  }

  const retry = async () => {
    if (busyRef.current) return
    const id = jobIdRef.current
    if (!id) {
      const last = lastRequestRef.current
      if (last) await start(last.series as any, last.request)
      return
    }
    setError('')
    try {
      const result = await postRaw(`${M7_API}/jobs/${id}/retry/`, {})
      if (!result.ok) {
        setError(result.data?.error || 'Retry failed.')
        return
      }
      setJob(result.data.job)
      if (result.data.already_completed) return
      await execute(id)
    } catch (exc: any) {
      setError(exc?.message || 'Retry failed.')
    }
  }

  const reset = () => {
    setJob(null)
    setError('')
    setRunning(false)
    setCancelling(false)
    jobIdRef.current = null
    attemptKeyRef.current = null
    lastRequestRef.current = null
  }

  return { job, running, cancelling, error, start, cancel, retry, reset }
}

function M7JobPanel({ controller, title, onOpen }: { controller: ReturnType<typeof useM7Job>; title: string; onOpen?: (job: any) => void }) {
  const { job, running, cancelling, error, cancel, retry } = controller
  if (!job && !error && !running) return null
  const status = job?.status || (running ? 'running' : 'failed')
  const progress = Math.max(0, Math.min(100, Number(job?.progress || (running ? 5 : 0))))
  return (
    <section className={`m7-job-panel ${status}`}>
      <div className="m7-job-head">
        <div>
          <h3>{title}</h3>
          <p className="muted small">
            {job?.stage || (running ? 'Starting local generation job…' : 'Generation status')}
            {job?.id ? ` · job #${job.id}` : ''}
          </p>
        </div>
        <span className={`m6-status-pill ${status}`}>{status.replace('_', ' ')}</span>
      </div>
      {(running || status === 'running') && (
        <div className="m6-progress">
          <div className="m6-progress-bar"><i style={{ width: `${progress}%` }} /></div>
          <div className="m7-progress-row">
            <span>{cancelling ? 'Cancelling safely…' : `Working locally… ${progress}%`}</span>
            <button className="button small" onClick={cancel} disabled={cancelling}>{cancelling ? 'Cancelling…' : 'Cancel'}</button>
          </div>
        </div>
      )}
      {error && <div className="warning error">{error}</div>}
      {status === 'cancelled' && !error && <div className="warning">Generation was cancelled before a Draft was created. No project was saved.</div>}
      {status === 'failed' && !running && (
        <div className="m7-row-actions">
          <button className="button primary" onClick={retry} disabled={running}>Retry safely (same idempotency key)</button>
        </div>
      )}
      {status === 'cancelled' && !running && (
        <div className="m7-row-actions">
          <button className="button" onClick={retry} disabled={running}>Retry this job</button>
        </div>
      )}
      {status === 'completed' && job && (
        <div className="m7-job-result">
          {job.package ? <M98JobPackage job={job} /> : (
            <>
          <div className="m7-result-banner">
            <b>Draft ready for review</b>
            <span>Status: {job.project?.status_label || 'Draft'} · {job.project?.slide_count ?? 0} slide(s) · nothing published or scheduled.</span>
          </div>
          {job.result?.validation && (
            <div className={`warning ${job.result.validation.ok ? 'm3-success' : 'error'}`}>
              Validation {job.result.validation.ok ? 'passed' : 'failed'}: claims, source, units, sample, freshness and quiz separation checked.
              {job.result.validation.quiz_hidden ? ' Quiz answer remains hidden until a separate reveal.' : ''}
            </div>
          )}
          {(job.result?.warnings || []).map((warning: string) => <div className="warning" key={warning}>{warning}</div>)}
          <div className="m7-row-actions">
            {job.editor_url && <M7Link href={job.editor_url} className="button primary">Open editable Draft</M7Link>}
            {job.editor_url && <M7Link href={`/exports?project_id=${job.project_id}`} className="button">Export Center history</M7Link>}
            {onOpen && <button className="button" onClick={() => onOpen(job)}>Details</button>}
          </div>
            </>
          )}
        </div>
      )}
    </section>
  )
}

/* ---------------------------------------------------------------------------
   Preview frame + data status
--------------------------------------------------------------------------- */

function M7PreviewFrame({ html, width = 1080, height = 1350, label = 'Preview' }: { html: string; width?: number; height?: number; label?: string }) {
  const hostRef = useRef<HTMLDivElement>(null)
  const [scale, setScale] = useState(0.2)
  useEffect(() => {
    const host = hostRef.current
    if (!host) return
    const update = () => setScale(Math.max(0.03, host.clientWidth / width))
    update()
    const observer = new ResizeObserver(update)
    observer.observe(host)
    return () => observer.disconnect()
  }, [width])
  return (
    <div className="m7-preview-frame" ref={hostRef} style={{ height: `${Math.round(height * scale)}px` }} aria-label={label}>
      {html
        ? <iframe title={label} srcDoc={html} sandbox="" style={{ width: `${width}px`, height: `${height}px`, transform: `scale(${scale})`, transformOrigin: 'top left' }} />
        : <div className="m6-frame-empty">Preview unavailable for this option.</div>}
    </div>
  )
}

function M7DataStatus({ status, onRefresh, refreshing }: { status: any; onRefresh: () => void; refreshing: boolean }) {
  if (!status) return null
  return (
    <section className="m7-data-panel">
      <div className="m7-data-head">
        <div>
          <div className="eyebrow">Validated data · local snapshot</div>
          <b>Snapshot #{status.snapshot_id ?? '—'} · {status.source?.data_date || 'Date TBC'} · {status.source?.season_label || status.season?.label || '—'}</b>
          <p className="muted small">{status.label} · external calls: {status.external_calls ?? 0} · {status.policy}</p>
        </div>
        <div className="m7-row-actions">
          <button className="button" onClick={onRefresh} disabled={refreshing}>{refreshing ? 'Re-validating local snapshot…' : 'Refresh validated data (local)'}</button>
          <M7Link href="/data" className="button">Data Manager · Live sync →</M7Link>
        </div>
      </div>
      <div className="m7-sync-distinction">
        <b>Local snapshot revalidation vs live sync:</b> “Refresh validated data (local)” only re-validates the frozen local snapshot ({status.external_calls ?? 0} external calls) and never changes frozen projects. To fetch fresh public Catch & Stats data, open <M7Link href="/data" className="text-link">Data Manager</M7Link> and use <b>Sync data</b> (explicit live sync; new projects only).
      </div>
      {(status.warnings || []).length > 0 && (
        <div className="warning-stack">
          {(status.warnings || []).map((warning: string) => <div className="warning" key={warning}>{warning}</div>)}
        </div>
      )}
    </section>
  )
}

/* ---------------------------------------------------------------------------
   Wednesday Stat Drop workflow
--------------------------------------------------------------------------- */

export function M7WednesdayPage() {
  const [payload, setPayload] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState('')
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [format, setFormat] = useState<string>('carousel')
  const [reelSettings, setReelSettings] = useState<Json>(defaultReelSettings())
  const controller = useM7Job()

  const load = useCallback(async (refresh = false) => {
    if (refresh) setRefreshing(true); else setLoading(true)
    setError('')
    try {
      const data = await getJSON<any>(`${M7_API}/wednesday/candidates/?refresh=${refresh ? 1 : 0}`)
      setPayload(data)
      setSelectedId((current) => {
        const rows = data.candidates || []
        if (current && rows.some((row: any) => row.id === current)) return current
        return rows.length ? rows[0].id : null
      })
    } catch (exc: any) {
      setError(exc?.message || 'Could not evaluate Wednesday ideas.')
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [])

  useEffect(() => { load(false) }, [load])

  const candidates = payload?.candidates || []
  const selected = candidates.find((row: any) => row.id === selectedId) || candidates[0] || null
  const counts = payload?.counts || {}
  useEffect(() => { setReelSettings((prev) => ({ ...prev, template_id: null, duration_seconds: null })) }, [selectedId])
  useEffect(() => { setReelSettings((prev) => ({ ...prev, template_id: null, duration_seconds: null })) }, [format])

  const generate = async () => {
    if (!selected || !payload) return
    await controller.start('wednesday', {
      format,
      idea_id: selected.id,
      single: format === 'post' || format === 'single',
      config: selected.config || {},
      target_date: payload.target_date,
      reel: reelSettings,
    })
  }

  if (loading && !payload) return <div className="panel"><div className="m7-loading">Evaluating all 60 Wednesday ideas against the validated snapshot…</div></div>
  if (error && !payload) return <div className="panel"><div className="warning error">{error}</div><button className="button" onClick={() => load(false)}>Retry evaluation</button></div>

  return (
    <div className="m7-page m7-wednesday">
      <div className="page-head">
        <div>
          <div className="eyebrow">M7 · Wednesday · Stat Drop</div>
          <h1>Generate Wednesday Content</h1>
          <p>Evaluate all 60 Wednesday ideas against the validated snapshot, suppress recent repeats and choose up to five distinct, explainable candidates. Generation creates an editable Draft only — never publishes or schedules.</p>
        </div>
        <div className="action-row">
          <M7Link href="/" className="button">Dashboard</M7Link>
          <M7Link href="/create" className="button">Create Content</M7Link>
          <M7Link href="/generate/sunday" className="button">Generate Sunday Preview</M7Link>
        </div>
      </div>
      {error && <div className="warning error">{error}</div>}
      <M7DataStatus status={payload.data_status} onRefresh={() => load(true)} refreshing={refreshing} />

      <section className="m7-eval-summary">
        <div className="m7-stat"><span>Target Wednesday</span><b>{payload.target_date_label}</b><small>Europe/Athens · repeat window ±4 weeks</small></div>
        <div className="m7-stat"><span>Registered ideas</span><b>{counts.registered} / 60</b><small>{counts.evaluated} evaluated against snapshot #{payload.data_status?.snapshot_id}</small></div>
        <div className="m7-stat"><span>Eligible</span><b>{counts.eligible}</b><small>{counts.available} available-only + {counts.partial} partial total</small></div>
        <div className="m7-stat"><span>Excluded / suppressed</span><b>{counts.blocked} / {counts.suppressed}</b><small>{counts.returned} distinct candidate(s) returned</small></div>
      </section>

      <div className="m7-detail-grid">
        <details className="m7-details">
          <summary>Partial data ideas clearly labeled ({payload.partial?.length || 0})</summary>
          {(payload.partial || []).map((row: any) => <div className="m7-detail-row" key={row.id}><b>#{row.id} {row.title}</b><span>{row.warning}</span></div>)}
          {(payload.partial || []).length === 0 && <p className="muted small">No partial ideas in this snapshot.</p>}
        </details>
        <details className="m7-details">
          <summary>Inactive ideas kept blocked with reasons ({payload.blocked?.length || 0})</summary>
          {(payload.blocked || []).map((row: any) => <div className="m7-detail-row" key={row.id}><b>#{row.id} {row.title} · {row.status}</b><span>{row.reason}</span></div>)}
        </details>
        <details className="m7-details">
          <summary>Suppressed recent repeats ({payload.suppressed?.length || 0})</summary>
          {(payload.suppressed || []).map((row: any) => <div className="m7-detail-row" key={row.id}><b>#{row.id} {row.title}</b><span>{row.suppression_reason}</span></div>)}
          {(payload.suppressed || []).length === 0 && <p className="muted small">No suppressed repeats for this target Wednesday.</p>}
        </details>
      </div>

      {candidates.length === 0 ? (
        <div className="state-card">
          <strong>No eligible Wednesday candidate is available.</strong>
          <p>All ideas were blocked, suppressed by recent repeats or unavailable in the validated snapshot. Review the blocked/suppressed reasons above.</p>
        </div>
      ) : (
        <>
          <div className="m7-section-head">
            <h2>Top candidates · {candidates.length} of up to 5</h2>
            <span>M4 evidence weights: distinctiveness 30% · reliability 20% · novelty 20% · timeliness 15% · visual clarity 15%</span>
          </div>
          <div className="m7-candidate-list">
            {candidates.map((candidate: any) => {
              const active = selected?.id === candidate.id
              return (
                <article className={`m7-candidate-card ${active ? 'selected' : ''}`} key={candidate.id}>
                  <div className="m7-candidate-preview">
                    <M7PreviewFrame html={candidate.preview_html} label={`Candidate preview ${candidate.id}`} />
                  </div>
                  <div className="m7-candidate-body">
                    <div className="m7-candidate-top">
                      <div>
                        <span className="m7-rank">#{candidate.rank}</span>
                        <span className="m7-candidate-id">Idea {String(candidate.id).padStart(2, '0')}</span>
                        <span className="m5-kind-pill">{candidate.chart_name}</span>
                        {candidate.partial && <span className="m6-status-pill in_review">Partial data</span>}
                        {candidate.status === 'available' && <span className="m6-status-pill completed">Available</span>}
                      </div>
                      <div className="m7-score-box"><b>{candidate.total}</b><span>score</span></div>
                    </div>
                    <h3>{candidate.title}</h3>
                    <p className="m7-candidate-subject"><b>Subject:</b> {candidate.subject?.name} <span className="muted small">({candidate.entity_type})</span></p>
                    <p className="m7-candidate-headline">{candidate.headline}</p>
                    <p className="muted small">{candidate.subtitle}</p>
                    <p className="m7-reason">{candidate.reason}</p>
                    {candidate.partial && <div className="warning">{candidate.partial_warning}</div>}
                    <div className="m7-candidate-info">
                      <div>
                        <h4>Key figures</h4>
                        <ul>{(candidate.key_figures || []).map((fact: string) => <li key={fact}>{fact}</li>)}</ul>
                        <h4>Sample</h4>
                        <p className="muted small">{candidate.sample}</p>
                      </div>
                      <div>
                        <h4>Filters</h4>
                        <div className="m7-tags">{(candidate.filters || []).map((item: any) => <span key={`${item.label}-${item.value}`}>{item.label}: {item.value}</span>)}</div>
                        <h4>Source &amp; attribution</h4>
                        <p className="muted small">{candidate.source_attribution}</p>
                        <h4>Score components</h4>
                        <div className="m7-tags">
                          {Object.entries(candidate.scores || {}).map(([key, value]: any) => <span key={key}>{key.replace('_', ' ')}: {String(value)}</span>)}
                        </div>
                      </div>
                    </div>
                    <div className="m7-row-actions">
                      {active
                        ? <span className="m6-status-pill ready">Selected candidate</span>
                        : <button className="button" onClick={() => setSelectedId(candidate.id)}>Choose this candidate</button>}
                      <a className="text-link" href={`/ideas/${candidate.id}`} target="_blank" rel="noreferrer">Open idea library →</a>
                    </div>
                  </div>
                </article>
              )
            })}
          </div>

          <section className="m7-generate-panel">
            <div className="m7-panel-head">
              <div>
                <h3>Build the Draft</h3>
                <p className="muted small">Selected candidate: <b>#{selected.id} {selected.title}</b> · subject: {selected.subject?.name}. Only relevant supporting slides are generated from the selected idea.</p>
              </div>
            </div>
            <M98FormatChooser series="wednesday" value={format} onChange={setFormat} disabled={controller.running} />
            {(format === 'reel' || format === 'all') && (
              <M98ReelOptions series="wednesday" mode="single" ideaId={selected?.id} value={reelSettings} onChange={setReelSettings} disabled={controller.running} />
            )}
            <div className="m7-row-actions">
              <button className="button primary" onClick={generate} disabled={controller.running || !selected} data-testid="m98-wed-generate">{controller.running ? 'Generating...' : format === 'post' ? 'Generate editable Post' : format === 'reel' ? 'Generate editable Reel' : format === 'all' ? 'Generate All Formats package' : 'Generate editable Draft'}</button>
              {controller.job && !controller.running && (
                <button className="button" onClick={() => { controller.reset(); load(false) }}>Start another generation</button>
              )}
              <M7Link href="/projects" className="text-link">My Projects →</M7Link>
              <M7Link href="/calendar" className="text-link">Content Calendar →</M7Link>
            </div>
            <M7JobPanel controller={controller} title="Wednesday Draft generation" />
          </section>
        </>
      )}
    </div>
  )
}

/* ---------------------------------------------------------------------------
   Sunday Matchup Watch workflow
--------------------------------------------------------------------------- */

function ScoringBars({ ranking }: { ranking: any }) {
  if (!ranking) return null
  return (
    <div className="m7-ranking-components">
      {Object.values(ranking.components || {}).map((component: any) => (
        <div className={`m7-rank-component ${component.available ? '' : 'off'}`} key={component.key}>
          <div><span>{component.label}</span><b>{component.score === null || component.score === undefined ? '—' : Number(component.score).toFixed(1)}</b></div>
          <div className="m7-rank-bar"><i style={{ width: `${component.available ? Math.max(0, Math.min(100, Number(component.score) || 0)) : 0}%` }} /></div>
          <small>{component.value || component.explanation}</small>
        </div>
      ))}
    </div>
  )
}

function ConceptCard({ title, concept, role, fixture, weekStart, onChange, options, disabled = false }: {
  title: string
  concept: any | null
  role: string
  fixture: any
  weekStart: string
  onChange?: (id: number | null) => void
  options: any[]
  disabled?: boolean
}) {
  const [preview, setPreview] = useState<any>(null)
  const [copy, setCopy] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => {
    if (!concept) { setPreview(null); return }
    let cancelled = false
    setLoading(true); setError('')
    postRaw(`${M7_API}/preview/`, { idea_id: concept.id, config: { game_id: fixture.id, week_start: weekStart } })
      .then((result) => {
        if (cancelled) return
        if (!result.ok) throw new Error(result.data?.error || 'Preview failed.')
        setPreview(result.data)
      })
      .catch((exc: any) => { if (!cancelled) setError(exc.message || 'Preview failed.') })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [concept?.id, fixture?.id, weekStart])
  useEffect(() => {
    if (!copy || copy.idea_id !== concept?.id) { setCopy(null); return }
    if (!preview) { setCopy(null); return }
    // Keep the selected concept metadata together with its preview.
    setCopy({ ...concept, preview_html: preview.html, preview_findings: preview.findings, preview_source: preview.source })
  }, [preview, concept?.id])
  if (!concept) return null
  const shown = copy || concept
  return (
    <div className="m7-concept-card">
      <div className="m7-concept-head">
        <div>
          <span className="m7-role-label">{title}</span>
          <h4>{shown.title} <span className="muted small">· idea #{shown.id}</span></h4>
          <p className="muted small">{role} · {shown.chart_type} · {shown.entity_type} · score {shown.total}</p>
        </div>
        {onChange && (
          <label className="m6-plan-field">
            <span>{title} concept</span>
            <select value={concept.id} disabled={disabled} onChange={(event) => {
              const value = event.target.value
              onChange(value ? Number(value) : null)
            }}>
              {options.map((option) => <option key={option.id} value={option.id}>#{option.id} {option.title} · {option.total}{option.suppressed ? ' · recent' : ''}</option>)}
            </select>
          </label>
        )}
      </div>
      {shown.partial && <div className="warning">Partial data: {shown.partial_warning || (shown.warnings || [])[0]}</div>}
      {shown.suppressed && <div className="warning">Recently used concept: {shown.suppression_reason}</div>}
      <div className="m7-concept-grid">
        <div className="m7-concept-preview">
          {loading ? <div className="m6-frame-empty">Loading concept preview…</div> : <M7PreviewFrame html={preview?.html || shown.preview_html || ''} label={`${title} preview`} />}
          {error && <div className="warning error">{error}</div>}
        </div>
        <div className="m7-concept-info">
          <h5>{shown.headline}</h5>
          <p className="muted small">{shown.subtitle}</p>
          <ul>{(shown.findings || shown.key_figures || []).map((fact: string) => <li key={fact}>{fact}</li>)}</ul>
          <p className="muted small"><b>Sample:</b> {shown.sample_text}</p>
          <p className="muted small"><b>Source:</b> {preview?.source?.label || shown.source?.label || 'Catch & Stats'} · {preview?.source?.data_date || shown.source?.data_date || 'Date TBC'} · {preview?.source?.season_label || shown.source?.season_label || ''}</p>
          <p className="muted small"><b>Filters:</b> {(shown.filters || preview?.filters || []).map((item: any) => `${item.label}: ${item.value}`).join(' · ') || 'Default fixture filter'}</p>
          <p className="m7-reason">{shown.reason}</p>
          <div className="m7-tags">{(shown.scores ? Object.entries(shown.scores).map(([key, value]: any) => <span key={key}>{key.replace('_', ' ')}: {String(value)}</span>) : null)}</div>
        </div>
      </div>
    </div>
  )
}

export function M7SundayPage() {
  const initialPublication = typeof window !== 'undefined' ? new URLSearchParams(window.location.search).get('publication_sunday') || '' : ''
  const [publicationSunday, setPublicationSunday] = useState(initialPublication)
  const [workbench, setWorkbench] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState('')
  const [selectedIds, setSelectedIds] = useState<number[]>([])
  const [selectionNotice, setSelectionNotice] = useState('')
  const [angles, setAngles] = useState<any>(null)
  const [anglesBusy, setAnglesBusy] = useState(false)
  const [anglesError, setAnglesError] = useState('')
  const [angleChoices, setAngleChoices] = useState<Record<string, { primary_idea_id: number | null; complementary_idea_id: number | null }>>({})
  const [format, setFormat] = useState<string>('carousel')
  const [reelSettings, setReelSettings] = useState<Json>(defaultReelSettings())
  const [singleGameId, setSingleGameId] = useState<number | null>(null)
  const controller = useM7Job()

  const load = useCallback(async (pub = publicationSunday, refresh = false) => {
    if (refresh) setRefreshing(true); else setLoading(true)
    setError(''); setAngles(null); setAngleChoices({}); setAnglesError(''); controller.reset()
    try {
      const params = new URLSearchParams()
      if (pub) params.set('publication_sunday', pub)
      params.set('refresh', refresh ? '1' : '0')
      const data = await getJSON<any>(`${M7_API}/sunday/workbench/?${params.toString()}`)
      setWorkbench(data)
      setPublicationSunday(data.publication_sunday)
      setSelectedIds((data.suggestions || []).map((row: any) => row.id))
      setSelectionNotice('')
    } catch (exc: any) {
      setError(exc?.message || 'Could not load the Sunday preview workbench.')
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [publicationSunday, controller])

  useEffect(() => { load(initialPublication, false) // eslint-disable-line react-hooks/exhaustive-deps
  }, [])

  const fixtures = workbench?.fixtures || []
  const fixtureById = useMemo(() => {
    const map: Record<number, any> = {}
    fixtures.forEach((row: any) => { map[row.id] = row })
    return map
  }, [fixtures])
  const selectedFixtures = selectedIds.map((id) => fixtureById[id]).filter(Boolean)
  const suggestions = workbench?.suggestions || []
  useEffect(() => {
    if (!angles) return
    const ids = (angles.fixtures || []).map((item: any) => item.fixture.id)
    setSingleGameId((cur) => (cur && ids.includes(cur) ? cur : (ids[0] ?? null)))
  }, [angles])
  useEffect(() => { setReelSettings((prev) => ({ ...prev, template_id: null, duration_seconds: null })) }, [singleGameId, angleChoices])
  useEffect(() => { setReelSettings((prev) => ({ ...prev, template_id: null, duration_seconds: null })) }, [format])
  const singleAngleItem = (angles?.fixtures || []).find((item: any) => item.fixture.id === singleGameId) || (angles?.fixtures || [])[0] || null
  const singlePrimaryId = singleGameId && singleAngleItem ? (angleChoices[String(singleGameId)]?.primary_idea_id ?? singleAngleItem.recommended_primary?.id ?? null) : null

  const toggleFixture = (id: number) => {
    setSelectionNotice('')
    setSelectedIds((current) => {
      if (current.includes(id)) return current.filter((value) => value !== id)
      if (current.length >= 3) { setSelectionNotice('Up to three matchups can be selected for one Sunday Preview.'); return current }
      return [...current, id]
    })
  }
  const moveFixture = (id: number, direction: -1 | 1) => {
    setSelectedIds((current) => {
      const index = current.indexOf(id)
      const target = index + direction
      if (index < 0 || target < 0 || target >= current.length) return current
      const next = [...current]
      ;[next[index], next[target]] = [next[target], next[index]]
      return next
    })
  }
  const removeFixture = (id: number) => setSelectedIds((current) => current.filter((value) => value !== id))

  const confirmSelection = async () => {
    if (!workbench || selectedIds.length === 0) return
    setAnglesBusy(true); setAnglesError(''); setAngles(null); setAngleChoices({})
    try {
      const result = await postRaw(`${M7_API}/sunday/angles/`, {
        publication_sunday: workbench.publication_sunday,
        game_ids: selectedIds,
      })
      if (!result.ok) throw new Error(result.data?.error || 'Could not evaluate Sunday concepts.')
      setAngles(result.data)
      const choices: Record<string, { primary_idea_id: number | null; complementary_idea_id: number | null }> = {}
      for (const item of result.data.fixtures || []) {
        choices[String(item.fixture.id)] = {
          primary_idea_id: item.recommended_primary?.id ?? null,
          complementary_idea_id: item.recommended_complementary?.id ?? null,
        }
      }
      setAngleChoices(choices)
    } catch (exc: any) {
      setAnglesError(exc?.message || 'Could not evaluate Sunday concepts.')
    } finally { setAnglesBusy(false) }
  }

  const updateAngle = (fixtureId: number, kind: 'primary' | 'complementary', ideaId: number | null) => {
    setAngleChoices((current) => {
      const key = String(fixtureId)
      const existing = current[key] || { primary_idea_id: null, complementary_idea_id: null }
      const next = { ...existing, [kind === 'primary' ? 'primary_idea_id' : 'complementary_idea_id']: ideaId }
      if (kind === 'primary' && next.complementary_idea_id === ideaId) next.complementary_idea_id = null
      return { ...current, [key]: next }
    })
  }

  const generate = async () => {
    if (!angles || !workbench) return
    const payloadFixtures = (angles.fixtures || []).map((item: any) => ({
      id: item.fixture.id,
      date: item.fixture.date,
      round: item.fixture.round,
      home_id: item.fixture.home_id,
      away_id: item.fixture.away_id,
    }))
    await controller.start('sunday', {
      publication_sunday: angles.publication_sunday,
      fixtures: payloadFixtures,
      angles: angleChoices,
      format,
      single_game_id: singleGameId,
      reel: reelSettings,
    })
  }

  const publicationIndex = workbench ? (workbench.weeks || []).findIndex((row: any) => row.publication_sunday === workbench.publication_sunday) : -1
  const week = workbench?.week

  if (loading && !workbench) return <div className="panel"><div className="m7-loading">Verifying upcoming fixtures, rankings and publication weeks…</div></div>
  if (error && !workbench) return <div className="panel"><div className="warning error">{error}</div><button className="button" onClick={() => load(publicationSunday, false)}>Retry workbench</button></div>

  return (
    <div className="m7-page m7-sunday">
      <div className="page-head">
        <div>
          <div className="eyebrow">M7 · Sunday · Matchup Watch</div>
          <h1>Generate Sunday Preview</h1>
          <p>Choose a publication Sunday. The preview window is the following Monday–Sunday in Europe/Athens with explicit dates, verified upcoming fixtures, double rounds and the existing M5 matchup ranking. Generation creates an editable Draft only.</p>
        </div>
        <div className="action-row">
          <M7Link href="/" className="button">Dashboard</M7Link>
          <M7Link href="/create" className="button">Create Content</M7Link>
          <M7Link href="/generate/wednesday" className="button">Generate Wednesday Content</M7Link>
        </div>
      </div>
      {error && <div className="warning error">{error}</div>}
      <M7DataStatus status={workbench.data_status} onRefresh={() => load(publicationSunday, true)} refreshing={refreshing} />

      <section className="m7-week-panel">
        <div className="m7-week-controls">
          <label className="m6-plan-field m7-week-select">
            <span>Publication Sunday (Europe/Athens)</span>
            <select value={workbench.publication_sunday} onChange={(event) => load(event.target.value, false)}>
              {(workbench.weeks || []).map((row: any) => <option key={row.publication_sunday} value={row.publication_sunday}>{row.option_label}</option>)}
            </select>
          </label>
          <div className="m7-row-actions">
            <button className="button" onClick={() => publicationIndex > 0 && load(workbench.weeks[publicationIndex - 1].publication_sunday, false)} disabled={publicationIndex <= 0}>← Previous week</button>
            <button className="button" onClick={() => publicationIndex >= 0 && publicationIndex < workbench.weeks.length - 1 && load(workbench.weeks[publicationIndex + 1].publication_sunday, false)} disabled={publicationIndex < 0 || publicationIndex >= workbench.weeks.length - 1}>Next week →</button>
          </div>
        </div>
        <div className="m7-week-meta">
          <span><b>Publication Sunday:</b> {workbench.publication_sunday_label} ({workbench.publication_sunday})</span>
          <span><b>Preview window:</b> {week?.start_weekday} {workbench.week_start} → {week?.end_weekday} {workbench.week_end}</span>
          <span><b>Rounds:</b> {week?.rounds?.length ? week.rounds.join(' + ') : 'TBC'}</span>
          {week?.is_double_round && <b className="m7-pill double">Double round</b>}
          {workbench.empty && <b className="m7-pill empty">Empty week</b>}
          <span>{fixtures.length} verified upcoming fixture(s) · {workbench.excluded_count} excluded</span>
        </div>
        <div className="m7-week-notes">
          {(workbench.notes || []).map((note: string) => <span key={note}>{note}</span>)}
        </div>
        {(workbench.warnings || []).map((warning: string) => <div className="warning" key={warning}>{warning}</div>)}
        {workbench.excluded_count > 0 && (
          <details className="m7-details">
            <summary>Excluded played/ambiguous fixtures ({workbench.excluded_count})</summary>
            {(workbench.excluded || []).map((row: any, index: number) => (
              <div className="m7-detail-row" key={`${row.id || 'x'}-${index}`}>
                <b>{row.home} vs {row.away} {row.date ? `· ${row.date}` : ''} {row.round ? `· Round ${row.round}` : ''}</b>
                <span>{row.reason}</span>
              </div>
            ))}
          </details>
        )}
      </section>

      {workbench.empty ? (
        <div className="state-card">
          <strong>No confirmed upcoming fixtures in this Monday–Sunday window.</strong>
          <p>Played and ambiguous games are excluded. Choose another publication Sunday; no placeholder game is invented and generation is disabled for an empty week.</p>
        </div>
      ) : (
        <>
          <section className="m7-suggestions-panel">
            <div className="m7-section-head">
              <h2>Suggested matchups · {suggestions.length} of up to 3</h2>
              <button className="button small" onClick={() => { setSelectedIds(suggestions.map((row: any) => row.id)); setSelectionNotice('') }}>Use suggested three</button>
            </div>
            <p className="muted small">M5 ranking weights: standings strength 30% · style contrast 25% · recent form 20% · positional differences 15% · verified rivalry/history 10%. Missing components are excluded and weights renormalized; no rivalry is invented.</p>
            <div className="m7-suggestion-grid">
              {suggestions.map((fixture: any) => (
                <article className={`m7-suggestion-card ${selectedIds.includes(fixture.id) ? 'selected' : ''}`} key={fixture.id}>
                  <div className="m7-suggestion-top"><span>#{fixture.suggested_rank}</span><b>{Number(fixture.ranking?.score || 0).toFixed(1)}</b></div>
                  <h3>{fixture.home.short} <em>vs</em> {fixture.away.short}</h3>
                  <p className="muted small">{fixture.date_label} · Round {fixture.round} · {fixture.time_label}</p>
                  <p className="m7-reason">{fixture.ranking_reason}</p>
                  <details className="m7-ranking-details"><summary>Why this ranking</summary><ScoringBars ranking={fixture.ranking} /></details>
                  <button className="button" onClick={() => toggleFixture(fixture.id)}>{selectedIds.includes(fixture.id) ? 'Remove from order' : 'Select matchup'}</button>
                </article>
              ))}
            </div>
          </section>

          <div className="m7-sunday-layout">
            <section className="panel">
              <div className="panel-head"><h2>All verified upcoming fixtures</h2><span>{fixtures.length} confirmed · select up to 3</span></div>
              <div className="m7-fixture-list">
                {fixtures.map((fixture: any) => (
                  <div className={`m7-fixture-row ${selectedIds.includes(fixture.id) ? 'selected' : ''}`} key={fixture.id}>
                    <div className="m7-fixture-date"><b>{fixture.weekday}</b><span>{fixture.date}</span><small>Round {fixture.round} · {fixture.time_label}</small></div>
                    <div className="m7-fixture-teams">
                      <span className="m7-mark">{fixture.home.mark}</span><b>{fixture.home.short}</b><em>vs</em><span className="m7-mark away">{fixture.away.mark}</span><b>{fixture.away.short}</b>
                    </div>
                    <div className="m7-fixture-record"><span>{fixture.home.record}</span><span>{fixture.away.record}</span></div>
                    <div className="m7-fixture-rank">{fixture.suggested_rank ? <span>#{fixture.suggested_rank} · {Number(fixture.ranking?.score || 0).toFixed(1)}</span> : null}</div>
                    <button className="button small" onClick={() => toggleFixture(fixture.id)} disabled={!selectedIds.includes(fixture.id) && selectedIds.length >= 3}>
                      {selectedIds.includes(fixture.id) ? 'Remove' : 'Select'}
                    </button>
                  </div>
                ))}
              </div>
            </section>

            <aside className="panel m7-selection-panel">
              <div className="panel-head"><h2>Confirmed fixture order</h2><span>{selectedFixtures.length} / 3 selected</span></div>
              {selectionNotice && <div className="warning">{selectionNotice}</div>}
              {selectedFixtures.length === 0 ? <p className="muted small">Select one to three verified fixtures. The order below becomes the carousel order.</p> : (
                <div className="m7-selected-list">
                  {selectedFixtures.map((fixture: any, index: number) => (
                    <div className="m7-selected-row" key={fixture.id}>
                      <span className="m7-selected-index">{index + 1}</span>
                      <div><b>{fixture.home.short} vs {fixture.away.short}</b><small>{fixture.date_label} · Round {fixture.round} · {fixture.time_label}</small></div>
                      <div className="m7-row-actions">
                        <button className="button small" onClick={() => moveFixture(fixture.id, -1)} disabled={index === 0} aria-label="Move up">↑</button>
                        <button className="button small" onClick={() => moveFixture(fixture.id, 1)} disabled={index === selectedFixtures.length - 1} aria-label="Move down">↓</button>
                        <button className="button small" onClick={() => removeFixture(fixture.id)} aria-label="Remove fixture">×</button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
              <div className="m7-row-actions">
                <button className="button primary" onClick={confirmSelection} disabled={selectedIds.length === 0 || anglesBusy}>
                  {anglesBusy ? 'Evaluating 30 concepts per matchup…' : 'Confirm selection & evaluate angles'}
                </button>
                {angles && <button className="button" onClick={() => load(workbench.publication_sunday, false)}>Reload fixtures</button>}
              </div>
              {anglesError && (
                <div className="warning error">
                  {anglesError}
                  <div className="m7-row-actions"><button className="button small" onClick={() => load(workbench.publication_sunday, false)}>Refresh fixtures &amp; publication week</button></div>
                </div>
              )}
            </aside>
          </div>

          {angles && (
            <section className="m7-angles-panel">
              <div className="m7-section-head">
                <h2>Sunday concepts &amp; chosen angles</h2>
                <span>30 concepts evaluated per selected matchup · order preserved</span>
              </div>
              <p className="muted small">Recommended primary is the strongest supported angle; complementary prefers a player or situational analysis when available. You can change either angle to any supported concept before generating the editable Draft.</p>
              {(angles.fixtures || []).map((item: any) => {
                const fixture = item.fixture
                const fixtureKey = String(fixture.id)
                const choice = angleChoices[fixtureKey] || { primary_idea_id: item.recommended_primary?.id ?? null, complementary_idea_id: item.recommended_complementary?.id ?? null }
                const supported = (item.concepts || []).filter((concept: any) => concept.supported)
                const primaryConcept = supported.find((concept: any) => concept.id === choice.primary_idea_id) || item.recommended_primary
                const complementaryConcept = supported.find((concept: any) => concept.id === choice.complementary_idea_id) || null
                const complementaryOptions = supported.filter((concept: any) => concept.id !== choice.primary_idea_id)
                return (
                  <article className="m7-fixture-angles" key={fixture.id}>
                    <div className="m7-fixture-angles-head">
                      <div>
                        <span className="m7-rank">#{selectedIds.indexOf(fixture.id) + 1}</span>
                        <h3>{fixture.home.short} vs {fixture.away.short}</h3>
                        <p className="muted small">{fixture.date_label} · Round {fixture.round} · {fixture.time_label} · {fixture.home.record} vs {fixture.away.record}</p>
                      </div>
                      <div className="m7-angle-counts">
                        <span><b>{item.evaluated_count}</b> evaluated</span>
                        <span><b>{item.supported_count}</b> supported</span>
                        <span><b>{item.unavailable_count}</b> unavailable</span>
                        {item.suppressed_count > 0 && <span><b>{item.suppressed_count}</b> recent</span>}
                      </div>
                    </div>
                    <div className="m7-angle-grid">
                      <ConceptCard
                        title="Primary angle"
                        role={item.recommended_primary?.id === choice.primary_idea_id ? 'Recommended strongest supported angle' : 'Alternate primary angle'}
                        concept={primaryConcept}
                        fixture={fixture}
                        weekStart={angles.week_start}
                        options={supported}
                        onChange={(ideaId) => updateAngle(fixture.id, 'primary', ideaId)}
                      />
                      {complementaryConcept ? (
                        <ConceptCard
                          title="Complementary analysis"
                          role={item.recommended_complementary?.id === complementaryConcept.id ? item.complementary_role : (complementaryConcept.entity_type === 'player' ? 'Alternate complementary player analysis' : 'Alternate complementary situational analysis')}
                          concept={complementaryConcept}
                          fixture={fixture}
                          weekStart={angles.week_start}
                          options={complementaryOptions}
                          onChange={(ideaId) => updateAngle(fixture.id, 'complementary', ideaId)}
                        />
                      ) : (
                        <div className="m7-concept-card m7-concept-empty">
                          <span className="m7-role-label">Complementary analysis</span>
                          <p className="muted small">No complementary player or situational concept is supported for this matchup. The Draft will keep the strongest primary story only — no unrelated slide is filled in.</p>
                        </div>
                      )}
                    </div>
                    <div className="m7-complementary-controls">
                      <label className="m6-plan-field">
                        <span>Complementary concept (optional)</span>
                        <select value={choice.complementary_idea_id || ''} onChange={(event) => updateAngle(fixture.id, 'complementary', event.target.value ? Number(event.target.value) : null)}>
                          <option value="">None — primary angle only</option>
                          {complementaryOptions.map((option: any) => <option key={option.id} value={option.id}>#{option.id} {option.title} · {option.total}{option.suppressed ? ' · recent' : ''}</option>)}
                        </select>
                      </label>
                      <details className="m7-details m7-all-concepts">
                        <summary>View all 30 evaluated concepts for {fixture.home.short} vs {fixture.away.short}</summary>
                        <div className="m7-all-concepts-grid">
                          {(item.concepts || []).map((concept: any) => (
                            <div className={`m7-concept-row ${concept.supported ? '' : 'off'}`} key={concept.id}>
                              <b>#{concept.id} {concept.title}</b>
                              <span>{concept.supported ? `score ${concept.total} · ${concept.entity_type} · ${concept.chart_type}` : `unavailable: ${concept.blocked_reason}`}</span>
                              {concept.partial && <small>Partial: {concept.partial_warning}</small>}
                              {concept.suppressed && <small>Recent repeat: {concept.suppression_reason}</small>}
                            </div>
                          ))}
                        </div>
                      </details>
                    </div>
                  </article>
                )
              })}
              <section className="m7-generate-panel">
                <div className="m7-panel-head">
                  <div>
                    <h3>Build the Sunday Draft</h3>
                    <p className="muted small">Fixtures remain in your confirmed order. Each selected game keeps its actual teams, date and round; the closing slide carries the discussion question. Quiz angles keep answers hidden until a separate reveal.</p>
                  </div>
                </div>
                <M98FormatChooser series="sunday" value={format} onChange={setFormat} disabled={controller.running} />
                {(format === 'single_reel' || format === 'all') && (
                  <label className="m6-plan-field m98-single-game-select">
                    <span>{format === 'all' && selectedFixtures.length > 1 ? 'Single matchup fixture (used for the connected Post)' : 'Single Matchup Reel fixture'}</span>
                    <select value={singleGameId ?? ''} onChange={(event) => setSingleGameId(Number(event.target.value))} data-testid="m98-single-game-select">
                      {selectedFixtures.map((fx: any) => <option key={fx.id} value={fx.id}>{fx.home.short} vs {fx.away.short} — {fx.date_label} — Round {fx.round}</option>)}
                    </select>
                  </label>
                )}
                {format === 'three_games' && selectedFixtures.length < 3 && (
                  <div className="warning">{selectedFixtures.length === 1 ? 'Only 1 confirmed fixture is selected — the Reel title and kickers will be labelled accurately as "One Game to Watch".' : 'Only 2 confirmed fixtures are selected — the Reel title and kickers will be labelled accurately as "Two Games to Watch".'}</div>
                )}
                {format !== 'carousel' && (
                  format === 'three_games' || (format === 'all' && selectedFixtures.length >= 2) ? (
                    <M98ReelOptions series="sunday" mode="three" fixtureIds={selectedFixtures.map((fx: any) => fx.id)} value={reelSettings} onChange={setReelSettings} disabled={controller.running} />
                  ) : (
                    <M98ReelOptions series="sunday" mode="single" ideaId={singlePrimaryId} fixtureId={singleGameId} value={reelSettings} onChange={setReelSettings} disabled={controller.running} />
                  )
                )}
                <div className="m7-row-actions">
                  <button className="button primary" onClick={generate} disabled={controller.running} data-testid="m98-sun-generate">{controller.running ? 'Generating...' : format === 'single_reel' ? 'Generate Single Matchup Reel' : format === 'three_games' ? 'Generate Three Games to Watch' : format === 'all' ? 'Generate All Formats package' : 'Generate editable Carousel'}</button>
                  {controller.job && !controller.running && (
                    <button className="button" onClick={() => { controller.reset(); load(workbench.publication_sunday, false) }}>Start another preview</button>
                  )}
                  <M7Link href="/projects" className="text-link">My Projects →</M7Link>
                  <M7Link href="/exports" className="text-link">Export Center →</M7Link>
                </div>
                <M7JobPanel controller={controller} title="Sunday Draft generation" />
              </section>
            </section>
          )}
        </>
      )}
    </div>
  )
}
