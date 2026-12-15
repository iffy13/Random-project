"""Sound v3: ONE signature melody running under the whole video (never restarts between situations), with
expression stings and foley on top. No character voices, no heavy bass.

  python3 scene/make_audio_gta3.py <work_dir> <out.wav> [per_gag_s] [split_s]
    reads <work_dir>/<gag>/events_<gag>.json and faces_<gag>.json for taxi shop roof traffic (in that order)

The melody ("IFFY theme") is original: F major, 96 bpm. Marimba hook + plucked bass + soft pad + snaps/shaker.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sfxlib as L
from sfxlib import SR, add, band, env, adsr, tt, lp, modal

WORK, OUTP = sys.argv[1], sys.argv[2]
SEG = float(sys.argv[3]) if len(sys.argv) > 3 else 9.0
SPLIT = float(sys.argv[4]) if len(sys.argv) > 4 else 4.5
GAGS = ["taxi", "shop", "roof", "traffic"]
TOTAL = SEG * len(GAGS)
L.setup(TOTAL)
rng = np.random.default_rng(7)


def hz(note):
    names = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8,
             "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}
    p, o = note[:-1], int(note[-1])
    return 440.0 * 2 ** ((names[p] + 12 * (o + 1) - 69) / 12)


# ------------------------------------------------------------------ instruments
def marimba(f, d=0.6, vel=1.0):
    n = int(d * SR)
    t = tt(n)
    s = (np.sin(2 * np.pi * f * t) * np.exp(-t / 0.28) + 0.35 * np.sin(2 * np.pi * 3.93 * f * t) * np.exp(-t / 0.05)
         + 0.12 * np.sin(2 * np.pi * 9.2 * f * t) * np.exp(-t / 0.015))
    s[: int(0.002 * SR)] *= np.linspace(0, 1, int(0.002 * SR))
    return s * vel


def pluck(f, d=0.8, bright=0.5, vel=1.0):
    """Karplus-Strong string (bass / pizzicato / guitar)."""
    n = int(d * SR)
    p = max(2, int(SR / f))
    buf = rng.uniform(-1, 1, p)
    buf = lp(buf, max(1, int((1 - bright) * 6) + 1))
    out = np.zeros(n)
    for i in range(n):
        out[i] = buf[i % p]
        buf[i % p] = 0.996 * 0.5 * (buf[i % p] + buf[(i + 1) % p])
    return out / (np.max(np.abs(out)) + 1e-9) * vel


def pad(freqs, d):
    n = int(d * SR)
    t = tt(n)
    s = sum(np.sin(2 * np.pi * f * t + 0.3 * np.sin(2 * np.pi * 0.3 * t)) + 0.25 * np.sin(2 * np.pi * 2 * f * t)
            for f in freqs) / len(freqs)
    return s * adsr(n, 0.4, 0.3, 0.8, 0.5)


def snap():
    n = int(0.08 * SR)
    return band(n, 1200, 6000) * env(n, 0.0008, 0.018) + 0.3 * band(n, 400, 1200) * env(n, 0.0008, 0.01)


def shaker():
    n = int(0.06 * SR)
    return band(n, 5000, 10000) * np.sin(np.pi * tt(n) / 0.06) ** 2


def bell(f, d=1.0, vel=1.0):
    return modal((f, 2.76 * f, 5.4 * f), (0.5, 0.18, 0.07), (1, 0.35, 0.12), d) * vel


def brass(f, d, vel=1.0):
    n = int(d * SR)
    t = tt(n)
    ph = 2 * np.pi * f * t * (1 + 0.004 * np.sin(2 * np.pi * 5 * t))
    s = sum(np.sin(k * ph) / k ** 0.9 for k in range(1, 12))
    bright = np.minimum(1, t / 0.05)
    return lp(s, 4) * adsr(n, 0.03, 0.08, 0.8, 0.08) * vel * bright


# ------------------------------------------------------------------ the signature theme (continuous)
BPM = 96
BEAT = 60 / BPM
BAR = 4 * BEAT
CHORDS = [("F3", "A3", "C4"), ("D3", "F3", "A3"), ("Bb2", "D3", "F3"), ("C3", "E3", "G3")]
BASS = ["F2", "D2", "Bb1", "C2"]
# hook: 2 bars call + 2 bars answer, 8th-note grid (None = rest); second pass varies the ending
HOOK_A = ["C5", None, "A4", "C5", "D5", None, "C5", None, "A4", None, "F4", "G4", "A4", None, None, None]
HOOK_B = ["C5", None, "A4", "C5", "D5", None, "F5", None, "E5", None, "D5", "C5", "D5", None, None, None]
HOOK_C = ["A4", None, "G4", "F4", "D4", None, "F4", None, "G4", None, None, "A4", "C5", None, None, None]
HOOK_D = ["A4", None, "G4", "F4", "D4", None, "C4", None, "F4", None, None, None, None, None, None, None]
PHRASE = HOOK_A + HOOK_C + HOOK_B + HOOK_D      # 8 bars


def theme(total):
    t, bar = 0.0, 0
    while t < total:
        k = bar % 4
        add(t, pad([hz(n) for n in CHORDS[k]], BAR + 0.3), 0.06, "music")
        for b in range(4):                                         # bass: root on 1, fifth-ish on 3, bounce
            bt = t + b * BEAT
            if b in (0, 2):
                f = hz(BASS[k]) * (1 if b == 0 else 1.5)
                add(bt, pluck(f, 0.5, 0.35), 0.17, "music")
            if b in (1, 3):
                add(bt, snap(), 0.10, "music")
            add(bt + BEAT / 2, shaker(), 0.035, "music")
            add(bt, shaker(), 0.02, "music")
        for i in range(8):                                         # marimba hook (8ths)
            note = PHRASE[(bar % 8) * 8 + i]
            if note:
                add(t + i * BEAT / 2, marimba(hz(note), 0.7), 0.16, "music")
                add(t + i * BEAT / 2 + 0.006, marimba(hz(note) * 2, 0.3), 0.025, "music")   # sparkle double
        if bar % 8 == 7:                                           # bell tag that closes each phrase
            add(t + 3 * BEAT, bell(hz("F5")), 0.06, "music")
        t += BAR
        bar += 1


theme(TOTAL)


# ------------------------------------------------------------------ expression stings (musical, no voices)
def st_worried():          # "hm?" two plucks rising a minor 2nd, question mark
    return np.concatenate([pluck(hz("E5"), 0.12, 0.8), pluck(hz("F5"), 0.35, 0.8)])


def st_sad():              # short wah-wah trombone fall
    out = np.zeros(int(1.0 * SR))
    for k, (n_, d) in enumerate((("Bb3", 0.2), ("A3", 0.2), ("Ab3", 0.55))):
        f = hz(n_)
        s = brass(f, d, 1.0)
        if k == 2:
            n = len(s)
            f2 = f * np.geomspace(1, 0.94, n) * (1 + 0.012 * np.sin(2 * np.pi * 6 * tt(n)))
            s = lp(np.sign(np.sin(2 * np.pi * np.cumsum(f2) / SR)) * 0.4 + np.sin(2 * np.pi * np.cumsum(f2) / SR), 10) * adsr(n, 0.03, 0.1, 0.8, 0.2)
        i = int(sum((0.2, 0.2)[:k]) * SR)
        out[i:i + len(s)] += s[: len(out) - i]
    return out * 0.6


def st_happy():            # bright rising chime arpeggio
    out = np.zeros(int(0.8 * SR))
    for k, n_ in enumerate(("F5", "A5", "C6", "F6")):
        b = bell(hz(n_), 0.5)
        i = int(k * 0.06 * SR)
        out[i:i + len(b)] += b[: len(out) - i]
    return out * 0.5


def st_shock():            # "DUN!" hit: stab chord + snare crack + quick whoosh before
    n = int(0.6 * SR)
    stab = sum(brass(hz(x), 0.6) for x in ("C4", "Gb4", "C5")) / 3
    crack = band(n, 1500, 7000) * env(n, 0.0005, 0.03)
    return stab * 0.8 + 0.5 * crack


def st_pain():             # bonk: woodblock + low knock
    a = modal((900, 2200, 3700), (0.05, 0.03, 0.02), (1, 0.5, 0.3), 0.3)
    b = modal((180, 410), (0.08, 0.05), (1, 0.5), 0.3)
    return a * 0.7 + b * 0.6


def st_smirk():            # sneaky pizzicato descent
    out = np.zeros(int(0.7 * SR))
    for k, n_ in enumerate(("D4", "C#4", "C4")):
        p = pluck(hz(n_), 0.25, 0.9)
        i = int(k * 0.13 * SR)
        out[i:i + len(p)] += p[: len(out) - i]
    return out * 0.7


def st_cool():             # sparkle + smooth chord
    s = L.fx_sparkle()
    c = sum(pluck(hz(x), 0.7, 0.7) for x in ("F4", "A4", "C5", "E5")) / 3
    out = np.zeros(max(len(s), len(c)))
    out[: len(s)] += s
    out[: len(c)] += c * 0.6
    return out


def st_angry():            # low brass growl stab
    n = int(0.5 * SR)
    s = sum(brass(hz(x), 0.5) for x in ("D3", "Ab3")) / 2
    return s * (1 + 0.3 * np.sign(np.sin(2 * np.pi * 28 * tt(n)))) * 0.7


def st_deadpan():          # dry single plunk
    return pluck(hz("C4"), 0.25, 0.3) * 0.7


def st_sleepy():           # soft falling xylophone
    out = np.zeros(int(0.9 * SR))
    for k, n_ in enumerate(("C6", "A5", "F5", "C5")):
        m = marimba(hz(n_), 0.4) * (1 - 0.15 * k)
        i = int(k * 0.15 * SR)
        out[i:i + len(m)] += m[: len(out) - i]
    return out * 0.6


def st_scream():           # rising slide-whistle + shock hit
    w = L.fx_slide_whistle(0.35, up=True)
    h = st_shock()
    out = np.zeros(len(w) + len(h))
    out[: len(w)] += w * 0.7
    out[int(0.25 * SR): int(0.25 * SR) + len(h)] += h
    return out


def st_bliss():            # harp gliss up
    out = np.zeros(int(0.8 * SR))
    for k, n_ in enumerate(("F4", "G4", "A4", "C5", "D5", "F5", "G5")):
        p = pluck(hz(n_), 0.4, 0.9)
        i = int(k * 0.035 * SR)
        out[i:i + len(p)] += p[: len(out) - i]
    return out * 0.45


def st_npc_shock():        # quick "!" rising whistle
    return L.fx_slide_whistle(0.18, up=True) * 0.8


def st_scared():           # tremolo strings
    n = int(0.6 * SR)
    s = sum(brass(hz(x), 0.6) for x in ("E4", "F4")) / 2
    return s * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 14 * tt(n)))) * 0.5


HERO_ST = {"worried": st_worried, "sad": st_sad, "smile": st_happy, "scream": st_scream, "pain": st_pain,
           "smirk": st_smirk, "cool": st_cool, "angry": st_angry, "deadpan": st_deadpan, "sleepy": st_sleepy,
           "closed": st_bliss}
NPC_ST = {"shock": st_npc_shock, "scared": st_scared, "dazed": L.fx_dizzy, "angry": st_angry}

# ------------------------------------------------------------------ foley (no voices, no sub booms)
FOLEY = {
    "step": lambda e: (L.fx_step(int(e["t"] * 1000)), 0.42),
    "honk_far": lambda e: (L.fx_honk(0.3, far=True), 0.16),
    "honk": lambda e: (L.fx_honk(0.25), 0.3),
    "honk_long": lambda e: (L.fx_honk(e["t1"] - e["t"]), 0.3),
    "car_pass": lambda e: (lp(L.fx_car_pass(e["t1"] - e["t"] + 0.4), 3), 0.4),
    "brake": lambda e: (L.fx_brake(), 0.25),
    "door": lambda e: (L.fx_door(), 0.55),
    "door_slam": lambda e: (L.fx_slam(), 0.55),
    "yank": lambda e: (L.fx_swoosh(0.25), 0.4),
    "whoosh_fall": lambda e: (L.fx_slide_whistle(0.45), 0.3),
    "thud": lambda e: (L.fx_thud(), 0.55),
    "thump": lambda e: (L.fx_thud(), 0.4),
    "land": lambda e: (L.fx_thud(), 0.4),
    "curb": lambda e: (L.fx_thud(), 0.35),
    "stomp": lambda e: (L.fx_thud(), 0.3),
    "dizzy": lambda e: (L.fx_dizzy(), 0.4),
    "rev": lambda e: (L.fx_rev(), 0.4),
    "screech": lambda e: (L.fx_screech(e["t1"] - e["t"]), 0.25),
    "engine": lambda e: (L.fx_engine(e["t1"] - e["t"]), 0.3),
    "beep": lambda e: (L.fx_beep(), 0.22),
    "cash": lambda e: (L.fx_cash(), 0.45),
    "ding": lambda e: (L.fx_ding(), 0.3),
    "gun_cock": lambda e: (L.fx_cock(), 0.65),
    "alarm": lambda e: (L.fx_alarm(e["t1"] - e["t"]), 0.07),
    "siren": lambda e: (L.fx_siren(e["t1"] - e["t"]), 0.22),
    "crutch": lambda e: (L.fx_crutch(), 0.5),
    "boing": lambda e: (L.fx_boing(), 0.5),
    "cool": lambda e: (L.fx_sparkle(), 0.4),
    "brush": lambda e: (L.fx_brush(), 0.35),
    "crash": lambda e: (L.fx_crash(), 0.35),
    "cart": lambda e: (L.fx_cart(e["t1"] - e["t"]), 0.35),
    "wobble": lambda e: (L.fx_whoosh_soft(0.35), 0.25),
    "printer": lambda e: (L.fx_printer(e["t1"] - e["t"]), 0.35),
    "paper": lambda e: (L.fx_paper(), 0.4),
    "crack": lambda e: (L.fx_bone(), 0.5),
    "sting_sad": lambda e: (st_sad(), 0.55),
    "evil": lambda e: (st_smirk(), 0.5),
    "sting": lambda e: (st_shock(), 0.45),
    "traffic_amb": lambda e: (lp(L.fx_rumble(e["t1"] - e["t"]), 6) * 0.5, 0.3),
    "gasp": lambda e: (st_npc_shock(), 0.4),
    "laugh": lambda e: (st_smirk(), 0.45),
    "angry": lambda e: (st_angry(), 0.45),
    "sad": lambda e: (st_sad(), 0.5),
}

stings = 0
for gi, gag in enumerate(GAGS):
    off = gi * SEG
    D = os.path.join(WORK, gag)
    events = json.load(open(os.path.join(D, f"events_{gag}.json")))
    fp = os.path.join(D, f"faces_{gag}.json")
    faces = json.load(open(fp)) if os.path.exists(fp) else {"hero": [], "npc": []}
    taken = []
    for e in events:
        e.setdefault("t1", e["t"] + 0.3)
        if e["name"] in FOLEY:
            sig, g = FOLEY[e["name"]](e)
            add(off + e["t"], sig, g, "fx")
            if e["name"] in ("sad", "sting_sad", "sting", "evil", "laugh", "angry", "gasp"):
                taken.append(e["t"])
    # switch into GTA: a light swoosh + record-scratch style flick (no sub boom)
    add(off + SPLIT - 0.28, L.fx_swoosh(0.3, up=True), 0.35, "fx")
    add(off + SPLIT, st_shock(), 0.3, "fx")
    taken.append(SPLIT)
    prev, last = None, -9
    for t, face in faces["hero"]:
        if face.startswith("blink") or face == prev:
            continue
        prev = face
        if t < 0.05 or t - last < 0.4 or any(abs(t - x) < 0.35 for x in taken):
            continue
        fn = HERO_ST.get(face)
        if fn:
            add(off + t, fn(), 0.5, "fx")
            stings += 1
            last = t
            taken.append(t)
    seen = {}
    for t, who, face in faces["npc"]:
        if seen.get(who) == face:
            continue
        seen[who] = face
        if t < 0.05 or any(abs(t - x) < 0.3 for x in taken):
            continue
        fn = NPC_ST.get(face)
        if fn:
            add(off + t, fn(), 0.4, "fx")
            stings += 1
            taken.append(t)

# ------------------------------------------------------------------ mix: melody always audible, effects on top
mus, fx = L.bus["music"], L.bus["fx"]
mus = mus / (np.max(np.abs(mus)) + 1e-9)
fx = fx / (np.max(np.abs(fx)) + 1e-9)
fenv = np.convolve(np.abs(fx), np.ones(2205) / 2205, mode="same")
duck = 1 - 0.3 * np.clip(fenv / (np.max(fenv) + 1e-9) * 3, 0, 1)
# gentle high-pass on everything (no rumble): subtract a long moving average
def hp(x, k=900):
    return x - np.convolve(x, np.ones(k) / k, mode="same")
mix = hp(0.55 * mus * duck + 0.75 * fx)
mix = np.tanh(mix / (np.max(np.abs(mix)) + 1e-9) * 1.4) * 0.9
f = int(0.3 * SR)
mix[-f:] *= np.linspace(1, 0, f)
pcm = (mix * 32767).astype(np.int16)
import wave
with wave.open(OUTP, "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("wrote", OUTP, TOTAL, "s |", stings, "expression stings")

# the signature theme on its own (for the brand / other videos)
th = hp(mus)
th = np.tanh(th / (np.max(np.abs(th)) + 1e-9) * 1.2) * 0.9
th[-f:] *= np.linspace(1, 0, f)
with wave.open(OUTP.replace(".wav", "_theme.wav"), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((th * 32767).astype(np.int16).tobytes())
