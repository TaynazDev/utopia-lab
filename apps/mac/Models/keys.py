# The device's keycaps, made in Blender from code: one object per key, named key_<id>.
# Run: sh apps/mac/Models/make.sh keys   (writes keys.usdz next to this file)
#
# The sizes come from the KEYS list in Sources/UtopiaLab/Device3D.swift, so the two never drift.
# Each cap is centred on its middle; the app puts it at the key's x/z and paints its colour.
# Caps taper a little (wider at the foot), round over at the top, and the big + knob has a grip.
import bpy, bmesh, sys, re, os
from math import cos, sin, pi

OUT = sys.argv[sys.argv.index("--") + 1]
SRC = os.path.join(os.path.dirname(os.path.abspath(OUT)), "..", "Sources", "UtopiaLab", "Device3D.swift")
bpy.ops.wm.read_factory_settings(use_empty=True)

def P(x, z):                          # app (x, z) on the face -> Blender (x, y)
    return (x, -z)


def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]


def mat(name, hexc, rough, metal=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*lin(hexc), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
    return m



CAP = mat("cap", "#2a2b2f", 0.6)


def prism(name, pts, z0, z1, m):
    """A flat shape (app x, z points) pushed up from height z0 to z1."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    lo = [bm.verts.new((*P(x, z), z0)) for x, z in pts]
    hi = [bm.verts.new((*P(x, z), z1)) for x, z in pts]
    n = len(pts)
    bm.faces.new(list(reversed(lo)) if _ccw(pts) else lo)
    bm.faces.new(hi if _ccw(pts) else list(reversed(hi)))
    for i in range(n):
        j = (i + 1) % n
        f = [lo[i], lo[j], hi[j], hi[i]]
        bm.faces.new(f if _ccw(pts) else list(reversed(f)))
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    me.materials.append(m)
    return o


def _ccw(pts):                        # in Blender's x, y (app z flipped)
    s = 0
    for i in range(len(pts)):
        x0, z0 = pts[i]
        x1, z1 = pts[(i + 1) % len(pts)]
        s += x0 * (-z1) - x1 * (-z0)
    return s > 0


def rrect(w, d, r, cx=0.0, cz=0.0, seg=8):
    pts = []
    for (sx, sz, a0) in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        ox, oz = cx + sx * (w / 2 - r), cz + sz * (d / 2 - r)
        for k in range(seg + 1):
            a = (a0 + 90 * k / seg) * pi / 180
            pts.append((ox + r * cos(a), oz + r * sin(a)))
    return pts


def circle(r, cx=0.0, cz=0.0, seg=40):
    return [(cx + r * cos(2 * pi * k / seg), cz + r * sin(2 * pi * k / seg)) for k in range(seg)]


def cut(target, cutter):
    m = target.modifiers.new("cut " + cutter.name, "BOOLEAN")
    m.operation, m.object, m.solver = "DIFFERENCE", cutter, "EXACT"
    cutter.hide_render = cutter.hide_viewport = True



def bevel(o, w, seg=3):
    b = o.modifiers.new("soft edges", "BEVEL")
    b.width, b.segments, b.limit_method = w, seg, "ANGLE"


def ring(name, outer, inner, z0, z1, m):
    o = prism(name, outer, z0, z1, m)
    cut(o, prism(name + " hole", inner, z0 - 1, z1 + 1, m))
    return o


def finish(name, parts):
    for o in parts:
        o.modifiers.new("tris", "TRIANGULATE")
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.convert(target="MESH")
    if len(parts) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = o.data.name = name
    return o



def loft(name, low, high, y0, y1, m):
    """A cap whose outline at the foot (low) narrows to the top (high): same point count."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    lo = [bm.verts.new((*P(x, z), y0)) for x, z in low]
    hi = [bm.verts.new((*P(x, z), y1)) for x, z in high]
    n, ccw = len(low), _ccw(low)
    bm.faces.new(list(reversed(lo)) if ccw else lo)
    bm.faces.new(hi if ccw else list(reversed(hi)))
    for i in range(n):
        j = (i + 1) % n
        f = [lo[i], lo[j], hi[j], hi[i]]
        bm.faces.new(f if ccw else list(reversed(f)))
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    me.materials.append(m)
    return o


def keys():
    src = open(SRC).read()
    body = src[src.index("let KEYS"):]
    body = body[:body.index("]\n")]
    tall = re.search(r'\[([^\]]*)\]\.contains\(id\) \? ([0-9.]+) : ([0-9.]+)', src)
    tall_ids, tall_h, short_h = re.findall(r'"(\w+)"', tall.group(1)), float(tall.group(2)), float(tall.group(3))
    for line in re.findall(r"KeySpec\((.*)\)", body):
        k = {"id": re.search(r'id: "(\w+)"', line).group(1)}
        for f in ("x", "z", "w", "d", "r"):
            m = re.search(r"\b%s: (-?[0-9.]+)" % f, line)
            k[f] = float(m.group(1)) if m else 0.0
        k["round"] = "round: true" in line
        k["pill"] = "pill: true" in line
        k["h"] = tall_h if k["id"] in tall_ids else short_h
        yield k


made = []
for k in keys():
    h, TAPER = k["h"], 0.09
    if k["round"]:
        r = k["r"]
        if k["id"] == "plus":   # a knob you spin: fine ridges all round
            n = 120
            ridge = lambda rr: [((rr + (0.045 if i % 2 else 0)) * cos(2 * pi * i / n), (rr + (0.045 if i % 2 else 0)) * sin(2 * pi * i / n)) for i in range(n)]
            o = loft("key_plus", ridge(r), ridge(r - 0.02), -h / 2, h / 2, CAP)
            edge = 0.06
        else:
            o = loft("key_" + k["id"], circle(r + TAPER, seg=64), circle(r, seg=64), -h / 2, h / 2, CAP)
            edge = 0.16
    else:
        w, d = k["w"], k["d"]
        r = d / 2 - 0.02 if k["pill"] else min(0.32, d / 2)
        o = loft("key_" + k["id"], rrect(w + 2 * TAPER, d + 2 * TAPER, r + TAPER), rrect(w, d, r), -h / 2, h / 2, CAP)
        edge = min(0.14, h / 4)
    b = o.modifiers.new("soft edges", "BEVEL")
    b.width, b.segments, b.limit_method, b.angle_limit = edge, 4, "ANGLE", 0.5
    o.modifiers.new("tris", "TRIANGULATE")
    made.append(o)

bpy.ops.object.select_all(action="DESELECT")
for o in made:
    o.select_set(True)
bpy.context.view_layer.objects.active = made[0]
bpy.ops.object.convert(target="MESH")
for o in made:
    o.data.name = o.name
bpy.ops.wm.usd_export(filepath=OUT, selected_objects_only=True, export_materials=True,
                      convert_orientation=True, export_global_forward_selection="NEGATIVE_Z",
                      export_global_up_selection="Y")
print("wrote", OUT, len(made), "keys")
