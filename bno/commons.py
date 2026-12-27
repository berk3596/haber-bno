"""Wikimedia Commons'tan serbest lisanslı fotoğraf bul (CC BY / CC BY-SA / CC0 / kamu malı).

Kişi fotoğrafında yanlış kişi riskine karşı: dosya adında ya da kategorilerinde kişinin adı-soyadı geçmeli.
"""
from __future__ import annotations

import html
import re
from io import BytesIO

import requests
from PIL import Image

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "HaberBNO/1.0 (https://github.com/berk3596/haber-bno; news cards with attribution)"}
OK_LIC = re.compile(r"^(cc[- ]by(-sa)?[- ]?\d|cc0|public domain|pd|cc-by|cc-by-sa)", re.I)
TAG = re.compile(r"<[^>]+>")
TR = str.maketrans("İIıÇçĞğÖöŞşÜüÂâÎî", "iiiccggoossuuaaii")   # eşleşmede aksan farkı yok


def _norm(s):
    return (s or "").translate(TR).lower()


def search(query: str, kind: str = "place", must: list[str] | None = None, limit: int = 20) -> dict | None:
    params = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
              "gsrsearch": f"{query} filetype:bitmap", "gsrlimit": limit,
              "prop": "imageinfo|categories", "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 1600, "cllimit": 30}
    import time
    for k in range(4):   # paylaşılan GitHub IP'lerinde arama sık "too busy" dönüyor → bekleyip yeniden dene
        r = requests.get(API, params=params, headers=UA, timeout=25)
        r.raise_for_status()
        if (r.json().get("error") or {}).get("code") != "cirrussearch-too-busy-error":
            break
        time.sleep(6 * (k + 1))
    pages = sorted((r.json().get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    must = [_norm(m) for m in (must or []) if m]
    qwords = [w for w in re.findall(r"\w+", _norm(query)) if len(w) > 2]
    # sorgu kelimelerinin dosya adında geçme oranına göre sırala (alakasız ilk sonucu almamak için)
    pages.sort(key=lambda p: -sum(w in _norm(p.get("title", "")) for w in qwords))
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata") or {}
        lic = (md.get("LicenseShortName") or {}).get("value", "")
        if not OK_LIC.search(lic.strip()) or "fair use" in lic.lower():
            continue
        if ii.get("mime") not in ("image/jpeg", "image/png", "image/webp"):
            continue
        w, h = ii.get("width", 0), ii.get("height", 0)
        if w < 900 or h < 500:
            continue
        if kind != "person" and h > w * 1.1:      # yer/bina için yatay
            continue
        hay = _norm(p.get("title", ""))
        if kind != "person":   # kişi: ad-soyad DOSYA ADINDA olmalı (grup fotoğrafı/yanlış kişi riskine karşı)
            hay += " " + " ".join(_norm(c.get("title", "")) for c in p.get("categories", []))
        if must and not all(m in hay for m in must):
            continue
        if kind != "person" and qwords and sum(w in _norm(p.get("title", "")) for w in qwords) < max(1, len(qwords) // 2):
            continue
        if re.search(r"(metro|station|istasyon|interior|ic mekan|logo|map|harita|flag|bayrak)", _norm(p.get("title", ""))) and \
                not re.search(r"(metro|station|istasyon|logo|map|harita|flag|bayrak)", _norm(query)):
            continue
        artist = html.unescape(TAG.sub("", (md.get("Artist") or {}).get("value", ""))).strip()[:60] or "Wikimedia Commons"
        return {"url": ii.get("thumburl") or ii["url"], "page": ii.get("descriptionurl"), "title": p.get("title"),
                "license": lic.strip(), "artist": re.sub(r"\s+", " ", artist), "w": w, "h": h}
    return None


def fetch_image(hit: dict) -> Image.Image:
    r = requests.get(hit["url"], headers=UA, timeout=30)
    r.raise_for_status()
    im = Image.open(BytesIO(r.content))
    im.load()
    return im.convert("RGB")


def by_title(title: str) -> dict | None:
    """Belirli bir Commons dosyası (manager seçimi)."""
    r = requests.get(API, headers=UA, timeout=25, params={"action": "query", "format": "json", "titles": title,
                     "prop": "imageinfo", "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 1600})
    r.raise_for_status()
    for p in r.json()["query"]["pages"].values():
        ii = (p.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata") or {}
        lic = (md.get("LicenseShortName") or {}).get("value", "").strip()
        if not ii or not OK_LIC.search(lic):
            return None
        artist = html.unescape(TAG.sub("", (md.get("Artist") or {}).get("value", ""))).strip()[:60] or "Wikimedia Commons"
        return {"url": ii.get("thumburl") or ii["url"], "page": ii.get("descriptionurl"), "title": p.get("title"),
                "license": lic, "artist": re.sub(r"\s+", " ", artist), "w": ii.get("width"), "h": ii.get("height")}
    return None


def find(image: dict | None) -> tuple[Image.Image, dict] | None:
    """writer'ın önerdiği {"kind","query","must"} ile ara; olmazsa None (çizime düşülür)."""
    if image and image.get("file"):
        hit = by_title(image["file"])
        if hit:
            return fetch_image(hit), hit
    if not image or image.get("kind") in (None, "none") or not image.get("query"):
        return None
    tries = [image["query"]] + [q for q in image.get("alt", []) if q][:2]
    for q in tries:
        try:
            hit = search(q, image.get("kind", "place"), image.get("must"))
            if hit:
                return fetch_image(hit), hit
        except Exception as e:
            print("commons:", q, repr(e)[:120])
    return None
