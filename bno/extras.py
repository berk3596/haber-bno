"""Kartlardan türetilen biçimler: hikâye (9:16), özet kapağı (4:5), kısa Reels videosu (9:16, ~9 sn)."""
from __future__ import annotations

import subprocess
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from bno.card import ACC, BG, FG, MUTED, RED, _font, _wrap

SW, SH = 1080, 1920


def story(card_path: Path, out: Path, breaking: bool = False) -> Path:
    """Kart ortada, arkada bulanık kopyası; yalnız son dakikada üstte 'SON DAKİKA' etiketi (OWNER 2026-12-31)."""
    card = Image.open(card_path).convert("RGB")
    bg = card.resize((SW, int(SW * card.height / card.width))).resize((SW, SH)).filter(ImageFilter.GaussianBlur(40))
    bg = Image.blend(bg, Image.new("RGB", (SW, SH), BG), 0.55)
    c = card.resize((980, int(980 * card.height / card.width)))
    y = (SH - c.height) // 2 + (40 if breaking else 0)
    bg.paste(c, ((SW - c.width) // 2, y))
    if breaking:
        d = ImageDraw.Draw(bg)
        tag = "SON DAKİKA"
        f = _font("InterDisplay-Bold.otf", 40)
        tw = d.textlength(tag, font=f)
        d.rounded_rectangle([(SW - tw) / 2 - 30, y - 110, (SW + tw) / 2 + 30, y - 40], radius=35, fill=RED)
        d.text(((SW - tw) / 2, y - 100), tag, font=f, fill=FG)
    out.parent.mkdir(parents=True, exist_ok=True)
    bg.save(out, quality=92)
    return out


def summary_cover(out: Path, title: str, subtitle: str, headlines: list[str], when: datetime) -> Path:
    W, H = 1080, 1350
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    for x in range(0, W, 60):
        d.line([(x, 0), (x, H)], fill=(24, 28, 35))
    for y in range(0, H, 60):
        d.line([(0, y), (W, y)], fill=(24, 28, 35))
    M = 80
    lf = _font("InterDisplay-Black.otf", 64)
    d.text((M, 70), "BNO", font=lf, fill=FG)
    x = M + d.textlength("BNO", font=lf) + 6
    d.ellipse([x, 70 + 46, x + 18, 70 + 64], fill=ACC)
    tf = _font("InterDisplay-Medium.otf", 30)
    ds = when.strftime("%d.%m.%Y")
    d.text((W - M - d.textlength(ds, font=tf), 92), ds, font=tf, fill=MUTED)
    d.text((M, 230), title, font=_font("InterDisplay-Black.otf", 110), fill=FG)
    d.text((M, 360), subtitle, font=_font("InterDisplay-Bold.otf", 44), fill=ACC)
    y = 480
    hf = _font("InterDisplay-SemiBold.otf", 38) if Path(__file__).parent.parent.joinpath("fonts/InterDisplay-SemiBold.otf").exists() \
        else _font("InterDisplay-Bold.otf", 38)
    for k, h in enumerate(headlines[:7], 1):
        lines = _wrap(d, h, hf, W - 2 * M - 70)[:2]
        if y + 50 * len(lines) > H - 140:
            break
        d.ellipse([M, y + 8, M + 40, y + 48], fill=ACC)
        nf = _font("InterDisplay-Bold.otf", 26)
        d.text((M + 20 - d.textlength(str(k), font=nf) / 2, y + 13), str(k), font=nf, fill=BG)
        for ln in lines:
            d.text((M + 70, y), ln, font=hf, fill=(225, 229, 235))
            y += 50
        y += 26
    d.text((M, H - 90), "Kaydırın →   @haberbno", font=_font("InterDisplay-Medium.otf", 30), fill=ACC)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, quality=92)
    return out


MUSIC = Path(__file__).resolve().parent.parent / "assets" / "music"


def question_label(text: str, out: Path) -> Path:
    """Kartın üstündeki boşlukta turkuaz soru etiketi (saydam 1080x1920 katman)."""
    im = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for size in (46, 42, 38, 34):
        f = _font("InterDisplay-Bold.otf", size)
        tw = d.textlength(text, font=f)
        if tw <= 880:
            break
    d.rounded_rectangle([(SW - tw) / 2 - 36, 190, (SW + tw) / 2 + 36, 278], radius=44, fill=ACC)
    d.text((SW / 2, 234), text, font=f, fill=BG, anchor="mm")
    im.save(out)
    return out


def reel(card_path: Path, out: Path, secs: float = 9.0, mood: str = "normal", question: str | None = None) -> Path:
    """Kartı 9:16 çerçevede yavaş yakınlaşmayla (Ken Burns) kısa videoya çevir.
    Müzik (OWNER 2026-12-29, sabit 4 parça, bno/music.py *_a seed 7): sondakika | iyi | kotu | normal; dosya yoksa sessiz.
    question: 2. saniyede kartın üstünde beliren soru (yorum çağrısı)."""
    frame = out.with_suffix(".frame.jpg")
    story(card_path, frame, breaking=mood == "sondakika")
    fps = 30
    n = int(secs * fps)
    vf = (f"scale=2160:-1,zoompan=z='min(1+0.0009*on,1.08)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
          f"d={n}:s={SW}x{SH}:fps={fps},format=yuv420p")
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ff = "ffmpeg"
    track = MUSIC / f"{mood if mood in ('sondakika', 'iyi', 'kotu') else 'normal'}.m4a"
    audio_in = ["-i", str(track)] if track.exists() else ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    extra, filt = [], ["-vf", vf]
    q = out.with_suffix(".q.png")
    if question:
        question_label(question, q)
        extra = ["-loop", "1", "-framerate", str(fps), "-i", str(q)]
        filt = ["-filter_complex", f"[0:v]{vf}[v0];[2:v]format=rgba,fade=t=in:st=2:d=0.5:alpha=1[q];[v0][q]overlay=0:0,format=yuv420p[v]",
                "-map", "[v]", "-map", "1:a"]
    subprocess.run([ff, "-loglevel", "error", "-y", "-loop", "1", "-i", str(frame),
                    *audio_in, *extra, *filt, "-t", str(secs),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-c:a", "aac", "-b:a", "128k", "-shortest",
                    "-movflags", "+faststart", str(out)], check=True)
    q.unlink(missing_ok=True)
    frame.unlink(missing_ok=True)
    return out
