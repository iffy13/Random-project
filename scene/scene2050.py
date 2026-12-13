"""Scene 2050 at 100 fps, same soft rubbery style as scene2000.py / scene2026.py.

  python3 scene/scene2050.py build  <out_dir>
  python3 scene/scene2050.py render <out_dir> <start> <end> [W H samples]

Neon future kitchen. He taps the snack button; it won't stop: popcorn erupts out of it and rains from the
ceiling, and the room floods up to his chin while he flails. Buried, he fishes out ONE kernel and holds it up,
delighted (one last kernel) - and a robot pigeon zooms in and snatches it. Sad face, he sinks a little.

The flood is not a physics bake: a solid popcorn "sea" (cream block + a carpet of kernels on its surface)
rises on a curve, the spray from the button is ballistic and each kernel disappears as it lands in the sea.
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector

import anim as an
import build_scene as bs
import scene2000 as s2k
import scene2026 as s26
import shot_2050 as old

FPS = s2k.FPS
F, R, smooth, lerp, ev, EVENTS = s2k.F, s2k.R, s2k.smooth, s2k.lerp, s2k.ev, s2k.EVENTS
LAT, FWD, UP = s2k.LAT, s2k.FWD, s2k.UP
T_END = 4.6
NF = int(round(T_END * FPS))

T_TAP = (0.32, 0.55)                  # two taps on the button
T_ERUPT = 0.80                        # it won't stop
T_FLOOD0, T_FLOOD1 = 0.95, 2.90       # popcorn level rises from the floor to his chin
T_PICK, T_HOLD = 3.00, 3.30           # fishes out one kernel, holds it up
T_PG_IN, T_SNATCH = 3.50, 3.86        # robot pigeon zooms in, snatches it
T_SINK = 4.20
HERO = Vector((0.0, 0.0, 0.0))
BTN = Vector((1.55, -1.55, 2.95))     # top of the button
CHIN = 3.30                           # popcorn ends up to his armpits: face and arms stay out
REST_OUT = s2k.REST_OUT


def level(t):
    """Popcorn sea surface height."""
    u = smooth((t - T_FLOOD0) / (T_FLOOD1 - T_FLOOD0))
    return -0.3 + (CHIN + 0.3) * (1 - (1 - u) ** 1.6)


def arm(h, side, raise_fwd=0.0, out=0.0):
    return [(FWD, h.sd[side] * (h.arms_down + REST_OUT + out)), (LAT, -raise_fwd)]


def build(w=270, h_=480, samples=6):
    sc = an.era_scene("2050", w, h_, samples, frames=NF, fps=FPS)
    bs.build_room(table=False)
    neon = an.emissive("neon", (0.2, 0.9, 1.0), 3.0)[0]
    bs.box("neon_strip", (14, 0.1, 0.18), (0, 4.8, 8.2), neon, 0.02)
    pink = an.emissive("neon_pink", (1.0, 0.25, 0.8), 2.5)[0]
    bs.box("neon_strip2", (14, 0.1, 0.12), (0, 4.8, 2.0), pink, 0.02)
    bs.box("wall_front", (30, 0.3, 12), (0, -13.0, 6), bpy.data.materials["wall"], 0)

    # hover pedestal with the big snack button
    base = bs.mat("ped", (0.85, 0.88, 0.92), 0.25, 0.1)
    bs.box("pedestal", (1.0, 1.0, 2.5), (BTN.x, BTN.y, 1.25), base, 0.08)
    bs.box("ped_top", (1.5, 1.5, 0.2), (BTN.x, BTN.y, 2.6), base, 0.06)
    red = bs.mat("btn_red", (0.9, 0.05, 0.05), 0.25)
    bsdf = red.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Emission Color"].default_value = (1.0, 0.1, 0.05, 1)
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.45, depth=0.25)
    button = bpy.context.object
    button.name = "button"
    bs._finish(button, red)
    button.location = (BTN.x, BTN.y, BTN.z - 0.12)
    em = bsdf.inputs["Emission Strength"]
    for t, e in ((0.0, 0.3), (T_TAP[0], 3.0), (T_TAP[0] + 0.08, 0.3), (T_TAP[1], 3.0), (T_ERUPT, 8.0), (T_ERUPT + 0.1, 4.0)):
        em.default_value = e
        em.keyframe_insert("default_value", frame=F(t))
    for t in T_TAP:                                         # the button dips when pressed
        an.kloc(button, F(t) - 3, (BTN.x, BTN.y, BTN.z - 0.12))
        an.kloc(button, F(t), (BTN.x, BTN.y, BTN.z - 0.20))
        an.kloc(button, F(t) + 5, (BTN.x, BTN.y, BTN.z - 0.12))
        ev("tick", t)
    ev("ding", T_ERUPT)

    # ---------------- hero
    h = an.Hero(loc=tuple(HERO), rot_z=0, arms_down=24)
    sc.render.fps, sc.render.fps_base = FPS, 1.0
    h.face(1, "smile")
    ARMD = {s: [(FWD, h.sd[s] * (h.arms_down + REST_OUT))] for s in "RL"}
    for s in "RL":
        h.fk(1, [s + "Arm", s + "ForeArm"], [ARMD[s], [(LAT, -8)]])
    # taps the button (screen-right hand), little bounce of excitement
    above = BTN + Vector((0.0, 0.05, 0.45))
    h.reach(F(0.10), "R", above + Vector((0.2, 0.2, 0.3)), pole=(1.0, 0.3, -1.0))
    for t in T_TAP:
        h.reach(F(t) - 8, "R", above, pole=(1.0, 0.3, -1.0))
        h.reach(F(t), "R", BTN + Vector((0, 0.05, 0.12)), pole=(1.0, 0.3, -1.0))
        h.reach(F(t) + 8, "R", above, pole=(1.0, 0.3, -1.0))
    for t, sq in ((0.0, 1.0), (0.3, 0.97), (0.45, 1.03), (0.6, 0.98), (0.75, 1.0)):
        h.scale_key(F(t), "Spine", (2 - sq, sq, 2 - sq))
    # the eruption: startled stretch, then panic - both arms up above the rising popcorn, flailing
    h.face(F(T_ERUPT + 0.08), "scream")
    h.scale_key(F(T_ERUPT + 0.05), "Spine", (0.95, 1.08, 0.95))
    h.scale_key(F(T_ERUPT + 0.25), "Spine", (1.0, 1.0, 1.0))
    t = T_ERUPT + 0.12
    k = 0
    while t <= T_PICK - 0.42:
        wob = 16 * math.sin(k * 1.9)
        for s, sg in (("R", 1), ("L", -1)):
            h.fk(F(t), [s + "Arm", s + "ForeArm"], [arm(h, s, 160 + sg * wob * 0.6, -14 + wob * 0.4), [(LAT, -18 - abs(wob) * 0.6)]])
        h.fk(F(t), ["Head"], [[(UP, wob * 0.5), (LAT, -6)]])
        t += 0.12
        k += 1
    ev("swoop", T_ERUPT + 0.1, t1=T_FLOOD1)
    # buried to the chin: fishes ONE kernel out of the popcorn and holds it up by his face, delighted
    last = an.kernel("last_kernel", scale=0.42, sub=2, mat_idx=0)
    pick_from = Vector((1.0, -1.0, level(T_PICK) + 0.1))
    hold = Vector((1.35, -1.65, 4.75))                  # by his face
    h.fk(F(T_PICK - 0.15), ["LArm", "LForeArm"], [arm(h, "L", 150, -10), [(LAT, -20)]])
    h.reach(F(T_PICK - 0.30), "R", pick_from + Vector((0.3, 0, 0.5)), pole=(1.0, 0.3, -1.0))   # brings the hand down in good time
    h.reach(F(T_PICK), "R", pick_from, pole=(1.0, 0.3, -1.0))
    h.reach(F(T_HOLD), "R", hold, pole=(1.0, 0.0, -1.0))
    h.reach(F(T_SNATCH + 0.30), "R", hold + Vector((0.05, 0, -0.05)), pole=(1.0, 0.0, -1.0))
    h.reach(F(T_SINK + 0.2), "R", hold + Vector((0.1, 0, -0.55)), pole=(1.0, 0.0, -1.0))
    h.fk(F(T_HOLD), ["LArm", "LForeArm"], [arm(h, "L", 120, -10), [(LAT, -30)]])
    h.fk(F(T_SINK + 0.2), ["LArm", "LForeArm"], [arm(h, "L", 100, -10), [(LAT, -30)]])
    h.fk(F(T_HOLD), ["Head"], [[(UP, 18), (LAT, 4)]])        # looks at it lovingly
    h.face(F(T_PICK + 0.05), "smile")
    ev("kernel_pop", T_PICK)
    c_hand = h.hand_attach(last, "R", 0.9)
    c_hand.use_offset = False
    an.kvis(last, 1, False)
    an.kvis(last, F(T_PICK), True)
    # sad sink at the end
    h.face(F(T_SNATCH + 0.12), "deadpan")
    h.face(F(T_SINK), "sad")
    h.fk(F(T_SNATCH + 0.12), ["Head"], [[(UP, 0), (LAT, 0)]])
    an.kloc(h.root, F(T_SINK), tuple(HERO))
    an.kloc(h.root, F(T_END), tuple(HERO + Vector((0, 0, -0.35))))
    ev("sad", T_SINK)

    # smooth the arms before anything is aimed at his hand (the pigeon targets the kernel in it)
    print("quaternion sign flips repaired:", an.fix_rotation_keys(h.arm), "| speed-limit passes:", an.limit_arm_speed(h.arm, max_deg=4.0, iters=600))

    # ---------------- the popcorn sea: cream block + a carpet of kernels on its surface, rising
    mats = an.popcorn_mats()
    meshes = [old.popcorn_mesh("pc_a", 1, mats[0]), old.popcorn_mesh("pc_b", 2, mats[1]), old.popcorn_mesh("pc_c", 3, mats[0])]
    sea = bs.empty("sea_top", (0, 0, level(0)))
    block = bs.box("sea_block", (16, 12.5, 1.0), (0, 0, 0), bs.mat("popcorn_fill", (0.98, 0.92, 0.70), 0.9), 0.0)
    rnd = random.Random(50)
    col = bpy.data.collections.new("sea")
    sc.collection.children.link(col)
    xs = [-7.4 + 0.44 * i for i in range(35)]
    ys = [-6.2 + 0.44 * j for j in range(25)]
    for x in xs:
        for y in ys:
            if abs(x) < 1.25 and abs(y) < 0.7:              # leave room for his body
                continue
            o = bpy.data.objects.new(f"seak_{x:.2f}_{y:.2f}", meshes[rnd.randrange(3)])
            col.objects.link(o)
            o.parent = sea
            s = rnd.uniform(0.40, 0.58)
            o.scale = (s, s, s)
            o.location = (x + rnd.uniform(-0.15, 0.15), y + rnd.uniform(-0.15, 0.15), rnd.uniform(-0.12, 0.10))
            o.rotation_euler = (rnd.uniform(0, 6.3), rnd.uniform(0, 6.3), rnd.uniform(0, 6.3))
    t = 0.0
    while t <= T_END + 1e-6:
        L = level(t)
        sea.location = (0, 0, L)
        sea.keyframe_insert("location", frame=F(t))
        hgt = max(0.01, L + 0.3)
        block.scale = (1, 1, hgt)
        block.location = (0, -0.6, L - hgt / 2 - 0.05)
        block.keyframe_insert("scale", frame=F(t))
        block.keyframe_insert("location", frame=F(t))
        t += 0.05
    an.kvis_tree(sea, 1, False)
    an.kvis(block, 1, False)
    an.kvis_tree(sea, F(T_FLOOD0) + 4, True)
    an.kvis(block, F(T_FLOOD0) + 4, True)
    # spray out of the button + rain from the ceiling; each kernel vanishes when it lands in the sea
    for i in range(220):
        spray = i < 120
        o = bpy.data.objects.new(f"fly{i:03d}", meshes[i % 3])
        col.objects.link(o)
        s = rnd.uniform(0.38, 0.55)
        o.scale = (s, s, s)
        if spray:
            t0 = T_ERUPT + 0.02 + (T_FLOOD1 - 0.6 - T_ERUPT) * (i / 120)
            p0 = BTN + Vector((0, 0, 0.2))
            a = rnd.uniform(0, 2 * math.pi)
            v = Vector((math.cos(a) * rnd.uniform(1.5, 4.0), max(-1.2, math.sin(a) * rnd.uniform(1.0, 3.0)), rnd.uniform(8.0, 13.0)))   # never toward the lens
        else:
            t0 = T_ERUPT + 0.15 + (T_FLOOD1 - T_ERUPT) * rnd.random()
            p0 = Vector((rnd.uniform(-6.5, 6.5), rnd.uniform(-3.0, 4.0), 11.5))   # not right in front of the lens
            v = Vector((0, 0, -rnd.uniform(9, 14)))
        g = -22.0
        an.kvis(o, 1, False)
        an.kvis(o, F(t0), True)
        tt = t0
        spin = Vector((rnd.uniform(-9, 9), rnd.uniform(-9, 9), rnd.uniform(-9, 9)))
        while True:
            dt = tt - t0
            p = p0 + v * dt + Vector((0, 0, 0.5 * g * dt * dt))
            o.location = p
            o.rotation_euler = tuple(spin * dt)
            o.keyframe_insert("location", frame=F(tt))
            o.keyframe_insert("rotation_euler", frame=F(tt))
            if (p.z < level(tt) and dt > 0.05) or tt > T_END:
                an.kvis(o, F(tt), False)
                break
            tt += 0.03

    # ---------------- robot pigeon: zooms in, snatches the kernel from his fingers, zooms off
    pg = an.Pigeon(robot=True, kernel=False)
    an.kvis_tree(pg.root, 1, False)
    an.kvis_tree(pg.root, F(T_PG_IN), True)
    sc.frame_set(F(T_SNATCH))
    kp = Vector(last.matrix_world.translation)
    yaw = R(-90)
    from mathutils import Euler
    tipl = Vector(pg.tip.location)
    dive = R(38)                                               # dives beak-first so its body stays above the popcorn
    pg.root.location, pg.root.rotation_euler = (0, 0, 0), (R(8) + dive, R(-15), yaw)   # its exact pose at the snatch
    bpy.context.view_layer.update()
    S = kp - (pg.tip.matrix_world.translation - pg.root.matrix_world.translation)
    pts = [(T_PG_IN, Vector((10.0, -1.5, 9.0))), (T_SNATCH - 0.12, S + Vector((1.4, -0.3, 1.1))), (T_SNATCH, S),
           (T_SNATCH + 0.25, S + Vector((1.6, -0.5, 1.9))), (T_END, Vector((11.0, -2.5, 10.5)))]   # back out the way it came, not across his face
    for f in range(F(T_PG_IN), F(T_END) + 1):
        t = (f - 1) / FPS
        for (ta, Pa), (tb, Pb) in zip(pts, pts[1:]):
            if ta <= t <= tb:
                u = smooth((t - ta) / (tb - ta)) if tb - ta > 0.2 else (t - ta) / (tb - ta)
                p = Pa + (Pb - Pa) * u
                break
        pg.root.location = p
        dv = dive * (1 - smooth(abs(t - T_SNATCH) / 0.18))
        yw = yaw if t <= T_SNATCH else yaw + R(180) * smooth((t - T_SNATCH) / 0.20)   # wheels round to leave
        pg.root.rotation_euler = (R(8) + dv, R(-15 if t < T_SNATCH else 15), yw)
        pg.root.keyframe_insert("location", frame=f)
        pg.root.keyframe_insert("rotation_euler", frame=f)
        s26.pigeon_wings(pg, f, t, True, fl=9.0)
    # the kernel goes from his fingers to the beak
    cB = last.constraints.new("COPY_LOCATION")
    cB.target = pg.tip
    cB.influence = 0.0
    cB.keyframe_insert("influence", frame=F(T_SNATCH) - 5)        # the beak plucks it over a few frames (no pop)
    cB.influence = 1.0
    cB.keyframe_insert("influence", frame=F(T_SNATCH))
    ev("flap", T_PG_IN, t1=T_END, rate=9.0)
    ev("swoop", T_PG_IN + 0.05)
    ev("snatch", T_SNATCH)

    # ---------------- camera: front, rises with the flood, pushes in for the last-kernel beat
    cam = bs.add_camera((0, 0, 0), (0, 0, 1), lens=32)
    an.key_cam(cam, F(0.0), (0.6, -11.5, 5.0), (0.5, 0.0, 3.4), lens=32)
    an.key_cam(cam, F(T_ERUPT), (0.6, -11.5, 5.2), (0.5, 0.0, 3.6), lens=32)
    an.key_cam(cam, F(T_FLOOD1), (0.5, -10.5, 6.6), (0.4, 0.0, 4.6), lens=33)
    an.key_cam(cam, F(T_HOLD), (1.0, -8.6, 6.3), (0.9, 0.0, 4.6), lens=33)
    an.key_cam(cam, F(T_END), (0.9, -8.8, 6.4), (0.8, 0.0, 4.6), lens=33)
    an.FPS = FPS
    an.shake_cam(cam, F(T_ERUPT), F(T_FLOOD1), 0.06, seed=50)
    return sc


def main():
    mode, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    blend = os.path.join(out, "scene2050.blend")
    if mode == "build":
        w, h_, s = (int(x) for x in sys.argv[3:6]) if len(sys.argv) >= 6 else (270, 480, 6)
        build(w, h_, s)
        with open(os.path.join(out, "events_2050.json"), "w") as fh:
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
