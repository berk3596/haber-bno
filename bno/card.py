"""Haber kartı: 1080x1350 (Instagram 4:5) — koyu zemin, BNO. markası, kategori, başlık, özet, kaynak satırı."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "fonts"
W, H = 1080, 1350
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


def render(out: Path, headline: str, summary: str, category: str, sources: list[str],
           when: datetime, breaking: bool = False) -> Path:
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    M = 84
    # üst şerit: logo + tarih
    lf = _font("InterDisplay-Black.otf", 64)
    d.text((M, 70), "BNO", font=lf, fill=FG)
    x = M + d.textlength("BNO", font=lf) + 6
    d.ellipse([x, 70 + 46, x + 18, 70 + 64], fill=ACC)
    tf = _font("InterDisplay-Medium.otf", 30)
    ts = when.strftime("%d.%m.%Y · %H:%M")
    d.text((W - M - d.textlength(ts, font=tf), 92), ts, font=tf, fill=MUTED)
    # kategori / son dakika etiketi
    y = 250
    tag = "SON DAKİKA" if breaking else category.upper()
    pf = _font("InterDisplay-Bold.otf", 30)
    tw = d.textlength(tag, font=pf)
    d.rounded_rectangle([M, y, M + tw + 44, y + 56], radius=28, fill=RED if breaking else ACC)
    d.text((M + 22, y + 10), tag, font=pf, fill=BG if not breaking else FG)
    y += 110
    # başlık: uzunluğa göre punto
    maxw = W - 2 * M
    for size in (84, 76, 68, 60, 54):
        hf = _font("InterDisplay-ExtraBold.otf", size)
        lines = _wrap(d, headline, hf, maxw)
        if len(lines) <= 5:
            break
    lh = int(size * 1.14)
    for ln in lines:
        d.text((M, y), ln, font=hf, fill=FG)
        y += lh
    y += 40
    d.rectangle([M, y, M + 90, y + 6], fill=ACC)
    y += 46
    # özet
    sf = _font("InterDisplay-Regular.otf", 38)
    for ln in _wrap(d, summary, sf, maxw)[:6]:
        d.text((M, y), ln, font=sf, fill=(220, 224, 230))
        y += 54
    # alt: kaynak + imza
    kf = _font("InterDisplay-Medium.otf", 28)
    src = "Kaynak: " + ", ".join(sources[:3])
    src_lines = _wrap(d, src, kf, maxw)[:2]
    yb = H - 90 - 40 * len(src_lines)
    d.line([M, yb - 30, W - M, yb - 30], fill=(40, 44, 52), width=2)
    for ln in src_lines:
        d.text((M, yb), ln, font=kf, fill=MUTED)
        yb += 40
    sig = "@haberbno · Bugün Ne Oldu"
    d.text((M, H - 80), sig, font=kf, fill=ACC)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, quality=92)
    return out
