"""Building blocks for the "Real Life vs GTA 6" test: daylight city, low-poly Roblox-style cars and a blocky
Roblox "noob" NPC (taxi driver, cashier, ...). Everything is built from primitives - no outside assets.

Coordinates: x runs along the street, +y goes away from the camera. Near sidewalk y in [-3, 0], road y in
[0, 8] (two lanes each way), far sidewalk y in [8, 10.5], buildings from y = 11.
"""
import math
import os
import random

import bpy
from mathutils import Vector
from PIL import Image, ImageDraw

import build_scene as bs

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "gta")
os.makedirs(ASSETS, exist_ok=True)
R = math.radians


# ------------------------------------------------------------------ lighting
def daylight(sc):
    """Bright outdoor day: sun + sky. Replaces the indoor key/fill rig of bs.setup_world_and_lights()."""
    for n in ("key", "fill", "rim"):
        o = bpy.data.objects.get(n)
        if o:
            bpy.data.objects.remove(o)
    bg = sc.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.55, 0.75, 1.0, 1)
    bg.inputs["Strength"].default_value = 0.9
    d = bpy.data.lights.new("sun", "SUN")
    d.energy = 3.2
    d.angle = R(3)
    d.color = (1.0, 0.96, 0.88)
    o = bpy.data.objects.new("sun", d)
    o.rotation_euler = (R(48), R(8), R(-35))
    sc.collection.objects.link(o)
    f = bpy.data.lights.new("fill", "AREA")
    f.energy = 600
    f.size = 14
    f.color = (0.85, 0.92, 1.0)
    fo = bpy.data.objects.new("fill", f)
    fo.location = (0, -16, 9)
    fo.rotation_euler = (R(65), 0, 0)
    sc.collection.objects.link(fo)
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.exposure = -0.35
    sc.view_settings.look = "None"


# ------------------------------------------------------------------ textures
def _tex_mat(name, path, rough=0.7):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(path)
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    return m


def facade_texture(name, wall, cols, rows, seed):
    """Building front: wall colour with a grid of windows (some lit, some with blinds)."""
    path = os.path.join(ASSETS, f"{name}.png")
    W, H = 64 * cols, 80 * rows
    im = Image.new("RGB", (W, H), wall)
    d = ImageDraw.Draw(im)
    rnd = random.Random(seed)
    for c in range(cols):
        for r in range(rows):
            x0, y0 = c * 64 + 12, r * 80 + 14
            d.rectangle([x0 - 4, y0 - 4, x0 + 44, y0 + 56], fill=tuple(max(0, v - 40) for v in wall))
            glass = rnd.choice([(70, 110, 150), (90, 140, 180), (60, 90, 120), (150, 190, 215)])
            d.rectangle([x0, y0, x0 + 40, y0 + 52], fill=glass)
            d.line([x0 + 20, y0, x0 + 20, y0 + 52], fill=(230, 230, 225), width=3)
            d.line([x0, y0 + 24, x0 + 40, y0 + 24], fill=(230, 230, 225), width=3)
    im.save(path)
    return path


def road_texture():
    path = os.path.join(ASSETS, "road.png")
    W, H = 1024, 512                      # 32 x 16 units: x along the street, y across (0..8 used)
    im = Image.new("RGB", (W, H), (58, 60, 64))
    d = ImageDraw.Draw(im)
    rnd = random.Random(5)
    for _ in range(4000):                 # asphalt speckle
        x, y = rnd.randrange(W), rnd.randrange(H)
        v = rnd.randrange(50, 78)
        d.point((x, y), fill=(v, v, v + 3))
    py = lambda y: int(H - y / 16 * H)   # road y (units) -> pixel row
    d.rectangle([0, py(4.08), W, py(3.92)], fill=(236, 200, 60))          # centre double yellow
    d.rectangle([0, py(4.32), W, py(4.18)], fill=(236, 200, 60))
    for yy in (2.0, 6.0):                                                  # lane dashes
        for x in range(0, W, 96):
            d.rectangle([x, py(yy + 0.07), x + 48, py(yy - 0.07)], fill=(240, 240, 235))
    for yy in (0.25, 7.75):                                                # edge lines
        d.rectangle([0, py(yy + 0.06), W, py(yy - 0.06)], fill=(240, 240, 235))
    for i in range(10):                                                    # crosswalk near x = +8
        x = int((8 + 16) / 32 * W) - 60 + i * 0
        y0 = 0.3 + i * 0.75
        d.rectangle([x, py(y0 + 0.45), x + 120, py(y0)], fill=(238, 238, 232))
    im.save(path)
    return path


# ------------------------------------------------------------------ city street
def city_street(seed=1, x_len=60):
    """Near sidewalk, 4-lane road, far sidewalk, building row, street furniture."""
    side = bs.mat("sidewalk", (0.72, 0.72, 0.70), 0.8)
    curb = bs.mat("curb", (0.82, 0.82, 0.80), 0.7)
    grass = bs.mat("grass", (0.30, 0.62, 0.25), 0.9)
    road = _tex_mat("road", road_texture(), 0.9)
    bpy.ops.mesh.primitive_plane_add(size=1)
    rp = bpy.context.object
    rp.name = "road"
    rp.scale = (32, 16, 1)
    bpy.ops.object.transform_apply(scale=True)
    rp.data.materials.append(road)
    rp.location = (0, 8 - 8 + 8, 0.0)          # plane spans y 0..16 -> only 0..8 visible as road
    rp.location = (0, 8, 0.0)
    for k in [i for i in range(-int(x_len / 64) - 1, int(x_len / 64) + 2) if i != 0]:   # repeat the road strip along x
        cp = rp.copy()
        cp.data = rp.data
        cp.location = (k * 32, 8, 0)
        bpy.context.scene.collection.objects.link(cp)
    bs.box("sidewalk_near", (x_len, 4.0, 0.25), (0, -2.0, 0.125), side, 0.0)
    bs.box("curb_near", (x_len, 0.25, 0.27), (0, -0.05, 0.135), curb, 0.02)
    bs.box("sidewalk_far", (x_len, 3.0, 0.25), (0, 9.5, 0.125), side, 0.0)
    bs.box("curb_far", (x_len, 0.25, 0.27), (0, 8.05, 0.135), curb, 0.02)
    bs.box("ground_back", (x_len, 30, 0.1), (0, 26, 0.0), grass, 0.0)
    bs.box("ground_front", (x_len, 20, 0.2), (0, -14, 0.1), bs.mat("plaza", (0.66, 0.65, 0.62), 0.85), 0.0)
    rnd = random.Random(seed)
    walls = [(170, 92, 76), (205, 180, 140), (150, 160, 175), (215, 205, 190), (120, 86, 70), (190, 120, 90)]
    x = -x_len / 2
    i = 0
    while x < x_len / 2:
        w = rnd.uniform(5.5, 9.0)
        hgt = rnd.uniform(9, 20)
        cols, rows = max(2, int(w / 1.6)), max(3, int(hgt / 2.4))
        tex = facade_texture(f"facade{seed}_{i}", rnd.choice(walls), cols, rows, seed * 100 + i)
        b = bs.box(f"building{i}", (w - 0.2, 6.0, hgt), (x + w / 2, 14.0, hgt / 2), _tex_mat(f"facade_m{i}", tex), 0.0)
        bs.box(f"roof{i}", (w, 6.2, 0.35), (x + w / 2, 14.0, hgt + 0.17), bs.mat(f"roofm{i}", (0.35, 0.33, 0.32), 0.8), 0.02)
        x += w
        i += 1
    trunk = bs.mat("trunk", (0.40, 0.27, 0.16), 0.8)
    leaf = bs.mat("leaf", (0.28, 0.58, 0.22), 0.8)
    pole = bs.mat("pole", (0.25, 0.26, 0.28), 0.4, 0.5)
    for k, tx in enumerate(range(-24, 26, 10)):
        bs.box(f"trunk{k}", (0.35, 0.35, 3.0), (tx + 3, 9.8, 1.6), trunk, 0.03)
        bs.ell(f"canopy{k}", (1.6, 1.6, 1.5), (tx + 3, 9.8, 4.0), leaf, seg=12)
        bs.box(f"lamp{k}", (0.18, 0.18, 6.5), (tx - 1, -0.6, 3.35), pole, 0.02)
        bs.box(f"lamphead{k}", (1.2, 0.35, 0.18), (tx - 0.5, -0.6, 6.6), pole, 0.03)
    bench = bs.mat("bench", (0.55, 0.57, 0.60), 0.4, 0.3)
    bs.box("bench_seat", (2.4, 0.7, 0.12), (4.5, -2.6, 0.95), bench, 0.03)
    bs.box("bench_back", (2.4, 0.1, 0.7), (4.5, -2.95, 1.35), bench, 0.03)
    for sx in (-1, 1):
        bs.box(f"bench_leg{sx}", (0.1, 0.6, 0.8), (4.5 + sx * 1.05, -2.6, 0.55), bench, 0.02)


# ------------------------------------------------------------------ cars
CAR_COLORS = {"taxi": (0.98, 0.72, 0.08), "red": (0.85, 0.08, 0.08), "blue": (0.12, 0.35, 0.85),
              "green": (0.10, 0.45, 0.22), "white": (0.92, 0.92, 0.94), "black": (0.06, 0.06, 0.07),
              "silver": (0.62, 0.64, 0.68), "sky": (0.40, 0.75, 0.95), "maroon": (0.45, 0.10, 0.12)}


def car(name, color="taxi", kind="sedan", door=False, scale=2.0, side=1):
    """Low-poly car on its own root empty (car points along +x, wheels on z=0).
    kind: sedan | taxi | sport (open convertible) | suv. door=True gives a hinged driver door on the -y side.
    Returns dict(root, body, door_hinge, seat) - seat is an empty at the driver's hip."""
    root = bs.empty(name, (0, 0, 0))
    col = CAR_COLORS.get(color, color)
    paint = bs.mat(f"{name}_paint", col, 0.3, 0.1)
    glass = bs.mat(f"{name}_glass", (0.55, 0.70, 0.80), 0.05, 0.0)
    gb = glass.node_tree.nodes["Principled BSDF"]
    gb.inputs["Alpha"].default_value = 0.28                 # see-through so the driver shows
    rubber = bs.mat("tyre", (0.05, 0.05, 0.05), 0.8)
    rim_m = bs.mat("rim", (0.75, 0.76, 0.78), 0.3, 0.8)
    light_m = bs.mat("headlight", (1.0, 0.97, 0.85), 0.2)
    tail_m = bs.mat("taillight", (0.8, 0.05, 0.05), 0.3)
    L, W = (4.6, 2.1) if kind != "suv" else (4.8, 2.25)
    body_h = 0.75 if kind != "suv" else 1.05
    z0 = 0.45
    bs.box(f"{name}_body", (L, W, body_h), (0, 0, z0 + body_h / 2), paint, 0.12, parent=root)
    if kind in ("sedan", "taxi", "suv"):
        cab_l = 2.3 if kind != "suv" else 3.2
        cab_x = -0.25 if kind != "suv" else -0.35
        cab_h = 1.15 if kind != "suv" else 1.25        # tall enough for a seated 5.4-unit character
        zc = z0 + body_h + cab_h / 2
        # hollow cabin (people inside are visible): roof slab, four pillars, see-through panes
        cw = W - 0.15
        bs.box(f"{name}_roof", (cab_l, cw, 0.14), (cab_x, 0, z0 + body_h + cab_h - 0.07), paint, 0.06, parent=root)
        for px in (-1, 1):
            for py in (-1, 1):
                bs.box(f"{name}_pillar{px}{py}", (0.14, 0.14, cab_h), (cab_x + px * (cab_l / 2 - 0.07), py * (cw / 2 - 0.07), zc), paint, 0.03, parent=root)
        for py in (-1, 1):
            bs.box(f"{name}_side{py}", (cab_l - 0.3, 0.04, cab_h - 0.2), (cab_x, py * (cw / 2 - 0.05), zc), glass, 0.0, parent=root)
        for px in (-1, 1):
            bs.box(f"{name}_wfb{px}", (0.04, cw - 0.3, cab_h - 0.2), (cab_x + px * (cab_l / 2 - 0.05), 0, zc), glass, 0.0, parent=root)
        bs.box(f"{name}_floor", (cab_l, cw, 0.1), (cab_x, 0, z0 + body_h - 0.02), bs.mat("carpet", (0.15, 0.15, 0.16), 0.9), 0.0, parent=root)
    else:                                                   # sport convertible: low windscreen, seats visible
        bs.box(f"{name}_screen", (0.12, W - 0.3, 0.45), (0.55, 0, z0 + body_h + 0.22), glass, 0.04, parent=root)
        seat_m = bs.mat(f"{name}_seat", (0.12, 0.12, 0.13), 0.6)
        for sy in (-0.45, 0.45):
            bs.box(f"{name}_seatb{sy}", (0.25, 0.7, 0.75), (-0.75, sy, z0 + body_h + 0.25), seat_m, 0.08, parent=root)
        bs.box(f"{name}_tub", (2.2, W - 0.35, 0.3), (-0.3, 0, z0 + body_h - 0.05), seat_m, 0.05, parent=root)
        bpy.ops.mesh.primitive_torus_add(major_radius=0.22, minor_radius=0.035, major_segments=24, minor_segments=8)
        wh = bpy.context.object                         # steering wheel in front of the driver's seat
        wh.name = f"{name}_wheel"
        bs._finish(wh, seat_m)
        wh.parent = root
        wh.location = (0.05, side * 0.45, z0 + body_h + 0.22)
        wh.rotation_euler = (0, R(-65), 0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (L / 2 - 0.85), sy * (W / 2 - 0.05)
            bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.45, depth=0.38)
            t = bpy.context.object
            t.name = f"{name}_tyre{sx}{sy}"
            bs._finish(t, rubber)
            t.rotation_euler = (R(90), 0, 0)
            t.location = (x, y, 0.45)
            t.parent = root
            bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.24, depth=0.40)
            r_ = bpy.context.object
            r_.name = f"{name}_rim{sx}{sy}"
            bs._finish(r_, rim_m)
            r_.rotation_euler = (R(90), 0, 0)
            r_.location = (x, y, 0.45)
            r_.parent = root
    for sy in (-1, 1):
        bs.box(f"{name}_hl{sy}", (0.08, 0.38, 0.2), (L / 2 + 0.01, sy * (W / 2 - 0.35), z0 + body_h - 0.2), light_m, 0.03, parent=root)
        bs.box(f"{name}_tl{sy}", (0.08, 0.38, 0.18), (-L / 2 - 0.01, sy * (W / 2 - 0.35), z0 + body_h - 0.2), tail_m, 0.03, parent=root)
    if kind == "taxi":
        chk = bs.mat("checker", (0.05, 0.05, 0.05), 0.5)
        for i in range(10):
            for sy in (-1, 1):
                bs.box(f"{name}_chk{i}{sy}", (0.22, 0.02, 0.12), (-1.9 + i * 0.44, sy * (W / 2 + 0.005), z0 + body_h - 0.12), chk, 0.0, parent=root)
        sign = bs.mat("taxisign", (1.0, 0.95, 0.75), 0.4)
        bs.box(f"{name}_sign", (0.6, 0.35, 0.3), (-0.3, 0, z0 + body_h + 1.15 + 0.15), sign, 0.05, parent=root)
    root.scale = (scale,) * 3                               # sized for our 5.4-tall characters
    out = {"root": root, "door_hinge": None, "seat": None, "L": L * scale, "W": W * scale}
    seat = bs.empty(f"{name}_seat", (0.0, 0, 0))
    seat.parent = root
    seat.location = (-0.15 if kind != "sport" else -0.55, side * 0.45, z0 + 0.10)   # driver sits on the door side
    out["seat"] = seat
    if door:
        hinge = bs.empty(f"{name}_doorhinge", (0, 0, 0))
        hinge.parent = root
        hinge.location = (0.55, side * (W / 2 + 0.02), 0)
        bs.box(f"{name}_door", (1.25, 0.08, body_h + 0.05), (-0.62, 0, z0 + body_h / 2), paint, 0.05, parent=hinge)
        bs.box(f"{name}_doorwin", (1.0, 0.06, 0.85), (-0.62, 0, z0 + body_h + 0.47), glass, 0.04, parent=hinge)
        out["door_hinge"] = hinge
    return out


# ------------------------------------------------------------------ Roblox noob NPC
def noob_face(name, kind):
    path = os.path.join(ASSETS, f"noob_{name}.png")
    S = 512
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ink = (20, 20, 20, 255)
    if kind == "smile":
        for cx in (190, 322):
            d.ellipse([cx - 22, 170, cx + 22, 250], fill=ink)
        d.arc([150, 220, 362, 390], 25, 155, fill=ink, width=16)
    elif kind == "shock":
        for cx in (190, 322):
            d.ellipse([cx - 34, 150, cx + 34, 270], fill=ink)
            d.ellipse([cx - 12, 185, cx + 12, 215], fill=(240, 240, 240, 255))
        d.ellipse([210, 300, 302, 410], fill=(40, 10, 10, 255))
    elif kind == "scared":
        for cx, sg in ((190, -1), (322, 1)):
            d.ellipse([cx - 24, 170, cx + 24, 255], fill=ink)
            d.line([cx - 40, 140 - sg * 18, cx + 40, 140 + sg * 18], fill=ink, width=14)
        pts = [(170 + 24 * i, 340 + (14 if i % 2 else -14)) for i in range(8)]
        d.line(pts, fill=ink, width=12)
    elif kind == "angry":
        for cx, sg in ((190, 1), (322, -1)):
            d.ellipse([cx - 22, 185, cx + 22, 255], fill=ink)
            d.line([cx - 44, 150 - sg * 22, cx + 44, 150 + sg * 22], fill=ink, width=16)
        d.arc([170, 330, 342, 430], 205, 335, fill=ink, width=14)
    elif kind == "dazed":
        for cx in (190, 322):
            for r in (40, 26, 12):
                d.arc([cx - r, 210 - r, cx + r, 210 + r], 0, 300, fill=ink, width=8)
        d.line([(200, 350), (312, 340)], fill=ink, width=12)
    im.save(path)
    return path


def noob(name, loc=(0, 0, 0), rot_z=0.0, shirt=(0.10, 0.35, 0.85), pants=(0.45, 0.75, 0.20), skin=(0.98, 0.85, 0.15),
         faces=("smile", "shock", "scared", "dazed")):
    """Blocky Roblox noob (5.2 tall). Joints are empties you rotate: <name>_hipL/R, _shL/R, _neck.
    Returns dict with root, joints, and face planes per expression (toggle with set_noob_face)."""
    root = bs.empty(name, loc)
    root.rotation_euler = (0, 0, rot_z)
    sk = bs.mat(f"{name}_skin", skin, 0.6)
    sh = bs.mat(f"{name}_shirt", shirt, 0.6)
    pa = bs.mat(f"{name}_pants", pants, 0.6)
    J = {}

    def joint(key, loc_):
        e = bs.empty(f"{name}_{key}", (0, 0, 0))
        e.parent = root
        e.location = loc_
        J[key] = e
        return e

    for sx, key in ((-1, "hipL"), (1, "hipR")):
        j = joint(key, (sx * 0.47, 0, 2.0))
        bs.box(f"{name}_leg{key}", (0.92, 0.95, 2.0), (0, 0, -1.0), pa, 0.06, parent=j)
    torso = bs.box(f"{name}_torso", (1.9, 0.95, 1.9), (0, 0, 2.95), sh, 0.06, parent=root)
    for sx, key in ((-1, "shL"), (1, "shR")):
        j = joint(key, (sx * 1.42, 0, 3.75))
        bs.box(f"{name}_arm{key}", (0.9, 0.9, 1.9), (0, 0, -0.8), sk, 0.06, parent=j)
    nk = joint("neck", (0, 0, 3.9))
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.62, depth=1.15)
    head = bpy.context.object
    head.name = f"{name}_head"
    bs._apply(head, "BEVEL", width=0.18, segments=4, limit_method="NONE")
    bs._finish(head, sk)
    head.parent = nk
    head.location = (0, 0, 0.62)
    FP = {}
    for fk in faces:
        m = bpy.data.materials.new(f"{name}_face_{fk}")
        m.use_nodes = True
        m.blend_method = "BLEND" if hasattr(m, "blend_method") else None
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(noob_face(f"{name}_{fk}", fk))
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
        nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
        b.inputs["Roughness"].default_value = 0.6
        bpy.ops.mesh.primitive_plane_add(size=1.05)
        pl = bpy.context.object
        pl.name = f"{name}_face_{fk}"
        pl.data.materials.append(m)
        pl.parent = nk
        pl.location = (0, -0.63, 0.62)
        pl.rotation_euler = (R(90), 0, 0)
        FP[fk] = pl
    return {"root": root, "J": J, "faces": FP, "torso": torso}


def set_noob_face(npc, frame, name):
    for k, pl in npc["faces"].items():
        pl.hide_render = (k != name)
        pl.keyframe_insert("hide_render", frame=frame)
        pl.hide_viewport = (k != name)
        pl.keyframe_insert("hide_viewport", frame=frame)


def key_joint(npc, frame, key, rx=0.0, ry=0.0, rz=0.0):
    j = npc["J"][key]
    j.rotation_euler = (R(rx), R(ry), R(rz))
    j.keyframe_insert("rotation_euler", frame=frame)
