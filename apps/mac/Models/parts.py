# The parts the big views share, made in Blender from code. One object each:
#   fader:  a fader cap, 2.4 x 1.0 x 1.25, centred, with grip ridges either side of its line
#   knob:   a knob 1 wide (radius) and 1 tall, standing on y = 0: the app stretches it to each knob's size
#   wheel:  the pitch/mod wheel, radius 2.6 and 1.15 wide, turning round the x axis, with a ridged tread
#   white / black: piano keys for NOTES (sizes from Keys3D.swift: BEDW 36 / 22 keys, WD 10.6, BD 6.4)
#   hub:    the meter needle's hub, a domed cap
#   pad / pad_round: the big views' rubber buttons, stretched by the app to each button's size
# Run: sh apps/mac/Models/make.sh parts   (writes parts.usdz next to this file)
import bpy, bmesh, sys
from math import cos, sin, pi

OUT = sys.argv[sys.argv.index("--") + 1]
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



RUBBER = mat("rubber", "#232428", 0.6)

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



def bevel(o, w, seg=3):
    b = o.modifiers.new("soft edges", "BEVEL")
    b.width, b.segments, b.limit_method, b.angle_limit = w, seg, "ANGLE", 0.5


def ridged(r, n, amp, cx=0.0, cz=0.0):
    return [(cx + (r + (amp if i % 2 else 0)) * cos(2 * pi * i / n), cz + (r + (amp if i % 2 else 0)) * sin(2 * pi * i / n)) for i in range(n)]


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
    # sharp edges split, so flat faces keep their own light in RealityKit
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.split_edges(bm, edges=[e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle() > 0.6])
    bm.to_mesh(o.data)
    bm.free()
    for f in o.data.polygons:
        f.use_smooth = True
    return o


made = []

# fader cap: tapered, with three ridges each side of the line across its middle
body = loft("fader body", rrect(2.4, 1.25, 0.3), rrect(2.22, 1.07, 0.24), -0.5, 0.47, RUBBER)
bevel(body, 0.08)
ridges = [prism("ridge", rrect(2.0, 0.07, 0.03, 0, z), 0.46, 0.5, RUBBER) for z in (-0.42, -0.3, -0.18, 0.18, 0.3, 0.42)]
made.append(finish("fader", [body, *ridges]))

# knob: a ridged skirt, a smooth shoulder, a flat cap
skirt = loft("skirt", ridged(1.06, 72, 0.04), ridged(1.0, 72, 0.04), 0, 0.72, RUBBER)
shoulder = loft("shoulder", circle(1.0, seg=72), circle(0.86, seg=72), 0.72, 0.98, RUBBER)
cap = prism("cap", circle(0.8, seg=72), 0.97, 1.04, RUBBER)
bevel(cap, 0.03, 2)
made.append(finish("knob", [skirt, shoulder, cap]))

# wheel: a ridged rubber tread round a smooth core, turning round x
tread = prism("tread", ridged(2.55, 96, 0.05), -0.5, 0.5, RUBBER)
core = prism("core", circle(2.5, seg=96), -0.575, 0.575, RUBBER)
bevel(core, 0.06, 2)
wheel = finish("wheel", [tread, core])
wheel.rotation_euler = (0, pi / 2, 0)          # its axle (Blender z) along x
bpy.ops.object.select_all(action="DESELECT")
wheel.select_set(True)
bpy.context.view_layer.objects.active = wheel
bpy.ops.object.transform_apply(rotation=True)
made.append(wheel)

# piano keys, centred like the app's: white is 1 tall, black 1.15 and narrower at its top
WW = 36 / 22
white = prism("white", rrect(WW - 0.1, 10.6, 0.05), -0.5, 0.5, RUBBER)
bevel(white, 0.07)
made.append(finish("white", [white]))
BKW = WW * 0.56
black = loft("black", rrect(BKW, 6.4, 0.09), rrect(BKW - 0.16, 6.1, 0.07, 0, -0.1), -0.575, 0.575, RUBBER)
bevel(black, 0.06)
made.append(finish("black", [black]))

# meter hub: a short drum with a domed top
drum = prism("drum", circle(0.58, seg=48), -0.15, 0.08, RUBBER)
dome = loft("dome", circle(0.5, seg=48), circle(0.2, seg=48), 0.08, 0.18, RUBBER)
made.append(finish("hub", [drum, dome]))

# rubber pads (808, PLAY, SOLO, BACK...): one small cap the app stretches to each pad's size by sliding its
# halves apart (not scaling), so the corners, slope and rounded top stay the same on every pad.
# pad: foot 0.7 x 0.7, corner 0.32, 0.55 tall, centred. pad_round: foot 1 across (the app scales it to w).
pad = loft("pad", rrect(0.7, 0.7, 0.32), rrect(0.58, 0.58, 0.26), -0.275, 0.275, RUBBER)
b = pad.modifiers.new("soft edges", "BEVEL")
b.width, b.segments, b.limit_method, b.angle_limit = 0.12, 4, "ANGLE", 0.5
made.append(finish("pad", [pad]))
rpad = loft("pad_round", circle(0.5, seg=64), circle(0.47, seg=64), -0.275, 0.275, RUBBER)
b = rpad.modifiers.new("soft edges", "BEVEL")
b.width, b.segments, b.limit_method, b.angle_limit = 0.05, 4, "ANGLE", 0.5
made.append(finish("pad_round", [rpad]))

for o in list(bpy.data.objects):
    if o not in made:
        bpy.data.objects.remove(o)
bpy.ops.object.select_all(action="DESELECT")
for o in made:
    o.select_set(True)
bpy.ops.wm.usd_export(filepath=OUT, selected_objects_only=True, export_materials=True,
                      convert_orientation=True, export_global_forward_selection="NEGATIVE_Z",
                      export_global_up_selection="Y")
print("wrote", OUT)
