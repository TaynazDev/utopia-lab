# A cassette tape for the utopia.lab device, made in Blender from code.
# Run: sh apps/mac/Models/make.sh   (needs Blender; writes tape.usdz next to this file)
#
# Sizes are the app's own units (Layout.TW 10 wide, TT 1.0 thick, TH 6.4 deep), centred on the
# middle of the tape. The app lays it flat, label up; its +z edge is the bottom of the cassette,
# where the head opening is. Blender is z-up, so here app z is -y and app y is z.
import bpy, bmesh, sys
from math import cos, sin, pi

OUT = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)

TW, TT, TH = 10.0, 1.0, 6.4
REEL_Z, REEL_X = 1.42, 1.63          # where the label leaves room for the reels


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


SHELL = mat("shell", "#1d1d21", 0.42)
SPOOL = mat("spool", "#2a1c14", 0.55)
HUB = mat("hub", "#e9e4d8", 0.5)
SCREW = mat("screw", "#8d8f94", 0.3, metal=1.0)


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


keep = []

# the shell: two halves of rounded plastic, with a thin seam between them
lo = prism("shell lower", rrect(TW, TH, 0.35), -TT / 2, -0.015, SHELL)
hi = prism("shell upper", rrect(TW, TH, 0.35), 0.015, TT / 2, SHELL)
seam = prism("seam", rrect(TW - 0.08, TH - 0.08, 0.31), -0.02, 0.02, SHELL)
# the raised trapezoid at the bottom, where the head goes in
plate = prism("head plate", [(-2.9, TH / 2 - 0.02), (2.9, TH / 2 - 0.02), (2.3, 2.15), (-2.3, 2.15)], TT / 2 - 0.01, TT / 2 + 0.06, SHELL)

# holes: the window between the reels and a hole for each reel's hub, through both halves
win = prism("window cut", rrect(2.1, 1.15, 0.25, 0, REEL_Z), -1, 1, SHELL)
holes = [prism("hub cut", circle(0.52, sx * REEL_X, REEL_Z), -1, 1, SHELL) for sx in (-1, 1)]
for half in (lo, hi, seam):
    for c in [win, *holes]:
        cut(half, c)
    b = half.modifiers.new("soft edges", "BEVEL")
    b.width, b.segments, b.limit_method = 0.035, 2, "ANGLE"
keep += [lo, hi, seam, plate]

# inside: tape wound on two spools (the left one fuller), each on a white hub with teeth
for sx, r in ((-1, 1.5), (1, 1.0)):
    cx = sx * REEL_X
    spool = prism("spool", circle(r, cx, REEL_Z, 64), -0.28, 0.28, SPOOL)
    cut(spool, prism("spool hole", circle(0.5, cx, REEL_Z), -1, 1, SPOOL))
    ring = prism("hub", circle(0.5, cx, REEL_Z), -0.42, 0.42, HUB)
    cut(ring, prism("hub hole", circle(0.36, cx, REEL_Z), -1, 1, HUB))
    for k in range(6):
        a = 2 * pi * k / 6
        tx, tz = cx + 0.34 * cos(a), REEL_Z + 0.34 * sin(a)
        ux, uz = cos(a), sin(a)
        vx, vz = -uz * 0.06, ux * 0.06
        tooth = [(tx - ux * 0.12 - vx, tz - uz * 0.12 - vz), (tx + ux * 0.05 - vx, tz + uz * 0.05 - vz),
                 (tx + ux * 0.05 + vx, tz + uz * 0.05 + vz), (tx - ux * 0.12 + vx, tz - uz * 0.12 + vz)]
        keep.append(prism("tooth", tooth, -0.42, 0.42, HUB))
    keep += [spool, ring]

# no clear pane in the window: RealityKit shows it solid, and the tape inside is the point
# five screws: four corners and one in the head plate
for x, z, top in ((-4.55, -2.85, TT / 2), (4.55, -2.85, TT / 2), (-4.55, 2.85, TT / 2), (4.55, 2.85, TT / 2), (0, 2.75, TT / 2 + 0.06)):
    keep.append(prism("screw", circle(0.15, x, z, 20), top - 0.01, top + 0.025, SCREW))
    slot = prism("screw slot", [(x - 0.11, z - 0.025), (x + 0.11, z - 0.025), (x + 0.11, z + 0.025), (x - 0.11, z + 0.025)], top + 0.005, top + 0.03, SHELL)
    keep.append(slot)

# join every visible part into one mesh, so the app loads one model
for o in keep:
    o.modifiers.new("tris", "TRIANGULATE")
bpy.ops.object.select_all(action="DESELECT")
for o in keep:
    o.select_set(True)
bpy.context.view_layer.objects.active = lo
bpy.ops.object.convert(target="MESH")
bpy.ops.object.join()
lo.name = "tape"
for o in list(bpy.data.objects):
    if o.name != "tape":
        bpy.data.objects.remove(o)

bpy.ops.object.select_all(action="DESELECT")
lo.select_set(True)
bpy.ops.wm.usd_export(filepath=OUT, selected_objects_only=True, export_materials=True,
                      convert_orientation=True, export_global_forward_selection="NEGATIVE_Z",
                      export_global_up_selection="Y")
print("wrote", OUT)
