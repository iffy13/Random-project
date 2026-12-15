"""Sound v2 for the 'Real Life vs GTA 6' test, in the style of the buyer's references: character voice reactions on
every expression change, real-sounding foley, a soft melodic bed, and swoosh + boom transitions.

  python3 scene/make_audio_gta2.py <events.json> <faces.json|-> <out.wav> [duration_s] [split_s]

Everything is synthesised here (nothing sampled, nothing to license). Voices are made by additive synthesis
through vowel formants: little wordless cartoon reactions ("hmm?", "aww", "ooh!", "heh heh", "grr", "AAH!").
"""
import json
import sys
import wave

import numpy as np

SR = 44100
ev = json.load(open(sys.argv[1]))
faces = json.load(open(sys.argv[2])) if sys.argv[2] != "-" else {"hero": [], "npc": []}
OUTP = sys.argv[3]
DUR = float(sys.argv[4]) if len(sys.argv) > 4 else 9.0
SPLIT = float(sys.argv[5]) if len(sys.argv) > 5 else 4.5
N = int(SR * DUR)
bus = {k: np.zeros(N) for k in ("music", "fx", "voice")}
rng = np.random.default_rng(66)


def add(t0, sig, gain=1.0, b="fx"):
    out = bus[b]
    i = int(round(t0 * SR))
    if i >= N or len(sig) == 0:
        return
    if i < 0:
        sig = sig[-i:]
        i = 0
    j = min(N, i + len(sig))
    out[i:j] += gain * sig[: j - i]


def tt(n):
    return np.arange(n) / SR


def env(n, a=0.004, d=0.1, sustain=0.0):
    t = tt(n)
    return np.minimum(1, t / max(a, 1e-4)) * (sustain + (1 - sustain) * np.exp(-t / max(d, 1e-4)))


def adsr(n, a=0.01, d=0.1, s=0.6, r=0.1):
    e = np.ones(n) * s
    na, nd, nr = int(a * SR), int(d * SR), int(r * SR)
    e[:na] = np.linspace(0, 1, max(1, na))[:len(e[:na])]
    e[na:na + nd] = np.linspace(1, s, max(1, nd))[:len(e[na:na + nd])]
    if nr:
        e[-nr:] *= np.linspace(1, 0, min(nr, n))
    return e


def band(n, lo, hi):
    x = rng.standard_normal(n)
    f = np.fft.rfft(x)
    fr = np.fft.rfftfreq(n, 1 / SR)
    f[(fr < lo) | (fr > hi)] = 0
    y = np.fft.irfft(f, n)
    return y / (np.max(np.abs(y)) + 1e-9)


def sweep(f0, f1, dur, shape="sine"):
    n = int(SR * dur)
    f = np.geomspace(max(f0, 1), max(f1, 1), n)
    ph = 2 * np.pi * np.cumsum(f) / SR
    if shape == "saw":
        return 2 * ((ph / (2 * np.pi)) % 1) - 1
    if shape == "square":
        return np.sign(np.sin(ph))
    return np.sin(ph)


def tone(freq, dur, shape="sine"):
    return sweep(freq, freq, dur, shape)


def modal(freqs, decays, amps, dur):
    """Struck object: a few damped partials (wood, metal, glass)."""
    n = int(dur * SR)
    t = tt(n)
    return sum(a * np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) * np.exp(-t / d) for f, d, a in zip(freqs, decays, amps))


def lp(x, k):
    return np.convolve(x, np.ones(k) / k, mode="same")


# ================================================================== voices
VOW = {  # formant centre (Hz), bandwidth (Hz), gain
    "a": ((800, 80, 1.0), (1200, 90, 0.6), (2500, 120, 0.25)),
    "o": ((500, 70, 1.0), (850, 80, 0.55), (2400, 120, 0.15)),
    "u": ((330, 60, 1.0), (800, 80, 0.3), (2300, 120, 0.08)),
    "e": ((480, 70, 1.0), (1900, 100, 0.5), (2600, 120, 0.3)),
    "i": ((300, 60, 1.0), (2300, 100, 0.45), (3000, 140, 0.3)),
    "uh": ((620, 80, 1.0), (1150, 90, 0.5), (2400, 120, 0.2)),
    "er": ((500, 80, 1.0), (1350, 90, 0.55), (1700, 100, 0.4)),
    "m": ((250, 60, 1.0), (1000, 150, 0.08), (2200, 200, 0.03)),
}


def _vowel_curve(spec, n):
    """spec: list of (u 0..1, vowel); returns per-sample formant tracks (3 x (F, B, G))."""
    us = np.linspace(0, 1, n)
    out = []
    for k in range(3):
        F = np.interp(us, [u for u, _ in spec], [VOW[v][k][0] for _, v in spec])
        B = np.interp(us, [u for u, _ in spec], [VOW[v][k][1] for _, v in spec])
        G = np.interp(us, [u for u, _ in spec], [VOW[v][k][2] for _, v in spec])
        out.append((F, B, G))
    return out


def voice(dur, f0, vowels, amp=None, scale=1.25, breath=0.08, vib=0.025, rough=0.0, h_attack=0.0):
    """Additive cartoon voice. f0: list of (u, Hz) pitch points; vowels: list of (u, vowel)."""
    n = int(dur * SR)
    t = tt(n)
    us = np.linspace(0, 1, n)
    F0 = np.interp(us, [u for u, _ in f0], [h for _, h in f0])
    F0 = F0 * (1 + vib * np.sin(2 * np.pi * 5.5 * t)) * (1 + 0.006 * lp(rng.standard_normal(n), 400) * 10)
    if rough:
        F0 = F0 * (1 + rough * np.sign(np.sin(2 * np.pi * 32 * t)))            # growl / creak
    ph = 2 * np.pi * np.cumsum(F0) / SR
    trk = _vowel_curve(vowels, n)
    s = np.zeros(n)
    for k in range(1, 40):
        fk = k * F0
        if np.all(fk > 5000):
            break
        a = np.zeros(n)
        for F, B, G in trk:
            Fs = F * scale
            a += G / (1 + ((fk - Fs) / (B * scale * 0.7)) ** 2)
        a *= (fk < 5000) / k ** 0.3
        s += a * np.sin(k * ph)
    s = s / (np.max(np.abs(s)) + 1e-9)
    if amp is None:
        amp = [(0, 0), (0.08, 1), (0.8, 0.9), (1, 0)]
    A = np.interp(us, [u for u, _ in amp], [a for _, a in amp])
    out = s * A + breath * band(n, 1500, 6000) * A
    if h_attack:
        m = int(h_attack * SR)
        out[:m] += band(m, 900, 5000) * np.linspace(0.6, 0, m)
    return out


def V(kind, who="hero"):
    """Library of wordless reactions. who sets the pitch/size of the voice."""
    P = {"hero": (1.0, 1.25), "man": (0.62, 1.0), "woman": (0.9, 1.15)}[who]
    p, sc = P

    def v(dur, f0, vw, **kw):
        return voice(dur, [(u, h * p) for u, h in f0], vw, scale=sc, **kw)

    if kind == "hmm":                                   # curious "hmm?"
        return v(0.42, [(0, 230), (0.6, 225), (1, 330)], [(0, "m"), (1, "m")], breath=0.02)
    if kind == "mmhm":                                  # polite "mm-hm"
        a = v(0.16, [(0, 250), (1, 240)], [(0, "m"), (1, "m")], breath=0.02)
        b = v(0.22, [(0, 300), (1, 230)], [(0, "m"), (1, "m")], breath=0.02)
        return np.concatenate([a, np.zeros(int(0.05 * SR)), b])
    if kind == "aww":                                   # sad "awww"
        return v(0.75, [(0, 400), (0.3, 380), (1, 250)], [(0, "a"), (0.6, "o"), (1, "o")], vib=0.04)
    if kind == "ooh":                                   # hopeful "ooh!"
        return v(0.38, [(0, 300), (0.5, 470), (1, 420)], [(0, "u"), (1, "o")])
    if kind == "yay":
        return v(0.45, [(0, 330), (0.6, 520), (1, 480)], [(0, "i"), (0.35, "e"), (1, "a")], h_attack=0.0)
    if kind == "hehe":                                  # sly "heh heh"
        a = v(0.11, [(0, 260), (1, 230)], [(0, "e"), (1, "e")], h_attack=0.04, breath=0.15)
        return np.concatenate([a, np.zeros(int(0.06 * SR)), a * 0.9])
    if kind == "haha":                                  # big laugh
        parts = []
        for k in range(4):
            parts += [v(0.11, [(0, 320 - 18 * k), (1, 290 - 18 * k)], [(0, "a"), (1, "a")], h_attack=0.035, breath=0.2),
                      np.zeros(int(0.045 * SR))]
        return np.concatenate(parts)
    if kind == "yeah":                                  # cool "yeahh~"
        return v(0.5, [(0, 240), (0.4, 300), (1, 220)], [(0, "i"), (0.3, "e"), (1, "a")], vib=0.03)
    if kind == "huh":                                   # surprised "huh?!"
        return v(0.3, [(0, 280), (1, 460)], [(0, "uh"), (1, "uh")], h_attack=0.05)
    if kind == "wha":
        return v(0.33, [(0, 260), (1, 500)], [(0, "u"), (0.3, "a"), (1, "a")])
    if kind == "aah":                                   # scream
        s = v(0.7, [(0, 520), (0.2, 640), (1, 420)], [(0, "a"), (1, "a")], vib=0.06, breath=0.25)
        return s
    if kind == "ow":
        return v(0.32, [(0, 520), (1, 330)], [(0, "a"), (1, "u")], vib=0.05)
    if kind == "ugh":
        return v(0.35, [(0, 170), (1, 140)], [(0, "uh"), (1, "uh")], rough=0.05, breath=0.12)
    if kind == "oof":
        return v(0.22, [(0, 260), (1, 170)], [(0, "u"), (1, "uh")], h_attack=0.03, breath=0.2)
    if kind == "grr":
        return v(0.5, [(0, 150), (1, 140)], [(0, "er"), (1, "er")], rough=0.12, breath=0.1)
    if kind == "hey":                                   # angry "HEY!"
        return v(0.35, [(0, 300), (0.3, 380), (1, 300)], [(0, "e"), (0.6, "e"), (1, "i")], h_attack=0.05, vib=0.04)
    if kind == "hmph":
        return v(0.2, [(0, 260), (1, 190)], [(0, "m"), (1, "m")], breath=0.1)
    if kind == "eek":
        return v(0.28, [(0, 700), (1, 820)], [(0, "i"), (1, "i")], vib=0.05)
    if kind == "uhh":                                   # dazed, wobbly
        n = int(0.7 * SR)
        s = v(0.7, [(0, 220), (1, 180)], [(0, "uh"), (1, "o")], vib=0.09)
        return s
    if kind == "oh":
        return v(0.3, [(0, 380), (1, 300)], [(0, "o"), (1, "o")])
    if kind == "gasp":                                  # sharp inhale
        n = int(0.28 * SR)
        return band(n, 900, 5000) * np.sin(np.pi * tt(n) / 0.28) ** 0.5 * env(n, 0.01, 0.2)
    if kind == "sigh":
        n = int(0.6 * SR)
        return band(n, 300, 2500) * np.sin(np.pi * tt(n) / 0.6) ** 2 * 0.6 + 0.4 * v(0.6, [(0, 200), (1, 150)], [(0, "a"), (1, "uh")], amp=[(0, 0), (0.2, 0.4), (1, 0)], breath=0.5)
    if kind == "yawn":
        return v(0.8, [(0, 260), (0.3, 330), (1, 160)], [(0, "a"), (0.6, "o"), (1, "uh")], vib=0.05, breath=0.2)
    if kind == "snore":
        n = int(0.5 * SR)
        return band(n, 60, 400) * (0.6 + 0.4 * np.sin(2 * np.pi * 35 * tt(n))) * np.sin(np.pi * tt(n) / 0.5) ** 2
    if kind == "wee":                                   # whistle-y "wheee" on the backflip
        return v(0.6, [(0, 380), (1, 620)], [(0, "u"), (0.3, "i"), (1, "i")], vib=0.03)
    raise KeyError(kind)


# ================================================================== foley
def fx_step(seed):
    r = np.random.default_rng(seed)
    n = int(0.11 * SR)
    heel = (0.7 * band(n, 70, 600) + 0.5 * np.sin(2 * np.pi * r.uniform(80, 110) * tt(n))) * env(n, 0.001, 0.02)
    m = int(0.06 * SR)
    toe = band(m, 1200, 6000) * env(m, 0.001, 0.012) * 0.35
    s = heel.copy()
    k = int(r.uniform(0.035, 0.05) * SR)
    s[k:k + m] += toe[: n - k]
    return s


def fx_door():                                      # latch click + metal body thunk
    c = band(int(0.03 * SR), 2500, 8000) * env(int(0.03 * SR), 0.0005, 0.006)
    body = modal((140, 310, 690, 1330), (0.09, 0.06, 0.04, 0.02), (1, 0.6, 0.35, 0.2), 0.35) + 0.4 * band(int(0.35 * SR), 80, 900) * env(int(0.35 * SR), 0.001, 0.05)
    out = body.copy()
    out[: len(c)] += c
    return out


def fx_slam():
    s = modal((90, 220, 480, 1150, 2300), (0.16, 0.1, 0.07, 0.05, 0.03), (1, 0.7, 0.5, 0.3, 0.15), 0.6)
    s += 0.8 * band(len(s), 50, 1200) * env(len(s), 0.0005, 0.05)
    rat = band(len(s), 2000, 6000) * (np.sin(2 * np.pi * 24 * tt(len(s))) > 0.3) * env(len(s), 0.01, 0.12) * 0.3
    return s + rat


def fx_thud():
    n = int(0.5 * SR)
    t = tt(n)
    sub = np.sin(2 * np.pi * np.cumsum(np.geomspace(90, 45, n)) / SR) * env(n, 0.001, 0.12)
    return sub + 0.6 * band(n, 60, 700) * env(n, 0.001, 0.05) + 0.25 * band(n, 1500, 5000) * env(n, 0.001, 0.015)


def fx_boom():                                      # GTA punch: deep sub drop "bwoom"
    n = int(0.9 * SR)
    f = np.geomspace(140, 38, n)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, 0.35)
    return np.tanh(2.2 * s) + 0.4 * band(n, 40, 300) * env(n, 0.001, 0.08)


def fx_bwomp():                                     # sad pitch-drop for real-life fails
    n = int(0.6 * SR)
    f = np.geomspace(300, 90, n)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return lp(np.sign(np.sin(ph)) * 0.5 + np.sin(ph), 18) * adsr(n, 0.01, 0.1, 0.8, 0.2) * 0.7


def fx_swoosh(dur=0.32, up=True):
    n = int(dur * SR)
    t = tt(n)
    x = rng.standard_normal(n)
    out = np.zeros(n)
    w = 512
    lo, hi = (300, 6000) if up else (6000, 300)
    for i in range(0, n - w, w // 2):                   # moving band-pass
        u = i / n
        fc = lo * (hi / lo) ** u
        seg = np.fft.rfft(x[i:i + w] * np.hanning(w))
        fr = np.fft.rfftfreq(w, 1 / SR)
        seg *= np.exp(-((np.log(fr + 1) - np.log(fc)) ** 2) / 0.25)
        out[i:i + w] += np.fft.irfft(seg, w)
    return out / (np.max(np.abs(out)) + 1e-9) * np.sin(np.pi * t / dur) ** 1.5


def fx_whoosh_soft(dur=0.25):
    n = int(dur * SR)
    return band(n, 300, 3000) * np.sin(np.pi * tt(n) / dur) ** 2


def fx_pop():
    n = int(0.06 * SR)
    return np.sin(2 * np.pi * np.cumsum(np.geomspace(900, 300, n)) / SR) * env(n, 0.001, 0.02)


def fx_slide_whistle(dur, up=False):
    n = int(dur * SR)
    f = np.geomspace(1400, 380, n) if not up else np.geomspace(380, 1400, n)
    f = f * (1 + 0.02 * np.sin(2 * np.pi * 7 * tt(n)))
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.15 * band(n, 2000, 6000)) * adsr(n, 0.03, 0.05, 0.9, 0.06) * 0.6


def fx_honk(dur=0.3, far=False):
    n = int(dur * SR)
    t = tt(n)
    s = sum(np.sign(np.sin(2 * np.pi * f * t)) * a for f, a in ((415, 0.5), (523, 0.5), (830, 0.15)))
    s = lp(s, 6) * adsr(n, 0.008, 0.04, 0.85, 0.05)
    return lp(s, 40) if far else s


def fx_engine(dur, f0=55, f1=130):
    n = int(dur * SR)
    f = np.geomspace(f0, f1, n)
    ph = 2 * np.pi * np.cumsum(f) / SR
    pulses = np.maximum(0, np.sin(ph)) ** 8                     # cylinder firing pulses
    body = lp(pulses, 8) + 0.35 * np.sin(2 * ph) + 0.25 * band(n, 80, 1200) * (0.6 + 0.4 * pulses)
    return body * adsr(n, 0.04, 0.1, 0.85, 0.15)


def fx_rev():
    n = int(0.55 * SR)
    a = fx_engine(0.25, 60, 170)
    b = fx_engine(0.30, 170, 95)
    return np.concatenate([a, b])


def fx_screech(dur):
    n = int(dur * SR)
    t = tt(n)
    f = 1750 + 180 * np.sin(2 * np.pi * 9 * t) + rng.uniform(-30, 30)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.6 + 0.6 * band(n, 1500, 5000)
    return s * adsr(n, 0.01, 0.05, 0.85, 0.12)


def fx_car_pass(dur):
    n = int(dur * SR)
    t = tt(n)
    pitch = 75 * (1.3 - 0.6 * (t / dur))
    ph = 2 * np.pi * np.cumsum(pitch) / SR
    eng = lp(np.maximum(0, np.sin(ph)) ** 6, 6) + 0.4 * np.sin(2 * ph)
    loud = np.exp(-((t - dur * 0.45) / (dur * 0.28)) ** 2)
    return (eng + 0.5 * band(n, 200, 4000)) * loud


def fx_brake():
    n = int(0.45 * SR)
    return (0.5 * sweep(2700, 2300, 0.45) + 0.5 * band(n, 2000, 5000)) * adsr(n, 0.02, 0.05, 0.7, 0.12)


def fx_crash():                                     # metal + glass
    s = modal((210, 520, 1180, 2460, 3900, 5200), (0.2, 0.15, 0.1, 0.08, 0.06, 0.05), (1, 0.8, 0.6, 0.5, 0.4, 0.3), 0.8)
    n = len(s)
    return s * 0.6 + band(n, 2500, 10000) * env(n, 0.001, 0.12) + 0.6 * band(n, 50, 600) * env(n, 0.001, 0.06)


def fx_cash():                                      # drawer + ka-ching bell
    d = band(int(0.12 * SR), 400, 3000) * env(int(0.12 * SR), 0.002, 0.05) * 0.5
    bell = modal((2093, 2637, 3136, 5274), (0.16, 0.13, 0.1, 0.06), (1, 0.7, 0.6, 0.3), 0.8) * 0.6
    out = np.zeros(int(0.9 * SR))
    out[: len(d)] += d
    out[int(0.08 * SR): int(0.08 * SR) + len(bell)] += bell[: len(out) - int(0.08 * SR)]
    return out


def fx_money_flutter(dur):
    n = int(dur * SR)
    flaps = (np.sin(2 * np.pi * 18 * tt(n)) > 0.2) * band(n, 1500, 7000)
    return flaps * 0.4 * adsr(n, 0.02, 0.1, 0.8, 0.1)


def fx_beep():
    return tone(1800, 0.08) * adsr(int(0.08 * SR), 0.002, 0.01, 0.9, 0.01)


def fx_ding():
    return modal((1568, 3136, 4700), (0.3, 0.15, 0.08), (1, 0.4, 0.15), 0.9) * 0.7


def fx_cock():
    a = band(int(0.04 * SR), 1500, 8000) * env(int(0.04 * SR), 0.0005, 0.008)
    b = modal((1800, 3200, 4500), (0.03, 0.02, 0.015), (1, 0.6, 0.4), 0.1)
    return np.concatenate([a, np.zeros(int(0.07 * SR)), b, np.zeros(int(0.02 * SR)), a])


def fx_sting():                                     # tense GTA stab
    d = 0.7
    n = int(d * SR)
    s = sum(tone(f, d, "saw") for f in (73.4, 87.3, 110.0, 146.8)) / 4
    return lp(s, 20) * adsr(n, 0.005, 0.15, 0.5, 0.3) + 0.5 * fx_boom()[:n]


def fx_evil():
    d = 0.6
    n = int(d * SR)
    s = sum(tone(f, d, "saw") for f in (55, 65.4, 77.8)) / 3
    return lp(s, 30) * adsr(n, 0.01, 0.2, 0.4, 0.25)


def fx_crack():
    out = np.zeros(int(0.25 * SR))
    for k, ofs in enumerate((0.0, 0.05, 0.08)):
        m = int(0.03 * SR)
        i = int(ofs * SR)
        out[i:i + m] += band(m, 1500, 9000) * env(m, 0.0005, 0.006)
    return out


def fx_bone():
    return fx_crack() * 1.2 + 0.4 * modal((900, 1700), (0.02, 0.015), (1, 0.5), 0.25)


def fx_dizzy():
    s = np.zeros(int(1.0 * SR))
    for k in range(7):
        b = sweep(2600, 3600, 0.07) * env(int(0.07 * SR), 0.005, 0.03)
        i = int(k * 0.13 * SR)
        s[i:i + len(b)] += b * (1 if k % 2 else 0.7)
    return s * 0.5


def fx_alarm(dur):
    n = int(dur * SR)
    t = tt(n)
    f = 950 + 350 * (np.sin(2 * np.pi * 4.2 * t) > 0)
    return lp(np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)), 6) * 0.5


def fx_siren(dur):
    n = int(dur * SR)
    t = tt(n)
    f = 650 + 280 * (0.5 + 0.5 * np.sin(2 * np.pi * t / 1.4))          # wail, getting closer
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) + 0.3 * np.sin(2 * ph)) * np.minimum(1, 0.2 + t / max(dur, 1e-3)) * 0.5


def fx_crutch():
    return modal((620, 1450, 2900), (0.06, 0.04, 0.02), (1, 0.6, 0.3), 0.25) + 0.3 * band(int(0.25 * SR), 300, 2000) * env(int(0.25 * SR), 0.001, 0.02)


def fx_clatter():                                   # crutches hitting the floor
    out = np.zeros(int(0.6 * SR))
    for k, ofs in enumerate((0.0, 0.09, 0.15, 0.26)):
        c = fx_crutch() * (1 - 0.18 * k)
        i = int(ofs * SR)
        out[i:i + len(c)] += c[: len(out) - i]
    return out


def fx_boing():
    d = 0.45
    n = int(d * SR)
    f = 200 + 170 * np.sin(2 * np.pi * 11 * tt(n)) * np.exp(-tt(n) * 5)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, 0.2)


def fx_sparkle():
    s = np.zeros(int(0.6 * SR))
    for k, f in enumerate((2637, 3136, 3951, 5274, 6272)):
        b = modal((f,), (0.12,), (1,), 0.3)
        i = int(k * 0.045 * SR)
        s[i:i + len(b)] += b
    return s * 0.4


def fx_brush():
    n = int(0.14 * SR)
    return band(n, 2000, 7000) * np.sin(np.pi * tt(n) / 0.14) ** 2 * 0.6


def fx_printer(dur):
    n = int(dur * SR)
    t = tt(n)
    return (0.5 * (np.sin(2 * np.pi * 48 * t) > 0) * band(n, 1000, 5000) + 0.3 * np.sin(2 * np.pi * 330 * t)) * 0.4


def fx_paper():
    n = int(0.3 * SR)
    return band(n, 2000, 9000) * (0.5 + 0.5 * np.sin(2 * np.pi * 28 * tt(n))) * env(n, 0.005, 0.12)


def fx_sad_sting():
    out = np.zeros(int(1.1 * SR))
    for k, f in enumerate((392.0, 369.99, 349.23, 329.63)):
        d = 0.24 if k < 3 else 0.55
        n = int(d * SR)
        x = sweep(f, f * (0.94 if k == 3 else 1), d, "saw")
        x = lp(x * (1 + 0.1 * np.sin(2 * np.pi * 6 * tt(n))), 14) * adsr(n, 0.02, 0.05, 0.8, 0.08)
        i = int(k * 0.24 * SR)
        out[i:i + n] += x[: len(out) - i]
    return out * 0.6


def fx_rumble(dur):
    n = int(dur * SR)
    return 0.35 * band(n, 40, 260) + 0.08 * band(n, 300, 1500)


def fx_cart(dur):
    n = int(dur * SR)
    clicks = (np.sin(2 * np.pi * 13 * tt(n)) > 0.7).astype(float)
    return band(n, 1500, 6000) * clicks * 0.25 + 0.15 * band(n, 80, 300)


# ================================================================== music
def bed_real(t0, t1):
    """Soft bells over a warm pad (like the references' calm bed)."""
    chords = [(261.6, 329.6, 392.0), (220.0, 261.6, 329.6), (174.6, 220.0, 261.6), (196.0, 246.9, 293.7)]
    mel = [784, 659, 698, 659, 587, 523, 587, 659]
    t, k = t0, 0
    while t < t1:
        c = chords[(k // 4) % 4]
        d = min(1.0, t1 - t)
        n = int(d * SR)
        pad = sum(np.sin(2 * np.pi * f * tt(n)) + 0.3 * np.sin(4 * np.pi * f * tt(n)) for f in c) / 3
        add(t, pad * adsr(n, 0.15, 0.2, 0.8, 0.25), 0.05, "music")
        for j in range(4):
            tb = t + j * 0.25
            if tb >= t1:
                break
            f = mel[(k + j) % len(mel)]
            add(tb, modal((f, 2 * f, 3.01 * f), (0.35, 0.15, 0.08), (1, 0.25, 0.1), 0.5), 0.07, "music")
        t += 1.0
        k += 4


def bed_gta(t0, t1):
    bpm = 140
    beat = 60 / bpm
    t, k = t0, 0
    while t < t1:
        if k % 4 in (0, 3):
            n = int(0.4 * SR)
            add(t, np.tanh(2 * sweep(110, 42, 0.4)) * env(n, 0.001, 0.25), 0.5, "music")
        if k % 4 == 2:
            n = int(0.18 * SR)
            add(t, band(n, 900, 5000) * env(n, 0.001, 0.05), 0.32, "music")
        for h in range(2):
            n = int(0.04 * SR)
            add(t + h * beat / 2, band(n, 6000, 12000) * env(n, 0.0005, 0.01), 0.1, "music")
        if k % 8 == 0:                                  # dark synth stab
            d = beat * 2
            n = int(d * SR)
            s = sum(tone(f, d, "saw") for f in (110.0, 130.8, 164.8)) / 3
            add(t, lp(s, 25) * adsr(n, 0.01, 0.2, 0.3, 0.2), 0.12, "music")
        t += beat
        k += 1


bed_real(0.0, SPLIT)
bed_gta(SPLIT, DUR)
# the switch into GTA: rising swoosh into a deep boom
add(SPLIT - 0.3, fx_swoosh(0.32, up=True), 0.5)
add(SPLIT, fx_boom(), 0.7)

# ================================================================== cues
VOICE_EVENTS = {"scream": "aah", "groan": "ugh", "laugh": "haha", "angry": "hey", "gasp": "gasp", "sigh": "sigh",
                "yawn": "yawn"}
voice_times = []
for e in ev:
    n, t = e["name"], e["t"]
    t1 = e.get("t1", t + 0.3)
    gta = t >= SPLIT
    if n in VOICE_EVENTS:
        who = "man" if n in ("laugh", "angry") else "hero"
        add(t, V(VOICE_EVENTS[n], who), 0.55, "voice")
        voice_times.append(t)
    elif n == "snore":
        k = t
        while k < t1 - 0.2:
            add(k, V("snore"), 0.5, "voice")
            k += 0.55
    elif n == "step":
        add(t, fx_step(int(t * 1000)), 0.5)
    elif n == "honk_far":
        add(t, fx_honk(0.3, far=True), 0.2)
    elif n == "honk":
        add(t, fx_honk(0.25), 0.4)
    elif n == "honk_long":
        add(t, fx_honk(t1 - t), 0.4)
    elif n == "car_pass":
        add(t, fx_car_pass(t1 - t + 0.4), 0.55)
    elif n == "sad":
        add(t, fx_sad_sting() if not gta else fx_bwomp(), 0.5)
    elif n in ("sting_sad",):
        add(t, fx_sad_sting(), 0.55)
        add(t, fx_bwomp(), 0.35)
    elif n == "evil":
        add(t, fx_evil(), 0.5)
    elif n == "crack":
        add(t, fx_bone(), 0.6)
    elif n == "brake":
        add(t, fx_brake(), 0.35)
    elif n == "door":
        add(t, fx_door(), 0.7)
    elif n == "door_slam":
        add(t, fx_slam(), 0.7)
    elif n == "yank":
        add(t, fx_swoosh(0.25), 0.5)
        add(t + 0.02, V("wha", "man"), 0.45, "voice")
    elif n == "whoosh_fall":
        add(t, fx_slide_whistle(0.45), 0.35)
        add(t, fx_whoosh_soft(0.4), 0.4)
    elif n in ("thud", "thump", "land", "curb", "stomp"):
        g = {"thud": 0.9, "thump": 0.6, "land": 0.6, "curb": 0.5, "stomp": 0.45}[n]
        add(t, fx_thud(), g)
        if n == "thud" and gta:
            add(t, fx_boom(), 0.45)
    elif n == "dizzy":
        add(t, fx_dizzy(), 0.5)
    elif n == "rev":
        add(t, fx_rev(), 0.55)
    elif n == "screech":
        add(t, fx_screech(t1 - t), 0.35)
    elif n == "engine":
        add(t, fx_engine(t1 - t), 0.45)
    elif n == "beep":
        add(t, fx_beep(), 0.3)
    elif n == "cash":
        add(t, fx_cash(), 0.6)
        if t1 - t > 0.2:
            add(t, fx_money_flutter(t1 - t), 0.45)
    elif n == "ding":
        add(t, fx_ding(), 0.4)
    elif n == "gun_cock":
        add(t, fx_cock(), 0.8)
    elif n == "sting":
        add(t, fx_sting(), 0.55)
    elif n == "alarm":
        add(t, fx_alarm(t1 - t), 0.11)
    elif n == "siren":
        add(t, fx_siren(t1 - t), 0.4)
    elif n == "crutch":
        add(t, fx_clatter() if t > 3.8 and t < SPLIT else fx_crutch(), 0.6)
    elif n == "boing":
        add(t, fx_boing(), 0.6)
    elif n == "cool":
        add(t, fx_sparkle(), 0.6)
    elif n == "brush":
        add(t, fx_brush(), 0.4)
    elif n == "crash":
        add(t, fx_crash(), 0.45)
    elif n == "cart":
        add(t, fx_cart(t1 - t), 0.45)
    elif n == "traffic_amb":
        add(t, fx_rumble(t1 - t), 0.45)
        k = t + 0.6
        while k < t1:
            add(k, fx_honk(0.22, far=True), 0.08)
            k += 1.3
    elif n == "wobble":
        add(t, fx_whoosh_soft(0.35), 0.3)
    elif n == "printer":
        add(t, fx_printer(t1 - t), 0.5)
    elif n == "paper":
        add(t, fx_paper(), 0.5)
    elif n == "laugh":
        pass

# ---------------------------------------------- a voice reaction on every expression change (skip blinks/repeats)
HERO_V = {"worried": "hmm", "sad": "aww", "smile": "ooh", "scream": "aah", "pain": "ow", "smirk": "hehe",
          "cool": "yeah", "angry": "grr", "deadpan": "hmph", "closed": None, "sleepy": None}
NPC_V = {"shock": ("huh", "wha"), "scared": ("eek", "eek"), "dazed": ("uhh", "uhh"), "angry": ("hey", "grr"),
         "smile": (None, None)}
WHO = {"driver": "man", "cashier": "man", "nurse": "woman"}
prev = None
last_t = -9
for t, face in faces["hero"]:
    if face.startswith("blink"):
        continue
    if face == prev:
        continue
    prev = face
    if t < 0.05 or abs(t - SPLIT) < 0.05 and face == "smirk" and False:
        continue
    kind = HERO_V.get(face)
    if not kind or t - last_t < 0.35 or any(abs(t - vt) < 0.35 for vt in voice_times):
        continue
    if face == "scream" and any(abs(t - e["t"]) < 0.4 and e["name"] == "scream" for e in ev):
        continue
    add(t + 0.02, V(kind, "hero"), 0.5, "voice")
    add(t, fx_pop(), 0.12)
    voice_times.append(t)
    last_t = t
seen = {}
for t, who, face in faces["npc"]:
    if seen.get(who) == face:
        continue
    seen[who] = face
    if t < 0.05:
        continue
    k = NPC_V.get(face, (None, None))[0 if who != "driver" or face != "angry" else 1]
    if not k or any(abs(t - vt) < 0.3 for vt in voice_times):
        continue
    add(t + 0.03, V(k, WHO.get(who, "man")), 0.45, "voice")
    voice_times.append(t)

# ================================================================== mix
mus = bus["music"]
vo = bus["voice"]
fx = bus["fx"]
venv = np.convolve(np.abs(vo) + 0.5 * np.abs(fx), np.ones(4410) / 4410, mode="same")
duck = 1 - 0.45 * np.clip(venv / (np.max(venv) + 1e-9) * 3, 0, 1)    # music dips under voices and hits
mix = mus * duck + fx + 1.15 * vo
peak = np.max(np.abs(mix)) + 1e-9
mix = np.tanh(mix / peak * 1.5) * 0.92
fade = int(0.01 * SR)
mix[:fade] *= np.linspace(0, 1, fade)
mix[-fade:] *= np.linspace(1, 0, fade)
pcm = (mix * 32767).astype(np.int16)
with wave.open(OUTP, "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("wrote", OUTP, round(DUR, 2), "s,", len(ev), "cues,", len(voice_times), "voice lines")
