# The tape tray beside the device, made in Blender from code.
# Run: sh apps/mac/Models/make.sh tray   (writes tray.usdz next to this file)
#
# Two objects, both centred on the tray's middle (the app puts them at the tray's x/z, FOOT + h/2):
#   tray:      the block, with a groove for every tape and the cupholder's round hole
#   tray_dark: the inside of the grooves, so they read as deep slots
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



BODY = mat("body", "#2a2b2f", 0.42, metal=0.6)
DARK = mat("dark", "#060607", 0.9)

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

L = layout()
T, C = L["tray"], L["cup"]
h = L["DH"] - 0.01
slots = int((C["z"] - C["r"] - 1.2 - (-T["d"] / 2 + 1.4)) / 1.3) + 1     # Layout.slots

block = prism("tray", rrect(T["w"], T["d"], 1.0), -h / 2, h / 2, BODY)
b = block.modifiers.new("soft edges", "BEVEL")
b.width, b.segments, b.limit_method = 0.12, 3, "ANGLE"
# the grooves, 1.3 apart: a little thinner than a tape, whose sides hide the overlap, so walls show between them
for k in range(slots):
    z = -T["d"] / 2 + 1.4 + k * 1.3
    cut(block, prism("groove", rrect(10.5, 0.84, 0.2, 0, z), h / 2 - 3.1, h, DARK))
# the cupholder: a round hole, nearly to the bottom
cut(block, prism("cup", circle(C["r"] + 0.03, C["x"] - T["x"], C["z"] - T["z"], 96), -h / 2 + 0.08, h, BODY))
block = finish("tray", [block])
# split the mesh at its sharp edges: each flat face keeps its own light, whoever works out the normals
bm = bmesh.new()
bm.from_mesh(block.data)
bmesh.ops.split_edges(bm, edges=[e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle() > 0.6])
bm.to_mesh(block.data)
bm.free()
for f in block.data.polygons:
    f.use_smooth = True
# the groove insides go dark: faces in the rack below the top surface (not the wall tops, not the cupholder)
if "dark" not in block.data.materials:
    block.data.materials.append(DARK)
di = list(block.data.materials).index(block.data.materials["dark"])
z0, z1 = -T["d"] / 2 + 1.4 - 0.6, -T["d"] / 2 + 1.4 + (slots - 1) * 1.3 + 0.6
for f in block.data.polygons:
    c = f.center
    f.material_index = di if (abs(c.x) < 5.4 and z0 < -c.y < z1 and c.z < h / 2 - 0.02) else 0
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="DESELECT")
block.active_material_index = di
bpy.ops.object.material_slot_select()
bpy.ops.mesh.separate(type="SELECTED")
bpy.ops.object.mode_set(mode="OBJECT")
dark = [o for o in bpy.data.objects if o.name.startswith("tray.") and o.type == "MESH"][0]
dark.name = dark.data.name = "tray_dark"
for o in list(bpy.data.objects):
    if o.name not in ("tray", "tray_dark"):
        bpy.data.objects.remove(o)
export([block, dark])
