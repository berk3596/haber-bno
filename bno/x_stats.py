"""X gönderi ölçümleri (Buffer API, salt okunur): python -m bno.x_stats"""
import json, os, requests, yaml
from pathlib import Path
CH = yaml.safe_load((Path(__file__).resolve().parent.parent / "config.yaml").read_text())["buffer_x_channel"]
ORG = "6b313a6b756b15cfa3c0d109"
H = {"Authorization": f"Bearer {os.environ['BUFFER_API_KEY']}"}
def q(s, **v):
    return requests.post("https://api.buffer.com", json={"query": s, "variables": v}, headers=H, timeout=30).json()
if __name__ == "__main__":
    Q = """query($i: PostsInput!, $a: String) { posts(input: $i, first: 50, after: $a) { pageInfo { hasNextPage endCursor }
      edges { node { text sentAt status externalLink metricsUpdatedAt assets { __typename } metrics { name value } } } } }"""
    a, n = None, 0
    while n < 4:
        r = q(Q, i={"organizationId": ORG, "filter": {"channelIds": [CH], "status": ["sent"]}}, a=a)
        if r.get("errors"):
            print("HATA", json.dumps(r["errors"])[:1500]); break
        p = r["data"]["posts"]
        for e in p["edges"]:
            x = e["node"]
            print("P|", (x["sentAt"] or "")[:16], "|", {m["name"]: m["value"] for m in x["metrics"] or []}, "|", len(x["assets"] or []), "|", x["text"][:70].replace("\n", " "), "|", x["externalLink"])
        n += 1; a = p["pageInfo"]["endCursor"]
        if not p["pageInfo"]["hasNextPage"]: break
