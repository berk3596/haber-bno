"""Yayın: kart görseli media dalına (herkese açık raw URL) → Instagram (Graph) + X (Buffer). Günlük GitHub kaydı."""
from __future__ import annotations

import base64
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

REPO = os.environ.get("GITHUB_REPOSITORY", "berk3596/haber-bno")
GH = "https://api.github.com"
IG_VER = "v21.0"


def _gh_headers():
    return {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"}


def host_image(path: Path, name: str) -> str:
    """Kartı `media` dalına koy, raw URL döndür (Instagram görseli bu adresten çeker)."""
    url = f"{GH}/repos/{REPO}/contents/cards/{name}"
    body = {"message": f"kart {name} [skip ci]", "branch": "media",
            "content": base64.b64encode(path.read_bytes()).decode()}
    ex = requests.get(url, headers=_gh_headers(), params={"ref": "media"}, timeout=30)
    if ex.ok:   # aynı adlı dosya varsa üzerine yaz
        body["sha"] = ex.json().get("sha")
    r = requests.put(url, headers=_gh_headers(), json=body, timeout=60)
    if r.status_code == 404 or (r.status_code == 422 and "branch" in r.text.lower()):
        ensure_media_branch()
        r = requests.put(url, headers=_gh_headers(), json=body, timeout=60)
    r.raise_for_status()
    return f"https://raw.githubusercontent.com/{REPO}/media/cards/{name}"


def ensure_media_branch():
    main = requests.get(f"{GH}/repos/{REPO}/git/ref/heads/main", headers=_gh_headers(), timeout=30).json()
    requests.post(f"{GH}/repos/{REPO}/git/refs", headers=_gh_headers(), timeout=30,
                  json={"ref": "refs/heads/media", "sha": main["object"]["sha"]})


def instagram(image_url: str, caption: str) -> str:
    tok = os.environ["IG_TOKEN_HABER"]
    host = "https://graph.instagram.com" if tok.startswith("IG") else "https://graph.facebook.com"
    uid = os.environ.get("IG_USER_ID_HABER") or "17841430202851200"
    r = requests.post(f"{host}/{IG_VER}/{uid}/media", timeout=60,
                      data={"image_url": image_url, "caption": caption[:2200], "access_token": tok})
    if not r.ok:
        raise RuntimeError(f"IG container {r.status_code}: {r.text[:400]}")
    cid = r.json()["id"]
    for _ in range(20):
        s = requests.get(f"{host}/{IG_VER}/{cid}", timeout=30,
                         params={"fields": "status_code", "access_token": tok}).json()
        if s.get("status_code") in ("FINISHED", None):
            break
        if s.get("status_code") == "ERROR":
            raise RuntimeError(f"IG işleme hatası: {s}")
        time.sleep(3)
    p = requests.post(f"{host}/{IG_VER}/{uid}/media_publish", timeout=60, data={"creation_id": cid, "access_token": tok})
    if not p.ok:
        raise RuntimeError(f"IG publish {p.status_code}: {p.text[:400]}")
    return p.json()["id"]


def _ig():
    tok = os.environ["IG_TOKEN_HABER"]
    host = "https://graph.instagram.com" if tok.startswith("IG") else "https://graph.facebook.com"
    uid = os.environ.get("IG_USER_ID_HABER") or "17841430202851200"
    return tok, host, uid


def _ig_container(data: dict, wait_s: int = 240) -> str:
    tok, host, uid = _ig()
    r = requests.post(f"{host}/{IG_VER}/{uid}/media", timeout=90, data={**data, "access_token": tok})
    if not r.ok:
        raise RuntimeError(f"IG container {r.status_code}: {r.text[:400]}")
    cid = r.json()["id"]
    t0 = time.time()
    while time.time() - t0 < wait_s:
        s = requests.get(f"{host}/{IG_VER}/{cid}", timeout=30, params={"fields": "status_code", "access_token": tok}).json()
        if s.get("status_code") in ("FINISHED", None):
            return cid
        if s.get("status_code") == "ERROR":
            raise RuntimeError(f"IG işleme hatası: {s}")
        time.sleep(5)
    raise RuntimeError("IG işleme zaman aşımı")


def _ig_publish(cid: str) -> str:
    tok, host, uid = _ig()
    p = requests.post(f"{host}/{IG_VER}/{uid}/media_publish", timeout=60, data={"creation_id": cid, "access_token": tok})
    if not p.ok:
        raise RuntimeError(f"IG publish {p.status_code}: {p.text[:400]}")
    return p.json()["id"]


def instagram_story(image_url: str) -> str:
    return _ig_publish(_ig_container({"media_type": "STORIES", "image_url": image_url}))


def instagram_carousel(image_urls: list[str], caption: str) -> str:
    kids = [_ig_container({"image_url": u, "is_carousel_item": "true"}) for u in image_urls[:10]]
    return _ig_publish(_ig_container({"media_type": "CAROUSEL", "children": ",".join(kids), "caption": caption[:2200]}))


def instagram_reel(video_url: str, caption: str, feed: bool = True) -> str:
    """OWNER 2026-12-29: haberler Reels olarak ana akışta (share_to_feed=true)."""
    return _ig_publish(_ig_container({"media_type": "REELS", "video_url": video_url, "caption": caption[:2200],
                                      "share_to_feed": "true" if feed else "false", "thumb_offset": "1500"}, wait_s=420))


YT_API = "https://www.googleapis.com"
_yt_cache: dict = {}


def youtube_ready() -> bool:
    return all(os.environ.get(k) for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN_HABER"))


def slot(posted: list[dict], key: str, cap: int, priority: bool, groups: int) -> bool:
    """key "yt" ya da "x": platforma son 24 saatte çıkanlara göre bu haber de çıksın mı.
    Kanal başına YouTube sınırı (yeni kanalda 24 saatte 10; 2027-01-01'de ölçüldü). Hak güne yayılır, son dakika/elle haber önceliklidir.
    cap >= 30 → sınır yok say. Son dakika için 2 hak ayrılır; normal haberde arası: 5+ kaynak 60 dk, diğerleri 120 dk."""
    if cap >= 30 or priority:
        return True
    ages = sorted((time.time() - datetime.fromisoformat(p["at_utc"]).timestamp()) / 60 for p in posted if p.get(key))
    used = sum(a < 24 * 60 + 5 for a in ages)
    return used < cap - 2 and (not ages or ages[0] >= (60 if groups >= 5 else 120) - 5)


def _yt_headers() -> dict:
    """Erişim anahtarı (~1 saat geçerli, 50 dk saklanır). Kanal kontrolü: izin yanlışlıkla başka sayfamızın kanalına
    (ör. çocuk kanalı) verildiyse oraya haber YÜKLENMEZ."""
    if _yt_cache.get("until", 0) < time.time():
        r = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
            "client_id": os.environ["YT_CLIENT_ID"].strip(), "client_secret": os.environ["YT_CLIENT_SECRET"].strip(),
            "refresh_token": os.environ["YT_REFRESH_TOKEN_HABER"].strip(), "grant_type": "refresh_token"})
        if not r.ok:
            raise RuntimeError(f"YT token {r.status_code}: {r.text[:200]}")
        h = {"Authorization": f"Bearer {r.json()['access_token']}"}
        c = requests.get(f"{YT_API}/youtube/v3/channels", headers=h, timeout=30, params={"part": "snippet", "mine": "true"})
        if not c.ok:
            raise RuntimeError(f"YT kanal {c.status_code}: {c.text[:200]}")
        names = [f"{i['snippet']['title']} ({i['snippet'].get('customUrl', '')})" for i in c.json().get("items", [])]
        if not any("haber" in n.lower() for n in names):
            raise RuntimeError(f"YT yanlış kanal: {names or 'kanal yok'} (Haber BNO bekleniyordu)")
        _yt_cache.update(h=h, until=time.time() + 3000, channel=names[0])
    return _yt_cache["h"]


def youtube_channel() -> str:
    _yt_headers()
    return _yt_cache["channel"]


def youtube_short(path: Path, title: str, description: str, tags: list[str]) -> str:
    """Reels videosunu aynen YouTube'a yükle (dikey ve kısa olduğu için Shorts sayılır) → video id."""
    h = _yt_headers()
    clean = lambda t: t.replace("<", "").replace(">", "")   # YouTube bu iki işareti reddediyor
    title = clean(title)
    if len(title) > 100:
        title = title[:99].rsplit(" ", 1)[0] + "…"
    meta = {"snippet": {"title": title, "description": clean(description)[:4500], "tags": tags[:10],
                        "categoryId": "25", "defaultLanguage": "tr", "defaultAudioLanguage": "tr"},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False}}
    data = path.read_bytes()
    r = requests.post(f"{YT_API}/upload/youtube/v3/videos", timeout=60, json=meta,
                      params={"uploadType": "resumable", "part": "snippet,status"},
                      headers={**h, "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(len(data))})
    if not r.ok:
        raise RuntimeError(f"YT başlatma {r.status_code}: {r.text[:300]}")
    u = requests.put(r.headers["Location"], data=data, timeout=300, headers={**h, "Content-Type": "video/mp4"})
    if not u.ok:
        raise RuntimeError(f"YT yükleme {u.status_code}: {u.text[:300]}")
    return u.json()["id"]


BUFFER_ORG = "6b313a6b756b15cfa3c0d109"


def buffer_upload(path: Path) -> str | None:
    """Kartı Buffer'a yükle (tus tek istek) → asset id. Olmazsa None (gönderi metin olarak gider)."""
    key = os.environ["BUFFER_API_KEY"]
    data = path.read_bytes()
    meta = "filename " + base64.b64encode(path.name.encode()).decode() + ",organizationId " + base64.b64encode(BUFFER_ORG.encode()).decode()
    try:
        r = requests.post("https://uploads.buffer.com/uploads", data=data, timeout=90, headers={
            "Authorization": f"Bearer {key}", "Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream",
            "Upload-Length": str(len(data)), "Upload-Metadata": meta})
        if r.status_code in (200, 201):
            j = r.json()
            if j.get("status") in ("ready", None) and j.get("id"):
                return j["id"]
        print("buffer upload:", r.status_code, r.text[:200])
    except Exception as e:
        print("buffer upload:", repr(e)[:200])
    return None


def x_via_buffer(text: str, channel_id: str, now: bool = True, image_path: Path | None = None, **_) -> str:
    key = os.environ["BUFFER_API_KEY"]
    q = """mutation($input: CreatePostInput!) { createPost(input: $input) {
      ... on PostActionSuccess { post { id } } ... on MutationError { message } } }"""
    aid = buffer_upload(image_path) if image_path else None
    inp = {"text": text[:280], "channelId": channel_id, "schedulingType": "automatic",
           "mode": "shareNow" if now else "addToQueue", "needsApproval": False,
           "assets": [{"image": {"id": aid}}] if aid else []}
    r = requests.post("https://api.buffer.com", timeout=60, json={"query": q, "variables": {"input": inp}},
                      headers={"Authorization": f"Bearer {key}"})
    j = r.json()
    res = (j.get("data") or {}).get("createPost") or {}
    if "post" in res:
        return res["post"]["id"] + ("" if aid else " (metin)")
    if aid:   # görselli olmadıysa metinle dene
        return x_via_buffer(text, channel_id, now, None)
    raise RuntimeError(f"Buffer: {res.get('message') or j.get('errors') or r.text[:300]}")


def log_issue(title_day: str, body: str) -> None:
    """Günün kaydı (issue) yoksa aç, gönderiyi yorum olarak ekle → OWNER'a GitHub bildirimi."""
    h = _gh_headers()
    title = f"Gönderiler · {title_day}"
    found = requests.get(f"{GH}/search/issues", headers=h, timeout=30,
                         params={"q": f'repo:{REPO} is:issue in:title "{title}"'}).json().get("items", [])
    if found:
        num = found[0]["number"]
    else:
        num = requests.post(f"{GH}/repos/{REPO}/issues", headers=h, timeout=30,
                            json={"title": title, "body": "Bugünkü paylaşımlar. Hata görürsen buraya yaz.",
                                  "assignees": [REPO.split("/")[0]]}).json()["number"]
    requests.post(f"{GH}/repos/{REPO}/issues/{num}/comments", headers=h, timeout=30, json={"body": body})
