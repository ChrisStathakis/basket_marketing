import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'

/* M9.8 Automatic Reels Generation UI: connected multi-format packages on top of
   M7. Local only: no publishing, external scheduling, queue or external calls.
   Silent export remains the default; optional M9.7 local audio is opt-in and
   applied only to the newly generated Reel composition. */

type Json = Record<string, any>
const GEN_API = '/studio-api/v1/m9/generate'
const M7_API = '/studio-api/v1/m7'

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

export function defaultReelSettings(): Json {
  return { template_id: null, duration_seconds: null, style: 'editorial', route: 'auto', audio_enabled: false, audio_preset: 'music_bed' }
}

const DEFAULT_WED_FORMATS = [
  { key: 'post', label: 'Post', short: 'Single image post', description: 'Single 1080×1350 post graphic + square export, IG/FB captions and evidence validation.' },
  { key: 'carousel', label: 'Carousel', short: 'Coherent carousel', description: 'Editable multi-slide carousel project + native M6 export ZIP, captions and copy validation.' },
  { key: 'reel', label: 'Reel', short: 'Vertical Reel', description: 'Editable vertical M9.4 Reel from a compatible M9.6 template (or M9.5 conversion) + real MP4. Silent by default; optional local audio.' },
  { key: 'all', label: 'All Formats', short: 'Connected package', description: 'Post + Carousel + editable Reel with real MP4 + Story graphic + IG/FB/Reel captions + thumbnail + complete package ZIP from one pinned lineage.' },
]
const DEFAULT_SUN_FORMATS = [
  { key: 'single_reel', label: 'Single Matchup Reel', short: 'One-game vertical Reel', description: 'Editable vertical Reel for one selected confirmed matchup using a supported Sunday concept + real MP4. Silent by default; optional local audio.' },
  { key: 'three_games', label: 'Three Games to Watch', short: 'Multi-game Reel', description: 'Editable T08 Reel for the selected confirmed fixtures, with accurate One/Two/Three Games to Watch labels + real MP4.' },
  { key: 'carousel', label: 'Carousel', short: 'Fixture-ordered carousel', description: 'Editable Sunday carousel project with chosen primary/complementary angles + native M6 export ZIP.' },
  { key: 'all', label: 'All Formats', short: 'Connected package', description: 'Post + Carousel + editable Reel with real MP4 + Story graphic + IG/FB/Reel captions + thumbnail + complete package ZIP.' },
]

export function M98FormatChooser({ series, value, onChange, disabled = false }: { series: 'wednesday' | 'sunday'; value: string; onChange: (key: string) => void; disabled?: boolean }) {
  const formats = series === 'wednesday' ? DEFAULT_WED_FORMATS : DEFAULT_SUN_FORMATS
  return (
    <div className="m98-format-grid" data-testid={`m98-format-chooser-${series}`} role="radiogroup" aria-label="Choose output format before generating">
      {formats.map((f) => (
        <label className={`m98-format-card ${value === f.key ? 'selected' : ''}`} key={f.key} data-testid={`m98-format-card-${f.key}`}>
          <input type="radio" name={`m98-format-${series}`} checked={value === f.key} disabled={disabled} onChange={() => onChange(f.key)} data-testid={`m98-format-${f.key}`} />
          <span className="m98-format-copy">
            <b>{f.label}</b>
            <em>{f.short}</em>
            <small>{f.description}</small>
          </span>
        </label>
      ))}
    </div>
  )
}

function M98PreviewFrame({ html, label }: { html: string; label: string }) {
  const hostRef = useRef<HTMLDivElement>(null)
  const [scale, setScale] = useState(0.22)
  useEffect(() => {
    const host = hostRef.current
    if (!host) return
    const update = () => setScale(Math.max(0.05, Math.min(0.4, host.clientWidth / 1080)))
    update()
    const obs = new ResizeObserver(update)
    obs.observe(host)
    return () => obs.disconnect()
  }, [])
  return (
    <div className="m98-preview-frame" ref={hostRef} style={{ height: `${Math.round(1920 * scale)}px` }} data-testid="m98-reel-preview-frame">
      {html ? <iframe title={label} srcDoc={html} sandbox="" style={{ width: '1080px', height: '1920px', transform: `scale(${scale})`, transformOrigin: 'top left', border: 0 }} /> : <div className="m6-frame-empty">No preview yet.</div>}
    </div>
  )
}

export function M98ReelOptions({
  series, mode, ideaId, fixtureId, fixtureIds, value, onChange, disabled = false,
}: {
  series: 'wednesday' | 'sunday'
  mode: 'single' | 'three'
  ideaId?: number | null
  fixtureId?: number | null
  fixtureIds?: number[]
  value: Json
  onChange: (next: Json) => void
  disabled?: boolean
}) {
  const [options, setOptions] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [optionsError, setOptionsError] = useState('')
  const [preview, setPreview] = useState<any>(null)
  const [previewBusy, setPreviewBusy] = useState(false)
  const [previewError, setPreviewError] = useState('')
  const idsKey = (fixtureIds || []).join(',')

  const loadOptions = useCallback(async () => {
    setOptionsError('')
    if (mode === 'single' && !ideaId) { setOptions(null); return }
    setLoading(true)
    try {
      const params = new URLSearchParams({ series })
      if (mode === 'three') {
        if (idsKey) params.set('fixture_ids', idsKey)
      } else {
        params.set('idea_id', String(ideaId))
        if (fixtureId) params.set('fixture_id', String(fixtureId))
      }
      const data = await getJSON<any>(`${GEN_API}/formats/?${params.toString()}`)
      setOptions(data)
    } catch (exc: any) {
      setOptions(null)
      setOptionsError(String(exc?.message || exc))
    } finally { setLoading(false) }
  }, [series, mode, ideaId, fixtureId, idsKey])

  useEffect(() => { void loadOptions(); setPreview(null); setPreviewError('') }, [loadOptions])

  const supported: any[] = useMemo(() => {
    if (mode === 'three') {
      const tg = options?.three_games
      if (!tg || !tg.supported) return []
      return [{ id: 'T08', title: tg.title || 'Three Games to Watch', durations: [60], default_seconds: 60 }]
    }
    return options?.reel?.supported || []
  }, [mode, options])
  const threeInfo = options?.three_games
  const isQuiz = Boolean(options?.reel?.is_quiz)
  const chosenTemplateId = mode === 'three' ? 'T08' : (value.template_id || '')
  const chosenTemplate = supported.find((t: any) => t.id === chosenTemplateId)
  const durationChoices: number[] = useMemo(() => {
    if (mode === 'three') return [60]
    if (chosenTemplateId && chosenTemplate) return chosenTemplate.durations || []
    const set = new Set<number>()
    supported.forEach((t: any) => (t.durations || []).forEach((d: number) => set.add(d)))
    return Array.from(set).sort((a, b) => a - b)
  }, [mode, chosenTemplateId, chosenTemplate, supported])
  const recommended = options?.reel?.recommended || []
  const defaultTemplate = options?.reel?.default_template_id || null
  const noTemplate = mode === 'single' && options && !(options?.reel?.supported || []).length

  const update = (patch: Json) => onChange({ ...value, ...patch })
  const updateTemplate = (tid: string) => {
    const next: Json = { template_id: tid || null }
    if (!tid && (value.duration_seconds !== null && value.duration_seconds !== undefined)) {
      // keep explicit duration if some template supports it, otherwise clear
      if (!supported.some((t: any) => (t.durations || []).includes(Number(value.duration_seconds)))) next.duration_seconds = null
    } else if (tid) {
      const tmpl = supported.find((t: any) => t.id === tid)
      if (tmpl && value.duration_seconds !== null && value.duration_seconds !== undefined && !(tmpl.durations || []).includes(Number(value.duration_seconds))) next.duration_seconds = null
    }
    onChange({ ...value, ...next })
  }

  const buildPreviewPayload = (): Json => {
    const payload: Json = { series, route: value.route || 'auto', style: value.style || 'editorial' }
    if (mode === 'three') {
      payload.fixture_ids = fixtureIds || []
      payload.duration_seconds = 60
    } else {
      payload.idea_id = ideaId
      if (fixtureId) payload.fixture_id = fixtureId
      if (value.template_id) payload.template_id = value.template_id
      if (value.duration_seconds) payload.duration_seconds = Number(value.duration_seconds)
    }
    return payload
  }
  const runPreview = async () => {
    setPreviewBusy(true); setPreviewError(''); setPreview(null)
    try {
      const res = await postRaw(`${GEN_API}/reel-preview/`, buildPreviewPayload())
      if (!res.ok || !res.data?.ok) throw new Error(res.data?.error || `Preview failed (HTTP ${res.status})`)
      setPreview(res.data)
    } catch (exc: any) { setPreviewError(String(exc?.message || exc)) } finally { setPreviewBusy(false) }
  }

  return (
    <div className="m98-reel-panel" data-testid="m98-reel-options">
      <div className="m98-reel-head">
        <div>
          <b>{mode === 'three' ? 'Multi-game Sunday Reel (T08 bundle show)' : 'Reel template, timing & style'}</b>
          <p className="muted small">
            {mode === 'three'
              ? 'Uses the real M9.6 T08 compiler with your confirmed fixture order; titles and kickers adapt accurately to one, two or three games.'
              : 'Templates are verified against the real M9.6 compiler for the selected concept/fixture. Auto picks the recommended template or falls back to M9.5 conversion from the generated Draft if none is compatible.'}
          </p>
        </div>
        {mode === 'single' && recommended.length > 0 && <span className="m98-pill">Recommended: {recommended.join(', ')}</span>}
        {isQuiz && <span className="m98-pill warn">Quiz secrecy protected</span>}
      </div>
      {loading && <div className="muted small">Checking real template compatibility…</div>}
      {optionsError && <div className="warning error">{optionsError}</div>}
      {noTemplate && <div className="warning">No M9.6 template compiles for this selection/fixture in the frozen snapshot. Auto mode will use the existing M9.5 conversion pipeline from the generated Draft (or choose route M9.5 conversion explicitly).</div>}
      {mode === 'three' && threeInfo && !threeInfo.supported && <div className="warning error">T08 cannot compile for the selected fixtures: {threeInfo.error}</div>}
      <div className="m98-reel-grid">
        <label className="m6-plan-field">
          <span>Build route</span>
          <select value={value.route || 'auto'} disabled={disabled} onChange={(e) => update({ route: e.target.value })} data-testid="m98-reel-route">
            <option value="auto">Auto — M9.6 template, M9.5 conversion fallback</option>
            <option value="template">M9.6 template only</option>
            <option value="conversion">M9.5 conversion from generated Draft</option>
          </select>
        </label>
        <label className="m6-plan-field">
          <span>Video template</span>
          <select value={chosenTemplateId} disabled={disabled || loading || (value.route || 'auto') === 'conversion' || mode === 'three'} onChange={(e) => updateTemplate(e.target.value)} data-testid="m98-reel-template">
            {mode === 'three' ? (
              <option value="T08">{threeInfo?.title || 'Three Games to Watch'} (T08 · 60s)</option>
            ) : (
              <>
                <option value="">Auto recommended{defaultTemplate ? ` (${defaultTemplate})` : ''}</option>
                {supported.map((t: any) => <option key={t.id} value={t.id}>{t.id} — {t.title} · {t.durations.join('/')}s{t.recommended ? ' · recommended' : ''}</option>)}
              </>
            )}
          </select>
        </label>
        <label className="m6-plan-field">
          <span>Duration</span>
          <select value={mode === 'three' ? '60' : (value.duration_seconds ?? '')} disabled={disabled || loading || mode === 'three' || (value.route || 'auto') === 'conversion'} onChange={(e) => update({ duration_seconds: e.target.value === '' ? null : Number(e.target.value) })} data-testid="m98-reel-duration">
            {mode !== 'three' && <option value="">Template default</option>}
            {durationChoices.map((d) => <option key={d} value={d}>{d}s</option>)}
          </select>
        </label>
        <label className="m6-plan-field">
          <span>Animation style</span>
          <select value={value.style || 'editorial'} disabled={disabled} onChange={(e) => update({ style: e.target.value })} data-testid="m98-reel-style">
            {(options?.styles || [{ key: 'editorial', label: 'Editorial Classic' }, { key: 'punchy', label: 'Punchy Social' }, { key: 'cinematic', label: 'Cinematic Calm' }]).map((s: any) => <option key={s.key} value={s.key}>{s.label || s.key}</option>)}
          </select>
        </label>
      </div>
      <div className="m98-audio-row">
        <label className="m7-check"><input type="checkbox" checked={Boolean(value.audio_enabled)} disabled={disabled} onChange={(e) => update({ audio_enabled: e.target.checked })} data-testid="m98-audio-enabled" /> Add optional local audio to this Reel (M9.7 Audio Library)</label>
        {value.audio_enabled ? (
          <label className="m6-plan-field">
            <span>Local audio preset</span>
            <select value={value.audio_preset || 'music_bed'} disabled={disabled} onChange={(e) => update({ audio_preset: e.target.value })} data-testid="m98-audio-preset">
              {(options?.audio?.presets || []).filter((p: any) => p.key !== 'silent').map((p: any) => <option key={p.key} value={p.key}>{p.label}</option>)}
              {(!options?.audio?.presets || options.audio.presets.filter((p: any) => p.key !== 'silent').length === 0) && <><option value="music_bed">Subtle local music bed</option><option value="music_and_stings">Music bed + opening/closing accents</option></>}
            </select>
          </label>
        ) : <span className="muted small" data-testid="m98-audio-silent-note">Silent export is the default (no audio stream). Built-in non-vocal loops/SFX only; nothing is added to original compositions.</span>}
      </div>
      <div className="m7-row-actions">
        <button type="button" className="button" onClick={() => void runPreview()} disabled={disabled || previewBusy || (mode === 'single' && !ideaId)} data-testid="m98-reel-preview-button">{previewBusy ? 'Compiling Reel preview…' : 'Preview Reel / timing'}</button>
        <span className="muted small">Preview compiles the real M9.6 template document without saving a composition.</span>
      </div>
      {previewError && <div className="warning error" data-testid="m98-reel-preview-error">{previewError}</div>}
      {preview && (
        <details open className="m98-reel-preview">
          <summary data-testid="m98-reel-preview-summary">Preview: {preview.template_id} {preview.template_title} · {preview.duration_seconds}s · {preview.style} · {preview.fit?.scene_count} scene(s) · {preview.fit?.allocated_frames} frames @30fps{preview.is_quiz ? ' · quiz reveal separate' : ''}</summary>
          {(preview.warnings || []).map((w: string) => <div className="warning" key={w}>{w}</div>)}
          <M98PreviewFrame html={preview.html} label="Reel template preview" />
        </details>
      )}
    </div>
  )
}

function artifactDownloadList(artifact: any) {
  const exports = artifact?.exports || []
  return (
    <div className="m98-link-row">
      {exports.map((exp: any) => exp.download_url ? (
        <a key={exp.export_id || exp.sequence_id} className="button small" href={exp.download_url} data-testid={`m98-export-download-${artifact.kind}-${exp.format}-${exp.export_id || ''}`}>Download {artifact.kind} {exp.format} ZIP ({exp.slide_count} slide{exp.slide_count === 1 ? '' : 's'})</a>
      ) : null)}
      {artifact.editor_url && <a className="button small" href={artifact.editor_url} data-testid={`m98-open-${artifact.kind}`}>Open editable {artifact.kind === 'post' ? 'Post' : artifact.kind === 'carousel' ? 'Carousel' : 'Story'}</a>}
    </div>
  )
}

export function M98PackageDetail({ detail, onRegenerate, regenerateBusy, regenerateMessage }: { detail: any; onRegenerate?: () => void; regenerateBusy?: boolean; regenerateMessage?: string }) {
  if (!detail) return null
  const arts = detail.artifacts || {}
  const caps = detail.captions || {}
  const lineage = detail.lineage || {}
  const reel = arts.reel
  const warnings = detail.warnings || []
  const checks = detail.summary || {}
  return (
    <div className="m98-package-detail" data-testid="m98-package-detail" data-package-id={detail.id}>
      <div className="m98-package-head">
        <div>
          <div className="eyebrow">M9.8 connected package · {detail.series} · {detail.format_label}</div>
          <h2>{detail.name}</h2>
          <p className="muted small">Snapshot #{detail.snapshot_id} · package #{detail.id} · job #{detail.job_id} · one pinned evidence lineage · Draft outputs only, nothing published or scheduled.</p>
        </div>
        <div className="m98-link-row">
          <a className="button primary" href={detail.download_url} data-testid="m98-package-download">Download complete package (.zip)</a>
          <a className="button" href={detail.manifest_url} target="_blank" rel="noreferrer" data-testid="m98-package-manifest">Package manifest JSON</a>
          {onRegenerate && <button type="button" className="button" onClick={onRegenerate} disabled={regenerateBusy} data-testid="m98-regenerate-button">{regenerateBusy ? 'Regenerating…' : 'Regenerate new version'}</button>}
        </div>
      </div>
      {regenerateMessage && <div className="warning">{regenerateMessage}</div>}
      {warnings.length > 0 && <div className="warning-stack" data-testid="m98-package-warnings">{warnings.map((w: string) => <div className="warning" key={w}>{w}</div>)}</div>}
      <div className="m98-package-grid">
        {reel && (
          <section className="m98-artifact-card reel" data-testid="m98-artifact-reel">
            <div className="m98-artifact-head"><h3>Editable vertical Reel + MP4</h3><span className={`m98-pill ${reel.audio_mode === 'audio' ? 'audio' : ''}`}>{reel.audio_mode === 'audio' ? 'AAC audio enabled (opt-in)' : 'Silent export (default)'}</span></div>
            <div className="m98-reel-video-wrap">
              <video controls muted={reel.audio_mode !== 'audio'} playsInline preload="metadata" src={reel.render?.mp4_url} poster={reel.thumbnail?.url || undefined} data-testid="m98-package-reel-video" />
            </div>
            <div className="m98-meta-grid">
              <div><span>Template / route</span><b>{reel.template_id ? `${reel.template_id} ${reel.template_title}` : reel.template_title} · {reel.route === 'm9_5_conversion' ? 'M9.5 conversion' : 'M9.6 template'}</b></div>
              <div><span>Duration / style</span><b>{Number(reel.duration_seconds || 0).toFixed(1)}s · {reel.total_frames} frames @30fps · {reel.style}</b></div>
              <div><span>Render</span><b>#{reel.render?.render_id} {reel.render?.status} · {(Number(reel.render?.bytes || 0) / 1048576).toFixed(2)} MiB · {Number(reel.render?.audio_mix_seconds || 0).toFixed(2)}s mix</b></div>
              <div><span>Validation</span><b>{reel.render?.validation?.ok ? 'MP4 validation passed' : 'MP4 validation FAILED'}{reel.secrecy?.quiz ? ' · quiz answer hidden until reveal' : ''}</b></div>
            </div>
            <div className="m98-link-row">
              <a className="button primary" href={reel.editor_url} data-testid="m98-open-reel">Open editable Reel</a>
              {reel.render?.download_url && <a className="button" href={reel.render.download_url} data-testid="m98-reel-download">Download Reel MP4</a>}
              {reel.render?.mp4_url && <a className="button" href={reel.render.mp4_url} target="_blank" rel="noreferrer">Open MP4</a>}
              {reel.thumbnail?.url && <a className="button" href={reel.thumbnail.url} target="_blank" rel="noreferrer" data-testid="m98-package-thumbnail">Open thumbnail (hook frame)</a>}
            </div>
            {reel.caption && <div className="m98-caption-block"><span className="m98-caption-label">Reel caption</span><p data-testid="m98-caption-reel">{reel.caption}</p></div>}
          </section>
        )}
        {arts.post && (
          <section className="m98-artifact-card" data-testid="m98-artifact-post">
            <div className="m98-artifact-head"><h3>Instagram / Facebook Post</h3><span className="m98-pill">Single image</span></div>
            {arts.post.primary_image_url && <img className="m98-artifact-image" src={arts.post.primary_image_url} alt="Post graphic" data-testid="m98-package-post" />}
            <div className="m98-meta-grid">
              <div><span>Project</span><b>#{arts.post.project_id} · {arts.post.project_kind} · {arts.post.status}</b></div>
              <div><span>Headline</span><b>{arts.post.headline}</b></div>
              <div><span>Validation</span><b>{arts.post.validation?.ok ? 'Copy/evidence validation passed' : 'FAILED'}</b></div>
            </div>
            {artifactDownloadList(arts.post)}
          </section>
        )}
        {arts.carousel && (
          <section className="m98-artifact-card" data-testid="m98-artifact-carousel">
            <div className="m98-artifact-head"><h3>Carousel</h3><span className="m98-pill">{arts.carousel.slide_count} slide(s)</span></div>
            <div className="m98-slide-grid" data-testid="m98-package-carousel">
              {(arts.carousel.exports?.[0]?.slides || []).map((s: any) => <a key={s.index} href={s.url} target="_blank" rel="noreferrer"><img src={s.url} alt={`Carousel slide ${s.index}`} /></a>)}
            </div>
            <div className="m98-meta-grid">
              <div><span>Project</span><b>#{arts.carousel.project_id} · {arts.carousel.status}</b></div>
              <div><span>Headline</span><b>{arts.carousel.headline}</b></div>
              <div><span>Validation</span><b>{arts.carousel.validation?.ok ? 'Copy/evidence validation passed' : 'FAILED'}</b></div>
            </div>
            {artifactDownloadList(arts.carousel)}
          </section>
        )}
        {arts.story && (
          <section className="m98-artifact-card" data-testid="m98-artifact-story">
            <div className="m98-artifact-head"><h3>Story graphic</h3><span className="m98-pill">1080×1920</span></div>
            {arts.story.primary_image_url && <img className="m98-artifact-image story" src={arts.story.primary_image_url} alt="Story graphic" data-testid="m98-package-story" />}
            {artifactDownloadList(arts.story)}
          </section>
        )}
      </div>
      <section className="m98-captions-card" data-testid="m98-package-captions">
        <h3>Captions &amp; copy</h3>
        <div className="m98-caption-grid">
          <div className="m98-caption-block"><span className="m98-caption-label">Instagram caption</span><p data-testid="m98-caption-instagram">{caps.instagram || 'Not part of this format.'}</p></div>
          <div className="m98-caption-block"><span className="m98-caption-label">Facebook caption</span><p data-testid="m98-caption-facebook">{caps.facebook || 'Not part of this format.'}</p></div>
          <div className="m98-caption-block"><span className="m98-caption-label">Reel caption</span><p data-testid="m98-caption-reel-package">{caps.reel || 'Not part of this format.'}</p></div>
        </div>
        <div className="m98-meta-grid">
          <div><span>Source attribution</span><b>{caps.source_attribution}</b></div>
          <div><span>Hashtags</span><b>{caps.hashtags_text}</b></div>
          <div><span>Headline alternatives</span><b>{(caps.headline_alternatives || []).length} distinct option(s)</b></div>
        </div>
      </section>
      <section className="m98-lineage-card" data-testid="m98-package-lineage">
        <h3>Pinned lineage &amp; validation</h3>
        <div className="m98-meta-grid">
          <div><span>Series / workflow</span><b>{lineage.series} · {lineage.workflow}</b></div>
          {lineage.idea_id !== undefined && <div><span>Wednesday idea</span><b>#{lineage.idea_id} {lineage.idea_title} · target {lineage.target_date}</b></div>}
          {lineage.publication_sunday && <div><span>Publication Sunday / window</span><b>{lineage.publication_sunday} → {lineage.week_start} / {lineage.week_end}</b></div>}
          {lineage.fixtures && <div><span>Confirmed fixtures (order)</span><b>{lineage.fixtures.map((f: any) => `${f.home} vs ${f.away} (${f.date}, R${f.round}, ${f.time_label})`).join(' · ')}</b></div>}
          {lineage.reel_kind && <div><span>Reel kind</span><b>{lineage.reel_kind}</b></div>}
          <div><span>Pinned evidence source</span><b>{lineage.evidence_source}</b></div>
          <div><span>Artifacts</span><b>{Object.keys(arts).join(', ')} · one snapshot #{detail.snapshot_id}</b></div>
        </div>
        {detail.summary?.validation_ok && <div className="m98-validation-ok">Package validation passed · {checks.validation_checks_count} checks · Draft only · nothing published or scheduled.</div>}
      </section>
    </div>
  )
}

export function M98JobPackage({ job }: { job: any }) {
  const pkg = job?.package
  const [detail, setDetail] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => {
    let alive = true
    if (!pkg?.id) { setDetail(null); return }
    setLoading(true); setError('')
    getJSON<any>(`${GEN_API}/packages/${pkg.id}/`).then((data) => {
      if (!alive) return
      setDetail(data.package); setLoading(false)
    }).catch((exc: any) => { if (alive) { setError(String(exc?.message || exc)); setLoading(false) } })
    return () => { alive = false }
  }, [pkg?.id])
  if (!pkg) return null
  return (
    <div className="m98-job-package" data-testid="m98-job-package" data-package-id={pkg.id}>
      <div className="m7-result-banner">
        <b>Package ready for review</b>
        <span>Format: {pkg.format_label} · snapshot #{pkg.snapshot_id} · Draft outputs only — nothing published or scheduled.</span>
      </div>
      {loading && <div className="muted small">Loading saved package outputs…</div>}
      {error && <div className="warning error">{error}</div>}
      {detail ? <M98PackageDetail detail={detail} /> : (!loading && <div className="m98-link-row"><a className="button primary" href={`/packages?package=${pkg.id}`} data-testid="m98-open-package-page">Open saved package</a><a className="button" href={pkg.download_url} data-testid="m98-package-download">Download complete package (.zip)</a></div>)}
    </div>
  )
}

export function M98PackagesPage() {
  const initialId = typeof window !== 'undefined' ? Number(new URLSearchParams(window.location.search).get('package') || 0) : 0
  const [seriesFilter, setSeriesFilter] = useState('')
  const [rows, setRows] = useState<any[]>([])
  const [selectedId, setSelectedId] = useState<number>(Number.isFinite(initialId) ? initialId : 0)
  const [detail, setDetail] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(false)
  const [error, setError] = useState('')
  const [regenBusy, setRegenBusy] = useState(false)
  const [regenMessage, setRegenMessage] = useState('')

  const loadList = useCallback(async (filter = seriesFilter) => {
    setError('')
    try {
      const params = filter ? `?series=${filter}` : ''
      const data = await getJSON<any>(`${GEN_API}/packages/${params}`)
      const list = data.results || []
      setRows(list)
      setSelectedId((cur) => {
        if (cur && list.some((r: any) => r.id === cur)) return cur
        return list.length ? list[0].id : 0
      })
    } catch (exc: any) { setError(String(exc?.message || exc)) } finally { setLoading(false) }
  }, [seriesFilter])
  useEffect(() => { void loadList(seriesFilter) }, [loadList, seriesFilter])
  useEffect(() => {
    let alive = true
    if (!selectedId) { setDetail(null); return }
    setDetailLoading(true)
    getJSON<any>(`${GEN_API}/packages/${selectedId}/`).then((data) => { if (alive) { setDetail(data.package); setDetailLoading(false) } }).catch((exc: any) => { if (alive) { setError(String(exc?.message || exc)); setDetailLoading(false) } })
    return () => { alive = false }
  }, [selectedId])

  const regenerate = async () => {
    if (!selectedId) return
    setRegenBusy(true); setRegenMessage(''); setError('')
    let poll: number | undefined
    try {
      const res = await postRaw(`${GEN_API}/packages/${selectedId}/regenerate/`, {})
      if (!res.ok || !res.data?.job) throw new Error(res.data?.error || `Regenerate failed (HTTP ${res.status})`)
      const jobId = res.data.job.id
      setRegenMessage(`Regeneration job #${jobId} started (original package #${selectedId} stays untouched)…`)
      poll = window.setInterval(async () => {
        try {
          const j = await getJSON<any>(`${M7_API}/jobs/${jobId}/`)
          if (j?.job) setRegenMessage(`Regeneration job #${jobId}: ${j.job.status} ${j.job.progress}% — ${j.job.stage || ''}`)
        } catch { /* ignore poll errors */ }
      }, 900)
      const run = await postRaw(`${M7_API}/jobs/${jobId}/run/`, {})
      if (poll) window.clearInterval(poll)
      const doneJob = run.data?.job
      if (!run.data?.ok || doneJob?.status !== 'completed') throw new Error(run.data?.error || doneJob?.error || 'Regeneration failed.')
      setRegenMessage(`Regenerated as new package #${doneJob.package_id}; original package #${selectedId} preserved.`)
      await loadList(seriesFilter)
      if (doneJob.package_id) setSelectedId(doneJob.package_id)
    } catch (exc: any) {
      if (poll) window.clearInterval(poll)
      setError(String(exc?.message || exc)); setRegenMessage('')
    } finally { setRegenBusy(false) }
  }

  return (
    <div className="m98-packages-page" data-testid="m98-packages-page">
      <div className="page-head">
        <div>
          <div className="eyebrow">M9.8 · Automatic Reels Generation · connected local packages</div>
          <h1>Reel Packages</h1>
          <p>Saved M9.8 packages created from M7 generation: connected Post, Carousel, editable vertical Reel + real MP4, Story graphic, captions, thumbnail and complete package ZIP from one pinned snapshot lineage. Local Draft outputs only. Silent export is the default; optional local audio is opt-in per generated Reel.</p>
        </div>
        <div className="action-row">
          <a className="button primary" href="/generate/wednesday">Generate Wednesday</a>
          <a className="button" href="/generate/sunday">Generate Sunday</a>
          <a className="button" href="/exports">Export History</a>
        </div>
      </div>
      {error && <div className="warning error" data-testid="m98-packages-error">{error}</div>}
      <div className="m98-packages-layout">
        <aside className="panel m98-packages-list">
          <div className="panel-head"><h2>Saved packages</h2><span>{rows.length} local</span></div>
          <label className="m6-plan-field">
            <span>Series filter</span>
            <select value={seriesFilter} onChange={(e) => setSeriesFilter(e.target.value)} data-testid="m98-packages-filter">
              <option value="">All series</option><option value="wednesday">Wednesday</option><option value="sunday">Sunday</option>
            </select>
          </label>
          {loading && <div className="muted small">Loading packages…</div>}
          {!loading && rows.length === 0 && <div className="state-card">No M9.8 packages yet. Generate from Wednesday or Sunday with a format selected (Post, Carousel, Reel or All Formats).</div>}
          <div className="m98-package-rows">
            {rows.map((r: any) => (
              <button type="button" key={r.id} className={`m98-package-row ${selectedId === r.id ? 'selected' : ''}`} onClick={() => setSelectedId(r.id)} data-testid={`m98-package-item-${r.id}`}>
                <b>#{r.id} · {r.format_label}</b>
                <span>{r.name}</span>
                <small>{r.series} · snapshot #{r.snapshot_id} · {r.status}{r.summary?.has_reel ? ' · Reel MP4' : ''}</small>
              </button>
            ))}
          </div>
        </aside>
        <div className="m98-packages-main">
          {detailLoading && <div className="panel"><div className="muted small">Loading package detail…</div></div>}
          {detail && <M98PackageDetail detail={detail} onRegenerate={regenerate} regenerateBusy={regenBusy} regenerateMessage={regenMessage} />}
          {!detail && !detailLoading && <div className="panel"><div className="state-card">Select a saved package to preview its outputs, captions, exports and downloads.</div></div>}
        </div>
      </div>
    </div>
  )
}
