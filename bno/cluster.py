"""Aynı haberi farklı kaynaklardan bir araya getir (başlık kök benzerliği)."""
from __future__ import annotations

import re
from datetime import datetime, timezone

STOP = set("""ve ile bir bu da de için olarak olan gibi daha çok en ne mi mı mu mü ki ya veya ama fakat
son dakika sondakika flaş açıklama açıkladı dedi oldu olduğu etti eden yeni ilk 'nin 'nın video foto galeri haber
tarafından hakkında üzerine sonra önce kadar göre bugün yarın dün nasıl neden kim kimdir nedir işte""".split())
TR = str.maketrans("İIÇĞÖŞÜÂÎÛ", "iıçğöşüâîû")


def stems(title: str) -> set[str]:
    t = title.translate(TR).lower()
    toks = re.findall(r"[0-9a-zçğıöşüâîû]+", t)
    return {w[:5] for w in toks if len(w) > 2 and w not in STOP}


def sim(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return max(inter / len(a | b), inter / min(len(a), len(b)) * 0.75)


def build(items: list[dict], thr=0.42) -> list[dict]:
    """Açgözlü kümeleme: her öğe en benzer kümeye (eşik üstü) girer."""
    clusters: list[dict] = []
    for it in sorted(items, key=lambda x: x["at"]):
        st = stems(it["title"])
        best, bs = None, 0.0
        for c in clusters:
            s = sim(st, c["stems"])
            if s > bs:
                best, bs = c, s
        if best and bs >= thr:
            best["items"].append(it)
            best["stems"] |= st
        else:
            clusters.append({"items": [it], "stems": set(st)})
    for c in clusters:
        its = c["items"]
        c["groups"] = sorted({i["group"] for i in its if i["type"] != "tip"})
        c["tips"] = sorted({i["group"] for i in its if i["type"] == "tip"})
        c["first"] = min(i["at"] for i in its)
        c["last"] = max(i["at"] for i in its)
        c["agency"] = any(i["type"] in ("agency", "official") for i in its)
        c["leans"] = sorted({i.get("lean") for i in its if i["type"] != "tip"})
    return clusters


def minutes_since(iso: str) -> float:
    return (datetime.now(timezone.utc) - datetime.fromisoformat(iso)).total_seconds() / 60
