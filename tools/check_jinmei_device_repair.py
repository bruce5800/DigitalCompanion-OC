"""Numerical lower-face rigidity stress test; neutral geometry/morph data stay intact."""
import bpy,json,numpy as np,bmesh,math
from pathlib import Path
from mathutils import Matrix,Vector
R=Path('/Users/lizhuolun/Documents/blender模型2/金妹/App交付/v002_实机返修');o=bpy.data.objects['Jinmei_Face_Neck'];keys=o.data.shape_keys.key_blocks;ba=np.array([v.co[:] for v in keys[0].data]);mask=(ba[:,1]<-.0901)&(ba[:,2]>.8101);h=o.vertex_groups['mixamorig:Head'].index;weights=np.array([next((g.weight for g in v.groups if g.group==h),0) for v in o.data.vertices]);assert np.all(weights[mask]>.99999);pivot=np.array([0,-.06,.823]);errors=[];old_errors=[]
with bpy.data.libraries.load('/Users/lizhuolun/Documents/blender模型2/金妹/App交付/v001/绑定/jinmei_rig_candidate.blend',link=False) as (src,dst):dst.objects=['Jinmei_Face_Neck']
old=dst.objects[0];oldh=old.vertex_groups['mixamorig:Head'].index;oldweights=np.array([next((g.weight for g in v.groups if g.group==oldh),0) for v in old.data.vertices]);assert len(oldweights)==len(weights)
for axis in ['X','Y','Z']:
 for deg in [-35,-20,20,35]:
  rot=np.array(Matrix.Rotation(math.radians(deg),3,axis))
  for key in keys:
   points=np.array([v.co[:] for v in key.data]);rigid=(points-pivot)@rot.T+pivot;posed=points+weights[:,None]*(rigid-points);errors.append(float(np.linalg.norm(posed[mask]-rigid[mask],axis=1).max()));oldposed=points+oldweights[:,None]*(rigid-points);old_errors.append(float(np.linalg.norm(oldposed[mask]-rigid[mask],axis=1).max()))
assert max(errors)<1e-7
bm=bmesh.new();bm.from_mesh(bpy.data.objects['Jinmei_Tail_Original'].data);boundary=sum(e.is_boundary for e in bm.edges);nonmanifold=sum(not e.is_manifold for e in bm.edges);volume=bm.calc_volume(signed=True);bm.free();assert boundary==0 and nonmanifold==0 and volume>0
report={'protected_face_vertices':int(mask.sum()),'head_angles_degrees':[-35,-20,20,35],'tested_axes':['X','Y','Z'],'tested_native_morphs':list(keys.keys()),'lower_face_rigid_head_error_max':max(errors),'previous_lower_face_rigid_head_error_max':max(old_errors),'tail_boundary_edges':boundary,'tail_nonmanifold_edges':nonmanifold,'tail_signed_volume':volume};(R/'检查/stress_validation.json').write_text(json.dumps(report,indent=2));print('DEVICE_REPAIR_STRESS_PASSED',report,flush=True)
