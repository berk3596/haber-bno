"""last_run.json'da X'e gidemeyen gönderileri X'e (Buffer) gönder."""
import json, yaml
from pathlib import Path
from bno import publish
cfg = yaml.safe_load(Path("config.yaml").read_text())
d = json.loads(Path("state/last_run.json").read_text())
for p in d["picks"]:
    if p.get("x_error") and p.get("x_text"):
        print(p["headline"], "->", publish.x_via_buffer(p["x_text"], cfg["buffer_x_channel"], now=True))
