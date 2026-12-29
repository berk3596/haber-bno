"""Gemini ile tarafsız haber metni: yalnız kaynaklarda geçen bilgiler; JSON çıktı. Model yoğunsa sıradakine geçer."""
from __future__ import annotations

import json
import os
import time

import requests

B = "https://generativelanguage.googleapis.com/v1beta"
MODELS = ["gemini-flash-latest", "gemini-3.5-flash", "gemini-2.5-flash", "gemini-flash-lite-latest", "gemini-2.5-flash-lite"]

RULES = """Sen Haber BNO'nun editörüsün. Türkçe, TAM TARAFSIZ bir haber kartı yazacaksın.
KURALLAR (çiğnenemez):
- YALNIZ aşağıdaki kaynak metinlerinde açıkça geçen bilgileri kullan. Tahmin, yorum, sıfat, duygu, ima YOK.
- Siyasi taraf kayırma YOK: iktidar, muhalefet, belediyeler, kurumlar için aynı mesafeli dil. "skandal", "şok",
  "rezalet", "bomba" gibi kelimeler YOK. Hakaret/etiketleme YOK.
- İddia, suçlama ve soruşturmalarda kimin söylediğini yaz ("... iddia etti", "... açıkladı", "soruşturma başlatıldı").
  Kesinleşmemiş suçlamayı kesin bilgi gibi yazma; tutuklu/şüpheli için masumiyet karinesine uygun dil.
- HABERİN ÖZÜ ŞART: Ne oldu / ne söylendi / ne karar verildi açıkça yazılmalı. "paylaşımda bulundu", "açıklama yaptı",
  "değerlendirmede bulundu", "mesaj verdi" gibi İÇERİKSİZ ifadelerle yetinme; söylenenin/kararın özünü (tırnakla ya da
  dolaylı) ver. Kaynak metinlerde öz YOKSA "skip": true döndür (içeriksiz haber paylaşılmaz).
- Rakamlar, isimler, unvanlar, yerler kaynaklarla birebir aynı olmalı. Kaynaklar çelişiyorsa "conflict": true yap.
- Çocuk, mağdur, intihar vakalarında kimlik/yöntem ayrıntısı verme. Yayın yasağı varsa "skip": true.
- Başlık CÜMLE DÜZENİNDE yazılır (yalnız ilk harf ve özel isimler büyük; Her Kelime Büyük YASAK). En fazla 95 karakter; dikkat çekici ama doğru; tık tuzağı olabilir, yalan olamaz.
- Özet 2-3 cümle, en fazla 330 karakter.
- x_text: X için en fazla 240 karakter, başlık + en önemli bilgi; emoji yok, link yok.
- category: Gündem | Siyaset | Ekonomi | Dünya | Yaşam | Spor | Teknoloji | Sağlık | Eğitim | Yerel
- hashtags: 3-4 adet (Instagram toplam 5 sınırı; #haberbno ayrıca eklenir), Türkçe karakterli, # olmadan, genel ve konuyla ilgili (ör. gündem, ekonomi, istanbul).
- image: Wikimedia Commons'ta aranacak fotoğraf. Haberin ASIL öznesi bir YER (il/ilçe/bina/stadyum/kurum binası) ya da
  tanınmış bir KİŞİ ise onu seç. Spor haberinde kulüp/milli takım fotoğrafı da olur: kind "team", query ör. "Fenerbahçe women's basketball" / "Turkey national basketball team", must: kulüp/ülke adı. kind: "place" | "person" | "building" | "team" | "none". query: İngilizce/Türkçe Commons arama
  ifadesi (ör. "Muradiye Van", "Grand National Assembly of Turkey building", "Mehmet Akif Ersoy"). must: dosyada geçmesi
  ZORUNLU kelimeler (kişide ad ve soyad, yerde yer adı). alt: en fazla 2 yedek sorgu. Mağdur, çocuk, şüpheli, sıradan
  vatandaş için ASLA kişi fotoğrafı önerme (kind: "none"). Emin değilsen "none".
- mood: Reels müziği için haberin tonu: iyi | kotu | normal. iyi = açıkça sevindirici (kurtarma, rekor, başarı, olumlu sağlık/bilim gelişmesi);
  kotu = can kaybı, afet, kaza, şiddet, ağır trajedi. Siyaset, yargı, ekonomi, seçim, parti/kişi haberleri HER ZAMAN normal (tarafsızlık).
  Emin değilsen normal.
- icon: görsel bulunamazsa çizilecek simge: deprem | ekonomi | yargi | siyaset | dunya | hava | spor | saglik | egitim | trafik | genel
Sadece şu JSON'u döndür:
{"skip": false, "conflict": false, "headline": "...", "summary": "...", "x_text": "...", "category": "...", "hashtags": ["..."],
 "image": {"kind": "place", "query": "...", "must": ["..."], "alt": ["..."]}, "icon": "genel", "mood": "normal"}"""


def write(cluster: dict, key: str | None = None, tries_per_model: int = 2, budget_s: float = 150) -> dict | None:
    key = key or os.environ["GEMINI_API_KEY"]
    from bno.feeds import article_text
    its = [i for i in cluster["items"] if i["type"] != "tip"]
    for i in its[:3]:   # RSS özeti kısaysa haberin sayfasından gövde metni (yalnız izin veren siteler)
        if len(i.get("desc") or "") < 400 and not i.get("body"):
            i["body"] = article_text(i.get("link"))
    src = "\n\n".join(f"[{i['source']} · {i['at'][:16]}]\nBaşlık: {i['title']}\nMetin: {i.get('body') or i['desc']}"
                      for i in its)[:12000]
    body = {"contents": [{"parts": [{"text": RULES + "\n\nKAYNAKLAR:\n" + src}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}}
    last = None
    t0 = time.time()
    for m in MODELS:
        for k in range(tries_per_model):
            if time.time() - t0 > budget_s:
                print('writer: süre doldu', last); return None
            try:
                r = requests.post(f"{B}/models/{m}:generateContent", params={"key": key}, json=body, timeout=45)
            except requests.RequestException as e:
                last = repr(e); time.sleep(3); continue
            if r.status_code in (429, 500, 503):
                last = f"{m} {r.status_code}"; time.sleep(4 * (k + 1)); continue
            if r.status_code == 404:
                last = f"{m} 404"; break
            r.raise_for_status()
            try:
                txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                d = json.loads(txt)
            except Exception as e:
                last = f"{m} parse {e!r}"; continue
            d["model"] = m
            return validate(d)
    print("writer: başarısız:", last)
    return None


def validate(d: dict) -> dict | None:
    if d.get("skip") or d.get("conflict"):
        return d
    h, s, x = (d.get("headline") or "").strip(), (d.get("summary") or "").strip(), (d.get("x_text") or "").strip()
    if not (10 <= len(h) <= 110 and 40 <= len(s) <= 420 and 20 <= len(x) <= 260):
        return None
    for bad in ("skandal", "şok", "rezalet", "bomba", "flaş flaş"):
        if bad in (h + " " + s).lower():
            return None
    d["headline"], d["summary"], d["x_text"] = h, s, x
    d["mood"] = d.get("mood") if d.get("mood") in ("iyi", "kotu") else "normal"   # atamasız haber kalmaz
    d["hashtags"] = [t.strip("# ").replace(" ", "") for t in (d.get("hashtags") or [])][:5]
    return d
