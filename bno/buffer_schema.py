import json, os, requests
q = '{ a: __type(name: "AssetInput") { inputFields { name type { name kind ofType { name kind } } } } ' \
    'b: __type(name: "ImageAssetInput") { inputFields { name type { name kind ofType { name } } } } }'
r = requests.post("https://api.buffer.com", json={"query": q}, headers={"Authorization": f"Bearer {os.environ['BUFFER_API_KEY']}"}, timeout=30)
print(json.dumps(r.json(), indent=1)[:3000])
