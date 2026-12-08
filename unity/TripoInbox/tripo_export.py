"""Export Tripo-rigged courtroom characters from a Blender file into the Unity project.

Usage (Blender CLI):
  blender -b <file.blend> --python tripo_export.py
  blender -b --python tripo_export.py -- <file.fbx> [<file.fbx> ...]

Each top-level armature named after a cast role (e.g. "Accused.glb", "Judge.glb.001") is exported with its
meshes and all actions to Assets/Art/Characters/<Role>/<Role>Rigged.fbx. When a role was sent more than once
the newest copy (highest ".00N" suffix) wins. A JSON report of bones/actions is written next to this script.
"""
import bpy, json, os, re, sys

ROLES = ["Accused", "Witness", "Prosecutor", "DefenceLawyer", "Judge", "PoliceOfficer", "AdvocateMale", "AdvocateFemale"]
PROJECT = r"D:\fyp\unity\Assets\Art\Characters"
REPORT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "export_report.json")


def role_of(name):
    for role in ROLES:
        if name.lower().startswith(role.lower()): return role
    return None


def suffix_rank(name):
    match = re.search(r"\.(\d{3})$", name)
    return int(match.group(1)) if match else 0


def import_fbx_args():
    if "--" not in sys.argv: return
    for path in sys.argv[sys.argv.index("--") + 1:]:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=path)
        for obj in set(bpy.data.objects) - before:
            if obj.type == 'ARMATURE' and obj.parent is None:
                obj.name = os.path.splitext(os.path.basename(path))[0]


def descendants(obj):
    result = [obj]
    for child in obj.children: result.extend(descendants(child))
    return result


def own_actions(armature):
    # Each Tripo import creates its own action set ("Armature|idle.003", "Armature|sit.003", ...) retargeted to
    # that character; the armature's active action identifies which suffix is its own.
    active = armature.animation_data.action.name if armature.animation_data and armature.animation_data.action else ""
    suffix = re.search(r"(\.\d{3})?$", active).group(0)
    actions = {}
    for action in bpy.data.actions:
        match = re.match(r"^Armature\|([a-z_]+?)(\.\d{3})?$", action.name)
        if match and (match.group(2) or "") == suffix: actions[match.group(1)] = action
    return actions


ADVOCATES = {"Prosecutor", "DefenceLawyer"}


def advocate_dress(path):
    """Pakistani advocates' court dress: grey suit -> black coat, maroon tie -> black tie (shirt and skin untouched)."""
    # Soft thresholds (texture_ops): a hard per-pixel cut left speckled dark blotches on faces and hair edges.
    import numpy as np
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from texture_ops import advocate_dress as dress
    image = bpy.data.images.load(path); w, h = image.size
    px = np.empty(w * h * 4, np.float32); image.pixels.foreach_get(px); px = px.reshape(h, w, 4)
    px[..., :3] = dress(px[..., :3]); image.pixels.foreach_set(px.ravel()); image.save(); bpy.data.images.remove(image)
    print("DRESSED", path)


def unify_seam_weights(mesh):
    """Tripo splits vertices along UV seams, and the copies can carry different skin weights, so posing pulls them
    apart into rows of small tears (e.g. across the witness's shawl at the waist). Give every copy the averaged weights."""
    data = mesh.data; copies = {}
    for v in data.vertices: copies.setdefault(tuple(round(c, 5) for c in v.co), []).append(v.index)
    unified = 0
    for members in copies.values():
        if len(members) < 2: continue
        total = {}
        for i in members:
            for g in data.vertices[i].groups: total[g.group] = total.get(g.group, 0.0) + g.weight / len(members)
        for i in members:
            for g in list(data.vertices[i].groups):
                if g.group not in total: mesh.vertex_groups[g.group].remove([i])
            for group, weight in total.items(): mesh.vertex_groups[group].add([i], weight, 'REPLACE')
        unified += 1
    print("SEAMS", mesh.name, unified, "split vertices unified")


def smooth_leg_weights(mesh, factor=0.6, repeat=6):
    """Laplacian-smooth the thigh/shin weights along mesh edges, then renormalise each touched vertex."""
    legs = {g.index for g in mesh.vertex_groups if re.search(r"(Left|Right)(UpLeg|Leg)$", g.name)}
    if not legs: return
    data = mesh.data; n = len(data.vertices)
    neighbours = [[] for _ in range(n)]
    for e in data.edges: a, b = e.vertices; neighbours[a].append(b); neighbours[b].append(a)
    weights = [{g.group: g.weight for g in v.groups} for v in data.vertices]
    touched = {i for i in range(n) if legs & weights[i].keys()}
    for _ in range(2): touched |= {j for i in list(touched) for j in neighbours[i]}  # let the bend spread a little
    for _ in range(repeat):
        updated = {}
        for i in touched:
            if not neighbours[i]: continue
            for g in legs:
                avg = sum(weights[j].get(g, 0.0) for j in neighbours[i]) / len(neighbours[i])
                updated[(i, g)] = weights[i].get(g, 0.0) * (1 - factor) + avg * factor
        for (i, g), w in updated.items(): weights[i][g] = w
    for i in touched:
        total = sum(weights[i].values())
        if total <= 0: continue
        for g, w in weights[i].items():
            w /= total
            if w > 1e-4: mesh.vertex_groups[g].add([i], w, 'REPLACE')
            elif g in {x.group for x in data.vertices[i].groups}: mesh.vertex_groups[g].remove([i])
    print("SMOOTHED", mesh.name, len(touched), "vertices")


def main():
    import_fbx_args()
    chosen = {}
    for obj in bpy.data.objects:
        if obj.type != 'ARMATURE' or obj.parent is not None: continue
        role = role_of(obj.name)
        if not role: continue
        # Prefer the copy with the most animations; among equals, the newest send. (Not the sharpest texture: the
        # defence lawyer's HD re-texture came back in a white suit, and its face kept the same baked marks.)
        score = (len(own_actions(obj)), suffix_rank(obj.name))
        if role not in chosen or score > chosen[role][0]: chosen[role] = (score, obj)
    only = {role.strip() for role in os.environ.get("TRIPO_ROLES", "").split(",") if role.strip()}
    if only: chosen = {role: pick for role, pick in chosen.items() if role in only}  # e.g. TRIPO_ROLES=DefenceLawyer
    report = {"actions": [a.name for a in bpy.data.actions], "characters": {}}
    for role, (_, armature) in chosen.items():
        actions = own_actions(armature)
        # Export exactly this character's clips, one FBX take per NLA strip, named "idle", "sit", ...
        data = armature.animation_data or armature.animation_data_create()
        for track in list(data.nla_tracks): data.nla_tracks.remove(track)
        for name, action in sorted(actions.items()):
            track = data.nla_tracks.new(); track.name = name
            strip = track.strips.new(name, int(action.frame_range[0]), action); strip.name = name
        data.action = None
        objects = descendants(armature)
        # Tripo's auto-weights give a hard thigh/shin boundary; seated knees then tear long garments (the judge's gown).
        # Smoothing only the leg groups spreads the bend over the knee without touching arms, hands or face.
        for mesh in [o for o in objects if o.type == 'MESH']: unify_seam_weights(mesh); smooth_leg_weights(mesh)
        bpy.ops.object.select_all(action='DESELECT')  # export only this character
        for obj in objects: obj.hide_set(False); obj.select_set(True)
        bpy.context.view_layer.objects.active = armature
        target_dir = os.path.join(PROJECT, role); os.makedirs(target_dir, exist_ok=True)
        target = os.path.join(target_dir, role + "Rigged.fbx")
        bpy.ops.export_scene.fbx(filepath=target, use_selection=True, object_types={'ARMATURE', 'MESH'},
                                 add_leaf_bones=False, bake_anim=True, bake_anim_use_all_actions=False,
                                 bake_anim_use_nla_strips=True, bake_anim_force_startend_keying=True,
                                 path_mode='COPY', embed_textures=True, apply_scale_options='FBX_SCALE_ALL')
        # Tripo re-meshes and re-bakes: save this character's packed base colour / normal maps for Unity.
        textures = {}
        for mesh in [o for o in objects if o.type == 'MESH']:
            for material in mesh.data.materials:
                if not material or not material.use_nodes: continue
                for link in material.node_tree.links:
                    image = getattr(link.from_node, "image", None)
                    if image is None: continue
                    kind = "BaseColor" if link.to_socket.name == "Base Color" else "Normal" if link.to_socket.name == "Color" else None
                    if kind is None or kind in textures: continue
                    path = os.path.join(target_dir, "Textures", f"{role}Rigged_{kind}.png"); os.makedirs(os.path.dirname(path), exist_ok=True)
                    copy = image.copy(); copy.filepath_raw = path; copy.file_format = 'PNG'; copy.save(); bpy.data.images.remove(copy)
                    textures[kind] = path
                    if kind == "BaseColor" and role in ADVOCATES: advocate_dress(path)
        report["characters"][role] = {
            "textures": textures,
            "source": armature.name, "file": target, "clips": sorted(actions),
            "bones": [b.name for b in armature.data.bones],
            "height": max((armature.matrix_world @ b.head_local).z for b in armature.data.bones),
            "meshes": [o.name for o in objects if o.type == 'MESH'],
        }
        print("EXPORTED", role, "->", target)
    with open(REPORT, "w", encoding="utf-8") as handle: json.dump(report, handle, indent=2)
    print("REPORT", REPORT, "roles:", sorted(chosen))


main()
