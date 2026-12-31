"""Haber kartı 1080x1350 (Instagram 4:5): üstte fotoğraf (Commons, atıflı) ya da BNO çizimi; altta başlık, özet, kaynak."""
from __future__ import annotations

import math
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "fonts"
W, H = 1080, 1350
PH = 680                        # görsel alanı yüksekliği
BG, FG, MUTED, ACC = (15, 17, 21), (255, 255, 255), (150, 158, 170), (25, 194, 180)
RED = (235, 72, 72)


def _font(name, size):
    for p in (FONTS / name, Path("/usr/share/fonts/opentype/inter") / name):
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default(size)


def _wrap(d, text, font, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _cover(im: Image.Image, w: int, h: int, focus_y: float = 0.4) -> Image.Image:
    s = max(w / im.width, h / im.height)
    im = im.resize((math.ceil(im.width * s), math.ceil(im.height * s)), Image.LANCZOS)
    x0 = (im.width - w) // 2
    y0 = int((im.height - h) * focus_y)
    return im.crop((x0, y0, x0 + w, y0 + h))


def icon_panel(kind: str) -> Image.Image:
    """Fotoğraf yoksa: BNO renklerinde konu simgesi (çizim)."""
    sc = 2
    im = Image.new("RGB", (W * sc, PH * sc), (22, 26, 33))
    d = ImageDraw.Draw(im)
    for x in range(0, W * sc, 60 * sc):                       # ince ızgara
        d.line([(x, 0), (x, PH * sc)], fill=(30, 35, 44), width=sc)
    for y in range(0, PH * sc, 60 * sc):
        d.line([(0, y), (W * sc, y)], fill=(30, 35, 44), width=sc)
    bg = im
    im = Image.new("RGBA", (W * sc, PH * sc), (0, 0, 0, 0))   # simge ayrı katmanda çizilir, sonra küçültülüp yukarı yerleşir
    d = ImageDraw.Draw(im)
    cx, cy, A = W * sc // 2, PH * sc // 2, ACC
    lw = 10 * sc
    if kind == "deprem":
        pts = []
        for i in range(0, W * sc, 4 * sc):
            u = (i - cx) / (W * sc / 2)
            amp = 230 * sc * math.exp(-(u * 3.2) ** 2)
            pts.append((i, cy + amp * math.sin(i / (9 * sc)) * (1 if (i // (4 * sc)) % 2 else -1) * 0.9))
        d.line(pts, fill=A, width=6 * sc)
    elif kind == "ekonomi":
        bars = [0.35, 0.5, 0.42, 0.62, 0.55, 0.78, 0.9]
        bw = 90 * sc
        x0 = cx - len(bars) * (bw + 30 * sc) // 2
        for k, b in enumerate(bars):
            x = x0 + k * (bw + 30 * sc)
            d.rounded_rectangle([x, cy + 220 * sc - b * 420 * sc, x + bw, cy + 220 * sc], radius=10 * sc,
                                fill=A if k == len(bars) - 1 else (60, 70, 84))
    elif kind == "yargi":
        d.line([(cx, cy - 200 * sc), (cx, cy + 200 * sc)], fill=A, width=lw)
        d.line([(cx - 260 * sc, cy - 150 * sc), (cx + 260 * sc, cy - 150 * sc)], fill=A, width=lw)
        for sx in (-1, 1):
            px = cx + sx * 260 * sc
            d.line([(px, cy - 150 * sc), (px - 90 * sc, cy + 20 * sc)], fill=A, width=4 * sc)
            d.line([(px, cy - 150 * sc), (px + 90 * sc, cy + 20 * sc)], fill=A, width=4 * sc)
            d.chord([px - 110 * sc, cy - 40 * sc, px + 110 * sc, cy + 80 * sc], 0, 180, fill=A)
        d.rectangle([cx - 130 * sc, cy + 200 * sc, cx + 130 * sc, cy + 225 * sc], fill=A)
    elif kind == "hava":
        d.ellipse([cx - 260 * sc, cy - 120 * sc, cx - 20 * sc, cy + 120 * sc], fill=(60, 70, 84))
        d.ellipse([cx - 120 * sc, cy - 200 * sc, cx + 180 * sc, cy + 100 * sc], fill=(80, 92, 108))
        d.ellipse([cx + 60 * sc, cy - 90 * sc, cx + 300 * sc, cy + 130 * sc], fill=(60, 70, 84))
        for k in range(7):
            x = cx - 220 * sc + k * 75 * sc
            d.line([(x, cy + 160 * sc), (x - 30 * sc, cy + 250 * sc)], fill=A, width=8 * sc)
    elif kind == "spor":
        d.ellipse([cx - 220 * sc, cy - 220 * sc, cx + 220 * sc, cy + 220 * sc], outline=A, width=lw)
        d.regular_polygon((cx, cy, 80 * sc), 5, fill=A)
        for a in range(5):
            t = a * 2 * math.pi / 5 - math.pi / 2
            d.line([(cx + 80 * sc * math.cos(t), cy + 80 * sc * math.sin(t)),
                    (cx + 215 * sc * math.cos(t), cy + 215 * sc * math.sin(t))], fill=A, width=6 * sc)
    elif kind == "dunya":
        d.ellipse([cx - 230 * sc, cy - 230 * sc, cx + 230 * sc, cy + 230 * sc], outline=A, width=lw)
        d.ellipse([cx - 100 * sc, cy - 230 * sc, cx + 100 * sc, cy + 230 * sc], outline=A, width=5 * sc)
        for y in (-120, 0, 120):
            hw = math.sqrt(max(0, 230 ** 2 - y ** 2)) * sc
            d.line([(cx - hw, cy + y * sc), (cx + hw, cy + y * sc)], fill=A, width=5 * sc)
    elif kind == "saglik":
        d.rounded_rectangle([cx - 70 * sc, cy - 210 * sc, cx + 70 * sc, cy + 210 * sc], radius=20 * sc, fill=A)
        d.rounded_rectangle([cx - 210 * sc, cy - 70 * sc, cx + 210 * sc, cy + 70 * sc], radius=20 * sc, fill=A)
    elif kind == "siyaset":
        d.rectangle([cx - 260 * sc, cy + 160 * sc, cx + 260 * sc, cy + 200 * sc], fill=A)
        for k in range(6):
            x = cx - 220 * sc + k * 88 * sc
            d.rectangle([x, cy - 80 * sc, x + 36 * sc, cy + 150 * sc], fill=(80, 92, 108))
        d.polygon([(cx - 290 * sc, cy - 90 * sc), (cx, cy - 230 * sc), (cx + 290 * sc, cy - 90 * sc)], fill=A)
    else:   # genel / eğitim / trafik: büyük BNO. damgası
        f = _font("InterDisplay-Black.otf", 300 * sc)
        tw = d.textlength("BNO", font=f)
        d.text((cx - tw / 2 - 20 * sc, cy - 190 * sc), "BNO", font=f, fill=(48, 56, 68))
        d.ellipse([cx + tw / 2 - 10 * sc, cy + 60 * sc, cx + tw / 2 + 60 * sc, cy + 130 * sc], fill=A)
    k = 0.66
    lay = im.resize((int(W * sc * k), int(PH * sc * k)), Image.LANCZOS)
    bg = bg.convert("RGBA")
    bg.alpha_composite(lay, (int((W * sc - lay.width) / 2), int(PH * sc * 0.37 - lay.height / 2)))
    return bg.convert("RGB").resize((W, PH), Image.LANCZOS)


def render(out: Path, headline: str, summary: str, category: str, sources: list[str], when: datetime,
           breaking: bool = False, photo: Image.Image | None = None, credit: str | None = None,
           icon: str = "genel", focus_y: float = 0.38) -> Path:
    im = Image.new("RGB", (W, H), BG)
    top = _cover(photo, W, PH, focus_y) if photo is not None else icon_panel(icon)
    im.paste(top, (0, 0))
    # görselin altından metne yumuşak geçiş
    grad = Image.new("L", (1, 220))
    for y in range(220):
        grad.putpixel((0, y), int(255 * (y / 219) ** 1.6))
    im.paste(Image.new("RGB", (W, 220), BG), (0, PH - 220), grad.resize((W, 220)))
    # üst şerit: logo + saat (görsel üstünde, hafif gölge)
    d = ImageDraw.Draw(im)
    shade = Image.new("L", (1, 170))
    for y in range(170):
        shade.putpixel((0, y), int(150 * (1 - y / 169)))
    im.paste(Image.new("RGB", (W, 170), (0, 0, 0)), (0, 0), shade.resize((W, 170)))
    d = ImageDraw.Draw(im)
    M = 72
    lf = _font("InterDisplay-Black.otf", 58)
    d.text((M, 52), "BNO", font=lf, fill=FG)
    x = M + d.textlength("BNO", font=lf) + 6
    d.ellipse([x, 52 + 42, x + 16, 52 + 58], fill=ACC)
    tf = _font("InterDisplay-Medium.otf", 28)
    ts = when.strftime("%d.%m.%Y · %H:%M")
    d.text((W - M - d.textlength(ts, font=tf), 72), ts, font=tf, fill=(230, 233, 238))
    if credit:
        cf = _font("InterDisplay-Medium.otf", 20)
        cw = d.textlength(credit, font=cf)
        d.rounded_rectangle([W - M - cw - 20, PH - 250, W - M, PH - 218], radius=8, fill=(0, 0, 0))
        d.text((W - M - cw - 10, PH - 246), credit, font=cf, fill=(210, 214, 220))
    # kategori / son dakika
    y = PH - 130
    tag = "SON DAKİKA" if breaking else category.replace("i", "İ").replace("ı", "I").upper()
    pf = _font("InterDisplay-Bold.otf", 28)
    tw = d.textlength(tag, font=pf)
    d.rounded_rectangle([M, y, M + tw + 40, y + 52], radius=26, fill=RED if breaking else ACC)
    d.text((M + 20, y + 9), tag, font=pf, fill=FG if breaking else BG)
    y += 84
    maxw = W - 2 * M
    for size in (72, 66, 60, 54, 50):
        hf = _font("InterDisplay-ExtraBold.otf", size)
        lines = _wrap(d, headline, hf, maxw)
        if len(lines) <= 4:
            break
    for ln in lines:
        d.text((M, y), ln, font=hf, fill=FG)
        y += int(size * 1.13)
    y += 26
    kf = _font("InterDisplay-Medium.otf", 26)
    src_lines = _wrap(d, "Kaynak: " + ", ".join(sources[:3]), kf, maxw)[:2]
    limit = H - 110 - 38 * len(src_lines) - 30
    # özet: sığana kadar küçült; yine sığmazsa son TAM cümlede kes (cümle ortasında kesme yok)
    text = summary
    while True:
        for sz in (34, 31, 28):
            sf = _font("InterDisplay-Regular.otf", sz)
            lines, lh = _wrap(d, text, sf, maxw), int(sz * 1.42)
            if y + lh * len(lines) <= limit:
                break
        else:
            parts = [p for p in text.replace("; ", ". ").split(". ") if p]
            if len(parts) > 1:
                text = ". ".join(parts[:-1]).rstrip(".") + "."
                continue
        break
    for ln in lines:
        if y + lh > limit:
            break
        d.text((M, y), ln, font=sf, fill=(214, 218, 225))
        y += lh
    yb = H - 100 - 38 * len(src_lines)
    d.line([M, yb - 22, W - M, yb - 22], fill=(40, 44, 52), width=2)
    for ln in src_lines:
        d.text((M, yb), ln, font=kf, fill=MUTED)
        yb += 38
    d.text((M, H - 74), "@haberbno · Bugün Ne Oldu", font=kf, fill=ACC)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, quality=92)
    return out
