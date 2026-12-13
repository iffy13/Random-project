"""One Last Kernel - segment builders (hook, 2000, 2026, ending). The 2050 flood is shot_2050.py.

  python3 scene/segments.py build  <hook|2000|2026|end> <out_dir>
  python3 scene/segments.py render <hook|2000|2026|end> <out_dir> <start> <end> [W H samples]
Frames are 30 fps. Lengths: hook 60, 2000 150, 2026 120, 2050 150, end 120 (= 600 frames, 20 s).
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Euler, Vector

import anim as an
import build_scene as bs

LEN = {"hook": 60, "2000": 150, "2026": 120, "end": 120}
R = math.radians


def tip_world_offset(pg, rot_z):
    """Beak-tip offset from the pigeon root for a given yaw."""
    t = Vector(pg.tip.location)
    return Euler((0, 0, rot_z)).to_matrix() @ t


def snatch_kernel(sc, k, hand_c, pg, f):
    """At frame f the kernel switches from the hand to the pigeon's beak."""
    beak_c = k.constraints.new("COPY_LOCATION")
    beak_c.target = pg.tip
    hand_c.influence = 1.0
    hand_c.keyframe_insert("influence", frame=f - 1)
    hand_c.influence = 0.0
    hand_c.keyframe_insert("influence", frame=f)
    beak_c.influence = 0.0
    beak_c.keyframe_insert("influence", frame=f - 1)
    beak_c.influence = 1.0
    beak_c.keyframe_insert("influence", frame=f)
    an.const(k)


# =================================================================== HOOK
def build_hook():
    sc = an.era_scene("2000", frames=LEN["hook"])
    bs.build_room(table=True)
    h = an.Hero(loc=(1.2, 2.0, 0), rot_z=R(8))
    h.face(1, "scream")
    pg = an.Pigeon(kernel=True)
    pg.root.location = (0.1, -3.6, 2.52)
    pg.root.rotation_euler = (0, 0, R(-8))
    # hero panics: arms flail, body jitter
    for f in range(1, 61, 10):
        w = 8 if (f // 10) % 2 else -8
        h.pose(f, RArm=h.arm_up("R", 150 + w, out=8), LArm=h.arm_up("L", 150 - w, out=8), RForeArm=[], LForeArm=[])
        an.krot(h.root, f, (0, 0, R(8) + R(1.2) * (1 if (f // 10) % 2 else -1)))
    # pigeon stares at camera: small head bob + a bored blink-less tilt
    for f in range(1, 61, 10):
        s = 1 if (f // 10) % 2 else -1
        an.krot(pg.root, f, (R(3) * s, 0, R(-8) + R(3) * s))
        an.kloc(pg.root, f, (0.1, -3.6, 2.52 + (0.04 if s > 0 else 0)))
    cam = bs.add_camera((0, 0, 0), (0, 0, 1), lens=34)
    an.key_cam(cam, 1, (0.0, -7.3, 4.3), (0.55, -1.0, 3.5))
    an.key_cam(cam, 60, (0.15, -5.9, 4.25), (0.35, -1.2, 3.55))
    an.shake_cam(cam, 1, 60, 0.05, seed=3)
    return sc


# =================================================================== 2000
def build_2000():
    sc = an.era_scene("2000", frames=LEN["2000"])
    bs.build_room(table=False)
    hinge, glow, cav_glow = an.rig_microwave()
    h = an.Hero(loc=(-0.1, 1.75, 0), rot_z=R(0))
    h.face(1, "deadpan")
    P_BAG = Vector((-2.75, 2.45, 3.85))   # bag on the microwave plate
    # --- impatient waiting beside the microwave (frames 1-68): slow sway, glance at the microwave
    for f in range(1, 70, 20):
        s = 1 if (f // 20) % 2 else -1
        an.krot(h.root, f, (0, 0, R(1.8) * s))
        h.pose(f, Head=[((0, 0, 1), (-28 if (f // 40) % 2 == 0 else -8))], RArm=h.arm_down("R"), LArm=h.arm_down("L"),
               RForeArm=[], LForeArm=[])
    # microwave on: glow flickers; then a ding and the door swings open
    for f in range(2, 68, 3):
        v = 0.5 + 0.25 * math.sin(f)
        glow.default_value = v
        glow.keyframe_insert("default_value", frame=f)
        cav_glow.default_value = 0.0
        cav_glow.keyframe_insert("default_value", frame=f)
    glow.default_value = 0.0
    glow.keyframe_insert("default_value", frame=69)
    cav_glow.default_value = 0.0
    cav_glow.keyframe_insert("default_value", frame=69)
    cav_glow.default_value = 0.45         # light inside comes on as the door opens
    cav_glow.keyframe_insert("default_value", frame=74)
    hinge.rotation_euler = (0, 0, 0)
    hinge.keyframe_insert("rotation_euler", frame=69)
    hinge.rotation_euler = (0, 0, R(-100))
    hinge.keyframe_insert("rotation_euler", frame=78)
    # --- the bag is in the microwave; he reaches in with his left hand, grabs it, carries it back
    bag = bs.box("bag", (0.95, 0.35, 1.3), (0, 0, 0), bs.mat("bag", (0.93, 0.9, 0.78), 0.8), 0.06)
    stripe = bs.box("bag_stripe", (0.97, 0.37, 0.3), (0, 0, -0.2), bs.mat("bag_stripe", (0.88, 0.2, 0.2), 0.7), 0.03)
    flap = bs.box("bag_flap", (0.95, 0.06, 0.35), (0, 0, 0.78), bs.mat("bag_flap", (0.88, 0.2, 0.2), 0.7), 0.03)
    stripe.parent = bag
    flap.parent = bag
    an.kvis_tree(bag, 1, False)
    an.kvis_tree(bag, 74, True)
    an.kloc(bag, 74, tuple(P_BAG))
    h.pose(70, LArm=h.arm_down("L"), LForeArm=[])
    h.reach(76, "L", P_BAG + Vector((0.55, -0.35, 0.0)), pole=(0.3, 0.5, -1.0))   # arm goes out toward the microwave
    h.reach(86, "L", P_BAG, pole=(0.3, 0.5, -1.0))                                  # hand arrives at the bag
    c_bag = bag.constraints.new("COPY_LOCATION")
    probe_L = h.probe("L", 0.8)
    c_bag.target = probe_L
    c_bag.use_offset = False
    carry = Vector((-0.4, 0.95, 3.7))
    h.reach(100, "L", carry, pole=(0.0, 0.3, -1.0))                                  # carries it to his chest
    h.reach(108, "L", carry, pole=(0.0, 0.3, -1.0))
    h.reach(118, "L", Vector((-1.3, 1.5, 2.4)), pole=(-0.6, 0.2, -1.0))             # lowers it to his side
    # bag follows the hand only after the grab frame (influence switch), starting exactly where the hand is
    sc.frame_set(87)
    hp = Vector(probe_L.matrix_world.translation)
    c_bag.influence = 0.0
    c_bag.keyframe_insert("influence", frame=86)
    c_bag.influence = 1.0
    c_bag.keyframe_insert("influence", frame=87)
    bag.location = tuple(P_BAG)
    bag.keyframe_insert("location", frame=86)
    bag.location = tuple(P_BAG - hp)   # unused while constraint is not in offset mode; keep key for clarity
    an.const(bag)
    c_bag.use_offset = True
    c_bag_off = P_BAG - hp
    bag.location = tuple(c_bag_off)
    bag.keyframe_insert("location", frame=87)
    an.const(bag)
    an.krot(flap, 99, (0, 0, 0))
    an.krot(flap, 104, (R(-120), 0, 0))
    # --- right hand pulls the kernel out of the bag mouth, then raises it like treasure
    sc.frame_set(104)
    mouth = Vector(bag.matrix_world.translation) + Vector((0, 0, 0.75))
    h.pose(96, RArm=h.arm_down("R"), RForeArm=[])
    h.reach(106, "R", mouth + Vector((0.0, -0.1, 0.1)), pole=(0.3, 0.3, -1.0))
    h.reach(110, "R", mouth + Vector((0.0, -0.1, 0.1)), pole=(0.3, 0.3, -1.0))
    h.reach(122, "R", Vector((0.9, 1.2, 5.25)), pole=(0.5, 0.3, -1.0))             # overhead
    h.reach(124, "R", Vector((0.9, 1.2, 5.25)), pole=(0.5, 0.3, -1.0))
    k = an.kernel("kernel", scale=0.42, sub=2, mat_idx=0)
    k.location = (0, 0, 0.5)
    c_h = h.hand_attach(k, "R", 0.9)
    c_h.use_offset = True
    an.kvis(k, 1, False)
    an.kvis(k, 108, True)
    an.kscale(k, 107, 0.05)
    an.kscale(k, 111, 0.42)
    an.const(k) if False else None
    h.face(114, "closed")                                          # eyes shut to savour the moment
    # --- pigeon snatches it at frame 128
    pg = an.Pigeon(kernel=False)
    sc.frame_set(128)
    kpos = Vector(k.matrix_world.translation)
    yaw = R(-90)
    snatch = kpos - tip_world_offset(pg, yaw)
    pg.root.rotation_euler = (0, 0, yaw)
    an.kloc(pg.root, 114, (10.0, 1.2, 9.0))
    an.krot(pg.root, 114, (R(10), 0, yaw))
    an.kloc(pg.root, 128, tuple(snatch))
    an.krot(pg.root, 128, (R(-8), 0, yaw))
    an.kloc(pg.root, 144, (-10.0, 0.5, 8.0))
    an.krot(pg.root, 144, (R(12), 0, yaw))
    pg.fold(113)
    pg.flap(114, 144, period=4, lift=60)
    an.kvis_tree(pg.root, 1, False)
    an.kvis_tree(pg.root, 113, True)
    snatch_kernel(sc, k, c_h, pg, 128)
    h.face(138, "sad")
    h.reach(142, "R", Vector((0.9, 1.2, 5.25)), pole=(0.5, 0.3, -1.0))
    h.pose(150, RArm=h.arm_down("R"), RForeArm=[])
    cam = bs.add_camera((0, 0, 0), (0, 0, 1), lens=30)
    an.key_cam(cam, 1, (-0.4, -10.8, 5.0), (-0.6, 1.5, 4.0))
    an.key_cam(cam, 150, (-0.1, -9.8, 5.1), (-0.3, 1.5, 4.2))
    an.shake_cam(cam, 1, 150, lambda f: 0.0 if f < 124 else (0.10 if f < 136 else 0.0), seed=5, hz_scale=2.0)
    return sc


# =================================================================== 2026
def build_2026():
    sc = an.era_scene("2026", frames=LEN["2026"])
    bs.build_room(table=True)
    # shuttered window on the back wall: "every window shut"
    frame = bs.mat("win_frame", (0.35, 0.25, 0.18), 0.5)
    slat = bs.mat("win_slat", (0.82, 0.8, 0.74), 0.5)
    bs.box("win_frame", (2.8, 0.2, 3.4), (3.8, 4.7, 6.6), frame, 0.05)
    for i in range(8):
        bs.box(f"win_slat{i}", (2.5, 0.12, 0.3), (3.8, 4.55, 5.2 + i * 0.4), slat, 0.03)
    # table: bowl, headphones
    table_top = 2.525
    bowl, kernels = an.make_bowl(n_kernels=55, loc=(0.2, -3.6, table_top), radius=0.85)
    htab = bs.empty("hp_table", (-1.2, -4.0, table_top + 0.2))
    htab.scale = (55, 55, 55)
    htab.rotation_euler = (R(90), 0, R(15))
    an.make_headphones_on(htab)
    h = an.Hero(loc=(0.0, -0.4, 0), rot_z=0)
    h.face(1, "smile")
    phone = an.make_phone()
    c_p = h.hand_attach(phone, "R", 0.85)
    c_p.use_offset = True
    phone.location = (0.1, -0.35, 0.35)
    phone.rotation_euler = (R(-8), 0, 0)
    # hero films: both arms forward/up toward the bowl (frames 1-100), then lowers the phone
    for f in range(1, 101, 10):
        s = 1 if (f // 10) % 2 else -1
        h.pose(f, RArm=h.arm_fwd("R", 78 + s), LArm=h.arm_fwd("L", 55), RForeArm=[((1, 0, 0), -30)], LForeArm=[((1, 0, 0), -25)])
        an.krot(h.root, f, (0, 0, R(1.5) * s))
    h.pose(104, RArm=h.arm_fwd("R", 20), LArm=h.arm_down("L"), RForeArm=[], LForeArm=[])
    h.pose(112, RArm=h.arm_down("R"), LArm=h.arm_down("L"))
    h.face(106, "deadpan")
    # time passes: light dims & goes orange, popcorn goes cold
    key = bpy.data.lights["key"]
    for f, e, col in ((36, 420, (1.0, 0.97, 0.92)), (100, 160, (1.0, 0.62, 0.35))):
        key.energy = e
        key.color = col
        key.keyframe_insert("energy", frame=f)
        key.keyframe_insert("color", frame=f)
    cold = bpy.data.materials["popcorn_a"].node_tree.nodes["Principled BSDF"].inputs["Base Color"]
    cold.default_value = (1.0, 0.93, 0.7, 1)
    cold.keyframe_insert("default_value", frame=36)
    cold.default_value = (0.78, 0.86, 0.95, 1)
    cold.keyframe_insert("default_value", frame=100)
    # pigeon sneaks in and lands at the table
    pg = an.Pigeon(kernel=False)
    yaw_in = R(-90)
    pg.fold(1)
    an.kvis_tree(pg.root, 1, False)
    an.kvis_tree(pg.root, 52, True)
    an.kloc(pg.root, 52, (9.0, -3.3, 8.5))
    an.krot(pg.root, 52, (R(10), 0, R(-100)))
    pg.flap(52, 70, period=4, lift=60)
    an.kloc(pg.root, 68, (2.2, -3.5, table_top + 0.9))
    an.krot(pg.root, 68, (R(-12), 0, R(-100)))
    an.kloc(pg.root, 72, (1.3, -3.7, table_top))
    an.krot(pg.root, 72, (0, 0, R(-75)))
    pg.fold(73)
    # steals the headphones, then eats (pecking bowl) until the end
    hp = an.make_headphones(pg.model)
    for part in hp:
        an.kvis(part, 1, False)
        an.kvis(part, 76, True)
    for part in htab.children_recursive:
        an.kvis(part, 1, True)
        an.kvis(part, 76, False)
    for i, f in enumerate(range(78, 121, 8)):
        an.krot(pg.root, f, (R(30), 0, R(-75)))
        an.krot(pg.root, f + 4, (R(-4), 0, R(-75)))
        an.kloc(pg.root, f, (1.3, -3.7, table_top))
        if i < len(kernels):
            an.kvis(kernels[i], f - 1, True)
            an.kvis(kernels[i], f + 3, False)
    # camera: phone POV for the first 35 frames, then wide shot
    cam = bs.add_camera((0, 0, 0), (0, 0, 1), lens=34)
    an.key_cam(cam, 1, (0.2, -1.1, 4.6), (0.2, -3.6, 3.0), lens=38)
    an.key_cam(cam, 35, (0.25, -1.2, 4.55), (0.2, -3.6, 3.0), lens=38)
    an.key_cam(cam, 36, (0.5, -9.5, 7.2), (0.2, -1.5, 3.4), lens=34)
    an.key_cam(cam, 120, (0.6, -8.6, 6.8), (0.3, -1.7, 3.4), lens=34)
    an.const(cam)  # hard cut at 36 (cuts both camera and lens)
    cam.animation_data.action  # keep
    for fc in bs.fcurves(cam.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT" if kp.co[0] in (35,) else "LINEAR"
    an.shake_cam(cam, 1, 120, 0.03, seed=9)
    return sc


# =================================================================== ENDING
def build_end():
    sc = an.era_scene("2050", frames=LEN["end"])
    bs.build_room(table=False)
    # wall with a breakable panel behind the hero
    wall = bpy.data.objects["wall_back"]
    bpy.data.objects.remove(wall, do_unlink=True)
    wm = bs.mat("wall2", (0.93, 0.86, 0.68), 0.85)
    bs.box("wl", (16.5, 0.3, 12), (-6.75, 5.0, 6), wm, 0)   # x -15..1.5
    bs.box("wr", (10.5, 0.3, 12), (9.75, 5.0, 6), wm, 0)    # x 4.5..15
    bs.box("wb", (3.0, 0.3, 5), (3.0, 5.0, 2.5), wm, 0)     # under the hole (z 0..5)
    bs.box("wt", (3.0, 0.3, 4), (3.0, 5.0, 10.0), wm, 0)    # above the hole (z 8..12)
    panel = bs.box("wall_panel", (3.0, 0.3, 3.0), (3.0, 5.0, 6.5), wm, 0)
    # popcorn heap around the hero (static), hero stands in it up to the knees
    rnd = random.Random(11)
    mats = an.popcorn_mats()
    meshes = [an.popcorn_mesh("ep_a", 1, mats[0], 1), an.popcorn_mesh("ep_b", 2, mats[1], 1), an.popcorn_mesh("ep_c", 3, mats[0], 1)]
    col = bpy.data.collections.new("heap")
    sc.collection.children.link(col)
    for i in range(1300):
        r = 6.5 * math.sqrt(rnd.random())
        a = rnd.uniform(0, 6.28)
        surf = 3.0 * math.exp(-(r / 4.8) ** 2)
        z = max(0.2, surf - rnd.random() ** 2 * 1.6)
        o = bpy.data.objects.new(f"hk{i}", meshes[i % 3])
        col.objects.link(o)
        s = rnd.uniform(0.5, 0.75)
        o.scale = (s, s, s)
        o.rotation_euler = (rnd.uniform(0, 6.28), rnd.uniform(0, 6.28), rnd.uniform(0, 6.28))
        o.location = (math.cos(a) * r + 0.3, math.sin(a) * r - 0.2, z)
    h = an.Hero(loc=(0.3, -0.2, 1.8), rot_z=0)
    h.face(1, "closed")
    # holding the one perfect kernel high
    k = an.kernel("perfect", scale=0.5, sub=2, mat_idx=0)
    k.location = (0, 0, 0.55)
    c_h = h.hand_attach(k, "R", 0.9)
    c_h.use_offset = True
    glow_m, _ = an.emissive("perfect_glow", (1.0, 0.95, 0.75), 0.6)
    k.data.materials[0] = glow_m
    for f in range(1, 62, 8):
        w = 5 if (f // 8) % 2 else -5
        h.pose(f, RArm=h.arm_up("R", 150 + w, out=-8), LArm=[((0, 1, 0), -h.sd["R"] * 62)], RForeArm=[], LForeArm=[],
               Head=[((1, 0, 0), -18)])
    # robot pigeon bursts through the wall at frame 46 and grabs the kernel at 62
    pg = an.Pigeon(robot=True, kernel=False)
    sc.frame_set(62)
    kpos = Vector(k.matrix_world.translation)
    yaw = R(-90)   # facing screen-left: bursts in from the right, sweeps across, exits left
    snatch = kpos - tip_world_offset(pg, yaw)
    pg.fold(1)
    an.kvis_tree(pg.root, 1, False)
    an.kvis_tree(pg.root, 44, True)
    an.kloc(pg.root, 44, (8.0, 9.5, 7.4))
    an.krot(pg.root, 44, (R(8), 0, yaw))
    an.kloc(pg.root, 52, (3.0, 5.0, 6.9))
    an.krot(pg.root, 52, (R(4), 0, yaw))
    an.kloc(pg.root, 62, tuple(snatch))
    an.krot(pg.root, 62, (R(-6), 0, yaw))
    an.kloc(pg.root, 82, (-10.0, -2.5, 8.0))
    an.krot(pg.root, 82, (R(-10), 0, yaw))
    pg.flap(44, 82, period=4, lift=55, mech=True)
    snatch_kernel(sc, k, c_h, pg, 62)
    # wall panel blasts away
    an.kloc(panel, 45, (3.0, 5.0, 6.5))
    an.kloc(panel, 49, (3.0, 11.0, 6.5))
    an.kscale(panel, 45, 1.0)
    an.kscale(panel, 49, 1.0)
    an.kvis(panel, 44, True)
    an.kvis(panel, 49, False)
    # hero: realises the kernel is gone, then stares into the camera
    h.face(63, "sad")
    h.pose(66, RArm=h.arm_up("R", 150, out=-8), Head=[((1, 0, 0), -18)])
    h.pose(76, RArm=h.arm_down("R"), LArm=h.arm_down("L"), RForeArm=[], LForeArm=[], Head=[])
    h.face(86, "deadpan")
    cam = bs.add_camera((0, 0, 0), (0, 0, 1), lens=38)
    an.key_cam(cam, 1, (1.1, -8.6, 5.8), (1.0, 0.0, 5.4), lens=36)
    an.key_cam(cam, 84, (1.1, -8.6, 5.8), (1.0, 0.0, 5.4), lens=36)
    an.key_cam(cam, 120, (0.5, -5.0, 6.2), (0.4, 0.0, 6.1), lens=40)
    an.shake_cam(cam, 40, 62, lambda f: 0.5 if 44 <= f <= 56 else 0.0, seed=2, hz_scale=2.5)
    return sc


BUILDERS = {"hook": build_hook, "2000": build_2000, "2026": build_2026, "end": build_end}


def main():
    mode, name, out = sys.argv[1:4]
    os.makedirs(out, exist_ok=True)
    blend = os.path.join(out, f"seg_{name}.blend")
    if mode == "build":
        BUILDERS[name]()
        bpy.ops.wm.save_as_mainfile(filepath=blend)
        print("saved", blend)
    else:
        a, b = int(sys.argv[4]), int(sys.argv[5])
        w, h, s = (int(x) for x in sys.argv[6:9]) if len(sys.argv) >= 9 else (540, 960, 12)
        bpy.ops.wm.open_mainfile(filepath=blend)
        sc = bpy.context.scene
        sc.render.resolution_x, sc.render.resolution_y = w, h
        sc.cycles.samples = s
        sc.frame_start, sc.frame_end = a, b
        sc.render.filepath = os.path.join(out, f"{name}_")
        sc.render.use_overwrite = False
        sc.render.use_placeholder = True
        import time
        t = time.time()
        bpy.ops.render.render(animation=True)
        print("rendered", b - a + 1, "frames in", round(time.time() - t, 1), "s")


if __name__ == "__main__":
    main()
