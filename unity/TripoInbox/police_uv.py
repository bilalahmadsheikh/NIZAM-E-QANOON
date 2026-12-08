import bpy, sys, json, re
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=r"D:\fyp\unity\Assets\Art\Characters\PoliceOfficer\PoliceOfficerRigged.fbx")
arm=[o for o in bpy.context.scene.objects if o.type=='ARMATURE'][0]; arm.data.pose_position='REST'; bpy.context.view_layer.update()
mesh=[o for o in bpy.context.scene.objects if o.type=='MESH'][0]; me=mesh.data; uv=me.uv_layers.active.data
hips=(arm.matrix_world@arm.data.bones['mixamorig:Hips'].head_local).z
knee=(arm.matrix_world@arm.data.bones['mixamorig:LeftLeg'].head_local).z
waist=hips+0.03  # belt line sits just above the hip joint
polys=[]
for p in me.polygons:
    z=sum((mesh.matrix_world@me.vertices[v].co).z for v in p.vertices)/len(p.vertices)
    groups=[max(me.vertices[v].groups, key=lambda g: g.weight).group for v in p.vertices if me.vertices[v].groups]
    onArm=any(re.search("(Arm|Hand|Shoulder)", mesh.vertex_groups[g].name) for g in groups)
    if z<waist and not onArm: polys.append([list(uv[i].uv) for i in p.loop_indices])
json.dump({"hips":hips,"knee":knee,"polys":polys}, open(r"D:\fyp\unity\TripoInbox\police_lower.json","w"))
print("LOWER", len(polys), "of", len(me.polygons), "hips", round(hips,3))
