"""Protect previous repairs and assert the local liner is a closed skinned shell."""
import bpy,json,hashlib,numpy as np,bmesh
from pathlib import Path
R=Path('/Users/lizhuolun/Documents/blender模型2');O=R/'金妹/App交付/v005_眼影与Q版衣服补洞';F=R/'金妹最终版_2026-12-05'
def state():
 s=bpy.context.scene;r=next(o for o in s.objects if o.type=='ARMATURE');bones={b.name:np.array(b.matrix_local).tolist() for b in r.data.bones};data={}
 for o in s.objects:
  if o.type!='MESH':continue
  m=o.data;h=hashlib.sha256();h.update(np.array([v.co[:] for v in m.vertices],np.float32).tobytes());h.update(str([list(p.vertices) for p in m.polygons]).encode());h.update(str([[(o.vertex_groups[g.group].name,round(g.weight,8)) for g in v.groups] for v in m.vertices]).encode())
  for u in m.uv_layers:h.update(np.array([v.uv[:] for v in u.data],np.float32).tobytes())
  if m.shape_keys:
   for k in m.shape_keys.key_blocks:h.update(k.name.encode());h.update(np.array([v.co[:] for v in k.data],np.float32).tobytes())
  data[o.name]=h.hexdigest()
 return bones,data
reports=[]
for label,prefix in [('金妹_原版','jinmei'),('金妹_Q版','jinmeiq')]:
 bpy.ops.wm.open_mainfile(filepath=str(F/(label+'_最终版.blend')));bones,data=state();bpy.ops.wm.open_mainfile(filepath=str(O/(prefix+'_repaired_rig.blend')));nb,nd=state();assert bones==nb;assert all(nd[n]==d for n,d in data.items());new=sorted(set(nd)-set(data));assert new==(['Jinmeiq_Waist_Lining_Patch'] if prefix=='jinmeiq' else [])
 result={'prefix':prefix,'old_meshes_geometry_uv_morphs_weights_identical':len(data),'all_original_rest_bones_identical':len(bones),'new_objects':new}
 if new:
  m=bpy.data.objects[new[0]].data;bm=bmesh.new();bm.from_mesh(m);assert not any(not e.is_manifold for e in bm.edges);volume=bm.calc_volume(signed=True);assert volume>0;result['liner_volume']=volume;result['liner_boundary_and_nonmanifold_edges']=0;bm.free()
  for v in m.vertices:assert 1<=len(v.groups)<=4 and abs(sum(g.weight for g in v.groups)-1)<1e-5
 reports.append(result)
(O/'检查/native_integrity_check.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2));print('ORIGINAL_GEOMETRY_UV_SHAPES_SKIN_BONES_PRESERVED',reports)
