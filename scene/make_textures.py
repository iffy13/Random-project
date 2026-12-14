"""Generate the small textures the hero needs (face, shirt print). Run: python3 scene/make_textures.py"""
import os
from PIL import Image, ImageDraw, ImageOps

OUT = os.path.join(os.path.dirname(__file__), "assets")
os.makedirs(OUT, exist_ok=True)
S = 4  # supersample for clean edges


def save(img, name, size):
    img.resize(size, Image.LANCZOS).save(os.path.join(OUT, name))


def face_smile():
    W = H = 512
    im = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # classic Roblox smile: two oval eyes + curved smile line
    for cx in (0.34, 0.66):
        x, y = cx * W * S, 0.46 * H * S
        d.ellipse([x - 0.035 * W * S, y - 0.085 * H * S, x + 0.035 * W * S, y + 0.085 * H * S], fill=(15, 15, 15, 255))
    box = [0.27 * W * S, 0.34 * H * S, 0.73 * W * S, 0.80 * H * S]
    d.arc(box, 25, 155, fill=(15, 15, 15, 255), width=int(0.028 * W * S))
    save(im, "face_smile.png", (W, H))


def face_scream():
    W = H = 512
    im = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # wide open eyes, brows up, big open mouth
    for cx in (0.34, 0.66):
        x, y = cx * W * S, 0.42 * H * S
        d.ellipse([x - 0.05 * W * S, y - 0.11 * H * S, x + 0.05 * W * S, y + 0.11 * H * S], fill=(15, 15, 15, 255))
        d.line([x - 0.07 * W * S, y - 0.17 * H * S, x + 0.07 * W * S, y - 0.2 * H * S], fill=(15, 15, 15, 255), width=int(0.02 * W * S))
    d.ellipse([0.36 * W * S, 0.58 * H * S, 0.64 * W * S, 0.88 * H * S], fill=(25, 10, 10, 255))
    d.ellipse([0.42 * W * S, 0.74 * H * S, 0.58 * W * S, 0.87 * H * S], fill=(180, 60, 70, 255))
    save(im, "face_scream.png", (W, H))


def _hero_face(name, painter):
    """Copy of the hero's own diffuse map with the face square repainted (same layout as the smile)."""
    src = os.path.join(OUT, "hero", "diffuse.png")
    im = Image.open(src).convert("RGB")
    X0, Y0, N = 895, 0, 128  # face square in the 1024x512 map
    k = 8
    sq = Image.new("RGB", (N * k, N * k), (229, 228, 223))
    painter(ImageDraw.Draw(sq), k)
    im.paste(sq.resize((N, N), Image.LANCZOS), (X0, Y0))
    # the GLB embeds this atlas flipped vertically relative to the PNG in the Sketchfab zip
    ImageOps.flip(im).save(os.path.join(OUT, "hero", f"diffuse_{name}.png"))


INK = (14, 14, 14)


def _scream(d, k):
    for cx in (53, 73):
        d.ellipse([(cx - 5.5) * k, 29 * k, (cx + 5.5) * k, 53 * k], fill=INK)
        d.ellipse([(cx - 2.2) * k, 36 * k, (cx + 2.2) * k, 43 * k], fill=(240, 240, 238))
    d.line([(46 * k, 22 * k), (60 * k, 26 * k)], fill=INK, width=3 * k)
    d.line([(66 * k, 26 * k), (80 * k, 22 * k)], fill=INK, width=3 * k)
    d.ellipse([52 * k, 66 * k, 76 * k, 104 * k], fill=(35, 12, 14))
    d.ellipse([55 * k, 88 * k, 73 * k, 101 * k], fill=(176, 62, 72))


def _closed(d, k):  # blissful closed eyes + smile
    for cx in (53, 73):
        d.arc([(cx - 7) * k, 33 * k, (cx + 7) * k, 49 * k], 200, 340, fill=INK, width=int(2.6 * k))
    d.arc([41 * k, 55 * k, 86 * k, 100 * k], 25, 155, fill=INK, width=int(2.6 * k))


def _deadpan(d, k):  # dot eyes, flat mouth
    for cx in (53, 73):
        d.ellipse([(cx - 3.2) * k, 34 * k, (cx + 3.2) * k, 46 * k], fill=INK)
    d.line([(48 * k, 88 * k), (80 * k, 88 * k)], fill=INK, width=int(2.6 * k))


def _sad(d, k):  # droopy eyes, frown
    for cx in (53, 73):
        d.ellipse([(cx - 3.4) * k, 36 * k, (cx + 3.4) * k, 49 * k], fill=INK)
    d.arc([46 * k, 84 * k, 82 * k, 112 * k], 205, 335, fill=INK, width=int(2.6 * k))


def _blink(d, k):  # eyes shut for a blink, normal smile
    for cx in (53, 73):
        d.line([((cx - 5) * k, 41 * k), ((cx + 5) * k, 41 * k)], fill=INK, width=int(2.6 * k))
    d.arc([41 * k, 55 * k, 86 * k, 100 * k], 25, 155, fill=INK, width=int(2.6 * k))


def _blinkdp(d, k):  # blink with the flat deadpan mouth
    for cx in (53, 73):
        d.line([((cx - 5) * k, 41 * k), ((cx + 5) * k, 41 * k)], fill=INK, width=int(2.6 * k))
    d.line([(48 * k, 88 * k), (80 * k, 88 * k)], fill=INK, width=int(2.6 * k))


def _worried(d, k):  # brows up and in, small wobbly mouth
    for cx, sg in ((53, -1), (73, 1)):
        d.ellipse([(cx - 3.6) * k, 35 * k, (cx + 3.6) * k, 49 * k], fill=INK)
        d.line([((cx - 7) * k, (27 - 3 * sg) * k), ((cx + 7) * k, (27 + 3 * sg) * k)], fill=INK, width=3 * k)
    pts = [((48 + 4 * i) * k, (90 + (2 if i % 2 else -2)) * k) for i in range(9)]
    d.line(pts, fill=INK, width=int(2.4 * k))


def _smirk(d, k):  # evil grin: half-lidded eyes under angled brows, one-sided grin with teeth
    for cx, sg in ((53, -1), (73, 1)):
        d.chord([(cx - 5) * k, 34 * k, (cx + 5) * k, 48 * k], 0, 180, fill=INK)
        d.line([((cx - 7) * k, (29 + 4 * sg) * k), ((cx + 7) * k, (29 - 4 * sg) * k)], fill=INK, width=3 * k)
    d.chord([46 * k, 66 * k, 84 * k, 98 * k], 10, 150, fill=INK)
    d.chord([49 * k, 69 * k, 81 * k, 93 * k], 15, 145, fill=(245, 245, 240))
    d.line([(52 * k, 85 * k), (80 * k, 80 * k)], fill=INK, width=int(1.4 * k))


def _angry(d, k):  # V brows, gritted teeth
    for cx, sg in ((53, -1), (73, 1)):
        d.ellipse([(cx - 3.6) * k, 37 * k, (cx + 3.6) * k, 49 * k], fill=INK)
        d.line([((cx - 7) * k, (30 + 5 * sg) * k), ((cx + 7) * k, (30 - 5 * sg) * k)], fill=INK, width=int(3.4 * k))
    d.rectangle([48 * k, 80 * k, 80 * k, 94 * k], fill=INK)
    d.rectangle([50 * k, 82 * k, 78 * k, 92 * k], fill=(245, 245, 240))
    for x in range(54, 78, 5):
        d.line([(x * k, 82 * k), (x * k, 92 * k)], fill=INK, width=int(1.2 * k))
    d.line([(50 * k, 87 * k), (78 * k, 87 * k)], fill=INK, width=int(1.2 * k))


def _pain(d, k):  # squeezed eyes > <, wobbly grimace, sweat drop
    for cx, sg in ((53, 1), (73, -1)):
        d.line([((cx - 5 * sg) * k, 36 * k), ((cx + 4 * sg) * k, 41 * k), ((cx - 5 * sg) * k, 46 * k)], fill=INK, width=int(2.8 * k))
    pts = [((48 + 4 * i) * k, (88 + (3 if i % 2 else -3)) * k) for i in range(9)]
    d.line(pts, fill=INK, width=int(2.6 * k))
    d.ellipse([84 * k, 24 * k, 90 * k, 33 * k], fill=(120, 190, 240))
    d.polygon([(84.3 * k, 27 * k), (87 * k, 18 * k), (89.7 * k, 27 * k)], fill=(120, 190, 240))


def _sleepy(d, k):  # drooping lids, open yawning mouth
    for cx in (53, 73):
        d.chord([(cx - 5) * k, 38 * k, (cx + 5) * k, 48 * k], 0, 180, fill=INK)
        d.line([((cx - 6) * k, 42 * k), ((cx + 6) * k, 42 * k)], fill=INK, width=int(2.4 * k))
    d.ellipse([56 * k, 76 * k, 72 * k, 98 * k], fill=(35, 12, 14))
    d.ellipse([59 * k, 88 * k, 69 * k, 97 * k], fill=(176, 62, 72))


def _cool(d, k):  # black sunglasses + smug smile
    d.rounded_rectangle([44 * k, 33 * k, 62 * k, 47 * k], radius=4 * k, fill=INK)
    d.rounded_rectangle([65 * k, 33 * k, 83 * k, 47 * k], radius=4 * k, fill=INK)
    d.line([(62 * k, 37 * k), (65 * k, 37 * k)], fill=INK, width=2 * k)
    d.line([(47 * k, 36 * k), (52 * k, 36 * k)], fill=(120, 120, 130), width=k)
    d.arc([50 * k, 62 * k, 84 * k, 96 * k], 20, 120, fill=INK, width=int(2.6 * k))


def hero_face_diffuses():
    for name, fn in (("scream", _scream), ("closed", _closed), ("deadpan", _deadpan), ("sad", _sad), ("blink", _blink), ("blinkdp", _blinkdp),
                     ("worried", _worried), ("smirk", _smirk), ("angry", _angry), ("pain", _pain), ("sleepy", _sleepy), ("cool", _cool)):
        _hero_face(name, fn)


def face_scream_opaque():
    """Scream face on an opaque skin-coloured square, used as a decal over the model's baked-in smile."""
    base = Image.open(os.path.join(OUT, "face_scream.png")).convert("RGBA")
    bg = Image.new("RGBA", base.size, (236, 236, 233, 255))
    bg.alpha_composite(base)
    bg.convert("RGB").save(os.path.join(OUT, "face_scream_opaque.png"))


def shirt_front():
    """Blue shirt centre panel (0.78 wide x 2.0 tall) with a black motorbike print."""
    W, H = 390, 1000
    bg = (24, 106, 168, 255)
    im = Image.new("RGBA", (W * S, H * S), bg)
    d = ImageDraw.Draw(im)
    k = S
    black = (10, 14, 20, 255)
    cy = 330 * k  # bike centre height
    # wheels
    r = 70 * k
    for cx in (78 * k, 312 * k):
        d.ellipse([cx - r, cy + 40 * k - r, cx + r, cy + 40 * k + r], outline=black, width=18 * k)
        d.ellipse([cx - 14 * k, cy + 40 * k - 14 * k, cx + 14 * k, cy + 40 * k + 14 * k], fill=black)
    # body: tank, seat, engine, fork, handlebar, exhaust
    d.polygon([(150 * k, cy - 20 * k), (235 * k, cy - 30 * k), (245 * k, cy + 5 * k), (170 * k, cy + 25 * k)], fill=black)  # tank
    d.polygon([(235 * k, cy - 22 * k), (300 * k, cy - 14 * k), (310 * k, cy + 6 * k), (240 * k, cy + 6 * k)], fill=black)  # seat
    d.polygon([(150 * k, cy + 22 * k), (240 * k, cy + 10 * k), (250 * k, cy + 60 * k), (160 * k, cy + 70 * k)], fill=black)  # engine
    d.line([(105 * k, cy + 40 * k), (140 * k, cy - 40 * k)], fill=black, width=12 * k)  # fork
    d.line([(125 * k, cy - 48 * k), (172 * k, cy - 62 * k)], fill=black, width=11 * k)  # handlebar
    d.line([(285 * k, cy + 40 * k), (225 * k, cy + 20 * k)], fill=black, width=12 * k)  # swingarm
    d.line([(190 * k, cy + 75 * k), (320 * k, cy + 82 * k)], fill=black, width=9 * k)  # exhaust
    save(im, "shirt_front.png", (W, H))


if __name__ == "__main__":
    face_smile()
    face_scream()
    face_scream_opaque()
    hero_face_diffuses()
    shirt_front()
    print("textures written to", OUT)
