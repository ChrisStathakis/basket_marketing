import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ConvertToReelModal } from './convert'

/* M6 local UI: Copy studio, export center/packages, project workflow and Athens calendar. */

type Json = Record<string, any>

const M6_API = '/studio-api/v1/m6'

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

function M6Link({ href, className = '', children }: { href: string; className?: string; children: React.ReactNode }) {
  return <a href={href} className={className} onClick={(event) => { event.preventDefault(); go(href) }}>{children}</a>
}

function athensWhen(value: string | null | undefined): string {
  if (!value) return '—'
  try {
    return new Date(value).toLocaleString('en-GB', { timeZone: 'Europe/Athens', day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })
  } catch { return value }
}

// ---------------------------------------------------------------------------
// Copy studio (headline alternatives, captions, hashtags, alt text, review)
// ---------------------------------------------------------------------------

export interface M6CopyDraft {
  captions: { instagram: string; facebook: string }
  copyData: Json
  headlineAlternatives: string[]
}

export function copyDraftFromProject(project: any): M6CopyDraft {
  const copyData = clone(project.copy_data || {})
  if (!copyData.manual) copyData.manual = {}
  if (!copyData.manual.alt_texts) copyData.manual.alt_texts = {}
  if (!copyData.alt_texts) copyData.alt_texts = {}
  const fallback = project.copy_meta?.suggestions || {}
  return {
    captions: {
      instagram: project.captions?.instagram || fallback.captions?.instagram || '',
      facebook: project.captions?.facebook || fallback.captions?.facebook || '',
    },
    copyData,
    headlineAlternatives: clone(project.headline_alternatives || fallback.headline_alternatives || []),
  }
}

function parseHashtags(text: string): string[] {
  const matches = String(text || '').match(/#[A-Za-z0-9_]+/g) || []
  return matches.map((tag) => tag.trim())
}

function mergeGeneratedCopy(value: M6CopyDraft, suggestions: any, overwrite: boolean): M6CopyDraft {
  const manual = value.copyData.manual || {}
  const nextManual: Json = overwrite
    ? { instagram: false, facebook: false, engagement_question: false, hashtags: false, source_attribution: false, alt_texts: {} }
    : { ...manual, alt_texts: { ...(manual.alt_texts || {}) } }
  const captions = { ...value.captions }
  for (const key of ['instagram', 'facebook'] as const) {
    if (overwrite || !manual[key]) captions[key] = suggestions.captions?.[key] || captions[key]
  }
  const copyData = { ...value.copyData }
  for (const key of ['engagement_question', 'source_attribution'] as const) {
    if (overwrite || !manual[key]) copyData[key] = suggestions[key] || copyData[key]
  }
  if (overwrite || !manual.hashtags) {
    copyData.hashtags = suggestions.hashtags || copyData.hashtags || []
    copyData.hashtags_text = suggestions.hashtags_text || (copyData.hashtags || []).join(' ')
  }
  copyData.alt_texts = { ...(copyData.alt_texts || {}) }
  for (const [slideId, alt] of Object.entries(suggestions.alt_texts || {})) {
    if (overwrite || !manual.alt_texts?.[slideId]) {
      copyData.alt_texts[slideId] = alt
      if (nextManual.alt_texts) nextManual.alt_texts[slideId] = false
    }
  }
  copyData.manual = nextManual
  return {
    captions,
    copyData,
    headlineAlternatives: clone(suggestions.headline_alternatives || value.headlineAlternatives),
  }
}

export function CopyStudioPanel({
  projectId,
  kind,
  slides,
  value,
  onChange,
  onApplyHeadline,
  copyMeta,
}: {
  projectId: number
  kind: 'single' | 'carousel'
  slides: Array<{ id: string; index: number; kind: string; headline?: string; locked?: boolean }>
  value: M6CopyDraft
  onChange: (next: M6CopyDraft) => void
  onApplyHeadline?: (text: string) => void
  copyMeta?: any
}) {
  const [busy, setBusy] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [overwrite, setOverwrite] = useState(false)
  const [apiCopy, setApiCopy] = useState<any>(null)
  const [review, setReview] = useState<any>(null)
  const [validation, setValidation] = useState<any>(copyMeta?.validation || null)

  const fetchCopy = useCallback(async (apply: boolean, forceApply = false) => {
    setBusy(apply ? 'generate' : 'review'); setError(''); setMessage('')
    try {
      const payload = await getJSON<any>(`${M6_API}/projects/${projectId}/copy/`)
      setApiCopy(payload)
      setValidation(payload.validation)
      setReview(payload.review)
      if (apply) {
        const next = mergeGeneratedCopy(value, payload.suggestions, forceApply || overwrite)
        onChange(next)
        setMessage('Offline templates applied to the draft. Hand-edited fields were preserved unless overwrite was selected.')
      }
    } catch (exc: any) {
      setError(exc.message || 'Could not generate copy.')
    } finally { setBusy('') }
  }, [projectId, value, overwrite, onChange])

  useEffect(() => { setValidation(copyMeta?.validation || null) }, [copyMeta])

  const updateCaption = (key: 'instagram' | 'facebook', text: string) => {
    const manual = { ...(value.copyData.manual || {}) }
    manual[key] = true
    onChange({ ...value, captions: { ...value.captions, [key]: text }, copyData: { ...value.copyData, manual } })
  }
  const updateField = (key: 'engagement_question' | 'source_attribution', text: string) => {
    const manual = { ...(value.copyData.manual || {}) }
    manual[key] = true
    onChange({ ...value, copyData: { ...value.copyData, [key]: text, manual } })
  }
  const updateHashtags = (text: string) => {
    const manual = { ...(value.copyData.manual || {}) }
    manual.hashtags = true
    const list = parseHashtags(text)
    onChange({ ...value, copyData: { ...value.copyData, hashtags: list, hashtags_text: text, manual } })
  }
  const updateAlt = (slideId: string, text: string) => {
    const manual = { ...(value.copyData.manual || {}) }
    manual.alt_texts = { ...(manual.alt_texts || {}), [slideId]: true }
    const altTexts = { ...(value.copyData.alt_texts || {}), [slideId]: text }
    onChange({ ...value, copyData: { ...value.copyData, alt_texts: altTexts, manual } })
  }

  const stale = apiCopy?.stale ?? copyMeta?.stale ?? false
  const staleReason = apiCopy?.stale_reason ?? copyMeta?.stale_reason ?? ''
  const issues: string[] = validation?.issues || copyMeta?.validation?.issues || []
  const warnings: string[] = copyMeta?.warnings || []
  const manual = value.copyData.manual || {}
  const hashtagsText = value.copyData.hashtags_text || (value.copyData.hashtags || []).join(' ')
  const altTexts = value.copyData.alt_texts || {}
  const altSlides = kind === 'carousel' ? slides : [{ id: 'single', index: 1, kind: 'single', headline: 'Single image' }]

  return (
    <div className="m6-copy-studio">
      <div className="m6-panel-head">
        <div>
          <h3>Copy studio</h3>
          <p>Deterministic offline templates from the frozen evidence and ordered slides. Hand edits are tracked per field; no external AI or data transmission is used.</p>
        </div>
        <label className="m6-inline-check"><input type="checkbox" checked={overwrite} onChange={(event) => setOverwrite(event.target.checked)} /> Overwrite hand-edited fields</label>
      </div>
      {message && <div className="warning m3-success">{message}</div>}
      {error && <div className="warning error">{error}</div>}
      {issues.length > 0 && <div className="warning-stack">{issues.map((issue) => <div className="warning" key={issue}>{issue}</div>)}</div>}
      {issues.length === 0 && warnings.length > 0 && <div className="warning-stack">{warnings.map((warning) => <div className="warning" key={warning}>{warning}</div>)}</div>}
      {(stale || staleReason) && (
        <div className="warning m6-stale-box">
          <b>Stale copy review:</b> {staleReason || 'Evidence or slide order changed after this copy was generated.'}
          <div className="m6-row-actions">
            <button className="button" onClick={() => fetchCopy(false)} disabled={!!busy}>{busy === 'review' ? 'Loading…' : 'Review stale changes'}</button>
            <button className="button" onClick={() => fetchCopy(true, true)} disabled={!!busy}>{busy === 'generate' ? 'Applying…' : 'Apply suggested changes'}</button>
          </div>
        </div>
      )}
      <div className="m6-copy-toolbar">
        <button className="button primary" onClick={() => fetchCopy(true)} disabled={!!busy}>{busy === 'generate' ? 'Generating…' : 'Refresh offline copy'}</button>
        <button className="button" onClick={() => fetchCopy(false)} disabled={!!busy}>{busy === 'review' ? 'Loading…' : 'Open preview / validation'}</button>
        <span className="muted small">Offline deterministic fallback · external provider disabled</span>
      </div>
      {review && (
        <div className="m6-review-box">
          <b>Suggested copy review</b>
          <span className="muted small">Changed fields: {(review.changed_fields || []).length ? review.changed_fields.join(', ') : 'none'}</span>
          {(review.changed_fields || []).slice(0, 8).map((field: string) => (
            <div className="m6-review-row" key={field}>
              <b>{field}</b>
              <span>Current: {String((review.current as any)?.[field] ?? value.copyData?.[field] ?? '').slice(0, 180) || '—'}</span>
              <span>Suggested: {String((review.suggested as any)?.[field] ?? apiCopy?.suggestions?.[field] ?? '').slice(0, 220) || '—'}</span>
            </div>
          ))}
        </div>
      )}

      <div className="m6-copy-section">
        <h4>Alternative headlines <span className="muted small">three evidence-backed options</span></h4>
        <div className="m6-alt-list">
          {(value.headlineAlternatives || []).map((headline, index) => (
            <div className="m6-alt-row" key={`${index}-${headline}`}>
              <span className="m6-alt-num">{String(index + 1).padStart(2, '0')}</span>
              <b>{headline}</b>
              {onApplyHeadline && <button className="button small" onClick={() => onApplyHeadline(headline)}>Use headline</button>}
            </div>
          ))}
          {(value.headlineAlternatives || []).length === 0 && <span className="muted small">Refresh offline copy to generate three alternatives.</span>}
        </div>
      </div>

      <div className="m6-copy-section">
        <h4>Captions <span className="muted small">short Instagram / longer Facebook</span></h4>
        {(['instagram', 'facebook'] as const).map((key) => (
          <label className="m5-field" key={key}>
            <span>{key === 'instagram' ? 'Instagram caption (short)' : 'Facebook caption (long)'}{manual[key] && <em className="m3-custom-badge">Hand-edited</em>}</span>
            <textarea rows={key === 'instagram' ? 7 : 11} value={value.captions[key] || ''} maxLength={key === 'instagram' ? 2200 : 5000} onChange={(event) => updateCaption(key, event.target.value)} />
            <small>{(value.captions[key] || '').length}/{key === 'instagram' ? 2200 : 5000}</small>
          </label>
        ))}
      </div>

      <div className="m6-copy-section">
        <h4>Engagement question &amp; hashtags</h4>
        <label className="m5-field">
          <span>Specific engagement question {manual.engagement_question && <em className="m3-custom-badge">Hand-edited</em>}</span>
          <input value={value.copyData.engagement_question || ''} maxLength={300} onChange={(event) => updateField('engagement_question', event.target.value)} />
        </label>
        <label className="m5-field">
          <span>Hashtags {manual.hashtags && <em className="m3-custom-badge">Hand-edited</em>}</span>
          <textarea rows={2} value={hashtagsText} onChange={(event) => updateHashtags(event.target.value)} />
          <small>Relevant hashtags only; quiz hashtags never include the hidden answer.</small>
        </label>
        <label className="m5-field">
          <span>Source attribution {manual.source_attribution && <em className="m3-custom-badge">Hand-edited</em>}</span>
          <input value={value.copyData.source_attribution || ''} maxLength={300} onChange={(event) => updateField('source_attribution', event.target.value)} />
        </label>
      </div>

      <div className="m6-copy-section">
        <h4>Per-slide alt text <span className="muted small">quiz answer appears only on the answer slide</span></h4>
        {altSlides.map((slide) => (
          <label className="m5-field" key={slide.id}>
            <span>{kind === 'carousel' ? `Slide ${String(slide.index).padStart(2, '0')} · ${slide.kind}` : 'Single graphic'} {slide.headline ? `· ${slide.headline}` : ''}{manual.alt_texts?.[slide.id] && <em className="m3-custom-badge">Hand-edited</em>}</span>
            <textarea rows={2} value={altTexts[slide.id] || ''} maxLength={500} onChange={(event) => updateAlt(slide.id, event.target.value)} />
          </label>
        ))}
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Project status / plan bar
// ---------------------------------------------------------------------------

const M6_STATUSES = [
  ['draft', 'Draft'], ['in_review', 'In Review'], ['ready', 'Ready'],
  ['exported', 'Exported'], ['published', 'Published'], ['archived', 'Archived'],
] as const

export function M6PlanBar({ project, onUpdated, showLinks = true }: { project: any; onUpdated: (project: any) => void; showLinks?: boolean }) {
  const [busy, setBusy] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [conflicts, setConflicts] = useState<any[]>([])
  const updateStatus = async (status: string) => {
    setBusy('status'); setError(''); setMessage('')
    const result = await postRaw(`${M6_API}/projects/${project.id}/status/`, { status })
    if (!result.ok) { setError(result.data?.error || 'Status update failed.'); setBusy(''); return }
    setMessage(`Status set to ${result.data.project.status_label}.`)
    setBusy(''); onUpdated(result.data.project)
  }
  const updateSchedule = async (planned_date: string | null) => {
    setBusy('schedule'); setError(''); setMessage('')
    const result = await postRaw(`${M6_API}/projects/${project.id}/schedule/`, { planned_date })
    if (!result.ok) { setError(result.data?.error || 'Schedule update failed.'); setBusy(''); return }
    setConflicts(result.data.conflicts || [])
    setMessage(planned_date ? `Planned for ${planned_date} (Europe/Athens).` : 'Removed from the calendar.')
    setBusy(''); onUpdated(result.data.project)
  }
  const archive = async (restore: boolean) => {
    setBusy('archive'); setError(''); setMessage('')
    const result = await postRaw(`${M6_API}/projects/${project.id}/${restore ? 'restore' : 'archive'}/`)
    if (!result.ok) { setError(result.data?.error || 'Archive action failed.'); setBusy(''); return }
    setMessage(restore ? 'Project restored.' : 'Project archived (reversible).')
    setBusy(''); onUpdated(result.data.project)
  }
  const archived = project.status === 'archived'
  return (
    <div className="m6-plan-bar">
      <div className="m6-plan-fields">
        <label className="m6-plan-field"><span>Status</span>
          <select value={project.status} disabled={!!busy} onChange={(event) => updateStatus(event.target.value)}>
            {M6_STATUSES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <label className="m6-plan-field"><span>Planned date (Athens)</span>
          <input type="date" value={project.planned_date || ''} disabled={!!busy || archived} onChange={(event) => updateSchedule(event.target.value || null)} />
        </label>
        <button className="button" onClick={() => updateSchedule(null)} disabled={!!busy || archived || !project.planned_date}>Unschedule</button>
        <button className="button" onClick={() => archive(!archived)} disabled={!!busy}>{archived ? 'Restore' : 'Archive'}</button>
        {showLinks && <M6Link href="/calendar" className="text-link">Content calendar →</M6Link>}
        {showLinks && <M6Link href={`/exports?project_id=${project.id}`} className="text-link">Export history →</M6Link>}
      </div>
      {message && <div className="warning m3-success">{message}</div>}
      {error && <div className="warning error">{error}</div>}
      {conflicts.length > 0 && <div className="warning-stack">{conflicts.map((row) => <div className="warning" key={row.key}><b>{row.title}:</b> {row.message}</div>)}</div>}
      {archived && <div className="warning">This project is archived. Restore it to schedule or edit its calendar slot.</div>}
    </div>
  )
}

// ---------------------------------------------------------------------------
// Export center panel (editor) and history page
// ---------------------------------------------------------------------------

function FormatFrame({ html, width, height, maxWidth = '100%' }: { html: string; width: number; height: number; maxWidth?: string }) {
  const hostRef = useRef<HTMLDivElement>(null)
  const [scale, setScale] = useState(0.3)
  useEffect(() => {
    const host = hostRef.current
    if (!host) return
    const update = () => setScale(Math.max(0.05, host.clientWidth / width))
    update()
    const observer = new ResizeObserver(update)
    observer.observe(host)
    return () => observer.disconnect()
  }, [width])
  return (
    <div className="m6-format-frame" ref={hostRef} style={{ width: maxWidth, height: `${Math.round(height * scale)}px` }}>
      {html ? <iframe title="M6 format preview" srcDoc={html} style={{ width: `${width}px`, height: `${height}px`, transform: `scale(${scale})`, transformOrigin: 'top left' }} /> : <div className="m6-frame-empty">No preview yet.</div>}
    </div>
  )
}

const FORMAT_OPTIONS = [
  ['native', 'Native 1080×1350', 1080, 1350],
  ['square', 'Square 1080×1080', 1080, 1080],
  ['story', 'Story 1080×1920', 1080, 1920],
] as const

export function M6ExportPanel({
  project,
  savePayload,
  previewPayload,
  onProjectChanged,
}: {
  project: any
  savePayload?: () => any
  previewPayload?: () => any
  onProjectChanged?: () => void
}) {
  const [format, setFormat] = useState<'native' | 'square' | 'story'>('native')
  const [includeCsv, setIncludeCsv] = useState(false)
  const [previews, setPreviews] = useState<any[]>([])
  const [previewBusy, setPreviewBusy] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [progress, setProgress] = useState(0)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [versions, setVersions] = useState<any[]>(project.export_versions || [])
  const [busyVersion, setBusyVersion] = useState('')

  const loadVersions = useCallback(async () => {
    try {
      const payload = await getJSON<any>(`${M6_API}/exports/?project_id=${project.id}`)
      setVersions(payload.results || [])
    } catch { /* keep current */ }
  }, [project.id])

  useEffect(() => { loadVersions() }, [loadVersions])

  const renderPreview = async (targetFormat = format) => {
    setPreviewBusy(true); setError(''); setMessage('')
    try {
      const extra = previewPayload ? previewPayload() : {}
      const response = await postRaw(`${M6_API}/projects/${project.id}/preview/`, { format: targetFormat, ...extra })
      if (!response.ok) throw new Error(response.data?.error || 'Preview failed.')
      setPreviews(response.data.previews || [])
    } catch (exc: any) { setError(exc.message || 'Preview failed.') }
    finally { setPreviewBusy(false) }
  }

  const runExport = async () => {
    setExporting(true); setError(''); setMessage(''); setProgress(3)
    const timer = window.setInterval(() => {
      setProgress((value) => Math.min(92, value + 4))
      loadVersions().catch(() => {})
    }, 600)
    try {
      const payload: Json = { format, include_evidence_csv: includeCsv }
      if (savePayload) payload.save_payload = savePayload()
      const result = await postRaw(`${M6_API}/projects/${project.id}/export/`, payload)
      if (!result.ok) {
        setError(result.data?.error || result.data?.version?.error || 'Export failed.')
        await loadVersions()
        if (onProjectChanged) onProjectChanged()
        return
      }
      setProgress(100)
      const version = result.data.version
      setMessage(`Export ${version.sequence_id} completed: ${version.slide_count} slide(s) at ${version.width}×${version.height}, ${version.file_count} archive files verified.`)
      await loadVersions()
      if (onProjectChanged) onProjectChanged()
    } catch (exc: any) {
      setError(exc.message || 'Export failed.')
    } finally {
      window.clearInterval(timer); setExporting(false)
    }
  }

  const retryVersion = async (versionId: number) => {
    setBusyVersion(`retry-${versionId}`); setError(''); setMessage('')
    const result = await postRaw(`${M6_API}/exports/${versionId}/retry/`, {})
    if (!result.ok) setError(result.data?.error || result.data?.version?.error || 'Retry failed.')
    else setMessage(`Safe retry created ${result.data.version.sequence_id}.`)
    await loadVersions(); setBusyVersion(''); if (onProjectChanged) onProjectChanged()
  }

  return (
    <div className="m6-export-panel">
      <div className="m6-panel-head">
        <div>
          <h3>Export center</h3>
          <p>Responsive compositions at native, square and story sizes. Exports validate fonts/assets, clipping, dimensions, slide order and ZIP contents; every run creates a unique version.</p>
        </div>
      </div>
      <div className="m6-export-controls">
        <label className="m6-plan-field"><span>Layout format</span>
          <select value={format} onChange={(event) => { setFormat(event.target.value as any); setPreviews([]) }} disabled={exporting}>
            {FORMAT_OPTIONS.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </select>
        </label>
        <label className="m6-inline-check"><input type="checkbox" checked={includeCsv} onChange={(event) => setIncludeCsv(event.target.checked)} disabled={exporting} /> Include optional evidence.csv</label>
        <button className="button" onClick={() => renderPreview(format)} disabled={previewBusy || exporting}>{previewBusy ? 'Rendering…' : `Preview ${format}`}</button>
        <button className="button primary" onClick={runExport} disabled={exporting}>{exporting ? 'Exporting…' : 'Export package (PNG + ZIP)'}</button>
      </div>
      {exporting && <div className="m6-progress"><div className="m6-progress-bar"><i style={{ width: `${progress}%` }} /></div><span>Rendering, validating and packaging… {progress}%</span></div>}
      {message && <div className="warning m3-success">{message}</div>}
      {error && <div className="warning error">{error}</div>}
      {previews.length > 0 && (
        <div className="m6-preview-grid">
          {previews.map((row: any) => {
            const spec = FORMAT_OPTIONS.find((item) => item[0] === format) || FORMAT_OPTIONS[0]
            return (
              <figure className="m6-preview-card" key={row.id || row.index}>
                <FormatFrame html={row.html || ''} width={spec[2]} height={spec[3]} />
                <figcaption>Slide {String(row.index || 1).padStart(2, '0')} · {row.kind} · {row.headline || ''}</figcaption>
              </figure>
            )
          })}
        </div>
      )}
      <div className="m6-version-list">
        <div className="m6-section-head"><h4>Export history</h4><M6Link href="/exports" className="text-link">Open Export Center →</M6Link></div>
        {versions.length === 0 ? <div className="muted small">No M6 export packages for this project yet.</div> : versions.map((version) => (
          <div className="m6-version-row" key={version.id}>
            <div className="m6-version-main">
              <div className="m6-version-top"><b>{version.format_label || version.format}</b><span className={`m6-status-pill ${version.status}`}>{version.status_label || version.status}</span></div>
              <span>{version.sequence_id} · {version.slide_count} slide(s) · {version.width}×{version.height} · {athensWhen(version.created_at)}</span>
              {version.status === 'failed' && <small className="m6-error-text">{version.error || 'Export failed.'}</small>}
              {(version.progress < 100 && version.status === 'running') && <div className="m6-progress-bar"><i style={{ width: `${version.progress}%` }} /></div>}
              {version.slides?.length > 0 && (
                <div className="m6-slide-links">
                  {version.slides.map((slide: any) => <a key={slide.index} href={slide.url} target="_blank" rel="noreferrer">PNG {String(slide.index).padStart(2, '0')}</a>)}
                </div>
              )}
            </div>
            <div className="m6-row-actions">
              {version.download_url && <a className="button primary" href={version.download_url}>Download ZIP</a>}
              {version.status === 'failed' && <button className="button" onClick={() => retryVersion(version.id)} disabled={busyVersion === `retry-${version.id}`}>{busyVersion === `retry-${version.id}` ? 'Retrying…' : 'Safe retry'}</button>}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

export function M6ExportHistoryPanel() {
  const [versions, setVersions] = useState<any[]>([])
  const [formats, setFormats] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [filters, setFilters] = useState({ series: '', format: '', status: '', project_id: '' })
  const load = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const params = new URLSearchParams()
      if (filters.series) params.set('series', filters.series)
      if (filters.format) params.set('format', filters.format)
      if (filters.status) params.set('status', filters.status)
      if (filters.project_id) params.set('project_id', filters.project_id)
      const payload = await getJSON<any>(`${M6_API}/exports/?${params.toString()}`)
      setVersions(payload.results || [])
      setFormats(payload.formats || [])
    } catch (exc: any) { setError(exc.message || 'Could not load export history.') }
    finally { setLoading(false) }
  }, [filters])
  useEffect(() => { load() }, [load])
  const retry = async (id: number) => {
    setError('')
    const result = await postRaw(`${M6_API}/exports/${id}/retry/`, {})
    if (!result.ok) setError(result.data?.error || result.data?.version?.error || 'Retry failed.')
    await load()
  }
  const queryProject = typeof window !== 'undefined' ? new URLSearchParams(window.location.search).get('project_id') || '' : ''
  useEffect(() => { if (queryProject) setFilters((current) => ({ ...current, project_id: queryProject })) }, [queryProject])
  return (
    <div className="panel m6-export-center">
      <div className="panel-head"><h2>M6 Export Center &amp; history</h2><span>{versions.length} export version{versions.length === 1 ? '' : 's'}</span></div>
      <div className="m6-filter-row">
        <label className="m6-plan-field"><span>Project ID</span><input value={filters.project_id} onChange={(event) => setFilters({ ...filters, project_id: event.target.value })} placeholder="Any" /></label>
        <label className="m6-plan-field"><span>Series</span><select value={filters.series} onChange={(event) => setFilters({ ...filters, series: event.target.value })}><option value="">All</option><option value="wednesday">Wednesday</option><option value="sunday">Sunday</option></select></label>
        <label className="m6-plan-field"><span>Format</span><select value={filters.format} onChange={(event) => setFilters({ ...filters, format: event.target.value })}><option value="">All</option>{(formats.length ? formats : FORMAT_OPTIONS.map(([key, label]) => ({ key, label }))).map((row: any) => <option key={row.key} value={row.key}>{row.label}</option>)}</select></label>
        <label className="m6-plan-field"><span>Status</span><select value={filters.status} onChange={(event) => setFilters({ ...filters, status: event.target.value })}><option value="">All</option><option value="completed">Completed</option><option value="failed">Failed</option><option value="running">Running</option></select></label>
      </div>
      {error && <div className="warning error">{error}</div>}
      {loading ? <div className="muted small">Loading export versions…</div> : versions.length === 0 ? <div className="state-card">No M6 export packages yet. Open a project and use its Export tab to preview and package slides.</div> : (
        <div className="m6-export-history">
          {versions.map((version) => (
            <article className="m6-export-card" key={version.id}>
              <div className="m6-export-thumb">
                {version.slides?.[0]?.url ? <img src={version.slides[0].url} alt={`${version.project_name} slide 1 preview`} /> : <div className="m6-thumb-placeholder">{version.status === 'failed' ? 'Failed' : 'Pending'}</div>}
              </div>
              <div className="m6-export-body">
                <div className="m6-version-top"><b>{version.project_name}</b><span className={`m6-status-pill ${version.status}`}>{version.status_label || version.status}</span></div>
                <span className="muted small">{version.sequence_id} · {version.format_label} · {version.slide_count} slide(s) · {version.width}×{version.height} · {athensWhen(version.created_at)}</span>
                {version.snapshot_id && <small>Snapshot #{version.snapshot_id} · revision #{version.source_revision_id ?? '—'} · {version.file_count} file(s)</small>}
                {version.status === 'failed' && <div className="warning error">{version.error || 'Export failed.'}</div>}
                {version.status === 'running' && <div className="m6-progress-bar"><i style={{ width: `${version.progress}%` }} /></div>}
                {version.stale_warning && <div className="warning">{version.stale_warning}</div>}
                {version.slides?.length > 0 && <div className="m6-slide-links">{version.slides.map((slide: any) => <a key={slide.index} href={slide.url} target="_blank" rel="noreferrer">PNG {String(slide.index).padStart(2, '0')}</a>)}</div>}
                <div className="m6-row-actions">
                  {version.download_url && <a className="button primary" href={version.download_url}>Re-download ZIP</a>}
                  {version.slides?.[0]?.url && version.slide_count === 1 && <a className="button" href={version.slides[0].url} target="_blank" rel="noreferrer">Open single PNG</a>}
                  <M6Link href={`/projects/${version.project_id}`} className="button">Open project</M6Link>
                  {version.status === 'failed' && <button className="button" onClick={() => retry(version.id)}>Safe retry</button>}
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------
// Projects page (search, filters, duplicate, archive/restore)
// ---------------------------------------------------------------------------

export function M6ProjectsPage() {
  const initialFilters = (() => {
    const sp = typeof window !== 'undefined' ? new URLSearchParams(window.location.search) : null
    return {
      q: sp?.get('q') || '', series: sp?.get('series') || '', kind: sp?.get('kind') || '',
      status: sp?.get('status') || '', archived: sp?.get('archived') || 'active',
      planned: sp?.get('planned') || '', sort: sp?.get('sort') || 'updated_desc',
    }
  })
  const [filters, setFilters] = useState(initialFilters)
  const [payload, setPayload] = useState<any>({ results: [], count: 0 })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState('')
  const [history, setHistory] = useState<any>(null)
  const [convertProject, setConvertProject] = useState<any | null>(null)
  const openHistory = async (project: any) => {
    setBusy(`hist-${project.id}`); setError('')
    try {
      const data = await getJSON<any>(`${M6_API}/projects/${project.id}/history/`)
      setHistory(data)
    } catch (exc: any) { setError(exc.message || 'Could not load project history.') }
    finally { setBusy('') }
  }
  const load = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const params = new URLSearchParams()
      Object.entries(filters).forEach(([key, value]) => { if (value) params.set(key, value) })
      const data = await getJSON<any>(`${M6_API}/projects/?${params.toString()}`)
      setPayload(data)
    } catch (exc: any) { setError(exc.message || 'Could not load projects.') }
    finally { setLoading(false) }
  }, [filters])
  useEffect(() => { const timer = window.setTimeout(load, 180); return () => window.clearTimeout(timer) }, [load])
  const duplicate = async (project: any) => {
    setBusy(`dup-${project.id}`); setMessage(''); setError('')
    const result = await postRaw(`${M6_API}/projects/${project.id}/duplicate/`, {})
    if (!result.ok) setError(result.data?.error || 'Duplicate failed.')
    else setMessage(`Duplicated as “${result.data.project.name}”.`)
    setBusy('')
    if (result.ok) await load()
  }
  const archive = async (project: any, restore: boolean) => {
    setBusy(`arch-${project.id}`); setMessage(''); setError('')
    const result = await postRaw(`${M6_API}/projects/${project.id}/${restore ? 'restore' : 'archive'}/`, {})
    if (!result.ok) setError(result.data?.error || 'Archive action failed.')
    else setMessage(restore ? `Restored ${project.name}.` : `Archived ${project.name}.`)
    setBusy('')
    if (result.ok) await load()
  }
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">My Projects · History &amp; workflow</div>
          <h1>{payload.count ? `${payload.count} project${payload.count === 1 ? '' : 's'} in view.` : 'No projects in this view.'}</h1>
          <p>Search and filter snapshot-bound projects, inspect status/plan/export history, duplicate, and archive reversibly. Archived projects stay recoverable.</p>
        </div>
        <div className="action-row"><M6Link href="/create" className="button primary">Create content</M6Link><M6Link href="/calendar" className="button">Content calendar</M6Link><M6Link href="/exports" className="button">Export Center</M6Link></div>
      </div>
      <div className="m6-filter-panel">
        <label className="m6-plan-field m6-search"><span>Search projects, ideas, teams, players, matchups, findings</span><input value={filters.q} onChange={(event) => setFilters({ ...filters, q: event.target.value })} placeholder="Search…" /></label>
        <label className="m6-plan-field"><span>Series</span><select value={filters.series} onChange={(event) => setFilters({ ...filters, series: event.target.value })}><option value="">All</option><option value="wednesday">Wednesday</option><option value="sunday">Sunday</option></select></label>
        <label className="m6-plan-field"><span>Kind</span><select value={filters.kind} onChange={(event) => setFilters({ ...filters, kind: event.target.value })}><option value="">All</option><option value="carousel">Carousel</option><option value="single">Single</option></select></label>
        <label className="m6-plan-field"><span>Status</span><select value={filters.status} onChange={(event) => setFilters({ ...filters, status: event.target.value })}><option value="">All</option>{M6_STATUSES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
        <label className="m6-plan-field"><span>Archive</span><select value={filters.archived} onChange={(event) => setFilters({ ...filters, archived: event.target.value })}><option value="active">Active</option><option value="archived">Archived</option><option value="all">All</option></select></label>
        <label className="m6-plan-field"><span>Plan</span><select value={filters.planned} onChange={(event) => setFilters({ ...filters, planned: event.target.value })}><option value="">Any</option><option value="scheduled">Scheduled</option><option value="unscheduled">Unscheduled</option></select></label>
        <label className="m6-plan-field"><span>Sort</span><select value={filters.sort} onChange={(event) => setFilters({ ...filters, sort: event.target.value })}><option value="updated_desc">Recently updated</option><option value="updated_asc">Oldest updated</option><option value="name">Name</option><option value="planned_asc">Planned date</option></select></label>
      </div>
      {message && <div className="warning m3-success">{message}</div>}
      {error && <div className="warning error">{error}</div>}
      {history && (
        <div className="m6-history-panel">
          <div className="m6-section-head">
            <h4>Project &amp; export history · {history.project?.name}</h4>
            <button className="button small" onClick={() => setHistory(null)}>Close history</button>
          </div>
          <div className="m6-timeline">
            {(history.timeline || []).map((row: any) => (
              <div className={`m6-timeline-row ${row.kind}`} key={row.id}>
                <span className={`m6-status-pill ${row.kind === 'export' ? (row.status || 'completed') : row.event}`}>{row.label}</span>
                <div><b>{row.note || row.event}</b><small>{athensWhen(row.created_at)}{row.kind === 'export' ? ` · export #${row.export_id}` : row.revision_id ? ` · revision #${row.revision_id}` : ''}</small></div>
                {row.zip_url && <a className="button small" href={row.zip_url}>ZIP</a>}
              </div>
            ))}
          </div>
          <div className="m6-history-links"><M6Link href={`/projects/${history.project?.id}`} className="text-link">Open editor →</M6Link><M6Link href={`/exports?project_id=${history.project?.id}`} className="text-link">Open export history →</M6Link></div>
        </div>
      )}
      {loading ? <div className="muted small">Loading projects…</div> : payload.results.length === 0 ? <div className="state-card"><strong>No projects match these filters.</strong><p>Adjust the search/archive filters or create new content.</p></div> : (
        <div className="m3-project-grid m6-project-grid">
          {payload.results.map((project: any) => (
            <article className={`m3-project-card m6-project-card ${project.series}`} key={project.id}>
              <div className="m3-project-top">
                <span className={`m3-series-badge ${project.series}`}>{project.series === 'wednesday' ? 'Wednesday' : 'Sunday'}</span>
                <span className={`m6-status-pill ${project.status}`}>{project.status_label}</span>
                {project.kind === 'carousel' && <span className="m5-kind-pill">{project.slide_count} slides</span>}
                {project.claims_stale && <span className="m3-stale-pill">Stale copy warning</span>}
              </div>
              <M6Link href={`/projects/${project.id}`} className="m3-project-card-link">
                <h2>{project.name}</h2>
                <p className="m3-project-headline">{project.headline}</p>
              </M6Link>
              <div className="m3-project-meta">
                <span>{project.template_name}{project.idea_title ? ` · ${project.idea_title}` : ''}</span>
                <span>Snapshot #{project.snapshot_id ?? '—'} · planned {project.planned_date || 'unscheduled'}</span>
                <span>{project.export_version_count} M6 export{project.export_version_count === 1 ? '' : 's'} · {project.revision_count} revision(s) · updated {athensWhen(project.updated_at)}</span>
                {project.players?.length > 0 && <span>Players: {project.players.slice(0, 3).join(', ')}</span>}
                {project.matchups?.length > 0 && <span>Matchups: {project.matchups.slice(0, 2).join(' · ')}</span>}
                {project.copy_warnings?.length > 0 && <span className="m6-warning-text">{project.copy_warnings[0]}</span>}
              </div>
              <div className="m6-row-actions">
                <M6Link href={`/projects/${project.id}`} className="button">Open editor</M6Link>
                <button className="button primary" onClick={() => setConvertProject(project)} data-testid={`convert-to-reel-${project.id}`}>Convert to Reel</button>
                {!project.is_archived && <M6Link href={`/calendar?date=${project.planned_date || ''}`} className="button">Calendar</M6Link>}
                <button className="button" onClick={() => openHistory(project)} disabled={busy === `hist-${project.id}`}>{busy === `hist-${project.id}` ? 'Loading…' : 'History'}</button>
                <button className="button" onClick={() => duplicate(project)} disabled={busy === `dup-${project.id}`}>{busy === `dup-${project.id}` ? 'Duplicating…' : 'Duplicate'}</button>
                <button className="button" onClick={() => archive(project, project.is_archived)} disabled={busy === `arch-${project.id}`}>{project.is_archived ? 'Restore' : 'Archive'}</button>
              </div>
            </article>
          ))}
        </div>
      )}
      {convertProject && <ConvertToReelModal projectId={convertProject.id} projectName={convertProject.name} projectKind={convertProject.kind} onClose={() => setConvertProject(null)} />}
    </>
  )
}

// ---------------------------------------------------------------------------
// Content calendar (Athens week/month)
// ---------------------------------------------------------------------------

function UnscheduledCard({ project, onSchedule }: { project: any; onSchedule: (projectId: number, planned: string | null) => Promise<void> }) {
  const [planned, setPlanned] = useState('')
  const [busy, setBusy] = useState(false)
  return (
    <div className="m6-unscheduled-card" draggable onDragStart={(event) => { event.dataTransfer.setData('text/plain', String(project.id)); event.dataTransfer.effectAllowed = 'move' }}>
      <div className="m6-cal-project-top"><span className={`m5-chip ${project.series}`}>{project.series === 'wednesday' ? 'Wed' : 'Sun'}</span><span className={`m6-status-pill ${project.status}`}>{project.status_label}</span></div>
      <M6Link href={`/projects/${project.id}`} className="m6-cal-project-title">{project.name}</M6Link>
      <div className="m6-cal-assign-row">
        <input type="date" value={planned} onChange={(event) => setPlanned(event.target.value)} aria-label={`Plan date for ${project.name}`} />
        <button className="button small" disabled={!planned || busy} onClick={async () => { setBusy(true); await onSchedule(project.id, planned); setBusy(false) }}>{busy ? 'Saving…' : 'Assign'}</button>
      </div>
    </div>
  )
}

export function M6CalendarPage() {
  const initialDate = typeof window !== 'undefined' ? new URLSearchParams(window.location.search).get('date') || '' : ''
  const [view, setView] = useState<'week' | 'month'>('week')
  const [anchor, setAnchor] = useState(initialDate)
  const [series, setSeries] = useState('')
  const [payload, setPayload] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState('')
  const [dragOver, setDragOver] = useState('')

  const load = useCallback(async (nextView = view, nextAnchor = anchor, nextSeries = series) => {
    setLoading(true); setError('')
    try {
      const params = new URLSearchParams({ view: nextView })
      if (nextAnchor) params.set('date', nextAnchor)
      if (nextSeries) params.set('series', nextSeries)
      const data = await getJSON<any>(`${M6_API}/calendar/?${params.toString()}`)
      setPayload(data)
      if (!nextAnchor) setAnchor(data.anchor_date)
    } catch (exc: any) { setError(exc.message || 'Could not load calendar.') }
    finally { setLoading(false) }
  }, [view, anchor, series])
  useEffect(() => { load() }, [view, anchor, series]) // eslint-disable-line react-hooks/exhaustive-deps

  const schedule = async (projectId: number, planned: string | null) => {
    setBusy(`schedule-${projectId}`); setError(''); setMessage('')
    const result = await postRaw(`${M6_API}/projects/${projectId}/schedule/`, { planned_date: planned })
    if (!result.ok) setError(result.data?.error || 'Could not move project.')
    else {
      setMessage(planned ? `Scheduled project #${projectId} for ${planned} (Europe/Athens).` : `Removed project #${projectId} from the calendar.`)
      const conflicts = result.data.conflicts || []
      if (conflicts.length) setMessage((current) => `${current} ${conflicts.length} conflict warning(s) need review.`)
      await load(view, payload?.anchor_date || anchor, series)
    }
    setBusy('')
  }
  const dismiss = async (key: string) => {
    setError('')
    const result = await postRaw(`${M6_API}/conflicts/dismiss/`, { key })
    if (!result.ok) setError(result.data?.error || 'Could not dismiss warning.')
    await load(view, payload?.anchor_date || anchor, series)
  }
  const unschedule = async (project: any) => { await schedule(project.id, null) }

  const days = payload?.days || []
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">Content Calendar · Europe/Athens</div>
          <h1>{payload?.label || 'Plan Wednesday & Sunday slots.'}</h1>
          <p>Local manual scheduling in Athens local time. Wednesday slots are orange, Sunday slots blue/turquoise. Drag projects onto days or assign a date; nothing is posted externally.</p>
        </div>
        <div className="action-row"><M6Link href="/projects" className="button">My Projects</M6Link><M6Link href="/exports" className="button">Export Center</M6Link></div>
      </div>
      <div className="m6-calendar-toolbar">
        <div className="m3-device-toggle">
          <button className={view === 'week' ? 'active' : ''} onClick={() => setView('week')}>Week</button>
          <button className={view === 'month' ? 'active' : ''} onClick={() => setView('month')}>Month</button>
        </div>
        <button className="button" onClick={() => setAnchor(payload?.prev_date || '')} disabled={!payload}>← Previous</button>
        <button className="button" onClick={() => { setAnchor(payload?.today || ''); load(view, payload?.today || '', series) }} disabled={!payload}>Today</button>
        <button className="button" onClick={() => setAnchor(payload?.next_date || '')} disabled={!payload}>Next →</button>
        <label className="m6-plan-field"><span>Series view</span><select value={series} onChange={(event) => setSeries(event.target.value)}><option value="">Both</option><option value="wednesday">Wednesday</option><option value="sunday">Sunday</option></select></label>
        <span className="muted small">Today {payload?.today || '—'} · {payload?.timezone || 'Europe/Athens'}</span>
      </div>
      {message && <div className="warning m3-success">{message}</div>}
      {error && <div className="warning error">{error}</div>}
      {loading && !payload ? <div className="muted small">Loading calendar…</div> : payload && (
        <>
          <div className={`m6-calendar-grid m6-calendar-${view}`}>
            {['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((label) => <div className="m6-cal-weekday" key={label}>{label}</div>)}
            {days.map((day: any) => (
              <div
                key={day.date}
                className={`m6-cal-day ${day.series_slot ? `slot-${day.series_slot}` : ''} ${day.is_today ? 'today' : ''} ${day.in_month === false ? 'out-month' : ''} ${dragOver === day.date ? 'drag-over' : ''}`}
                onDragOver={(event) => { event.preventDefault(); setDragOver(day.date) }}
                onDragLeave={() => setDragOver('')}
                onDrop={async (event) => {
                  event.preventDefault(); setDragOver('')
                  const raw = event.dataTransfer.getData('text/plain')
                  const projectId = Number(raw)
                  if (projectId) await schedule(projectId, day.date)
                }}
              >
                <div className="m6-cal-day-head">
                  <span className="m6-cal-date">{day.day}<small>{day.weekday_short}</small></span>
                  {day.slot_label && <span className={`m6-cal-slot-label ${day.series_slot}`}>{day.series_slot === 'wednesday' ? 'Stat Drop' : 'Matchup Watch'}</span>}
                  {day.duplicate_assignment && <span className="m6-conflict-pill">Duplicate</span>}
                </div>
                <div className="m6-cal-day-projects">
                  {day.projects.map((project: any) => (
                    <div
                      className={`m6-cal-project ${project.series}`}
                      key={project.id}
                      draggable
                      onDragStart={(event) => { event.dataTransfer.setData('text/plain', String(project.id)); event.dataTransfer.effectAllowed = 'move' }}
                    >
                      <div className="m6-cal-project-top"><span className={`m5-chip ${project.series}`}>{project.series === 'wednesday' ? 'Wed' : 'Sun'}</span><span className={`m6-status-pill ${project.status}`}>{project.status_label}</span></div>
                      <M6Link href={`/projects/${project.id}`} className="m6-cal-project-title">{project.name}</M6Link>
                      <div className="m6-cal-project-actions"><button className="m6-mini-button" onClick={() => unschedule(project)} disabled={busy === `schedule-${project.id}`}>Unschedule</button></div>
                    </div>
                  ))}
                  {day.projects.length === 0 && view === 'week' && <span className="m6-cal-empty">{day.series_slot ? 'Open slot — drag or assign a project.' : 'No planned project.'}</span>}
                </div>
              </div>
            ))}
          </div>
          <div className="m6-calendar-layout">
            <div className="m6-calendar-side">
              <Panel title="Upcoming slots" meta="Next four weeks">
                <div className="m6-slot-list">
                  {payload.upcoming_slots.map((slot: any) => (
                    <div className={`m6-slot-row ${slot.series}`} key={`${slot.date}-${slot.series}`}>
                      <div><b>{slot.weekday} {slot.date}</b><small>{slot.label}</small></div>
                      <div>{slot.projects.length === 0 ? <span className="muted small">No project assigned</span> : slot.projects.map((project: any) => <M6Link key={project.id} href={`/projects/${project.id}`} className="m6-slot-project">{project.name}</M6Link>)}</div>
                    </div>
                  ))}
                </div>
              </Panel>
              <Panel title="Recent topics" meta={`${payload.recent_topics.length}`}>
                <div className="m6-simple-list">
                  {payload.recent_topics.map((topic: any) => (
                    <M6Link href={`/projects/${topic.id}`} className="m6-simple-row" key={topic.id}>
                      <span className={`m5-chip ${topic.series}`}>{topic.series === 'wednesday' ? 'WD' : 'SUN'}</span>
                      <div><b>{topic.name}</b><small>{topic.topic} · {topic.status_label} · planned {topic.planned_date || '—'}</small></div>
                      <span>Open →</span>
                    </M6Link>
                  ))}
                </div>
              </Panel>
            </div>
            <div className="m6-calendar-side">
              <Panel title="Unscheduled projects" meta={`${payload.unscheduled_projects.length}`}>
                {payload.unscheduled_projects.length === 0 ? <div className="muted small">All active projects are scheduled or archived.</div> : (
                  <div className="m6-unscheduled-list">
                    {payload.unscheduled_projects.map((project: any) => <UnscheduledCard key={project.id} project={project} onSchedule={schedule} />)}
                  </div>
                )}
              </Panel>
              <Panel title="Conflicts &amp; duplicate assignments" meta={`${payload.conflicts.length} warning${payload.conflicts.length === 1 ? '' : 's'}`}>
                {payload.conflicts.length === 0 ? <div className="muted small">No same-idea, repeated player/matchup/finding or duplicate-assignment warnings in the scheduled window.</div> : (
                  <div className="m6-conflict-list">
                    {payload.conflicts.map((warning: any) => (
                      <div className={`m6-conflict-row ${warning.type}`} key={warning.key}>
                        <div><b>{warning.title}</b><span>{warning.message}</span><small>Scheduled: {(warning.dates || []).join(' · ')} · projects {(warning.project_ids || []).join(', ')}</small></div>
                        <button className="button small" onClick={() => dismiss(warning.key)}>Dismiss</button>
                      </div>
                    ))}
                  </div>
                )}
              </Panel>
            </div>
          </div>
        </>
      )}
    </>
  )
}

function Panel({ title, meta, children }: { title: string; meta?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="panel m6-cal-panel">
      <div className="panel-head"><h2>{title}</h2><span>{meta}</span></div>
      {children}
    </section>
  )
}
