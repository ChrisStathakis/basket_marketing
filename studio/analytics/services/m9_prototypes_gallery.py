"""Portable M9.3 gallery.html generator (relative paths, local playable videos)."""
from __future__ import annotations

import html


def build_gallery_html(metadata: dict) -> str:
    snapshot = metadata.get("snapshot") or {}
    videos = metadata.get("videos") or []
    cards = []
    for video in videos:
        vid = video["id"]
        poster = html.escape(video["thumbnail"])
        src = html.escape(video["relative_path"])
        cards.append(f"""
        <article class="m9-video-card {html.escape(video['series'])}">
          <div class="card-head"><span class="pill">{html.escape(video['series'].upper())}</span><span class="vid">{html.escape(vid)}</span></div>
          <h2>{html.escape(video['title'])}</h2>
          <video id="video-{html.escape(vid)}" controls playsinline preload="metadata" poster="{poster}" width="1080" height="1920">
            <source src="{src}" type="video/mp4">
            Your browser cannot play this local MP4. <a href="{src}">Download/open {html.escape(vid)}</a>.
          </video>
          <p class="hook">{html.escape(video.get('headline', ''))}</p>
          <p class="sub">{html.escape(video.get('subhead', ''))}</p>
          <p class="take"><b>Takeaway:</b> {html.escape(video.get('takeaway', ''))}</p>
          <p class="take"><b>Question:</b> {html.escape(video.get('question', ''))}</p>
          <dl class="specs">
            <div><dt>Runtime</dt><dd>{float(video.get('duration', 0)):.1f}s</dd></div>
            <div><dt>Frames</dt><dd>{int(video.get('frames', 0))}</dd></div>
            <div><dt>Video</dt><dd>1080x1920 · 30 fps · H.264 · silent</dd></div>
            <div><dt>Size</dt><dd>{int(video.get('bytes', 0))/1048576:.1f} MB</dd></div>
          </dl>
          <div class="links">
            <a href="{src}" download>Download MP4</a>
            <a href="{html.escape(video['thumbnail'])}">Thumbnail</a>
            <a href="{html.escape(video['storyboard'])}">Storyboard</a>
            <a href="{html.escape(video['source_data'])}">source_data</a>
          </div>
        </article>""")
    grouped = []
    for series, label in (("wednesday", "Wednesday · Stat Drop"), ("sunday", "Sunday · Matchup Watch")):
        grouped.append(f"<h2 class=\"section\">{html.escape(label)}</h2><div class=\"grid\">{''.join(c for c, v in zip(cards, videos) if v['series'] == series)}</div>")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Catch &amp; Stats Studio · M9.3 Video &amp; Reels Prototypes</title>
<style>
*{{box-sizing:border-box}} body{{margin:0;background:#070d18;color:#F8FAFC;font-family:'Segoe UI',Arial,sans-serif}}
main{{max-width:1500px;margin:0 auto;padding:30px 26px 60px}}
.eyebrow{{color:#F97316;font-size:12px;font-weight:800;letter-spacing:.16em;text-transform:uppercase}}
h1{{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:42px;line-height:1.04;margin:8px 0 10px}}
.lede{{color:#CBD5E1;font-size:14px;line-height:1.55;max-width:1150px;margin:0 0 14px}}
.meta-line{{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 20px}}
.meta-line span{{background:#101a2b;border:1px solid #22314a;border-radius:999px;padding:5px 10px;font-size:11px;color:#94A3B8}}
.section{{font-family:Bahnschrift,sans-serif;font-size:26px;margin:26px 0 12px;border-top:1px solid #22314a;padding-top:18px}}
.grid{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}}
.m9-video-card{{background:#0e1729;border:1px solid #22314a;border-radius:16px;padding:14px;display:flex;flex-direction:column;gap:8px;min-width:0}}
.m9-video-card.wednesday{{border-top:3px solid #F97316}} .m9-video-card.sunday{{border-top:3px solid #38BDF8}}
.card-head{{display:flex;justify-content:space-between;align-items:center}}
.pill{{font-size:10px;font-weight:800;letter-spacing:.12em;border:1px solid #22314a;border-radius:999px;padding:3px 8px;color:#94A3B8}}
.vid{{font-family:Bahnschrift,sans-serif;color:#94A3B8;font-size:16px}}
.m9-video-card h2{{font-family:Bahnschrift,sans-serif;font-size:20px;line-height:1.1;margin:2px 0 2px}}
video{{display:block;width:100%;height:auto;max-height:640px;object-fit:contain;background:#050a14;border-radius:12px;border:1px solid #22314a}}
.hook{{font-weight:700;font-size:14px;line-height:1.3;margin:4px 0 0}}
.sub{{color:#CBD5E1;font-size:12px;line-height:1.4;margin:0}}
.take{{color:#94A3B8;font-size:11px;line-height:1.45;margin:0}} .take b{{color:#E2E8F0}}
.specs{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px 10px;margin:6px 0 2px}}
.specs div{{border-top:1px solid #22314a;padding-top:5px}} dt{{font-size:9px;letter-spacing:.1em;text-transform:uppercase;color:#64748B}} dd{{margin:2px 0 0;font-size:11px;color:#CBD5E1}}
.links{{display:flex;flex-wrap:wrap;gap:6px;margin-top:auto;padding-top:4px}}
.links a{{color:#FB923C;text-decoration:none;border:1px solid #22314a;border-radius:7px;padding:4px 7px;font-size:10px;font-weight:600}}
.m9-video-card.sunday .links a{{color:#38BDF8}}
.foot{{margin-top:26px;border-top:1px solid #22314a;padding-top:14px;color:#94A3B8;font-size:12px;line-height:1.6}}
@media (max-width:1050px){{.grid{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}
@media (max-width:700px){{.grid{{grid-template-columns:1fr}} main{{padding:20px 14px 40px}} h1{{font-size:32px}}}}
</style></head>
<body><main>
<div class="eyebrow">Catch &amp; Stats Studio · M9.3 Six silent video prototypes</div>
<h1>Video &amp; Reels Studio — playable reviews</h1>
<p class="lede">Six silent portrait prototypes (20–30s, 1080x1920, CFR 30 fps, H.264/yuv420p, faststart) built from the validated local Catch &amp; Stats snapshot. Every frame derives deterministically from frozen evidence, scene config and explicit frame clock; no external publishing or AI/music calls are involved.</p>
<div class="meta-line">
  <span>Source: {html.escape(str(snapshot.get('source', 'Catch &amp; Stats')))}</span>
  <span>Data date: {html.escape(str(snapshot.get('data_date', 'n/a')))}</span>
  <span>Season: {html.escape(str(snapshot.get('season_title') or snapshot.get('season_label') or 'n/a'))}</span>
  <span>Snapshot #{html.escape(str(snapshot.get('snapshot_id', 'n/a')))}</span>
  <span>Rendered: {html.escape(str(metadata.get('generated_at', '')))}</span>
  <span>Validation: {html.escape(str((metadata.get('validation') or {}).get('ok', 'pending')))}</span>
</div>
{''.join(grouped)}
<div class="foot">Local review gallery only. All video sources, thumbnails, storyboards and <code>source_data</code> JSON are relative to this directory. This gallery does not publish, schedule or upload anything. Full checks are in <a href="validation_report.json" style="color:#94A3B8">validation_report.json</a> and <a href="metadata.json" style="color:#94A3B8">metadata.json</a>.</div>
</main></body></html>"""
