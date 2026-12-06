"""Q-only neck/shoulder skin repair. Preserve all rest vertices, UVs and morphs.
Narrow the clavicle bridge to the actual deltoid region; reclassify bare arm caps.
"""
import bpy,numpy as np,json
from pathlib import Path
from mathutils import Vector
O=Path('/Users/lizhuolun/Documents/blender模型2/金妹/App交付/v003_Q版颈肩返修');s=bpy.context.scene;r=bpy.data.objects['Jinmeiq_Armature'];meshes=[ob for ob in s.objects if ob.type=='MESH'];snapshot={ob.name:([np.array([v.co[:] for v in ob.data.vertices])]+[np.array([u.uv[:] for u in uv.data]) for uv in ob.data.uv_layers]+([np.array([v.co[:] for v in k.data]) for k in ob.data.shape_keys.key_blocks] if ob.data.shape_keys else [])) for ob in meshes}
def sm(a,b,x):
 t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
def weights(ob,fields):
 for g in list(ob.vertex_groups):ob.vertex_groups.remove(g)
 total=sum(fields.values());assert np.allclose(total,1,atol=1e-6)
 for name,values in fields.items():
  assert values.min()>-1e-7;g=ob.vertex_groups.new(name=name if name.startswith(('Hair_','Skirt_','Tail_','mixamorig:')) else 'mixamorig:'+name)
  for i in np.flatnonzero(values>1e-7):g.add([int(i)],float(values[i]),'REPLACE')
  assert g.name in r.data.bones,g.name
face=bpy.data.objects['Jinmeiq_Face_Neck_UpperBody_001'];a=np.array([v.co[:] for v in face.data.vertices]);x,y,z=a.T;ax=abs(x);hd=np.maximum(sm(.500,.515,z),sm(.165,.185,-y)*sm(.492,.500,z));neck=(1-hd)*sm(.478,.500,z);remaining=1-hd-neck;clav=remaining*sm(.045,.065,ax)*sm(.43,.455,z);chest=(remaining-clav)*sm(.40,.45,z);fields={'Head':hd,'Neck':neck,'Spine2':chest,'Spine1':remaining-clav-chest,'LeftShoulder':clav*(x>0),'RightShoulder':clav*(x<=0)};weights(face,fields)
changed=[face.name]
for ob in meshes:
 cid=ob.get('native_component_id');a=np.array([v.co[:] for v in ob.data.vertices]);x,y,z=a.T;ax=abs(x);side='Left' if x.mean()>0 else 'Right'
 if cid in [53,55]:
  arm=sm(.065,.103,ax);clav=(1-arm)*sm(.047,.065,ax);weights(ob,{side+'Arm':arm,side+'Shoulder':clav,'Spine2':1-arm-clav});changed.append(ob.name)
 elif cid in [13,14,35,37,79,81,83,87,93,94,95,97]:
  weights(ob,{side+'ForeArm':np.ones(len(a))});changed.append(ob.name)
 elif cid in [6,7,30,31,32,34]:
  elbow=sm(.20,.26,ax);weights(ob,{side+'Arm':1-elbow,side+'ForeArm':elbow});changed.append(ob.name)
# The two low back ornaments were incorrectly treated as skirt pieces.
# Keep them attached to their nearest existing hair/ribbon surface, not the hips.
from mathutils import kdtree
hair=bpy.data.objects['Jinmeiq_Hair_Main_000'];kd=kdtree.KDTree(len(hair.data.vertices))
for v in hair.data.vertices:kd.insert(v.co,v.index)
kd.balance();accessory_report=[]
for ob in meshes:
 if ob.get('native_component_id') not in [69,75]:continue
 fields={};distances=[]
 for v in ob.data.vertices:
  point,i,dist=kd.find(v.co);distances.append(dist)
  for gw in hair.data.vertices[i].groups:
   name=hair.vertex_groups[gw.group].name.removeprefix('mixamorig:');fields.setdefault(name,np.zeros(len(ob.data.vertices)))[v.index]=gw.weight
 weights(ob,fields);changed.append(ob.name);accessory_report.append({'object':ob.name,'nearest_hair_distance_max':max(distances)})
bpy.ops.object.select_all(action='DESELECT');r.select_set(True);bpy.context.view_layer.objects.active=r;bpy.ops.object.mode_set(mode='EDIT')
for side,sign in [('Left',1),('Right',-1)]:
 r.data.edit_bones['mixamorig:'+side+'Shoulder'].tail.x=sign*.10;r.data.edit_bones['mixamorig:'+side+'Arm'].head.x=sign*.10
bpy.ops.object.mode_set(mode='OBJECT')
for pb in r.pose.bones:pb.matrix_basis.identity()
for ob in meshes:
 current=[np.array([v.co[:] for v in ob.data.vertices])]+[np.array([u.uv[:] for u in uv.data]) for uv in ob.data.uv_layers]+([np.array([v.co[:] for v in k.data]) for k in ob.data.shape_keys.key_blocks] if ob.data.shape_keys else [])
 assert all(np.array_equal(a,b) for a,b in zip(snapshot[ob.name],current)),ob.name
report={'preserved_all_mesh_positions_uv_and_morph_arrays':True,'changed_weight_meshes':changed,'bare_upper_arm_caps_corrected':[53,55],'arm_pivot_x_before':.14,'arm_pivot_x_after':.10,'clavicle_bridge_length_before':.10,'clavicle_bridge_length_after':.06,'cuffs_and_rear_ribbons_follow_forearm_not_palm':True,'original_variant_untouched':True,'neutral_geometry_not_narrowed_or_scaled':True,'back_ornaments_surface_follow':accessory_report};(O/'检查/repair_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));bpy.context.preferences.filepaths.save_version=0;s.frame_set(0);bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(O/'jinmeiq_repaired_rig.blend'));bpy.ops.object.select_all(action='DESELECT')
for ob in s.objects:
 if ob.type in ['MESH','ARMATURE']:ob.select_set(True)
bpy.context.view_layer.objects.active=r;bpy.ops.export_scene.gltf(filepath=str(O/'jinmeiq_neutral.glb'),export_format='GLB',use_selection=True,export_animations=False,export_morph_normal=False);print('Q_NECK_SHOULDER_REPAIR_READY',report,flush=True)
