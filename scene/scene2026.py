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
from mathutils import Euler, Vector

import anim as an
import build_scene as bs
import scene2000 as s2k

FPS = s2k.FPS
F, R, smooth, lerp, ev, EVENTS = s2k.F, s2k.R, s2k.smooth, s2k.lerp, s2k.ev, s2k.EVENTS
LAT, FWD, UP = s2k.LAT, s2k.FWD, s2k.UP
T_END = 7.5                           # part 1: 0-5 s, part 2: 5-7.5 s
T_P1 = 5.0
NF = int(round(T_END * FPS))

# ------------------------------------------------------------ timeline (s)
T_CUT = 1.10                          # phone POV -> wide shot
T_DUSK0, T_DUSK1 = 1.9, 3.4           # time passes: light goes orange, popcorn goes cold
T_PG_IN, T_PG_LAND = 3.15, 3.95       # pigeon flies in, lands on the table
T_HOP2_0 = 4.20                       # second hop, over to the headphones
T_BITE, T_LIFT_HP = 4.44, 4.66       # bites the band, lifts them
T_TOSS, T_ON = 4.70, 5.04             # tosses them up; they land on its head
TABLE_TOP = 2.525
HERO = Vector((0.0, -0.4, 0.0))
BOWL = Vector((0.2, -3.6, TABLE_TOP))
PG_SPOT = Vector((1.85, -3.85, TABLE_TOP))
REST_OUT = s2k.REST_OUT
HP_S = float(os.environ.get("HP_S", 26))      # headset size
PHONE_C = tuple(float(x) for x in os.environ.get("PHONE_C", "0.05,-1.45,3.55").split(","))   # phone centre vs his feet
PHONE_TILT = float(os.environ.get("PHONE_TILT", -22))
PHONE_GRIP = float(os.environ.get("PHONE_GRIP", 0.70))


def arm(h, side, raise_fwd=0.0, out=0.0):
    return [(FWD, h.sd[side] * (h.arms_down + REST_OUT + out)), (LAT, -raise_fwd)]


def pigeon_wings(pg, f, t, flying, fl=5.5, span=1.0):
    """Open wings (real span) beating up and down while flying; folded on the body when landed."""
    for sd_ in "RL":
        hg = pg.hinge[sd_]
        hg.rotation_mode = "ZYX"
        if flying:
            up = 15 + 60 * math.sin(2 * math.pi * fl * t)
            sp = 88 * min(1.0, 0.25 + span)                     # wings unfold as they open
            hg.rotation_euler = (0, R((-up if sd_ == "R" else up) * min(1.0, 0.2 + span)), R(-sp if sd_ == "R" else sp))
            hg.scale = (1 + (s2k.WING_S - 1) * span,) * 3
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
    htab = bs.empty("hp_table", (-1.55, -4.2, TABLE_TOP + 0.0103 * HP_S))
    htab.scale = (HP_S, HP_S, HP_S)
    htab.rotation_euler = (0, 0, R(25))                  # standing on its ear-cups, band arched up
    an.make_headphones_on(htab)
    for part in htab.children:
        part.location = (part.location.x, part.location.y + 0.0205, part.location.z - 0.0745)
    # a front wall behind the wide camera, so the phone's-eye shot sees a room and not the sky colour
    bs.box("wall_front", (30, 0.3, 12), (0, -13.0, 6), bpy.data.materials["wall"], 0)

    h = an.Hero(loc=tuple(HERO), rot_z=0, arms_down=24)
    sc.render.fps, sc.render.fps_base = FPS, 1.0          # importers reset fps
    h.face(1, "smile")
    phone = an.make_phone()
    phone.rotation_mode = "XYZ"
    lens = bs.box("phone_lens", (0.16, 0.03, 0.16), (0, 0, 0), bs.mat("lens", (0.02, 0.02, 0.03), 0.1, 0.6), 0.07)
    lens.parent = phone
    lens.location = (-0.22, 0.06, 0.55)                 # on the back, top corner (faces the camera/bowl)

    # ---------------- filming: both hands hold the phone by its sides, low in front of his chest (face stays
    # visible above it), lens tipped toward the bowl; he re-frames with little bouncy hops
    beats = [  # t, phone dx, dz, roll, spine pitch, spine roll, squash
        (0.00, 0.00, 0.00, 0, 3, 0, 1.00), (0.35, 0.10, 0.10, -6, 4, -2, 0.97), (0.62, -0.08, -0.06, 5, 2, 2, 1.03),
        (0.95, 0.12, 0.12, -8, 5, -2, 0.97), (1.30, 0.00, 0.02, 2, 3, 1, 1.02), (1.62, -0.10, 0.14, 7, 5, -3, 0.96),
        (1.90, 0.02, 0.04, 0, 4, 0, 1.01), (2.40, 0.00, 0.00, 1, 4, 1, 1.00), (2.90, 0.00, -0.08, 0, 5, 0, 0.99),
        (3.40, 0.00, -0.16, 0, 6, 0, 0.985), (4.20, 0.00, -0.20, 0, 6, 0, 0.985), (5.00, 0.00, -0.22, 0, 6, 0, 0.985),
        # part 2: keeps filming... then lowers the phone, looks down at the bowl, and jolts back in shock
        (5.60, 0.03, -0.20, -2, 6, 1, 0.99), (6.20, 0.00, -0.22, 0, 6, 0, 0.985), (6.35, 0.00, -0.30, 0, 7, 0, 0.98),
        (6.60, 0.00, -0.95, 0, 12, 0, 0.97), (6.72, 0.00, -0.80, 0, -6, 0, 1.07), (6.85, 0.00, -0.78, 0, -9, 0, 1.05),
        (7.10, 0.00, -0.82, 0, -7, 0, 1.03), (7.50, 0.00, -0.85, 0, -6, 0, 1.02)]
    P0 = HERO + Vector(PHONE_C)

    def bt(t):                                           # one continuous curve through the beats (no stops)
        n = len(beats)
        for k in range(n - 1):
            a, b = beats[k], beats[k + 1]
            if a[0] <= t <= b[0]:
                p0, p3 = beats[max(0, k - 1)], beats[min(n - 1, k + 2)]
                u = (t - a[0]) / (b[0] - a[0])
                u2, u3 = u * u, u * u * u
                return [0.5 * (2 * a[i] + (-p0[i] + b[i]) * u + (2 * p0[i] - 5 * a[i] + 4 * b[i] - p3[i]) * u2
                               + (-p0[i] + 3 * a[i] - 3 * b[i] + p3[i]) * u3) for i in range(len(a))]
        return list(beats[-1])

    t = 0.0
    while t <= T_END + 1e-6:
        f = F(t)
        _, dx, dz, rl, pit, rol, sq = bt(t)
        h.fk(f, ["Spine"], [[(LAT, pit), (FWD, rol)]])
        h.scale_key(f, "Spine", (2 - sq, sq, 2 - sq))
        look = 14 * smooth((t - 6.30) / 0.30) * (1 - smooth((t - 6.66) / 0.10))   # looks down at the bowl
        h.fk(f, ["Head"], [[(LAT, 8 + pit * 0.4 + look)]])
        pc = P0 + Vector((dx, 0, dz))
        rot = Euler((R(PHONE_TILT), R(rl), R(180)))
        phone.location, phone.rotation_euler = pc, rot
        phone.keyframe_insert("location", frame=f)
        phone.keyframe_insert("rotation_euler", frame=f)
        M = rot.to_matrix()
        for side, sx in (("R", 1), ("L", -1)):         # wrists just outside the phone's long edges
            wrist = pc + M @ Vector((-sx * PHONE_GRIP, -0.22, -0.15))   # his side of the phone, outside the edge
            h.reach(f, side, wrist, pole=(sx * 1.0, 0.35, -1.0))
        t += 0.03
    for t in (0.35, 0.95, 1.62):
        ev("tick", t)                                   # phone shutter taps
    s2k.blink(h, 0.8, "smile")
    s2k.blink(h, 1.75, "smile")
    h.face(F(2.75), "deadpan")                          # the smile fades as he keeps filming
    s2k.blink(h, 3.3, "deadpan")
    s2k.blink(h, 4.6, "deadpan")
    s2k.blink(h, 5.8, "deadpan")
    h.face(F(6.70), "scream")                           # sees the empty bowl
    h.face(F(7.05), "sad")
    ev("ding", 6.70)
    ev("sad", 7.05)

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
    ev("flap", T_PG_IN, t1=T_PG_LAND, rate=6.0)
    ev("swoop", T_PG_IN + 0.1)
    ev("step", T_PG_LAND)

    # ---- it spots the headphones, hops over (in front of the bowl), picks them up by the band, tosses them
    # ---- up and they drop onto its head; it wiggles them into place
    tipl = Vector(pg.tip.location)
    hp_c = Vector(htab.location)
    band_r = 0.0114 * htab.scale[0]
    grab_pt = hp_c + Vector((0.0, 0.0, band_r * 0.95))            # top of the band
    yaw_h = R(-115)
    pitch_g = R(38)                                                # bowing down to bite the band
    root_grab = grab_pt - Euler((pitch_g, 0, yaw_h)).to_matrix() @ tipl
    root_grab.z = TABLE_TOP
    mid = Vector((0.75, -4.75, TABLE_TOP))
    hops = [(T_PG_LAND + 0.12, PG_SPOT, mid, 0.45), (T_HOP2_0, mid, root_grab, 0.40)]
    an.krot(pg.root, F(T_PG_LAND) + 6, (0, 0, R(-80)))
    an.kloc(pg.root, F(T_PG_LAND) + 6, tuple(PG_SPOT))
    an.krot(pg.root, F(T_PG_LAND + 0.10), (R(-8), 0, R(-95)))    # head up: notices them
    for t0h, A, B, hgt in hops:
        for k in range(0, 19):
            u = k / 18
            t = t0h + 0.18 * u
            p = A + (B - A) * smooth(u)
            p = Vector((p.x, p.y, TABLE_TOP + hgt * 4 * u * (1 - u)))
            an.kloc(pg.root, F(t), tuple(p))
            an.krot(pg.root, F(t), (R(-10 + 14 * u), 0, yaw_h))
        ev("step", t0h + 0.18)
    t_land2 = T_HOP2_0 + 0.18
    an.krot(pg.root, F(t_land2), (0, 0, yaw_h))
    an.krot(pg.root, F(T_BITE), (pitch_g, 0, yaw_h))               # bites the band
    back = Vector((0.30, -0.12, 0.0))                              # steps back from the bowl before lifting
    an.kloc(pg.root, F(T_BITE + 0.04), tuple(root_grab))
    an.kloc(pg.root, F(T_BITE + 0.12), tuple(root_grab + back * 0.55 + Vector((0, 0, 0.12))))   # little hop back
    an.kloc(pg.root, F(T_BITE + 0.20), tuple(root_grab + back))
    an.krot(pg.root, F(T_BITE + 0.20), (R(30), 0, yaw_h))         # still bowed, headphones dragging off the table
    an.krot(pg.root, F(T_LIFT_HP), (R(-6), 0, yaw_h))             # lifts them, they dangle from its beak
    an.krot(pg.root, F(T_TOSS) - 4, (R(14), 0, yaw_h))            # wind-up
    an.krot(pg.root, F(T_TOSS) + 3, (R(-20), 0, yaw_h))           # flicks its head up
    an.krot(pg.root, F(T_ON), (R(-4), 0, yaw_h))
    an.krot(pg.root, F(T_ON + 0.03), (R(4), R(10), yaw_h))        # wiggle them into place
    an.krot(pg.root, F(T_ON + 0.06), (0, R(-10), yaw_h))
    an.krot(pg.root, F(T_P1), (0, 0, yaw_h))
    an.kloc(pg.root, F(T_P1), tuple(root_grab + back))
    ev("grab", T_BITE)
    ev("swoop", T_TOSS)
    ev("tick", T_ON)

    # line the beak up exactly on the band edge at the bite: shift its keys from the second hop's landing on
    from mathutils import Matrix, Quaternion
    q_lie0 = Euler((0, 0, R(25))).to_quaternion()
    edge = hp_c + q_lie0.to_matrix() @ Vector((0, 0, band_r * 1.05))      # top of the arched band
    sc.frame_set(F(T_BITE))
    dlt = edge - pg.tip.matrix_world.translation
    for fc in bs.fcurves(pg.root.animation_data.action):
        if fc.data_path == "location" and fc.array_index < 2:
            for kp in fc.keyframe_points:
                f0 = F(T_HOP2_0)
                if kp.co[0] >= f0:
                    w = min(1.0, (kp.co[0] - f0) / (F(t_land2) - f0))
                    kp.co[1] += dlt[fc.array_index] * w
                    kp.handle_left[1] += dlt[fc.array_index] * w
                    kp.handle_right[1] += dlt[fc.array_index] * w
    pg.root.animation_data.action.fcurves.update() if hasattr(pg.root.animation_data.action, "fcurves") else None
    sc.frame_set(F(T_BITE))
    print("beak to band edge at the bite:", round((edge - pg.tip.matrix_world.translation).length, 3), "(z part", round(dlt.z, 2), ")")
    # headphone motion: lying on the table -> in the beak (hanging) -> tossed in an arc -> on its head
    htab.rotation_mode = "QUATERNION"
    q_lie = Euler((0, 0, R(25))).to_quaternion()
    q_hang = Quaternion()                                          # hangs from the top of the band, facing the camera
    hp_head = an.make_headphones(pg.model)                        # the copy that sits on its head
    HK = HP_S / pg.model.scale[0]                                  # same size on its head as on the table
    for part in hp_head:
        part.location = Vector((0, -0.0205, 0.0745)) + (part.location - Vector((0, -0.0205, 0.0745))) * HK
        part.scale = part.scale * HK
    for part in hp_head:
        an.kvis(part, 1, False)
        an.kvis(part, F(T_ON), True)
    for part in htab.children_recursive:
        an.kvis(part, 1, True)
        an.kvis(part, F(T_ON), False)

    def key_hp(f, loc, q, scl):
        htab.location, htab.rotation_quaternion, htab.scale = loc, q, (scl,) * 3
        for dp in ("location", "rotation_quaternion", "scale"):
            htab.keyframe_insert(dp, frame=f)

    key_hp(1, hp_c, q_lie, htab.scale[0])
    key_hp(F(T_BITE), hp_c, q_lie, htab.scale[0])
    s0 = htab.scale[0]
    for f in range(F(T_BITE) + 1, F(T_TOSS) + 1):                # follows the beak tip, swinging to hang
        sc.frame_set(f)
        tip_w = pg.tip.matrix_world.translation.copy()
        u = smooth((f - F(T_BITE + 0.20)) / max(1, F(T_LIFT_HP) - F(T_BITE + 0.20)))   # dragged flat while it steps back, swings down as it lifts
        q = q_lie.slerp(q_hang, u)
        off = (q.to_matrix() @ Vector((0, 0, band_r * 1.05)))     # the bitten point stays at the beak
        L = tip_w - off
        L.z = max(L.z, hp_c.z)                                      # slides on the table, never sinks into it
        key_hp(f, L, q, s0)
    sc.frame_set(F(T_ON))
    cy, cz = -0.0205, 0.0745
    Mh = pg.model.matrix_world @ Matrix.Translation((0, cy, cz))
    loc_on, q_on, scl_on = Mh.decompose()
    sc.frame_set(F(T_TOSS))
    loc_t0 = htab.location.copy()
    n = F(T_ON) - F(T_TOSS)
    for k in range(1, n + 1):                                      # tossed: arcs up, spins, shrinks to fit
        u = k / n
        sc.frame_set(F(T_TOSS) + k)
        Mh = pg.model.matrix_world @ Matrix.Translation((0, cy, cz))
        loc_on = Mh.to_translation()
        p = loc_t0 + (loc_on - loc_t0) * u + Vector((0, 0, 2.4 * 4 * u * (1 - u)))   # thrown high
        q = q_hang.slerp(Mh.to_quaternion(), smooth(u)) @ Quaternion((1, 0, 0), R(360) * u)   # tumbles once in the air
        key_hp(F(T_TOSS) + k, p, q, s0 + (scl_on[0] * HK - s0) * smooth(u))

    # ---------------- part 2: pigeon hops back to the bowl, eats to its music, looks at him, flies off
    EAT = Vector((1.85, -3.85, TABLE_TOP))
    yaw_e = R(-80)
    A = root_grab + back
    for k in range(0, 19):                                       # one hop back over to the bowl
        u = k / 18
        t = T_P1 + 0.14 + 0.25 * u
        p = A + (EAT - A) * smooth(u)
        an.kloc(pg.root, F(t), (p.x, p.y, TABLE_TOP + 0.45 * 4 * u * (1 - u)))
        an.krot(pg.root, F(t), (R(-8 + 10 * u), 0, yaw_h + (yaw_e - yaw_h) * smooth(u)))
    ev("step", T_P1 + 0.39)
    pecks = [5.40 + 0.115 * k for k in range(8)]
    order = sorted(range(len(kernels)), key=lambda i: -kernels[i].location.z)   # top of the heap goes first
    for k, t in enumerate(pecks):
        an.krot(pg.root, F(t), (R(24), 0, yaw_e))
        an.krot(pg.root, F(t + 0.055), (R(-6), R(6 if k % 2 else -6), yaw_e))   # head bobs to the music between pecks
        for i in order[k * 7:(k + 1) * 7]:
            an.kvis(kernels[i], F(t) - 1, True)
            an.kvis(kernels[i], F(t), False)
        ev("tick", t)
    an.krot(pg.root, F(6.40), (0, 0, yaw_e))
    an.krot(pg.root, F(6.78), (R(-6), 0, R(-25)))               # turns its head to look at him
    an.krot(pg.root, F(6.95), (R(-6), 0, R(-25)))
    an.kloc(pg.root, F(6.95), tuple(EAT))
    # flies off up and to the right with his headphones, wings beating
    P0f, P1f, P2f = EAT, EAT + Vector((1.2, -0.6, 2.6)), Vector((9.5, -2.0, 9.0))   # straight up first, clear of the bowl
    for f in range(F(7.00), F(T_END) + 1):
        t = (f - 1) / FPS
        u = (t - 7.0) / (T_END - 7.0)
        p = (1 - u) ** 2 * P0f + 2 * (1 - u) * u * P1f + u ** 2 * P2f
        pg.root.location = p
        w = smooth((u - 0.12) / 0.35)                            # rises first, then turns into the take-off
        pg.root.rotation_euler = (R(-6 - 9 * w), R(-20 * w), R(-25 + 105 * w))
        pg.root.keyframe_insert("location", frame=f)
        pg.root.keyframe_insert("rotation_euler", frame=f)
        pigeon_wings(pg, f, t, True, fl=7.0, span=smooth(u / 0.3))   # wings open as it rises clear of the bowl
    pigeon_wings(pg, F(7.00) - 1, 6.99, False)
    ev("flap", 7.0, t1=T_END, rate=7.0)
    ev("swoop", 7.02)

    # ---------------- camera: phone's-eye view of the bowl, hard cut to the wide shot, slow push in
    cam = bs.add_camera((0, 0, 0), (0, 0, 1), lens=34)
    an.key_cam(cam, F(0.0), (0.2, -2.0, 4.3), (0.2, -3.6, 2.9), lens=30)       # phone's-eye view
    an.key_cam(cam, F(T_CUT) - 1, (0.45, -2.25, 4.05), (0.15, -3.6, 2.9), lens=34)
    an.key_cam(cam, F(T_CUT), (0.6, -9.6, 7.4), (0.4, -2.0, 3.9), lens=36)
    an.key_cam(cam, F(T_PG_IN), (0.7, -9.1, 7.2), (0.5, -2.1, 3.8), lens=37)
    an.key_cam(cam, F(T_PG_LAND + 0.15), (-0.05, -10.2, 6.5), (-0.05, -3.1, 3.2), lens=31)   # eases down-left: keeps the pigeon and headphones in frame
    an.key_cam(cam, F(T_P1), (0.0, -9.9, 6.4), (0.0, -3.2, 3.2), lens=31)
    an.key_cam(cam, F(6.30), (0.3, -9.6, 6.5), (0.4, -3.0, 3.4), lens=32)
    an.key_cam(cam, F(6.72), (0.9, -7.6, 6.2), (0.8, -2.3, 3.9), lens=33)       # quick push in on his reaction
    an.key_cam(cam, F(T_END), (1.1, -8.0, 6.6), (1.0, -2.0, 4.6), lens=32)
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
