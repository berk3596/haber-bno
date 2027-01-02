"""Nöbetçi: her ~10 dk. Kaynakları oku → kümele → doğrula → yaz → kart → yayın. Durum state/ altında.

Ortam: DRY_RUN=1 → yayın yok, yalnız seçim/metin/kart (artifacts). LIVE=1 olmadan da yayın yok.
"""
from __future__ import annotations

import json
import os
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from bno import card, cluster, commons, extras, feeds, manual, publish, writer

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "state"
OUT = ROOT / "out"
TR = ZoneInfo("Europe/Istanbul")
CFG = yaml.safe_load((ROOT / "config.yaml").read_text())
DRY = os.environ.get("DRY_RUN") == "1" or not (CFG.get("live") or os.environ.get("LIVE") == "1")
import re
# Arama trafiği için yazılmış kalıcı/SEO sayfaları haber değildir
SEO = re.compile(r"(mi oldu|nerede oldu|canlı izle|hangi kanalda|saat kaçta|namaz vakti|hava durumu|burç yorum|"
                 r"maç özeti|şifresiz|tahminler|kimdir|nedir\?|ne zaman\?|son dakika deprem|il il)")


def load(name, default):
    p = STATE / name
    return json.loads(p.read_text()) if p.exists() else default


def save(name, obj):
    STATE.mkdir(exist_ok=True)
    (STATE / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1))


def gather(sources):
    items, errs = [], {}
    def one(s):
        try:
            return feeds.fetch(s)
        except Exception as e:
            errs[f"{s['name']} {s['url']}"] = repr(e)[:160]
            return []
    counts = {}
    with ThreadPoolExecutor(8) as ex:
        for s, res in zip(sources, ex.map(one, sources)):
            items += res
            k = s["name"] + (" (ipucu)" if s["type"] == "tip" else "")
            counts[k] = counts.get(k, 0) + len(res)
    return items, errs, counts


def already_posted(c, posted):
    """Aynı haber daha önce çıktı mı: küme kökleri VEYA tek tek başlıklar paylaşılan başlığa benziyorsa evet."""
    for p in posted:
        if cluster.sim(c["stems"], set(p["stems"])) >= 0.5:
            return True
        if p.get("headline"):
            hs = cluster.stems(p["headline"])
            if any(cluster.sim(cluster.stems(i["title"]), hs) >= 0.4 for i in c["items"][:6]):
                return True
    return False


def decide(clusters, posted, now):
    """Yayınlanacak kümeyi seç (en fazla 1 normal + son dakikalar)."""
    rules = CFG["rules"]
    hr = now.astimezone(TR).hour
    quiet = rules["quiet_from"] <= hr or hr < rules["quiet_to"] if rules["quiet_from"] > rules["quiet_to"] \
        else rules["quiet_from"] <= hr < rules["quiet_to"]
    trn = now.astimezone(TR)
    today = [p for p in posted if p["at"][:10] == trn.date().isoformat() and not p.get("skipped")]
    today_reg = [p for p in today if not p.get("breaking")]
    today_brk = [p for p in today if p.get("breaking")]
    last = max((p["at_utc"] for p in posted if not p.get("breaking") and not p.get("skipped")), default=None)
    # Günün kalanına yay: kalan hak / 23:00'e kalan süre → aradaki boşluk (en az min_gap)
    left = max(0, rules["max_per_day"] - len(today_reg))
    mins_left = max(0, (trn.replace(hour=rules["day_end"], minute=0, second=0) - trn).total_seconds() / 60)
    gap = max(rules["min_gap_min"], mins_left / (left + 0.5)) if left else 10 ** 9
    gap_ok = left > 0 and (not last or (now - datetime.fromisoformat(last)) >= timedelta(minutes=gap))
    cands = []
    for c in clusters:
        age = cluster.minutes_since(c["first"])
        if age > rules["max_age_min"] or already_posted(c, posted):
            continue
        if any("yayın yasağı" in (i["title"] + i["desc"]).lower() for i in c["items"]):
            continue
        if any(SEO.search(i["title"].lower()) for i in c["items"][:3]):
            continue
        n = len(c["groups"])
        quake = next((i for i in c["items"] if i.get("quake")), None)
        if quake:
            if quake["mag"] >= CFG["quake"]["post_min"]:
                c["breaking"] = quake["mag"] >= CFG["quake"]["breaking_min"]
                c["score"] = 100 + quake["mag"]
                cands.append(c)
            continue
        if n < rules["min_groups"]:
            continue
        span = (datetime.fromisoformat(c["last"]) - datetime.fromisoformat(c["first"])).total_seconds() / 60
        c["breaking"] = (n >= rules["breaking_groups"] and span <= rules["breaking_window_min"] and age <= 60
                         and (c["agency"] or n >= rules["breaking_groups"] + 1)
                         and len({i["group"] for i in c["items"] if i.get("sd")}) >= 2)   # en az 2 yayın "son dakika" diyor
        c["score"] = n * 2 + (2 if c["agency"] else 0) + len(c["leans"]) * 0.5 - age / 60
        cands.append(c)
    cands.sort(key=lambda c: -c["score"])
    if len(today_brk) >= rules["max_breaking_per_day"]:   # son dakika hakkı bittiyse normal haber gibi sıraya girer
        for c in cands:
            if c.get("breaking") and not any(i.get("quake") for i in c["items"]):
                c["breaking"] = False
    picks = [c for c in cands if c.get("breaking")][:1]
    if not quiet and gap_ok:
        rest = [c for c in cands if not c.get("breaking")]
        if rest:
            picks.append(rest[0])
    if quiet:
        picks = [c for c in picks if c.get("breaking") and len(c["groups"]) >= rules["quiet_breaking_groups"]
                 or any(i.get("quake") for i in c["items"])]
    return picks


def quake_text(q):
    t = datetime.fromisoformat(q["at"]).astimezone(TR).strftime("%H:%M")
    return {"headline": f"{q['loc']} {q['mag']:.1f} büyüklüğünde deprem",
            "summary": f"AFAD verilerine göre saat {t}'de {q['loc']} merkezli {q['mag']:.1f} büyüklüğünde deprem meydana geldi. "
                       f"Depremin derinliği {q['depth']} km olarak ölçüldü.",
            "x_text": f"{q['loc']} merkezli {q['mag']:.1f} büyüklüğünde deprem (AFAD, {t}). Derinlik {q['depth']} km.",
            "category": "Gündem", "hashtags": ["deprem", "afad", "sondakika"], "model": "kural"}


MONTHS = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()


def summaries(now, posted):
    """Akşam 21:00 'Bugün Ne Oldu' (günün en önemli 5-7 haberi) ve sabah 08:00 'Güne Başlarken' (gece/sabah, 3+)."""
    tr = now.astimezone(TR)
    done = load("summaries.json", {})
    kind = "aksam" if tr.hour == 21 else "sabah" if tr.hour == 8 else None
    key = f"{tr.date().isoformat()}-{kind}"
    if not kind or done.get(key):
        return None
    raw = f"https://raw.githubusercontent.com/{os.environ.get('GITHUB_REPOSITORY', 'berk3596/haber-bno')}/media/cards/"
    real = [{**p, "image": p.get("image") or raw + p["id"] + ".jpg"} for p in posted
            if p.get("id") and p.get("headline") and not p.get("skipped") and not p.get("dry")]
    if kind == "aksam":
        pool = [p for p in real if p["at"][:10] == tr.date().isoformat()]
        need, title, sub = 4, "Bugün Ne Oldu", f"{tr.day} {MONTHS[tr.month - 1]}'ın öne çıkanları"
    else:
        since = now - timedelta(hours=11)
        pool = [p for p in real if datetime.fromisoformat(p["at_utc"]) >= since]
        need, title, sub = 3, "Güne Başlarken", f"{tr.day} {MONTHS[tr.month - 1]} sabahı bilmeniz gerekenler"
    if len(pool) < need:
        done[key] = "yetersiz"; save("summaries.json", done)
        return None
    # aynı haberin birden fazla gönderisi varsa özette bir kez (en çok kaynaklı olan) yer alsın
    uniq = []
    for p in sorted(pool, key=lambda p: (-(p.get("groups") or 0), p["at"])):
        hs = cluster.stems(p["headline"])
        if not any(cluster.sim(hs, cluster.stems(u["headline"])) >= 0.4 for u in uniq):
            uniq.append(p)
    top = sorted(uniq, key=lambda p: (-(p.get("groups") or 0), -(p.get("breaking") or 0), p["at"]))[:7 if kind == "aksam" else 5]
    top.sort(key=lambda p: p["at"])
    heads = [p["headline"] for p in top]
    cover = extras.summary_cover(OUT / f"{key}-kapak.jpg", title, sub, heads, tr)
    cover_url = publish.host_image(cover, f"{key}-kapak.jpg")
    cap = f"{title} · {sub}\n\n" + "\n".join(f"{k}. {h}" for k, h in enumerate(heads, 1)) + \
          "\n\nAyrıntılar kartlarda, kaynaklar her haberin altında.\n\n#gündem #haber #türkiye #sondakika #haberbno"
    res = {"kind": kind, "count": len(top)}
    try:
        res["ig"] = publish.instagram_carousel([cover_url] + [p["image"] for p in top], cap)
    except Exception as e:
        res["ig_error"] = repr(e)[:300]
    x = f"{title} ({tr.day} {MONTHS[tr.month - 1]})\n\n" + "\n".join(f"{k}. {h}" for k, h in enumerate(heads, 1))
    while len(x) > 278 and len(heads) > 3:
        heads = heads[:-1]
        x = f"{title} ({tr.day} {MONTHS[tr.month - 1]})\n\n" + "\n".join(f"{k}. {h}" for k, h in enumerate(heads, 1))
    try:
        res["x"] = publish.x_via_buffer(x[:280], CFG["buffer_x_channel"], now=True, image_path=cover)
    except Exception as e:
        res["x_error"] = repr(e)[:300]
    try:
        publish.log_issue(tr.strftime("%d.%m.%Y"), f"**{title}** (özet)\n\n![kapak]({cover_url})\n\n" +
                          "\n".join(f"{k}. {h}" for k, h in enumerate([p['headline'] for p in top], 1)) +
                          f"\n\nIG: {res.get('ig') or res.get('ig_error')} · X: {res.get('x') or res.get('x_error')}")
    except Exception:
        pass
    done[key] = res; save("summaries.json", done)
    return res


def main():
    if not DRY:
        try:
            manual.process_queue(CFG)   # manager'ın elle hazırladığı haber (manual/queue/)
        except Exception:
            traceback.print_exc()
    now = datetime.now(timezone.utc)
    srcs = yaml.safe_load((ROOT / "sources.yaml").read_text())
    items, errs, counts = gather(srcs["sources"])
    try:
        items += feeds.afad(min(CFG["quake"]["post_min"], srcs["official"]["afad_min_mag"]))
    except Exception as e:
        errs["AFAD"] = repr(e)[:160]
    recent = [i for i in items if cluster.minutes_since(i["at"]) <= CFG["rules"]["window_min"]]
    clusters = cluster.build(recent)
    posted = load("posted.json", [])
    posted = [p for p in posted if (now - datetime.fromisoformat(p["at_utc"])) < timedelta(days=2)]
    picks = decide(clusters, posted, now)
    if os.environ.get("SAMPLE"):   # örnek üretimi: kurallardan bağımsız en güçlü N haber, yayın yok
        good = [c for c in clusters if len(c["groups"]) >= 2 and not any(SEO.search(i["title"].lower()) for i in c["items"][:3])]
        picks = sorted(good, key=lambda c: -len(c["groups"]))[:int(os.environ["SAMPLE"])]
    if DRY and os.environ.get("DRY_RUN") != "1":
        picks = []   # canlı değilken zamanlanmış çalıştırmalar Gemini kotası harcamasın (yalnız tarama raporu)
    report = {"at": now.isoformat(), "items": len(items), "recent": len(recent), "clusters": len(clusters),
              "errors": errs, "counts": counts, "top": [{"groups": c["groups"], "tips": c["tips"], "title": c["items"][0]["title"],
                                       "score": round(c.get("score", 0), 2)}
                                      for c in sorted(clusters, key=lambda c: -len(c["groups"]))[:12]],
              "picks": []}
    for c in picks:
        try:
            q = next((i for i in c["items"] if i.get("quake")), None)
            d = quake_text(q) if q else writer.write(c)
            if not d or d.get("skip") or d.get("conflict"):
                report["picks"].append({"title": c["items"][0]["title"], "skipped": (d or {}).get("skip") and "skip"
                                        or (d or {}).get("conflict") and "conflict" or "writer"})
                if d and (d.get("skip") or d.get("conflict")):   # aynı haberi tekrar deneme
                    posted.append({"at": now.astimezone(TR).isoformat(), "at_utc": now.isoformat(),
                                   "stems": sorted(c["stems"]), "skipped": True, "breaking": True})
                continue
            srcnames = list(dict.fromkeys(i["source"] for i in c["items"] if i["type"] != "tip"))
            pid = now.astimezone(TR).strftime("%Y%m%d-%H%M") + "-" + str(abs(hash(d["headline"])) % 10000)
            found = None if q else commons.find(d.get("image"))
            photo, credit = (found[0], f"Fotoğraf: {found[1]['artist']} · {found[1]['license']} · Wikimedia Commons") if found else (None, None)
            img = card.render(OUT / f"{pid}.jpg", d["headline"], d["summary"], d["category"], srcnames,
                              now.astimezone(TR), breaking=bool(c.get("breaking")), photo=photo, credit=credit,
                              icon="deprem" if q else (d.get("icon") or "genel"),
                              focus_y=0.12 if (d.get("image") or {}).get("kind") == "person" else 0.4)
            tags = " ".join("#" + t for t in [h for h in d["hashtags"] if h.lower() != "haberbno"][:4])   # IG: en fazla 5
            ig_cap = f"{d['headline']}\n\n{d['summary']}\n\nKaynak: {', '.join(srcnames)}"
            if found:
                ig_cap += f"\n{credit} ({found[1]['page']})"
            ig_cap += f"\n\n{tags} #haberbno"   # IG: 4 konu etiketi + #haberbno (platform sınırı 5); X'te hashtag yok
            x_txt = d["x_text"]
            src_line = f"\n\nKaynak: {', '.join(srcnames[:2])}"
            if len(x_txt) + len(src_line) <= 278:
                x_txt += src_line
            rec = {"id": pid, "headline": d["headline"], "summary": d["summary"], "x_text": x_txt, "category": d["category"],
                   "hashtags": d["hashtags"], "image_hint": d.get("image"), "photo": found[1] if found else None, "icon": d.get("icon"), "sources": srcnames, "groups": c["groups"], "tips": c["tips"],
                   "breaking": bool(c.get("breaking")), "model": d.get("model"), "links": [i["link"] for i in c["items"]][:6]}
            if not DRY:
                url = publish.host_image(img, f"{pid}.jpg")
                rec["image"] = url
                # OWNER 2026-12-29: IG'de fotoğraf gönderisi yok → her haber ana akışta Reels (aynı 9 sn kart videosu);
                # Reels olmazsa haber kaybolmasın diye fotoğraf gönderisine düşülür. Hikâye: yalnız son dakika ya da 4+ kaynak.
                rv = None
                try:
                    rv = extras.reel(img, OUT / f"{pid}.mp4", mood="sondakika" if rec["breaking"] else d.get("mood", "normal"))
                    rec["reel"] = rec["ig"] = publish.instagram_reel(publish.host_image(rv, f"{pid}.mp4"), ig_cap)
                except Exception as e:
                    rec["reel_error"] = repr(e)[:300]
                    try:
                        rec["ig"] = publish.instagram(url, ig_cap)
                    except Exception as e2:
                        rec["ig_error"] = repr(e2)[:300]
                # OWNER 2027-01-01: aynı Reels YouTube'da Shorts olarak da çıkar. Kanal bağlanana kadar sessizce atlanır.
                # Yeni kanalın yükleme sınırı düşük: hak güne yayılır (publish.slot).
                if rv and CFG.get("youtube") and publish.youtube_ready() and \
                        publish.slot(posted, "yt", CFG.get("youtube_max_24h", 10), rec["breaking"], len(c["groups"])):
                    try:
                        rec["yt"] = publish.youtube_short(rv, ("SON DAKİKA | " if rec["breaking"] else "") + d["headline"],
                                                          ig_cap, [*d["hashtags"][:4], "haber", "haberbno"])
                    except Exception as e:
                        rec["yt_error"] = repr(e)[:300]
                # X 2027-01-02: 25 gönderi/gün ≈ 0 gösterim → yalnız güçlü haberler (bkz. CLAUDE.md)
                if publish.slot(posted, "x", CFG.get("x_max_24h", 12), rec["breaking"], len(c["groups"])):
                    try:
                        rec["x"] = publish.x_via_buffer(x_txt, CFG["buffer_x_channel"], now=True, image_path=img)
                    except Exception as e:
                        rec["x_error"] = repr(e)[:300]
                if rec.get("ig") and (rec["breaking"] or len(c["groups"]) >= 4):
                    try:
                        st = extras.story(img, OUT / f"{pid}-story.jpg", breaking=rec["breaking"])
                        rec["story"] = publish.instagram_story(publish.host_image(st, f"{pid}-story.jpg"))
                    except Exception as e:
                        rec["story_error"] = repr(e)[:200]
                body = (f"**{d['headline']}**{'  · 🔴 SON DAKİKA' if rec['breaking'] else ''}\n\n![kart]({url})\n\n{d['summary']}\n\n"
                        f"X: {x_txt}\n\nKaynaklar:\n" + "\n".join(f"- [{i['source']}]({i['link']})" for i in c["items"][:8]) +
                        f"\n\nIG Reels: {rec.get('reel') or rec.get('reel_error')}{' (yedek fotoğraf: ' + str(rec.get('ig') or rec.get('ig_error')) + ')' if 'reel_error' in rec else ''} · hikâye: {rec.get('story') or rec.get('story_error') or 'yok'}"
                        f" · X: {rec.get('x') or rec.get('x_error') or 'atlandı (günlük seçki)'}"
                        + (f" · YouTube: https://youtube.com/shorts/{rec['yt']}" if rec.get("yt") else
                           f" · YouTube: {rec['yt_error']}" if rec.get("yt_error") else ""))
                try:
                    publish.log_issue(now.astimezone(TR).strftime("%d.%m.%Y"), body)
                except Exception as e:
                    rec["log_error"] = repr(e)[:200]
            posted.append({"at": now.astimezone(TR).isoformat(), "at_utc": now.isoformat(), "stems": sorted(c["stems"]),
                           "breaking": rec["breaking"], "id": pid, "headline": d["headline"], "dry": DRY,
                           "image": rec.get("image"), "groups": len(c["groups"]), "ig": rec.get("ig"), "yt": rec.get("yt"), "x": rec.get("x")})
            report["picks"].append(rec)
        except Exception as e:
            traceback.print_exc()
            report["picks"].append({"title": c["items"][0]["title"], "error": repr(e)[:300]})
    if not DRY:
        try:
            report["summary"] = summaries(now, posted)
        except Exception as e:
            traceback.print_exc(); report["summary_error"] = repr(e)[:300]
        save("posted.json", posted)
    save("last_run.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=1)[:6000])


if __name__ == "__main__":
    main()
