"""Sound for the 'Real Life vs GTA 6' test (one 4 s gag at a time), synced to events_<gag>.json.

  python3 scene/make_audio_gta.py <events.json> <out.wav> [duration_s]
Everything is synthesised here (nothing to license): a soft 'real life' bed for 0-2 s, a punchy GTA beat for
2-4 s, and one-shot effects for every cue the scene wrote.
"""
import json
import sys
import wave

import numpy as np

SR = 44100
ev = json.load(open(sys.argv[1]))
DUR = float(sys.argv[3]) if len(sys.argv) > 3 else 4.0
SPLIT = float(sys.argv[4]) if len(sys.argv) > 4 else 2.0      # where the GTA half starts
N = int(SR * DUR)
out = np.zeros(N)
rng = np.random.default_rng(66)


def add(t0, sig, gain=1.0):
    i = int(t0 * SR)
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


def adsr(n, a=0.01, d=0.1, s=0.6, r=0.1):
    e = np.ones(n) * s
    na, nd, nr = int(a * SR), int(d * SR), int(r * SR)
    e[:na] = np.linspace(0, 1, max(1, na))[:len(e[:na])]
    e[na:na + nd] = np.linspace(1, s, max(1, nd))[:len(e[na:na + nd])]
    if nr:
        e[-nr:] *= np.linspace(1, 0, nr)
    return e


# ------------------------------------------------------------------ effects
def fx_step():
    n = int(0.08 * SR)
    return (0.6 * band(n, 80, 900) + 0.5 * tone(90, 0.08)) * env(n, 0.002, 0.025)


def fx_honk(dur=0.35, far=False):
    n = int(dur * SR)
    s = 0.5 * tone(420, dur, "square") + 0.5 * tone(530, dur, "square")
    s = s * adsr(n, 0.01, 0.05, 0.8, 0.06)
    if far:
        s = np.convolve(s, np.ones(40) / 40, mode="same")
    return s


def fx_car_pass(dur):
    n = int(dur * SR)
    t = tt(n)
    pitch = 110 * (1.25 - 0.5 * (t / dur))                  # doppler: high coming, low going
    ph = 2 * np.pi * np.cumsum(pitch) / SR
    eng = 0.6 * np.sign(np.sin(ph)) * 0.4 + 0.5 * np.sin(2 * ph)
    loud = np.exp(-((t - dur * 0.45) / (dur * 0.25)) ** 2)
    return (eng + 0.4 * band(n, 200, 3000)) * loud


def fx_sad():                                                # wah-wah trombone
    s = np.concatenate([tone(f, 0.18, "saw") * adsr(int(0.18 * SR), 0.02, 0.05, 0.7, 0.04) for f in (392, 370, 349)]
                       + [sweep(330, 300, 0.45, "saw") * adsr(int(0.45 * SR), 0.02, 0.1, 0.7, 0.15)])
    vib = 1 + 0.08 * np.sin(2 * np.pi * 6 * tt(len(s)))
    return np.convolve(s * vib, np.ones(12) / 12, mode="same") * 0.6


def fx_evil():                                               # low villain stab
    d = 0.6
    n = int(d * SR)
    s = sum(tone(f, d, "saw") for f in (55, 65.4, 77.8)) / 3
    return np.convolve(s, np.ones(30) / 30, mode="same") * adsr(n, 0.01, 0.2, 0.4, 0.25)


def fx_crack():
    n = int(0.05 * SR)
    return np.concatenate([band(n, 1500, 9000) * env(n, 0.0005, 0.008) for _ in range(3)])


def fx_brake(dur=0.4):
    n = int(dur * SR)
    return (0.6 * sweep(2600, 2200, dur) + 0.4 * band(n, 2000, 5000)) * adsr(n, 0.02, 0.05, 0.7, 0.1)


def fx_door():
    n = int(0.18 * SR)
    return band(n, 300, 2500) * env(n, 0.002, 0.04) + 0.6 * tone(120, 0.18) * env(n, 0.002, 0.05)


def fx_slam():
    n = int(0.3 * SR)
    return (band(n, 60, 1500) + tone(70, 0.3)) * env(n, 0.001, 0.06)


def fx_whoosh(dur=0.25, lo=300, hi=3500):
    n = int(dur * SR)
    t = tt(n)
    return band(n, lo, hi) * np.sin(np.pi * t / dur) ** 2


def fx_thud():
    n = int(0.35 * SR)
    return (tone(55, 0.35) + 0.6 * band(n, 40, 400)) * env(n, 0.001, 0.09)


def fx_dizzy():                                              # cartoon tweeting birds
    s = np.zeros(int(0.9 * SR))
    for k in range(6):
        b = sweep(2400, 3400, 0.07) * env(int(0.07 * SR), 0.005, 0.03)
        i = int(k * 0.14 * SR)
        s[i:i + len(b)] += b
    return s * 0.5


def fx_rev(dur=0.45):
    n = int(dur * SR)
    f = np.concatenate([np.geomspace(60, 160, n // 2), np.geomspace(160, 90, n - n // 2)])
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sign(np.sin(ph)) * 0.5 + 0.5 * np.sin(2 * ph) + 0.3 * band(n, 100, 1200)) * adsr(n, 0.02, 0.1, 0.8, 0.12)


def fx_screech(dur):
    n = int(dur * SR)
    return (0.6 * sweep(1900, 1500, dur) + 0.5 * band(n, 1500, 4500)) * adsr(n, 0.01, 0.05, 0.8, 0.12)


def fx_engine(dur):
    n = int(dur * SR)
    f = np.geomspace(90, 220, n)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sign(np.sin(ph)) * 0.4 + 0.5 * np.sin(2 * ph) + 0.25 * band(n, 100, 1500)) * adsr(n, 0.05, 0.1, 0.8, 0.2)


def fx_beep():
    return tone(1700, 0.09) * adsr(int(0.09 * SR), 0.003, 0.01, 0.9, 0.01)


def fx_cash():                                               # till "ka-ching"
    a = band(int(0.05 * SR), 2000, 8000) * env(int(0.05 * SR), 0.001, 0.01)
    b = (tone(2093, 0.5) + 0.6 * tone(3136, 0.5) + 0.3 * tone(4186, 0.5)) * env(int(0.5 * SR), 0.002, 0.15)
    return np.concatenate([a, np.zeros(int(0.05 * SR)), b]) * 0.6


def fx_ding():
    n = int(0.6 * SR)
    return (tone(1568, 0.6) + 0.5 * tone(2349, 0.6)) * env(n, 0.002, 0.25) * 0.6


def fx_cock():
    n = int(0.06 * SR)
    a = band(n, 800, 6000) * env(n, 0.001, 0.012)
    return np.concatenate([a, np.zeros(int(0.07 * SR)), a * 1.2])


def fx_sting():                                              # dramatic stab
    d = 0.7
    n = int(d * SR)
    s = sum(tone(f, d, "saw") for f in (146.8, 174.6, 207.7, 293.7)) / 4
    return np.convolve(s, np.ones(20) / 20, mode="same") * adsr(n, 0.005, 0.15, 0.5, 0.3)


def fx_alarm(dur):
    n = int(dur * SR)
    t = tt(n)
    f = np.where((t * 4) % 1 < 0.5, 880, 660)
    return np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.35


def fx_scream(dur=0.5):                                      # cartoon "aaah" falling
    n = int(dur * SR)
    f = np.geomspace(700, 380, n)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sign(np.sin(ph)) * 0.4 + np.sin(2 * ph) * 0.3
    vib = 1 + 0.1 * np.sin(2 * np.pi * 9 * tt(n))
    return np.convolve(s * vib, np.ones(18) / 18, mode="same") * adsr(n, 0.02, 0.05, 0.8, 0.1)


def fx_groan(dur=0.6):
    n = int(dur * SR)
    f = np.geomspace(170, 120, n)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.convolve(np.sign(np.sin(ph)), np.ones(60) / 60, mode="same") * adsr(n, 0.08, 0.1, 0.7, 0.2) * 0.6


def fx_tap():
    n = int(0.06 * SR)
    return (tone(900, 0.06) + band(n, 700, 3000)) * env(n, 0.001, 0.015) * 0.6


def fx_boing():
    d = 0.4
    n = int(d * SR)
    f = 220 + 160 * np.sin(2 * np.pi * 12 * tt(n)) * np.exp(-tt(n) * 6)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, 0.18)


def fx_sparkle():
    s = np.zeros(int(0.5 * SR))
    for k, f in enumerate((2637, 3136, 3951, 5274)):
        b = tone(f, 0.25) * env(int(0.25 * SR), 0.002, 0.08)
        i = int(k * 0.05 * SR)
        s[i:i + len(b)] += b
    return s * 0.4


def fx_yawn(dur=0.5):
    n = int(dur * SR)
    f = np.concatenate([np.geomspace(250, 330, n // 3), np.geomspace(330, 160, n - n // 3)])
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.convolve(np.sin(ph) + 0.3 * np.sign(np.sin(ph)), np.ones(30) / 30, mode="same") * adsr(n, 0.05, 0.1, 0.8, 0.15) * 0.6


def fx_snore(dur):
    n = int(dur * SR)
    t = tt(n)
    breath = np.clip(np.sin(2 * np.pi * t / 0.45), 0, 1)
    rasp = band(n, 60, 400) * (0.6 + 0.4 * np.sin(2 * np.pi * 35 * t))
    return rasp * breath * 0.6


def fx_sigh(dur=0.45):
    n = int(dur * SR)
    return band(n, 300, 2500) * np.sin(np.pi * tt(n) / dur) ** 2 * 0.35


def fx_crash():
    n = int(0.5 * SR)
    return (band(n, 1500, 9000) * env(n, 0.001, 0.15) + 0.5 * band(n, 100, 800) * env(n, 0.001, 0.08))


def fx_rattle(dur):
    n = int(dur * SR)
    t = tt(n)
    clicks = (np.sin(2 * np.pi * 14 * t) > 0.6).astype(float)
    return band(n, 1500, 6000) * clicks * 0.25 + 0.15 * band(n, 80, 300)


def fx_rumble(dur):
    n = int(dur * SR)
    return 0.35 * band(n, 40, 260)


# ------------------------------------------------------------------ music beds
def bed_real(t0, t1):
    """Soft, slightly melancholic plucks (real life)."""
    notes = [261.6, 329.6, 392.0, 329.6, 293.7, 349.2, 440.0, 349.2]
    step = 0.25
    k, t = 0, t0
    while t < t1:
        f = notes[k % len(notes)]
        n = int(0.4 * SR)
        add(t, (np.sin(2 * np.pi * f * tt(n)) + 0.3 * np.sin(4 * np.pi * f * tt(n))) * env(n, 0.003, 0.18), 0.10)
        t += step
        k += 1


def bed_gta(t0, t1):
    """Punchy trap-ish beat for the GTA half: 808 kick + bass, claps, rolling hats."""
    bpm = 140
    beat = 60 / bpm
    t, k = t0, 0
    while t < t1:
        if k % 4 in (0, 3):
            n = int(0.35 * SR)
            add(t, sweep(120, 45, 0.35) * env(n, 0.001, 0.22), 0.55)          # 808 kick / bass
        if k % 4 == 2:
            n = int(0.18 * SR)
            add(t, band(n, 900, 5000) * env(n, 0.001, 0.05), 0.35)           # clap
        for h in range(2):                                                    # hats
            n = int(0.04 * SR)
            add(t + h * beat / 2, band(n, 6000, 12000) * env(n, 0.0005, 0.01), 0.12)
        t += beat
        k += 1


def fx_siren(dur):
    n = int(dur * SR)
    t = tt(n)
    f = 700 + 260 * np.sign(np.sin(2 * np.pi * t / 0.7))                # two-tone wail, getting closer
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) + 0.25 * np.sin(2 * ph)) * np.minimum(1, t / max(dur, 1e-3) + 0.15) * 0.5


def fx_laugh():
    s = np.zeros(int(0.6 * SR))
    for k in range(4):                                                    # "ha-ha-ha-ha"
        d = 0.1
        n = int(d * SR)
        v = (np.sign(np.sin(2 * np.pi * (260 - 15 * k) * tt(n))) * 0.4 + band(n, 400, 2500) * 0.6) * np.sin(np.pi * tt(n) / d)
        i = int(k * 0.14 * SR)
        s[i:i + n] += v
    return np.convolve(s, np.ones(25) / 25, mode="same") * 0.7


def fx_angry():
    n = int(0.5 * SR)
    f = 140 + 30 * np.sin(2 * np.pi * 9 * tt(n))
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.convolve(np.sign(np.sin(ph)), np.ones(40) / 40, mode="same") * adsr(n, 0.02, 0.1, 0.8, 0.12) * 0.6


def fx_printer(dur):
    n = int(dur * SR)
    t = tt(n)
    return (0.5 * np.sign(np.sin(2 * np.pi * 52 * t)) * band(n, 800, 4000) + 0.3 * tone(320, dur)) * 0.35


def fx_gasp():
    n = int(0.25 * SR)
    return band(n, 900, 5000) * np.sin(np.pi * tt(n) / 0.25) ** 0.5 * env(n, 0.01, 0.2) * 0.8


def fx_paper():
    n = int(0.25 * SR)
    return band(n, 2000, 9000) * (0.5 + 0.5 * np.sin(2 * np.pi * 30 * tt(n))) * env(n, 0.005, 0.1) * 0.6


def fx_sting_sad():
    s = np.zeros(int(1.0 * SR))
    for k, f in enumerate((392.0, 369.99, 349.23, 329.63)):              # descending "wah wah wah waaah"
        d = 0.22 if k < 3 else 0.5
        n = int(d * SR)
        v = (np.sin(2 * np.pi * f * tt(n)) + 0.5 * np.sign(np.sin(2 * np.pi * f * tt(n)))) * adsr(n, 0.02, 0.05, 0.8, 0.08)
        i = int(k * 0.22 * SR)
        s[i:i + n] += v[: len(s) - i]
    return s * 0.5


bed_real(0.0, SPLIT)
bed_gta(SPLIT, DUR)

# ------------------------------------------------------------------ cues
for e in ev:
    n, t = e["name"], e["t"]
    t1 = e.get("t1", t + 0.3)
    if n == "step":
        add(t, fx_step(), 0.45)
    elif n in ("honk_far",):
        add(t, fx_honk(0.3, far=True), 0.18)
    elif n == "honk":
        add(t, fx_honk(0.25), 0.35)
    elif n == "car_pass":
        add(t, fx_car_pass(t1 - t + 0.4), 0.55)
    elif n == "sad":
        add(t, fx_sad(), 0.5)
    elif n == "evil":
        add(t, fx_evil(), 0.55)
    elif n == "crack" or n == "bone":
        add(t, fx_crack(), 0.6)
    elif n == "brake":
        add(t, fx_brake(), 0.35)
    elif n == "door":
        add(t, fx_door(), 0.6)
    elif n == "door_slam":
        add(t, fx_slam(), 0.7)
    elif n in ("yank", "whoosh_fall"):
        add(t, fx_whoosh(0.3 if n == "yank" else 0.4, 250, 3000), 0.6)
    elif n in ("thud", "thump", "land"):
        add(t, fx_thud(), 0.9 if n == "thud" else 0.6)
    elif n == "dizzy":
        add(t, fx_dizzy(), 0.5)
    elif n == "rev":
        add(t, fx_rev(), 0.55)
    elif n == "screech":
        add(t, fx_screech(t1 - t), 0.4)
    elif n == "engine":
        add(t, fx_engine(t1 - t), 0.4)
    elif n == "beep":
        add(t, fx_beep(), 0.35)
    elif n == "cash":
        add(t, fx_cash(), 0.7)
    elif n == "ding":
        add(t, fx_ding(), 0.5)
    elif n == "gun_cock":
        add(t, fx_cock(), 0.8)
    elif n == "sting":
        add(t, fx_sting(), 0.5)
    elif n == "alarm":
        add(t, fx_alarm(t1 - t), 0.3)
    elif n == "scream":
        add(t, fx_scream(), 0.5)
    elif n == "groan":
        add(t, fx_groan(), 0.5)
    elif n == "crutch":
        add(t, fx_tap(), 0.6)
    elif n == "boing":
        add(t, fx_boing(), 0.6)
    elif n == "cool":
        add(t, fx_sparkle(), 0.6)
    elif n == "brush":
        add(t, fx_whoosh(0.12, 1500, 6000), 0.35)
    elif n == "yawn":
        add(t, fx_yawn(), 0.6)
    elif n == "snore":
        add(t, fx_snore(t1 - t), 0.6)
    elif n == "sigh":
        add(t, fx_sigh(), 0.6)
    elif n == "crash":
        add(t, fx_crash(), 0.5)
    elif n == "cart":
        add(t, fx_rattle(t1 - t), 0.5)
    elif n == "traffic_amb":
        add(t, fx_rumble(t1 - t), 0.5)
    elif n == "curb":
        add(t, fx_thud(), 0.5)
    elif n == "wobble":
        add(t, fx_whoosh(0.35, 200, 1200), 0.3)
    elif n == "siren":
        add(t, fx_siren(t1 - t), 0.45)
    elif n == "laugh":
        add(t, fx_laugh(), 0.55)
    elif n == "angry":
        add(t, fx_angry(), 0.55)
    elif n == "stomp":
        add(t, fx_thud(), 0.45)
    elif n == "printer":
        add(t, fx_printer(t1 - t), 0.5)
    elif n == "gasp":
        add(t, fx_gasp(), 0.6)
    elif n == "paper":
        add(t, fx_paper(), 0.5)
    elif n == "sting_sad":
        add(t, fx_sting_sad(), 0.6)
    elif n == "honk_long":
        add(t, fx_honk(t1 - t), 0.4)
    elif n == "hum":
        pass                                                   # the music bed covers it

peak = np.max(np.abs(out)) + 1e-9
mix = np.tanh(out / peak * 1.4) * 0.9                          # glue + safe level
pcm = (mix * 32767).astype(np.int16)
with wave.open(sys.argv[2], "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("wrote", sys.argv[2], round(DUR, 2), "s,", len(ev), "cues")
