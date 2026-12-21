import React, { useCallback, useEffect, useRef, useState } from 'react'
import { AudioPreviewEngine } from './audio_preview'

/* M9.7 integrated local Audio Library: upload user-selected local audio with
   ffprobe validation, rename metadata, protected deletion, provenance labels
   and explicit audition (no autoplay). Local only; no external media. */

type Json = Record<string, any>
const AUDIO_API = '/studio-api/v1/m9/audio'

function cookie(name: string): string {
  const v = document.cookie.split('; ').find((row) => row.startsWith(name + '='))
  return v ? decodeURIComponent(v.split('=').slice(1).join('=')) : ''
}
async function getJson(path: string): Promise<any> {
  const r = await fetch(path, { credentials: 'same-origin', cache: 'no-store' })
  const t = await r.text(); let d: any = null
  try { d = t ? JSON.parse(t) : null } catch { d = { error: t } }
  if (!r.ok) throw new Error(d?.error || `HTTP ${r.status}`)
  return d
}
async function postJson(path: string, payload: Json = {}): Promise<{ ok: boolean; status: number; data: any }> {
  const r = await fetch(path, { method: 'POST', credentials: 'same-origin', headers: { 'X-CSRFToken': cookie('csrftoken'), 'Content-Type': 'application/json' }, body: JSON.stringify(payload) })
  const t = await r.text(); let d: any = null
  try { d = t ? JSON.parse(t) : null } catch { d = { error: t } }
  return { ok: r.ok, status: r.status, data: d }
}
export async function loadAudioAssets(): Promise<{ assets: any[]; summary: any; contract: any }> {
  return await getJson(`${AUDIO_API}/assets/`)
}
export async function uploadAudioAsset(file: File, fields: { name?: string; category?: string; credit?: string; license?: string; source_url?: string; notes?: string }): Promise<{ ok: boolean; status: number; data: any }> {
  const form = new FormData()
  form.append('file', file)
  for (const k of ['name', 'category', 'credit', 'license', 'source_url', 'notes'] as const) {
    if (fields[k]) form.append(k, String(fields[k]))
  }
  const r = await fetch(`${AUDIO_API}/assets/upload/`, { method: 'POST', credentials: 'same-origin', headers: { 'X-CSRFToken': cookie('csrftoken') }, body: form })
  const t = await r.text(); let d: any = null
  try { d = t ? JSON.parse(t) : null } catch { d = { error: t } }
  return { ok: r.ok, status: r.status, data: d }
}
export function sourceLabel(asset: any): string {
  return asset?.is_builtin ? 'LOCAL SYNTH · ORIGINAL' : 'USER IMPORT'
}
export function assetOptionLabel(a: any): string {
  return `${a.name} — ${Number(a.duration_seconds || 0).toFixed(1)}s · ${a.is_builtin ? 'built-in original' : 'uploaded'}`
}

export function AudioLibraryManager({ assets, onRefresh, compact = false }: { assets: any[]; onRefresh: () => Promise<void> | void; compact?: boolean }) {
  const [file, setFile] = useState<File | null>(null)
  const [name, setName] = useState('')
  const [category, setCategory] = useState('music')
  const [credit, setCredit] = useState('')
  const [license, setLicense] = useState('')
  const [sourceUrl, setSourceUrl] = useState('')
  const [notes, setNotes] = useState('')
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState('')
  const [uploadOk, setUploadOk] = useState('')
  const [editingId, setEditingId] = useState<number | null>(null)
  const [editName, setEditName] = useState('')
  const [editCategory, setEditCategory] = useState('music')
  const [editCredit, setEditCredit] = useState('')
  const [editLicense, setEditLicense] = useState('')
  const [editSource, setEditSource] = useState('')
  const [editNotes, setEditNotes] = useState('')
  const [busyId, setBusyId] = useState<number | null>(null)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [auditionId, setAuditionId] = useState<number | null>(null)
  const fileInputRef = useRef<HTMLInputElement | null>(null)
  const engineRef = useRef<AudioPreviewEngine | null>(null)

  useEffect(() => () => { void engineRef.current?.close(); engineRef.current = null }, [])

  async function submitUpload(e: React.FormEvent) {
    e.preventDefault()
    setUploadError(''); setUploadOk('')
    if (!file) { setUploadError('Choose a local MP3, WAV, M4A/AAC or OGG file first.'); return }
    setUploading(true)
    try {
      const res = await uploadAudioAsset(file, { name, category, credit, license, source_url: sourceUrl, notes })
      if (res.ok && res.data?.ok) {
        setUploadOk(res.data.message || `Imported ${res.data.asset?.name}.`)
        setFile(null); setName(''); setCredit(''); setLicense(''); setSourceUrl(''); setNotes('')
        if (fileInputRef.current) fileInputRef.current.value = ''
        await onRefresh()
      } else {
        setUploadError(res.data?.error || `Import failed (HTTP ${res.status}).`)
      }
    } catch (err: any) { setUploadError(String(err?.message || err)) }
    finally { setUploading(false) }
  }

  function startEdit(a: any) {
    setEditingId(a.id); setEditName(a.name); setEditCategory(a.category); setEditCredit(a.credit || ''); setEditLicense(a.license || ''); setEditSource(a.source_url || ''); setEditNotes(a.notes || '')
    setError(''); setMessage('')
  }

  async function saveEdit(assetId: number) {
    setBusyId(assetId); setError(''); setMessage('')
    try {
      const res = await postJson(`${AUDIO_API}/assets/${assetId}/rename/`, { name: editName, category: editCategory, credit: editCredit, license: editLicense, source_url: editSource, notes: editNotes })
      if (res.ok && res.data?.ok) { setEditingId(null); setMessage(res.data.message || 'Asset metadata updated.'); await onRefresh() }
      else setError(res.data?.error || `Update failed (HTTP ${res.status}).`)
    } catch (err: any) { setError(String(err?.message || err)) }
    finally { setBusyId(null) }
  }

  async function deleteAsset(assetId: number) {
    setBusyId(assetId); setError(''); setMessage('')
    try {
      const res = await postJson(`${AUDIO_API}/assets/${assetId}/delete/`, {})
      if (res.ok && res.data?.ok) { setMessage(res.data.message || 'Audio asset deleted.'); await onRefresh() }
      else setError(res.data?.error || `Delete failed (HTTP ${res.status}).`)
    } catch (err: any) { setError(String(err?.message || err)) }
    finally { setBusyId(null) }
  }

  async function audition(a: any) {
    setError('')
    if (auditionId === a.id) {
      engineRef.current?.stop(); setAuditionId(null); return
    }
    try {
      const engine = engineRef.current || (engineRef.current = new AudioPreviewEngine())
      await engine.audition(a.file_url)
      setAuditionId(a.id)
    } catch (err: any) { setError(`Audition failed: ${String(err?.message || err)}`) }
  }

  return (
    <div className={`m9a-library ${compact ? 'compact' : ''}`} data-testid="audio-library-manager">
      {error && <div className="warning error" data-testid="audio-library-error">{error}</div>}
      {message && <div className="m9v-status-line" data-testid="audio-library-message">{message}</div>}
      <div className="m9v-subhead">Import local audio</div>
      <form className="m9a-upload-form" onSubmit={(e) => void submitUpload(e)} data-testid="audio-upload-form">
        <div className="m9a-upload-row">
          <label className="m9v-field">Local audio file (MP3, WAV, M4A/AAC, OGG)
            <input ref={fileInputRef} type="file" accept=".mp3,.wav,.m4a,.aac,.ogg,audio/mpeg,audio/wav,audio/mp4,audio/aac,audio/ogg" onChange={(e) => { setFile(e.target.files?.[0] || null); setUploadError('') }} data-testid="audio-upload-file" />
          </label>
          <label className="m9v-field">Display name (optional)
            <input value={name} onChange={(e) => setName(e.target.value)} maxLength={160} placeholder="Defaults to filename" data-testid="audio-upload-name" />
          </label>
          <label className="m9v-field">Category
            <select value={category} onChange={(e) => setCategory(e.target.value)} data-testid="audio-upload-category">
              <option value="music">Music</option><option value="narration">Narration</option><option value="sfx">Sound effect</option><option value="other">Other audio</option>
            </select>
          </label>
        </div>
        <div className="m9a-upload-row">
          <label className="m9v-field">Credit / source note (optional)
            <input value={credit} onChange={(e) => setCredit(e.target.value)} maxLength={240} placeholder="e.g. Cleared recording supplied by editor" data-testid="audio-upload-credit" />
          </label>
          <label className="m9v-field">License / rights note (optional)
            <input value={license} onChange={(e) => setLicense(e.target.value)} maxLength={240} placeholder="e.g. Internal cleared use only" data-testid="audio-upload-license" />
          </label>
          <label className="m9v-field">Source reference (optional)
            <input value={sourceUrl} onChange={(e) => setSourceUrl(e.target.value)} maxLength={300} placeholder="No URL is fetched" data-testid="audio-upload-source" />
          </label>
        </div>
        <label className="m9v-field">Notes (optional)
          <input value={notes} onChange={(e) => setNotes(e.target.value)} maxLength={1000} placeholder="Provenance / fixture description (e.g. non-speech test fixture)" data-testid="audio-upload-notes" />
        </label>
        <div className="m9a-upload-actions">
          <button className="button primary" type="submit" disabled={uploading} data-testid="audio-upload-submit">{uploading ? 'Validating & importing…' : 'Import into Audio Library'}</button>
          <span className="muted small">The original selected local file is copied into the local library; nothing is uploaded to the internet. Format, codec and duration are validated with ffprobe; invalid/unsupported files are rejected with a clear reason.</span>
        </div>
        {uploadError && <div className="warning error" data-testid="audio-upload-error">{uploadError}</div>}
        {uploadOk && <div className="m9v-status-line" data-testid="audio-upload-success">{uploadOk}</div>}
      </form>

      <div className="m9v-subhead" style={{ marginTop: 12 }}>Audio assets ({assets.length})</div>
      <div className="m9a-list" data-testid="audio-library-list">
        {assets.length === 0 && <div className="state-card">No audio assets yet.</div>}
        {assets.map((a: any) => (
          <div className={`m9a-asset-row ${a.is_builtin ? 'builtin' : 'upload'}`} key={a.id} data-testid={`audio-asset-row-${a.id}`} data-source-kind={a.source_kind}>
            <div className="m9a-asset-head">
              <div className="m9a-asset-title">
                <b>{a.name}</b>
                <span className={`m9a-badge ${a.is_builtin ? 'builtin' : 'upload'}`}>{sourceLabel(a)}</span>
                <span className="m9a-badge cat">{a.category}</span>
              </div>
              <div className="m9a-asset-actions">
                <button className="button m9v-small-btn" type="button" onClick={() => void audition(a)} data-testid={`audio-asset-audition-${a.id}`}>{auditionId === a.id ? 'Stop audition' : 'Audition'}</button>
                {!a.is_builtin && <button className="button m9v-small-btn" type="button" onClick={() => startEdit(a)} data-testid={`audio-asset-edit-${a.id}`}>Rename / metadata</button>}
                {!a.is_builtin && <button className="button m9v-small-btn danger" type="button" disabled={busyId === a.id} onClick={() => void deleteAsset(a.id)} data-testid={`audio-asset-delete-${a.id}`}>{busyId === a.id ? 'Removing…' : 'Remove'}</button>}
              </div>
            </div>
            <div className="m9a-asset-meta">
              <span>{Number(a.duration_seconds || 0).toFixed(2)}s</span>
              <span>{(a.format_name || 'audio').replace(',', ' / ')} · {a.codec || 'audio'}</span>
              <span>{a.sample_rate} Hz · {a.channels} ch</span>
              {a.size_bytes ? <span>{(a.size_bytes / 1048576).toFixed(2)} MiB</span> : null}
              {a.referenced_by_count ? <span className="m9v-chip">{a.referenced_by_count} composition(s)</span> : <span className="muted">unused</span>}
            </div>
            <div className="m9a-provenance">
              <div><b>Provenance:</b> {a.provenance_label}</div>
              <div><b>Credit:</b> {a.credit || '—'} · <b>License:</b> {a.license || '—'}{a.source_url ? <> · <b>Source ref:</b> {a.source_url}</> : null}</div>
              {a.notes && <div><b>Notes:</b> {a.notes}</div>}
              <div className="muted small">Original filename: {a.original_filename || '—'} (local library copy preserved; storage paths are never exposed in public content)</div>
            </div>
            {editingId === a.id && (
              <div className="m9a-edit-form" data-testid={`audio-asset-edit-form-${a.id}`}>
                <div className="m9a-upload-row">
                  <label className="m9v-field">Name<input value={editName} onChange={(e) => setEditName(e.target.value)} maxLength={160} data-testid={`audio-asset-name-${a.id}`} /></label>
                  <label className="m9v-field">Category
                    <select value={editCategory} onChange={(e) => setEditCategory(e.target.value)} data-testid={`audio-asset-category-${a.id}`}>
                      <option value="music">Music</option><option value="narration">Narration</option><option value="sfx">Sound effect</option><option value="other">Other audio</option>
                    </select>
                  </label>
                </div>
                <div className="m9a-upload-row">
                  <label className="m9v-field">Credit<input value={editCredit} onChange={(e) => setEditCredit(e.target.value)} maxLength={240} /></label>
                  <label className="m9v-field">License<input value={editLicense} onChange={(e) => setEditLicense(e.target.value)} maxLength={240} /></label>
                  <label className="m9v-field">Source ref<input value={editSource} onChange={(e) => setEditSource(e.target.value)} maxLength={300} /></label>
                </div>
                <label className="m9v-field">Notes<input value={editNotes} onChange={(e) => setEditNotes(e.target.value)} maxLength={1000} /></label>
                <div className="m9a-upload-actions">
                  <button className="button primary" type="button" disabled={busyId === a.id} onClick={() => void saveEdit(a.id)} data-testid={`audio-asset-save-${a.id}`}>{busyId === a.id ? 'Saving…' : 'Save metadata'}</button>
                  <button className="button" type="button" onClick={() => setEditingId(null)}>Cancel</button>
                  <span className="muted small">Renaming changes display metadata only; composition references use the immutable asset id and remain valid.</span>
                </div>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}

export function M9AudioLibraryPage() {
  const [assets, setAssets] = useState<any[]>([])
  const [summary, setSummary] = useState<any>({})
  const [contract, setContract] = useState<any>({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const refresh = useCallback(async () => {
    try {
      const data = await loadAudioAssets()
      setAssets(data.assets || []); setSummary(data.summary || {}); setContract(data.contract || {}); setError('')
    } catch (err: any) { setError(String(err?.message || err)) } finally { setLoading(false) }
  }, [])
  useEffect(() => { void refresh() }, [refresh])
  return (
    <div data-testid="audio-library-page">
      <div className="page-head">
        <div>
          <div className="eyebrow">M9.7 Local Audio Library · original demo loops, subtle SFX and user imports</div>
          <h1>Audio Library</h1>
          <p>Locally generated original non-vocal instrumental demo loops and subtle sound effects plus explicit import of user-selected local MP3, WAV, M4A/AAC and OGG files. No external media, commercial music fetching, microphone recording, voice synthesis/cloning, autoplay or system audio changes. Silent export remains the default in every composition.</p>
        </div>
        <div className="page-action">
          <a className="button primary" href="/video/templates" onClick={(e) => { e.preventDefault(); window.history.pushState({}, '', '/video/templates'); window.dispatchEvent(new PopStateEvent('popstate')) }}>Video Templates</a>
          <a className="button" href="/video" onClick={(e) => { e.preventDefault(); window.history.pushState({}, '', '/video'); window.dispatchEvent(new PopStateEvent('popstate')) }}>Video Studio</a>
        </div>
      </div>
      {error && <div className="warning error" data-testid="audio-library-page-error">{error}</div>}
      <div className="vt-stats">
        <div><span>Total assets</span><b>{summary.total ?? 0}</b><small>local library</small></div>
        <div><span>Built-in originals</span><b>{summary.builtin ?? 0}</b><small>3 demo loops + 6 subtle SFX</small></div>
        <div><span>User imports</span><b>{summary.uploads ?? 0}</b><small>MP3, WAV, M4A/AAC, OGG</small></div>
        <div><span>Export default</span><b>Silent</b><small>no audio stream unless enabled</small></div>
        <div><span>Enabled export</span><b>AAC 48k</b><small>stereo · peak protected</small></div>
      </div>
      <div className="panel">
        {loading ? <div className="state-card">Loading the local Audio Library…</div> : <AudioLibraryManager assets={assets} onRefresh={refresh} />}
        {contract?.builtin_provenance && <div className="m9v-help" style={{ marginTop: 12 }}><b>Built-in provenance:</b> {contract.builtin_provenance}. <b>License:</b> {contract.builtin_license}. <b>Limits:</b> {contract.max_duration_seconds}s max, {Math.round((contract.max_upload_bytes || 0) / 1048576)} MiB max per import. Allowed: {(contract.allowed_import_formats || []).join(', ')}.</div>}
      </div>
    </div>
  )
}
