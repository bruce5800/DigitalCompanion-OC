"""Adult-only repair: rigid facial skin vs neck, closed tail side wall.
Preserve neutral face, all facial deltas, original tail vertices/UVs. New rig is staged.
"""
import bpy,bmesh,numpy as np,json
from pathlib import Path
from mathutils import Vector
R=Path('/Users/lizhuolun/Documents/blender模型2/金妹/App交付/v002_实机返修');R.mkdir(exist_ok=True);s=bpy.context.scene;face=bpy.data.objects['Jinmei_Face_Neck'];a=np.array([v.co[:] for v in face.data.vertices]);oldkeys={k.name:np.array([v.co[:] for v in k.data]) for k in face.data.shape_keys.key_blocks}
def smooth(lo,hi,x):
 t=np.clip((x-lo)/(hi-lo),0,1);return t*t*(3-2*t)
x,y,z=a.T;head=np.maximum(smooth(.808,.820,z),smooth(.070,.090,-y)*smooth(.804,.810,z));ids=list(range(len(a)))
for name,val in [('mixamorig:Head',head),('mixamorig:Neck',1-head)]:
 g=face.vertex_groups[name];g.remove(ids)
 for i,w in enumerate(val):
  if w>1e-8:g.add([i],float(w),'REPLACE')
rig=bpy.data.objects['Jinmei_Armature'];t=bpy.data.objects['Jinmei_Tail_Original'];m=t.data;oldco=np.array([v.co[:] for v in m.vertices]);olduv=np.array([v.uv[:] for v in m.uv_layers.active.data]);original_face_count=len(m.polygons)
bm=bmesh.new();bm.from_mesh(m);bm.verts.ensure_lookup_table();be=[e for e in bm.edges if e.is_boundary];assert len(be)==34;uv=bm.loops.layers.uv.active;df=bm.verts.layers.deform.active;label=bm.faces.layers.int.new('adult_device_tail_patch');ordered=[be[0].verts[0]];prev=None
while True:
 options=[e.other_vert(ordered[-1]) for e in ordered[-1].link_edges if e in be and e.other_vert(ordered[-1])!=prev];nxt=next(v for v in options if v==ordered[0] or v not in ordered)
 if nxt==ordered[0]:break
 prev=ordered[-1];ordered.append(nxt)
assert len(ordered)==34
center=sum((v.co for v in ordered),Vector())/34;segments=[(b.head_local.copy(),b.tail_local.copy()) for b in rig.data.bones if b.name.startswith('Tail_')]
def axis(p):
 q=[]
 for h,e in segments:
  d=e-h;c=h+d*max(0,min(1,(p-h).dot(d)/d.length_squared));q.append(c)
 return min(q,key=lambda c:(p-c).length_squared)
normal=sum((f.normal for e in be for f in e.link_faces),Vector()).normalized()
if normal.dot(center-axis(center))<0:normal=-normal
c=bm.verts.new(center+normal*.008);ring=[bm.verts.new(v.co*.5+c.co*.5+normal*.002) for v in ordered];newv=ring+[c];newf=[]
for i,v in enumerate(ordered):
 j=(i+1)%34;newf.extend([bm.faces.new((v,ordered[j],ring[j],ring[i])),bm.faces.new((ring[i],ring[j],c))])
for v in newv:
 near=sorted(ordered,key=lambda w:(v.co-w.co).length_squared)[:4];influence={}
 for w in near:
  f=1/max((w.co-v.co).length_squared,1e-8)
  for gi,weight in w[df].items():influence[gi]=influence.get(gi,0)+f*weight
 selected=sorted(influence.items(),key=lambda kv:kv[1],reverse=True)[:4];den=sum(w for _,w in selected)
 for gi,w in selected:v[df][gi]=w/den
for f in newf:f[label]=1;f.smooth=True
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));assert not any(e.is_boundary or not e.is_manifold for e in bm.edges);bm.to_mesh(m);bm.free();m.normals_split_custom_set([(0,0,0)]*len(m.loops));assert np.array_equal(oldco,np.array([v.co[:] for v in m.vertices[:len(oldco)]]));assert np.array_equal(olduv,np.array([v.uv[:] for v in m.uv_layers.active.data[:len(olduv)]]))
# Sample just inside original neighboring UV faces; interpolate only the new patch.
patch=[p for p in m.polygons if m.attributes['adult_device_tail_patch'].data[p.index].value];pv={v for p in patch for v in p.vertices};boundary=[v for v in pv if v<len(oldco)];interior=sorted(pv-set(boundary));uv=m.uv_layers.active;im=next(n.image for n in m.materials[0].node_tree.nodes if n.type=='TEX_IMAGE');W,H=im.size;buf=np.empty(W*H*4,np.float32);im.pixels.foreach_get(buf);pix=buf.reshape(H,W,4);samples={v:[] for v in boundary}
for p in m.polygons[:original_face_count]:
 uc=sum((uv.data[i].uv for i in p.loop_indices),Vector((0,0)))/len(p.loop_indices)
 for li in p.loop_indices:
  vi=m.loops[li].vertex_index
  if vi in samples:
   q=uv.data[li].uv*.93+uc*.07;rgb=pix[int(np.clip(q.y*(H-1),0,H-1)),int(np.clip(q.x*(W-1),0,W-1)),:3];samples[vi].append(np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4))
colors={v:np.mean(samples[v],axis=0) for v in boundary};adj={v:set() for v in pv}
for p in patch:
 for va,vb in p.edge_keys:adj[va].add(vb);adj[vb].add(va)
idx={v:i for i,v in enumerate(interior)};A=np.zeros((len(idx),len(idx)));B=np.zeros((len(idx),3))
for v,i in idx.items():
 A[i,i]=len(adj[v])
 for w in adj[v]:
  if w in idx:A[i,idx[w]]-=1
  else:B[i]+=colors[w]
sol=np.linalg.solve(A,B)
for v,i in idx.items():colors[v]=sol[i]
for attr in list(m.color_attributes):m.color_attributes.remove(attr)
attr=m.color_attributes.new(name='AdultTailRepairColor',type='FLOAT_COLOR',domain='CORNER')
for item in attr.data:item.color=(1,1,1,1)
for p in patch:
 for li in p.loop_indices:attr.data[li].color=(*colors[m.loops[li].vertex_index],1)
mat=bpy.data.materials.new('Jinmei_DeviceTail_Patch');mat.use_nodes=True;vc=mat.node_tree.nodes.new('ShaderNodeVertexColor');vc.layer_name=attr.name;mat.node_tree.links.new(vc.outputs['Color'],mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color']);m.materials.append(mat)
for p in patch:p.material_index=len(m.materials)-1
for name,arr in oldkeys.items():assert np.array_equal(arr,np.array([v.co[:] for v in face.data.shape_keys.key_blocks[name].data]))
report={'face_basis_and_all_shapes_unchanged':True,'rigid_face_vertices':int((head>.99999).sum()),'head_neck_transition_only_below_jaw':True,'tail_boundary_edges_before':34,'tail_boundary_edges_after':0,'tail_original_vertices_and_uv_exact':True,'new_tail_vertices':len(newv),'new_tail_faces':len(newf),'patch_color':'Harmonic native boundary colors; high-frequency fur strokes remain approximate.','other_characters_changed':False};(R/'检查/repair_report.json').write_text(json.dumps(report,indent=2));bpy.context.preferences.filepaths.save_version=0;bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(R/'jinmei_repaired_rig.blend'));bpy.ops.object.select_all(action='DESELECT')
for o in s.objects:
 if o.type in ['MESH','ARMATURE']:o.select_set(True)
bpy.context.view_layer.objects.active=rig;bpy.ops.export_scene.gltf(filepath=str(R/'jinmei_neutral.glb'),export_format='GLB',use_selection=True,export_animations=False,export_morph_normal=False);print('ADULT_DEVICE_REPAIR_READY',report,flush=True)
