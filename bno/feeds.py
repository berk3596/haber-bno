"""Kaynakları oku: RSS/Atom + herkese açık Telegram önizlemesi + AFAD deprem."""
from __future__ import annotations

import hashlib
import html
import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree as ET

import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; HaberBNO/1.0; +https://github.com/berk3596/haber-bno)",
      "Accept": "application/rss+xml, application/atom+xml, application/xml;q=0.9, text/xml;q=0.8, */*;q=0.5"}
TAG = re.compile(r"<[^>]+>")


def clean(s: str | None) -> str:
    s = html.unescape(TAG.sub(" ", s or ""))
    return re.sub(r"\s+", " ", s).strip()


def _date(s: str | None) -> datetime | None:
    if not s:
        return None
    s = s.strip()
    try:
        d = parsedate_to_datetime(s)
    except Exception:
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except Exception:
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _id(src: str, link: str, title: str) -> str:
    return hashlib.sha1(f"{src}|{link or title}".encode()).hexdigest()[:16]


def rss(src: dict, timeout=20) -> list[dict]:
    r = requests.get(src["url"], headers=UA, timeout=timeout)
    r.raise_for_status()
    root = ET.fromstring(r.content)
    out = []
    for it in root.iter():
        tag = it.tag.split("}")[-1]
        if tag not in ("item", "entry"):
            continue
        f = {c.tag.split("}")[-1]: c for c in it}
        title = clean(f["title"].text if "title" in f else "")
        link = ""
        if "link" in f:
            link = (f["link"].text or f["link"].get("href") or "").strip()
        desc = clean((f.get("description") or f.get("summary") or f.get("content") or ET.Element("x")).text)
        when = _date((f.get("pubDate") or f.get("published") or f.get("updated") or f.get("date") or ET.Element("x")).text)
        if title:
            sd = title.lower().startswith(("son dakika", "sondakika", "flaş"))   # yayın kendisi "son dakika" diyorsa
            out.append({"id": _id(src["name"], link, title), "source": src["name"], "group": src["group"], "sd": sd,
                        "type": src["type"], "lean": src.get("lean"), "title": title, "desc": desc[:600],
                        "link": link, "at": (when or datetime.now(timezone.utc)).isoformat()})
    return out


def telegram(src: dict, timeout=20) -> list[dict]:
    """t.me/s/<kanal> herkese açık önizleme: mesaj metni + zaman."""
    r = requests.get(src["url"], headers=UA, timeout=timeout)
    r.raise_for_status()
    out = []
    for blk in r.text.split('data-post="')[1:]:
        post = blk.split('"', 1)[0]
        mt = re.search(r'class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', blk, re.S)
        mw = re.search(r'<time[^>]*datetime="([^"]+)"', blk)
        if not mt:
            continue
        body, when = mt.group(1), (mw.group(1) if mw else None)
        text = clean(body)
        if len(text) < 25:
            continue
        title = text.split(". ")[0][:220]
        out.append({"id": _id(src["name"], post, title), "source": src["name"], "group": src["group"], "type": "tip",
                    "lean": "tip", "title": title, "desc": text[:600], "link": f"https://t.me/{post}",
                    "at": (_date(when) or datetime.now(timezone.utc)).isoformat()})
    return out


def afad(min_mag: float, hours=2, timeout=20) -> list[dict]:
    end = datetime.now(timezone.utc)
    start = end - timedelta(hours=hours)
    r = requests.get("https://deprem.afad.gov.tr/apiv2/event/filter", headers=UA, timeout=timeout, params={
        "start": start.strftime("%Y-%m-%dT%H:%M:%S"), "end": end.strftime("%Y-%m-%dT%H:%M:%S"),
        "minmag": min_mag, "orderby": "timedesc", "format": "json"})
    r.raise_for_status()
    out = []
    for e in r.json():
        mag = float(e.get("magnitude", 0))
        loc = e.get("location") or e.get("province") or ""
        when = _date(e.get("date") + "Z" if e.get("date") and not e["date"].endswith("Z") else e.get("date"))
        out.append({"id": "afad-" + str(e.get("eventID")), "source": "AFAD", "group": "afad", "type": "official",
                    "lean": "kamu", "quake": True, "mag": mag, "depth": e.get("depth"), "loc": loc,
                    "title": f"{loc} {mag:.1f} büyüklüğünde deprem", "desc": f"Derinlik {e.get('depth')} km",
                    "link": f"https://deprem.afad.gov.tr/event-detail/{e.get('eventID')}",
                    "at": (when or end).isoformat()})
    return out


def fetch(src: dict) -> list[dict]:
    return telegram(src) if src.get("format") == "telegram" else rss(src)


def article_text(url: str, limit: int = 1800, timeout: int = 15) -> str:
    """Haberin sayfasından gövde metni (paragraflar). Site izin vermezse/okunamazsa boş döner — zorlanmaz."""
    if not url or not url.startswith("http") or "t.me/" in url:
        return ""
    try:
        r = requests.get(url, headers={**UA, "Accept": "text/html"}, timeout=timeout)
        if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
            return ""
        html_ = re.sub(r"(?is)<(script|style|noscript|figure|aside|nav|footer|header)[^>]*>.*?</\1>", " ", r.text)
        paras = [clean(p) for p in re.findall(r"(?is)<p[^>]*>(.*?)</p>", html_)]
        paras = [p for p in paras if len(p) > 60 and not re.search(r"(çerez|cookie|abone ol|tıklayın|reklam|©)", p.lower())]
        return " ".join(paras)[:limit]
    except Exception:
        return ""
