import bpy,json,numpy as np,math,bmesh
from pathlib import Path
from mathutils import Matrix
O=Path('/Users/lizhuolun/Documents/blender模型2/金妹/App交付/v003_Q版颈肩返修');r=bpy.data.objects['Jinmeiq_Armature'];face=bpy.data.objects['Jinmeiq_Face_Neck_UpperBody_001'];ba=np.array([v.co[:] for v in face.data.vertices]);mask=(ba[:,2]>.515)|((ba[:,2]>.500)&(ba[:,1]<-.185));old=json.loads((O/'检查/anatomy.json').read_text())[face.name];oldhead=np.array([w.get('mixamorig:Head',0) for w in old['weights']])
def weights(ob,name):
 group=ob.vertex_groups.get('mixamorig:'+name)
 return np.array([next((g.weight for g in v.groups if group and g.group==group.index),0) for v in ob.data.vertices])
head=weights(face,'Head');assert np.all(head[mask]>.99999);pivot=np.array(r.data.bones['mixamorig:Head'].head_local);errors=[];previous=[]
for axis in ['X','Y','Z']:
 for deg in [-35,-20,20,35]:
  rot=np.array(Matrix.Rotation(math.radians(deg),3,axis))
  for key in face.data.shape_keys.key_blocks:
   points=np.array([v.co[:] for v in key.data]);delta=(points-pivot)@rot.T+pivot-points;errors.append(float(np.linalg.norm((1-head[mask,None])*delta[mask],axis=1).max()));previous.append(float(np.linalg.norm((1-oldhead[mask,None])*delta[mask],axis=1).max()))
assert max(errors)<1e-7
shoulders=[]
for side,cid,sg in [('Left',55,1),('Right',53,-1)]:
 ob=next(o for o in bpy.context.scene.objects if o.get('native_component_id')==cid);points=np.array([v.co[:] for v in ob.data.vertices]);lo,hi=points[:,0].min(),points[:,0].max();pivot=r.data.bones['mixamorig:'+side+'Arm'].head_local.x;assert lo<pivot<hi;surface=abs(points[:,0])>.106;assert surface.any() and np.all(weights(ob,side+'Arm')[surface]>.99999)
 sleeve=next(o for o in bpy.context.scene.objects if o.get('native_component_id')==(7 if side=='Left' else 6));inner=np.array([abs(v.co.x)<.14 for v in sleeve.data.vertices]);assert np.all(weights(sleeve,side+'Arm')[inner]>.99999);cuff=next(o for o in bpy.context.scene.objects if o.get('native_component_id')==(14 if side=='Left' else 13));assert np.all(weights(cuff,side+'ForeArm')>.99999) and np.max(weights(cuff,side+'Hand'))==0;shoulders.append({'side':side,'upper_arm_pivot_inside_skin':True,'skin_sleeve_interface_same_rigid_bone':True,'cuff_not_dragged_by_wrist':True})
for ob in bpy.context.scene.objects:
 if ob.type!='MESH':continue
 assert all(g.name in r.data.bones for g in ob.vertex_groups),(ob.name,'unknown group')
 sums=np.array([sum(g.weight for g in v.groups) for v in ob.data.vertices]);assert np.allclose(sums,1,atol=1e-5),(ob.name,sums.min(),sums.max())
 if ob.data.shape_keys:assert all(np.isfinite([v.co[:] for v in k.data]).all() for k in ob.data.shape_keys.key_blocks)
tail=bpy.data.objects['Jinmeiq_Tail'];bm=bmesh.new();bm.from_mesh(tail.data);assert not any(e.is_boundary or not e.is_manifold for e in bm.edges);bm.free();report={'protected_face_points':int(mask.sum()),'face_three_axis_35deg_all_shapes_max_error':max(errors),'previous_neck_pull_error_max':max(previous),'shoulders':shoulders,'all_weights_normalized':True,'all_groups_bind_real_bones':True,'all_shapes_finite':True,'tail_still_closed':True};(O/'检查/stress_validation.json').write_text(json.dumps(report,indent=2));print('Q_REPAIR_STRESS_VALIDATION_PASSED',report,flush=True)
