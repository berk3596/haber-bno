"""YouTube banner (2560x1440). Güvenli alan: ortadaki 1546x423. Fikir: bir günün 24 saati, her çubuk o saatteki haberler.
python -m bno.banner assets/brand/haberbno_banner.png"""
import math, random, sys
from PIL import Image, ImageDraw, ImageFilter
from bno.card import ACC, BG, FG, MUTED, RED, _font

W, H, S = 2560, 1440, 2
SX, SY, SW, SH = 507, 508, 1546, 423


def mix(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


def build():
    im = Image.new("RGB", (W * S, H * S), BG); d = ImageDraw.Draw(im)
    for y in range(H * S):                                     # ortası hafif aydınlık zemin
        k = math.exp(-((y / S - 700) / 420) ** 2); d.line([(0, y), (W * S, y)], fill=mix((11, 13, 17), (24, 29, 37), k))
    R = random.Random(7); n = 24 * 6; step = W / n; base = 888  # 10 dakikalık çubuklar
    rhythm = lambda h: .10 + .55 * math.exp(-((h - 9.5) / 2.6) ** 2) + .50 * math.exp(-((h - 14) / 2.8) ** 2) + .85 * math.exp(-((h - 19.6) / 2.4) ** 2)
    hot = {57, 86, 117}; red = 99
    for i in range(n):
        h = i / 6; a = min(1, rhythm(h)) * R.uniform(.45, 1); x = (i + .5) * step * S; w = 3.2 * S
        up, dn = 12 + 62 * a, 40 + 430 * a
        col = RED if i == red else ACC if i in hot else (86, 97, 113)
        if i in hot or i == red: up, dn = 78, 470
        d.rounded_rectangle([x - w, (base - up) * S, x + w, base * S], radius=w, fill=col)
        for s in range(40):                                    # aşağı doğru sönen iz (yalnız TV'de görünür)
            y0, y1 = base + 52 + dn * s / 40, base + 52 + dn * (s + 1) / 40
            d.rectangle([x - w, y0 * S, x + w, y1 * S], fill=mix(im.getpixel((int(2 * S), min(H * S - 1, int(y0 * S)))), col, .34 * (1 - s / 40) ** 1.5))
    d.line([(0, base * S), (W * S, base * S)], fill=(58, 67, 80), width=S)
    f = _font("InterDisplay-Medium.otf", 21 * S)
    for h in range(1, 24):
        t = f"{h:02d}:00"; d.text((h * W / 24 * S - d.textlength(t, font=f) / 2, (base + 7) * S), t, font=f, fill=MUTED)
    # logo
    F = _font("InterDisplay-Black.otf", 236 * S); b = d.textbbox((0, 0), "BNO", font=F); f1 = _font("InterDisplay-ExtraBold.otf", 104 * S); f2 = _font("InterDisplay-Medium.otf", 43 * S)
    a, z = "Bugün Ne Oldu", "Kısa, tarafsız, kaynaklı haber"
    r = 27 * S; lw = b[2] - b[0]; tw = max(d.textlength(a, font=f1), d.textlength(z, font=f2)); gap = 58 * S
    total = lw + 14 * S + 2 * r + gap * 2 + tw; x = (W * S - total) / 2; cy = 656 * S; hh = b[3] - b[1]
    d.text((x - b[0], cy - hh / 2 - b[1]), "BNO", font=F, fill=FG); x += lw + 14 * S
    d.ellipse([x, cy + hh / 2 - 2 * r, x + 2 * r, cy + hh / 2], fill=ACC); x += 2 * r + gap
    d.line([(x, cy - hh / 2), (x, cy + hh / 2)], fill=(70, 80, 95), width=3 * S); x += gap
    d.text((x, cy - 38 * S), a, font=f1, fill=FG, anchor="lm"); d.text((x + 4 * S, cy + 58 * S), z, font=f2, fill=(178, 186, 198), anchor="lm")
    print("logo genişliği", total / S, "/", SW)
    return im.resize((W, H), Image.LANCZOS)


if __name__ == "__main__":
    im = build(); im.save(sys.argv[1])
    p = Image.new("RGB", (1600, 1500), (255, 255, 255)); p.paste(im.resize((1600, 900), Image.LANCZOS), (0, 0))
    p.paste(im.crop((0, SY, W, SY + SH)).resize((1600, 264), Image.LANCZOS), (0, 920)); p.paste(im.crop((SX, SY, SX + SW, SY + SH)).resize((1000, 274), Image.LANCZOS), (300, 1205)); p.save("/tmp/out/bn.png")
