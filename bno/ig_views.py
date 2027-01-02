"""Instagram Reels görüntülenmesi (salt okunur): python -m bno.ig_views"""
import json
from pathlib import Path
import requests
from bno import publish

def views(media_id: str) -> int | None:
    tok, host, _ = publish._ig()
    try:
        r = requests.get(f"{host}/{publish.IG_VER}/{media_id}/insights", timeout=20, params={"metric": "views", "access_token": tok}).json()
        return int(r["data"][0]["values"][0]["value"])
    except Exception:
        return None

if __name__ == "__main__":
    tok, host, _ = publish._ig()
    ps = [p for p in json.loads((Path(__file__).resolve().parent.parent / "state/posted.json").read_text()) if p.get("ig")]
    print(requests.get(f"{host}/{publish.IG_VER}/{ps[-1]['ig']}/insights", timeout=20, params={"metric": "views", "access_token": tok}).text.replace(tok, "***")[:400])
    for p in ps[-30:]:
        print("V|", p["at"][5:16], views(p["ig"]), p.get("groups"), p["headline"][:60])
