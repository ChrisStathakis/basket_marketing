import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'

/* M9.6 Video Template Library: searchable 20-template library connected to the
   90-idea registry, real rendered template previews, live native template
   preview and creation of editable M9.4 compositions. Local only. */

type Json = Record<string, any>
const LIB_API = '/studio-api/v1/m9/templates'

function vtCookie(name: string): string {
  const value = document.cookie.split('; ').find((row) => row.startsWith(name + '='))
  return value ? decodeURIComponent(value.split('=').slice(1).join('=')) : ''
}
async function vtGet(path: string): Promise<{ ok: boolean; status: number; data: any }> {
  const response = await fetch(path, { credentials: 'same-origin', cache: 'no-store' })
  const text = await response.text()
  let data: any = null
  try { data = text ? JSON.parse(text) : null } catch { data = { error: text } }
  return { ok: response.ok, status: response.status, data }
}
async function vtPost(path: string, payload: unknown): Promise<{ ok: boolean; status: number; data: any }> {
  const response = await fetch(path, {
    method: 'POST', credentials: 'same-origin',
    headers: { 'X-CSRFToken': vtCookie('csrftoken'), 'Content-Type': 'application/json' },
    body: JSON.stringify(payload ?? {}),
  })
  const text = await response.text()
  let data: any = null
  try { data = text ? JSON.parse(text) : null } catch { data = { error: text } }
  return { ok: response.ok, status: response.status, data }
}
function vtNavigate(path: string) {
  window.history.pushState({}, '', path)
  window.dispatchEvent(new PopStateEvent('popstate'))
}
function vtClock(frame: number, fps = 30): string {
  const sec = Math.max(0, frame / fps)
  return `${Math.floor(sec / 60)}:${String((sec % 60).toFixed(2)).padStart(5, '0')}`
}

export function M9VideoTemplatesPage() {
  const initialIdea = typeof window !== 'undefined' ? new URLSearchParams(window.location.search).get('idea') || '' : ''
  const [q, setQ] = useState('')
  const [series, setSeries] = useState('')
  const [duration, setDuration] = useState('')
  const [adaptation, setAdaptation] = useState('')
  const [tag, setTag] = useState('')
  const [ideaId, setIdeaId] = useState(initialIdea)
  const [library, setLibrary] = useState<any>({ templates: [], summary: {}, idea_context: null })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selectedId, setSelectedId] = useState('')
  const [detail, setDetail] = useState<any>(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [selectedIdeaId, setSelectedIdeaId] = useState(initialIdea)
  const [durationSeconds, setDurationSeconds] = useState<number | ''>('')
  const [style, setStyle] = useState('editorial')
  const [fixtureId, setFixtureId] = useState('')
  const [fixtures, setFixtures] = useState<any[]>([])
  const [preview, setPreview] = useState<any>(null)
  const [previewError, setPreviewError] = useState<any>(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [creating, setCreating] = useState(false)
  const [createError, setCreateError] = useState<any>(null)
  const [playing, setPlaying] = useState(true)
  const [clock, setClock] = useState(0)
  const [iframeReady, setIframeReady] = useState(false)
  const iframeRef = useRef<HTMLIFrameElement | null>(null)
  const previewSeq = useRef(0)
  const detailForRef = useRef('')

  const loadLibrary = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const params = new URLSearchParams()
      if (q.trim()) params.set('q', q.trim())
      if (series) params.set('series', series)
      if (duration) params.set('duration', duration)
      if (adaptation) params.set('adaptation', adaptation)
      if (tag) params.set('tag', tag)
      if (ideaId) params.set('idea_id', ideaId)
      const res = await vtGet(`${LIB_API}/?${params.toString()}`)
      if (!res.ok || !res.data?.ok) throw new Error(res.data?.error || `Library failed (HTTP ${res.status})`)
      setLibrary(res.data)
      const list: any[] = res.data.templates || []
      if (!selectedId && list.length) setSelectedId(res.data.idea_context?.recommended_templates?.[0] || list[0].key)
      else if (selectedId && !list.some((t) => t.key === selectedId) && list.length) setSelectedId(res.data.idea_context?.recommended_templates?.[0] || list[0].key)
    } catch (exc: any) { setError(String(exc?.message || exc)) }
    finally { setLoading(false) }
  }, [q, series, duration, adaptation, tag, ideaId, selectedId])

  useEffect(() => {
    const timer = window.setTimeout(() => { void loadLibrary() }, 220)
    return () => window.clearTimeout(timer)
  }, [loadLibrary])

  /* Load facets/options (confirmed fixture candidates from local M3 options). */
  useEffect(() => {
    let alive = true
    void vtGet('/studio-api/v1/m3/options/').then((res) => {
      if (!alive || !res.ok || !res.data?.weeks) return
      const seen = new Set<number>(); const out: any[] = []
      for (const wk of res.data.weeks || []) for (const g of wk.games || []) {
        if (!seen.has(Number(g.id))) { seen.add(Number(g.id)); out.push(g) }
      }
      setFixtures(out.slice(0, 80))
    })
    return () => { alive = false }
  }, [])

  /* Load selected template detail (compatible ideas, default controls). */
  useEffect(() => {
    if (!selectedId) { setDetail(null); return }
    let alive = true
    setDetailLoading(true); setCreateError(null)
    void vtGet(`${LIB_API}/${selectedId}/`).then((res) => {
      if (!alive) return
      if (res.ok && res.data?.ok) {
        setDetail(res.data)
        const d = res.data.default_controls || {}
        const compatible: any[] = res.data.compatible_ideas || []
        const preferred = ideaId && compatible.some((i) => Number(i.id) === Number(ideaId)) ? Number(ideaId) : (compatible.find((i) => i.recommended)?.id || compatible[0]?.id || d.idea_id || '')
        const isNewTemplate = detailForRef.current !== selectedId
        if (isNewTemplate) {
          detailForRef.current = selectedId
          setSelectedIdeaId(String(preferred || ''))
          setDurationSeconds(Number(d.duration_seconds || res.data.template?.default_seconds || 30))
          setFixtureId(''); setPreview(null); setPreviewError(null); setCreateError(null)
        } else if (ideaId && preferred && Number(selectedIdeaId) !== Number(preferred) && compatible.some((i) => Number(i.id) === Number(ideaId))) {
          setSelectedIdeaId(String(preferred))
          const allowed = res.data.template?.durations || []
          if (!allowed.includes(Number(durationSeconds))) setDurationSeconds(Number(d.default_seconds || allowed[0] || 30))
        }
      } else setDetail({ error: res.data?.error || `Detail failed (HTTP ${res.status})` })
      setDetailLoading(false)
    })
    return () => { alive = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId, ideaId])

  const selectedTemplate = useMemo(() => (library.templates || []).find((t: any) => t.key === selectedId) || detail?.template || null, [library.templates, selectedId, detail])
  const compatibleIdeas: any[] = detail?.compatible_ideas || []
  const needsFixture = useMemo(() => ['T06', 'T07', 'T18'].includes(selectedId), [selectedId])

  /* Live preview auto-load. */
  useEffect(() => {
    if (!selectedId || !selectedIdeaId || !durationSeconds) return
    const seq = ++previewSeq.current
    const timer = window.setTimeout(async () => {
      setPreviewLoading(true); setPreviewError(null)
      const payload: Json = { template_id: selectedId, idea_id: Number(selectedIdeaId), duration_seconds: Number(durationSeconds), style }
      if (fixtureId) payload.fixture_id = Number(fixtureId)
      const res = await vtPost(`${LIB_API}/preview/`, payload)
      if (seq !== previewSeq.current) return
      if (res.ok && res.data?.ok) { setPreview(res.data); setIframeReady(false); setPlaying(true) }
      else { setPreview(null); setPreviewError(res.data || { error: `Preview failed (HTTP ${res.status})`, code: 'preview_failed' }) }
      setPreviewLoading(false)
    }, 320)
    return () => window.clearTimeout(timer)
  }, [selectedId, selectedIdeaId, durationSeconds, style, fixtureId])

  /* Play the real deterministic preview iframe. */
  useEffect(() => {
    if (!iframeReady || !preview?.html || !playing) return
    const total = Math.max(1, Number(preview.meta?.total_frames) || 1)
    const started = performance.now(); let raf = 0; let lastPost = -1; let lastClock = -1
    const tick = (now: number) => {
      const frame = Math.floor(((now - started) / 1000) * 30) % total
      if (frame !== lastPost) { lastPost = frame; iframeRef.current?.contentWindow?.postMessage({ type: 'm9-frame', frame }, '*') }
      if (frame !== lastClock && Math.floor(now / 200) !== Math.floor((now - 16) / 200)) { lastClock = frame; setClock(frame) }
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [iframeReady, preview?.html, playing])

  useEffect(() => {
    const onMsg = (ev: MessageEvent) => { if (ev.data?.type === 'm9-ready') setIframeReady(true) }
    window.addEventListener('message', onMsg)
    return () => window.removeEventListener('message', onMsg)
  }, [])

  function jumpToScene(sc: any) {
    const total = Math.max(1, Number(preview?.meta?.total_frames) || 1)
    const frame = Math.max(0, Math.min(total - 1, Number(sc.start_frame || 0) + Math.min(Number(sc.frames || 1) - 2, Math.floor(Number(sc.frames || 1) * 0.78))))
    setPlaying(false); setClock(frame)
    iframeRef.current?.contentWindow?.postMessage({ type: 'm9-frame', frame }, '*')
  }

  async function createComposition() {
    if (creating || !preview || previewError) return
    setCreating(true); setCreateError(null)
    const payload: Json = { template_id: selectedId, idea_id: Number(selectedIdeaId), duration_seconds: Number(durationSeconds), style }
    if (fixtureId) payload.fixture_id = Number(fixtureId)
    try {
      const res = await vtPost(`${LIB_API}/create/`, payload)
      if (res.ok && res.data?.ok) {
        try { sessionStorage.setItem('m9studio:notice', res.data.message || 'Template composition created.') } catch { /* ignore */ }
        vtNavigate(res.data.editor_url || `/video/${res.data.composition?.id}`)
      } else { setCreateError(res.data || { error: `Create failed (HTTP ${res.status})`, code: 'create_failed' }); setCreating(false) }
    } catch (exc: any) { setCreateError({ error: String(exc?.message || exc), code: 'network_error' }); setCreating(false) }
  }

  const summary = library.summary || {}
  const ideaContext = library.idea_context
  const matrix = summary.matrix_counts || {}
  const activeIdea = compatibleIdeas.find((i) => Number(i.id) === Number(selectedIdeaId))

  return (
    <div data-testid="video-templates-page" className="vt-page">
      <div className="page-head">
        <div>
          <div className="eyebrow">M9.6 Video Template Library · 20 reusable native video formats</div>
          <h1>Video Templates</h1>
          <p>Search 20 evidence-driven video templates connected to the 90-idea registry. Preview real rendered samples, switch ideas or alternate templates, control duration/style/fixture, then create an editable M9.4 composition for timeline editing, revisions and silent MP4 export. Local only; factual labels, quiz secrecy, locked content and safe zones are preserved.</p>
        </div>
        <div className="page-action">
          <a className="button" href="/video" onClick={(e) => { e.preventDefault(); vtNavigate('/video') }}>Video Studio</a>
          <a className="button" href={library.matrix_urls?.json || '#'} target="_blank" rel="noreferrer" data-testid="matrix-json-link">Matrix JSON</a>
          <a className="button" href={library.matrix_urls?.csv || '#'} target="_blank" rel="noreferrer" data-testid="matrix-csv-link">Matrix CSV</a>
        </div>
      </div>

      <div className="vt-stats">
        <div><span>Templates</span><b>{summary.template_count ?? 20}</b><small>all 20 implemented</small></div>
        <div><span>Idea coverage</span><b>{matrix.compatible ?? '—'} / {matrix.registered ?? 90}</b><small>compatible after real compiler check</small></div>
        <div><span>Actually available</span><b>{matrix.actually_available ?? '—'} / 90</b><small>frozen snapshot evidence</small></div>
        <div><span>Template renders</span><b>{matrix.actually_rendered ?? 0} ideas · {matrix.templates_with_full_render ?? 0}/20 full</b><small>bulk 540x960 24fps + full 1080x1920 exports</small></div>
        <div><span>Filtered</span><b>{summary.filtered_count ?? 0}</b><small>{loading ? 'refreshing library…' : 'templates in view'}</small></div>
      </div>

      <div className="panel vt-filters">
        <label className="vt-search"><span>Search templates, tags, components</span><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. quiz, scatter, top 5, career, ranking race…" data-testid="template-search" /></label>
        <label><span>Series theme</span><select value={series} onChange={(e) => setSeries(e.target.value)} data-testid="filter-series"><option value="">Both themes</option><option value="wednesday">Wednesday · orange</option><option value="sunday">Sunday · blue</option></select></label>
        <label><span>Duration</span><select value={duration} onChange={(e) => setDuration(e.target.value)} data-testid="filter-duration"><option value="">Any duration</option>{(summary.duration_options || [15, 20, 25, 30, 45, 60]).map((d: number) => <option key={d} value={d}>{d}s</option>)}</select></label>
        <label><span>Mode</span><select value={adaptation} onChange={(e) => setAdaptation(e.target.value)} data-testid="filter-adaptation"><option value="">All templates</option><option value="idea_driven">Idea-driven</option><option value="quiz">Quiz</option><option value="bundle">Bundle show</option><option value="fixture">Fixture-based</option></select></label>
        <label><span>Tag</span><select value={tag} onChange={(e) => setTag(e.target.value)} data-testid="filter-tag"><option value="">Any tag</option>{(summary.all_tags || []).map((t: string) => <option key={t} value={t}>{t}</option>)}</select></label>
        <label><span>Connected idea</span><input value={ideaId} onChange={(e) => setIdeaId(e.target.value.replace(/[^0-9]/g, ''))} placeholder="Idea # (1–90)" data-testid="filter-idea-id" /></label>
        {(q || series || duration || adaptation || tag || ideaId) && <button className="button small" onClick={() => { setQ(''); setSeries(''); setDuration(''); setAdaptation(''); setTag(''); setIdeaId('') }} data-testid="clear-filters">Clear filters</button>}
      </div>

      {ideaContext && (
        <div className="warning vt-idea-context" data-testid="idea-context" data-idea-id={ideaContext.id}>
          <b>Connected to Ideas Library: idea #{ideaContext.id} · {ideaContext.title}</b> ({ideaContext.series}{ideaContext.blocker_reason ? ` · ${ideaContext.blocker_reason}` : ''}). Supported templates: {ideaContext.supported_templates?.join(', ') || 'none'}; recommended: <b>{ideaContext.recommended_templates?.join(', ') || 'none'}</b>. Showing compatible templates only. <a href={`/ideas/${ideaContext.id}`} onClick={(e) => { e.preventDefault(); vtNavigate(`/ideas/${ideaContext.id}`) }}>Open idea</a>
        </div>
      )}
      {error && <div className="warning error" data-testid="library-error">{error}</div>}

      <div className="vt-layout">
        <div className="vt-grid-wrap">
          {loading && !(library.templates || []).length ? <div className="state-card">Loading the Video Template Library…</div> : (library.templates || []).length === 0 ? (
            <div className="state-card" data-testid="templates-empty"><strong>No templates match these filters.</strong>Clear a filter or search for another tag/component. {ideaContext ? `Idea #${ideaContext.id} has supported templates: ${(ideaContext.supported_templates || []).join(', ') || 'none'}.` : ''}</div>
          ) : (
            <div className="vt-grid" data-testid="template-grid">
              {(library.templates || []).map((t: any) => (
                <article className={`vt-card ${selectedId === t.key ? 'selected' : ''}`} key={t.key} data-testid={`template-card-${t.key}`} data-template-id={t.key} onClick={() => setSelectedId(t.key)}>
                  <div className="vt-poster">
                    <img src={t.poster_url} alt={`${t.id} ${t.title} sample preview`} loading="lazy" onError={(e) => { (e.currentTarget as HTMLImageElement).style.display = 'none' }} />
                    <span className="vt-badge">{t.id}</span><span className={`vt-series ${t.series_scope}`}>{t.series_scope === 'both' ? 'WED + SUN' : t.series_scope === 'wednesday' ? 'WEDNESDAY' : 'SUNDAY'}</span>
                  </div>
                  <div className="vt-card-body">
                    <div className="vt-card-title"><h3>{t.title}</h3><span>{t.default_seconds}s default</span></div>
                    <p>{t.description}</p>
                    <div className="vt-chip-row">
                      {(t.durations || []).map((d: number) => <span className="vt-chip" key={d}>{d}s</span>)}
                      {(t.tags || []).slice(0, 4).map((tg: string) => <span className="vt-chip soft" key={tg}>{tg}</span>)}
                      {ideaId && t.recommended_for_idea && <span className="vt-chip rec">Recommended for idea #{ideaId}</span>}
                      {ideaId && t.compatible_with_idea && !t.recommended_for_idea && <span className="vt-chip">Compatible</span>}
                    </div>
                    <div className="vt-card-foot"><span>{t.supported_idea_count ?? 0} ideas supported · {t.recommended_idea_count ?? 0} recommended</span><button className="button small" type="button" onClick={(e) => { e.stopPropagation(); setSelectedId(t.key) }} data-testid={`open-template-${t.key}`}>Open template</button></div>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>

        <aside className="panel vt-detail" data-testid="template-detail" data-template-id={selectedId}>
          {!selectedTemplate ? <div className="state-card">Select a template to preview and create an editable video.</div> : (
            <>
              <div className="vt-detail-head"><div><div className="eyebrow">{selectedTemplate.id} · {selectedTemplate.adaptation}</div><h2>{selectedTemplate.title}</h2></div><span className={`vt-series ${selectedTemplate.series_scope}`}>{selectedTemplate.series_scope}</span></div>
              <p className="small">{selectedTemplate.description}</p>
              {detailLoading && <div className="muted small">Loading compatible ideas…</div>}
              {detail?.error && <div className="warning error">{detail.error}</div>}
              <div className="vt-controls">
                <label><span>Idea ({compatibleIdeas.length} compatible)</span>
                  <select value={selectedIdeaId} onChange={(e) => setSelectedIdeaId(e.target.value)} data-testid="template-idea-select">
                    {compatibleIdeas.length === 0 && <option value={selectedIdeaId}>Idea #{selectedIdeaId}</option>}
                    {compatibleIdeas.map((i: any) => <option key={i.id} value={i.id}>#{i.id} {i.recommended ? '★ ' : ''}{i.title} ({i.chart_type}{i.available === false ? ' · blocked' : ''})</option>)}
                  </select>
                </label>
                <div className="vt-control-row">
                  <label><span>Duration</span><select value={durationSeconds} onChange={(e) => setDurationSeconds(Number(e.target.value))} data-testid="template-duration-select">{(selectedTemplate.durations || []).map((d: number) => <option key={d} value={d}>{d}s{d === selectedTemplate.default_seconds ? ' (default)' : ''}</option>)}</select></label>
                  <label><span>Animation style</span><select value={style} onChange={(e) => setStyle(e.target.value)} data-testid="template-style-select"><option value="editorial">Editorial Classic</option><option value="punchy">Punchy Social</option><option value="cinematic">Cinematic Calm</option></select></label>
                </div>
                {needsFixture && (
                  <label><span>Confirmed upcoming fixture (optional auto = top-ranked verified fixture)</span>
                    <select value={fixtureId} onChange={(e) => setFixtureId(e.target.value)} data-testid="template-fixture-select">
                      <option value="">Auto · top-ranked confirmed upcoming fixture</option>
                      {fixtures.map((f: any) => <option key={f.id} value={f.id}>#{f.id} {f.home_short} vs {f.away_short} · {f.date} · R{f.round}</option>)}
                    </select>
                  </label>
                )}
              </div>
              {activeIdea && <div className="vt-active-idea" data-testid="active-idea-info"><b>#{activeIdea.id} {activeIdea.title}</b><span>{activeIdea.series} · {activeIdea.chart_type} · {activeIdea.entity_type}{activeIdea.recommended ? ' · recommended template' : ''}{activeIdea.durations?.length ? ` · durations ${activeIdea.durations.join('/')}s` : ''}</span></div>}
              <div className="vt-detail-links"><a href={`/ideas/${selectedIdeaId}`} onClick={(e) => { e.preventDefault(); vtNavigate(`/ideas/${selectedIdeaId}`) }} data-testid="open-idea-link">Open in Ideas Library</a>{selectedTemplate.preview_video_url && <a href={selectedTemplate.preview_video_url} target="_blank" rel="noreferrer" data-testid="sample-video-link">Open rendered template sample MP4</a>}</div>

              <div className="vt-preview-top"><h3>Real template preview</h3><span className="muted small">{preview?.fit ? `${preview.fit.duration_seconds}s · ${preview.fit.target_frames} frames · ${preview.fit.scene_count} scenes · exact 30fps` : previewLoading ? 'Compiling native preview…' : previewError ? 'Blocked / conflict' : ''}</span></div>
              <div className="vt-preview-box">
                {preview?.html ? (
                  <div className="vt-phone">
                    <iframe ref={iframeRef} title={`${selectedTemplate.id} live native preview`} srcDoc={preview.html} sandbox="allow-scripts" onLoad={() => setIframeReady(true)} data-testid="template-preview-iframe" />
                  </div>
                ) : <div className="vt-preview-empty" data-testid="template-preview-placeholder">{previewLoading ? 'Building native template preview…' : previewError ? 'Preview blocked by the error below.' : 'Choose an idea and duration to preview.'}</div>}
                <div className="vt-preview-side">
                  <div className="vt-play-row"><button className="button small" onClick={() => setPlaying((p) => !p)} disabled={!preview?.html} data-testid="template-preview-play">{playing ? 'Pause preview' : 'Play preview'}</button><span className="muted small" data-testid="template-preview-clock">{preview?.meta?.total_frames ? `${vtClock(clock)} · frame ${clock + 1}/${preview.meta.total_frames}` : 'frame 0/0'}</span></div>
                  {previewError && <div className="warning error" data-testid="template-preview-error" data-code={previewError.code || ''}><b>{previewError.code === 'blocked_evidence' ? 'Blocked evidence' : previewError.code === 'duration_conflict' ? 'Duration/readability conflict' : previewError.code === 'incompatible_idea' ? 'Incompatible idea/template' : 'Cannot preview'}:</b> {previewError.error || previewError.message || 'Unknown error'}</div>}
                  {preview?.scenes && <div className="vt-scene-list" data-testid="template-scene-list">{preview.scenes.map((sc: any) => <button key={sc.id} type="button" className="vt-scene-row" onClick={() => jumpToScene(sc)} data-testid={`template-scene-${sc.id}`}><span>{sc.kind}</span><b>{sc.label}</b><small>{Number(sc.duration).toFixed(2)}s · f{sc.start_frame}–{sc.end_frame - 1} · {sc.stage_type || sc.kind}</small></button>)}</div>}
                  {preview?.evidence && <div className="vt-evidence" data-testid="template-evidence"><b>Pinned evidence · idea #{preview.idea.id}</b><span>{preview.evidence.headline}</span><small>{preview.evidence.sample_text} · {preview.evidence.units}</small></div>}
                  {preview?.warnings?.map((w: string, i: number) => <div className="vt-note" key={i}>{w}</div>)}
                </div>
              </div>
              {createError && <div className="warning error" data-testid="template-create-error" data-code={createError.code || ''}><b>Create failed ({createError.code || 'error'}):</b> {createError.error || createError.message}</div>}
              <div className="vt-actions">
                <span className="muted small">Creates an independent editable composition pinned to snapshot #{preview?.source_meta?.source_snapshot_id ?? '5'}; data refresh is disabled in the editor, while copy/timing/style/locks/revisions/export remain editable.</span>
                <button className="button primary" onClick={() => void createComposition()} disabled={creating || previewLoading || !preview || !!previewError} data-testid="template-create-button">{creating ? 'Creating…' : 'Create editable video'}</button>
              </div>
              <details className="vt-details"><summary>Template components, scene order & idea compatibility</summary>
                <div className="small" style={{ marginTop: 6 }}><b>Components:</b> {(selectedTemplate.components || []).join(', ')}</div>
                <div className="small"><b>Scene order:</b> {(selectedTemplate.scene_order || []).join(' → ')}</div>
                <div className="small"><b>Evidence requirements:</b> {(selectedTemplate.evidence_requirements || []).join(' ')}</div>
                <div className="small"><b>Hook:</b> {selectedTemplate.hook_description} · <b>Closing:</b> {selectedTemplate.closing_question}</div>
                {detail?.template?.full_production_render && <div className="small">Full production render: {detail.template.full_production_render.status} · {detail.template.full_production_render.frames} frames · {detail.template.full_production_render.render_seconds}s</div>}
              </details>
            </>
          )}
        </aside>
      </div>
    </div>
  )
}
