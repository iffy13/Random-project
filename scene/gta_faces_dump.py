import bpy, sys, json
sys.path.insert(0, "scene")
import build_scene as bs
blend, out = sys.argv[-2], sys.argv[-1]
bpy.ops.wm.open_mainfile(filepath=blend)
res = {"hero": [], "npc": []}
nt = bpy.data.materials["Scene_-_Root"].node_tree
ad = nt.animation_data
import re
frames = {}
for fc in bs.fcurves(ad.action):
    m = re.search(r'FaceMix_(\w+)', fc.data_path)
    if not m: continue
    for kp in fc.keyframe_points:
        frames.setdefault(int(round(kp.co[0])), None)
        if kp.co[1] > 0.5: frames[int(round(kp.co[0]))] = m.group(1)
prev = None
for f in sorted(frames):
    n = frames[f] or "smile"
    if n != prev:
        res["hero"].append([round((f - 1) / 100, 2), n]); prev = n
for o in bpy.data.objects:
    if "_face_" in o.name and o.animation_data and o.animation_data.action:
        who, face = o.name.split("_face_")
        for fc in bs.fcurves(o.animation_data.action):
            if fc.data_path == "hide_render":
                for kp in fc.keyframe_points:
                    if kp.co[1] < 0.5:
                        res["npc"].append([round((kp.co[0] - 1) / 100, 2), who, face])
res["npc"].sort()
json.dump(res, open(out, "w"))
print(len(res["hero"]), len(res["npc"]))
