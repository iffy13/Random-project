"""Scene 2026 at 100 fps, in the same soft rubbery style as scene2000.py (one 5 s part at a time).

  python3 scene/scene2026.py build  <out_dir>
  python3 scene/scene2026.py render <out_dir> <start> <end> [W H samples]

Part 1 (0-5 s): phone's-eye view of the popcorn bowl, cut wide: he is filming it for content, posing and
re-framing; time passes (light goes orange, popcorn goes cold) while he keeps filming; the pigeon flaps in
behind his phone, lands on the table, puts on his headphones and starts eating the popcorn. He never notices.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector

import anim as an
import build_scene as bs
import scene2000 as s2k

FPS = s2k.FPS
F, R, smooth, lerp, ev, EVENTS = s2k.F, s2k.R, s2k.smooth, s2k.lerp, s2k.ev, s2k.EVENTS
LAT, FWD, UP = s2k.LAT, s2k.FWD, s2k.UP
T_END = 5.0
NF = int(round(T_END * FPS))

# ------------------------------------------------------------ timeline (s)
T_CUT = 1.10                          # phone POV -> wide shot
T_DUSK0, T_DUSK1 = 1.9, 3.4           # time passes: light goes orange, popcorn goes cold
T_PG_IN, T_PG_LAND = 3.15, 3.95       # pigeon flies in, lands on the table
T_HP = 4.25                           # puts his headphones on
T_PECK = 4.45                         # starts eating
TABLE_TOP = 2.525
HERO = Vector((0.0, -0.4, 0.0))
BOWL = Vector((0.2, -3.6, TABLE_TOP))
PG_SPOT = Vector((1.85, -3.85, TABLE_TOP))
REST_OUT = s2k.REST_OUT
PR = float(os.environ.get("PR", 72)); PO = float(os.environ.get("PO", 2)); PE = float(os.environ.get("PE", -62))
PHONE_OFF = tuple(float(x) for x in os.environ.get("PHONE_OFF", "-0.1,-0.40,0.30").split(","))


def arm(h, side, raise_fwd=0.0, out=0.0):
    return [(FWD, h.sd[side] * (h.arms_down + REST_OUT + out)), (LAT, -raise_fwd)]


def pigeon_wings(pg, f, t, flying, fl=5.5):
    """Open wings (real span) beating up and down while flying; folded on the body when landed."""
    for sd_ in "RL":
        hg = pg.hinge[sd_]
        hg.rotation_mode = "ZYX"
        if flying:
            up = 15 + 60 * math.sin(2 * math.pi * fl * t)
            hg.rotation_euler = (0, R(-up if sd_ == "R" else up), R(-88 if sd_ == "R" else 88))
            hg.scale = (s2k.WING_S,) * 3
        else:
            hg.rotation_euler = (0, 0, 0)
            hg.scale = (1, 1, 1)
        hg.keyframe_insert("rotation_euler", frame=f)
        hg.keyframe_insert("scale", frame=f)


def build(w=270, h_=480, samples=6):
    sc = an.era_scene("2026", w, h_, samples, frames=NF, fps=FPS)
    bs.build_room(table=True)
    # shuttered window on the back wall
    frame_m = bs.mat("win_frame", (0.35, 0.25, 0.18), 0.5)
    slat = bs.mat("win_slat", (0.82, 0.8, 0.74), 0.5)
    bs.box("win_frame", (2.8, 0.2, 3.4), (3.8, 4.7, 6.6), frame_m, 0.05)
    for i in range(8):
        bs.box(f"win_slat{i}", (2.5, 0.12, 0.3), (3.8, 4.55, 5.2 + i * 0.4), slat, 0.03)
    bowl, kernels = an.make_bowl(n_kernels=55, loc=tuple(BOWL), radius=0.85)
    # his headphones lying on the table, left of the bowl (the helper builds them around a pigeon's head
    # position, so re-centre the parts on the empty)
    htab = bs.empty("hp_table", (-1.05, -4.45, TABLE_TOP + 0.07))
    htab.scale = (55, 55, 55)
    htab.rotation_euler = (0, 0, R(25))                  # lying flat on the table
    an.make_headphones_on(htab)
    for part in htab.children:
        part.location = (part.location.x, 0.0, 0.0)
    # a front wall behind the wide camera, so the phone's-eye shot sees a room and not the sky colour
    bs.box("wall_front", (30, 0.3, 12), (0, -13.0, 6), bpy.data.materials["wall"], 0)

    h = an.Hero(loc=tuple(HERO), rot_z=0, arms_down=24)
    sc.render.fps, sc.render.fps_base = FPS, 1.0          # importers reset fps
    h.face(1, "smile")
    phone = an.make_phone()
    c_p = h.hand_attach(phone, "R", 0.85)
    c_p.use_offset = True
    phone.location = PHONE_OFF
    phone.rotation_euler = (R(-28), 0, R(180))          # screen toward him, lens toward the bowl
    lens = bs.box("phone_lens", (0.16, 0.03, 0.16), (0, 0, 0), bs.mat("lens", (0.02, 0.02, 0.03), 0.1, 0.6), 0.07)
    lens.parent = phone
    lens.location = (-0.22, 0.06, 0.55)                 # on the back, top corner (faces the camera/bowl)

    # ---------------- filming: phone up in front of his face, re-framing with little bouncy hops
    beats = [  # t, phone-arm raise, phone-arm out, elbow, spine pitch, spine roll, squash
        (0.00, PR, PO, PE, 4, 0, 1.00), (0.35, PR + 6, PO - 3, PE + 4, 6, -3, 0.97), (0.62, PR - 4, PO + 2, PE - 4, 2, 3, 1.03),
        (0.95, PR + 8, PO - 2, PE + 2, 7, -2, 0.97), (1.30, PR + 2, PO, PE - 2, 4, 2, 1.02), (1.62, PR + 10, PO - 4, PE + 6, 8, -4, 0.96),
        (1.90, PR + 4, PO, PE, 5, 0, 1.01), (2.40, PR + 2, PO, PE - 1, 6, 1, 1.00), (2.90, PR - 2, PO, PE - 3, 7, 0, 0.99),
        (3.40, PR - 8, PO, PE - 6, 9, 0, 0.985), (4.20, PR - 10, PO, PE - 8, 10, 0, 0.985), (5.00, PR - 11, PO, PE - 8, 10, 0, 0.985)]
    for t, rz, ro, el, pit, rol, sq in beats:
        f = F(t)
        h.fk(f, ["RArm", "RForeArm"], [arm(h, "R", rz, ro), [(LAT, el)]])
        h.fk(f, ["LArm", "LForeArm"], [arm(h, "L", 6 + 4 * math.sin(t * 5)), [(LAT, -10)]])
        h.fk(f, ["Spine"], [[(LAT, pit), (FWD, rol)]])
        h.scale_key(f, "Spine", (2 - sq, sq, 2 - sq))
        h.fk(f, ["Head"], [[(LAT, 10 + pit * 0.4)]])
    for t in (0.35, 0.95, 1.62):
        ev("tick", t)                                   # phone shutter taps
    s2k.blink(h, 0.8, "smile")
    s2k.blink(h, 1.75, "smile")
    h.face(F(2.75), "deadpan")                          # the smile fades as he keeps filming
    s2k.blink(h, 3.3, "deadpan")
    s2k.blink(h, 4.6, "deadpan")

    # ---------------- time passes: light dims and goes orange, popcorn goes cold
    key = bpy.data.lights["key"]
    for t, e, col in ((T_DUSK0, key.energy, (1.0, 0.97, 0.92)), (T_DUSK1, key.energy * 0.45, (1.0, 0.62, 0.35))):
        key.energy, key.color = e, col
        key.keyframe_insert("energy", frame=F(t))
        key.keyframe_insert("color", frame=F(t))
    cold = bpy.data.materials["popcorn_a"].node_tree.nodes["Principled BSDF"].inputs["Base Color"]
    for t, col in ((T_DUSK0, (1.0, 0.93, 0.7, 1)), (T_DUSK1, (0.78, 0.86, 0.95, 1))):
        cold.default_value = col
        cold.keyframe_insert("default_value", frame=F(t))
    ev("hum", T_DUSK0, t1=T_DUSK1)

    # ---------------- pigeon: flaps in from the right, lands by the bowl, takes the headphones, eats
    pg = an.Pigeon(kernel=False)
    an.kvis_tree(pg.root, 1, False)
    an.kvis_tree(pg.root, F(T_PG_IN), True)
    P0, P1, P2 = Vector((9.0, -3.0, 8.5)), Vector((3.8, -3.2, 5.6)), PG_SPOT
    for f in range(F(T_PG_IN), F(T_PG_LAND) + 1):
        t = (f - 1) / FPS
        u = smooth((t - T_PG_IN) / (T_PG_LAND - T_PG_IN))
        p = (1 - u) ** 2 * P0 + 2 * (1 - u) * u * P1 + u ** 2 * P2       # gliding arc down to the table
        flare = smooth((u - 0.75) / 0.25)                                    # pulls up to land
        pg.root.location = p
        pg.root.rotation_euler = (R(lerp(12, -18, flare)), R(lerp(-28, 0, flare)), R(-100))   # banks into the turn
        pg.root.keyframe_insert("location", frame=f)
        pg.root.keyframe_insert("rotation_euler", frame=f)
        pigeon_wings(pg, f, t, True, fl=lerp(5.0, 7.5, flare))
    f_land = F(T_PG_LAND) + 1
    pigeon_wings(pg, f_land + 4, T_PG_LAND, False)
    an.kloc(pg.root, f_land + 4, tuple(PG_SPOT))
    an.krot(pg.root, f_land + 4, (0, 0, R(-75)))
    ev("flap", T_PG_IN, t1=T_PG_LAND, rate=6.0)
    ev("swoop", T_PG_IN + 0.1)
    ev("step", T_PG_LAND)
    # headphones jump from the table onto its head
    hp = an.make_headphones(pg.model)
    for part in hp:
        an.kvis(part, 1, False)
        an.kvis(part, F(T_HP), True)
    for part in htab.children_recursive:
        an.kvis(part, 1, True)
        an.kvis(part, F(T_HP), False)
    an.krot(pg.root, F(T_HP) - 8, (R(-14), 0, R(-75)))     # bobs down to grab them
    an.krot(pg.root, F(T_HP), (R(6), 0, R(-75)))
    ev("grab", T_HP)
    # pecks the bowl, one kernel gone per peck
    for i, t in enumerate([T_PECK + 0.13 * k for k in range(5)]):
        an.krot(pg.root, F(t), (R(42), 0, R(-80)))
        an.krot(pg.root, F(t + 0.065), (R(-4), 0, R(-75)))
        an.kvis(kernels[i], F(t) - 1, True)
        an.kvis(kernels[i], F(t), False)
        ev("tick", t)

    # ---------------- camera: phone's-eye view of the bowl, hard cut to the wide shot, slow push in
    cam = bs.add_camera((0, 0, 0), (0, 0, 1), lens=34)
    an.key_cam(cam, F(0.0), (0.2, -2.0, 4.3), (0.2, -3.6, 2.9), lens=30)       # phone's-eye view
    an.key_cam(cam, F(T_CUT) - 1, (0.45, -2.25, 4.05), (0.15, -3.6, 2.9), lens=34)
    an.key_cam(cam, F(T_CUT), (0.6, -9.6, 7.4), (0.4, -2.0, 3.9), lens=36)
    an.key_cam(cam, F(T_END), (0.8, -8.6, 7.0), (0.6, -2.2, 3.7), lens=38)
    for fc in bs.fcurves(cam.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT" if abs(kp.co[0] - (F(T_CUT) - 1)) < 0.5 else "LINEAR"
    an.FPS = FPS
    an.shake_cam(cam, 1, NF, 0.03, seed=9)
    print("quaternion sign flips repaired:", an.fix_rotation_keys(h.arm))
    return sc


def main():
    mode, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    blend = os.path.join(out, "scene2026.blend")
    if mode == "build":
        w, h_, s = (int(x) for x in sys.argv[3:6]) if len(sys.argv) >= 6 else (270, 480, 6)
        build(w, h_, s)
        with open(os.path.join(out, "events_2026.json"), "w") as fh:
            json.dump(sorted(EVENTS, key=lambda e: e["t"]), fh, indent=1)
        bpy.ops.wm.save_as_mainfile(filepath=blend)
        print("saved", blend, "frames", NF, "events", len(EVENTS))
    else:
        a, b = int(sys.argv[3]), int(sys.argv[4])
        w, h_, s = (int(x) for x in sys.argv[5:8]) if len(sys.argv) >= 8 else (270, 480, 6)
        bpy.ops.wm.open_mainfile(filepath=blend)
        sc = bpy.context.scene
        sc.render.fps, sc.render.fps_base = FPS, 1.0
        sc.render.resolution_x, sc.render.resolution_y = w, h_
        sc.cycles.samples = s
        sc.frame_start, sc.frame_end = a, b
        sc.render.filepath = os.path.join(out, "f_")
        sc.render.use_overwrite = False
        sc.render.use_placeholder = True
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
