"""Son paylaşılan kartla canlı test: Instagram hikâyesi + Reels."""
import json, requests
from pathlib import Path
from bno import extras, publish
po = [p for p in json.loads(Path("state/posted.json").read_text()) if p.get("id") and not p.get("skipped")]
p = po[-1]
url = f"https://raw.githubusercontent.com/berk3596/haber-bno/media/cards/{p['id']}.jpg"
img = Path("out/t.jpg"); img.parent.mkdir(exist_ok=True); img.write_bytes(requests.get(url, timeout=30).content)
st = extras.story(img, Path("out/t-story.jpg"), breaking=bool(p.get("breaking")))
print("STORY", publish.instagram_story(publish.host_image(st, f"{p['id']}-story.jpg")))
rv = extras.reel(img, Path(f"out/{p['id']}.mp4"))
print("REEL", publish.instagram_reel(publish.host_image(rv, f"{p['id']}.mp4"), p["headline"] + "\n\n#gündem #haber #haberbno"))
