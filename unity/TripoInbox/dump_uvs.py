"""Blender CLI: dump each <Role>Rigged.fbx's UV triangles to <out>/<Role>.npy (float32, N x 3 x 2) for texture padding.
Usage: blender -b --python dump_uvs.py -- <characters_dir> <out_dir>"""
import bpy, os, sys, numpy as np
characters, out = sys.argv[sys.argv.index("--") + 1:][:2]
for role in ["Accused", "DefenceLawyer", "Judge", "PoliceOfficer", "Prosecutor", "Witness"]:
    path = os.path.join(characters, role, role + "Rigged.fbx")
    if not os.path.exists(path): continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)
    triangles = []
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or not ob.data.uv_layers: continue
        me = ob.data; me.calc_loop_triangles(); uv = me.uv_layers.active.data
        triangles += [[tuple(uv[i].uv) for i in tri.loops] for tri in me.loop_triangles]
    np.save(os.path.join(out, role + ".npy"), np.array(triangles, dtype=np.float32))
    print("UVS", role, len(triangles))
