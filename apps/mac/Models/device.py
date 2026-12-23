# The utopia.lab device's case and the raised parts on its top, made in Blender from code.
# Run: sh apps/mac/Models/make.sh device   (writes device.usdz next to this file)
#
# App units (Layout in Device3D.swift), Blender z-up, so app z is -y and app y is z.
# Two objects come out:
#   case: the body, 40 x 34 x 3.6, centred on its middle (the app puts it at FOOT + DH/2)
#   top:  the frames round the screen and readout and the tape slot's housing, in the device's
#         own x/z, standing on y = 0 (the app puts it at TOP). Its "dark" part is the slot's throat.
import bpy, bmesh, sys
from math import cos, sin, pi

OUT = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)

DW, DD, DH = 40.0, 34.0, 3.6
LCD = (-9.3, -3.4, 17.0, 17.0)     # x, z, w, d
RO = (14.4, 10.2, 6.4, 9.0)
SLOT = (9.6, -13.4, 11.0)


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
DARK = mat("dark", "#050506", 0.9)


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


# ---- the case: a shell with soft top edges and a seam round its sides, on a narrower base
shell = prism("shell", rrect(DW, DD, 1.4), -DH / 2 + 0.55, DH / 2, BODY)
seam = ring("seam", rrect(DW + 1, DD + 1, 1.9), rrect(DW - 0.12, DD - 0.12, 1.34), -DH / 2 + 1.35, -DH / 2 + 1.43, BODY)
cut(shell, seam)
bevel(shell, 0.14)
base = prism("base", rrect(DW - 0.9, DD - 0.9, 1.0), -DH / 2, -DH / 2 + 0.6, BODY)
bevel(base, 0.12)
case = finish("case", [shell, base])

# ---- the top: frames that sink the screens, and the slot housing
def frame(x, z, w, d, margin, r_in, r_out, h):
    o = ring("frame", rrect(w + 2 * margin, d + 2 * margin, r_out, x, z), rrect(w, d, r_in, x, z), 0, h, BODY)
    bevel(o, 0.05, 2)
    return o

parts = [frame(*LCD, 0.5, 0.2, 0.7, 0.16), frame(*RO, 0.4, 0.15, 0.6, 0.14)]
sx, sz, sw = SLOT
housing = ring("slot", rrect(sw + 1.6, 2.2, 0.6, sx, sz), rrect(sw + 0.3, 1.2, 0.45, sx, sz), 0, 0.42, BODY)
bevel(housing, 0.06, 2)
parts.append(housing)
frames = finish("frames", parts)
throat = finish("dark", [prism("throat", rrect(sw + 0.3, 1.2, 0.45, sx, sz), 0.004, 0.012, DARK)])
top = bpy.data.objects.new("top", None)
bpy.context.collection.objects.link(top)
for o in (frames, throat):
    o.parent = top

for o in list(bpy.data.objects):
    if o.name not in ("case", "top", "frames", "dark"):
        bpy.data.objects.remove(o)
bpy.ops.object.select_all(action="DESELECT")
for o in bpy.data.objects:
    o.select_set(True)
bpy.ops.wm.usd_export(filepath=OUT, selected_objects_only=True, export_materials=True,
                      convert_orientation=True, export_global_forward_selection="NEGATIVE_Z",
                      export_global_up_selection="Y")
print("wrote", OUT)
