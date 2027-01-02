"""Buffer API keşfi (salt okunur): gönderi girdisi alanları + son X gönderilerinin durumu/ölçümleri."""
import json, os, requests, yaml
H = {"Authorization": f"Bearer {os.environ['BUFFER_API_KEY']}"}
def q(s, **v):
    r = requests.post("https://api.buffer.com", json={"query": s, "variables": v}, headers=H, timeout=30)
    return r.json()
T = "{ name type { name kind ofType { name kind ofType { name } } } }"
for t in ("CreatePostInput", "AssetInput", "VideoAssetInput", "PostInputMetaData", "TwitterPostMetadataInput", "ThreadedPostInput"):
    print(t, json.dumps(((q('{ t: __type(name: "%s") { inputFields %s } }' % (t, T)).get("data") or {}).get("t") or {}).get("inputFields"))[:1800])
for t in ("Post", "PostMetric", "Query"):
    print(t, json.dumps([f["name"] for f in ((q('{ t: __type(name: "%s") { fields { name } } }' % t).get("data") or {}).get("t") or {}).get("fields") or []]))
print(json.dumps(q('{ t: __type(name: "Query") { fields { name args { name type { name kind ofType { name } } } } } }'))[:3000])
