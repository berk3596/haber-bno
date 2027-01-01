"""Elle (manager) hazırlanan haber. manual/queue/<dosya>.json → nöbet döngüsü bir sonraki turda yayınlar (run.main → process_queue):
kart (Commons/çizim) → Reels + YouTube Shorts + X → günlük kayıt → posted.json ("manual_file" sayesinde bir dosya bir kez çıkar).
Önizleme (yayın yok): manual.yml ya da DRY_RUN=1 python -m bno.manual manual/queue/<dosya>.json
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from bno import card, cluster, commons, extras, publish

ROOT = Path(__file__).resolve().parent.parent
TR = ZoneInfo("Europe/Istanbul")


def build(d: dict, now: datetime):
    pid = now.astimezone(TR).strftime("%Y%m%d-%H%M") + "-m"
    found = commons.find(d.get("image"))
    photo, credit = (found[0], f"Fotoğraf: {found[1]['artist']} · {found[1]['license']} · Wikimedia Commons") if found else (None, None)
    img = card.render(ROOT / "out" / f"{pid}.jpg", d["headline"], d["summary"], d["category"], d["sources"],
                      now.astimezone(TR), photo=photo, credit=credit, icon=d.get("icon", "genel"))
    cap = f"{d['headline']}\n\n{d['summary']}"
    if d.get("extra_caption"):
        cap += f"\n\n{d['extra_caption']}"
    cap += f"\n\nKaynak: {', '.join(d['sources'])}"
    if found:
        cap += f"\n{credit} ({found[1]['page']})"
    cap += "\n\n" + " ".join("#" + t for t in d["hashtags"][:4]) + " #haberbno"
    return pid, img, cap


def post(d: dict, cfg: dict, name: str) -> dict:
    now = datetime.now(timezone.utc)
    pid, img, cap = build(d, now)
    rec = {"id": pid, "headline": d["headline"], "manual": True}
    url = rec["image"] = publish.host_image(img, f"{pid}.jpg")
    rv = None
    try:
        rv = extras.reel(img, ROOT / "out" / f"{pid}.mp4", mood=d.get("mood", "normal"), question=d.get("question"))
        rec["ig"] = publish.instagram_reel(publish.host_image(rv, f"{pid}.mp4"), cap)
    except Exception as e:
        rec["reel_error"] = repr(e)[:300]
        try:
            rec["ig"] = publish.instagram(url, cap)
        except Exception as e2:
            rec["ig_error"] = repr(e2)[:300]
    if rv and cfg.get("youtube") and publish.youtube_ready():
        try:
            rec["yt"] = publish.youtube_short(rv, d["headline"], cap, [*d["hashtags"][:4], "haber", "haberbno"])
        except Exception as e:
            rec["yt_error"] = repr(e)[:300]
    if not d.get("skip_x"):
        x = d["x_text"]
        src = f"\n\nKaynak: {', '.join(d['sources'][:2])}"
        if len(x) + len(src) <= 278:
            x += src
        try:
            rec["x"] = publish.x_via_buffer(x, cfg["buffer_x_channel"], now=True, image_path=img)
        except Exception as e:
            rec["x_error"] = repr(e)[:300]
    try:
        publish.log_issue(now.astimezone(TR).strftime("%d.%m.%Y"),
                          f"**{d['headline']}** · (elle hazırlandı)\n\n![kart]({url})\n\n{cap}\n\nKaynaklar:\n"
                          + "\n".join(f"- {u}" for u in d.get("links", []))
                          + f"\n\nIG: {rec.get('ig') or rec.get('ig_error')} · X: {rec.get('x') or rec.get('x_error') or 'atlandı'}"
                          + f" · YouTube: {rec.get('yt') or rec.get('yt_error') or 'atlandı'}"
                          + (f" · Reels hatası: {rec['reel_error']}" if rec.get("reel_error") else ""))
    except Exception as e:
        rec["log_error"] = repr(e)[:200]
    return {**rec, "at": now.astimezone(TR).isoformat(), "at_utc": now.isoformat(), "breaking": False, "dry": False,
            "manual_file": name, "groups": d.get("groups", len(d["sources"])),
            "stems": sorted(cluster.stems(d["headline"] + " " + d.get("stems_from", "")))}


def process_queue(cfg: dict) -> bool:
    """Kuyrukta yayınlanmamış dosya varsa birini yayınla. Son 24 saatte eklenmiş olmalı (`day` alanı), eskiler atlanır."""
    p = ROOT / "state" / "posted.json"
    posted = json.loads(p.read_text()) if p.exists() else []
    seen = {x.get("manual_file") for x in posted}
    today = datetime.now(TR).date()
    for f in sorted((ROOT / "manual" / "queue").glob("*.json")):
        d = json.loads(f.read_text())
        if f.name in seen or d.get("day") not in (today.isoformat(), (today - timedelta(days=1)).isoformat()):
            continue
        # önce kaydı düş: yayın yarıda kalırsa aynı haber ikinci kez çıkmasın
        now = datetime.now(timezone.utc)
        stub = {"at": now.astimezone(TR).isoformat(), "at_utc": now.isoformat(), "breaking": False, "headline": d["headline"],
                "stems": sorted(cluster.stems(d["headline"])), "manual_file": f.name, "skipped": True}
        p.write_text(json.dumps(posted + [stub], ensure_ascii=False, indent=1))
        rec = post(d, cfg, f.name)
        p.write_text(json.dumps(posted + [rec], ensure_ascii=False, indent=1))
        print(json.dumps(rec, ensure_ascii=False))
        return True
    return False


if __name__ == "__main__":   # yalnız önizleme
    d = json.loads((ROOT / sys.argv[1]).read_text())
    pid, img, cap = build(d, datetime.now(timezone.utc))
    print(cap)
    print("ÖNİZLEME", publish.host_image(img, f"preview-{pid}.jpg"))
