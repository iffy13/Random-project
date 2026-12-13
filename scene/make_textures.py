"""Generate the small textures the hero needs (face, shirt print). Run: python3 scene/make_textures.py"""
import os
from PIL import Image, ImageDraw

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
    shirt_front()
    print("textures written to", OUT)
