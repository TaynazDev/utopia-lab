# The bin you throw tapes in when it stands on the desk (full screen): a wire basket, made in Blender.
# Run: sh apps/mac/Models/make.sh bin   (writes bin.usdz next to this file)
#
# Drawn at its desk size (Layout.bin) and then squashed to 1 wide and 1 tall, standing on y = 0,
# because the app scales the bin to its size as it flies from the cupholder to the desk.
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



WIRE = mat("wire", "#5a5b63", 0.4, metal=0.85)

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




def layout():
    """Sizes from Layout in Sources/UtopiaLab/Device3D.swift, so the app and the models never drift."""
    src = open(SRC).read()
    def tup(name):
        m = re.search(r"static let %s = \(([^\n]*)\)\n" % name, src).group(1)
        return {k: float(v) for k, v in re.findall(r"(\w+): Float\((-?[0-9.]+)\)", m)}
    return {"DH": float(re.search(r"DH: Float = ([0-9.]+)", src).group(1)), "tray": tup("tray"), "cup": tup("cup"), "bin": tup("bin")}


def export(objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.wm.usd_export(filepath=OUT, selected_objects_only=True, export_materials=True,
                          convert_orientation=True, export_global_forward_selection="NEGATIVE_Z",
                          export_global_up_selection="Y")
    print("wrote", OUT)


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

B = layout()["bin"]
R, H = B["r"], B["h"]
RB = R * 0.8                                     # narrower at the foot


def wires(name, depth):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", depth, 2
    o = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(o)
    cu.materials.append(WIRE)
    return o, cu


def ring(cu, r, z, n=64):
    sp = cu.splines.new("POLY")
    sp.points.add(n - 1)
    for i in range(n):
        a = 2 * pi * i / n
        sp.points[i].co = (r * cos(a), r * sin(a), z, 1)
    sp.use_cyclic_u = True


uprights, cu = wires("uprights", 0.045)
for i in range(40):
    a = 2 * pi * i / 40
    sp = cu.splines.new("POLY")
    sp.points.add(1)
    sp.points[0].co = (RB * cos(a), RB * sin(a), 0.15, 1)
    sp.points[1].co = (R * cos(a), R * sin(a), H - 0.12, 1)
rings, cr = wires("rings", 0.04)
for k in range(1, 7):
    z = 0.15 + (H - 0.3) * k / 7
    ring(cr, RB + (R - RB) * (z - 0.15) / (H - 0.27), z)
rim, cm = wires("rim", 0.13)
ring(cm, R, H - 0.12, 96)
foot, cf = wires("foot", 0.1)
ring(cf, RB, 0.12, 96)
base = prism("base", circle(RB, seg=64), 0.04, 0.12, WIRE)
basket = finish("basket", [uprights, rings, rim, foot, base])
basket.scale = (1 / R, 1 / R, 1 / H)
bpy.ops.object.transform_apply(scale=True)
export([basket])
