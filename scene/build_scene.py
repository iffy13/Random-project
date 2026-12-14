"""One Last Kernel - scene builder (Blender / bpy).

Builds the hero (classic blocky avatar with swept bacon hair, black jacket over a
blue motorbike shirt, dark pants, white shoes), the pigeon and the kitchen room.
Units: 1 unit = 1 "stud". The hero faces -Y, the camera looks along +Y.
"""
import math
import os
import random

import bpy
from mathutils import Euler, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")


# ----------------------------------------------------------------- helpers
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, color, rough=0.45, metallic=0.0, spec=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = spec
    return m


def tex_mat(name, path, rough=0.5, alpha=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(path)
    t.interpolation = "Smart"
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    if alpha:
        nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    b.inputs["Roughness"].default_value = rough
    return m


def speckle_mat(name, dark, light, scale=90):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = 6
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].color = (*dark, 1)
    r.color_ramp.elements[0].position = 0.42
    r.color_ramp.elements[1].color = (*light, 1)
    r.color_ramp.elements[1].position = 0.62
    nt.links.new(n.outputs["Fac"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.8
    return m


def place(o, loc, rot=(0, 0, 0)):
    o.location = loc
    o.rotation_euler = rot


def _finish(o, m, smooth=True):
    if m:
        o.data.materials.append(m)
    if smooth:
        for p in o.data.polygons:
            p.use_smooth = True
    return o


def _apply(o, kind, **kw):
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    mod = o.modifiers.new(kind, kind)
    for k, v in kw.items():
        setattr(mod, k, v)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    o.select_set(False)


def box(name, size, loc, m, bevel=0.06, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        _apply(o, "BEVEL", width=bevel, segments=4, limit_method="NONE")
    _finish(o, m)
    place(o, loc, rot)
    if parent:
        o.parent = parent
    return o


def ell(name, radii, loc, m, rot=(0, 0, 0), parent=None, seg=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2)
    o = bpy.context.object
    o.name = name
    o.scale = radii
    bpy.ops.object.transform_apply(scale=True)
    _finish(o, m)
    place(o, loc, rot)
    if parent:
        o.parent = parent
    return o


def strand(name, a, b, width, thick, m, parent):
    """Flattened ellipsoid running from point a to point b."""
    a, b = Vector(a), Vector(b)
    d = b - a
    o = ell(name, (thick, width, d.length / 2), (a + b) / 2, m, parent=parent, seg=16)
    q = d.to_track_quat("Z", "Y")
    o.rotation_euler = q.to_euler()
    return o


def empty(name, loc=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    e.location = loc
    bpy.context.scene.collection.objects.link(e)
    return e


# ------------------------------------------------------------------- hero
def build_hero(face="smile"):
    root = empty("Hero")
    white = mat("skin_white", (0.86, 0.86, 0.85), 0.42)
    black = mat("jacket_black", (0.010, 0.010, 0.012), 0.6)
    blue = mat("shirt_blue", (0.09, 0.40, 0.66), 0.55)
    shoe = mat("shoe_white", (0.9, 0.9, 0.9), 0.35)
    sole = mat("sole_black", (0.02, 0.02, 0.02), 0.6)
    pants = speckle_mat("pants", (0.012, 0.028, 0.022), (0.06, 0.11, 0.085))

    # legs + shoes
    for side, x in (("L", -0.5), ("R", 0.5)):
        box(f"leg_{side}", (0.98, 0.98, 1.6), (x, 0, 1.25), pants, 0.05, parent=root)
        box(f"shoe_{side}", (1.04, 1.45, 0.52), (x, -0.2, 0.3), shoe, 0.16, parent=root)
        box(f"sole_{side}", (0.98, 1.38, 0.1), (x, -0.2, 0.05), sole, 0.04, parent=root)

    # torso: black open jacket + blue shirt showing in the middle
    box("jacket", (2.04, 1.04, 2.0), (0, 0, 3.0), black, 0.1, parent=root)
    box("shirt_panel", (0.78, 0.04, 2.0), (0, -0.53, 3.0), blue, 0.0, parent=root)
    # shirt print as a decal plane
    bpy.ops.mesh.primitive_plane_add(size=1)
    dec = bpy.context.object
    dec.name = "shirt_print"
    dec.scale = (0.78, 2.0, 1)
    bpy.ops.object.transform_apply(scale=True)
    place(dec, (0, -0.56, 3.0), (math.pi / 2, 0, 0))
    _finish(dec, tex_mat("shirt_print", os.path.join(ASSETS, "shirt_front.png"), 0.55), smooth=False)
    dec.parent = root
    # jacket front flaps + collar so the opening reads
    for side, x in (("L", -0.72), ("R", 0.72)):
        box(f"flap_{side}", (0.62, 0.07, 1.98), (x, -0.55, 3.0), black, 0.03, parent=root)
    box("collar", (1.0, 0.7, 0.2), (0, -0.05, 4.03), black, 0.07, parent=root)

    # arms: light grey, black short sleeves, C-shaped hands
    for side, sx in (("L", -1), ("R", 1)):
        pivot = empty(f"arm_{side}_pivot", (sx * 1.5, 0, 3.95))
        pivot.parent = root
        pivot.rotation_euler = (math.radians(-4), 0, sx * math.radians(3))
        box(f"arm_{side}", (0.96, 0.96, 1.5), (0, 0, -0.75), white, 0.07, parent=pivot)
        box(f"sleeve_{side}", (1.04, 1.04, 0.95), (0, 0, -0.5), black, 0.07, parent=pivot)
        hand = box(f"hand_{side}", (0.98, 0.98, 0.62), (0, -0.05, -1.74), white, 0.12, parent=pivot)
        # clamp notch cut into the front of the hand
        bpy.ops.mesh.primitive_cube_add(size=1)
        cutter = bpy.context.object
        cutter.scale = (0.5, 0.7, 0.34)
        bpy.ops.object.transform_apply(scale=True)
        cutter.location = (0, -0.62, -1.82)
        cutter.parent = pivot
        bpy.context.view_layer.objects.active = hand
        hand.select_set(True)
        mod = hand.modifiers.new("cut", "BOOLEAN")
        mod.object = cutter
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        # parent-space cutter: apply with the hand's matrix by temporarily unparenting
        bpy.context.view_layer.update()
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(cutter, do_unlink=True)

    # head (slightly taller than wide, rounded)
    HZ = 4.0 + 0.73
    head = box("head", (1.3, 1.22, 1.45), (0, 0, HZ), white, 0.3, parent=root)
    fm = tex_mat("face", os.path.join(ASSETS, f"face_{face}.png"), 0.4, alpha=True)
    fm.blend_method = "BLEND" if hasattr(fm, "blend_method") else None
    bpy.ops.mesh.primitive_plane_add(size=1)
    fp = bpy.context.object
    fp.name = "face"
    fp.scale = (1.05, 1.05, 1)
    bpy.ops.object.transform_apply(scale=True)
    place(fp, (0, -0.628, HZ - 0.05), (math.pi / 2, 0, 0))
    _finish(fp, fm, smooth=False)
    fp.parent = root

    # bacon hair: layered swept strands; bangs fall over the viewer-left side of the face
    base = [(0.42, 0.15, 0.03), (0.52, 0.21, 0.04), (0.60, 0.27, 0.06), (0.33, 0.11, 0.02)]
    hairm = [mat(f"hair{i}", c, 0.3, 0.0, 0.6) for i, c in enumerate(base)]
    hp = empty("hair", (0, 0, 0))
    hp.parent = root
    ell("hair_cap", (0.84, 0.78, 0.55), (0, 0.06, HZ + 0.50), hairm[0], parent=hp)
    ell("hair_back", (0.80, 0.52, 0.85), (0, 0.30, HZ + 0.02), hairm[3], parent=hp)
    bangs = [
        ((0.15, -0.42, HZ + 0.70), (-0.05, -0.70, HZ - 0.02), 0.17),
        ((-0.05, -0.42, HZ + 0.72), (-0.30, -0.70, HZ - 0.12), 0.18),
        ((-0.25, -0.40, HZ + 0.70), (-0.50, -0.68, HZ - 0.32), 0.18),
        ((-0.42, -0.30, HZ + 0.62), (-0.68, -0.52, HZ - 0.52), 0.17),
        ((0.30, -0.42, HZ + 0.70), (0.12, -0.70, HZ + 0.32), 0.16),
        ((0.50, -0.36, HZ + 0.65), (0.34, -0.68, HZ + 0.40), 0.14),
        ((-0.62, -0.05, HZ + 0.55), (-0.78, -0.05, HZ - 0.58), 0.20),
        ((-0.66, 0.26, HZ + 0.45), (-0.80, 0.24, HZ - 0.40), 0.18),
    ]
    for i, (a, b, w) in enumerate(bangs):
        strand(f"bang{i}", a, b, w, 0.09, hairm[i % 3], hp)
    # swept locks lying across the crown, flowing toward the viewer-left
    tufts = [
        ((0.55, 0.10, HZ + 0.78), (0.05, -0.30, HZ + 1.08), 0.20),
        ((0.35, 0.20, HZ + 0.92), (-0.30, -0.15, HZ + 1.12), 0.20),
        ((0.10, 0.25, HZ + 0.98), (-0.55, 0.00, HZ + 1.04), 0.19),
        ((-0.20, 0.25, HZ + 0.96), (-0.80, 0.08, HZ + 0.84), 0.18),
        ((0.65, 0.00, HZ + 0.60), (0.30, -0.42, HZ + 0.86), 0.17),
        ((0.72, 0.18, HZ + 0.30), (0.78, 0.14, HZ - 0.22), 0.15),
        ((-0.30, 0.45, HZ + 0.80), (-0.78, 0.40, HZ + 0.30), 0.19),
    ]
    for i, (a, b, w) in enumerate(tufts):
        strand(f"tuft{i}", a, b, w, 0.07, hairm[(i + 1) % 3], hp)

    return root


def _head_bone(arm):
    return next(b for b in arm.pose.bones if "Head_" in b.name and "Top" not in b.name)


def rot_bone(arm, name_part, axis, deg):
    """Rotate a pose bone by `deg` about a WORLD axis (robust to the rig's odd bone rolls)."""
    from mathutils import Matrix
    pb = next(b for b in arm.pose.bones if name_part in b.name)
    pb.rotation_mode = "QUATERNION"
    m = (arm.matrix_world.to_quaternion().to_matrix() @ pb.bone.matrix_local.to_3x3().normalized())
    r = Matrix.Rotation(math.radians(deg), 3, Vector(axis))
    pb.rotation_quaternion = (m.inverted() @ r @ m).to_quaternion()
    return pb


def rot_bone_multi(arm, name_part, rots):
    """Set a pose bone to a chain of WORLD-axis rotations [(axis, deg), ...] applied in order (empty = rest)."""
    from mathutils import Matrix
    pb = next(b for b in arm.pose.bones if name_part in b.name)
    pb.rotation_mode = "QUATERNION"
    m = arm.matrix_world.to_quaternion().to_matrix() @ pb.bone.matrix_local.to_3x3().normalized()
    r = Matrix.Identity(3)
    for axis, deg in rots:
        r = Matrix.Rotation(math.radians(deg), 3, Vector(axis)) @ r
    pb.rotation_quaternion = (m.inverted() @ r @ m).to_quaternion()
    return pb


def build_hero_glb(path=None, scale=100.0, arms_down=24):
    """Import the supplied rigged Roblox Bacon avatar (Sketchfab, CC-BY-4.0, see CREDITS.md).

    Returns the wrapper empty "Hero" (move/rotate this). The armature is reachable as hero["arm"] name.
    The file ships with a baked Mixamo walk; we drop it and pose the rig ourselves.
    """
    path = path or os.path.join(ASSETS, "hero", "roblox_bacon_rigged.glb")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    for o in [o for o in bpy.data.objects if o not in before and o.name.startswith("Icosphere")]:
        bpy.data.objects.remove(o, do_unlink=True)  # importer's bone-shape helper sphere
    new = [o for o in bpy.data.objects if o not in before]
    wrapper = empty("Hero")
    model = empty("HeroModel")
    model.parent = wrapper
    model.scale = (scale,) * 3
    model.rotation_euler = (0, 0, math.pi)  # the file's front faces +Y; we want it facing the camera (-Y)
    for o in [o for o in new if o.parent is None]:
        o.parent = model
    arm = next(o for o in new if o.type == "ARMATURE")
    arm.animation_data.action = None
    for pb in arm.pose.bones:  # clear the leftover walk pose -> true rest pose
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()
    # centre the model on the origin, feet on z=0
    hips = arm.matrix_world @ next(b for b in arm.pose.bones if "Hips" in b.name).head
    meshes = [o for o in new if o.type == "MESH"]
    dg = bpy.context.evaluated_depsgraph_get()
    zmin = min(min((o.evaluated_get(dg).matrix_world @ v.co).z for v in o.evaluated_get(dg).to_mesh().vertices) for o in meshes)
    model.location = (-hips.x, -hips.y, -zmin)
    bpy.context.view_layer.update()
    # arms from A-pose toward the body (left/right named by side of the body they are on)
    cx = (arm.matrix_world @ next(b for b in arm.pose.bones if "Hips" in b.name).head).x
    for pb in arm.pose.bones:
        if pb.name.startswith("mixamorig:") and ("LeftArm_" in pb.name or "RightArm_" in pb.name):
            side = 1 if (arm.matrix_world @ pb.head).x > cx else -1
            rot_bone(arm, pb.name, (0, 1, 0), side * arms_down)
    bpy.context.view_layer.update()
    wrapper["armature"] = arm.name
    setup_face_mix(wrapper)
    return wrapper


FACES = ("scream", "closed", "deadpan", "sad", "blink", "blinkdp", "worried", "smirk", "angry", "pain", "sleepy", "cool")
FACE_SOCKETS = {}


def setup_face_mix(hero, faces=FACES):
    """Chain of mixes over the model's smile texture, one per extra face (see make_textures.py).

    Use key_face()/set_face() to pick an expression; "smile" is the model's own texture.
    """
    FACE_SOCKETS.clear()
    mat_ = bpy.data.materials["Scene_-_Root"]
    nt = mat_.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    prev_out = bsdf.inputs["Base Color"].links[0].from_node.outputs["Color"]  # the diffuse map
    tex_a = bsdf.inputs["Base Color"].links[0].from_node
    for name in faces:
        tex_b = nt.nodes.new("ShaderNodeTexImage")
        tex_b.image = bpy.data.images.load(os.path.join(ASSETS, "hero", f"diffuse_{name}.png"))
        tex_b.image.colorspace_settings.name = tex_a.image.colorspace_settings.name
        tex_b.interpolation = tex_a.interpolation
        tex_b.extension = tex_a.extension
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.name = f"FaceMix_{name}"
        nt.links.new(prev_out, mix.inputs[6])  # RGBA "A"
        nt.links.new(tex_b.outputs["Color"], mix.inputs[7])  # RGBA "B"
        mix.inputs[0].default_value = 0.0
        prev_out = mix.outputs[2]
        FACE_SOCKETS[name] = mix.inputs[0]
    nt.links.new(prev_out, bsdf.inputs["Base Color"])
    # the spec/roughness maps bake in the smile (ghosting when the face changes): use flat plastic values instead
    for name in ("Specular Tint", "Roughness"):
        for l in list(bsdf.inputs[name].links):
            nt.links.remove(l)
    bsdf.inputs["Roughness"].default_value = 0.85
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    bsdf.inputs["Specular Tint"].default_value = (1, 1, 1, 1)
    return FACE_SOCKETS


def set_face(hero, f, name="scream"):
    """Static blend of one extra face (f=0 smile, f=1 `name`)."""
    FACE_SOCKETS[name].default_value = f
    return FACE_SOCKETS[name]


def key_face(frame, name="smile"):
    """Keyframe a hard switch to an expression ('smile' or one of FACES) at `frame`."""
    nt = bpy.data.materials["Scene_-_Root"].node_tree
    for n, sock in FACE_SOCKETS.items():
        sock.default_value = 1.0 if n == name else 0.0
        sock.keyframe_insert("default_value", frame=frame)
    ad = nt.animation_data
    if ad and ad.action:
        for fc in fcurves(ad.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"


def fcurves(action):
    """All fcurves of an action (Blender 5 layered actions or legacy)."""
    out = []
    try:
        for layer in action.layers:
            for strip in layer.strips:
                for slot in action.slots:
                    cb = strip.channelbag(slot)
                    if cb:
                        out += list(cb.fcurves)
    except AttributeError:
        out = list(action.fcurves)
    return out


# ----------------------------------------------------------------- pigeon
def build_pigeon(with_kernel=True):
    root = empty("Pigeon")
    grey = mat("pg_grey", (0.46, 0.48, 0.54), 0.55)
    dgrey = mat("pg_dgrey", (0.30, 0.32, 0.38), 0.55)
    neck = mat("pg_neck", (0.10, 0.34, 0.36), 0.25, 0.25)
    neck2 = mat("pg_neck2", (0.38, 0.15, 0.45), 0.25, 0.25)
    pink = mat("pg_legs", (0.85, 0.28, 0.30), 0.5)
    beakm = mat("pg_beak", (0.62, 0.55, 0.50), 0.4)
    cere = mat("pg_cere", (0.95, 0.95, 0.95), 0.4)
    eye = mat("pg_eye", (1.0, 0.45, 0.05), 0.25)
    pupil = mat("pg_pupil", (0.0, 0.0, 0.0), 0.2)
    shine = mat("pg_shine", (1, 1, 1), 0.1)
    corn = mat("kernel", (0.98, 0.94, 0.80), 0.7)
    corn2 = mat("kernel_y", (0.96, 0.80, 0.30), 0.7)

    ell("body", (0.46, 0.68, 0.44), (0, 0.05, 0.62), grey, rot=(math.radians(-12), 0, 0), parent=root)
    ell("chest", (0.40, 0.34, 0.40), (0, -0.42, 0.78), neck, parent=root)
    ell("chest2", (0.31, 0.24, 0.30), (0, -0.55, 0.96), neck2, parent=root)
    ell("neck", (0.27, 0.27, 0.34), (0, -0.58, 1.08), neck, parent=root)
    ell("head", (0.27, 0.27, 0.27), (0, -0.66, 1.34), grey, parent=root)
    for s, x in (("L", -1), ("R", 1)):
        ell(f"eye_{s}", (0.085, 0.07, 0.085), (x * 0.20, -0.78, 1.40), eye, parent=root, seg=16)
        ell(f"pupil_{s}", (0.045, 0.035, 0.045), (x * 0.205, -0.835, 1.40), pupil, parent=root, seg=12)
        ell(f"glint_{s}", (0.016, 0.012, 0.016), (x * 0.19, -0.865, 1.43), shine, parent=root, seg=8)
        ell(f"wing_{s}", (0.11, 0.62, 0.40), (x * 0.43, 0.14, 0.70), dgrey, rot=(math.radians(-10), 0, x * math.radians(-8)), parent=root)
        ell(f"wingbar_{s}", (0.115, 0.07, 0.30), (x * 0.45, 0.10, 0.72), pupil, rot=(math.radians(-10), 0, x * math.radians(-8)), parent=root, seg=12)
        # legs + feet
        box(f"leg_{s}", (0.07, 0.07, 0.34), (x * 0.18, -0.05, 0.18), pink, 0.02, parent=root)
        box(f"foot_{s}", (0.2, 0.32, 0.06), (x * 0.18, -0.12, 0.03), pink, 0.025, parent=root)
    ell("tail", (0.24, 0.5, 0.07), (0, 0.78, 0.60), dgrey, rot=(math.radians(-18), 0, 0), parent=root)
    # beak (cone pointing -Y) + cere
    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.10, radius2=0.025, depth=0.30)
    bk = bpy.context.object
    bk.name = "beak"
    _finish(bk, beakm)
    place(bk, (0, -0.95, 1.31), (math.radians(90), 0, 0))
    bk.parent = root
    ell("cere", (0.075, 0.07, 0.05), (0, -0.86, 1.39), cere, parent=root, seg=12)
    if with_kernel:
        for i, (dx, dy, dz, r, m) in enumerate([
            (0, -1.12, 1.30, 0.16, corn), (0.12, -1.10, 1.38, 0.12, corn2), (-0.11, -1.10, 1.37, 0.12, corn),
            (0.02, -1.18, 1.43, 0.11, corn2), (0.0, -1.05, 1.22, 0.11, corn), (-0.10, -1.18, 1.27, 0.09, corn2),
        ]):
            ell(f"kernel{i}", (r, r, r * 0.95), (dx, dy, dz), m, parent=root, seg=14)
    return root


def _pigeon_body_mat():
    """Blue-grey toy plastic with a purple->teal neck sheen, driven by height on the model (object coords)."""
    m = bpy.data.materials.new("pg_body")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.42
    b.inputs["Specular IOR Level"].default_value = 0.4
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "LINEAR"
    cols = [
        (0.0, (0.46, 0.50, 0.60)),   # body
        (0.68, (0.46, 0.50, 0.60)),
        (0.72, (0.36, 0.20, 0.55)),  # purple band
        (0.79, (0.12, 0.45, 0.50)),  # teal band
        (0.86, (0.20, 0.50, 0.50)),
        (0.90, (0.44, 0.48, 0.58)),  # head
    ]
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = cols[0][0], (*cols[0][1], 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = cols[-1][0], (*cols[-1][1], 1)
    for pos, c in cols[1:-1]:
        e = ramp.color_ramp.elements.new(pos)
        e.color = (*c, 1)
    # body mesh local z runs about -4.0 (belly) .. 3.5 (head top): map to 0..1
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = "ADD"
    add.inputs[1].default_value = 4.0
    nt.links.new(sep.outputs["Z"], add.inputs[0])
    div = nt.nodes.new("ShaderNodeMath")
    div.operation = "DIVIDE"
    div.inputs[1].default_value = 7.5
    nt.links.new(add.outputs[0], div.inputs[0])
    nt.links.new(div.outputs[0], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    return m


def build_pigeon_fbx(height=1.75, with_kernel=True, path=None, beak_length=2.6, beak_width=1.7, robot=False):
    """Stylised pigeon from the supplied Golyb.fbx, recoloured in a bright toy-plastic palette.

    Parts stay separate objects (wings, eyes, beak, feet) so they can be animated.
    Returns wrapper "Pigeon"; the model stands on z=0 facing -Y.
    """
    path = path or os.path.join(ASSETS, "pigeon", "Golyb.fbx")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    dup = bpy.data.objects.get("polySurface91")  # merged black duplicate of the whole bird
    if dup is not None and dup not in before:
        bpy.data.objects.remove(dup, do_unlink=True)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    # The supplied beak is a tiny nub: stretch it forward (-Y) and thicken it about its base.
    pivot = Vector((0.0, -0.033, 0.0745))
    for nm in ("polySurface55", "polySurface56"):
        o = bpy.data.objects.get(nm)
        if o is None:
            continue
        mw, inv = o.matrix_world.copy(), o.matrix_world.inverted()
        for v in o.data.vertices:
            w = mw @ v.co
            d = w - pivot
            v.co = inv @ (pivot + Vector((d.x * beak_width, d.y * beak_length, d.z * beak_width)))
        o.data.update()
    wrapper = empty("Pigeon")
    model = empty("PigeonModel")
    model.parent = wrapper
    for o in [o for o in new if o.parent is None]:
        o.parent = model
    # FBX is in cm-ish units: ~0.0853 tall after import
    model.scale = (height / 0.0853,) * 3
    sheen = _pigeon_body_mat()
    plain = mat("pg_body_plain", (0.46, 0.50, 0.60), 0.42)
    pal = {
        "lambert2": sheen,
        "lambert5": mat("pg_lid", (0.46, 0.50, 0.60), 0.42),
        "lambert6": mat("pg_legs", (0.92, 0.30, 0.36), 0.4),
        "lambert7": mat("pg_toes", (0.80, 0.22, 0.30), 0.4),
        "lambert8": mat("pg_wing", (0.60, 0.63, 0.72), 0.42),
        "lambert9": mat("pg_dark", (0.07, 0.08, 0.11), 0.45),
        "lambert11": mat("pg_beak", (0.95, 0.66, 0.20), 0.3),
        "lambert12": mat("pg_cere", (1.0, 0.82, 0.50), 0.3),
        "lambert13": mat("pg_beaktip", (0.60, 0.36, 0.10), 0.3),
        "phongE1": mat("pg_eye", (1.0, 0.42, 0.03), 0.15, 0.0, 0.8),
        "phongE2": mat("pg_pupil", (0.0, 0.0, 0.0), 0.1, 0.0, 0.8),
    }
    if robot:  # chrome toy-robot variant with glowing red eyes
        def metal(n, c, r=0.28):
            return mat(n, c, r, 0.95, 0.9)
        pal.update({
            "lambert2": metal("rb_body", (0.66, 0.70, 0.76)), "lambert5": metal("rb_lid", (0.5, 0.54, 0.6)),
            "lambert6": metal("rb_legs", (0.35, 0.37, 0.4), 0.4), "lambert7": metal("rb_toes", (0.3, 0.32, 0.35), 0.4),
            "lambert8": metal("rb_wing", (0.5, 0.55, 0.62)), "lambert9": metal("rb_dark", (0.12, 0.13, 0.16), 0.35),
            "lambert11": metal("rb_beak", (0.9, 0.7, 0.2), 0.25), "lambert12": metal("rb_cere", (0.8, 0.62, 0.2), 0.3),
            "lambert13": metal("rb_tip", (0.3, 0.3, 0.3), 0.4),
        })
        glow = mat("rb_eye", (1.0, 0.05, 0.05), 0.2)
        glow.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1.0, 0.05, 0.03, 1)
        glow.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 8.0
        pal["phongE1"] = glow
        sheen = plain = pal["lambert2"]
    for o in new:
        if o.type != "MESH":
            continue
        for i, slot in enumerate(o.material_slots):
            if slot.material and slot.material.name in pal:
                keep_sheen = slot.material.name != "lambert2" or o.name == "polySurface71"
                o.data.materials[i] = pal[slot.material.name] if keep_sheen else plain
        for p in o.data.polygons:
            p.use_smooth = True
    bpy.context.view_layer.update()
    # wing hinges (axis along the body, Y) so the wings can flap; positions are model-local
    from mathutils import Matrix
    for nm, sx in (("polySurface73", 1), ("polySurface74", -1)):
        wing = bpy.data.objects.get(nm)
        if wing is None:
            continue
        h = empty("wing_hinge_" + ("R" if sx > 0 else "L"), (sx * 0.0125, 0.0, 0.049))
        h.parent = model
        bpy.context.view_layer.update()
        mw = wing.matrix_world.copy()
        wing.parent = h
        wing.matrix_parent_inverse = Matrix.Identity(4)
        wing.matrix_world = mw
    ty, tz = (-0.033 - 0.006 * beak_length) * model.scale[0], 0.0745 * model.scale[0]
    tip = empty("beak_tip", (0, ty, tz))
    tip.parent = wrapper
    if robot:  # antenna
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.0007, depth=0.014)
        ant = bpy.context.object
        ant.name = "antenna"
        _finish(ant, pal["lambert9"])
        ant.parent = model
        ant.location = (0, -0.012, 0.0925)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.0022)
        ball = bpy.context.object
        ball.name = "antenna_ball"
        _finish(ball, pal["phongE1"])
        ball.parent = model
        ball.location = (0, -0.012, 0.1)
    if with_kernel:
        corn = mat("kernel", (0.99, 0.95, 0.82), 0.7)
        corn2 = mat("kernel_y", (0.97, 0.82, 0.32), 0.7)
        ty, tz = (-0.033 - 0.006 * beak_length) * model.scale[0], 0.0745 * model.scale[0]  # beak tip
        for i, (dx, dy, dz, r, m) in enumerate([
            (0, -0.07, -0.04, 0.11, corn), (0.08, -0.06, 0.02, 0.08, corn2), (-0.07, -0.06, 0.02, 0.08, corn),
            (0.01, -0.11, 0.05, 0.07, corn2), (0.0, -0.03, -0.10, 0.07, corn), (-0.06, -0.11, -0.04, 0.06, corn2),
        ]):
            ell(f"kernel{i}", (r, r, r * 0.95), (dx, ty + dy, tz + dz), m, parent=wrapper, seg=14)
    bpy.context.view_layer.update()
    return wrapper


# ------------------------------------------------------------------- room
def build_room(table=True):
    wall = mat("wall", (0.93, 0.86, 0.68), 0.85)
    floor = mat("floor", (0.55, 0.38, 0.24), 0.5)
    counter = mat("counter", (0.60, 0.42, 0.28), 0.5)
    top = mat("counter_top", (0.92, 0.92, 0.88), 0.35)
    beige = mat("microwave", (0.84, 0.78, 0.62), 0.45)
    glass = mat("mw_glass", (0.04, 0.05, 0.06), 0.1, 0.0, 0.9)
    dial = mat("mw_dial", (0.15, 0.15, 0.15), 0.4)
    green = mat("mw_led", (0.2, 0.9, 0.3), 0.3)
    tile = mat("tile", (0.78, 0.85, 0.82), 0.3)

    box("floor", (30, 30, 0.2), (0, 3, -0.1), floor, 0)
    box("wall_back", (30, 0.3, 12), (0, 5.0, 6), wall, 0)
    box("wall_left", (0.3, 30, 12), (-7.5, 3, 6), wall, 0)
    box("wall_right", (0.3, 30, 12), (7.5, 3, 6), wall, 0)
    box("backsplash", (15, 0.12, 1.6), (0, 4.78, 3.9), tile, 0)
    # back counter run with the microwave
    box("counter_base", (10, 2.2, 3.0), (0, 3.7, 1.5), counter, 0.04)
    box("counter_top", (10.2, 2.3, 0.2), (0, 3.7, 3.1), top, 0.03)
    box("mw_body", (3.0, 2.0, 1.9), (-2.3, 3.7, 4.15), beige, 0.1)
    box("mw_door", (1.9, 0.06, 1.5), (-2.75, 2.67, 4.15), glass, 0.05)
    box("mw_panel", (0.7, 0.06, 1.5), (-1.45, 2.67, 4.15), beige, 0.04)
    for i, z in enumerate((4.5, 4.15, 3.8)):
        box(f"mw_btn{i}", (0.4, 0.07, 0.18), (-1.45, 2.64, z), dial, 0.03)
    box("mw_led", (0.38, 0.06, 0.1), (-1.45, 2.63, 4.85), green, 0.02)
    if not table:
        return
    # little table in the foreground for the pigeon
    box("table", (4.2, 3.0, 0.25), (0.0, -3.6, 2.4), counter, 0.06)
    for i, (x, y) in enumerate(((-1.8, -4.8), (1.8, -4.8), (-1.8, -2.4), (1.8, -2.4))):
        box(f"table_leg{i}", (0.3, 0.3, 2.3), (x, y, 1.15), counter, 0.05)


# ------------------------------------------------------------- environment
def setup_world_and_lights():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("World")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.62, 0.72, 0.85, 1)
    bg.inputs["Strength"].default_value = 0.55

    def light(name, kind, loc, energy, color=(1, 1, 1), size=None, rot=None):
        d = bpy.data.lights.new(name, kind)
        d.energy = energy
        d.color = color
        if size and kind == "AREA":
            d.size = size
        if size and kind == "SUN":
            d.angle = size
        o = bpy.data.objects.new(name, d)
        o.location = loc
        if rot:
            o.rotation_euler = rot
        bpy.context.scene.collection.objects.link(o)
        return o

    light("key", "AREA", (-4, -9, 9), 420, (1.0, 0.93, 0.82), size=6, rot=(math.radians(55), 0, math.radians(-25)))
    light("fill", "AREA", (6, -8, 5), 170, (0.85, 0.92, 1.0), size=8, rot=(math.radians(70), 0, math.radians(35)))
    light("rim", "AREA", (3, -2, 10), 90, (1, 1, 1), size=4, rot=(math.radians(20), 0, 0))
    return sc


def setup_render(w=540, h=960, samples=64):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Standard"
    sc.render.image_settings.file_format = "PNG"
    return sc


def add_camera(loc, target, lens=35):
    cd = bpy.data.cameras.new("Camera")
    cd.lens = lens
    cd.sensor_fit = "VERTICAL"
    cd.sensor_height = 36
    co = bpy.data.objects.new("Camera", cd)
    co.location = loc
    bpy.context.scene.collection.objects.link(co)
    d = Vector(target) - Vector(loc)
    co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = co
    return co


def render_still(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
