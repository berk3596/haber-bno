"""Elle (manager) hazırlanan gönderi: manual/<dosya>.json → kart (Commons/çizim) → IG + X → günlük kayıt; posted.json'a işlenir."""
import json, os, sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import yaml
from bno import card, cluster, commons, publish

ROOT = Path(__file__).resolve().parent.parent
TR = ZoneInfo("Europe/Istanbul")
cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
d = json.loads((ROOT / sys.argv[1]).read_text())
now = datetime.now(timezone.utc)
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
rec = {"id": pid, "headline": d["headline"], "manual": True}
if os.environ.get("DRY_RUN") == "1":   # önizleme: kart media dalına (yayın yok)
    print(cap); print("ÖNİZLEME", publish.host_image(img, f"preview-{pid}.jpg")); sys.exit(0)
url = publish.host_image(img, f"{pid}.jpg"); rec["image"] = url
try: rec["ig"] = publish.instagram(url, cap)
except Exception as e: rec["ig_error"] = repr(e)[:300]
x = d["x_text"]
if len(x) + 30 < 280: x += f"\n\nKaynak: {', '.join(d['sources'][:2])}"
if not d.get("skip_x"):
    try: rec["x"] = publish.x_via_buffer(x, cfg["buffer_x_channel"], now=True, image_path=img)
    except Exception as e: rec["x_error"] = repr(e)[:300]
else:
    rec["x"] = "atlandı (önceden paylaşıldı)"
body = (f"**{d['headline']}** · (elle hazırlandı)\n\n![kart]({url})\n\n{cap}\n\nKaynaklar:\n" + "\n".join(f"- {l}" for l in d.get("links", []))
        + f"\n\nIG: {rec.get('ig') or rec.get('ig_error')} · X: {rec.get('x') or rec.get('x_error')}")
publish.log_issue(now.astimezone(TR).strftime("%d.%m.%Y"), body)
p = ROOT / "state" / "posted.json"
posted = json.loads(p.read_text()) if p.exists() else []
posted.append({"at": now.astimezone(TR).isoformat(), "at_utc": now.isoformat(), "breaking": True, "id": pid,
               "headline": d["headline"], "stems": sorted(cluster.stems(d["headline"] + " " + d.get("stems_from", "")))})
p.write_text(json.dumps(posted, ensure_ascii=False, indent=1))
print(json.dumps(rec, ensure_ascii=False))
