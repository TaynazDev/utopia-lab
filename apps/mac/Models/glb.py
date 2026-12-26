# Runs in Blender straight after a model's own script: saves the same objects as a .glb for the Windows app.
# Smooth across soft edges, crisp across sharp ones. No pictures and no texture coordinates: the app paints its own.
import bpy, os, sys

out = sys.argv[sys.argv.index("--") + 2]
os.makedirs(os.path.dirname(out), exist_ok=True)
for o in bpy.context.selected_objects:
    if o.type == "MESH":
        for f in o.data.polygons:
            f.use_smooth = True
        o.data.set_sharp_from_angle(angle=0.6)
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
                          export_texcoords=False, export_animations=False, export_skins=False, export_morph=False)
print("wrote", out)
