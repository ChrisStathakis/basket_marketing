from django.conf import settings
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import publish as pub
from .models import Asset, Credentials, PublishAttempt, Team, TextDoc

PLATFORMS = ["instagram", "facebook", "youtube", "tiktok"]
STATUSES = ["draft", "ready", "needs_fix"]


def dashboard(request):
    q = (request.GET.get("q") or "").strip().lower()
    f = request.GET.get("f") or "all"
    src = request.GET.get("src") or "teams"
    if src not in ("teams", "R14"):
        src = "teams"
    teams = list(Team.objects.filter(source=src).prefetch_related("assets").all())
    rows = []
    for t in teams:
        assets = list(t.assets.all())
        if q and q not in t.name.lower() and q not in t.slug.lower():
            continue
        n_total = len(assets)
        n_ready = sum(1 for a in assets if a.status == "ready")
        n_fix = sum(1 for a in assets if a.status == "needs_fix")
        n_posted = sum(1 for a in assets if a.posted)
        if f == "attention" and n_fix == 0:
            continue
        if f == "ready" and not (n_total and n_ready == n_total):
            continue
        if f == "pending" and all(a.posted for a in assets if a.kind in ("post", "reel")):
            continue
        rows.append({"team": t, "total": n_total, "ready": n_ready, "fix": n_fix, "posted": n_posted})
    all_assets = Asset.objects.filter(team__source=src)
    kpi = {
        "teams": Team.objects.filter(source=src).count(),
        "assets": all_assets.count(),
        "videos": all_assets.filter(kind="reel").count(),
        "images": all_assets.filter(kind="post").count(),
        "posted": all_assets.filter(posted=True).count(),
        "fix": all_assets.filter(status="needs_fix").count(),
    }
    return render(request, "library/dashboard.html", {
        "rows": rows, "q": request.GET.get("q", ""), "f": f, "kpi": kpi, "src": src,
    })


def team_detail(request, slug):
    team = get_object_or_404(Team, slug=slug)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "asset_save":
            a = get_object_or_404(Asset, id=request.POST.get("id"), team=team)
            st = request.POST.get("status")
            if st in STATUSES:
                a.status = st
            a.note = request.POST.get("note", "")
            sched = (request.POST.get("scheduled_for") or "").strip()
            a.scheduled_for = sched or None
            a.platforms = ",".join(p for p in PLATFORMS if request.POST.get("pf_" + p))
            a.posted = bool(request.POST.get("posted"))
            a.save()
        elif action == "doc_save":
            d = get_object_or_404(TextDoc, team=team, doc=request.POST.get("doc"))
            d.body = request.POST.get("body", "")
            d.save()
            try:
                with open(d.path, "w", encoding="utf-8") as fh:
                    fh.write(d.body)
            except OSError:
                pass
        return redirect("team", slug=slug)
    groups = {}
    for a in team.assets.all():
        groups.setdefault(a.kind, []).append(a)
    docs = {d.doc: d for d in team.docs.all()}
    tab = request.GET.get("tab") or ("reel" if groups.get("reel") else "post")
    if tab not in ("reel", "post", "screen", "other", "docs"):
        tab = "reel"
    counts = {k: len(v) for k, v in groups.items()}
    return render(request, "library/team.html", {
        "team": team, "groups": groups, "docs": docs, "tab": tab, "counts": counts,
        "platforms": PLATFORMS, "statuses": STATUSES,
        "kinds": ["post", "reel", "screen", "other"],
    })


def calendar(request):
    sched = Asset.objects.exclude(scheduled_for=None).select_related("team").order_by("scheduled_for")
    unsched = Asset.objects.filter(scheduled_for=None, status="ready", kind__in=["post", "reel"]).select_related("team")
    return render(request, "library/calendar.html", {
        "sched": sched, "unsched": unsched, "now": timezone.now(),
    })


YOUTUBE_FIELDS = ["yt_client_id", "yt_client_secret", "yt_refresh_token", "yt_channel_id", "label"]
META_FIELDS = ["meta_access_token", "meta_page_id", "meta_ig_id", "meta_public_base_url",
               "meta_app_id", "meta_app_secret", "label"]
TIKTOK_FIELDS = ["tt_client_key", "tt_client_secret", "tt_access_token", "tt_open_id", "label"]
CRED_FIELDS = {"youtube": YOUTUBE_FIELDS, "meta": META_FIELDS, "tiktok": TIKTOK_FIELDS}


def publish_status(request):
    accts = {a.platform: a for a in Credentials.objects.all()}
    return render(request, "library/publish.html", {
        "accts": accts, "yt_redirect": pub.YT_REDIRECT, "tiktok_note": pub.tiktok_status(),
        "sociald": pub.sociald_health(getattr(settings, "SOCIALD_URL", "http://127.0.0.1:8790")),
        "sociald_url": getattr(settings, "SOCIALD_URL", "http://127.0.0.1:8790"),
    })


def credentials_page(request):
    if request.method == "POST":
        platform = request.POST.get("platform", "")
        if platform in CRED_FIELDS:
            acct, _ = Credentials.objects.get_or_create(platform=platform)
            for f in CRED_FIELDS[platform]:
                setattr(acct, f, (request.POST.get(f) or "").strip())
            acct.save()
            messages.success(request, f"Saved {platform} credentials.")
            return redirect("credentials")
        messages.error(request, "Unknown platform.")
    accts = {a.platform: a for a in Credentials.objects.all()}
    return render(request, "library/credentials.html", {"accts": accts})


def sociald_health_view(request):
    return JsonResponse(pub.sociald_health(getattr(settings, "SOCIALD_URL", "http://127.0.0.1:8790")))


def youtube_authorize(request):
    acct = Credentials.objects.filter(platform="youtube").first()
    if not acct or not (acct.yt_client_id and acct.yt_client_secret):
        messages.error(request, "Fill YouTube client ID + secret first (Credentials page).")
        return redirect("credentials")
    try:
        return redirect(pub.yt_auth_url(pub.yt_client_config(acct)))
    except Exception as e:  # noqa: BLE001
        messages.error(request, f"OAuth error: {e}")
        return redirect("publish")


def youtube_callback(request):
    acct = Credentials.objects.filter(platform="youtube").first()
    if not acct:
        messages.error(request, "No YouTube row — save credentials first.")
        return redirect("credentials")
    code = request.GET.get("code", "")
    err = request.GET.get("error", "")
    if err or not code:
        messages.error(request, f"YouTube auth failed: {err or 'no code'}")
        return redirect("publish")
    try:
        token = pub.yt_exchange(pub.yt_client_config(acct), code)
        acct.yt_refresh_token = token.get("refresh_token", "")
        acct.save()
        messages.success(request, "YouTube connected (refresh token saved).")
    except Exception as e:  # noqa: BLE001
        messages.error(request, f"Token exchange failed: {e}")
    return redirect("publish")


@require_POST
def publish_now(request):
    asset = get_object_or_404(Asset, id=request.POST.get("id"))
    platform = request.POST.get("platform", "")
    privacy = request.POST.get("privacy", "private")
    if privacy not in ("private", "unlisted", "public"):
        privacy = "private"
    try:
        url, msg = _do_publish(asset, platform, privacy)
        PublishAttempt.objects.create(asset=asset, platform=platform, status="success",
                                      remote_url=url, message=msg)
        if url:
            asset.posted = True
            asset.save()
        messages.success(request, f"OK: {msg or url}")
    except Exception as e:  # noqa: BLE001
        PublishAttempt.objects.create(asset=asset, platform=platform, status="failed", message=str(e)[:2000])
        messages.error(request, f"FAILED: {e}")
    return redirect("team", slug=asset.team.slug)


def _parse_captions(md):
    """Split captions.md into {section: text} keeping the quoted lines and hashtags."""
    sections, cur = {}, None
    for raw in (md or "").splitlines():
        line = raw.rstrip()
        if line.startswith("## "):
            cur = line[3:].strip().lower()
            sections[cur] = {"body": [], "tags": ""}
            continue
        if cur is None:
            continue
        s = line.strip()
        if s.startswith(">"):
            t = s.lstrip(">").strip()
            if t:
                sections[cur]["body"].append(t)
        elif s.startswith("`#"):
            sections[cur]["tags"] = s.strip("`")
    out = {}
    for k, v in sections.items():
        txt = "\n".join(v["body"]).strip()
        if v["tags"]:
            txt = (txt + "\n\n" + v["tags"]).strip()
        if txt:
            out[k] = txt
    return out


def _caption_for_platform(asset, platform):
    """Pick the right block from captions.md for the asset/platform."""
    try:
        md = asset.team.docs.get(doc="captions").body
    except TextDoc.DoesNotExist:
        md = ""
    sec = _parse_captions(md)
    keys = list(sec.keys())

    def pick(*cands):
        for c in cands:
            for k in keys:
                if c in k:
                    return sec[k]
        return ""

    label = (asset.label or "").lower()
    is_video = asset.kind == "reel"
    if platform == "instagram":
        if not is_video and "carousel" in label:
            cap = pick("instagram — carousel", "instagram")
        elif is_video:
            cap = pick("videos", "instagram — feed", "instagram")
        else:
            cap = pick("instagram — feed", "instagram")
    else:
        cap = pick("facebook", "videos")
    if not cap:
        cap = f"{asset.team.name} — catchandstats.com"
    return cap


def _caption_for(asset):
    return _caption_for_platform(asset, "facebook")


@require_POST
def publish_browser(request):
    from pathlib import Path

    asset = get_object_or_404(Asset, id=request.POST.get("id"))
    platform = request.POST.get("platform", "")
    dry = request.POST.get("dry") == "1"
    back = redirect("team", slug=asset.team.slug)
    if platform not in ("instagram", "facebook"):
        messages.error(request, f"Unknown platform: {platform}")
        return back
    fpath = Path(settings.ASSETS_ROOT) / asset.relpath
    if not fpath.exists():
        messages.error(request, f"Missing file: {asset.relpath}")
        return back

    reel = asset.kind == "reel" and (asset.height or 0) > (asset.width or 0)
    kind = "reel" if reel else "post"
    page_url = getattr(settings, "SOCIAL_FB_PAGE_URL", "") or ""
    if not page_url:
        acct = Credentials.objects.filter(platform="meta").first()
        if acct and acct.meta_page_id:
            page_url = f"https://www.facebook.com/{acct.meta_page_id}"
    try:
        out = pub.browser_post(
            getattr(settings, "SOCIALD_URL", "http://127.0.0.1:8790"),
            platform, fpath, _caption_for_platform(asset, platform), kind, dry, page_url)
        note = out.get("note") or out.get("step") or ("dry-run ok" if dry else "ok")
        PublishAttempt.objects.create(asset=asset, platform=platform, status="success",
                                      remote_url=out.get("url", ""), message=note[:2000])
        if not dry:
            asset.posted = True
            asset.save()
        messages.success(request, f"{platform}: {note}{' (dry-run)' if dry else ''}")
    except Exception as e:  # noqa: BLE001
        PublishAttempt.objects.create(asset=asset, platform=platform, status="failed", message=str(e)[:2000])
        messages.error(request, f"{platform} FAILED: {e}")
    return back


def _do_publish(asset, platform, privacy):
    from pathlib import Path

    from django.conf import settings as _s
    fpath = Path(_s.ASSETS_ROOT) / asset.relpath
    if not fpath.exists():
        raise RuntimeError(f"file missing: {asset.relpath}")
    acct = Credentials.objects.filter(platform=platform).first()
    connected = bool(acct and acct.is_active)
    if platform == "youtube":
        if not connected:
            raise RuntimeError("YouTube not connected - fill credentials and authorize (Publish page).")
        if asset.kind != "reel":
            raise RuntimeError("YouTube only takes reels (video). Pick a reel asset.")
        try:
            tags_doc = asset.team.docs.get(doc="tags").body
        except TextDoc.DoesNotExist:
            tags_doc = ""
        tagline = next((l for l in tags_doc.splitlines() if l.startswith("#")), "")
        tags = [t.lstrip("#") for t in tagline.split()][:30]
        title = f"{asset.team.short or asset.team.name} — {asset.label} | Catch & Stats"
        token = pub.yt_token_from_fields(acct)
        url = pub.yt_upload(token, fpath, title, _caption_for(asset), tags, privacy)
        return url, f"uploaded {url}"
    if platform == "meta":
        if not acct:
            raise RuntimeError("Meta not connected - fill credentials (Publish page).")
        url = pub.meta_publish(pub.meta_conf_from_fields(acct), asset.kind, fpath, _caption_for(asset))
        return url, f"published {url}"
    if platform == "tiktok":
        raise RuntimeError(pub.tiktok_status())
    raise RuntimeError(f"unknown platform: {platform}")
