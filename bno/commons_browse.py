"""Commons'ta aday fotoğrafları listele + küçük resim kontakt sayfası (media dalına) — manager seçimi için."""
import os, json, requests
from io import BytesIO
from PIL import Image, ImageDraw
from bno import commons, publish
from pathlib import Path
qs = os.environ.get("QUERIES", "").split("|")
cands = []
for cat in [c for c in os.environ.get("CATS", "").split("|") if c]:
    r = requests.get(commons.API, headers=commons.UA, timeout=25, params={"action": "query", "format": "json", "generator": "categorymembers",
        "gcmtitle": cat, "gcmtype": "file", "gcmlimit": 30, "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 400})
    pg = (r.json().get("query") or {}).get("pages", {})
    print("C", cat, len(pg))
    for p in pg.values():
        ii = (p.get("imageinfo") or [{}])[0]; lic = ((ii.get("extmetadata") or {}).get("LicenseShortName") or {}).get("value", "")
        if commons.OK_LIC.search(lic.strip()) and ii.get("width", 0) >= 900 and ii.get("width", 0) >= ii.get("height", 1):
            cands.append((p["title"], ii.get("thumburl"), lic))
for q in [q for q in qs if q]:
    r = requests.get(commons.API, headers=commons.UA, timeout=25, params={"action": "query", "format": "json", "generator": "search",
        "gsrnamespace": 6, "gsrsearch": q + " filetype:bitmap", "gsrlimit": 12, "prop": "imageinfo",
        "iiprop": "url|extmetadata|size", "iiurlwidth": 400})
    print("Q", q, r.status_code, len((r.json().get("query") or {}).get("pages", {})), str(r.json().get("error") or "")[:200])
    for p in sorted((r.json().get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99)):
        ii = (p.get("imageinfo") or [{}])[0]; lic = ((ii.get("extmetadata") or {}).get("LicenseShortName") or {}).get("value", "")
        if commons.OK_LIC.search(lic.strip()) and ii.get("width", 0) >= 900:
            cands.append((p["title"], ii.get("thumburl"), lic))
cands = list(dict.fromkeys(cands))[:24]
sheet = Image.new("RGB", (6 * 300, max(1, (len(cands) + 5) // 6) * 230), "white"); d = ImageDraw.Draw(sheet)
for k, (t, u, lic) in enumerate(cands):
    try:
        im = Image.open(BytesIO(requests.get(u, headers=commons.UA, timeout=20).content)).convert("RGB"); im.thumbnail((300, 200))
        sheet.paste(im, ((k % 6) * 300, (k // 6) * 230))
    except Exception: pass
    d.text(((k % 6) * 300 + 4, (k // 6) * 230 + 203), f"{k}", fill="red")
    print(k, t, lic)
p = Path("out/browse.jpg"); p.parent.mkdir(exist_ok=True); sheet.save(p)
print("SHEET", publish.host_image(p, "browse.jpg"))
