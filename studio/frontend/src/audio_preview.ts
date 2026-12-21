/* M9.7 editor audio preview engine.
   AudioContext is created lazily only after an explicit Play/Audition user
   action. Scheduling mirrors the server's resolved audio plan (offsets, source
   trim, loop, gain dB, linear fades) and uses the AudioContext clock as the
   composition clock while audio preview is active so video/audio stay aligned.
   No autoplay, no microphone, no system audio setting changes. */

export function dbToGain(db: number): number {
  const v = Number(db)
  return Math.pow(10, Number.isFinite(v) ? v / 20 : 0)
}

type ResolvedTrack = {
  role: string; asset_id: number; timeline_start_seconds: number; effective_audible_duration_seconds: number
  source_trim_start_seconds: number; source_trim_end_seconds: number; loop: boolean; gain_db: number
  fade_in_seconds: number; fade_out_seconds: number; fade_out_start_seconds: number; audible: boolean
  asset?: { file_url?: string; name?: string }
}

export class AudioPreviewEngine {
  ctx: AudioContext | null = null
  master: GainNode | null = null
  limiter: DynamicsCompressorNode | null = null
  buffers = new Map<number, AudioBuffer>()
  decodePromises = new Map<number, Promise<AudioBuffer>>()
  rawPromises = new Map<number, Promise<ArrayBuffer>>()
  activeSources: Array<{ source: AudioBufferSourceNode; gain: GainNode }> = []
  active = false
  startCtxTime = 0
  startTimeline = 0
  runToken = 0
  auditionSource: AudioBufferSourceNode | null = null

  private ensureContext(): AudioContext {
    if (!this.ctx) {
      const Ctor = (window as any).AudioContext || (window as any).webkitAudioContext
      if (!Ctor) throw new Error('Web Audio API is unavailable in this browser; audio preview is not available (export is unaffected).')
      this.ctx = new Ctor() as AudioContext
    }
    const ctx = this.ctx
    if (!this.master) {
      this.master = ctx.createGain()
      this.master.gain.value = 1
      this.limiter = ctx.createDynamicsCompressor()
      try {
        this.limiter.threshold.value = -3
        this.limiter.knee.value = 0
        this.limiter.ratio.value = 20
        this.limiter.attack.value = 0.003
        this.limiter.release.value = 0.25
      } catch { /* defaults are acceptable */ }
      this.master.connect(this.limiter)
      this.limiter.connect(ctx.destination)
    }
    return ctx
  }

  private async rawBuffer(assetId: number, fileUrl: string): Promise<ArrayBuffer> {
    let p = this.rawPromises.get(assetId)
    if (!p) {
      p = fetch(fileUrl, { credentials: 'same-origin', cache: 'no-store' }).then(async (res) => {
        if (!res.ok) throw new Error(`Audio file fetch failed (HTTP ${res.status}).`)
        return await res.arrayBuffer()
      }).catch((err) => { this.rawPromises.delete(assetId); throw err })
      this.rawPromises.set(assetId, p)
    }
    return await p
  }

  private async decodeTrack(assetId: number, fileUrl: string): Promise<AudioBuffer> {
    const existing = this.buffers.get(assetId)
    if (existing) return existing
    let p = this.decodePromises.get(assetId)
    if (!p) {
      p = (async () => {
        const raw = await this.rawBuffer(assetId, fileUrl)
        const ctx = this.ensureContext()
        const copy = raw.slice(0)
        const buf = await ctx.decodeAudioData(copy)
        this.buffers.set(assetId, buf)
        this.decodePromises.delete(assetId)
        return buf
      })().catch((err) => { this.decodePromises.delete(assetId); throw err })
      this.decodePromises.set(assetId, p)
    }
    return await p
  }

  /** Fetch raw audio bytes without creating an AudioContext (safe on page load). */
  async preload(resolved: any): Promise<void> {
    if (!resolved || !resolved.enabled) return
    const tracks = [resolved.music, resolved.narration, ...(resolved.effects || [])].filter(Boolean) as ResolvedTrack[]
    for (const t of tracks) {
      if (!t.audible || !t.asset?.file_url) continue
      try { await this.rawBuffer(t.asset_id, t.asset.file_url) } catch { /* surfaced on Play / export */ }
    }
  }

  stop(): void {
    this.runToken += 1
    this.active = false
    for (const item of this.activeSources) {
      try { item.source.onended = null; item.source.stop() } catch { /* already stopped */ }
      try { item.source.disconnect() } catch { /* ignore */ }
      try { item.gain.disconnect() } catch { /* ignore */ }
    }
    this.activeSources = []
    if (this.auditionSource) {
      try { this.auditionSource.stop() } catch { /* ignore */ }
      try { this.auditionSource.disconnect() } catch { /* ignore */ }
      this.auditionSource = null
    }
  }

  async close(): Promise<void> {
    this.stop()
    if (this.ctx) {
      try { await this.ctx.close() } catch { /* ignore */ }
      this.ctx = null
      this.master = null
      this.limiter = null
    }
    this.buffers.clear()
    this.decodePromises.clear()
    this.rawPromises.clear()
  }

  isActive(): boolean { return this.active }

  /** Composition timeline seconds derived from the AudioContext clock while playing. */
  timelineSeconds(): number | null {
    if (!this.active || !this.ctx) return null
    return this.startTimeline + Math.max(0, this.ctx.currentTime - this.startCtxTime)
  }

  /** Start preview audio for resolved plan from startSeconds; returns wait time (lead seconds). */
  async start(resolved: any, startSeconds: number): Promise<{ activeTracks: number; leadSeconds: number }> {
    this.stop()
    const token = this.runToken
    if (!resolved || !resolved.enabled) return { activeTracks: 0, leadSeconds: 0 }
    const tracks = [resolved.music, resolved.narration, ...(resolved.effects || [])].filter((t) => t && t.audible) as ResolvedTrack[]
    if (!tracks.length) return { activeTracks: 0, leadSeconds: 0 }
    const ctx = this.ensureContext()
    await ctx.resume()
    for (const t of tracks) {
      if (!t.asset?.file_url) throw new Error(`Audio asset #${t.asset_id} has no local file URL.`)
      await this.decodeTrack(t.asset_id, t.asset.file_url)
      if (token !== this.runToken) return { activeTracks: 0, leadSeconds: 0 }
    }
    if (token !== this.runToken) return { activeTracks: 0, leadSeconds: 0 }
    const lead = 0.06
    const when = ctx.currentTime + lead
    if (this.master) this.master.gain.setValueAtTime(dbToGain(resolved.master_gain_db ?? 0), when)
    let started = 0
    for (const tr of tracks) {
      const buf = this.buffers.get(tr.asset_id)
      if (!buf) continue
      const st = Number(tr.timeline_start_seconds) || 0
      const eff = Number(tr.effective_audible_duration_seconds) || 0
      if (eff <= 0.001 || !tr.audible) continue
      const end = st + eff
      if (end <= startSeconds + 0.005) continue
      const delay = Math.max(0, st - startSeconds)
      const playFrom = Math.max(0, startSeconds - st)
      if (playFrom >= eff - 0.005) continue
      const trimStart = Math.max(0, Number(tr.source_trim_start_seconds) || 0)
      const trimEnd = Math.max(trimStart + 0.001, Math.min(buf.duration, Number(tr.source_trim_end_seconds) || buf.duration))
      const trimDur = Math.max(0.001, trimEnd - trimStart)
      const loop = Boolean(tr.loop) && tr.role === 'music'
      const base = dbToGain(tr.gain_db ?? 0)
      const fadeIn = Math.max(0, Number(tr.fade_in_seconds) || 0)
      const fadeOut = Math.max(0, Number(tr.fade_out_seconds) || 0)
      const fadeOutStart = Math.max(0, Number(tr.fade_out_start_seconds ?? Math.max(0, eff - fadeOut)) || 0)
      const t0 = when + delay
      const ctxAtX = (x: number) => t0 + (x - playFrom)
      const factorAt = (x: number) => {
        let f = 1
        if (fadeIn > 0 && x < fadeIn) f = Math.min(f, Math.max(0, x / fadeIn))
        if (fadeOut > 0 && x > fadeOutStart) f = Math.min(f, Math.max(0, (eff - x) / Math.max(1e-6, eff - fadeOutStart)))
        return Math.max(0, Math.min(1, f))
      }
      const src = ctx.createBufferSource()
      src.buffer = buf
      const gain = ctx.createGain()
      const param = gain.gain
      param.cancelScheduledValues(0)
      param.setValueAtTime(base * factorAt(playFrom), t0)
      if (fadeIn > 0 && playFrom < fadeIn) {
        const xi = Math.min(eff, fadeIn)
        if (xi > playFrom + 1e-4) param.linearRampToValueAtTime(base * factorAt(xi), ctxAtX(xi))
      }
      if (fadeOut > 0 && eff > fadeOutStart) {
        const outStartX = Math.max(playFrom, fadeOutStart)
        if (outStartX > playFrom + 1e-4) {
          // clear any gap between fade-in end and fade-out start at full gain
          param.setValueAtTime(base * factorAt(outStartX), ctxAtX(outStartX))
        }
        param.linearRampToValueAtTime(0, ctxAtX(eff))
      }
      if (loop) {
        src.loop = true
        src.loopStart = trimStart
        src.loopEnd = trimEnd
        const offset = trimStart + (playFrom > 1e-4 ? (playFrom % trimDur) : 0)
        src.start(t0, Math.max(trimStart, Math.min(trimEnd - 0.0005, offset)))
        src.stop(ctxAtX(eff) + 0.02)
      } else {
        const remain = Math.max(0.001, eff - playFrom)
        const offset = Math.max(0, Math.min(buf.duration - 0.001, trimStart + playFrom))
        const maxPlay = Math.max(0.001, Math.min(remain, trimEnd - (trimStart + playFrom)))
        src.start(t0, offset, maxPlay)
        src.stop(ctxAtX(eff) + 0.02)
      }
      src.connect(gain)
      gain.connect(this.master as GainNode)
      const entry = { source: src, gain }
      src.onended = () => {
        try { src.disconnect() } catch { /* ignore */ }
        try { gain.disconnect() } catch { /* ignore */ }
        this.activeSources = this.activeSources.filter((x) => x !== entry)
      }
      this.activeSources.push(entry)
      started += 1
    }
    this.active = started > 0
    this.startCtxTime = when
    this.startTimeline = startSeconds
    return { activeTracks: started, leadSeconds: lead }
  }

  async audition(fileUrl: string): Promise<void> {
    this.stop()
    const ctx = this.ensureContext()
    await ctx.resume()
    const raw = await fetch(fileUrl, { credentials: 'same-origin', cache: 'no-store' }).then(async (r) => {
      if (!r.ok) throw new Error(`Audio file fetch failed (HTTP ${r.status}).`)
      return await r.arrayBuffer()
    })
    const buf = await ctx.decodeAudioData(raw.slice(0))
    if (!this.master) return
    const src = ctx.createBufferSource()
    src.buffer = buf
    const gain = ctx.createGain()
    gain.gain.value = dbToGain(-6)
    src.connect(gain)
    gain.connect(this.master)
    src.onended = () => { try { src.disconnect() } catch { /* */ } try { gain.disconnect() } catch { /* */ } if (this.auditionSource === src) this.auditionSource = null }
    this.auditionSource = src
    src.start()
  }
}
