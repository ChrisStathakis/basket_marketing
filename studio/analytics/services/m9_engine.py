"""M9 deterministic animation engine and video renderer.

Every frame is derived purely from explicit frame index, fps, scene config and
frozen evidence embedded in the generated HTML/SVG. The browser is used only as
a deterministic rasterizer: no CSS transitions, real-time playback, random
values, remote assets or screenshot motion are used. Frames are streamed as PNG
bytes directly into FFmpeg stdin and encoded to H.264/yuv420p/CFR/faststart.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import time
from pathlib import Path

from analytics.services import m9_design
from analytics.services.m9_design import CANVAS, SAFE_BOX


class M9RenderError(RuntimeError):
    pass


FFMPEG_CRF = 19


def ffmpeg_binary() -> str:
    return os.environ.get("M9_FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"


def ffprobe_binary() -> str:
    return os.environ.get("M9_FFPROBE") or shutil.which("ffprobe") or "ffprobe"


M9_RUNTIME_JS = r"""
(function(){
  const SCENE = window.M9_SCENE || {fps:30, quiz_answers:{}};
  const nodes = Array.from(document.querySelectorAll('[data-anim]'));
  function clamp01(v){ return Math.max(0, Math.min(1, v)); }
  function easeOutCubic(x){ x = clamp01(x); return 1 - Math.pow(1 - x, 3); }
  function easeInOutCubic(x){ x = clamp01(x); return x < 0.5 ? 4*x*x*x : 1 - Math.pow(-2*x + 2, 3)/2; }
  function progress(el, t){
    const s = parseFloat(el.dataset.start || '0');
    const d = parseFloat(el.dataset.dur || '0.6');
    if (!(d > 0)) return t >= s ? 1 : 0;
    return clamp01((t - s) / d);
  }
  function fixed(value, decimals, signed){
    const d = Math.max(0, parseInt(decimals || '1', 10));
    let v = Number(value);
    if (!isFinite(v)) v = 0;
    if (Math.abs(v) < 0.5 * Math.pow(10, -d)) v = 0;
    const text = v.toFixed(d);
    if (signed === '1' && v > 0) return '+' + text;
    return text;
  }
  function fmtCount(el, value, p){
    const from = parseFloat(el.dataset.from || '0');
    const final = parseFloat(el.dataset.final || '0');
    const pe = easeOutCubic(p);
    const prefix = el.dataset.prefix || '';
    const suffix = el.dataset.suffix || '';
    el.style.opacity = p > 0 ? '1' : '0';
    if (p >= 1 && el.dataset.finalText !== undefined && el.dataset.finalText !== '') {
      el.textContent = prefix + el.dataset.finalText + suffix;
      return;
    }
    const v = from + (final - from) * pe;
    el.textContent = prefix + fixed(v, el.dataset.decimals || '1', el.dataset.signed || '0') + suffix;
  }
  function setBarH(el, p){
    const x0 = parseFloat(el.dataset.x0 || '0');
    const x1 = parseFloat(el.dataset.x1 || '0');
    const y = parseFloat(el.dataset.y || '0');
    const h = parseFloat(el.dataset.h || '0');
    const cur = x0 + (x1 - x0) * easeOutCubic(p);
    el.setAttribute('x', Math.min(x0, cur).toFixed(2));
    el.setAttribute('width', Math.abs(cur - x0).toFixed(2));
    el.setAttribute('y', y.toFixed(2));
    el.setAttribute('height', h.toFixed(2));
    el.style.opacity = p > 0 ? '1' : '0';
  }
  function setBarV(el, p){
    const x = parseFloat(el.dataset.x || '0');
    const w = parseFloat(el.dataset.w || '0');
    const y0 = parseFloat(el.dataset.y0 || '0');
    const y1 = parseFloat(el.dataset.y1 || '0');
    const cur = y0 + (y1 - y0) * easeOutCubic(p);
    el.setAttribute('x', x.toFixed(2));
    el.setAttribute('width', w.toFixed(2));
    el.setAttribute('y', Math.min(y0, cur).toFixed(2));
    el.setAttribute('height', Math.abs(cur - y0).toFixed(2));
    el.style.opacity = p > 0 ? '1' : '0';
  }
  function trackerPosition(el, t){
    let steps = [];
    try { steps = JSON.parse(el.dataset.steps || '[]'); } catch (e) { steps = []; }
    if (!steps.length) return null;
    if (t < steps[0].start) return {x: steps[0].x, y: steps[0].y, opacity: 0};
    let idx = 0;
    for (let i = 0; i < steps.length; i++) { if (t >= steps[i].start) idx = i; }
    const step = steps[idx];
    const prev = idx > 0 ? steps[idx - 1] : step;
    const trans = parseFloat(el.dataset.trans || '0.35');
    const k = idx > 0 ? easeInOutCubic(clamp01((t - step.start) / trans)) : 1;
    const x = prev.x + (step.x - prev.x) * k;
    const y = prev.y + (step.y - prev.y) * k;
    let opacity = clamp01((t - steps[0].start) / 0.25);
    if (t > steps[steps.length - 1].end + 0.25) {
      opacity = clamp01(1 - (t - steps[steps.length - 1].end - 0.25) / 0.35);
    }
    return {x, y, opacity};
  }
  window.M9 = window.M9 || {};
  window.M9.scene = SCENE;
  window.M9.renderFrame = function(frame){
    const fps = SCENE.fps || 30;
    const t = frame / fps;
    for (const el of nodes) {
      const type = el.dataset.anim;
      const p = progress(el, t);
      const pe = easeOutCubic(p);
      if (type === 'fade') {
        el.style.opacity = String(p);
      } else if (type === 'fade-in-out') {
        const inS = parseFloat(el.dataset.inStart || '0');
        const inD = parseFloat(el.dataset.inDur || '0.4');
        const pin = clamp01((t - inS) / Math.max(0.0001, inD));
        el.style.opacity = String(Math.min(pin, 1 - p));
      } else if (type === 'fade-up') {
        el.style.opacity = String(p);
        el.style.transform = 'translateY(' + ((1 - pe) * 18).toFixed(2) + 'px)';
      } else if (type === 'fade-left') {
        el.style.opacity = String(p);
        el.style.transform = 'translateX(' + ((1 - pe) * -24).toFixed(2) + 'px)';
      } else if (type === 'fade-right') {
        el.style.opacity = String(p);
        el.style.transform = 'translateX(' + ((1 - pe) * 24).toFixed(2) + 'px)';
      } else if (type === 'scale-in') {
        el.style.opacity = String(p);
        el.style.transform = 'scale(' + Math.max(0.001, 0.25 + 0.75 * pe).toFixed(4) + ')';
      } else if (type === 'dot-in') {
        el.style.opacity = String(p);
        el.style.transform = 'scale(' + Math.max(0.001, 0.25 + 0.75 * pe).toFixed(4) + ')';
      } else if (type === 'count') {
        fmtCount(el, 0, p);
      } else if (type === 'bar-h') {
        setBarH(el, p);
      } else if (type === 'bar-v') {
        setBarV(el, p);
      } else if (type === 'width-grow') {
        const x = parseFloat(el.dataset.x || '0');
        const w = parseFloat(el.dataset.width || '0');
        const y = parseFloat(el.dataset.y || '0');
        const h = parseFloat(el.dataset.height || '0');
        el.setAttribute('x', x.toFixed(2));
        el.setAttribute('y', y.toFixed(2));
        el.setAttribute('height', h.toFixed(2));
        el.setAttribute('width', Math.max(0, w * easeOutCubic(p)).toFixed(2));
        el.style.opacity = p > 0 ? '1' : '0';
      } else if (type === 'height-grow') {
        const x = parseFloat(el.dataset.x || '0');
        const w = parseFloat(el.dataset.width || '0');
        const y0 = parseFloat(el.dataset.y || '0');
        const h = parseFloat(el.dataset.height || '0');
        const cur = h * easeOutCubic(p);
        el.setAttribute('x', x.toFixed(2));
        el.setAttribute('width', w.toFixed(2));
        el.setAttribute('y', (y0 + h - cur).toFixed(2));
        el.setAttribute('height', cur.toFixed(2));
        el.style.opacity = p > 0 ? '1' : '0';
      } else if (type === 'line-draw') {
        el.style.strokeDasharray = '1';
        el.style.strokeDashoffset = String(1 - easeInOutCubic(p));
        el.style.opacity = p > 0 ? '1' : '0';
      } else if (type === 'ref-line') {
        el.style.opacity = String(clamp01(p * 1.4));
        if (el.dataset.draw === '1') {
          el.style.strokeDasharray = '1';
          el.style.strokeDashoffset = String(1 - easeInOutCubic(p));
        }
      } else if (type === 'dot-x') {
        const x0 = parseFloat(el.dataset.x0 || '0');
        const x1 = parseFloat(el.dataset.x1 || '0');
        const y = parseFloat(el.dataset.y || '0');
        el.setAttribute('cx', (x0 + (x1 - x0) * pe).toFixed(2));
        el.setAttribute('cy', y.toFixed(2));
        el.style.opacity = p > 0 ? '1' : '0';
      } else if (type === 'dot-y') {
        const x = parseFloat(el.dataset.x || '0');
        const y0 = parseFloat(el.dataset.y0 || '0');
        const y1 = parseFloat(el.dataset.y1 || '0');
        el.setAttribute('cx', x.toFixed(2));
        el.setAttribute('cy', (y0 + (y1 - y0) * pe).toFixed(2));
        el.style.opacity = p > 0 ? '1' : '0';
      } else if (type === 'dumbbell-bar') {
        const xa = parseFloat(el.dataset.xa || '0');
        const xb = parseFloat(el.dataset.xb || '0');
        const xc = parseFloat(el.dataset.xc || String((xa + xb) / 2));
        const a = xc + (xa - xc) * pe;
        const b = xc + (xb - xc) * pe;
        el.setAttribute('x1', Math.min(a, b).toFixed(2));
        el.setAttribute('x2', Math.max(a, b).toFixed(2));
        el.style.opacity = p > 0 ? '1' : '0';
      } else if (type === 'reorder') {
        const yi = parseFloat(el.dataset.yInitial || '0');
        const yf = parseFloat(el.dataset.yFinal || '0');
        const y = yi + (yf - yi) * easeInOutCubic(p);
        el.setAttribute('transform', 'translate(0,' + y.toFixed(2) + ')');
      } else if (type === 'radar-poly') {
        let pts = [];
        try { pts = JSON.parse(el.dataset.points || '[]'); } catch (e) { pts = []; }
        const cx = parseFloat(el.dataset.cx || '0');
        const cy = parseFloat(el.dataset.cy || '0');
        const out = pts.map(function(pt){
          const x = cx + (pt[0] - cx) * pe;
          const y = cy + (pt[1] - cy) * pe;
          return x.toFixed(2) + ',' + y.toFixed(2);
        }).join(' ');
        el.setAttribute('points', out);
        el.style.opacity = String(p);
      } else if (type === 'percentile-arc') {
        const circ = parseFloat(el.dataset.circ || '0');
        const val = parseFloat(el.dataset.value || '0');
        el.style.strokeDasharray = circ.toFixed(3);
        el.style.strokeDashoffset = (circ * (1 - (val * easeOutCubic(p)) / 100)).toFixed(3);
        el.style.opacity = p > 0 ? '1' : '0';
      } else if (type === 'spotlight') {
        const finalR = parseFloat(el.dataset.r || '20');
        el.setAttribute('r', (finalR * (0.70 + 0.30 * pe)).toFixed(2));
        el.style.opacity = String(clamp01(p));
      } else if (type === 'tracker') {
        const pos = trackerPosition(el, t);
        if (pos) {
          el.setAttribute('cx', pos.x.toFixed(2));
          el.setAttribute('cy', pos.y.toFixed(2));
          el.style.opacity = String(pos.opacity);
        }
      } else if (type === 'quiz-answer') {
        if (t < parseFloat(el.dataset.start || '0')) {
          el.textContent = '';
          el.style.opacity = '0';
        } else {
          const answer = (SCENE.quiz_answers || {})[el.id] || '';
          el.textContent = answer;
          el.style.opacity = String(p);
        }
      } else if (type === 'line-label') {
        el.style.opacity = String(p);
      }
    }
    return {frame: frame, t: t};
  };
})();
"""


def scene_runtime_meta(scene: dict) -> dict:
    return {
        "id": scene.get("id"),
        "title": scene.get("title"),
        "theme": scene.get("theme"),
        "width": scene.get("width", CANVAS["width"]),
        "height": scene.get("height", CANVAS["height"]),
        "fps": scene.get("fps", CANVAS["fps"]),
        "duration": scene.get("duration"),
        "quiz_answers": scene.get("quiz_answers") or {},
    }


def build_document(scene: dict, stage_html: str) -> str:
    doc = m9_design.build_scene_document(scene, stage_html)
    meta = json.dumps(scene_runtime_meta(scene), ensure_ascii=False).replace("</", "<\\/")
    script = f"<script>window.M9_SCENE = {meta};</script>\n<script>{M9_RUNTIME_JS}</script>\n"
    return doc.replace("</body>", script + "</body>")


def scene_total_frames(scene: dict) -> int:
    fps = int(scene.get("fps", CANVAS["fps"]))
    return int(round(float(scene["duration"]) * fps))


LAYOUT_JS = r"""
(safe) => {
  const issues = [];
  const safeEl = document.querySelector('.m9-safe');
  if (!safeEl) return {issues: ['missing .m9-safe'], bounds: null, guides: 0};
  const safeRect = safeEl.getBoundingClientRect();
  const tol = 0.75;
  if (Math.abs(safeRect.left - safe.left) > tol || Math.abs(safeRect.top - safe.top) > tol ||
      Math.abs(safeRect.width - safe.width) > tol || Math.abs(safeRect.height - safe.height) > tol) {
    issues.push({kind: 'safe-box-mismatch', got: {left: safeRect.left, top: safeRect.top, width: safeRect.width, height: safeRect.height}});
  }
  const rootRect = document.documentElement.getBoundingClientRect();
  if (document.documentElement.scrollWidth > 1081 || document.documentElement.scrollHeight > 1921) {
    issues.push({kind: 'document-scroll', scrollWidth: document.documentElement.scrollWidth, scrollHeight: document.documentElement.scrollHeight});
  }
  const nodes = Array.from(safeEl.querySelectorAll('*'));
  function visible(el) {
    let node = el;
    while (node && node !== safeEl) {
      const st = window.getComputedStyle(node);
      if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity || '1') <= 0.01) return false;
      node = node.parentElement;
    }
    return true;
  }
  for (const el of nodes) {
    const tag = el.tagName.toLowerCase();
    if (tag === 'defs' || tag === 'style' || tag === 'script') continue;
    if (!visible(el)) continue;
    const rect = el.getBoundingClientRect();
    if (rect.width <= 0.01 || rect.height <= 0.01) continue;
    const style = window.getComputedStyle(el);
    if (rect.left < safe.left - tol || rect.top < safe.top - tol ||
        rect.right > safe.right + tol || rect.bottom > safe.bottom + tol) {
      issues.push({
        kind: 'essential-outside-safe',
        tag: tag,
        cls: (el.getAttribute('class') || '').slice(0, 80),
        text: ((el.textContent || '') || '').trim().slice(0, 60),
        rect: {left: Math.round(rect.left * 10) / 10, top: Math.round(rect.top * 10) / 10, right: Math.round(rect.right * 10) / 10, bottom: Math.round(rect.bottom * 10) / 10},
      });
    }
    if (el.scrollWidth > el.clientWidth + 2 && style.overflow !== 'visible' && tag !== 'svg' && tag !== 'g') {
      issues.push({kind: 'text-scroll-overflow', tag, cls: (el.getAttribute('class') || '').slice(0, 80), text: ((el.textContent || '') || '').trim().slice(0, 60)});
    }
  }
  return {
    issues: issues.slice(0, 40),
    issue_count: issues.length,
    bounds: {left: safeRect.left, top: safeRect.top, right: safeRect.right, bottom: safeRect.bottom, width: safeRect.width, height: safeRect.height},
    guides: document.querySelectorAll('.m9-guides, [data-m9-guides]').length,
    text: (safeEl.innerText || '').replace(/\s+/g, ' ').trim(),
  };
}
"""


def _wait_ready(page) -> None:
    page.evaluate("document.fonts.ready")
    page.wait_for_function(
        "() => Array.from(document.images).every(img => img.complete && img.naturalWidth > 0)",
        timeout=15000,
    )
    page.wait_for_timeout(30)


def layout_check_page(page) -> dict:
    return page.evaluate(LAYOUT_JS, SAFE_BOX)


def render_stills(scene: dict, stage_html: str, times: list[float], out_dir: Path | None = None, prefix: str = "frame") -> dict[float, bytes]:
    """Render deterministic still PNGs at sample times (no guides)."""
    from playwright.sync_api import sync_playwright

    doc = build_document(scene, stage_html)
    fps = int(scene.get("fps", CANVAS["fps"]))
    width = int(scene.get("width", CANVAS["width"]))
    height = int(scene.get("height", CANVAS["height"]))
    results: dict[float, bytes] = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--font-render-hinting=none"])
        context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1, color_scheme="dark")
        page = context.new_page()
        page.set_default_timeout(60000)
        page.set_content(doc, wait_until="load")
        _wait_ready(page)
        for t in times:
            frame = int(round(float(t) * fps))
            page.evaluate("(f) => window.M9.renderFrame(f)", frame)
            png = page.screenshot(type="png", full_page=False)
            results[float(t)] = png
            if out_dir is not None:
                out_dir.mkdir(parents=True, exist_ok=True)
                (out_dir / f"{prefix}_{float(t):05.2f}.png").write_bytes(png)
        context.close()
        browser.close()
    return results


def inspect_scene_with_browser(scene: dict, stage_html: str, frames: list[int], *, check_layout: bool = True) -> dict:
    """Evaluate deterministic DOM state/layout at selected frames for QA/tests."""
    from playwright.sync_api import sync_playwright

    doc = build_document(scene, stage_html)
    width = int(scene.get("width", CANVAS["width"]))
    height = int(scene.get("height", CANVAS["height"]))
    out = {"frames": {}, "layout": {}, "requests": []}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--font-render-hinting=none"])
        context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1, color_scheme="dark")
        page = context.new_page()
        page.set_default_timeout(60000)
        page.on("request", lambda req: out["requests"].append(req.url[:120]))
        page.set_content(doc, wait_until="load")
        _wait_ready(page)
        for frame in frames:
            state = page.evaluate("(f) => window.M9.renderFrame(f)", frame)
            text = page.evaluate("() => (document.querySelector('#m9-safe')?.innerText || '').replace(/\\s+/g, ' ').trim()")
            styles = page.evaluate("""() => {
              const g = (sel) => { const el = document.querySelector(sel); if (!el) return null; const cs = getComputedStyle(el); return {opacity: parseFloat(cs.opacity || '1'), display: cs.display, visibility: cs.visibility}; };
              return {
                kicker: g('.m9-kicker'), headline: g('.m9-headline'), subhead: g('.m9-subhead'),
                takeaway: g('.m9-takeaway'), question: g('.m9-question'),
                footer_source: g('.m9-footer-source'), footer_meta: g('.m9-footer-meta')
              };
            }""")
            out["frames"][str(frame)] = {"state": state, "text": text, "styles": styles}
            if check_layout:
                out["layout"][str(frame)] = layout_check_page(page)
        context.close()
        browser.close()
    return out


def render_video(scene: dict, stage_html: str, out_path: Path, *, ffmpeg: str | None = None, progress=None, crf: int = FFMPEG_CRF,
                 frame_format: str = "jpeg", jpeg_quality: int = 96) -> dict:
    """Render a scene to H.264 MP4, streaming rasterized frames into FFmpeg stdin.

    JPEG q96 frames keep the render fast enough for 6 x ~750 frames while the
    final delivery remains H.264/yuv420p/CRF19. Native SVG/DOM geometry and text
    are rasterized afresh for every frame.
    """
    from playwright.sync_api import sync_playwright

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fps = int(scene.get("fps", CANVAS["fps"]))
    width = int(scene.get("width", CANVAS["width"]))
    height = int(scene.get("height", CANVAS["height"]))
    duration = float(scene["duration"])
    total_frames = scene_total_frames(scene)
    ffmpeg = ffmpeg or ffmpeg_binary()
    doc = build_document(scene, stage_html)
    frame_format = "jpeg" if frame_format == "jpeg" else "png"
    input_codec = "mjpeg" if frame_format == "jpeg" else "png"
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "image2pipe", "-vcodec", input_codec, "-framerate", str(fps), "-i", "-",
        "-vf", f"scale={width}:{height}:flags=lanczos:in_range=full:out_range=tv,format=yuv420p",
        "-c:v", "libx264", "-preset", "medium", "-crf", str(int(crf)),
        "-profile:v", "high", "-level", "4.2",
        "-r", str(fps), "-fps_mode", "cfr",
        "-g", str(fps * 2), "-keyint_min", str(fps),
        "-an", "-pix_fmt", "yuv420p", "-color_range", "tv",
        "-movflags", "+faststart", "-frames:v", str(total_frames),
        str(out_path),
    ]
    t_start = time.time()
    t_render_start = time.time()
    render_seconds = 0.0
    encode_seconds = 0.0
    layout = None
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--font-render-hinting=none"])
        context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1, color_scheme="dark")
        page = context.new_page()
        page.set_default_timeout(60000)
        page.set_content(doc, wait_until="load")
        _wait_ready(page)
        if progress:
            progress("ready", 0, total_frames)
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        last_layout_frame = None
        try:
            for frame in range(total_frames):
                page.evaluate("(f) => window.M9.renderFrame(f)", frame)
                if last_layout_frame is None:
                    layout = layout_check_page(page)
                    last_layout_frame = frame
                if frame_format == "jpeg":
                    frame_bytes = page.screenshot(type="jpeg", quality=int(jpeg_quality), full_page=False)
                else:
                    frame_bytes = page.screenshot(type="png", full_page=False)
                proc.stdin.write(frame_bytes)
                if progress and (frame % max(1, fps) == 0 or frame == total_frames - 1):
                    progress("frame", frame + 1, total_frames)
            proc.stdin.close()
            stderr = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
            rc = proc.wait()
        except Exception:
            try:
                if proc.poll() is None:
                    proc.kill()
            except Exception:
                pass
            raise
        finally:
            context.close()
            browser.close()
        render_seconds = time.time() - t_render_start
        if rc != 0:
            raise M9RenderError(f"FFmpeg failed for {out_path.name} (exit {rc}): {stderr[-1200:]}")
    encode_seconds = time.time() - t_start - render_seconds
    if not out_path.exists() or out_path.stat().st_size == 0:
        raise M9RenderError(f"FFmpeg produced no output for {out_path}")
    return {
        "path": str(out_path),
        "frames": total_frames,
        "fps": fps,
        "duration": duration,
        "width": width,
        "height": height,
        "crf": int(crf),
        "frame_format": frame_format,
        "jpeg_quality": int(jpeg_quality) if frame_format == "jpeg" else None,
        "bytes": out_path.stat().st_size,
        "render_seconds": round(render_seconds, 3),
        "finalize_seconds": round(encode_seconds, 3),
        "total_seconds": round(time.time() - t_start, 3),
        "effective_render_fps": round(total_frames / render_seconds, 2) if render_seconds else None,
        "layout_initial": layout,
    }


# ---------------------------------------------------------------------------
# M9.4 editable composition rendering (same deterministic frame engine)
# ---------------------------------------------------------------------------

def composition_sample_frames(meta: dict) -> list[int]:
    """Pick settled in-scene frames for preflight layout checks (not mid-transition)."""
    fps = int(meta.get("fps", CANVAS["fps"]))
    picks: set[int] = set()
    for sc in meta.get("scenes") or []:
        start, end = int(sc["start_frame"]), int(sc["end_frame"])
        frames = max(1, end - start)
        # Wait for intro text/tiles/footer fades to settle so transforms do not
        # create false outside-safe reports, while still checking every scene.
        settle_in = max(float(sc.get("transition_duration") or 0.0), 1.80)
        in_frames = max(1, int(math.ceil(settle_in * fps)) + 2)
        out_frames = max(1, int(math.ceil(float(sc.get("exit_duration") or 0.0) * fps)) + 2)
        settled_start = min(end - 1, start + min(frames - 1, in_frames))
        settled_end = max(start, end - 1 - min(frames - 1, out_frames))
        mid = (settled_start + settled_end) // 2
        for f in (settled_start, mid, settled_end):
            picks.add(max(start, min(end - 1, int(f))))
    return sorted(picks)


def _composition_preflight(page, meta: dict, layout_js: str) -> dict:
    """Check active-scene DOM layout, safe box, guides and network at settled frames."""
    issues: list[dict] = []
    checks: dict[str, dict] = {}
    scene_by_id = {sc["id"]: sc for sc in meta.get("scenes") or []}
    for frame in composition_sample_frames(meta):
        state = page.evaluate("(f) => window.M9.renderFrame(f)", frame)
        sid = state.get("scene_id")
        sc = scene_by_id.get(sid) or {}
        result = page.evaluate(layout_js)
        checks[str(frame)] = {
            "scene_id": sid, "scene_kind": state.get("scene_kind"), "label": sc.get("label"),
            "issue_count": result.get("issue_count", 0), "guides": result.get("guides", 0),
        }
        for issue in result.get("issues") or []:
            issues.append({"frame": frame, "scene_id": sid, "scene_kind": state.get("scene_kind"), "scene_label": sc.get("label"), **issue})
        if result.get("guides"):
            issues.append({"frame": frame, "scene_id": sid, "kind": "guides-present", "scene_label": sc.get("label")})
    return {"checked_frames": sorted(int(k) for k in checks), "checks": checks, "issues": issues, "issue_count": len(issues)}


def render_composition(doc: str, meta: dict, out_path: Path, *, ffmpeg: str | None = None, progress=None,
                       crf: int = FFMPEG_CRF, frame_format: str = "jpeg", jpeg_quality: int = 96,
                       layout_js: str | None = None, output_profile: dict | None = None) -> dict:
    """Render a full M9.4 composition document with the shared frame clock.

    The exact same HTML document (``doc``) is used by the preview iframe. A
    bounded single Chromium page streams native frames into one FFmpeg process.
    Preflight layout validation rejects clipped/unreadable scenes with an
    actionable error before encoding.
    """
    from playwright.sync_api import sync_playwright

    if layout_js is None:
        from analytics.services.m9_studio_scenes import COMPOSITION_LAYOUT_JS
        layout_js = COMPOSITION_LAYOUT_JS
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fps = int(meta.get("fps", CANVAS["fps"]))
    width = int(meta.get("width", CANVAS["width"]))
    height = int(meta.get("height", CANVAS["height"]))
    total_frames = int(meta.get("total_frames") or 0)
    if total_frames <= 0:
        raise M9RenderError("Composition has no frames to render.")
    duration = total_frames / float(fps)
    # M9.9 output profile: deterministic frame sampling at the requested fps and
    # a target-canvas transform (scale/contain) around the 1080x1920 layout.
    prof = output_profile if isinstance(output_profile, dict) else {}
    out_width = int(prof.get("width") or width)
    out_height = int(prof.get("height") or height)
    out_fps = int(prof.get("fps") or fps)
    if out_width <= 0 or out_height <= 0 or out_fps <= 0:
        raise M9RenderError("Output profile dimensions and fps must be positive.")
    default_scale = min(out_width / float(width), out_height / float(height))
    scale = float(prof.get("scale") if prof.get("scale") is not None else default_scale)
    offset_x = float(prof.get("x") if prof.get("x") is not None else (out_width - width * scale) / 2.0)
    offset_y = float(prof.get("y") if prof.get("y") is not None else (out_height - height * scale) / 2.0)
    total_out_frames = int(round(total_frames * out_fps / float(fps)))
    if total_out_frames <= 0:
        raise M9RenderError("Output profile produced zero frames.")
    out_duration = total_out_frames / float(out_fps)
    profile_mode = (out_width != width or out_height != height or out_fps != fps or abs(scale - 1.0) > 1e-9 or abs(offset_x) > 1e-9 or abs(offset_y) > 1e-9)
    fit = "native" if (out_width == width and out_height == height and out_fps == fps) else ("scaled" if abs(scale * width - out_width) < 0.5 and abs(scale * height - out_height) < 0.5 else "contain")
    layout_meta = {"width": out_width, "height": out_height, "scale": scale, "x": offset_x, "y": offset_y}
    layout_script = "<script>window.M9_LAYOUT = " + json.dumps(layout_meta, ensure_ascii=False) + ";</script>"
    if profile_mode:
        bg = str(prof.get("background") or "#0B1120")
        profile_style = (
            "<style id='m9-output-profile'>html,body{margin:0 !important;width:%dpx !important;height:%dpx !important;overflow:hidden !important;background:%s !important;}"
            " .m9c-root{position:absolute !important;left:0 !important;top:0 !important;transform:translate(%.4fpx,%.4fpx) scale(%.8f) !important;transform-origin:top left !important;}</style>"
        ) % (out_width, out_height, bg, offset_x, offset_y, scale)
        inject = profile_style + layout_script
    else:
        inject = layout_script
    if "</head>" in doc:
        doc = doc.replace("</head>", inject + "</head>", 1)
    else:
        doc = inject + doc
    ffmpeg = ffmpeg or ffmpeg_binary()
    frame_format = "jpeg" if frame_format == "jpeg" else "png"
    input_codec = "mjpeg" if frame_format == "jpeg" else "png"
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "image2pipe", "-vcodec", input_codec, "-framerate", str(out_fps), "-i", "-",
        "-vf", f"scale={out_width}:{out_height}:flags=lanczos:in_range=full:out_range=tv,format=yuv420p",
        "-c:v", "libx264", "-preset", "medium", "-crf", str(int(crf)),
        "-profile:v", "high", "-level", "4.2",
        "-r", str(out_fps), "-fps_mode", "cfr",
        "-g", str(out_fps * 2), "-keyint_min", str(out_fps),
        "-an", "-pix_fmt", "yuv420p", "-color_range", "tv",
        "-movflags", "+faststart", "-frames:v", str(total_out_frames),
        str(out_path),
    ]
    t_start = time.time()
    t_render_start = time.time()
    render_seconds = 0.0
    encode_seconds = 0.0
    preflight = None
    proc = None
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--font-render-hinting=none"])
        context = browser.new_context(viewport={"width": out_width, "height": out_height}, device_scale_factor=1, color_scheme="dark")
        page = context.new_page()
        page.set_default_timeout(60000)
        requests: list[str] = []
        page.on("request", lambda req: requests.append(req.url[:160]))
        page.set_content(doc, wait_until="load")
        _wait_ready(page)
        if progress:
            progress("preflight", 0, total_out_frames)
        preflight = _composition_preflight(page, meta, layout_js)
        if requests:
            preflight["issues"].append({"kind": "network-request", "urls": requests[:3]})
            preflight["issue_count"] += 1
        if preflight["issues"]:
            first = preflight["issues"][0]
            detail = first.get("kind", "layout issue")
            scene_label = first.get("scene_label") or first.get("scene_id") or "scene"
            text = f" ({first.get('text')!r})" if first.get("text") else ""
            extra = f" at frame {first.get('frame')}" if first.get("frame") is not None else ""
            context.close()
            browser.close()
            raise M9RenderError(
                f"Preflight layout check failed in scene '{scene_label}'{extra}: {detail}{text}. "
                "The video was not rendered. Shorten the copy, lower font sizes or raise the scene duration, then export again."
            )
        if progress:
            progress("ready", 0, total_out_frames)
        try:
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        except OSError as exc:
            context.close()
            browser.close()
            raise M9RenderError(
                f"Could not start FFmpeg ({ffmpeg}): {exc}. Verify FFmpeg is installed with libx264 support or set M9_FFMPEG, then retry the export."
            ) from exc
        try:
            last_progress_at = time.time()
            for frame in range(total_out_frames):
                src_frame = frame * fps / float(out_fps)
                page.evaluate("(f) => (window.M9 && window.M9.renderFrameAt ? window.M9.renderFrameAt(f) : window.M9.renderFrame(f))", src_frame)
                if frame_format == "jpeg":
                    frame_bytes = page.screenshot(type="jpeg", quality=int(jpeg_quality), full_page=False)
                else:
                    frame_bytes = page.screenshot(type="png", full_page=False)
                try:
                    proc.stdin.write(frame_bytes)
                except (BrokenPipeError, OSError) as exc:
                    stderr_pipe = ""
                    try:
                        if proc.stderr:
                            stderr_pipe = proc.stderr.read().decode("utf-8", "replace")[-1200:]
                    except Exception:  # noqa: BLE001
                        pass
                    raise M9RenderError(
                        f"FFmpeg stopped while encoding {out_path.name}: {stderr_pipe or exc}. Check that FFmpeg supports libx264 and that the output disk is writable, then retry the export."
                    ) from exc
                if progress and (frame == total_out_frames - 1 or (time.time() - last_progress_at) >= 0.35):
                    last_progress_at = time.time()
                    progress("frame", frame + 1, total_out_frames)
            proc.stdin.close()
            stderr = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
            rc = proc.wait()
        except Exception:
            try:
                if proc.poll() is None:
                    proc.kill()
            except Exception:
                pass
            raise
        finally:
            context.close()
            browser.close()
        render_seconds = time.time() - t_render_start
        if rc != 0:
            raise M9RenderError(f"FFmpeg failed for {out_path.name} (exit {rc}): {stderr[-1200:]}. Check that FFmpeg is installed with libx264 support and that the output disk has free space, then retry.")
    encode_seconds = time.time() - t_start - render_seconds
    if not out_path.exists() or out_path.stat().st_size == 0:
        raise M9RenderError(f"FFmpeg produced no output for {out_path}. Check the encoder log and retry.")
    return {
        "path": str(out_path), "frames": total_out_frames, "fps": out_fps, "duration": round(out_duration, 6),
        "width": out_width, "height": out_height, "crf": int(crf), "frame_format": frame_format,
        "jpeg_quality": int(jpeg_quality) if frame_format == "jpeg" else None,
        "bytes": out_path.stat().st_size, "render_seconds": round(render_seconds, 3),
        "finalize_seconds": round(encode_seconds, 3), "total_seconds": round(time.time() - t_start, 3),
        "effective_render_fps": round(total_out_frames / render_seconds, 2) if render_seconds else None,
        "preflight": {"checked_frames": preflight["checked_frames"], "issue_count": 0},
        "source_timeline": {"width": width, "height": height, "fps": fps, "total_frames": total_frames, "duration": round(duration, 6)},
        "output_profile": {"width": out_width, "height": out_height, "fps": out_fps, "scale": round(scale, 6), "x": round(offset_x, 4), "y": round(offset_y, 4), "fit": fit, "crf": int(crf), "preset": "medium"},
    }


def inspect_composition_with_browser(doc: str, meta: dict, frames: list[int] | None = None, *, check_layout: bool = True) -> dict:
    """Browser QA helper for composition documents (used by tests and parity checks)."""
    from playwright.sync_api import sync_playwright
    from analytics.services.m9_studio_scenes import COMPOSITION_LAYOUT_JS

    width = int(meta.get("width", CANVAS["width"]))
    height = int(meta.get("height", CANVAS["height"]))
    out: dict = {"frames": {}, "layout": {}, "requests": []}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--font-render-hinting=none"])
        context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1, color_scheme="dark")
        page = context.new_page()
        page.set_default_timeout(60000)
        page.on("request", lambda req: out["requests"].append(req.url[:160]))
        page.set_content(doc, wait_until="load")
        _wait_ready(page)
        for frame in frames if frames is not None else composition_sample_frames(meta):
            state = page.evaluate("(f) => window.M9.renderFrame(f)", frame)
            text = page.evaluate("() => (document.querySelector('.m9c-scene.m9c-active .m9-safe')?.innerText || '').replace(/\\s+/g, ' ').trim()")
            out["frames"][str(frame)] = {"state": state, "text": text}
            if check_layout:
                out["layout"][str(frame)] = page.evaluate(COMPOSITION_LAYOUT_JS)
        context.close()
        browser.close()
    return out


def render_composition_stills(doc: str, meta: dict, frames: list[int], out_dir: Path | None = None, prefix: str = "frame") -> dict[int, bytes]:
    """Render deterministic still PNGs from a composition document at frame indices."""
    from playwright.sync_api import sync_playwright

    width = int(meta.get("width", CANVAS["width"]))
    height = int(meta.get("height", CANVAS["height"]))
    results: dict[int, bytes] = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--font-render-hinting=none"])
        context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1, color_scheme="dark")
        page = context.new_page()
        page.set_default_timeout(60000)
        page.set_content(doc, wait_until="load")
        _wait_ready(page)
        for frame in frames:
            page.evaluate("(f) => window.M9.renderFrame(f)", int(frame))
            png = page.screenshot(type="png", full_page=False)
            results[int(frame)] = png
            if out_dir is not None:
                out_dir.mkdir(parents=True, exist_ok=True)
                (out_dir / f"{prefix}_{int(frame):05d}.png").write_bytes(png)
        context.close()
        browser.close()
    return results
