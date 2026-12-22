import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { AudioLibraryManager, loadAudioAssets, assetOptionLabel } from './audio_library'
import { AudioPreviewEngine, dbToGain } from './audio_preview'

/* M9.4 Video Studio: editable compositions, live deterministic preview,
   frame-accurate timeline, explicit data refresh, revisions and bounded export.
   Local only: no publishing, uploads, audio, external calls or M9.5 scope. */

type Json = Record<string, any>

const API = '/studio-api/v1/m9/studio'
const EXPORT_PROFILES = [
  { key: 'vertical_1080x1920_30', label: 'Vertical 1080×1920 · 30 fps (default)', width: 1080, height: 1920, fps: 30, crf: 19, description: 'Default full-resolution vertical Reel: native 1080×1920 layout at CFR 30 fps, H.264 High yuv420p CRF 19, faststart, silent by default (optional AAC stereo 48 kHz).' },
  { key: 'vertical_1080x1920_60', label: 'Vertical 1080×1920 · 60 fps', width: 1080, height: 1920, fps: 60, crf: 20, description: 'Full-resolution vertical Reel at CFR 60 fps (smooth 60 Hz sampling of the same deterministic timeline), H.264 High yuv420p CRF 20, faststart, silent by default.' },
  { key: 'draft_540x960_24', label: 'Draft 540×960 · 24 fps', width: 540, height: 960, fps: 24, crf: 21, description: 'Fast draft/QA profile: scaled 540×960 portrait at CFR 24 fps, H.264 High yuv420p CRF 21, faststart, silent by default.' },
  { key: 'square_1080x1080_30', label: 'Square 1080×1080 · 30 fps', width: 1080, height: 1080, fps: 30, crf: 19, description: 'Square 1:1 export at CFR 30 fps. The full 1080×1920 composition is scaled to fit (contain) and centered on the themed background so no evidence or footer is cropped.' },
  { key: 'feed_1080x1350_30', label: 'Feed 1080×1350 · 30 fps', width: 1080, height: 1350, fps: 30, crf: 19, description: 'Feed 4:5 export at CFR 30 fps. The full 1080×1920 composition is scaled to fit (contain) and centered on the themed background so no evidence or footer is cropped.' },
] as const
const EXPORT_CRF_RANGE = [18, 21] as const
const EXPORT_ACTIVE_STATUSES = ['queued', 'preparing', 'rendering', 'encoding', 'validating']
function isActiveRender(r: any): boolean { return Boolean(r && EXPORT_ACTIVE_STATUSES.includes(r.status)) }
function profileSpecFor(key: string): any { return EXPORT_PROFILES.find((p) => p.key === key) || EXPORT_PROFILES[0] }
function fmtEtaShort(seconds: any): string {
  if (seconds === null || seconds === undefined) return ''
  const total = Math.max(0, Math.round(Number(seconds) || 0))
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`
}
function renderStatusLabel(status: string | null | undefined): string {
  const map: Record<string, string> = { queued: 'Queued', preparing: 'Preparing', rendering: 'Rendering', encoding: 'Encoding', validating: 'Validating', completed: 'Completed', failed: 'Failed', cancelled: 'Cancelled' }
  return map[String(status || '')] || String(status || 'Queued')
}
const COPY_LIMITS: Record<string, number> = { kicker: 48, headline: 92, subhead: 190, takeaway: 210, question: 170, footer_source: 140, footer_meta: 170 }
const COPY_LABELS: Record<string, string> = { kicker: 'Kicker', headline: 'Headline / title', subhead: 'Subtitle / context', takeaway: 'Takeaway', question: 'Closing question', footer_source: 'Footer source line', footer_meta: 'Footer sample / units line' }

function clone<T>(value: T): T { return JSON.parse(JSON.stringify(value)) as T }
function go(path: string) { window.history.pushState({}, '', path); window.dispatchEvent(new PopStateEvent('popstate')) }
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
async function postRaw(path: string, payload?: unknown): Promise<{ ok: boolean; status: number; data: any }> {
  const response = await fetch(path, {
    method: 'POST', credentials: 'same-origin',
    headers: { 'X-CSRFToken': getCookie('csrftoken'), 'Content-Type': 'application/json' },
    body: JSON.stringify(payload ?? {}),
  })
  const text = await response.text()
  let data: any = null
  try { data = text ? JSON.parse(text) : null } catch { data = { error: text } }
  return { ok: response.ok, status: response.status, data }
}
function uid(prefix: string): string { return `${prefix}-${Math.random().toString(36).slice(2, 10)}` }
function fmtClock(seconds: number): string {
  const s = Math.max(0, Number(seconds) || 0)
  const mins = Math.floor(s / 60)
  const rest = s - mins * 60
  return `${mins}:${rest.toFixed(2).padStart(5, '0')}`
}
function fmtWhen(value: string | null | undefined): string {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return value
  return d.toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}
type EditorDraft = { scenes: any[]; controls: Json; audio: Json }
function defaultAudio(): Json { return { schema: 1, enabled: false, master_gain_db: 0, music: null, narration: null, effects: [] } }
function audioOf(c: any): Json { return c?.audio?.plan ? clone(c.audio.plan) : defaultAudio() }
function fpOf(d: EditorDraft): string { return JSON.stringify({ scenes: d.scenes, controls: d.controls, audio: d.audio }) }
const KIND_OPTIONS = [['hook', 'Hook'], ['data', 'Data Story'], ['close', 'Takeaway & Question'], ['text', 'Text Card']] as const
const EASING_OPTIONS = [['ease-out-cubic', 'Ease out cubic (default)'], ['ease-in-out-cubic', 'Ease in-out cubic'], ['ease-out-quint', 'Ease out quint'], ['ease-in-out-quad', 'Ease in-out quad'], ['linear', 'Linear']] as const
const TRANSITION_OPTIONS = [['cut', 'Cut'], ['fade', 'Fade'], ['slide-left', 'Slide from right'], ['slide-right', 'Slide from left'], ['slide-up', 'Slide up'], ['zoom', 'Zoom settle']] as const
const COLOR_FIELDS: Array<[string, string]> = [
  ['bg_color', 'Background'], ['surface_color', 'Surface'], ['primary_color', 'Primary'], ['highlight_color', 'Highlight'],
  ['secondary_color', 'Secondary'], ['text_color', 'Text'], ['muted_color', 'Muted'], ['grid_color', 'Grid'],
]

/* -------------------------------------------------------------------------- */
/* Dashboard                                                                  */
/* -------------------------------------------------------------------------- */

export function M9VideoDashboardPage() {
  const [templates, setTemplates] = useState<any[]>([])
  const [compositions, setCompositions] = useState<any[]>([])
  const [galleryUrl, setGalleryUrl] = useState('/studio-exports/m9/prototypes/M9_2026-12-21_prototypes_v2/gallery.html')
  const [queueInfo, setQueueInfo] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState('')
  const [newTemplate, setNewTemplate] = useState('V01')
  const [newName, setNewName] = useState('')
  const [renameId, setRenameId] = useState<number | null>(null)
  const [renameValue, setRenameValue] = useState('')
  const [last, setLast] = useState<{ id: number; name: string } | null>(null)

  const load = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const [tpl, comps, queue] = await Promise.all([
        getJSON<any>(`${API}/templates/`), getJSON<any>(`${API}/compositions/`),
        getJSON<any>('/studio-api/v1/m9/export-center/').catch(() => null),
      ])
      setTemplates(tpl.templates || [])
      if (tpl.approved_gallery_url) setGalleryUrl(tpl.approved_gallery_url)
      setCompositions(comps.compositions || [])
      setQueueInfo(queue)
    } catch (e: any) { setError(String(e?.message || e)) } finally { setLoading(false) }
  }, [])

  useEffect(() => {
    void load()
    try {
      const raw = localStorage.getItem('m9studio:last')
      if (raw) setLast(JSON.parse(raw))
    } catch { /* ignore */ }
  }, [load])

  async function createComposition(templateKey: string, explicitName?: string) {
    setBusy(`new-${templateKey}`); setError(''); setNotice('')
    try {
      const payload: Json = { template_key: templateKey }
      const name = explicitName ?? (newTemplate === templateKey ? newName.trim() : '')
      if (name) payload.name = name
      const res = await postRaw(`${API}/compositions/`, payload)
      if (!res.ok || !res.data?.ok) throw new Error(res.data?.error || `HTTP ${res.status}`)
      const c = res.data.composition
      try { localStorage.setItem('m9studio:last', JSON.stringify({ id: c.id, name: c.name })) } catch { /* ignore */ }
      go(res.data.editor_url || `/video/${c.id}`)
    } catch (e: any) { setError(String(e?.message || e)) } finally { setBusy('') }
  }

  async function renameComposition(id: number) {
    const name = renameValue.trim()
    if (!name) { setError('A composition name is required.'); return }
    setBusy(`rename-${id}`); setError(''); setNotice('')
    try {
      const res = await postRaw(`${API}/compositions/${id}/rename/`, { name })
      if (!res.ok || !res.data?.ok) throw new Error(res.data?.error || `HTTP ${res.status}`)
      setCompositions((prev) => prev.map((c) => c.id === id ? res.data.composition : c))
      setRenameId(null); setNotice(`Renamed to “${name}”.`)
    } catch (e: any) { setError(String(e?.message || e)) } finally { setBusy('') }
  }

  async function duplicateComposition(id: number) {
    setBusy(`dup-${id}`); setError(''); setNotice('')
    try {
      const res = await postRaw(`${API}/compositions/${id}/duplicate/`, {})
      if (!res.ok || !res.data?.ok) throw new Error(res.data?.error || `HTTP ${res.status}`)
      const c = res.data.composition
      setCompositions((prev) => [c, ...prev])
      if (!renameId) {
        // keep the user on the dashboard and surface the new duplicate in the list
        setRenameId(c.id); setRenameValue(c.name)
      }
      setNotice(`Duplicated as #${c.id} “${c.name}”.`)
    } catch (e: any) { setError(String(e?.message || e)) } finally { setBusy('') }
  }

  const lastExists = useMemo(() => last && compositions.some((c) => c.id === last.id), [last, compositions])
  const lastComp = useMemo(() => last ? compositions.find((c) => c.id === last.id) : null, [last, compositions])

  return (
    <div data-testid="video-dashboard">
      <div className="page-head">
        <div>
          <div className="eyebrow">M9.4 Video Studio · Timeline Editor</div>
          <h1>Video Studio &amp; Timeline Editor</h1>
          <p>Editable compositions for the six approved Wednesday and Sunday video formats plus converted/template/library Reels. Pin the validated snapshot, edit scenes and timing, preview the deterministic frame engine, refresh data explicitly, opt in to local audio, and queue MP4 exports (vertical 1080×1920 30/60 fps, draft 540×960 24 fps, square 1080×1080, feed 1080×1350 30 fps) through the persistent local render worker and Export Center.</p>
        </div>
        <div className="page-action">
          <a className="button primary" href="/exports" data-testid="open-export-center">Export Center &amp; Render Queue{queueInfo?.counts ? ` · ${Number(queueInfo.counts.active || 0)} active / ${Number(queueInfo.counts.queued || 0)} queued` : ''}</a>
          <a className="button primary" href="/video/templates" onClick={(e) => { e.preventDefault(); window.history.pushState({}, '', '/video/templates'); window.dispatchEvent(new PopStateEvent('popstate')) }} data-testid="open-template-library">Video Templates Library</a>
          <a className="button" href="/video/audio" onClick={(e) => { e.preventDefault(); window.history.pushState({}, '', '/video/audio'); window.dispatchEvent(new PopStateEvent('popstate')) }} data-testid="open-audio-library">Audio Library</a>
          <a className="button" href={galleryUrl} target="_blank" rel="noreferrer" data-testid="approved-gallery-link">Open approved M9.3 v2 gallery ↗</a>
        </div>
      </div>

      {error && <div className="warning-stack"><div className="warning error" data-testid="dashboard-error">{error}</div></div>}
      {notice && <div className="warning-stack"><div className="warning" data-testid="dashboard-notice">{notice}</div></div>}

      <div className="panel m9v-new-panel">
        <div className="panel-head"><h2>New editable composition</h2><span>Pinned snapshot · no external calls</span></div>
        <div className="m9v-new-row">
          <label>Template
            <select value={newTemplate} onChange={(e) => setNewTemplate(e.target.value)} data-testid="new-template-select">
              {templates.map((t) => <option key={t.key} value={t.key}>{t.key} · {t.short_title} ({t.series})</option>)}
            </select>
          </label>
          <label className="m9v-grow">Name (optional)
            <input value={newName} onChange={(e) => setNewName(e.target.value)} placeholder="e.g. Wednesday preview — 22 Dec" maxLength={240} data-testid="new-name-input" />
          </label>
          <button className="button primary" onClick={() => void createComposition(newTemplate, newName.trim() || undefined)} disabled={busy === `new-${newTemplate}` || !templates.length} data-testid="create-composition" style={{ alignSelf: 'flex-end' }}>
            {busy === `new-${newTemplate}` ? 'Creating…' : 'Create composition'}
          </button>
        </div>
        {last && lastExists && lastComp && (
          <div className="m9v-resume-row">
            <span className="muted small">Last opened: <b>{lastComp.name}</b> · {lastComp.template_key} · saved {fmtWhen(lastComp.updated_at)}</span>
            <a className="button" href={`/video/${lastComp.id}`} onClick={(e) => { e.preventDefault(); go(`/video/${lastComp.id}`) }} data-testid="resume-last">Resume editing #{lastComp.id} →</a>
          </div>
        )}
      </div>

      <div className="panel">
        <div className="panel-head"><h2>My video compositions</h2><span>{compositions.length} saved locally</span></div>
        {loading ? <div className="state-card">Loading compositions…</div> : compositions.length === 0 ? (
          <div className="state-card" data-testid="compositions-empty"><strong>No editable video compositions yet.</strong>Use “New editable composition” or start from one of the six approved templates below. Compositions are saved in the local Studio database and pinned to the validated snapshot.</div>
        ) : (
          <div className="m9v-comp-list" data-testid="compositions-list">
            {compositions.map((c) => (
              <div className="m9v-comp-row" key={c.id} data-testid={`composition-row-${c.id}`}>
                <div className="m9v-comp-badge">{c.template_key}</div>
                <div className="m9v-comp-main">
                  {renameId === c.id ? (
                    <div className="m9v-inline-form">
                      <input value={renameValue} onChange={(e) => setRenameValue(e.target.value)} maxLength={240} autoFocus data-testid={`rename-input-${c.id}`} aria-label="Composition name" />
                      <button className="button primary" onClick={() => void renameComposition(c.id)} disabled={busy === `rename-${c.id}`} data-testid={`rename-save-${c.id}`}>Save name</button>
                      <button className="button" onClick={() => setRenameId(null)}>Cancel</button>
                    </div>
                  ) : (
                    <strong>{c.name}</strong>
                  )}
                  <div className="m9v-comp-meta">
                    <span>{c.template?.short_title || c.template_key}</span>
                    <span>{c.duration?.toFixed?.(2) ?? c.duration}s · {c.total_frames} frames · {c.scenes?.length} scenes</span>
                    <span>Snapshot #{c.snapshot_meta?.snapshot_id || c.snapshot_id || '—'} · {c.snapshot_meta?.data_date || 'date TBC'}</span>
                    <span>Updated {fmtWhen(c.updated_at)}</span>
                    {c.claims_stale && <span className="m9v-chip warn">Stale claims: {c.stale_warnings?.length || 0}</span>}
                    {c.latest_render && <span className={`m9v-chip ${c.latest_render.status === 'completed' ? 'ok' : ['failed','cancelled'].includes(c.latest_render.status) ? 'bad' : 'warn'}`}>Latest MP4: {c.latest_render.status_label || c.latest_render.status}</span>}
                    {c.audio?.audio_mode === 'audio' ? <span className="m9v-chip warn">Audio: AAC 48k</span> : <span className="m9v-chip">Silent export</span>}
                  </div>
                </div>
                <div className="m9v-comp-actions">
                  <a className="button primary" href={`/video/${c.id}`} onClick={(e) => { e.preventDefault(); go(`/video/${c.id}`) }} data-testid={`open-composition-${c.id}`}>Open</a>
                  <button className="button" onClick={() => { setRenameId(c.id); setRenameValue(c.name) }} data-testid={`rename-composition-${c.id}`}>Rename</button>
                  <button className="button" onClick={() => void duplicateComposition(c.id)} disabled={busy === `dup-${c.id}`} data-testid={`duplicate-composition-${c.id}`}>{busy === `dup-${c.id}` ? 'Duplicating…' : 'Duplicate'}</button>
                  {c.latest_render?.status === 'completed' && <a className="button" href={c.latest_render.mp4_url} target="_blank" rel="noreferrer">Latest MP4 ↗</a>}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="panel">
        <div className="panel-head"><h2>Approved M9.3 v2 examples — retained for comparison</h2><span>Six approved compositions · untouched exports</span></div>
        <p className="muted small" style={{ marginTop: -6, marginBottom: 14 }}>The approved v2 MP4s remain untouched under <code>data/exports/m9/prototypes/M9_2026-12-21_prototypes_v2/</code>. Each editable template below mirrors its approved visual direction and is pinned to the current validated snapshot on creation. Open the approved MP4 or storyboard to compare against your edits.</p>
        {loading ? <div className="state-card">Loading templates…</div> : (
          <div className="m9v-template-grid">
            {templates.map((t) => (
              <article className={`m9v-template-card ${t.series}`} key={t.key} data-testid={`template-card-${t.key}`}>
                <a href={t.approved_example.thumbnail_url} target="_blank" rel="noreferrer" className="m9v-template-thumb">
                  <img src={t.approved_example.thumbnail_url} alt={`${t.key} approved thumbnail`} loading="lazy" />
                </a>
                <div className="m9v-template-body">
                  <div className="m9v-template-head"><span className={`m9v-series-tag ${t.series}`}>{t.series === 'wednesday' ? 'WEDNESDAY · STAT DROP' : 'SUNDAY · MATCHUP WATCH'}</span><b>{t.key}</b></div>
                  <h3>{t.title}</h3>
                  <div className="m9v-workflow">{t.workflow}</div>
                  <p>{t.description}</p>
                  <div className="m9v-template-actions">
                    <button className="button primary" onClick={() => void createComposition(t.key)} disabled={busy === `new-${t.key}`} data-testid={`new-${t.key}`}>{busy === `new-${t.key}` ? 'Creating…' : 'Start editable composition'}</button>
                    <a className="button" href={t.approved_example.mp4_url} target="_blank" rel="noreferrer">Approved MP4 ↗</a>
                    <a className="button" href={t.approved_example.storyboard_url} target="_blank" rel="noreferrer">Storyboard ↗</a>
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

/* -------------------------------------------------------------------------- */
/* Editor                                                                     */
/* -------------------------------------------------------------------------- */

type PanelTab = 'copy' | 'data' | 'timing' | 'style' | 'audio' | 'history'

export function M9VideoEditorPage({ id }: { id: number }) {
  const [comp, setComp] = useState<any>(null)
  const [loaded, setLoaded] = useState(false)
  const [loadError, setLoadError] = useState('')
  const [draft, setDraftState] = useState<EditorDraft>({ scenes: [], controls: {}, audio: defaultAudio() })
  const draftRef = useRef<EditorDraft>({ scenes: [], controls: {}, audio: defaultAudio() })
  const [savedFp, setSavedFp] = useState('')
  const savedFpRef = useRef('')
  const [undoStack, setUndoStack] = useState<EditorDraft[]>([])
  const [redoStack, setRedoStack] = useState<EditorDraft[]>([])
  const [selectedSceneId, setSelectedSceneId] = useState('')
  const [panelTab, setPanelTab] = useState<PanelTab>('copy')
  const [timeline, setTimeline] = useState<any>({ fps: 30, total_frames: 0, duration: 0, scenes: [] })
  const [playhead, setPlayhead] = useState(0)
  const playheadRef = useRef(0)
  const [isPlaying, setIsPlaying] = useState(false)
  const [playbackMode, setPlaybackMode] = useState<'video' | 'scene'>('video')
  const [zoom, setZoom] = useState(60)
  const [safeZone, setSafeZone] = useState(true)
  const [docHtml, setDocHtml] = useState('')
  const iframeRef = useRef<HTMLIFrameElement | null>(null)
  const [iframeReady, setIframeReady] = useState(false)
  const [previewError, setPreviewError] = useState<{ message: string; code?: string; field?: string } | null>(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const previewSeqRef = useRef(0)
  const [manualFieldsMap, setManualFieldsMap] = useState<Record<string, string[]>>({})
  const [controlOptions, setControlOptions] = useState<Json>({})
  const [sceneDefaults, setSceneDefaults] = useState<Json | null>(null)
  const [revisions, setRevisions] = useState<any[]>([])
  const [renders, setRenders] = useState<any[]>([])
  const [latestRender, setLatestRender] = useState<any | null>(null)
  const [activeRender, setActiveRender] = useState<any | null>(null)
  const [exportOpen, setExportOpen] = useState(false)
  const [exportError, setExportError] = useState('')
  const [exportStarting, setExportStarting] = useState(false)
  const [exportProfile, setExportProfile] = useState<string>('vertical_1080x1920_30')
  const exportStartingRef = useRef(false)
  const [saving, setSaving] = useState(false)
  const savingRef = useRef(false)
  const [autosaveState, setAutosaveState] = useState<'idle' | 'saving' | 'saved' | 'error'>('idle')
  const [autosaveError, setAutosaveError] = useState('')
  const [banner, setBanner] = useState('')
  const [statusLine, setStatusLine] = useState('')
  const [recovery, setRecovery] = useState<{ scenes: any[]; controls: Json; audio?: Json; savedAt?: number } | null>(null)
  const [assets, setAssets] = useState<any[]>([])
  const [assetsVersion, setAssetsVersion] = useState(0)
  const [audioResolved, setAudioResolved] = useState<any | null>(null)
  const audioResolvedRef = useRef<any | null>(null)
  const [audioPlanWarnings, setAudioPlanWarnings] = useState<string[]>([])
  const [audioMode, setAudioMode] = useState<'silent' | 'audio'>('silent')
  const [audioPreparing, setAudioPreparing] = useState(false)
  const [audioActive, setAudioActive] = useState(false)
  const audioActiveRef = useRef(false)
  const [audioPreviewError, setAudioPreviewError] = useState('')
  const audioEngineRef = useRef<AudioPreviewEngine | null>(null)
  const [cancelRequested, setCancelRequested] = useState(false)
  const [addMusicId, setAddMusicId] = useState('')
  const [addNarrationId, setAddNarrationId] = useState('')
  const [addEffectAssetId, setAddEffectAssetId] = useState('')
  const [addEffectAnchor, setAddEffectAnchor] = useState('scene_start')
  const [addEffectSceneId, setAddEffectSceneId] = useState('')
  const [addEffectFrame, setAddEffectFrame] = useState('0')
  const [refreshOpen, setRefreshOpen] = useState(false)
  const [refreshLoading, setRefreshLoading] = useState(false)
  const [refreshApplying, setRefreshApplying] = useState(false)
  const [refreshDiff, setRefreshDiff] = useState<any | null>(null)
  const [refreshError, setRefreshError] = useState('')
  const [renameOpen, setRenameOpen] = useState(false)
  const [renameValue, setRenameValue] = useState('')
  const [restoringId, setRestoringId] = useState<number | null>(null)
  const [dragSceneId, setDragSceneId] = useState<string | null>(null)
  const timelineInnerRef = useRef<HTMLDivElement | null>(null)
  const timelineScrollRef = useRef<HTMLDivElement | null>(null)
  const previewIframeRef = useRef<HTMLIFrameElement | null>(null)
  const pendingSelectSceneRef = useRef<string>('')

  const setDraftDirect = useCallback((next: EditorDraft) => {
    draftRef.current = next
    setDraftState(next)
  }, [])
  const markSaved = useCallback((fp: string) => {
    savedFpRef.current = fp
    setSavedFp(fp)
  }, [])
  const setPlay = useCallback((frame: number) => {
    playheadRef.current = frame
    setPlayhead(frame)
  }, [])
  const dirty = loaded && fpOf(draft) !== savedFp
  const dirtyRef = useRef(false)
  dirtyRef.current = dirty

  const selectedScene = useMemo(() => draft.scenes.find((s) => s.id === selectedSceneId) || null, [draft.scenes, selectedSceneId])
  const selectedMeta = useMemo(() => (timeline.scenes || []).find((s: any) => s.id === selectedSceneId) || null, [timeline, selectedSceneId])
  const totalFrames = timeline.total_frames || comp?.total_frames || 0

  /* ---- load ---- */
  useEffect(() => {
    let alive = true
    setLoaded(false); setLoadError(''); setComp(null); setPreviewError(null); setBanner(''); setStatusLine('')
    setAudioResolved(null); audioResolvedRef.current = null; setAudioPlanWarnings([]); setAudioMode('silent'); setAudioPreviewError(''); setAudioActive(false); audioActiveRef.current = false
    ;(async () => {
      try {
        const data = await getJSON<any>(`${API}/compositions/${id}/`)
        if (!alive) return
        const c = data.composition
        const d: EditorDraft = { scenes: clone(c.scenes || []), controls: clone(c.controls || {}), audio: audioOf(c) }
        setComp(c)
        setAudioResolved(c.audio?.resolved || null); audioResolvedRef.current = c.audio?.resolved || null; setAudioPlanWarnings(c.audio?.warnings || []); setAudioMode(c.audio?.audio_mode || (d.audio.enabled ? 'audio' : 'silent'))
        setDraftDirect(d)
        markSaved(fpOf(d))
        setUndoStack([]); setRedoStack([])
        setTimeline(c.timeline || { fps: 30, total_frames: 0, duration: 0, scenes: [] })
        const settings = c.editor_settings || {}
        setZoom(Math.max(24, Math.min(180, Number(settings.zoom) || 60)))
        setPlaybackMode(settings.playback_mode === 'scene' ? 'scene' : 'video')
        setSafeZone(settings.safe_zone === undefined ? true : Boolean(settings.safe_zone))
        const validSelected = (c.scenes || []).find((s: any) => s.id === settings.selected_scene_id)?.id || c.scenes?.[0]?.id || ''
        setSelectedSceneId(validSelected)
        const selMeta = (c.timeline?.scenes || []).find((s: any) => s.id === validSelected)
        setPlay(Math.min(c.timeline?.total_frames ? c.timeline.total_frames - 1 : 0, selMeta ? selMeta.start_frame + Math.min(60, Math.max(0, selMeta.frames - 1)) : 0))
        setControlOptions(c.control_options || {})
        setSceneDefaults(c.scene_defaults || null)
        setRevisions(c.revisions || [])
        setRenders(c.renders || [])
        setLatestRender(c.latest_render || null)
        try {
          const notice = sessionStorage.getItem('m9studio:notice')
          if (notice) { sessionStorage.removeItem('m9studio:notice'); setStatusLine(notice) }
        } catch { /* ignore */ }
        const running = (c.renders || []).find((r: any) => isActiveRender(r))
        if (running) { setActiveRender(running); setExportOpen(true); if (running.profile) setExportProfile(running.profile) } else setActiveRender(null)
        setDocHtml(''); setIframeReady(false)
        setRecovery(null)
        try {
          localStorage.setItem('m9studio:last', JSON.stringify({ id: c.id, name: c.name }))
          const raw = localStorage.getItem(`m9studio:draft:${id}`)
          if (raw) {
            const rec = JSON.parse(raw)
            const recDraft: EditorDraft = { scenes: rec?.scenes, controls: rec?.controls, audio: rec?.audio || defaultAudio() }
            if (rec && Array.isArray(rec.scenes) && rec.controls && fpOf(recDraft) !== fpOf(d)) {
              setRecovery({ scenes: rec.scenes, controls: rec.controls, audio: rec.audio || defaultAudio(), savedAt: rec.savedAt })
            } else {
              localStorage.removeItem(`m9studio:draft:${id}`)
            }
          }
        } catch { /* localStorage unavailable */ }
        setLoaded(true)
      } catch (e: any) {
        if (alive) setLoadError(String(e?.message || e))
      }
    })()
    return () => { alive = false }
  }, [id, markSaved, setDraftDirect, setPlay])

  /* ---- audio library + preview engine lifecycle (no AudioContext until Play/Audition) ---- */
  const refreshAssets = useCallback(async () => {
    try {
      const data = await loadAudioAssets()
      setAssets(data.assets || [])
    } catch (e: any) { setAudioPreviewError(`Audio Library unavailable: ${String(e?.message || e)}`) }
  }, [])
  const refreshAssetsAndResolved = useCallback(async () => {
    await refreshAssets()
    setAssetsVersion((v) => v + 1)
  }, [refreshAssets])
  useEffect(() => { void refreshAssets() }, [refreshAssets])
  useEffect(() => () => { void audioEngineRef.current?.close(); audioEngineRef.current = null }, [])

  function stopAudioPreview() {
    audioEngineRef.current?.stop()
    audioActiveRef.current = false
    setAudioActive(false)
  }
  useEffect(() => {
    if (audioResolved) {
      const eng = audioEngineRef.current || (audioEngineRef.current = new AudioPreviewEngine())
      void eng.preload(audioResolved)
    }
  }, [audioResolved])

  /* ---- draft mutations + undo/redo ---- */
  const applyDraft = useCallback((mutator: (prev: EditorDraft) => EditorDraft, recordHistory = true) => {
    const prev = draftRef.current
    const next = mutator(clone(prev))
    if (JSON.stringify(prev) === JSON.stringify(next)) return
    if (recordHistory) {
      setUndoStack((u) => [...u.slice(-59), clone(prev)])
      setRedoStack([])
    }
    if (recordHistory) setBanner('')
    draftRef.current = next
    setDraftState(next)
  }, [])

  const undo = useCallback(() => {
    if (!undoStack.length) return
    const prev = undoStack[undoStack.length - 1]
    const current = clone(draftRef.current)
    setUndoStack((u) => u.slice(0, -1))
    setRedoStack((r) => [current, ...r.slice(0, 59)])
    draftRef.current = prev; setDraftState(prev)
    setStatusLine('Undid last edit.')
  }, [undoStack])

  const redo = useCallback(() => {
    if (!redoStack.length) return
    const next = redoStack[0]
    const current = clone(draftRef.current)
    setRedoStack((r) => r.slice(1))
    setUndoStack((u) => [...u.slice(-59), current])
    draftRef.current = next; setDraftState(next)
    setStatusLine('Redid edit.')
  }, [redoStack])

  const updateAudio = useCallback((mutator: (audio: Json) => void) => {
    if (isPlaying || audioPreparing) {
      setIsPlaying(false)
      audioEngineRef.current?.stop()
      audioActiveRef.current = false
      setAudioActive(false)
    }
    applyDraft((prev) => {
      if (!prev.audio) prev.audio = defaultAudio()
      mutator(prev.audio)
      return prev
    })
  }, [applyDraft, isPlaying, audioPreparing])

  function syncServerComposition(c: any) {
    const nd: EditorDraft = { scenes: clone(c.scenes || []), controls: clone(c.controls || {}), audio: audioOf(c) }
    setComp(c)
    setDraftDirect(nd); markSaved(fpOf(nd))
    setRevisions(c.revisions || []); setRenders(c.renders || []); setLatestRender(c.latest_render || null)
    setControlOptions(c.control_options || {}); setSceneDefaults(c.scene_defaults || null)
    setAudioResolved(c.audio?.resolved || null); audioResolvedRef.current = c.audio?.resolved || null
    setAudioPlanWarnings(c.audio?.warnings || []); setAudioMode(c.audio?.audio_mode || (nd.audio.enabled ? 'audio' : 'silent'))
    return nd
  }

  function editorSettingsPayload(overrides: Json = {}) {
    return { zoom, playback_mode: playbackMode, safe_zone: safeZone, selected_scene_id: selectedSceneId, ...overrides }
  }

  /* ---- preview document (same deterministic document used by export) ---- */
  useEffect(() => {
    if (!loaded) return
    const seq = ++previewSeqRef.current
    const timer = window.setTimeout(async () => {
      setPreviewLoading(true)
      const res = await postRaw(`${API}/compositions/${id}/preview/`, { scenes: draft.scenes, controls: draft.controls, audio: draft.audio, track_manual_fields: true })
      if (seq !== previewSeqRef.current) return
      if (res.ok && res.data?.ok) {
        setPreviewError(null)
        setManualFieldsMap(res.data.manual_fields || {})
        if (res.data.scene_defaults) setSceneDefaults(res.data.scene_defaults)
        if (res.data.control_options) setControlOptions(res.data.control_options)
        // Merge server-reconciled auto-derived copy (e.g. after a fixture/threshold
        // control change) into the local draft without touching manual text edits.
        const currentDraft = draftRef.current
        const merged: EditorDraft = { scenes: clone(res.data.scenes || currentDraft.scenes), controls: clone(res.data.controls || currentDraft.controls), audio: clone(currentDraft.audio || defaultAudio()) }
        if (fpOf(merged) !== fpOf(currentDraft)) {
          draftRef.current = merged
          setDraftState(merged)
        }
        if (res.data.audio_resolved) { audioResolvedRef.current = res.data.audio_resolved; setAudioResolved(res.data.audio_resolved) }
        setAudioPlanWarnings(res.data.audio_warnings || [])
        setAudioMode(res.data.audio_mode || ((merged.audio?.enabled) ? 'audio' : 'silent'))
        setIframeReady(false)
        setDocHtml(res.data.html)
        setTimeline(res.data.meta)
        const maxFrame = Math.max(0, (res.data.meta?.total_frames || 1) - 1)
        const pending = pendingSelectSceneRef.current
        if (pending) {
          pendingSelectSceneRef.current = ''
          const pm = (res.data.meta?.scenes || []).find((s: any) => s.id === pending)
          if (pm) setPlay(Math.min(pm.end_frame - 1, pm.start_frame + Math.min(60, Math.max(0, pm.frames - 1))))
          else if (playheadRef.current > maxFrame) setPlay(maxFrame)
        } else if (playheadRef.current > maxFrame) {
          setPlay(maxFrame)
        }
      } else {
        setPreviewError({ message: res.data?.error || `Preview failed (HTTP ${res.status})`, code: res.data?.code, field: res.data?.field })
        setIsPlaying(false); stopAudioPreview()
      }
      setPreviewLoading(false)
    }, 260)
    return () => window.clearTimeout(timer)
    // assetsVersion refreshes resolved asset metadata (e.g. after library rename) without editing the draft.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [draft, loaded, id, setPlay, assetsVersion])

  /* ---- send frame commands to preview iframe ---- */
  useEffect(() => { setIframeReady(false) }, [docHtml])
  useEffect(() => {
    if (!iframeReady || !docHtml) return
    const win = previewIframeRef.current?.contentWindow
    if (win) win.postMessage({ type: 'm9-frame', frame: playhead }, '*')
  }, [playhead, iframeReady, docHtml])

  useEffect(() => {
    const onMessage = (ev: MessageEvent) => {
      const data = ev.data || {}
      if (data.type === 'm9-ready') setIframeReady(true)
    }
    window.addEventListener('message', onMessage)
    return () => window.removeEventListener('message', onMessage)
  }, [])

  /* ---- local recovery + debounced server autosave ---- */
  async function doAutosave() {
    if (savingRef.current) return
    const sent = clone(draftRef.current)
    const sentFp = fpOf(sent)
    savingRef.current = true
    setAutosaveState('saving'); setAutosaveError('')
    try {
      const res = await postRaw(`${API}/compositions/${id}/autosave/`, { scenes: sent.scenes, controls: sent.controls, audio: sent.audio, track_manual_fields: true, editor_settings: editorSettingsPayload() })
      if (res.ok && res.data?.ok) {
        const c = res.data.composition
        setComp(c)
        setRevisions(c.revisions || [])
        setRenders(c.renders || [])
        setLatestRender(c.latest_render || null)
        setControlOptions(c.control_options || {})
        setSceneDefaults(c.scene_defaults || null)
        setAudioResolved(c.audio?.resolved || null); audioResolvedRef.current = c.audio?.resolved || null
        setAudioPlanWarnings(c.audio?.warnings || []); setAudioMode(c.audio?.audio_mode || (sent.audio?.enabled ? 'audio' : 'silent'))
        markSaved(sentFp)
        if (fpOf(draftRef.current) === sentFp) {
          try { localStorage.removeItem(`m9studio:draft:${id}`) } catch { /* ignore */ }
          setAutosaveState('saved')
        } else {
          setAutosaveState('idle')
        }
        setStatusLine(`Autosaved ${fmtWhen(res.data.saved_at)}`)
      } else {
        const msg = res.data?.error || `Autosave failed (HTTP ${res.status})`
        setAutosaveState('error'); setAutosaveError(msg)
      }
    } catch (e: any) {
      setAutosaveState('error'); setAutosaveError(String(e?.message || e))
    } finally { savingRef.current = false }
  }

  useEffect(() => {
    if (!loaded) return
    const fp = fpOf(draft)
    if (fp === savedFp) return
    try { localStorage.setItem(`m9studio:draft:${id}`, JSON.stringify({ scenes: draft.scenes, controls: draft.controls, audio: draft.audio, savedAt: Date.now() })) } catch { /* ignore */ }
    if (previewError) return
    const timer = window.setTimeout(() => { void doAutosave() }, 1700)
    return () => window.clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [draft, savedFp, loaded, id, previewError])

  function recoverLocalDraft() {
    if (!recovery) return
    const prev = clone(draftRef.current)
    setUndoStack((u) => [...u.slice(-59), prev]); setRedoStack([])
    setDraftDirect({ scenes: clone(recovery.scenes), controls: clone(recovery.controls), audio: clone(recovery.audio || defaultAudio()) })
    setRecovery(null)
    setBanner('')
    setStatusLine('Recovered unsaved local draft. It will autosave to the server shortly.')
  }
  function discardLocalDraft() {
    try { localStorage.removeItem(`m9studio:draft:${id}`) } catch { /* ignore */ }
    setRecovery(null)
    setBanner('')
  }

  /* ---- manual save / restore / refresh / rename ---- */
  async function handleSave(note = 'Manual save'): Promise<boolean> {
    if (!loaded || savingRef.current) return false
    if (previewError) {
      setBanner(`Cannot save while the composition has a configuration error: ${previewError.message}`)
      return false
    }
    savingRef.current = true; setSaving(true); setBanner('')
    const sent = clone(draftRef.current)
    try {
      const res = await postRaw(`${API}/compositions/${id}/save/`, { scenes: sent.scenes, controls: sent.controls, audio: sent.audio, track_manual_fields: true, editor_settings: editorSettingsPayload(), note })
      if (res.ok && res.data?.ok) {
        const c = res.data.composition
        syncServerComposition(c)
        setAutosaveError(''); setAutosaveState('saved')
        try { localStorage.removeItem(`m9studio:draft:${id}`) } catch { /* ignore */ }
        setStatusLine(`Saved ${fmtWhen(res.data.saved_at)}`)
        return true
      }
      const msg = res.data?.error || `Save failed (HTTP ${res.status})`
      setBanner(msg); setAutosaveError(msg); setAutosaveState('error')
      return false
    } catch (e: any) {
      const msg = String(e?.message || e)
      setBanner(msg); setAutosaveError(msg); setAutosaveState('error')
      return false
    } finally { savingRef.current = false; setSaving(false) }
  }

  async function restoreRevision(revId: number) {
    setRestoringId(revId); setBanner(''); setStatusLine('')
    try {
      const res = await postRaw(`${API}/compositions/${id}/revisions/${revId}/restore/`, {})
      if (!res.ok || !res.data?.ok) throw new Error(res.data?.error || `HTTP ${res.status}`)
      const c = res.data.composition
      stopAudioPreview()
      syncServerComposition(c)
      setUndoStack([]); setRedoStack([]); setManualFieldsMap({}); setRecovery(null)
      try { localStorage.removeItem(`m9studio:draft:${id}`) } catch { /* ignore */ }
      const first = (c.timeline?.scenes || [])[0]
      const sel = first?.id || ''
      setSelectedSceneId(sel); setPlay(first ? Math.min(first.start_frame + Math.min(60, Math.max(0, first.frames - 1)), Math.max(0, (c.timeline?.total_frames || 1) - 1)) : 0)
      setPlayhead(0); playheadRef.current = 0
      setStatusLine(`Restored revision #${revId}; current state saved as a new revision.`)
    } catch (e: any) { setBanner(String(e?.message || e)) } finally { setRestoringId(null) }
  }

  async function openRefresh() {
    setRefreshOpen(true); setRefreshLoading(true); setRefreshError(''); setRefreshDiff(null)
    try {
      const res = await postRaw(`${API}/compositions/${id}/refresh/diff/`, {})
      if (res.ok && res.data?.ok) setRefreshDiff(res.data)
      else setRefreshError(res.data?.error || `HTTP ${res.status}`)
    } catch (e: any) { setRefreshError(String(e?.message || e)) } finally { setRefreshLoading(false) }
  }

  async function applyRefresh() {
    if (!refreshDiff) return
    setRefreshApplying(true); setRefreshError('')
    try {
      const res = await postRaw(`${API}/compositions/${id}/refresh/apply/`, { expected_fingerprint: refreshDiff.after_fingerprint })
      if (!res.ok || !res.data?.ok) throw new Error(res.data?.error || `HTTP ${res.status}`)
      const c = res.data.composition
      stopAudioPreview()
      syncServerComposition(c)
      setUndoStack([]); setRedoStack([]); setManualFieldsMap({}); setRecovery(null)
      try { localStorage.removeItem(`m9studio:draft:${id}`) } catch { /* ignore */ }
      setRefreshOpen(false); setRefreshDiff(null)
      setStatusLine(res.data.message || 'Data refreshed.')
    } catch (e: any) { setRefreshError(String(e?.message || e)) } finally { setRefreshApplying(false) }
  }

  async function renameComposition() {
    const name = renameValue.trim()
    if (!name) { setBanner('A composition name is required.'); return }
    try {
      const res = await postRaw(`${API}/compositions/${id}/rename/`, { name })
      if (!res.ok || !res.data?.ok) throw new Error(res.data?.error || `HTTP ${res.status}`)
      const c = res.data.composition
      setComp(c); setRevisions(c.revisions || []); setRenameOpen(false)
      try { localStorage.setItem('m9studio:last', JSON.stringify({ id: c.id, name: c.name })) } catch { /* ignore */ }
      setStatusLine(`Renamed to “${c.name}”.`)
    } catch (e: any) { setBanner(String(e?.message || e)) }
  }

  /* ---- export ---- */
  async function startExport() {
    if (exportStartingRef.current) return
    exportStartingRef.current = true
    setExportStarting(true); setCancelRequested(false)
    setExportError(''); setBanner('')
    if (previewError) { setExportError(`Fix the configuration error before exporting: ${previewError.message}`); exportStartingRef.current = false; setExportStarting(false); return }
    const saved = await handleSave('Saved automatically before export')
    if (!saved) { setExportError('Export needs a valid saved composition. Fix the save error shown above and try again.'); exportStartingRef.current = false; setExportStarting(false); return }
    try {
      const res = await postRaw(`${API}/compositions/${id}/export/`, { profile: exportProfile })
      if (res.ok && res.data?.render) {
        const r = res.data.render
        setActiveRender(r)
        setRenders((prev) => [r, ...prev.filter((x) => x.id !== r.id)])
        setStatusLine(`Export queued: ${r.sequence_id} · ${r.profile_label || exportProfile}${r.queue_position ? ` · queue position #${r.queue_position}` : ''}`)
      } else {
        setExportError(res.data?.error || `Export failed (HTTP ${res.status})`)
      }
    } catch (e: any) { setExportError(String(e?.message || e)) }
    finally { exportStartingRef.current = false; setExportStarting(false) }
  }

  async function cancelActiveRender() {
    if (!activeRender || !isActiveRender(activeRender)) return
    setCancelRequested(true); setExportError('')
    try {
      const res = await postRaw(`${API}/compositions/${id}/renders/${activeRender.id}/cancel/`, {})
      if (!res.ok) { setExportError(res.data?.error || `Cancel failed (HTTP ${res.status})`); setCancelRequested(false) }
      else {
        setStatusLine(activeRender.status === 'queued' ? 'Queued render cancelled before it started.' : 'Cancel requested: the local worker will stop without publishing an output.')
        const check = await getJSON<any>(`${API}/compositions/${id}/renders/${activeRender.id}/`).catch(() => null)
        if (check?.render) { setActiveRender(check.render); setRenders((prev) => prev.map((x) => x.id === check.render.id ? check.render : x)) }
      }
    } catch (e: any) { setExportError(String(e?.message || e)); setCancelRequested(false) }
  }

  async function retryActiveRender() {
    if (!activeRender || !['failed', 'cancelled'].includes(activeRender.status)) return
    setExportError(''); setCancelRequested(false)
    try {
      const res = await postRaw(`${API}/compositions/${id}/renders/${activeRender.id}/retry/`, { profile: activeRender.profile || exportProfile })
      if (!res.ok || !res.data?.render) throw new Error(res.data?.error || `Retry failed (HTTP ${res.status})`)
      const r = res.data.render
      setActiveRender(r)
      setRenders((prev) => [r, ...prev.filter((x) => x.id !== r.id)])
      setStatusLine(`Retry queued as render #${r.id} (original #${activeRender.id} preserved) · ${r.profile_label || r.profile}`)
    } catch (e: any) { setExportError(String(e?.message || e)) }
  }

  function openExportModal() {
    setExportOpen(true)
    setExportError('')
  }

  const activeRenderId = activeRender?.id
  const activeRenderStatus = activeRender?.status
  const activeRenderFlag = isActiveRender(activeRender)
  useEffect(() => {
    if (!activeRenderId || !activeRenderFlag) return
    let cancelled = false
    let timer = 0
    const poll = async () => {
      try {
        const res = await getJSON<any>(`${API}/compositions/${id}/renders/${activeRenderId}/`)
        if (cancelled) return
        const r = res.render
        setActiveRender(r)
        setRenders((prev) => prev.map((x) => x.id === r.id ? r : x))
        if (isActiveRender(r)) {
          timer = window.setTimeout(poll, 180)
        } else if (r.status === 'completed') {
          setCancelRequested(false); setLatestRender(r)
          setStatusLine(`Export completed: ${r.width}×${r.height} @ ${r.fps} fps, ${r.frames} frames, ${Number(r.duration).toFixed(2)}s, ${(Number(r.bytes) / 1048576).toFixed(2)} MiB.`)
          try {
            const detail = await getJSON<any>(`${API}/compositions/${id}/`)
            if (!cancelled) {
              setComp(detail.composition)
              setRenders(detail.composition.renders || [])
              setRevisions(detail.composition.revisions || [])
              setLatestRender(detail.composition.latest_render || r)
            }
          } catch { /* keep current metadata */ }
        } else if (r.status === 'cancelled') {
          setCancelRequested(false)
          setStatusLine('Export cancelled. No output was published; retry queues a new render safely.')
        } else if (r.status === 'failed') {
          setCancelRequested(false)
          setStatusLine(r.metadata?.cancelled ? 'Export cancelled. No output was published.' : 'Export failed. See the export panel for the actionable error and safe retry.')
        }
      } catch {
        if (!cancelled) timer = window.setTimeout(poll, 1500)
      }
    }
    timer = window.setTimeout(poll, 450)
    return () => { cancelled = true; window.clearTimeout(timer) }
  }, [activeRenderId, activeRenderFlag, id])

  /* ---- timeline / transport ---- */
  const timelineMeta = timeline?.scenes?.length ? timeline : (comp?.timeline || { fps: 30, total_frames: 0, duration: 0, scenes: [] })
  const total = timelineMeta.total_frames || 0
  const ppf = zoom / 30

  const userSeek = useCallback((frame: number) => {
    setIsPlaying(false)
    audioEngineRef.current?.stop(); audioActiveRef.current = false; setAudioActive(false)
    const clamped = Math.max(0, Math.min(Math.max(0, total - 1), Math.round(Number(frame) || 0)))
    playheadRef.current = clamped; setPlayhead(clamped)
  }, [total])

  function seekWithoutPause(frame: number) {
    playheadRef.current = frame; setPlayhead(frame)
  }

  function selectScene(sceneId: string, seekToScene = true) {
    setSelectedSceneId(sceneId)
    if (!seekToScene) return
    const meta = (timelineMeta.scenes || []).find((s: any) => s.id === sceneId)
    if (meta) {
      const target = Math.min(meta.end_frame - 1, meta.start_frame + Math.min(60, Math.max(0, meta.frames - 1)))
      userSeek(target)
    }
  }

  async function togglePlay() {
    if (!total || audioPreparing) return
    if (isPlaying) {
      setIsPlaying(false)
      audioEngineRef.current?.stop(); audioActiveRef.current = false; setAudioActive(false)
      return
    }
    const sel = (timelineMeta.scenes || []).find((s: any) => s.id === selectedSceneId)
    const end = playbackMode === 'scene' && sel ? sel.end_frame - 1 : total - 1
    let startFrame = playheadRef.current
    if (startFrame >= end || (playbackMode === 'scene' && sel && startFrame < sel.start_frame)) {
      startFrame = playbackMode === 'scene' && sel ? sel.start_frame : 0
    }
    playheadRef.current = startFrame; setPlayhead(startFrame)
    const resolved = audioResolvedRef.current
    const wantsAudio = Boolean(draftRef.current.audio?.enabled && resolved?.enabled && resolved?.audible)
    if (wantsAudio) {
      setAudioPreparing(true); setAudioPreviewError(''); setAudioActive(false); audioActiveRef.current = false
      try {
        const engine = audioEngineRef.current || (audioEngineRef.current = new AudioPreviewEngine())
        const res = await engine.start(resolved, startFrame / 30)
        const okActive = res.activeTracks > 0
        audioActiveRef.current = okActive; setAudioActive(okActive)
        if (!okActive) setAudioPreviewError('Audio preview started no audible tracks at this position (tracks are outside their audible range or muted); video plays silently.')
      } catch (e: any) {
        audioEngineRef.current?.stop(); audioActiveRef.current = false; setAudioActive(false)
        setAudioPreviewError(String(e?.message || e))
      } finally { setAudioPreparing(false) }
    } else {
      audioEngineRef.current?.stop(); audioActiveRef.current = false; setAudioActive(false)
      if (draftRef.current.audio?.enabled && resolved && !resolved.audible) setAudioPreviewError('')
    }
    setIsPlaying(true)
  }

  useEffect(() => {
    if (!isPlaying) {
      audioEngineRef.current?.stop(); audioActiveRef.current = false
      if (audioActive) setAudioActive(false)
      return
    }
    let raf = 0
    const sel = (timelineMeta.scenes || []).find((s: any) => s.id === selectedSceneId)
    const end = playbackMode === 'scene' && sel ? sel.end_frame - 1 : total - 1
    const startFrame = playheadRef.current
    if (startFrame >= end) { setIsPlaying(false); return }
    const started = performance.now()
    const tick = (now: number) => {
      let frame: number
      const audioSec = audioActiveRef.current ? audioEngineRef.current?.timelineSeconds() : null
      if (audioSec != null && Number.isFinite(audioSec)) {
        frame = Math.min(end, Math.max(startFrame, Math.floor(audioSec * 30)))
      } else {
        frame = Math.min(end, startFrame + Math.floor(((now - started) / 1000) * 30))
      }
      if (frame !== playheadRef.current) { playheadRef.current = frame; setPlayhead(frame) }
      if (frame >= end) {
        audioEngineRef.current?.stop(); audioActiveRef.current = false; setAudioActive(false)
        setIsPlaying(false); return
      }
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isPlaying, playbackMode, selectedSceneId, timelineMeta])

  function seekFromClientX(clientX: number) {
    const el = timelineInnerRef.current
    if (!el) return
    const rect = el.getBoundingClientRect()
    const frame = Math.round((clientX - rect.left) / ppf)
    userSeek(frame)
  }

  /* ---- scene ops ---- */
  function updateCopy(field: string, value: string) {
    applyDraft((prev) => {
      const sc = prev.scenes.find((s) => s.id === selectedSceneId)
      if (!sc || sc.locked) return prev
      sc.copy[field] = value
      sc.manual_fields = Array.from(new Set([...(sc.manual_fields || []), field]))
      return prev
    })
  }
  function updateSceneField(mutator: (scene: any) => void, opts: { allowLocked?: boolean } = {}) {
    applyDraft((prev) => {
      const sc = prev.scenes.find((s) => s.id === selectedSceneId)
      if (!sc) return prev
      if (sc.locked && !opts.allowLocked) return prev
      mutator(sc)
      return prev
    })
  }
  function updateTiming(field: string, value: any) {
    updateSceneField((sc) => { sc.timing[field] = value })
  }
  function updateTransition(field: string, value: any) {
    updateSceneField((sc) => {
      sc[field] = value
      if (field === 'transition' && value === 'cut') sc.transition_duration = 0
      if (field === 'transition' && value !== 'cut' && !(sc.transition_duration > 0)) sc.transition_duration = 0.4
      if (field === 'exit' && value === 'cut') sc.exit_duration = 0
      if (field === 'exit' && value !== 'cut' && !(sc.exit_duration > 0)) sc.exit_duration = 0.3
    })
  }
  function updateStyle(field: string, value: any) {
    updateSceneField((sc) => { sc.style[field] = value })
  }
  function updateControl(key: string, value: any) {
    applyDraft((prev) => { prev.controls[key] = value; return prev })
  }
  function toggleLock(sceneId: string) {
    applyDraft((prev) => {
      const sc = prev.scenes.find((s) => s.id === sceneId)
      if (sc) sc.locked = !sc.locked
      return prev
    })
  }
  function addScene(kind: string) {
    const defaults = sceneDefaults || comp?.scene_defaults
    if (!defaults || !defaults[kind]) { setBanner('Scene defaults are not available yet. Wait for the preview to load and try again.'); return }
    const sc = clone(defaults[kind])
    sc.id = uid(`sc-${kind}`)
    sc.locked = false
    const base = String(sc.label || kind).replace(/\s+\d+$/, '')
    let label = base
    let n = 2
    while (draftRef.current.scenes.some((s) => s.label === label)) { label = `${base} ${n}`; n += 1 }
    sc.label = label
    applyDraft((prev) => { prev.scenes.push(sc); return prev })
    pendingSelectSceneRef.current = sc.id
    setSelectedSceneId(sc.id)
    setStatusLine(`Added scene “${label}”.`)
  }
  function duplicateSelectedScene() {
    const sc = draftRef.current.scenes.find((s) => s.id === selectedSceneId)
    if (!sc) return
    const copy = clone(sc)
    copy.id = uid(`sc-${sc.kind}`)
    copy.locked = false
    let label = `${sc.label} copy`
    let n = 2
    while (draftRef.current.scenes.some((s) => s.label === label)) { label = `${sc.label} copy ${n}`; n += 1 }
    copy.label = label
    applyDraft((prev) => {
      const idx = prev.scenes.findIndex((s) => s.id === selectedSceneId)
      prev.scenes.splice(idx + 1, 0, copy)
      return prev
    })
    pendingSelectSceneRef.current = copy.id
    setSelectedSceneId(copy.id)
    setStatusLine(`Duplicated scene as “${label}”.`)
  }
  function removeSelectedScene() {
    const sc = draftRef.current.scenes.find((s) => s.id === selectedSceneId)
    if (!sc) return
    if (sc.locked) { setBanner(`Scene “${sc.label}” is locked. Unlock it before removing.`); return }
    if (draftRef.current.scenes.length <= 1) { setBanner('A composition needs at least one scene.'); return }
    const remaining = draftRef.current.scenes.filter((s) => s.id !== sc.id)
    const frames = remaining.reduce((sum, s) => sum + Math.max(1, Math.round(Number(s.duration) * 30)), 0)
    if (frames / 30 < 5) { setBanner('Removing this scene would make the video shorter than the 5 second minimum. Increase another scene duration instead.'); return }
    const oldIndex = draftRef.current.scenes.findIndex((s) => s.id === sc.id)
    const nextSel = remaining[Math.max(0, oldIndex - 1)]?.id || remaining[0]?.id || ''
    applyDraft((prev) => { prev.scenes = prev.scenes.filter((s) => s.id !== sc.id); return prev })
    setSelectedSceneId(nextSel)
    setStatusLine(`Removed scene “${sc.label}”.`)
  }
  function reorderScene(from: number, to: number) {
    const scenes = draftRef.current.scenes
    if (from === to || from < 0 || to < 0 || from >= scenes.length || to >= scenes.length) return
    const next = scenes.slice()
    const [moved] = next.splice(from, 1)
    next.splice(to, 0, moved)
    const lockedViolation = scenes.some((s, i) => s.locked && next.findIndex((x) => x.id === s.id) !== i)
    if (lockedViolation) { setBanner('Locked scenes cannot be moved or crossed. Unlock the locked scene first.'); return }
    applyDraft((prev) => { prev.scenes = next; return prev })
    setStatusLine(`Moved “${moved.label}” to position ${to + 1}.`)
  }
  function moveSelectedScene(delta: number) {
    const idx = draftRef.current.scenes.findIndex((s) => s.id === selectedSceneId)
    if (idx < 0) return
    const target = idx + delta
    if (target < 0 || target >= draftRef.current.scenes.length) return
    reorderScene(idx, target)
  }

  /* ---- keyboard shortcuts ---- */
  useEffect(() => {
    if (!loaded) return
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null
      const tag = target?.tagName?.toLowerCase()
      if (tag === 'input' || tag === 'textarea' || tag === 'select' || target?.isContentEditable) return
      const key = e.key.toLowerCase()
      if (e.ctrlKey || e.metaKey) {
        if (key === 'z') { e.preventDefault(); if (e.shiftKey) redo(); else undo(); return }
        if (key === 'y') { e.preventDefault(); redo(); return }
        if (key === 's') { e.preventDefault(); void handleSave(); return }
        return
      }
      if (e.code === 'Space') { e.preventDefault(); togglePlay(); return }
      if (e.key === 'ArrowLeft') { e.preventDefault(); userSeek(playheadRef.current - (e.shiftKey ? 30 : 1)); return }
      if (e.key === 'ArrowRight') { e.preventDefault(); userSeek(playheadRef.current + (e.shiftKey ? 30 : 1)); return }
      if (e.altKey && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) { e.preventDefault(); moveSelectedScene(e.key === 'ArrowUp' ? -1 : 1); return }
      if (e.key === 'Delete') { e.preventDefault(); removeSelectedScene(); return }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loaded, undo, redo, userSeek, selectedSceneId, playbackMode, timelineMeta, previewError])

  function colorHex(value: any, fallback = '#0B1120'): string { return /^#[0-9a-fA-F]{6}$/.test(String(value || '')) ? String(value) : fallback }

  const templateControls: any[] = comp?.template?.controls || []
  const options = controlOptions || comp?.control_options || {}
  const manualFields = manualFieldsMap[selectedSceneId] || selectedScene?.manual_fields || []
  const selectedLocked = Boolean(selectedScene?.locked)
  const activeSceneMeta = (timelineMeta.scenes || []).find((s: any) => s.id === selectedSceneId)

  const audioWarnings: string[] = Array.from(new Set([...(audioResolved?.warnings || audioPlanWarnings || [])]))
  const musicResolved = audioResolved?.music || null
  const narrationResolved = audioResolved?.narration || null
  const effectsResolved: any[] = audioResolved?.effects || []
  const musicAssetOptions = assets.filter((a: any) => a.is_builtin ? a.category === 'music' : true)
  const narrationAssetOptions = assets.filter((a: any) => !a.is_builtin)
  const effectAssetOptions = assets.filter((a: any) => a.is_builtin ? a.category === 'sfx' : true)
  const assetById = (id: any) => assets.find((a: any) => Number(a.id) === Number(id))
  const effectRes = (id: string) => effectsResolved.find((e: any) => e.id === id)

  function audioNum(e: React.ChangeEvent<HTMLInputElement>, allowNull = false): any {
    const raw = e.target.value
    if (raw === '') return allowNull ? null : NaN
    const v = Number(raw)
    return Number.isFinite(v) ? v : NaN
  }
  function updateMusicField(field: string, value: any) { updateAudio((a) => { if (a.music) a.music[field] = value }) }
  function updateNarrationField(field: string, value: any) { updateAudio((a) => { if (a.narration) a.narration[field] = value }) }
  function updateEffectField(id: string, field: string, value: any) { updateAudio((a) => { const fx = (a.effects || []).find((x: any) => x.id === id); if (fx) fx[field] = value }) }
  function setTrackAsset(role: 'music' | 'narration', assetId: any) { updateAudio((a) => { if (a[role]) a[role].asset_id = Number(assetId) }) }
  function addMusic(assetId: any) {
    const id = Number(assetId)
    if (!Number.isFinite(id) || id <= 0) return
    updateAudio((a) => { a.music = { asset_id: id, offset_seconds: 0, trim_start_seconds: 0, trim_end_seconds: null, gain_db: -8, mute: false, fade_in_seconds: 0.4, fade_out_seconds: 0.8, loop: true } })
  }
  function addNarration(assetId: any) {
    const id = Number(assetId)
    if (!Number.isFinite(id) || id <= 0) return
    updateAudio((a) => { a.narration = { asset_id: id, offset_seconds: 0, trim_start_seconds: 0, trim_end_seconds: null, gain_db: 0, mute: false, fade_in_seconds: 0, fade_out_seconds: 0, loop: false } })
  }
  function addEffect(assetId: any, opts: { anchor?: string; scene_id?: string | null; frame_offset?: number; timeline_frame?: number; label?: string } = {}) {
    const id = Number(assetId)
    const asset = assetById(id)
    if (!Number.isFinite(id) || id <= 0 || !asset) return
    const anchor = opts.anchor || 'scene_start'
    const fx = {
      id: uid('fx'), label: opts.label || asset.name, asset_id: id, anchor,
      scene_id: anchor === 'timeline_frame' ? null : (opts.scene_id || draftRef.current.scenes[0]?.id || null),
      frame_offset: Number(opts.frame_offset || 0),
      timeline_frame: Math.max(0, Math.round(Number(opts.timeline_frame ?? playheadRef.current) || 0)),
      trim_start_seconds: 0, trim_end_seconds: null, gain_db: -6, mute: false, fade_in_seconds: 0, fade_out_seconds: 0,
    }
    updateAudio((a) => { a.effects = [...(a.effects || []), fx] })
  }
  function addPresetEffect(kind: string) {
    const keyMap: Record<string, string> = { 'opening': 'builtin-sfx-opening', 'closing': 'builtin-sfx-closing', 'number-tick': 'builtin-sfx-number-tick', 'bar-transition': 'builtin-sfx-bar-transition', 'reveal': 'builtin-sfx-reveal', 'ranking-change': 'builtin-sfx-ranking-change' }
    const asset = assets.find((a: any) => a.key === keyMap[kind])
    if (!asset) { setAudioPreviewError('Built-in sound effect asset is missing; refresh the Audio Library.'); return }
    const scenes = draftRef.current.scenes || []
    const selId = selectedSceneId || scenes[0]?.id || null
    if (kind === 'opening') addEffect(asset.id, { anchor: 'timeline_frame', timeline_frame: 0 })
    else if (kind === 'closing') addEffect(asset.id, { anchor: 'scene_start', scene_id: scenes[scenes.length - 1]?.id || selId })
    else if (kind === 'number-tick') addEffect(asset.id, { anchor: 'timeline_frame', timeline_frame: playheadRef.current })
    else addEffect(asset.id, { anchor: 'scene_start', scene_id: selId })
  }
  function addCustomEffect() {
    const id = Number(addEffectAssetId)
    if (!Number.isFinite(id) || id <= 0) return
    if (addEffectAnchor === 'timeline_frame') addEffect(id, { anchor: 'timeline_frame', timeline_frame: Number(addEffectFrame) || 0 })
    else addEffect(id, { anchor: addEffectAnchor, scene_id: addEffectSceneId || selectedSceneId || draftRef.current.scenes[0]?.id, frame_offset: Number(addEffectFrame) || 0 })
  }
  function removeEffect(id: string) { updateAudio((a) => { a.effects = (a.effects || []).filter((x: any) => x.id !== id) }) }
  function resolvedText(r: any): string {
    if (!r) return ''
    const st = Number(r.timeline_start_seconds || 0), en = Number(r.timeline_end_seconds || 0)
    const ts = Number(r.source_trim_start_seconds || 0), te = Number(r.source_trim_end_seconds || 0)
    const state = r.parked ? 'parked (anchored scene missing)' : r.audible ? 'audible' : (!draft.audio?.enabled ? 'silent (Enable audio is off)' : r.mute ? 'muted' : 'outside audible range / silent')
    const framePart = r.role === 'effect' ? `frame ${r.resolved_frame != null ? r.resolved_frame : '—'} · ` : ''
    const loopPart = r.loop ? ' · loop' : ''
    const fadePart = (Number(r.fade_in_seconds || 0) > 0 || Number(r.fade_out_seconds || 0) > 0) ? ` · fade in ${Number(r.fade_in_seconds || 0).toFixed(2)}s / out ${Number(r.fade_out_seconds || 0).toFixed(2)}s` : ''
    return `${framePart}${state} · timeline ${st.toFixed(2)}s–${en.toFixed(2)}s · source ${ts.toFixed(2)}s–${te.toFixed(2)}s · gain ${Number(r.gain_db || 0)} dB${loopPart}${fadePart}`
  }

  if (loadError) {
    return (
      <div data-testid="video-editor-error">
        <div className="page-head"><div><div className="eyebrow">M9.4 Video Studio</div><h1>Composition unavailable</h1></div></div>
        <div className="state-card error"><strong>Could not open this composition.</strong>{loadError}<div style={{ marginTop: 12 }}><a className="button" href="/video" onClick={(e) => { e.preventDefault(); go('/video') }}>Back to Video Studio</a></div></div>
      </div>
    )
  }
  if (!loaded || !comp) {
    return <div data-testid="video-editor-loading"><div className="page-head"><div><div className="eyebrow">M9.4 Video Studio</div><h1>Opening composition…</h1></div></div><div className="state-card">Loading pinned snapshot, scenes and revision history…</div></div>
  }

  const exportAudioMode: 'silent' | 'audio' = draft.audio?.enabled ? 'audio' : 'silent'
  const selectedExportProfile = profileSpecFor(exportProfile)
  const modalProfile = activeRender?.profile_spec?.width ? { ...selectedExportProfile, ...activeRender.profile_spec } : selectedExportProfile
  const modalActive = isActiveRender(activeRender)
  const saveStatusText = saving ? 'Saving…' : previewError ? 'Configuration error — not saved' : dirty ? (autosaveState === 'saving' ? 'Autosaving…' : autosaveState === 'error' ? 'Autosave failed — local draft kept' : 'Unsaved changes') : autosaveState === 'saved' ? `Saved ${fmtWhen(comp.updated_at)}` : `Saved ${fmtWhen(comp.updated_at)}`

  return (
    <div data-testid="video-editor" data-composition-id={comp.id}>
      <div className="m9v-topbar" data-testid="editor-topbar">
        <div className="m9v-top-left">
          <a className="button m9v-back" href="/video" onClick={(e) => { e.preventDefault(); go('/video') }} data-testid="back-to-videos">← Video Studio</a>
          <div className="m9v-title-block">
            <div className="m9v-title-row">
              {renameOpen ? (
                <div className="m9v-inline-form">
                  <input value={renameValue} onChange={(e) => setRenameValue(e.target.value)} maxLength={240} autoFocus data-testid="editor-rename-input" aria-label="Composition name" />
                  <button className="button primary" onClick={() => void renameComposition()} data-testid="editor-rename-save">Save name</button>
                  <button className="button" onClick={() => setRenameOpen(false)}>Cancel</button>
                </div>
              ) : (
                <>
                  <h1 data-testid="composition-name">{comp.name}</h1>
                  <button className="button m9v-small-btn" onClick={() => { setRenameValue(comp.name); setRenameOpen(true) }} data-testid="editor-rename">Rename</button>
                </>
              )}
            </div>
            <div className="m9v-title-meta">
              <span className={`m9v-series-tag ${comp.series}`}>{comp.template_key} · {comp.template?.short_title}</span>
              <span>Snapshot #{comp.snapshot_meta?.snapshot_id || comp.snapshot_id} · {comp.snapshot_meta?.data_date} · {String(comp.snapshot_meta?.season_label || '').replace('\u2013', '-')}</span>
              <span data-testid="timeline-total">{Number(timelineMeta.duration || 0).toFixed(2)}s · {totalFrames} frames · {draft.scenes.length} scenes</span>
            </div>
          </div>
        </div>
        <div className="m9v-top-actions">
          <button className="button" onClick={undo} disabled={!undoStack.length} title="Undo (Ctrl+Z)" data-testid="undo-button">↶ Undo</button>
          <button className="button" onClick={redo} disabled={!redoStack.length} title="Redo (Ctrl+Shift+Z / Ctrl+Y)" data-testid="redo-button">Redo ↷</button>
          {(comp.conversion?.is_converted || comp.conversion?.is_template)
            ? <button className="button" onClick={() => void openRefresh()} disabled title={comp.conversion?.is_template ? 'Video template compositions are pinned to the validated snapshot at creation. Create a new video from the Video Templates library to use newer data.' : 'Converted reels are pinned to the source revision and frozen snapshot. Create a new conversion from an updated source revision instead.'} data-testid="refresh-data-button">Refresh data (pinned)</button>
            : <button className="button" onClick={() => void openRefresh()} data-testid="refresh-data-button">Refresh data</button>}
          <button className="button" onClick={() => void handleSave()} disabled={saving || !dirty} data-testid="save-button">{saving ? 'Saving…' : 'Save'}</button>
          <button className="button primary" onClick={openExportModal} data-testid="export-button">{isActiveRender(activeRender) ? `${renderStatusLabel(activeRender?.status)} ${activeRender.progress}%…` : 'Export MP4'}</button>
        </div>
        <div className="m9v-top-status">
          <span className={`m9v-save-state ${dirty ? 'dirty' : 'saved'}`} data-testid="save-status" data-dirty={dirty ? 'true' : 'false'}>{saveStatusText}</span>
          <span className="m9v-top-hint">Space play/pause · ←/→ frame · Shift+←/→ 1s · Alt+↑/↓ reorder scene · Ctrl+Z/Y undo/redo</span>
        </div>
      </div>

      <div className="m9v-banners">
        {banner && <div className="warning error" data-testid="editor-banner">{banner}<button className="m9v-x" onClick={() => setBanner('')} aria-label="Dismiss">×</button></div>}
        {previewError && <div className="warning error" data-testid="preview-error"><b>Configuration / data error — {previewError.code || 'invalid'}:</b> {previewError.message}{previewError.field ? <span> (field: {previewError.field})</span> : null} <span className="muted">Preview, save and export are blocked until this is fixed.</span></div>}
        {autosaveError && !previewError && <div className="warning error" data-testid="autosave-error"><b>Autosave failed:</b> {autosaveError} <span className="muted">Your local draft is kept; fix the issue and autosave will retry.</span></div>}
        {recovery && (
          <div className="warning" data-testid="recovery-banner">
            <b>Unsaved local draft recovered</b> from {recovery.savedAt ? fmtWhen(new Date(recovery.savedAt).toISOString()) : 'an earlier session'} (browser localStorage). It differs from the saved composition on the server.
            <div className="m9v-banner-actions"><button className="button primary" onClick={recoverLocalDraft} data-testid="recover-draft">Restore local draft</button><button className="button" onClick={discardLocalDraft} data-testid="discard-draft">Discard local draft</button></div>
          </div>
        )}
        {comp.conversion?.is_converted && (
          <div className="warning m9v-converted-banner" data-testid="converted-source-banner">
            <b>Converted Reel - pinned provenance.</b> Source project #{comp.conversion.source_project_id} ({comp.conversion.source_meta?.source_project_name}) - {comp.conversion.source_meta?.source_revision_label} - snapshot #{comp.conversion.source_meta?.source_snapshot_id} ({comp.conversion.source_meta?.source_snapshot_meta?.data_date}). {comp.conversion.source_meta?.preset_label} - {comp.conversion.source_meta?.style_label}.
            <span className="muted"> Data refresh is disabled for converted reels; edit this video independently or create a new conversion from an updated saved source revision. </span>
            <a href={`/projects/${comp.conversion.source_project_id}`} onClick={(e) => { e.preventDefault(); go(`/projects/${comp.conversion.source_project_id}`) }} data-testid="open-source-project">Open source project</a>
          </div>
        )}
        {comp.conversion?.is_template && (
          <div className="warning m9v-converted-banner" data-testid="template-source-banner">
            <b>Video Template {comp.conversion.template_id} · {comp.conversion.template_title} - pinned provenance.</b> Idea #{comp.conversion.source_meta?.inspiration_idea_id} ({comp.conversion.source_meta?.idea_title}) - {comp.conversion.source_meta?.style_label} - snapshot #{comp.conversion.source_meta?.source_snapshot_id} ({comp.conversion.source_meta?.source_snapshot_meta?.data_date}). <span className="muted">Data refresh is disabled; copy, timing, transitions, style, locks, revisions and exports are editable.</span>
            <a href="/video/templates" onClick={(e) => { e.preventDefault(); go('/video/templates') }} data-testid="open-template-library-link">Open Video Templates library</a>
          </div>
        )}
        {comp.claims_stale && (comp.stale_warnings || []).length > 0 && (
          <div className="warning" data-testid="stale-warning-banner">
            <b>{(comp.conversion?.is_converted || comp.conversion?.is_template) ? 'Pinned snapshot notice' : 'Stale-claim review needed'} ({comp.stale_warnings.length})</b> - {(comp.conversion?.is_converted || comp.conversion?.is_template) ? 'this stage-driven video keeps its creation snapshot and frozen evidence; nothing is refreshed automatically. Review:' : 'manual edits were preserved during the last data refresh. Review these claims:'}
            <ul className="m9v-warning-list">{comp.stale_warnings.map((w: any, i: number) => <li key={i}>{typeof w === 'string' ? w : (w.message || JSON.stringify(w))}</li>)}</ul>
          </div>
        )}
        {statusLine && <div className="m9v-status-line" data-testid="status-line">{statusLine}</div>}
      </div>

      <div className="m9v-editor-grid">
        {/* LEFT: scene list */}
        <aside className="panel m9v-left" data-testid="scene-panel">
          <div className="panel-head"><h2>Scenes</h2><span>{draft.scenes.length} in timeline</span></div>
          <div className="m9v-scene-list" data-testid="scene-list">
            {draft.scenes.map((sc, index) => {
              const meta = (timelineMeta.scenes || []).find((m: any) => m.id === sc.id)
              const selected = sc.id === selectedSceneId
              return (
                <div
                  key={sc.id}
                  className={`m9v-scene-row ${selected ? 'selected' : ''} ${sc.locked ? 'locked' : ''}`}
                  data-testid={`scene-row-${sc.id}`}
                  data-scene-id={sc.id}
                  data-locked={sc.locked ? 'true' : 'false'}
                  data-kind={sc.kind}
                  draggable={!sc.locked}
                  onDragStart={(e) => { if (sc.locked) { e.preventDefault(); return } e.dataTransfer.setData('text/plain', sc.id); e.dataTransfer.effectAllowed = 'move'; setDragSceneId(sc.id) }}
                  onDragOver={(e) => { if (dragSceneId) e.preventDefault() }}
                  onDrop={(e) => {
                    e.preventDefault()
                    const fromId = e.dataTransfer.getData('text/plain') || dragSceneId
                    setDragSceneId(null)
                    if (!fromId || fromId === sc.id) return
                    const scenes = draftRef.current.scenes
                    reorderScene(scenes.findIndex((s) => s.id === fromId), scenes.findIndex((s) => s.id === sc.id))
                  }}
                  onDragEnd={() => setDragSceneId(null)}
                  onClick={() => selectScene(sc.id)}
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') { selectScene(sc.id) }
                    if (e.altKey && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) { e.preventDefault(); e.stopPropagation(); selectScene(sc.id, false); moveSelectedScene(e.key === 'ArrowUp' ? -1 : 1) }
                  }}
                >
                  <div className="m9v-scene-handle" title={sc.locked ? 'Locked scene' : 'Drag to reorder'} aria-hidden="true">{sc.locked ? 'LOCK' : '⋮⋮'}</div>
                  <div className="m9v-scene-info">
                    <div className="m9v-scene-title"><b>{sc.label}</b><span className={`m9v-kind ${sc.kind}`}>{sc.kind}</span></div>
                    <div className="m9v-scene-meta">{Number(sc.duration).toFixed(2)}s · {meta ? `f${meta.start_frame}–${meta.end_frame - 1}` : '—'} {sc.locked ? '· locked' : ''}</div>
                    <div className="m9v-scene-btns">
                      <button className="m9v-icon-btn" title="Move scene up (Alt+↑)" aria-label={`Move ${sc.label} up`} disabled={index === 0} onClick={(e) => { e.stopPropagation(); reorderScene(index, index - 1) }} data-testid={`scene-up-${sc.id}`}>↑</button>
                      <button className="m9v-icon-btn" title="Move scene down (Alt+↓)" aria-label={`Move ${sc.label} down`} disabled={index === draft.scenes.length - 1} onClick={(e) => { e.stopPropagation(); reorderScene(index, index + 1) }} data-testid={`scene-down-${sc.id}`}>↓</button>
                      <button className={`m9v-icon-btn ${sc.locked ? 'locked' : ''}`} title={sc.locked ? 'Unlock scene' : 'Lock approved scene'} aria-label={sc.locked ? `Unlock ${sc.label}` : `Lock ${sc.label}`} onClick={(e) => { e.stopPropagation(); toggleLock(sc.id) }} data-testid={`lock-scene-${sc.id}`} data-locked={sc.locked ? 'true' : 'false'}>{sc.locked ? '🔒' : '🔓'}</button>
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
          <div className="m9v-scene-actions">
            <button className="button" onClick={duplicateSelectedScene} disabled={!selectedScene} data-testid="duplicate-scene">Duplicate scene</button>
            <button className="button danger" onClick={removeSelectedScene} disabled={!selectedScene || selectedLocked} data-testid="remove-scene">Remove scene</button>
          </div>
          <div className="m9v-add-scenes">
            <div className="m9v-subhead">Add compatible scene</div>
            <div className="m9v-add-grid">
              {KIND_OPTIONS.map(([kind, label]) => (
                <button key={kind} className="button" onClick={() => addScene(kind)} data-testid={`add-scene-${kind}`}>+ {label}</button>
              ))}
            </div>
          </div>
          <div className="m9v-locked-note">{selectedLocked ? 'This scene is locked. Unlock it to edit copy, timing, style or position. Lock/unlock is saved in revisions.' : 'Lock a scene to protect its copy, timing, style, transitions and timeline position.'}</div>
          {comp.conversion?.is_template ? (
            <div className="m9v-approved-box" data-testid="template-source-box">
              <div className="m9v-subhead">Video template provenance</div>
              <div className="muted small">
                {comp.conversion.template_id} · {comp.conversion.template_title}<br />
                Idea #{comp.conversion.source_meta?.inspiration_idea_id} - {comp.conversion.source_meta?.idea_title}<br />
                Frozen snapshot #{comp.conversion.source_meta?.source_snapshot_id} - {comp.conversion.source_meta?.source_snapshot_meta?.data_date}<br />
                {comp.conversion.source_meta?.style_label} - {(comp.conversion.source_meta?.idea_ids || []).length > 1 ? `Ideas ${(comp.conversion.source_meta?.idea_ids || []).join(', ')}` : `Adaptation: ${comp.conversion.source_meta?.adaptation}`}
              </div>
              <div className="m9v-approved-links"><a href="/video/templates" onClick={(e) => { e.preventDefault(); go('/video/templates') }}>Open Video Templates</a></div>
              <div className="muted small" style={{ marginTop: 6 }}>This composition is independent and editable. The template snapshot is pinned; edits, saves and exports never mutate template samples, libraries or prior exports.</div>
            </div>
          ) : comp.conversion?.is_converted ? (
            <div className="m9v-approved-box" data-testid="converted-source-box">
              <div className="m9v-subhead">Converted source provenance</div>
              <div className="muted small">
                Project #{comp.conversion.source_project_id} - {comp.conversion.source_meta?.source_project_kind}<br />
                {comp.conversion.source_meta?.source_revision_label}<br />
                Frozen snapshot #{comp.conversion.source_meta?.source_snapshot_id} - {comp.conversion.source_meta?.source_snapshot_meta?.data_date}<br />
                State {String(comp.conversion.source_meta?.source_state_hash || '').slice(0, 12)}...<br />
                {comp.conversion.source_meta?.preset_label} - {comp.conversion.source_meta?.style_label}
              </div>
              <div className="m9v-approved-links"><a href={`/projects/${comp.conversion.source_project_id}`} onClick={(e) => { e.preventDefault(); go(`/projects/${comp.conversion.source_project_id}`) }}>Open source project</a></div>
              <div className="muted small" style={{ marginTop: 6 }}>This video is independent. Editing, saving or exporting it never mutates the source project, its revisions or its earlier exports.</div>
            </div>
          ) : (
          <div className="m9v-approved-box">
            <div className="m9v-subhead">Approved M9.3 v2 reference</div>
            <div className="m9v-approved-links">
              <a href={comp.approved_example?.mp4_url} target="_blank" rel="noreferrer">Approved MP4 ↗</a>
              <a href={comp.approved_example?.storyboard_url} target="_blank" rel="noreferrer">Storyboard ↗</a>
              <a href={comp.approved_example?.gallery_url} target="_blank" rel="noreferrer">Gallery ↗</a>
            </div>
            <div className="muted small" style={{ marginTop: 6 }}>Approved exports are never overwritten. Editable exports use a new versioned folder each time.</div>
          </div>
          )}
        </aside>

        {/* CENTER: live preview + transport + timeline */}
        <section className="panel m9v-center" data-testid="preview-panel">
          <div className="m9v-preview-top">
            <div><h2>Live portrait preview</h2><span className="muted small">Same deterministic frame document as MP4 export · 1080×1920 · 30 fps</span></div>
            <label className="m9v-check"><input type="checkbox" checked={safeZone} onChange={(e) => setSafeZone(e.target.checked)} data-testid="safe-zone-toggle" /> Safe-zone overlay <em>preview only</em></label>
          </div>
          <div className="m9v-preview-stage">
            <div className="m9v-phone" data-testid="video-preview">
              {docHtml ? (
                <iframe
                  ref={node => { previewIframeRef.current = node; iframeRef.current = node }}
                  title="M9.4 live portrait preview"
                  srcDoc={docHtml}
                  sandbox="allow-scripts"
                  onLoad={() => setIframeReady(true)}
                  data-testid="preview-iframe"
                />
              ) : <div className="m9v-preview-empty">{previewLoading ? 'Building deterministic preview…' : 'Preview unavailable'}</div>}
              {safeZone && (
                <div className="m9v-safe-overlay" data-testid="safe-zone-overlay" aria-hidden="true">
                  <div className="m9v-safe-window"><span>SAFE AREA · overlay not exported</span></div>
                </div>
              )}
              {previewLoading && <div className="m9v-preview-badge">Updating…</div>}
            </div>
            <div className="m9v-preview-aside">
              <div className="m9v-preview-scene" data-testid="selected-scene-label"><span>Selected scene</span><b>{selectedScene?.label || '—'}</b><em>{selectedScene?.kind || ''}{selectedLocked ? ' · locked' : ''}</em></div>
              <div className="m9v-preview-info">
                <div><span>Frame</span><b data-testid="frame-display">{playhead} / {Math.max(0, total - 1)}</b></div>
                <div><span>Time</span><b data-testid="time-display">{fmtClock(playhead / 30)}</b></div>
                <div><span>Scene range</span><b>{activeSceneMeta ? `f${activeSceneMeta.start_frame}–${activeSceneMeta.end_frame - 1}` : '—'}</b></div>
                <div><span>Scene boundary</span><b>{activeSceneMeta ? `${fmtClock(activeSceneMeta.start_frame / 30)} → ${fmtClock(activeSceneMeta.end_frame / 30)}` : '—'}</b></div>
              </div>
              <div className="m9v-preview-note">Preview overlay is drawn outside the iframe and is never present in the exported scene document. Export uses the same HTML/SVG/JS runtime and explicit frame clock, not screen recording.</div>
              <div className={`m9a-preview-status ${audioActive ? 'active' : ''}`} data-testid="audio-preview-status" data-audio-active={audioActive ? 'true' : 'false'} data-audio-mode={audioMode} data-audio-context={(audioEngineRef.current as any)?.ctx ? 'created' : 'none'}>
                {audioMode === 'audio'
                  ? (audioPreparing ? 'Audio preview: preparing buffers…' : audioActive ? `Audio preview: ACTIVE · ${audioResolved?.audible_track_count ?? 0} track(s) · synced to composition clock` : audioPreviewError ? `Audio preview issue: ${audioPreviewError}` : 'Audio preview: ready — press Play to start (no autoplay)')
                  : 'Audio preview: silent (audio disabled; silent export default)'}
              </div>
            </div>
          </div>
          {previewError && <div className="warning error m9v-preview-inline-error" data-testid="preview-error-inline">{previewError.message}</div>}

          <div className="m9v-transport" data-testid="transport">
            <div className="m9v-transport-btns">
              <button className="button" onClick={() => userSeek(playheadRef.current - 1)} disabled={!total} title="Previous frame (←)" data-testid="prev-frame">◀ Frame</button>
              <button className="button primary" onClick={() => void togglePlay()} disabled={!total || !docHtml || audioPreparing} title="Play / pause (Space)" data-testid="play-pause">{isPlaying ? 'Pause' : audioPreparing ? 'Preparing audio...' : 'Play'}</button>
              <button className="button" onClick={() => userSeek(playheadRef.current + 1)} disabled={!total} title="Next frame (→)" data-testid="next-frame">Frame ▶</button>
              <button className="button" onClick={() => userSeek((activeSceneMeta?.start_frame ?? 0))} disabled={!activeSceneMeta} data-testid="scene-start">Scene start</button>
              <button className="button" onClick={() => userSeek((activeSceneMeta?.end_frame ?? 1) - 1)} disabled={!activeSceneMeta} data-testid="scene-end">Scene end</button>
            </div>
            <div className="m9v-mode-toggle" role="group" aria-label="Playback range">
              <button className={playbackMode === 'video' ? 'active' : ''} onClick={() => setPlaybackMode('video')} data-testid="mode-video">Whole video</button>
              <button className={playbackMode === 'scene' ? 'active' : ''} onClick={() => setPlaybackMode('scene')} data-testid="mode-scene">Selected scene</button>
            </div>
          </div>

          <div className="m9v-timeline-head">
            <div><b>Frame-accurate timeline</b><span className="muted small"> · click or drag to scrub any frame</span></div>
            <div className="m9v-zoom-controls">
              <button className="m9v-icon-btn" onClick={() => setZoom((z) => Math.max(24, z - 8))} aria-label="Zoom out" data-testid="zoom-out">−</button>
              <input type="range" min={24} max={180} step={4} value={zoom} onChange={(e) => setZoom(Number(e.target.value))} aria-label="Timeline zoom" data-testid="timeline-zoom" />
              <button className="m9v-icon-btn" onClick={() => setZoom((z) => Math.min(180, z + 8))} aria-label="Zoom in" data-testid="zoom-in">+</button>
              <span className="muted small" data-testid="zoom-label">{zoom} px/s</span>
            </div>
          </div>
          <div className="m9v-timeline-scroll" ref={timelineScrollRef}>
            <div
              className="m9v-timeline-inner"
              ref={timelineInnerRef}
              data-testid="timeline-track"
              style={{ width: Math.max(480, total * ppf) }}
              onPointerDown={(e) => {
                if ((e.target as HTMLElement).closest('button')) return
                const el = e.currentTarget
                try { el.setPointerCapture(e.pointerId) } catch { /* ignore */ }
                ;(el as any)._m9vDragging = true
                seekFromClientX(e.clientX)
              }}
              onPointerMove={(e) => {
                const el = e.currentTarget as any
                if (el._m9vDragging) seekFromClientX(e.clientX)
              }}
              onPointerUp={(e) => {
                const el = e.currentTarget as any
                el._m9vDragging = false
                try { el.releasePointerCapture(e.pointerId) } catch { /* ignore */ }
              }}
              onPointerCancel={(e) => { (e.currentTarget as any)._m9vDragging = false }}
            >
              <div className="m9v-ruler">
                {Array.from({ length: Math.floor(total / 30) + 1 }).map((_, sec) => {
                  const frame = sec * 30
                  if (frame > total) return null
                  return <div key={sec} className="m9v-tick" style={{ left: frame * ppf }}><span>{sec}s</span></div>
                })}
              </div>
              <div className="m9v-track-row">
                {(timelineMeta.scenes || []).map((m: any) => {
                  const sc = draft.scenes.find((s) => s.id === m.id)
                  const selected = m.id === selectedSceneId
                  return (
                    <div
                      key={m.id}
                      className={`m9v-clip ${m.kind} ${selected ? 'selected' : ''} ${sc?.locked ? 'locked' : ''}`}
                      style={{ left: m.start_frame * ppf, width: Math.max(18, m.frames * ppf) }}
                      data-testid={`timeline-clip-${m.id}`}
                      data-start-frame={m.start_frame}
                      data-end-frame={m.end_frame}
                      data-scene-id={m.id}
                      draggable={!sc?.locked}
                      onDragStart={(e) => { if (sc?.locked) { e.preventDefault(); return } e.dataTransfer.setData('text/plain', m.id); setDragSceneId(m.id) }}
                      onDragOver={(e) => { if (dragSceneId) e.preventDefault() }}
                      onDrop={(e) => {
                        e.preventDefault()
                        const fromId = e.dataTransfer.getData('text/plain') || dragSceneId
                        setDragSceneId(null)
                        if (!fromId || fromId === m.id) return
                        const scenes = draftRef.current.scenes
                        reorderScene(scenes.findIndex((s) => s.id === fromId), scenes.findIndex((s) => s.id === m.id))
                      }}
                      onDragEnd={() => setDragSceneId(null)}
                      onClick={(e) => { e.stopPropagation(); setSelectedSceneId(m.id) }}
                      title={`${sc?.label || m.label} · ${m.duration.toFixed(2)}s · frames ${m.start_frame}–${m.end_frame - 1}${sc?.locked ? ' · locked' : ''}`}
                    >
                      <b>{sc?.label || m.label}</b>
                      <span>{m.duration.toFixed(2)}s · f{m.start_frame}–{m.end_frame - 1}{sc?.locked ? ' · LOCKED' : ''}</span>
                    </div>
                  )
                })}
                <div className="m9v-playhead" style={{ left: playhead * ppf }} data-testid="timeline-playhead" data-frame={playhead}><i /></div>
              </div>
              <div className="m9v-audio-lane" data-testid="audio-timeline-lane" data-audio-mode={audioMode}>
                <span className="m9v-audio-lane-tag">AUDIO</span>
                {audioMode === 'audio' && musicResolved && Number(musicResolved.effective_audible_duration_seconds || 0) > 0 && !musicResolved.mute && (
                  <div className={`m9v-audio-block music ${musicResolved.audible ? '' : 'inactive'}`} style={{ left: Number(musicResolved.timeline_start_seconds || 0) * 30 * ppf, width: Math.max(12, Number(musicResolved.effective_audible_duration_seconds || 0) * 30 * ppf) }} data-testid="audio-lane-music" data-start-seconds={musicResolved.timeline_start_seconds} data-duration-seconds={musicResolved.effective_audible_duration_seconds}>
                    <i />{musicResolved.asset?.name?.slice(0, 26)}{musicResolved.loop ? ' · loop' : ''}
                  </div>
                )}
                {audioMode === 'audio' && narrationResolved && Number(narrationResolved.effective_audible_duration_seconds || 0) > 0 && !narrationResolved.mute && (
                  <div className={`m9v-audio-block narration ${narrationResolved.audible ? '' : 'inactive'}`} style={{ left: Number(narrationResolved.timeline_start_seconds || 0) * 30 * ppf, width: Math.max(12, Number(narrationResolved.effective_audible_duration_seconds || 0) * 30 * ppf) }} data-testid="audio-lane-narration" data-start-seconds={narrationResolved.timeline_start_seconds} data-duration-seconds={narrationResolved.effective_audible_duration_seconds}>
                    <i />{narrationResolved.asset?.name?.slice(0, 26)}
                  </div>
                )}
                {audioMode === 'audio' && effectsResolved.map((er: any) => er.resolved_frame != null && er.resolved_frame >= 0 ? (
                  <button key={er.id} type="button" className={`m9v-audio-cue ${er.audible ? '' : 'inactive'}`} style={{ left: Number(er.resolved_frame) * ppf }} onClick={(e) => { e.stopPropagation(); userSeek(Number(er.resolved_frame)) }} data-testid={`audio-lane-effect-${er.id}`} data-resolved-frame={er.resolved_frame} title={`${er.asset?.name || 'Effect'} · frame ${er.resolved_frame} · ${er.start_seconds}s`}>◆</button>
                ) : null)}
                <span className="m9v-audio-lane-hint">{audioMode === 'audio' ? `${audioResolved?.audible_track_count ?? 0} audible track(s)` : 'silent export default'}</span>
              </div>
            </div>
          </div>
          <div className="m9v-timeline-foot">
            <span>Scene boundary mode: {(timelineMeta.scenes || []).map((m: any) => `${m.label || m.kind}: f${m.start_frame}–${m.end_frame - 1}`).join('  |  ')}</span>
          </div>
        </section>

        {/* RIGHT: properties */}
        <aside className="panel m9v-right" data-testid="properties-panel">
          <div className="m9v-tabs" role="tablist">
            {([['copy', 'Scene copy'], ['data', 'Data controls'], ['timing', 'Timing & motion'], ['style', 'Style'], ['audio', 'Audio'], ['history', 'History']] as Array<[PanelTab, string]>).map(([key, label]) => (
              <button key={key} role="tab" aria-selected={panelTab === key} className={panelTab === key ? 'active' : ''} onClick={() => setPanelTab(key)} data-testid={`tab-${key}`}>{label}</button>
            ))}
          </div>

          {panelTab === 'copy' && (!selectedScene ? <div className="state-card">Select a scene to edit its properties.</div> : (
            <div className="m9v-props" data-testid="copy-props">
              <div className="m9v-prop-head"><b>{selectedScene.label}</b><span className="muted small">{selectedScene.kind} scene{selectedLocked ? ' · locked' : ''}</span></div>
              <label className="m9v-field">Scene label
                <input value={selectedScene.label} maxLength={64} disabled={selectedLocked} onChange={(e) => updateSceneField((sc) => { sc.label = e.target.value })} data-testid="scene-label" />
              </label>
              {Object.keys(COPY_LIMITS).map((field) => {
                const long = ['subhead', 'takeaway', 'question'].includes(field)
                const isManual = manualFields.includes(field)
                return (
                  <label className="m9v-field" key={field}>
                    <span className="m9v-field-label">{COPY_LABELS[field]} {isManual && <em className="m9v-manual-tag" title="Manually edited text is preserved on data refresh; stale claims are flagged.">manual edit</em>}<span className="m9v-counter">{String(selectedScene.copy?.[field] || '').length}/{COPY_LIMITS[field]}</span></span>
                    {long ? (
                      <textarea value={selectedScene.copy?.[field] || ''} maxLength={COPY_LIMITS[field]} disabled={selectedLocked} rows={field === 'subhead' ? 3 : 2} onChange={(e) => updateCopy(field, e.target.value)} data-testid={`copy-${field}`} />
                    ) : (
                      <input value={selectedScene.copy?.[field] || ''} maxLength={COPY_LIMITS[field]} disabled={selectedLocked} onChange={(e) => updateCopy(field, e.target.value)} data-testid={`copy-${field}`} />
                    )}
                  </label>
                )
              })}
              <div className="m9v-help">Manual text edits are tracked per scene. An explicit data refresh updates only non-manual derived copy, preserves your text, and warns when refreshed evidence would change a claim you edited. Keep labels, endpoints, units, sample and source consistent with the pinned data.</div>
              {selectedLocked && <div className="m9v-locked-inline">Locked scene — unlock in the scene list to edit copy.</div>}
            </div>
          ))}

          {panelTab === 'data' && (
            <div className="m9v-props" data-testid="data-props">
              <div className="m9v-prop-head"><b>{comp.conversion?.is_template ? 'Template evidence - pinned' : comp.conversion?.is_converted ? 'Converted evidence - pinned' : `Template data controls · ${comp.template_key}`}</b><span className="muted small">Applies to the whole composition</span></div>
              <div className="m9v-data-summary" data-testid="data-summary">
                <span>Snapshot #{comp.snapshot_meta?.snapshot_id} · {comp.snapshot_meta?.data_date}</span>
                {comp.conversion?.is_converted && <span>Source project #{comp.conversion.source_project_id} · {comp.conversion.source_meta?.source_revision_label}</span>}
                {comp.conversion?.is_converted && <span>{comp.conversion.source_meta?.preset_label} · {comp.conversion.source_meta?.style_label}</span>}
                {comp.conversion?.is_converted && (comp.conversion.source_meta?.missing_imagery || []).length > 0 && <span>{comp.conversion.source_meta.missing_imagery.length} missing source image(s) shown with readable fallback marks</span>}
                {comp.conversion?.is_template && <span>Idea #{comp.conversion.source_meta?.inspiration_idea_id} · {comp.conversion.source_meta?.idea_title}</span>}
                {comp.conversion?.is_template && <span>{comp.conversion.template_id} · {comp.conversion.template_title} · {comp.conversion.source_meta?.style_label}</span>}
                {comp.conversion?.is_template && <span>Controls at creation: idea #{comp.conversion.source_meta?.controls?.idea_id} · {comp.conversion.source_meta?.controls?.duration_seconds}s · {comp.conversion.source_meta?.controls?.style}{comp.conversion.source_meta?.controls?.fixture_id ? ` · fixture #${comp.conversion.source_meta.controls.fixture_id}` : ''}</span>}
                {comp.dataset_summary?.teams != null && <span>{comp.dataset_summary.teams} teams in pinned data</span>}
                {comp.dataset_summary?.players != null && <span>{comp.dataset_summary.players} qualified players in pinned data</span>}
                {comp.dataset_summary?.fixtures != null && <span>{comp.dataset_summary.fixtures} verified fixtures · {comp.dataset_summary.week_label || `${comp.dataset_summary.week_start} to ${comp.dataset_summary.week_end}`}</span>}
              </div>
              {templateControls.map((ctrl) => {
                const val = draft.controls[ctrl.key]
                const testId = `control-${ctrl.key}`
                if (ctrl.type === 'select') {
                  return (
                    <label className="m9v-field" key={ctrl.key}><span className="m9v-field-label">{ctrl.label}</span>
                      <select value={String(val ?? ctrl.default)} onChange={(e) => updateControl(ctrl.key, e.target.value)} data-testid={testId}>
                        {ctrl.options.map((o: any) => <option key={o.value} value={o.value}>{o.label}</option>)}
                      </select>
                    </label>
                  )
                }
                if (ctrl.type === 'team_select' || ctrl.type === 'player_select' || ctrl.type === 'fixture_select') {
                  const listKey = ctrl.type === 'team_select' ? 'teams' : ctrl.type === 'player_select' ? 'players' : 'fixtures'
                  const list = options[listKey] || []
                  return (
                    <label className="m9v-field" key={ctrl.key}><span className="m9v-field-label">{ctrl.label}</span>
                      <select value={String(val ?? 'auto')} onChange={(e) => updateControl(ctrl.key, e.target.value)} data-testid={testId}>
                        {list.length === 0 && <option value="auto">Auto</option>}
                        {list.map((o: any) => <option key={String(o.value)} value={String(o.value)}>{o.label}</option>)}
                      </select>
                    </label>
                  )
                }
                return (
                  <label className="m9v-field" key={ctrl.key}><span className="m9v-field-label">{ctrl.label} <span className="m9v-range">{ctrl.min}–{ctrl.max}</span></span>
                    <input
                      type="number" min={ctrl.min} max={ctrl.max} step={ctrl.step || 1} value={val ?? ctrl.default}
                      onChange={(e) => { const v = e.target.value === '' ? NaN : Number(e.target.value); if (!Number.isNaN(v)) updateControl(ctrl.key, v) }}
                      data-testid={testId}
                    />
                  </label>
                )
              })}
              <div className="m9v-help">{comp.conversion?.is_template
                ? 'This video template composition is pinned to the validated snapshot and evidence used at creation. Template controls were applied when the video was created; data refresh is disabled and nothing is silently updated. Edit copy, timing, transitions, style, locks, revisions and exports independently, or create another video from the Video Templates library to use a different idea, duration, style or fixture.'
                : comp.conversion?.is_converted
                ? 'This converted Reel is pinned to the source project revision and frozen validated snapshot. Live template controls and data refresh are disabled; evidence values in the animated charts are frozen. Edit copy, timing, transitions or style here, save revisions and export independently. To use newer source evidence, save a new source revision and create a new conversion - the source and this video stay unchanged.'
                : 'Invalid values (out-of-range thresholds, missing subjects or insufficient pools) are rejected by the server with the exact reason shown above the preview. No values are invented; every chart derives endpoints, units and sample counts from the pinned dataset.'}</div>
              <div className="m9v-data-source"><b>Pinned source:</b> {comp.snapshot_meta?.source || 'Catch &amp; Stats'} · {comp.snapshot_meta?.data_date} · season {comp.snapshot_meta?.season_label}. {comp.conversion?.is_template ? 'Template compositions never refresh silently; the snapshot and pinned evidence above are fixed for this video.' : comp.conversion?.is_converted ? 'Converted reels never refresh silently; the source revision and snapshot above are fixed for this video.' : 'Explicit “Refresh data” compares a newer validated snapshot before you apply it.'}</div>
            </div>
          )}

          {panelTab === 'timing' && (!selectedScene ? <div className="state-card">Select a scene to edit timing.</div> : (
            <div className="m9v-props" data-testid="timing-props">
              <div className="m9v-prop-head"><b>Timing &amp; motion · {selectedScene.label}</b><span className="muted small">{selectedMeta ? `f${selectedMeta.start_frame}–${selectedMeta.end_frame - 1} · ${selectedMeta.frames} frames` : ''}</span></div>
              <label className="m9v-field">Scene duration (seconds)
                <input type="number" min={2} max={20} step={0.1} value={selectedScene.duration} disabled={selectedLocked} onChange={(e) => { const v = Number(e.target.value); if (Number.isFinite(v) && e.target.value !== '') updateSceneField((sc) => { sc.duration = v }) }} data-testid="scene-duration" />
                <span className="m9v-range">2.0–20.0s · total 5–60s</span>
              </label>
              <div className="m9v-two-col">
                <label className="m9v-field">Text delay (s)
                  <input type="number" min={0} max={3} step={0.05} value={selectedScene.timing.text_delay} disabled={selectedLocked} onChange={(e) => { const v = Number(e.target.value); if (Number.isFinite(v) && e.target.value !== '') updateTiming('text_delay', v) }} data-testid="scene-text_delay" />
                </label>
                <label className="m9v-field">Visual delay (s)
                  <input type="number" min={0} max={3} step={0.05} value={selectedScene.timing.visual_delay} disabled={selectedLocked} onChange={(e) => { const v = Number(e.target.value); if (Number.isFinite(v) && e.target.value !== '') updateTiming('visual_delay', v) }} data-testid="scene-visual_delay" />
                </label>
              </div>
              <div className="m9v-help">Text and visual delays are independent: copy animates from text delay while tiles/chart animation starts from visual delay. Opening hook text delay is capped at 0.55s so the hook completes within 2 seconds.</div>
              <div className="m9v-two-col">
                <label className="m9v-field">Speed ({Number(selectedScene.timing.speed).toFixed(2)}×)
                  <input type="range" min={0.5} max={2} step={0.05} value={selectedScene.timing.speed} disabled={selectedLocked} onChange={(e) => updateTiming('speed', Number(e.target.value))} data-testid="scene-speed" />
                </label>
                <label className="m9v-field">Easing
                  <select value={selectedScene.timing.easing} disabled={selectedLocked} onChange={(e) => updateTiming('easing', e.target.value)} data-testid="scene-easing">
                    {EASING_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                  </select>
                </label>
              </div>
              <label className="m9v-field">Animation style
                <select value={selectedScene.timing.animation} disabled={selectedLocked} onChange={(e) => updateTiming('animation', e.target.value)} data-testid="scene-animation">
                  <option value="stagger">Staggered reveal (default)</option>
                  <option value="together">Together / compact</option>
                </select>
              </label>
              <div className="m9v-two-col">
                <label className="m9v-field">Entry transition
                  <select value={selectedScene.transition} disabled={selectedLocked} onChange={(e) => updateTransition('transition', e.target.value)} data-testid="scene-transition">
                    {TRANSITION_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                  </select>
                </label>
                <label className="m9v-field">Transition duration (s)
                  <input type="number" min={0} max={1.2} step={0.05} value={selectedScene.transition_duration} disabled={selectedLocked || selectedScene.transition === 'cut'} onChange={(e) => { const v = Number(e.target.value); if (Number.isFinite(v) && e.target.value !== '') updateSceneField((sc) => { sc.transition_duration = v }) }} data-testid="scene-transition_duration" />
                </label>
              </div>
              <div className="m9v-two-col">
                <label className="m9v-field">Exit animation
                  <select value={selectedScene.exit} disabled={selectedLocked} onChange={(e) => updateTransition('exit', e.target.value)} data-testid="scene-exit">
                    {TRANSITION_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                  </select>
                </label>
                <label className="m9v-field">Exit duration (s)
                  <input type="number" min={0} max={1.2} step={0.05} value={selectedScene.exit_duration} disabled={selectedLocked || selectedScene.exit === 'cut'} onChange={(e) => { const v = Number(e.target.value); if (Number.isFinite(v) && e.target.value !== '') updateSceneField((sc) => { sc.exit_duration = v }) }} data-testid="scene-exit_duration" />
                </label>
              </div>
              <div className="m9v-help">Scene boundaries are exact frame ranges at 30 fps: each frame belongs to exactly one scene ([start, end)). Entry/exit transitions and easing render within the scene window; chart calculations and endpoints never change with easing or speed. Transition/exit duration is capped at half the scene duration.</div>
              {selectedLocked && <div className="m9v-locked-inline">Locked scene — unlock in the scene list to edit timing or transitions.</div>}
            </div>
          ))}

          {panelTab === 'style' && (!selectedScene ? <div className="state-card">Select a scene to edit style.</div> : (
            <div className="m9v-props" data-testid="style-props">
              <div className="m9v-prop-head"><b>Style · {selectedScene.label}</b><span className="muted small">{comp.series === 'wednesday' ? 'Orange Wednesday system' : 'Blue Sunday system'} (editable tokens)</span></div>
              <div className="m9v-color-grid">
                {COLOR_FIELDS.map(([field, label]) => (
                  <label className="m9v-color-field" key={field}>
                    <input type="color" value={colorHex(selectedScene.style[field])} disabled={selectedLocked} onChange={(e) => updateStyle(field, e.target.value.toUpperCase())} data-testid={`style-${field}`} aria-label={label} />
                    <span>{label}<code>{selectedScene.style[field]}</code></span>
                  </label>
                ))}
              </div>
              <div className="m9v-two-col">
                <label className="m9v-field">Background
                  <select value={selectedScene.style.background} disabled={selectedLocked} onChange={(e) => updateStyle('background', e.target.value)} data-testid="style-background">
                    <option value="gradient">Approved dark gradient</option>
                    <option value="grid">Grid / deep gradient</option>
                    <option value="solid">Solid background color</option>
                  </select>
                </label>
                <label className="m9v-check m9v-check-inline"><input type="checkbox" checked={Boolean(selectedScene.style.logo_enabled)} disabled={selectedLocked} onChange={(e) => updateStyle('logo_enabled', e.target.checked)} data-testid="style-logo_enabled" /> Official C&amp;S logo</label>
              </div>
              <label className="m9v-field">Font scale ({Math.round(Number(selectedScene.style.font_scale) * 100)}%)
                <input type="range" min={0.8} max={1.2} step={0.01} value={selectedScene.style.font_scale} disabled={selectedLocked} onChange={(e) => updateStyle('font_scale', Number(e.target.value))} data-testid="style-font_scale" />
              </label>
              <div className="m9v-three-col">
                <label className="m9v-field">Headline px
                  <input type="number" min={40} max={100} step={1} value={selectedScene.style.headline_size} disabled={selectedLocked} onChange={(e) => { const v = Number(e.target.value); if (Number.isFinite(v) && e.target.value !== '') updateStyle('headline_size', v) }} data-testid="style-headline_size" />
                </label>
                <label className="m9v-field">Subtitle px
                  <input type="number" min={20} max={40} step={1} value={selectedScene.style.subtitle_size} disabled={selectedLocked} onChange={(e) => { const v = Number(e.target.value); if (Number.isFinite(v) && e.target.value !== '') updateStyle('subtitle_size', v) }} data-testid="style-subtitle_size" />
                </label>
                <label className="m9v-field">Body px
                  <input type="number" min={22} max={38} step={1} value={selectedScene.style.body_size} disabled={selectedLocked} onChange={(e) => { const v = Number(e.target.value); if (Number.isFinite(v) && e.target.value !== '') updateStyle('body_size', v) }} data-testid="style-body_size" />
                </label>
              </div>
              <label className="m9v-check"><input type="checkbox" checked={safeZone} onChange={(e) => setSafeZone(e.target.checked)} data-testid="style-safe-zone-toggle" /> Safe-zone overlay in preview <em>never exported</em></label>
              <div className="m9v-help">Palette edits are scene-local and saved with the composition; approved examples and previous exports stay untouched. Font sizes multiply by font scale and are validated so essential content remains inside the 1080×1920 safe box (top 180, bottom 320, left 72, right 140 px). Export preflight blocks clipped or unreadable layouts with an actionable error.</div>
              {selectedLocked && <div className="m9v-locked-inline">Locked scene — unlock in the scene list to edit style.</div>}
            </div>
          ))}

          {panelTab === 'audio' && (
            <div className="m9v-props m9a-panel" data-testid="audio-props">
              <div className="m9v-prop-head"><b>Audio tracks &amp; preview</b><span className="muted small">Silent export is the default · no auto-add</span></div>
              <div className="m9a-master">
                <label className="m9v-check"><input type="checkbox" checked={Boolean(draft.audio.enabled)} onChange={(e) => updateAudio((a) => { a.enabled = e.target.checked })} data-testid="audio-enabled-toggle" /> Enable audio in export and preview</label>
                <label className="m9v-field">Master gain (dB)<input type="number" min={-24} max={6} step={0.5} value={draft.audio.master_gain_db ?? 0} onChange={(e) => { const v = audioNum(e); if (Number.isFinite(v)) updateAudio((a) => { a.master_gain_db = v }) }} data-testid="audio-master-gain" /></label>
                <div className={`m9a-mode ${audioMode}`} data-testid="audio-mode-summary" data-audio-mode={audioMode}>
                  {audioMode === 'audio'
                    ? `Audio export: AAC stereo 48 kHz · ${audioResolved?.audible_track_count ?? 0} audible track(s) · peak protected · timed to planned video duration`
                    : 'Silent export: no audio stream (default). Existing silent projects stay silent unless you explicitly enable audio here.'}
                </div>
                <div className="muted small">Preview audio starts only when you press Play (no autoplay). It follows the same resolved offsets, trims, loops, gains and fades as export; pausing or seeking stops audio immediately without overlapping sources. Audio is never added automatically.</div>
              </div>
              {audioWarnings.length > 0 && (
                <div className="warning m9a-warnings" data-testid="audio-warnings"><b>Audio warnings ({audioWarnings.length})</b><ul>{audioWarnings.map((w: string, i: number) => <li key={i}>{w}</li>)}</ul></div>
              )}

              <div className="m9a-section" data-testid="audio-music-section">
                <div className="m9a-section-head"><b>Music</b><span className="muted small">Looping supported · manual loop toggle</span></div>
                {!draft.audio.music ? (
                  <div className="m9a-add-row">
                    <select value={addMusicId} onChange={(e) => setAddMusicId(e.target.value)} data-testid="audio-music-select">
                      <option value="">Choose music from Audio Library…</option>
                      {musicAssetOptions.map((a: any) => <option key={a.id} value={a.id}>{assetOptionLabel(a)}</option>)}
                    </select>
                    <button className="button small" type="button" onClick={() => { addMusic(addMusicId); setAddMusicId('') }} disabled={!addMusicId} data-testid="audio-music-add">Add music</button>
                  </div>
                ) : (
                  <>
                    <label className="m9v-field">Music asset
                      <select value={draft.audio.music.asset_id} onChange={(e) => setTrackAsset('music', e.target.value)} data-testid="audio-music-asset-select">
                        {musicAssetOptions.map((a: any) => <option key={a.id} value={a.id}>{assetOptionLabel(a)}</option>)}
                      </select>
                    </label>
                    <div className="m9a-prov" data-testid="audio-music-provenance">{musicResolved?.asset ? <><b>{musicResolved.asset.name}</b> · {musicResolved.asset.source_kind === 'builtin' ? 'Original locally synthesized non-vocal demo loop' : 'User-imported local audio'} · license: {musicResolved.asset.license || '—'}</> : 'Loading asset metadata…'}</div>
                    <div className="m9v-three-col">
                      <label className="m9v-field">Offset (s)<input type="number" min={0} max={3600} step={0.1} value={draft.audio.music.offset_seconds ?? 0} onChange={(e) => { const v = audioNum(e); if (Number.isFinite(v)) updateMusicField('offset_seconds', v) }} data-testid="audio-music-offset" /></label>
                      <label className="m9v-field">Trim in (s)<input type="number" min={0} max={3600} step={0.1} value={draft.audio.music.trim_start_seconds ?? 0} onChange={(e) => { const v = audioNum(e); if (Number.isFinite(v)) updateMusicField('trim_start_seconds', v) }} data-testid="audio-music-trim-start" /></label>
                      <label className="m9v-field">Trim out (s, blank = end)<input type="number" min={0} max={3600} step={0.1} value={draft.audio.music.trim_end_seconds ?? ''} onChange={(e) => updateMusicField('trim_end_seconds', audioNum(e, true))} data-testid="audio-music-trim-end" /></label>
                    </div>
                    <div className="m9v-three-col">
                      <label className="m9v-field">Gain (dB)<input type="number" min={-36} max={12} step={0.5} value={draft.audio.music.gain_db ?? -8} onChange={(e) => { const v = audioNum(e); if (Number.isFinite(v)) updateMusicField('gain_db', v) }} data-testid="audio-music-gain" /></label>
                      <label className="m9v-field">Fade in (s)<input type="number" min={0} max={120} step={0.1} value={draft.audio.music.fade_in_seconds ?? 0} onChange={(e) => { const v = audioNum(e); if (Number.isFinite(v)) updateMusicField('fade_in_seconds', v) }} data-testid="audio-music-fade-in" /></label>
                      <label className="m9v-field">Fade out (s)<input type="number" min={0} max={120} step={0.1} value={draft.audio.music.fade_out_seconds ?? 0} onChange={(e) => { const v = audioNum(e); if (Number.isFinite(v)) updateMusicField('fade_out_seconds', v) }} data-testid="audio-music-fade-out" /></label>
                    </div>
                    <div className="m9a-checks">
                      <label className="m9v-check"><input type="checkbox" checked={Boolean(draft.audio.music.mute)} onChange={(e) => updateMusicField('mute', e.target.checked)} data-testid="audio-music-mute" /> Mute music</label>
                      <label className="m9v-check"><input type="checkbox" checked={Boolean(draft.audio.music.loop)} onChange={(e) => updateMusicField('loop', e.target.checked)} data-testid="audio-music-loop" /> Loop music to video end</label>
                      <button className="button small danger" type="button" onClick={() => updateAudio((a) => { a.music = null })} data-testid="audio-music-remove">Remove music</button>
                    </div>
                    <div className="m9a-resolved" data-testid="audio-music-resolved">{resolvedText(musicResolved)}</div>
                  </>
                )}
              </div>

              <div className="m9a-section" data-testid="audio-narration-section">
                <div className="m9a-section-head"><b>Narration (uploaded prerecorded audio only)</b><span className="muted small">No auto-loop · no microphone or voice synthesis</span></div>
                {!draft.audio.narration ? (
                  narrationAssetOptions.length === 0 ? (
                    <div className="muted small" data-testid="audio-narration-empty">No uploaded audio assets yet. Import a local prerecorded narration file in the Audio Library below (category Narration). Built-in demo loops and sound effects cannot be used as narration. No real cleared narration recording is bundled with this Studio.</div>
                  ) : (
                    <div className="m9a-add-row">
                      <select value={addNarrationId} onChange={(e) => setAddNarrationId(e.target.value)} data-testid="audio-narration-select">
                        <option value="">Choose uploaded narration from Audio Library…</option>
                        {narrationAssetOptions.map((a: any) => <option key={a.id} value={a.id}>{assetOptionLabel(a)}</option>)}
                      </select>
                      <button className="button small" type="button" onClick={() => { addNarration(addNarrationId); setAddNarrationId('') }} disabled={!addNarrationId} data-testid="audio-narration-add">Add narration</button>
                    </div>
                  )
                ) : (
                  <>
                    <label className="m9v-field">Narration asset (uploaded only)
                      <select value={draft.audio.narration.asset_id} onChange={(e) => setTrackAsset('narration', e.target.value)} data-testid="audio-narration-asset-select">
                        {narrationAssetOptions.map((a: any) => <option key={a.id} value={a.id}>{assetOptionLabel(a)}</option>)}
                      </select>
                    </label>
                    <div className="m9a-prov" data-testid="audio-narration-provenance">{narrationResolved?.asset ? <><b>{narrationResolved.asset.name}</b> · user-imported local audio · credit: {narrationResolved.asset.credit || '—'} · license: {narrationResolved.asset.license || '—'}</> : 'Loading asset metadata…'}</div>
                    <div className="m9v-three-col">
                      <label className="m9v-field">Offset (s)<input type="number" min={0} max={3600} step={0.1} value={draft.audio.narration.offset_seconds ?? 0} onChange={(e) => { const v = audioNum(e); if (Number.isFinite(v)) updateNarrationField('offset_seconds', v) }} data-testid="audio-narration-offset" /></label>
                      <label className="m9v-field">Trim in (s)<input type="number" min={0} max={3600} step={0.1} value={draft.audio.narration.trim_start_seconds ?? 0} onChange={(e) => { const v = audioNum(e); if (Number.isFinite(v)) updateNarrationField('trim_start_seconds', v) }} data-testid="audio-narration-trim-start" /></label>
                      <label className="m9v-field">Trim out (s, blank = end)<input type="number" min={0} max={3600} step={0.1} value={draft.audio.narration.trim_end_seconds ?? ''} onChange={(e) => updateNarrationField('trim_end_seconds', audioNum(e, true))} data-testid="audio-narration-trim-end" /></label>
                    </div>
                    <div className="m9v-three-col">
                      <label className="m9v-field">Gain (dB)<input type="number" min={-36} max={12} step={0.5} value={draft.audio.narration.gain_db ?? 0} onChange={(e) => { const v = audioNum(e); if (Number.isFinite(v)) updateNarrationField('gain_db', v) }} data-testid="audio-narration-gain" /></label>
                      <label className="m9v-field">Fade in (s)<input type="number" min={0} max={120} step={0.1} value={draft.audio.narration.fade_in_seconds ?? 0} onChange={(e) => { const v = audioNum(e); if (Number.isFinite(v)) updateNarrationField('fade_in_seconds', v) }} data-testid="audio-narration-fade-in" /></label>
                      <label className="m9v-field">Fade out (s)<input type="number" min={0} max={120} step={0.1} value={draft.audio.narration.fade_out_seconds ?? 0} onChange={(e) => { const v = audioNum(e); if (Number.isFinite(v)) updateNarrationField('fade_out_seconds', v) }} data-testid="audio-narration-fade-out" /></label>
                    </div>
                    <div className="m9a-checks">
                      <label className="m9v-check"><input type="checkbox" checked={Boolean(draft.audio.narration.mute)} onChange={(e) => updateNarrationField('mute', e.target.checked)} data-testid="audio-narration-mute" /> Mute narration</label>
                      <span className="muted small">Loop is intentionally not available for narration.</span>
                      <button className="button small danger" type="button" onClick={() => updateAudio((a) => { a.narration = null })} data-testid="audio-narration-remove">Remove narration</button>
                    </div>
                    <div className="m9a-resolved" data-testid="audio-narration-resolved">{resolvedText(narrationResolved)}</div>
                  </>
                )}
              </div>

              <div className="m9a-section" data-testid="audio-effects-section">
                <div className="m9a-section-head"><b>Sound effects</b><span className="muted small">Anchor to a scene boundary (follows reorder/duration) or a timeline frame</span></div>
                <div className="m9a-preset-row" data-testid="audio-effect-presets">
                  <button className="button small" type="button" onClick={() => addPresetEffect('opening')} data-testid="audio-effect-preset-opening">+ Opening sting (frame 0)</button>
                  <button className="button small" type="button" onClick={() => addPresetEffect('number-tick')} data-testid="audio-effect-preset-number-tick">+ Number tick (playhead)</button>
                  <button className="button small" type="button" onClick={() => addPresetEffect('bar-transition')} data-testid="audio-effect-preset-bar-transition">+ Bar transition (selected scene start)</button>
                  <button className="button small" type="button" onClick={() => addPresetEffect('reveal')} data-testid="audio-effect-preset-reveal">+ Reveal chime (selected scene start)</button>
                  <button className="button small" type="button" onClick={() => addPresetEffect('ranking-change')} data-testid="audio-effect-preset-ranking-change">+ Ranking change (selected scene start)</button>
                  <button className="button small" type="button" onClick={() => addPresetEffect('closing')} data-testid="audio-effect-preset-closing">+ Closing button (last scene start)</button>
                </div>
                <div className="m9a-effect-add">
                  <label className="m9v-field">Effect asset
                    <select value={addEffectAssetId} onChange={(e) => setAddEffectAssetId(e.target.value)} data-testid="audio-effect-asset-select">
                      <option value="">Choose SFX / uploaded audio…</option>
                      {effectAssetOptions.map((a: any) => <option key={a.id} value={a.id}>{assetOptionLabel(a)}</option>)}
                    </select>
                  </label>
                  <label className="m9v-field">Anchor
                    <select value={addEffectAnchor} onChange={(e) => setAddEffectAnchor(e.target.value)} data-testid="audio-effect-anchor-select">
                      <option value="scene_start">Scene start + offset frames</option>
                      <option value="scene_end">Scene end + offset frames</option>
                      <option value="timeline_frame">Chosen timeline frame</option>
                    </select>
                  </label>
                  {addEffectAnchor !== 'timeline_frame' && (
                    <label className="m9v-field">Scene
                      <select value={addEffectSceneId || selectedSceneId} onChange={(e) => setAddEffectSceneId(e.target.value)} data-testid="audio-effect-scene-select">
                        {draft.scenes.map((sc: any) => <option key={sc.id} value={sc.id}>{sc.label}</option>)}
                      </select>
                    </label>
                  )}
                  <label className="m9v-field">{addEffectAnchor === 'timeline_frame' ? 'Timeline frame' : 'Frame offset (signed)'}
                    <input type="number" step={1} value={addEffectFrame} onChange={(e) => setAddEffectFrame(e.target.value)} data-testid="audio-effect-frame-input" />
                  </label>
                  <button className="button small" type="button" onClick={addCustomEffect} disabled={!addEffectAssetId} data-testid="audio-effect-add">Add effect</button>
                </div>
                <div className="m9a-effect-list" data-testid="audio-effect-list">
                  {(draft.audio.effects || []).length === 0 && <div className="muted small">No sound effects attached. Use a preset above or add a custom timed effect.</div>}
                  {(draft.audio.effects || []).map((fx: any) => {
                    const er = effectRes(fx.id)
                    return (
                      <div className="m9a-effect-row" key={fx.id} data-testid={`audio-effect-row-${fx.id}`}>
                        <div className="m9a-effect-head">
                          <b>{fx.label || assetById(fx.asset_id)?.name || 'Effect'}</b>
                          <button className="button small danger" type="button" onClick={() => removeEffect(fx.id)} data-testid={`audio-effect-remove-${fx.id}`}>Remove</button>
                        </div>
                        <div className="m9v-three-col">
                          <label className="m9v-field">Asset
                            <select value={fx.asset_id} onChange={(e) => updateEffectField(fx.id, 'asset_id', Number(e.target.value))} data-testid={`audio-effect-asset-${fx.id}`}>
                              {effectAssetOptions.map((a: any) => <option key={a.id} value={a.id}>{assetOptionLabel(a)}</option>)}
                            </select>
                          </label>
                          <label className="m9v-field">Anchor
                            <select value={fx.anchor} onChange={(e) => updateEffectField(fx.id, 'anchor', e.target.value)} data-testid={`audio-effect-anchor-${fx.id}`}>
                              <option value="scene_start">Scene start</option><option value="scene_end">Scene end</option><option value="timeline_frame">Timeline frame</option>
                            </select>
                          </label>
                          {fx.anchor !== 'timeline_frame' ? (
                            <label className="m9v-field">Scene
                              <select value={fx.scene_id || ''} onChange={(e) => updateEffectField(fx.id, 'scene_id', e.target.value)} data-testid={`audio-effect-scene-${fx.id}`}>
                                {!draft.scenes.some((sc: any) => sc.id === fx.scene_id) && <option value={fx.scene_id || ''}>{fx.scene_id || 'Missing scene'} (parked)</option>}
                                {draft.scenes.map((sc: any) => <option key={sc.id} value={sc.id}>{sc.label}</option>)}
                              </select>
                            </label>
                          ) : (
                            <label className="m9v-field">Timeline frame
                              <input type="number" min={0} step={1} value={fx.timeline_frame ?? 0} onChange={(e) => { const v = audioNum(e); if (Number.isFinite(v)) updateEffectField(fx.id, 'timeline_frame', Math.round(v)) }} data-testid={`audio-effect-frame-${fx.id}`} />
                            </label>
                          )}
                        </div>
                        <div className="m9v-three-col">
                          {fx.anchor !== 'timeline_frame' ? (
                            <label className="m9v-field">Frame offset<input type="number" step={1} value={fx.frame_offset ?? 0} onChange={(e) => { const v = audioNum(e); if (Number.isFinite(v)) updateEffectField(fx.id, 'frame_offset', Math.round(v)) }} data-testid={`audio-effect-offset-${fx.id}`} /></label>
                          ) : <span />}
                          <label className="m9v-field">Gain (dB)<input type="number" min={-36} max={12} step={0.5} value={fx.gain_db ?? -6} onChange={(e) => { const v = audioNum(e); if (Number.isFinite(v)) updateEffectField(fx.id, 'gain_db', v) }} data-testid={`audio-effect-gain-${fx.id}`} /></label>
                          <label className="m9v-field">Fade in (s)<input type="number" min={0} max={30} step={0.05} value={fx.fade_in_seconds ?? 0} onChange={(e) => { const v = audioNum(e); if (Number.isFinite(v)) updateEffectField(fx.id, 'fade_in_seconds', v) }} data-testid={`audio-effect-fade-in-${fx.id}`} /></label>
                        </div>
                        <div className="m9v-three-col">
                          <label className="m9v-field">Fade out (s)<input type="number" min={0} max={30} step={0.05} value={fx.fade_out_seconds ?? 0} onChange={(e) => { const v = audioNum(e); if (Number.isFinite(v)) updateEffectField(fx.id, 'fade_out_seconds', v) }} data-testid={`audio-effect-fade-out-${fx.id}`} /></label>
                          <label className="m9v-field">Trim in (s)<input type="number" min={0} max={120} step={0.05} value={fx.trim_start_seconds ?? 0} onChange={(e) => { const v = audioNum(e); if (Number.isFinite(v)) updateEffectField(fx.id, 'trim_start_seconds', v) }} data-testid={`audio-effect-trim-start-${fx.id}`} /></label>
                          <label className="m9v-field">Trim out (s, blank=end)<input type="number" min={0} max={120} step={0.05} value={fx.trim_end_seconds ?? ''} onChange={(e) => updateEffectField(fx.id, 'trim_end_seconds', audioNum(e, true))} data-testid={`audio-effect-trim-end-${fx.id}`} /></label>
                        </div>
                        <div className="m9a-checks">
                          <label className="m9v-check"><input type="checkbox" checked={Boolean(fx.mute)} onChange={(e) => updateEffectField(fx.id, 'mute', e.target.checked)} data-testid={`audio-effect-mute-${fx.id}`} /> Mute effect</label>
                          <button className="button small" type="button" onClick={() => { const fr = er?.resolved_frame; if (fr != null && fr >= 0) userSeek(fr) }} data-testid={`audio-effect-seek-${fx.id}`}>Seek to cue</button>
                        </div>
                        <div className="m9a-resolved" data-testid={`audio-effect-resolved-${fx.id}`}>{resolvedText(er)}</div>
                      </div>
                    )
                  })}
                </div>
              </div>

              <details className="m9a-details" data-testid="audio-library-details" open>
                <summary>Audio Library — import local audio, rename metadata, provenance &amp; protected removal ({assets.length} assets)</summary>
                <AudioLibraryManager assets={assets} onRefresh={refreshAssetsAndResolved} compact />
              </details>
            </div>
          )}

          {panelTab === 'history' && (
            <div className="m9v-props" data-testid="history-props">
              <div className="m9v-prop-head"><b>Revision history</b><span className="muted small">{revisions.length} saved revisions</span></div>
              <div className="m9v-history-list" data-testid="revisions-list">
                {revisions.length === 0 && <div className="state-card">No revisions recorded yet.</div>}
                {revisions.map((rev: any) => (
                  <div className="m9v-history-row" key={rev.id} data-testid={`revision-row-${rev.id}`}>
                    <div><b>#{rev.id} · {rev.kind_label || rev.kind}</b><span>{fmtWhen(rev.created_at)} · {rev.scene_count} scenes · {Number(rev.duration || 0).toFixed(2)}s · snapshot #{rev.snapshot_id || '—'}</span>{rev.note && <em>{rev.note}</em>}{rev.claims_stale && <span className="m9v-chip warn">stale warnings: {rev.stale_warning_count}</span>}</div>
                    <button className="button m9v-small-btn" onClick={() => void restoreRevision(rev.id)} disabled={restoringId === rev.id} data-testid={`restore-revision-${rev.id}`}>{restoringId === rev.id ? 'Restoring…' : 'Restore'}</button>
                  </div>
                ))}
              </div>
              <div className="m9v-prop-head" style={{ marginTop: 18 }}><b>MP4 exports</b><span className="muted small">{renders.length} version(s) · never overwritten</span></div>
              <div className="m9v-history-list" data-testid="renders-list">
                {renders.length === 0 && <div className="state-card">No exports yet. Use “Export MP4” to render this composition locally.</div>}
                {renders.map((r: any) => (
                  <div className="m9v-history-row" key={r.id} data-testid={`render-row-${r.id}`}>
                    <div><b>#{r.id} · {r.status} {r.status === 'rendering' ? `· ${r.progress}%` : ''}</b><span>{fmtWhen(r.created_at)}{r.duration ? ` · ${Number(r.duration).toFixed(2)}s · ${r.frames} frames · ${(Number(r.bytes || 0) / 1048576).toFixed(2)} MiB` : ''}</span>{r.error && <em className="m9v-error-text">{r.error}</em>}{r.mp4_path && <code className="m9v-path">{r.mp4_path}</code>}</div>
                    {r.status === 'completed' && <a className="button m9v-small-btn" href={r.download_url} data-testid={`history-download-${r.id}`}>Download MP4</a>}
                  </div>
                ))}
              </div>
              <div className="m9v-help">Autosaves create revisions after edits settle; manual saves create named revisions. Restoring a revision is explicit and creates a new “restore” revision, so no history is lost. Data refresh adds “pre-refresh” and “data-refresh” revisions.</div>
            </div>
          )}
        </aside>
      </div>

      {/* Refresh data modal */}
      {refreshOpen && (
        <div className="m9v-modal-backdrop" role="dialog" aria-modal="true" aria-label="Refresh data" data-testid="refresh-modal">
          <div className="m9v-modal m9v-modal-wide">
            <div className="m9v-modal-head"><div><div className="eyebrow">Explicit data refresh</div><h2>Review before / after — nothing changes until Apply</h2></div><button className="m9v-x" onClick={() => { if (!refreshApplying) { setRefreshOpen(false); setRefreshDiff(null); setRefreshError('') } }} aria-label="Close" data-testid="refresh-cancel-x">×</button></div>
            {refreshLoading && <div className="state-card">Comparing pinned dataset against the current validated snapshot…</div>}
            {refreshError && <div className="warning error" data-testid="refresh-error">{refreshError}</div>}
            {refreshDiff && (
              <div className="m9v-refresh-body" data-testid="refresh-diff">
                <div className="m9v-refresh-summary">
                  <div><span>Snapshot before</span><b>#{refreshDiff.snapshot_before?.snapshot_id} · {refreshDiff.snapshot_before?.data_date}</b><em>{refreshDiff.snapshot_before?.season_label} · created {fmtWhen(refreshDiff.snapshot_before?.snapshot_created_at)}</em></div>
                  <div className="m9v-arrow">→</div>
                  <div><span>Snapshot after</span><b>#{refreshDiff.snapshot_after?.snapshot_id} · {refreshDiff.snapshot_after?.data_date}</b><em>{refreshDiff.snapshot_after?.season_label} · created {fmtWhen(refreshDiff.snapshot_after?.snapshot_created_at)}</em></div>
                </div>
                <div className="m9v-refresh-message" data-testid="refresh-message"><b>{refreshDiff.changed ? 'Changes found' : 'Already up to date'}:</b> {refreshDiff.message}</div>
                {refreshDiff.stale_warnings?.length > 0 && (
                  <div className="warning" data-testid="refresh-stale-warnings">
                    <b>Manual edits would become stale ({refreshDiff.stale_warnings.length})</b> — your text will be preserved, not overwritten:
                    <ul className="m9v-warning-list">{refreshDiff.stale_warnings.map((w: any, i: number) => <li key={i}><b>{w.scene_label} · {w.field}</b>: manual “{w.manual_value}” · refreshed evidence would read “{w.new_derived}”</li>)}</ul>
                  </div>
                )}
                {refreshDiff.dataset_diff?.changes?.length > 0 && (
                  <div>
                    <h3 className="m9v-modal-sub">Evidence changes ({refreshDiff.dataset_diff.change_count}{refreshDiff.dataset_diff.truncated ? ', first 80 shown' : ''})</h3>
                    <div className="m9v-diff-table-wrap">
                      <table className="m9v-diff-table" data-testid="refresh-dataset-diff">
                        <thead><tr><th>Entity</th><th>Subject</th><th>Field</th><th>Before</th><th>After</th></tr></thead>
                        <tbody>
                          {refreshDiff.dataset_diff.changes.map((ch: any, i: number) => (
                            <tr key={i}><td>{ch.entity}</td><td>{ch.label}</td><td>{ch.field}</td><td className="before">{ch.before == null ? '—' : String(ch.before)}</td><td className="after">{ch.after == null ? '—' : String(ch.after)}</td></tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
                {refreshDiff.copy_changes?.length > 0 && (
                  <div>
                    <h3 className="m9v-modal-sub">Derived copy changes ({refreshDiff.copy_changes.length})</h3>
                    <div className="m9v-diff-table-wrap">
                      <table className="m9v-diff-table" data-testid="refresh-copy-diff">
                        <thead><tr><th>Scene</th><th>Field</th><th>Before</th><th>After</th><th>Mode</th></tr></thead>
                        <tbody>
                          {refreshDiff.copy_changes.map((ch: any, i: number) => (
                            <tr key={i}><td>{ch.scene_label}</td><td>{ch.field}</td><td className="before">{ch.before}</td><td className="after">{ch.after}</td><td>{ch.manual ? <span className="m9v-chip warn">manual preserved</span> : <span className="m9v-chip">updated automatically</span>}</td></tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
                {!refreshDiff.changed && <div className="state-card">The pinned dataset, snapshot and derived copy already match the current validated data. Nothing needs to be applied.</div>}
                <div className="m9v-help">Manual copy edits are preserved. Non-manual derived copy updates automatically. Applying updates the pinned snapshot and dataset, saves “pre-refresh” and “data-refresh” revisions, and keeps the approved M9.3 v2 exports untouched.</div>
              </div>
            )}
            <div className="m9v-modal-actions">
              <button className="button" onClick={() => { setRefreshOpen(false); setRefreshDiff(null); setRefreshError('') }} disabled={refreshApplying} data-testid="refresh-cancel">Cancel</button>
              {refreshDiff?.changed && <button className="button primary" onClick={() => void applyRefresh()} disabled={refreshApplying || refreshLoading} data-testid="refresh-apply">{refreshApplying ? 'Applying refresh…' : 'Apply refresh to composition'}</button>}
              {refreshDiff && !refreshDiff.changed && <button className="button" onClick={() => void openRefresh()} disabled={refreshLoading}>Re-check data</button>}
            </div>
          </div>
        </div>
      )}

      {/* Export modal */}
      {exportOpen && (
        <div className="m9v-modal-backdrop" role="dialog" aria-modal="true" aria-label="Export MP4" data-testid="export-modal">
          <div className="m9v-modal">
            <div className="m9v-modal-head"><div><div className="eyebrow">{exportAudioMode === 'audio' ? 'Local audio MP4' : 'Local silent MP4'} · persistent local queue</div><h2>Export &amp; download</h2></div><button className="m9v-x" onClick={() => setExportOpen(false)} aria-label="Close" data-testid="export-close">×</button></div>
            <div className="m99-export-profile-row">
              <label className="m6-plan-field"><span>Output profile</span>
                <select value={exportProfile} onChange={(e) => setExportProfile(e.target.value)} disabled={exportStarting || modalActive} data-testid="export-profile-select">
                  {EXPORT_PROFILES.map((p) => <option key={p.key} value={p.key}>{p.label} — {p.width}×{p.height} @ {p.fps} fps CRF {p.crf}</option>)}
                </select>
              </label>
              <span className="muted small" data-testid="export-profile-description">{modalProfile.description || ''}</span>
            </div>
            <div className="m9v-export-spec" data-testid="export-audio-spec">{modalProfile.width}×{modalProfile.height} · CFR {modalProfile.fps} fps · H.264 High yuv420p · CRF {modalProfile.crf} ({EXPORT_CRF_RANGE[0]}–{EXPORT_CRF_RANGE[1]}) · faststart · {exportAudioMode === 'audio' ? 'AAC stereo 48 kHz audio (peak protected, trimmed/mixed to planned video duration)' : 'silent (no audio stream)'} · local queue (1 concurrent) · new output folder (never overwrites)</div>
            <div className={`m9a-export-summary ${exportAudioMode}`} data-testid="export-audio-summary" data-audio-mode={exportAudioMode}>
              {exportAudioMode === 'audio' ? (
                <><b>Audio export:</b> AAC stereo 48 kHz · {(audioResolved?.audible_track_count ?? 0)} audible track(s) · master {Number(draft.audio?.master_gain_db ?? 0)} dB · peak protection -1 dBFS · effects follow scene anchors and duration changes.
                {audioResolved?.music && <span> · Music: {audioResolved.music.asset?.name}{audioResolved.music.loop ? ' (loop)' : ''}</span>}
                {audioResolved?.narration && <span> · Narration: {audioResolved.narration.asset?.name}</span>}
                {(audioResolved?.effects || []).length > 0 && <span> · {(audioResolved?.effects || []).length} effect(s)</span>}</>
              ) : <><b>Silent export:</b> no audio stream will be written. {draft.audio?.enabled ? '' : 'Enable audio in the Audio tab to include AAC stereo 48 kHz music, narration and effects.'}</>}
              {audioWarnings.length > 0 && <ul className="m9a-warning-list">{audioWarnings.slice(0, 6).map((w: string, i: number) => <li key={i}>{w}</li>)}</ul>}
            </div>
            {exportError && <div className="warning error" data-testid="export-error">{exportError}</div>}
            {activeRender && (
              <div className="m9v-export-body" data-testid="export-body">
                <div className="m9v-export-head"><div><b>{activeRender.status === 'completed' ? 'Export complete' : activeRender.status === 'failed' ? 'Export failed' : activeRender.status === 'cancelled' ? 'Export cancelled' : `${renderStatusLabel(activeRender.status)} in local queue…`}</b><span>{activeRender.sequence_id}{activeRender.profile_label ? ` · ${activeRender.profile_label}` : ''}</span></div><span className={`m9v-chip ${activeRender.status === 'completed' ? 'ok' : ['failed', 'cancelled'].includes(activeRender.status) ? 'bad' : 'warn'}`} data-testid="render-status">{activeRender.status}</span></div>
                <div className="m9v-progress" aria-label="Render progress"><div className={`m9v-progress-bar ${activeRender.status}`} style={{ width: `${Math.max(activeRender.status === 'completed' ? 100 : activeRender.progress || 0, modalActive ? 2 : 0)}%` }} /></div>
                <div className="m9v-export-stage" data-testid="render-stage"><span>{activeRender.progress || 0}%</span> {activeRender.stage || renderStatusLabel(activeRender.status)}</div>
                {modalActive && (
                  <div className="m99-modal-progress" data-testid="render-live-progress">
                    {activeRender.status === 'queued' && activeRender.queue_position && <span className="m99-pill" data-testid="render-queue-position">queue position #{activeRender.queue_position}</span>}
                    <span data-testid="render-frames">frames {Number(activeRender.frames_done || 0)}/{activeRender.frames_total ?? '—'}</span>
                    {activeRender.render_fps && <span data-testid="render-fps">{Number(activeRender.render_fps).toFixed(1)} fps</span>}
                    {activeRender.eta_seconds !== null && activeRender.eta_seconds !== undefined && <span data-testid="render-eta">ETA {fmtEtaShort(activeRender.eta_seconds)}</span>}
                    {activeRender.eta_seconds === null && activeRender.status === 'rendering' && <span className="muted small">ETA available after enough frames</span>}
                  </div>
                )}
                {modalActive && (
                  <div className="m9a-export-cancel">
                    <button className="button small danger" type="button" onClick={() => void cancelActiveRender()} disabled={cancelRequested || activeRender.cancel_requested} data-testid="render-cancel-button">{cancelRequested || activeRender.cancel_requested ? 'Cancelling…' : activeRender.status === 'queued' ? 'Cancel queued render' : 'Cancel render'}</button>
                    <span className="muted small">One local worker (default concurrency 1) · cancel stops the queued/active render without publishing an output · completed exports are never altered</span>
                  </div>
                )}
                {(activeRender.status === 'failed' || activeRender.status === 'cancelled') && <div className={`warning ${activeRender.status === 'failed' ? 'error' : ''}`} data-testid="render-error"><b>{activeRender.status === 'cancelled' || activeRender.metadata?.cancelled ? 'Render cancelled:' : 'Renderer error:'}</b> {activeRender.error || 'Render cancelled before completion.'}<div className="m9v-banner-actions"><button className="button primary" onClick={() => void retryActiveRender()} data-testid="export-retry">Retry safely (new queued render)</button><a className="button" href="/exports" data-testid="export-open-center-error">Open Export Center</a></div></div>}
                {activeRender.status === 'completed' && (
                  <>
                    <div className="m9v-export-result" data-testid="export-result">
                      <div className="m9v-export-video-wrap"><video controls muted={activeRender.audio_mode !== 'audio'} playsInline preload="metadata" src={activeRender.mp4_url} poster={activeRender.frame_urls?.start || undefined} data-testid="export-video" /></div>
                      <div className="m9v-export-details">
                        <div className="m9v-export-stats">
                          <div><span>Output profile</span><b>{activeRender.width}×{activeRender.height} @ {activeRender.fps} fps · CRF {activeRender.crf}</b></div>
                          <div><span>Duration</span><b>{Number(activeRender.duration || 0).toFixed(2)}s</b></div>
                          <div><span>Frames</span><b>{activeRender.frames} @ {activeRender.fps} fps</b></div>
                          <div><span>Size</span><b>{(Number(activeRender.bytes || 0) / 1048576).toFixed(2)} MiB</b></div>
                          <div><span>Render time</span><b>{Number(activeRender.render_seconds || 0).toFixed(1)}s</b></div>
                        </div>
                        <div className="m9v-export-checks">
                          {Object.entries(activeRender.validation?.checks || {}).filter(([, v]) => v).length}/{Object.keys(activeRender.validation?.checks || {}).length} spec checks passed · faststart {activeRender.validation?.faststart?.ok ? 'OK' : 'FAIL'} · full decode {activeRender.validation?.decode?.ok ? 'OK' : 'FAIL'} · duration within 1 frame {activeRender.validation?.duration_within_one_frame ? 'OK' : 'FAIL'}
                        </div>
                        <div className="m9v-export-checks m9a-export-result" data-testid="export-audio-result" data-audio-mode={activeRender.audio_mode || 'silent'}>
                          {(activeRender.audio_mode || activeRender.metadata?.audio_mode) === 'audio' ? (
                            <>Audio: AAC {activeRender.audio_validation?.streams?.[0]?.sample_rate || 48000} Hz · {activeRender.audio_validation?.streams?.[0]?.channels || 2} ch · {activeRender.audio_tracks_count || 0} audible track(s) · peak {activeRender.audio_validation?.pcm?.peak_dbfs ?? '—'} dBFS · clipped samples {activeRender.audio_validation?.pcm?.clipped_samples ?? '—'} · mix {Number(activeRender.metadata?.audio_mix_seconds || 0).toFixed(2)}s {activeRender.audio_validation?.ok ? '· audio validation OK' : '· audio validation FAILED'}</>
                          ) : <>Silent export: no audio stream (0 audio streams) · audio validation OK</>}
                        </div>
                        <div className="m9v-download-row">
                          <a className="button primary" href={activeRender.download_url} data-testid="download-render">Download MP4</a>
                          <a className="button" href={activeRender.zip_url} data-testid="download-render-zip">Download ZIP bundle</a>
                          <a className="button" href={activeRender.mp4_url} target="_blank" rel="noreferrer" data-testid="open-render-mp4">Open MP4 in new tab</a>
                          <a className="button" href="/exports" data-testid="export-open-center">Open Export Center</a>
                        </div>
                        <code className="m9v-path" data-testid="render-mp4-path">{activeRender.mp4_path}</code>
                      </div>
                    </div>
                    <div className="m9v-export-frames">
                      {(['start', 'mid', 'end'] as const).map((label) => activeRender.frame_urls?.[label] ? (
                        <figure key={label}><img src={activeRender.frame_urls[label]} alt={`Exported ${label} frame`} /><figcaption>{label} · t={Number(activeRender.sample_times?.[label] || 0).toFixed(2)}s</figcaption></figure>
                      ) : null)}
                    </div>
                  </>
                )}
                {modalActive && <div className="m9v-help">Local persistent queue: one worker (default concurrency 1) processes renders in priority/FIFO order. You can close this panel and keep editing; live status, ETA, preview, MP4/ZIP downloads, cancel and retry remain available in Export Center (/exports).</div>}
              </div>
            )}
            <div className="m9v-modal-actions">
              {!modalActive && <button className="button" onClick={() => { setActiveRender(null); void startExport() }} disabled={saving || exportStarting} data-testid="export-render-again">{exportStarting ? 'Queueing export…' : activeRender?.status === 'completed' ? 'Render new version' : activeRender ? 'Start new export' : 'Start export'}</button>}
              {activeRender && <a className="button" href="/exports" data-testid="export-open-center-bottom">Open Export Center</a>}
              <button className="button" onClick={() => setExportOpen(false)} data-testid="export-close-bottom">Close</button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
