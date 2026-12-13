"""Publishing backends: YouTube (OAuth + upload), Meta (FB/IG via Graph API), TikTok (guided)."""
import json

import requests

YT_SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
YT_REDIRECT = "http://127.0.0.1:8123/publish/youtube/callback/"
YT_AUTH_URI = "https://accounts.google.com/o/oauth2/auth"
YT_TOKEN_URI = "https://oauth2.googleapis.com/token"


def yt_client_config(acct):
    return {"web": {
        "client_id": acct.yt_client_id, "client_secret": acct.yt_client_secret,
        "redirect_uris": [YT_REDIRECT], "auth_uri": YT_AUTH_URI, "token_uri": YT_TOKEN_URI,
    }}


def yt_token_from_fields(acct):
    return {"client_id": acct.yt_client_id, "client_secret": acct.yt_client_secret,
            "refresh_token": acct.yt_refresh_token, "token_uri": YT_TOKEN_URI,
            "scopes": YT_SCOPES}


def meta_conf_from_fields(acct):
    return {"access_token": acct.meta_access_token, "page_id": acct.meta_page_id,
            "ig_id": acct.meta_ig_id, "public_base_url": acct.meta_public_base_url}


def yt_auth_url(client_config):
    from google_auth_oauthlib.flow import Flow
    flow = Flow.from_client_config(client_config, scopes=YT_SCOPES, redirect_uri=YT_REDIRECT)
    url, _ = flow.authorization_url(access_type="offline", prompt="consent")
    return url


def yt_exchange(client_config, code):
    from google_auth_oauthlib.flow import Flow
    flow = Flow.from_client_config(client_config, scopes=YT_SCOPES, redirect_uri=YT_REDIRECT)
    flow.fetch_token(code=code)
    return json.loads(flow.credentials.to_json())


def yt_upload(creds_json, filepath, title, description, tags, privacy="private"):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    creds = Credentials.from_authorized_user_info(creds_json, YT_SCOPES)
    yt = build("youtube", "v3", credentials=creds)
    body = {"snippet": {"title": title[:100], "description": description[:5000],
                        "tags": tags[:30], "categoryId": "17"},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}}
    media = MediaFileUpload(str(filepath), mimetype="video/mp4", resumable=True, chunksize=4 * 1024 * 1024)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    return f"https://www.youtube.com/watch?v={resp['id']}"


def check_image(path):
    from PIL import Image
    with Image.open(path) as im:
        im.verify()
    return True


def meta_publish(acct, kind, filepath, caption):
    """FB: multipart photo/video upload to a Page. IG: needs a PUBLIC url (local files won't work)."""
    token = (acct.get("access_token") or "").strip()
    page_id = (acct.get("page_id") or "").strip()
    ig_id = (acct.get("ig_id") or "").strip()
    if not token:
        raise RuntimeError("Meta: missing access_token — connect first.")
    if kind == "reel":
        if not ig_id:
            raise RuntimeError("Meta: ig_id (IG business account id) required for reels.")
        media_url = (acct.get("public_base_url") or "").strip()
        if not media_url:
            raise RuntimeError("Meta: IG needs a PUBLIC file URL (set public_base_url to the catchandstats.com URL of this file), local files can't be posted to IG.")
        # container create
        r = requests.post(f"https://graph.facebook.com/v21.0/{ig_id}/media",
                          data={"media_type": "REELS", "video_url": media_url.rstrip("/") + "/" + filepath.name,
                                "caption": caption, "access_token": token}, timeout=60)
        data = r.json()
        if "id" not in data:
            raise RuntimeError(f"Meta IG container error: {data}")
        r2 = requests.post(f"https://graph.facebook.com/v21.0/{ig_id}/media_publish",
                           data={"creation_id": data["id"], "access_token": token}, timeout=60)
        d2 = r2.json()
        if "id" not in d2:
            raise RuntimeError(f"Meta IG publish error: {d2}")
        return f"https://www.instagram.com/reel/{d2['id']}/ (media id {d2['id']})"
    # photo -> FB page
    if not page_id:
        raise RuntimeError("Meta: page_id required for Facebook photo posts.")
    with open(filepath, "rb") as fh:
        r = requests.post(f"https://graph.facebook.com/v21.0/{page_id}/photos",
                          files={"source": fh},
                          data={"caption": caption, "access_token": token}, timeout=120)
    data = r.json()
    if "id" not in data:
        raise RuntimeError(f"Meta FB error: {data}")
    pid = data.get("post_id") or data["id"]
    return f"https://www.facebook.com/{pid}"


def browser_post(service_url, platform, filepath, caption, kind="post", dry_run=True, page_url=""):
    """Ask tools/sociald.js to drive the logged-in Chrome and post the file."""
    payload = {
        "platform": platform, "path": str(filepath), "caption": caption,
        "kind": kind, "dryRun": bool(dry_run), "pageUrl": page_url or "",
    }
    r = requests.post(service_url.rstrip("/") + "/post", json=payload, timeout=900)
    try:
        data = r.json()
    except Exception:
        data = {"ok": False, "error": f"bad response ({r.status_code})"}
    if not data.get("ok"):
        raise RuntimeError(data.get("error") or f"HTTP {r.status_code}")
    return data


def sociald_health(service_url):
    try:
        r = requests.get(service_url.rstrip("/") + "/health", timeout=5)
        return r.json()
    except Exception as e:
        return {"ok": False, "error": str(e)}


def tiktok_status():
    return ("TikTok needs an approved Content Posting API app (client_key + access_token + open_id). "
            "Steps: developers.tiktok.com → create app → request 'Video Upload' + 'Direct Post' scopes → "
            "get app approved → paste client_key/token here. Not automated yet.")
