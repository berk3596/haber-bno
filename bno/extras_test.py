"""Belirli bir gönderinin (ID) kartıyla Instagram hikâyesi at."""
import json, os, requests
from pathlib import Path
from bno import extras, publish
pid = os.environ["QUERIES"]
po = {p.get("id"): p for p in json.loads(Path("state/posted.json").read_text())}
p = po[pid]
img = Path("out/t.jpg"); img.parent.mkdir(exist_ok=True)
img.write_bytes(requests.get(f"https://raw.githubusercontent.com/berk3596/haber-bno/media/cards/{pid}.jpg", timeout=30).content)
st = extras.story(img, Path("out/t-story.jpg"), breaking=bool(p.get("breaking")))
print("STORY", publish.instagram_story(publish.host_image(st, f"{pid}-story.jpg")))
