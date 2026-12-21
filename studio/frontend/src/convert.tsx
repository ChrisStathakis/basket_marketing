import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'

/* M9.5 Convert Post or Carousel to Reel.
   Local-only modal shared by the single/carousel editors and My Projects.
   Reads a saved source revision + frozen bundle through the conversion API,
   never mutates the source, and explicitly creates an independent M9.4 reel. */

type Json = Record<string, any>

const CV_API = '/studio-api/v1/m9/convert'
const HEADLINE_LIMIT = 92

function cvClone<T>(value: T): T { return JSON.parse(JSON.stringify(value)) as T }
function cvNavigate(path: string) {
  window.history.pushState({}, '', path)
  window.dispatchEvent(new PopStateEvent('popstate'))
}
function cvCookie(name: string): string {
  const value = document.cookie.split('; ').find((row) => row.startsWith(name + '='))
  return value ? decodeURIComponent(value.split('=').slice(1).join('=')) : ''
}
async function cvGet(path: string): Promise<any> {
  const response = await fetch(path, { credentials: 'same-origin', cache: 'no-store' })
  const text = await response.text()
  let data: any = null
  try { data = text ? JSON.parse(text) : null } catch { data = { error: text } }
  return { ok: response.ok, status: response.status, data }
}
async function cvPost(path: string, payload: unknown): Promise<{ ok: boolean; status: number; data: any }> {
  const response = await fetch(path, {
    method: 'POST', credentials: 'same-origin',
    headers: { 'X-CSRFToken': cvCookie('csrftoken'), 'Content-Type': 'application/json' },
    body: JSON.stringify(payload ?? {}),
  })
  const text = await response.text()
  let data: any = null
  try { data = text ? JSON.parse(text) : null } catch { data = { error: text } }
  return { ok: response.ok, status: response.status, data }
}
function safeId(key: string): string { return String(key || '').replace(/[^A-Za-z0-9_-]+/g, '-') }

export interface ConvertRevisionOption {
  id: number
  kind_label?: string
  note?: string
  created_at?: string | null
}

export interface ConvertToReelModalProps {
  projectId: number
  projectName?: string
  projectKind?: string
  dirty?: boolean
  latestRevision?: ConvertRevisionOption | null
  onSave?: () => Promise<boolean>
  onClose: () => void
}

export function ConvertToReelModal({
  projectId, projectName, projectKind, dirty = false, latestRevision = null, onSave, onClose,
}: ConvertToReelModalProps) {
  const [promptOpen, setPromptOpen] = useState<boolean>(Boolean(dirty))
  const [promptError, setPromptError] = useState('')
  const [savingSource, setSavingSource] = useState(false)
  const [revisionId, setRevisionId] = useState<number | null>(null)
  const [revisionNotice, setRevisionNotice] = useState('')
  const [preset, setPreset] = useState('30')
  const [style, setStyle] = useState('editorial')
  const [includedKeys, setIncludedKeys] = useState<string[] | null>(null)
  const [overrides, setOverrides] = useState<Record<string, string>>({})
  const [originalHeadlines, setOriginalHeadlines] = useState<Record<string, string>>({})
  const [coverage, setCoverage] = useState<any>(null)
  const [preview, setPreview] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<any>(null)
  const [creating, setCreating] = useState(false)
  const [createError, setCreateError] = useState<any>(null)
  const [selectedKey, setSelectedKey] = useState('')
  const [playing, setPlaying] = useState(true)
  const [clock, setClock] = useState(0)
  const [iframeReady, setIframeReady] = useState(false)
  const iframeRef = useRef<HTMLIFrameElement | null>(null)
  const seqRef = useRef(0)
  const initializedRef = useRef(false)

  const includedJson = useMemo(() => JSON.stringify(includedKeys), [includedKeys])
  const overridesJson = useMemo(() => JSON.stringify(overrides), [overrides])
  const originalsRef = useRef<Record<string, string>>({})
  originalsRef.current = originalHeadlines

  const cleanOverrides = useCallback((raw: Record<string, string>, originals: Record<string, string>) => {
    const out: Record<string, string> = {}
    Object.entries(raw || {}).forEach(([key, value]) => {
      const text = String(value || '').replace(/\s+/g, ' ').trim()
      if (text && text !== (originals[key] || '')) out[key] = text
    })
    return out
  }, [])

  /* Load honest coverage statement once. */
  useEffect(() => {
    let alive = true
    void cvGet(`${CV_API}/coverage/`).then((res) => { if (alive && res.ok && res.data?.ok) setCoverage(res.data) })
    return () => { alive = false }
  }, [])

  /* Load coverage from preview if it arrived first. */
  useEffect(() => {
    if (preview?.coverage) setCoverage(preview.coverage)
  }, [preview?.coverage])

  /* Debounced preview: every change is preview-only and creates nothing. */
  useEffect(() => {
    if (promptOpen) return
    const seq = ++seqRef.current
    const timer = window.setTimeout(async () => {
      setLoading(true); setError(null); setCreateError(null)
      const payload: Json = { project_id: projectId, preset, style }
      if (revisionId) payload.revision_id = revisionId
      if (includedKeys !== null) payload.included_keys = includedKeys
      const ov = cleanOverrides(overrides, originalsRef.current)
      if (Object.keys(ov).length) payload.headline_overrides = ov
      try {
        const res = await cvPost(`${CV_API}/preview/`, payload)
        if (seq !== seqRef.current) return
        if (res.ok && res.data?.ok) {
          const data = res.data
          setPreview(data)
          if (!initializedRef.current && Array.isArray(data.all_scenes) && data.all_scenes.length) {
            initializedRef.current = true
            const baselines: Record<string, string> = {}
            data.all_scenes.forEach((sc: any) => { baselines[sc.key] = sc.headline || '' })
            setOriginalHeadlines(baselines)
          }
          if (data.coverage) setCoverage(data.coverage)
          setSelectedKey((prev) => prev || data.scenes?.[0]?.key || data.all_scene_keys?.[0] || '')
          setIframeReady(false)
          setPlaying(true)
        } else {
          setError(res.data || { error: `Preview failed (HTTP ${res.status})`, code: 'preview_failed' })
        }
      } catch (exc: any) {
        if (seq === seqRef.current) setError({ error: String(exc?.message || exc), code: 'network_error' })
      } finally {
        if (seq === seqRef.current) setLoading(false)
      }
    }, 320)
    return () => window.clearTimeout(timer)
  }, [promptOpen, projectId, revisionId, preset, style, includedJson, overridesJson, cleanOverrides])

  /* Drive the real deterministic preview iframe with explicit frame messages. */
  useEffect(() => {
    if (!iframeReady || !preview?.html || !playing) return
    const total = Math.max(1, Number(preview.meta?.total_frames) || 1)
    const started = performance.now()
    let raf = 0
    let lastPost = -1
    let lastClock = -1
    const tick = (now: number) => {
      const frame = Math.floor(((now - started) / 1000) * 30) % total
      if (frame !== lastPost) {
        lastPost = frame
        iframeRef.current?.contentWindow?.postMessage({ type: 'm9-frame', frame }, '*')
      }
      if (frame !== lastClock && Math.floor(now / 180) !== Math.floor((now - 16) / 180)) {
        lastClock = frame
        setClock(frame)
      }
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [iframeReady, preview?.html, playing])

  useEffect(() => {
    const onMessage = (ev: MessageEvent) => {
      if (ev.data?.type === 'm9-ready') setIframeReady(true)
    }
    window.addEventListener('message', onMessage)
    return () => window.removeEventListener('message', onMessage)
  }, [])

  function jumpTo(frame: number) {
    const total = Math.max(1, Number(preview?.meta?.total_frames) || 1)
    const safe = Math.max(0, Math.min(total - 1, Math.round(frame)))
    setPlaying(false)
    setClock(safe)
    iframeRef.current?.contentWindow?.postMessage({ type: 'm9-frame', frame: safe }, '*')
  }

  function selectStoryboardScene(sc: any) {
    setSelectedKey(sc.key)
    if (!sc.included || !sc.frames) return
    const start = Number(sc.start_frame) || 0
    const frames = Math.max(1, Number(sc.frames) || 1)
    // Land on the settled hold: 78% through the scene (after reveals complete).
    jumpTo(start + Math.min(frames - 2, Math.floor(frames * 0.78)))
  }

  async function saveAndContinue() {
    if (!onSave) { setPromptError('This editor cannot save from the conversion prompt. Save the project with its Save button, then reopen Convert to Reel.'); return }
    setSavingSource(true); setPromptError('')
    try {
      const ok = await onSave()
      if (ok) {
        setRevisionId(null); setRevisionNotice('')
        setPromptOpen(false)
      } else {
        setPromptError('Saving the project failed. Fix the editor error shown behind this dialog, or use a saved revision instead. Nothing was converted.')
      }
    } catch (exc: any) {
      setPromptError(String(exc?.message || exc))
    } finally { setSavingSource(false) }
  }

  function useSavedRevision() {
    if (!latestRevision?.id) { setPromptError('No saved revision is available for this project yet. Save the project and continue.'); return }
    setRevisionId(latestRevision.id)
    setRevisionNotice(`Using saved revision #${latestRevision.id}${latestRevision.kind_label ? ` (${latestRevision.kind_label})` : ''}. Unsaved editor changes are excluded and the editor draft is left untouched.`)
    setPromptOpen(false)
  }

  const allScenes: any[] = preview?.all_scenes || []
  const allKeys: string[] = preview?.all_scene_keys || allScenes.map((s: any) => s.key)
  const includedSet = useMemo(() => new Set<string>(includedKeys === null ? allKeys : includedKeys), [includedKeys, allKeys])
  const selectedScene = allScenes.find((s: any) => s.key === selectedKey) || null

  function toggleScene(key: string) {
    const sc = allScenes.find((s: any) => s.key === key)
    if (sc?.locked) return
    const next = new Set(includedSet)
    const pairKeys = sc?.pair_key ? allScenes.filter((s: any) => s.pair_key === sc.pair_key).map((s: any) => s.key) : [key]
    const shouldInclude = !next.has(key)
    pairKeys.forEach((k: string) => {
      const target = allScenes.find((s: any) => s.key === k)
      if (target?.locked && !shouldInclude) return
      if (shouldInclude) next.add(k); else next.delete(k)
    })
    const allOn = allKeys.every((k) => next.has(k))
    setIncludedKeys(allOn ? null : allKeys.filter((k) => next.has(k)))
  }

  function selectAllScenes() {
    const lockedKeys = allScenes.filter((s: any) => s.locked).map((s: any) => s.key)
    const next = new Set<string>(lockedKeys)
    allScenes.forEach((s: any) => next.add(s.key))
    setIncludedKeys(null)
  }

  function setHeadline(key: string, value: string) {
    const sc = allScenes.find((s: any) => s.key === key)
    if (sc?.locked) return
    setOverrides((prev) => ({ ...prev, [key]: value.slice(0, HEADLINE_LIMIT) }))
  }

  function resetHeadline(key: string) {
    setOverrides((prev) => {
      const next = { ...prev }
      delete next[key]
      return next
    })
  }

  async function createReel() {
    if (creating || loading || !preview?.fit?.fits) return
    setCreating(true); setCreateError(null)
    const payload: Json = { project_id: projectId, preset, style }
    if (revisionId) payload.revision_id = revisionId
    if (includedKeys !== null) payload.included_keys = includedKeys
    const ov = cleanOverrides(overrides, originalHeadlines)
    if (Object.keys(ov).length) payload.headline_overrides = ov
    try {
      const res = await cvPost(`${CV_API}/create/`, payload)
      if (res.ok && res.data?.ok) {
        try { sessionStorage.setItem('m9studio:notice', res.data.message || 'Converted Reel ready.') } catch { /* ignore */ }
        onClose()
        cvNavigate(res.data.editor_url || `/video/${res.data.composition?.id}`)
      } else {
        setCreateError(res.data || { error: `Create failed (HTTP ${res.status})`, code: 'create_failed' })
        setCreating(false)
      }
    } catch (exc: any) {
      setCreateError({ error: String(exc?.message || exc), code: 'network_error' })
      setCreating(false)
    }
  }

  const fit = preview?.fit || null
  const totalFrames = Number(preview?.meta?.total_frames) || 0
  const fps = 30
  const coverageLine = coverage
    ? `Coverage: native M9.5 builders cover ${coverage.supported_chart_types?.length || 0} chart types (${coverage.supported_idea_ids_count ?? coverage.registry_ideas_with_supported_chart_type ?? '?'} registry ideas by type) + ${coverage.supported_m3_templates?.length || 0} M3 templates. Unsupported types: ${(coverage.unsupported_chart_types || []).join(', ') || 'none'}. Histogram is not converted and its current source is upstream-blocked. ${coverage.note || ''}`
    : 'Coverage is derived from the canonical registry; unsupported or blocked sources return a precise reason.'

  return (
    <div className="m9v-modal-backdrop" role="dialog" aria-modal="true" aria-label="Convert to Reel" data-testid="convert-modal-backdrop">
      <div className="cv-modal" data-testid="convert-modal" data-project-id={projectId}>
        <div className="cv-modal-head">
          <div>
            <div className="eyebrow">Convert to Reel - M9.5</div>
            <h2>{projectName ? `Convert "${projectName}"` : `Convert project #${projectId}`} to a vertical Reel</h2>
            <p className="muted small">Build native animated chart/text scenes from the saved project and its frozen evidence, edit the storyboard, preview with the real M9.4 engine, then create an independent video. The source project, its revisions and exports are never changed or refreshed.</p>
          </div>
          <button className="m9v-x" onClick={onClose} disabled={creating} aria-label="Close conversion dialog" data-testid="convert-close-x">x</button>
        </div>

        {promptOpen ? (
          <div className="cv-unsaved" data-testid="convert-unsaved-prompt">
            <div className="warning">
              <b>This project has unsaved editor changes.</b>
              <p>Conversion always reads a saved source state. Choose one of the following. Cancel closes this dialog without saving or converting anything.</p>
            </div>
            {promptError && <div className="warning error" data-testid="convert-prompt-error">{promptError}</div>}
            <div className="cv-unsaved-actions">
              <button className="button primary" onClick={() => void saveAndContinue()} disabled={savingSource || !onSave} data-testid="convert-save-and-continue">
                {savingSource ? 'Saving project...' : 'Save project & continue'}
              </button>
              <button className="button" onClick={useSavedRevision} disabled={!latestRevision?.id} data-testid="convert-use-saved-revision">
                {latestRevision?.id
                  ? `Use saved revision #${latestRevision.id}${latestRevision.kind_label ? ` (${latestRevision.kind_label})` : ''} - leave editor draft untouched`
                  : 'Use saved revision (none available yet)'}
              </button>
              <button className="button" onClick={onClose} data-testid="convert-prompt-cancel">Cancel</button>
            </div>
            {latestRevision?.note && <div className="muted small">Latest saved revision note: {latestRevision.note}</div>}
          </div>
        ) : (
          <>
            {revisionNotice && <div className="warning cv-revision-notice" data-testid="convert-revision-notice">{revisionNotice}</div>}
            <div className="cv-modal-body">
              <div className="cv-col cv-controls">
                <div className="cv-section">
                  <h3>1. Duration preset</h3>
                  <div className="cv-preset-grid">
                    {(preview?.presets || [
                      { key: '15', label: '15s Quick Stat' }, { key: '30', label: '30s Standard Reel' },
                      { key: '45', label: '45s Extended Reel' }, { key: '60', label: '60s Weekly Preview' },
                    ]).map((p: any) => (
                      <button
                        key={p.key} type="button"
                        className={`cv-choice ${preset === p.key ? 'active' : ''}`}
                        onClick={() => setPreset(p.key)} data-testid={`convert-preset-${p.key}`}
                        aria-pressed={preset === p.key}
                      >
                        <b>{p.label}</b>
                        <small>{p.description || (p.key === '30' ? 'Default' : '')}</small>
                      </button>
                    ))}
                  </div>
                </div>

                <div className="cv-section">
                  <h3>2. Animation style</h3>
                  <div className="cv-style-row">
                    {(preview?.styles || [
                      { key: 'editorial', label: 'Editorial Classic' }, { key: 'punchy', label: 'Punchy Social' },
                      { key: 'cinematic', label: 'Cinematic Calm' },
                    ]).map((s: any) => (
                      <button
                        key={s.key} type="button"
                        className={`cv-choice cv-style-choice ${style === s.key ? 'active' : ''}`}
                        onClick={() => setStyle(s.key)} data-testid={`convert-style-${s.key}`}
                        aria-pressed={style === s.key}
                      >
                        <b>{s.label}</b><small>{s.description || ''}</small>
                      </button>
                    ))}
                  </div>
                </div>

                <div className="cv-section">
                  <h3>3. Source provenance</h3>
                  {preview?.source ? (
                    <div className="cv-source-card" data-testid="convert-source-provenance">
                      <div><span>Source project</span><b>#{preview.source.project_id} - {preview.source.project_name}</b></div>
                      <div><span>Kind / series</span><b>{preview.source.kind} - {preview.source.series} - {preview.source.slide_count} slide(s)</b></div>
                      <div><span>Saved revision</span><b>{preview.source.revision_label || 'Saved project state'}</b></div>
                      <div><span>Frozen snapshot</span><b>#{preview.source.snapshot_id ?? '?'} - {preview.source.snapshot_data_date || 'date TBC'} - {preview.source.snapshot_season || ''}</b></div>
                      <div><span>State fingerprint</span><b className="cv-mono">{String(preview.source.state_hash || '').slice(0, 16)}...</b></div>
                      {preview.source.revision_matched === false && <div className="cv-warn-line">Saved state differs from latest revision; convert only after saving to pin the exact state.</div>}
                    </div>
                  ) : <div className="muted small">Source metadata will appear when the preview loads.</div>}
                  {preview?.existing_match && (
                    <div className="warning cv-existing" data-testid="convert-existing-match">
                      Exact storyboard already converted as <b>reel #{preview.existing_match.id}</b>. Create opens that existing video instead of creating a duplicate.
                    </div>
                  )}
                </div>

                {fit && (
                  <div className="cv-section">
                    <h3>4. Duration &amp; readability check</h3>
                    {fit.fits ? (
                      <div className="cv-fit ok" data-testid="convert-fit-message">
                        <b>Fits {fit.preset_label}</b>
                        <span>{fit.scene_count} scenes - {fit.required_seconds.toFixed(2)}s minimum content - {fit.allocated_frames}/{fit.target_frames} frames ({Number(fit.allocated_seconds || 0).toFixed(2)}s) at exact 30 fps CFR.</span>
                      </div>
                    ) : (
                      <div className="cv-fit conflict" data-testid="convert-fit-message" data-reason={fit.reason_code || ''}>
                        <b>Cannot fit {fit.preset_label} ({fit.reason_code}):</b>
                        <span>{fit.message}</span>
                        {fit.suggested_presets?.length > 0 && (
                          <div className="cv-suggest-row">
                            <span className="muted small">Fitting presets:</span>
                            {fit.suggested_presets.map((key: string) => (
                              <button key={key} type="button" className="button small" onClick={() => setPreset(key)} data-testid={`convert-suggest-preset-${key}`}>
                                Use {key}s preset
                              </button>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )}

                {(preview?.warnings?.length > 0 || preview?.removed_duplicates?.length > 0 || preview?.missing_imagery?.length > 0) && (
                  <div className="cv-section">
                    <h3>Conversion notes</h3>
                    {preview?.warnings?.map((w: string, i: number) => <div className="cv-note" key={`w-${i}`}>{w}</div>)}
                    {preview?.removed_duplicates?.map((d: any, i: number) => (
                      <div className="cv-note" key={`d-${i}`}>Slide {d.slide_index} ({d.slide_kind}): {d.reason} ({d.removed_count} removed).</div>
                    ))}
                    {preview?.missing_imagery?.map((m: any, i: number) => (
                      <div className="cv-note" key={`m-${i}`}>Missing imagery: {m.scope}{m.slide_index ? ` ${m.slide_index}` : ''} - {m.key} ({m.reason}). Readable fallback mark <b>{m.fallback_mark || 'C&S'}</b> is shown instead of a broken or invented image.</div>
                    ))}
                  </div>
                )}

                <div className="cv-section">
                  <h3>Honest coverage</h3>
                  <div className="cv-coverage" data-testid="convert-coverage">{coverageLine}</div>
                </div>
              </div>

              <div className="cv-col cv-storyboard-col">
                <div className="cv-col-head">
                  <div><h3>Editable storyboard</h3><span className="muted small">{allScenes.length} native scenes from the saved source. Toggle scenes or override headlines; locked scenes stay included.</span></div>
                  <button type="button" className="button small" onClick={selectAllScenes} disabled={!allScenes.length || includedKeys === null} data-testid="convert-all-scenes">Include all scenes</button>
                </div>
                {loading && !preview && <div className="state-card">Compiling frozen evidence into native scenes...</div>}
                {error && (
                  <div className="warning error" data-testid="convert-error" data-code={error.code || ''}>
                    <b>{error.code === 'unsupported_source' ? 'Unsupported source' : error.code === 'blocked_evidence' ? 'Blocked / unavailable evidence' : error.code === 'copy_too_long' ? 'Copy does not fit mobile limits' : 'Cannot convert this source'}:</b> {error.error || error.message || 'Unknown conversion error'}
                    {error.details && Object.keys(error.details).length > 0 && <pre className="cv-error-details">{JSON.stringify(error.details, null, 2)}</pre>}
                  </div>
                )}
                {!error && allScenes.length > 0 && (
                  <div className="cv-storyboard" data-testid="convert-storyboard">
                    {allScenes.map((sc: any, index: number) => {
                      const included = includedSet.has(sc.key)
                      const original = originalHeadlines[sc.key] ?? sc.headline ?? ''
                      const value = Object.prototype.hasOwnProperty.call(overrides, sc.key) ? overrides[sc.key] : sc.headline
                      const dirtyHeadline = String(value || '').trim() !== String(original || '').trim()
                      return (
                        <div
                          key={sc.key}
                          className={`cv-scene-row ${included ? '' : 'excluded'} ${selectedKey === sc.key ? 'selected' : ''}`}
                          data-testid={`convert-scene-${safeId(sc.key)}`}
                          data-included={included ? 'true' : 'false'}
                          onClick={() => { if (included) selectStoryboardScene(sc) }}
                        >
                          <div className="cv-scene-top">
                            <label className="cv-scene-check" onClick={(e) => e.stopPropagation()}>
                              <input
                                type="checkbox" checked={included} disabled={Boolean(sc.locked)}
                                onChange={() => toggleScene(sc.key)}
                                data-testid={`convert-scene-checkbox-${safeId(sc.key)}`}
                                aria-label={`Include scene ${index + 1}: ${sc.label}`}
                              />
                            </label>
                            <div className="cv-scene-main">
                              <div className="cv-scene-title">
                                <span className="cv-scene-num">{String(index + 1).padStart(2, '0')}</span>
                                <b>{sc.label}</b>
                                <span className={`m9v-kind ${sc.kind}`}>{sc.kind}</span>
                                {sc.locked && <span className="m5-lock-pill">Locked source</span>}
                                {sc.pair_key && <span className="cv-pair-pill">Quiz/reveal pair</span>}
                              </div>
                              <div className="cv-scene-meta">
                                <span>{included && sc.start_frame != null ? `f${sc.start_frame}-${sc.end_frame - 1}` : 'not in video'} - {Number(sc.duration || sc.required_seconds || 0).toFixed(2)}s - min {Number(sc.required_seconds || 0).toFixed(2)}s</span>
                                <span>{sc.source_ref || sc.kind}</span>
                              </div>
                              <div className="cv-scene-summary">{sc.summary}</div>
                              {!sc.locked ? (
                                <div className="cv-headline-edit" onClick={(e) => e.stopPropagation()}>
                                  <label>
                                    <span>Storyboard headline override <em>{String(value || '').length}/{HEADLINE_LIMIT}</em></span>
                                    <input
                                      value={value || ''} maxLength={HEADLINE_LIMIT}
                                      onChange={(e) => setHeadline(sc.key, e.target.value)}
                                      placeholder={original}
                                      data-testid={`convert-headline-input-${safeId(sc.key)}`}
                                    />
                                  </label>
                                  {dirtyHeadline && <button type="button" className="button small" onClick={() => resetHeadline(sc.key)} data-testid={`convert-headline-reset-${safeId(sc.key)}`}>Reset</button>}
                                </div>
                              ) : <div className="muted small">Locked source copy is honored; unlock it in the source project to edit.</div>}
                            </div>
                          </div>
                        </div>
                      )
                    })}
                  </div>
                )}
              </div>

              <div className="cv-col cv-preview-col">
                <div className="cv-col-head">
                  <div><h3>Live preview</h3><span className="muted small">{totalFrames ? `${(totalFrames / fps).toFixed(2)}s - ${totalFrames} frames - 30 fps` : 'No fitted preview yet'}</span></div>
                </div>
                <div className="cv-phone" data-testid="convert-preview-frame">
                  {preview?.html ? (
                    <iframe
                      ref={iframeRef}
                      title="M9.5 converted reel preview"
                      srcDoc={preview.html}
                      sandbox="allow-scripts"
                      onLoad={() => setIframeReady(true)}
                      data-testid="convert-preview-iframe"
                    />
                  ) : (
                    <div className="cv-phone-empty">
                      {loading ? 'Building preview...' : error ? 'Preview unavailable for this source.' : fit && !fit.fits ? 'Fix the duration conflict or scene selection to load the preview. Nothing was omitted or truncated.' : 'Preview unavailable.'}
                    </div>
                  )}
                </div>
                <div className="cv-playback-row">
                  <button type="button" className="button small" onClick={() => setPlaying((p) => !p)} disabled={!preview?.html} data-testid="convert-preview-play">
                    {playing ? 'Pause preview' : 'Play preview'}
                  </button>
                  <span className="muted small" data-testid="convert-preview-clock">{totalFrames ? `frame ${clock + 1}/${totalFrames}` : 'frame 0/0'}</span>
                </div>
                {selectedScene && selectedScene.included && <div className="cv-preview-caption"><b>{selectedScene.label}</b><span>{selectedScene.summary}</span></div>}
                <div className="cv-preview-note">Preview uses the same deterministic M9.5 document, SVG/HTML stages and explicit frame clock as export. Selecting a scene pauses on its settled frame.</div>
                {createError && (
                  <div className="warning error" data-testid="convert-create-error" data-code={createError.code || ''}>
                    <b>Create failed ({createError.code || 'error'}):</b> {createError.error || createError.message}
                    {createError.details?.fit?.suggested_presets?.length > 0 && (
                      <div className="cv-suggest-row">
                        {createError.details.fit.suggested_presets.map((key: string) => (
                          <button key={key} type="button" className="button small" onClick={() => { setCreateError(null); setPreset(key) }}>Use {key}s preset</button>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>

            <div className="cv-modal-foot">
              <div className="cv-foot-note">
                {preview?.fit?.fits
                  ? `Will create a new independent reel: ${preview.fit.preset_label} - ${preview.fit.scene_count} scenes - ${preview.fit.allocated_frames} frames. Source project #${projectId} and its exports stay unchanged.`
                  : 'Create is blocked until the duration/readability conflict or source error is resolved. Nothing is silently omitted, truncated or auto-generated.'}
              </div>
              <div className="cv-foot-actions">
                <button type="button" className="button" onClick={onClose} disabled={creating} data-testid="convert-cancel-button">Cancel</button>
                <button
                  type="button" className="button primary"
                  onClick={() => void createReel()}
                  disabled={creating || loading || !preview?.fit?.fits || !!error}
                  data-testid="convert-create-button"
                >
                  {creating ? 'Creating reel...' : preview?.existing_match ? `Create Reel (opens existing #${preview.existing_match.id})` : 'Create Reel'}
                </button>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
