"""Haber Reels'leri için prosedürel müzik (numpy, telifsiz, ücretsiz). Her tip × her haber kendi tohumuyla farklı çalar.

python3 -m bno.music <stil> <seed> <out.wav> [sn]
stiller: sondakika_a/b · normal_a/b · iyi_a/b · kotu_a/b
"""
from __future__ import annotations

import sys
import wave

import numpy as np

SR = 44100


def _t(d):
    return np.arange(int(d * SR)) / SR


def env(n, a=0.005, r=0.3, hold=0.0):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.where(t < hold, 1, np.exp(-(t - hold) / r))


def mtof(m):
    return 440 * 2 ** ((m - 69) / 12)


def saw(f, d, nh=12):
    t = _t(d)
    return sum(((-1) ** (k + 1)) * np.sin(2 * np.pi * k * f * t) / k for k in range(1, nh + 1)) * 0.6


def piano(f, d=1.6):
    t = _t(d); n = len(t)
    s = sum(a * np.sin(2 * np.pi * k * f * t) * np.exp(-t * (1.5 + k)) for k, a in ((1, 1), (2, .45), (3, .25), (4, .12)))
    return s * env(n, 0.002, 1.2)


def pluck(f, d=0.6):
    t = _t(d); n = len(t)
    return (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 12)) * env(n, 0.002, 0.18)


def bell(f, d=2.0):
    t = _t(d); n = len(t)
    return np.sin(2 * np.pi * f * t + 2.2 * np.exp(-t * 2.5) * np.sin(2 * np.pi * 3.5 * f * t)) * env(n, 0.002, 0.9)


def kick(d=0.35):
    t = _t(d); fr = 48 + 110 * np.exp(-t * 35)
    return np.sin(2 * np.pi * np.cumsum(fr) / SR) * env(len(t), 0.001, 0.14)


def noise_hit(seed, d=0.06, r=0.02, hp=True):
    x = np.random.default_rng(seed).normal(0, 1, int(d * SR))
    if hp:
        x = np.diff(x, prepend=0)
    return x * env(len(x), 0.0005, r)


def pad(freqs, d, rng, bright=0.3):
    t = _t(d); s = np.zeros(len(t))
    for f in freqs:
        for det in (-0.2, 0.0, 0.2):
            ph = rng.uniform(0, 6)
            s += np.sin(2 * np.pi * (f + det) * t + ph) + bright * np.sin(2 * np.pi * 2 * (f + det) * t + ph)
    n = len(t); a = int(0.8 * SR)
    s[:a] *= np.linspace(0, 1, a); s[-a:] *= np.linspace(1, 0, a)
    return s / (len(freqs) * 3)


def lowpass(x, k=0.08):
    y = np.zeros_like(x); acc = 0.0
    for i in range(0, len(x), 1):
        acc += k * (x[i] - acc); y[i] = acc
    return y


def add(buf, x, at, g=1.0):
    i = int(at * SR)
    if i >= len(buf) or i < 0:
        return
    x = x[: len(buf) - i]; buf[i:i + len(x)] += g * x


def build(style, seed, sec=10.0):
    rng = np.random.default_rng(seed)
    out = np.zeros(int(sec * SR))
    tr = int(rng.integers(-2, 3))     # haber başına küçük ton kayması
    if style == "sondakika_a":        # saat tıkırtısı + alçak drone + yükselen darbe
        bpm, root = 126, 50 + tr; b = 60 / bpm
        add(out, pad([mtof(root - 12), mtof(root - 5)], sec, rng, 0.6), 0, 0.5)
        for k in range(int(sec / (b / 4))):
            add(out, noise_hit(k, 0.04, 0.012), k * b / 4, 0.10 if k % 4 else 0.22)
        for k in range(int(sec / b)):
            add(out, kick(), k * b, 0.55 if k % 2 == 0 else 0.0)
        motif = [0, 3, 7, 3] if rng.random() < .5 else [0, 7, 3, 10]
        for bar in range(int(sec / (4 * b)) + 1):
            for j, m in enumerate(motif):
                add(out, saw(mtof(root + 12 + m), b * 0.45) * env(int(b * .45 * SR), 0.005, 0.12), bar * 4 * b + j * b, 0.22)
        add(out, saw(mtof(root), 1.2) * np.linspace(0, 1, int(1.2 * SR)) ** 2, 0, 0.25)
    elif style == "sondakika_b":      # nabız gibi bas ostinatosu + iki notalı ikaz
        bpm, root = 140, 45 + tr; b = 60 / bpm
        for k in range(int(sec / (b / 2))):
            m = root + (0 if (k // 8) % 2 == 0 else -2)
            add(out, np.tanh(2 * saw(mtof(m), b / 2 * 0.9, 6)) * env(int(b / 2 * .9 * SR), 0.003, 0.08), k * b / 2, 0.35)
        for k in range(int(sec / b)):
            add(out, kick(), k * b, 0.6)
            add(out, noise_hit(100 + k, 0.12, 0.05), k * b + b / 2, 0.12)
        for bar in range(int(sec / (8 * b)) + 1):
            for j, m in enumerate((24, 19)):
                add(out, saw(mtof(root + m), b * 1.6) * env(int(b * 1.6 * SR), 0.02, 0.5), bar * 8 * b + j * 2 * b, 0.13)
    elif style == "normal_a":         # nötr haber altlığı: yumuşak arpej + hafif vuruş
        bpm, root = 100, 60 + tr; b = 60 / bpm
        prog = [[0, 4, 7, 11], [9, 12, 16, 19], [5, 9, 12, 16], [7, 11, 14, 17]]
        for bar in range(int(sec / (4 * b)) + 1):
            ch = prog[bar % 4]
            add(out, pad([mtof(root + c - 12) for c in ch[:3]], 4 * b + .8, rng, 0.2), bar * 4 * b, 0.35)
            order = rng.permutation(8)
            for k in range(8):
                add(out, pluck(mtof(root + ch[order[k] % 4] + (12 if k % 3 == 2 else 0))), bar * 4 * b + k * b / 2, 0.28)
            for k in range(4):
                add(out, kick(), bar * 4 * b + k * b, 0.35 if k % 2 == 0 else 0)
                add(out, noise_hit(bar * 9 + k, 0.03, 0.01), bar * 4 * b + k * b + b / 2, 0.08)
    elif style == "normal_b":         # minimal piyano + tik
        bpm, root = 88, 57 + tr; b = 60 / bpm
        prog = [[0, 7, 12, 16], [-3, 4, 9, 12], [5, 9, 12, 17], [7, 11, 14, 19]]
        for bar in range(int(sec / (4 * b)) + 1):
            ch = prog[bar % 4]
            add(out, piano(mtof(root + ch[0] - 12), 3), bar * 4 * b, 0.35)
            for k, c in enumerate(ch[1:] + [ch[2]]):
                add(out, piano(mtof(root + c), 1.6), bar * 4 * b + k * b, 0.25)
            for k in range(8):
                add(out, noise_hit(bar * 20 + k, 0.025, 0.008), bar * 4 * b + k * b / 2, 0.06)
    elif style == "iyi_a":            # parlak majör pluck + el çırpma
        bpm, root = 116, 64 + tr; b = 60 / bpm
        prog = [[0, 4, 7], [7, 11, 14], [9, 12, 16], [5, 9, 12]]
        for bar in range(int(sec / (4 * b)) + 1):
            ch = prog[bar % 4]
            for k in range(8):
                if k in (0, 3, 4, 6) or rng.random() < .4:
                    add(out, pluck(mtof(root + ch[k % 3] + (12 if k > 4 else 0)), 0.5), bar * 4 * b + k * b / 2, 0.3)
            add(out, pluck(mtof(root + ch[0] - 24), 0.9), bar * 4 * b, 0.4)
            add(out, pluck(mtof(root + ch[0] - 24), 0.9), bar * 4 * b + 2.5 * b, 0.3)
            for k in range(4):
                add(out, kick(), bar * 4 * b + k * b, 0.4 if k % 2 == 0 else 0)
                if k % 2:
                    add(out, noise_hit(bar * 7 + k, 0.15, 0.06, hp=False), bar * 4 * b + k * b, 0.18)
    elif style == "iyi_b":            # sıcak, umutlu piyano akorları + çan
        bpm, root = 84, 60 + tr; b = 60 / bpm
        prog = [[0, 4, 7, 11], [5, 9, 12, 16], [9, 12, 16, 19], [7, 11, 14, 17]]
        for bar in range(int(sec / (4 * b)) + 1):
            ch = prog[bar % 4]
            add(out, pad([mtof(root + c) for c in ch[:3]], 4 * b + .8, rng, 0.15), bar * 4 * b, 0.25)
            for c in ch:
                add(out, piano(mtof(root + c), 2.5), bar * 4 * b + rng.uniform(0, .03), 0.18)
            add(out, piano(mtof(root + ch[1] + 12), 1.4), bar * 4 * b + 2 * b, 0.18)
            add(out, bell(mtof(root + ch[2] + 24)), bar * 4 * b + 3 * b, 0.10)
    elif style == "kotu_a":           # ağır, minör yaylı pad + seyrek piyano
        bpm, root = 64, 50 + tr; b = 60 / bpm
        prog = [[0, 3, 7], [-4, 0, 3], [-7, -3, 0], [-5, -1, 2]]
        for bar in range(int(sec / (4 * b)) + 1):
            ch = prog[bar % 4]
            add(out, pad([mtof(root + c) for c in ch], 4 * b + 1, rng, 0.45), bar * 4 * b, 0.45)
            add(out, piano(mtof(root + 12 + ch[2]), 3), bar * 4 * b + b, 0.20)
            add(out, piano(mtof(root + 12 + ch[1]), 3), bar * 4 * b + 2.5 * b, 0.16)
    elif style == "kotu_b":           # karanlık ambiyans + kalp atışı gibi alçak nabız
        root = 41 + tr
        add(out, pad([mtof(root), mtof(root + 7), mtof(root + 15)], sec, rng, 0.25), 0, 0.6)
        beat = 60 / 62
        for k in range(int(sec / beat)):
            add(out, kick(0.3), k * beat, 0.35); add(out, kick(0.3), k * beat + 0.22, 0.2)
        for k in range(3):
            add(out, bell(mtof(root + 31 + [0, 3, -2][k]), 3), 1.5 + k * 3, 0.05)
    else:
        raise ValueError(style)
    f = int(0.3 * SR); out[:f] *= np.linspace(0, 1, f)
    f = int(1.5 * SR); out[-f:] *= np.linspace(1, 0, f)
    return out / (np.abs(out).max() + 1e-9) * 0.85


def write(x, path):
    st = np.stack([x, np.roll(x, 220)], 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())


if __name__ == "__main__":
    style, seed, path = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    write(build(style, seed, float(sys.argv[4]) if len(sys.argv) > 4 else 10.0), path)
