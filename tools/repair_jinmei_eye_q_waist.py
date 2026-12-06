"""Two local device fixes. Preserve all old geometry, UV, expressions and bones.
Adult: replace only baked shadow albedo above the gold (character-left) eye.
Q: add a closed purple under-bow waist lining; original bow/jewel stay intact.
No texture raster repaint, remesh, expression reconstruction or bone edits.
"""
import bpy,json,numpy as np,collections
from pathlib import Path
from mathutils import Vector,Matrix,kdtree
R=Path('/Users/lizhuolun/Documents/blender模型2');O=R/'金妹/App交付/v005_眼影与Q版衣服补洞';F=R/'金妹最终版_2026-12-05'
def sm(a,b,x):
 t=float(np.clip((x-a)/(b-a),0,1));return t*t*(3-2*t)
def srgb(v):return np.where(v<=.04045,v/12.92,((v+.055)/1.055)**2.4)
def material(name,attr,unlit):
 mat=bpy.data.materials.new(name);mat.use_nodes=True;ns=mat.node_tree.nodes;ns.clear();vc=ns.new('ShaderNodeVertexColor');vc.layer_name=attr;out=ns.new('ShaderNodeOutputMaterial')
 if unlit:n=ns.new('ShaderNodeEmission');mat.node_tree.links.new(vc.outputs['Color'],n.inputs['Color'])
 else:n=ns.new('ShaderNodeBsdfPrincipled');n.inputs['Roughness'].default_value=.72;mat.node_tree.links.new(vc.outputs['Color'],n.inputs['Base Color'])
 mat.node_tree.links.new(n.outputs[0],out.inputs['Surface']);return mat
def reset():
 s=bpy.context.scene;r=next(o for o in s.objects if o.type=='ARMATURE');r.animation_data_clear()
 for pb in r.pose.bones:pb.matrix_basis.identity()
 for ob in s.objects:
  if ob.type=='MESH':ob.hide_render=False
  if ob.type=='EMPTY' and 'ExpressionControls' in ob.name:
   for k in list(ob.keys()):
    if isinstance(ob[k],float):ob[k]=0.
   ob.update_tag()
 s.frame_set(0);bpy.context.view_layer.update();return s,r
reports=[]
for prefix,label in [('jinmei','金妹_原版'),('jinmeiq','金妹_Q版')]:
 bpy.ops.wm.open_mainfile(filepath=str(F/(label+'_最终版.blend')));s,r=reset()
 if prefix=='jinmei':
  ob=bpy.data.objects['Jinmei_Face_Neck'];m=ob.data;uv=m.uv_layers.active;im=next(n.image for n in m.materials[0].node_tree.nodes if n.type=='TEX_IMAGE');W,H=im.size;buf=np.empty(W*H*4,np.float32);im.pixels.foreach_get(buf);pix=buf.reshape(H,W,4)
  def sample(q):
   xx=float(np.clip(q.x*(W-1),0,W-1));yy=float(np.clip(q.y*(H-1),0,H-1));x0,y0=int(xx),int(yy);fx,fy=xx-x0,yy-y0;return ((pix[y0,x0,:3]*(1-fx)+pix[y0,min(x0+1,W-1),:3]*fx)*(1-fy)+(pix[min(y0+1,H-1),x0,:3]*(1-fx)+pix[min(y0+1,H-1),min(x0+1,W-1),:3]*fx)*fy)
  # Fit clean neighboring skin, excluding the baked vertical streak, old brow,
  # eyeball and outer eye contour. Geometry/UV/morphs remain untouched.
  donors=[]
  for p in m.polygons:
   if p.material_index:continue
   for li in p.loop_indices:
    x,y,z=m.vertices[m.loops[li].vertex_index].co;c=sample(uv.data[li].uv)
    if y<-.075 and .010<x<.070 and .880<z<.903 and not(.023<x<.041) and c[0]>.78 and c[1]>.60 and c[2]>.56:
     donors.append((x,z,c))
  assert len(donors)>10,len(donors)
  def feat(x,z):return [1,(x-.04)*30,(z-.89)*40]
  X=np.array([feat(x,z) for x,z,c in donors]);Y=np.array([c for x,z,c in donors]);coef=np.linalg.lstsq(X,Y,rcond=None)[0];attr=m.color_attributes.new(name='Jinmei_LeftUpperEyeSkin',type='FLOAT_COLOR',domain='CORNER')
  for a in attr.data:a.color=(1,1,1,1)
  mat=material('Jinmei_LeftUpperEyeSkin_Clean',attr.name,True);m.materials.append(mat);mi=len(m.materials)-1;changed=[]
  for p in m.polygons:
   if p.material_index:continue
   xyz=np.array([m.vertices[v].co[:] for v in p.vertices]);x,y,z=xyz.mean(0)
   if not(.013<x<.069 and y<-.075 and .873<z<.904):continue
   strength=[]
   for li in p.loop_indices:
    v=m.vertices[m.loops[li].vertex_index];x,y,z=v.co;raw=sample(uv.data[li].uv);clean=np.clip(np.array(feat(x,z))@coef,0,1)
    # Feather in 3D on clean skin, but keep the entire eye contour/lash below.
    alpha=sm(.013,.020,x)*(1-sm(.060,.069,x))*sm(.873,.879,z)*(1-sm(.898,.904,z))
    # Only dark baked contamination is lifted; clean albedo is not flattened.
    darkness=sm(.008,.045,float(np.mean(clean-raw)));alpha*=darkness;strength.append(alpha);col=raw*(1-alpha)+clean*alpha;attr.data[li].color=(*srgb(col),1)
   if max(strength)>1e-5:p.material_index=mi;changed.append(p.index)
  assert changed;report={'prefix':prefix,'fix':'Local baked upper-left-eye shadow albedo cleanup; real lashes preserved','changed_material_faces':changed,'clean_skin_donors':len(donors),'geometry_uv_weights_shapes_unchanged':True,'bones':len(r.data.bones)}
 else:
  # Closed, gently curved lining underneath the original waist bow and gem.
  # It overlaps the upper/lower garments, rather than moving/deleting ornaments.
  nx,nz=18,14;verts=[];faces=[];colors=[];params=[]
  for depth in [0,.003]:
   for iz in range(nz+1):
    t=iz/nz;z=.355+t*.064
    for ix in range(nx+1):
     u=ix/nx;width=.065*np.sqrt(max(.02,1-((z-.387)/.032)**2));x=(u-.5)*2*width;y=-.192+t*.010+.020*(x/.065)**2+depth;verts.append((x,y,z));params.append((u,t));shade=np.array([.40,.265,.66])*(.91+.09*t+.025*np.cos(u*np.pi));colors.append(srgb(shade))
  N=(nx+1)*(nz+1)
  for iz in range(nz):
   for ix in range(nx):
    a=iz*(nx+1)+ix;b=a+1;c=b+nx+1;d=a+nx+1;faces.extend([(a,b,c,d),(a+N,d+N,c+N,b+N)])
  ring=list(range(nx+1))+[j*(nx+1)+nx for j in range(1,nz+1)]+[nz*(nx+1)+j for j in range(nx-1,-1,-1)]+[j*(nx+1) for j in range(nz-1,0,-1)]
  for a,b in zip(ring,ring[1:]+ring[:1]):faces.append((a,a+N,b+N,b))
  me=bpy.data.meshes.new('Jinmeiq_Waist_Lining_Closed');me.from_pydata(verts,[],faces);me.update();ob=bpy.data.objects.new('Jinmeiq_Waist_Lining_Patch',me);s.collection.objects.link(ob);ob.parent=r;ob.matrix_world=Matrix.Identity(4);uv=me.uv_layers.new(name='WaistLiningUV');attr=me.color_attributes.new(name='Jinmeiq_WaistLiningPurple',type='FLOAT_COLOR',domain='CORNER')
  for p in me.polygons:
   p.use_smooth=True
   for li in p.loop_indices:vi=me.loops[li].vertex_index;uv.data[li].uv=params[vi];attr.data[li].color=(*colors[vi],1)
  me.materials.append(material('Jinmeiq_Waist_Lining_Purple',attr.name,True))
  # Match the upper body and skirt attachment at the concealed overlapping ends.
  donors={}
  for role,name,z0,z1 in [('top','Jinmeiq_Face_Neck_UpperBody_001',.397,.442),('bottom','Jinmeiq_Skirt_Main_003',.342,.389)]:
   src=bpy.data.objects[name];vs=[v for v in src.data.vertices if abs(v.co.x)<.09 and v.co.y<-.16 and z0<v.co.z<z1];assert vs;kd=kdtree.KDTree(len(vs))
   for i,v in enumerate(vs):kd.insert(v.co,i)
   kd.balance();donors[role]=(src,vs,kd)
  fields=[]
  for co,(u,t) in zip(verts,params):
   w=collections.defaultdict(float)
   for role,factor in [('top',sm(.18,.82,t)),('bottom',1-sm(.18,.82,t))]:
    src,vs,kd=donors[role];q=Vector(co);q.z=.414 if role=='top' else .370;near=kd.find_n(q,min(4,len(vs)));den=sum(1/max(d,1e-4)**2 for p,i,d in near)
    for p,i,d in near:
     for g in vs[i].groups:
      n=src.vertex_groups[g.group].name;assert not n.startswith(('Hair_','Tail_'));w[n]+=factor*g.weight/max(d,1e-4)**2/den
   w=dict(sorted(w.items(),key=lambda a:-a[1])[:4]);total=sum(w.values());fields.append({n:v/total for n,v in w.items() if v>1e-8})
  groups={n:ob.vertex_groups.new(name=n) for n in sorted({n for f in fields for n in f})}
  for i,f in enumerate(fields):
   for n,w in f.items():groups[n].add([i],w,'REPLACE')
  mod=ob.modifiers.new('Companion Skin','ARMATURE');mod.object=r;ob['repair_scope']='Closed under-bow garment lining; all original surfaces/ornaments preserved';report={'prefix':prefix,'fix':'Closed purple waist lining under original bow/gem','new_mesh':ob.name,'new_vertices':len(verts),'new_faces':len(faces),'original_objects_geometry_uv_weights_shapes_unchanged':True,'bones':len(r.data.bones)}
 reports.append(report);bpy.context.preferences.filepaths.save_version=0;bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(O/(prefix+'_repaired_rig.blend')));bpy.ops.object.select_all(action='DESELECT')
 for o in s.objects:
  if o.type in ['MESH','ARMATURE']:o.select_set(True)
 bpy.context.view_layer.objects.active=r;bpy.ops.export_scene.gltf(filepath=str(O/(prefix+'_neutral.glb')),export_format='GLB',use_selection=True,export_animations=False,export_morph_normal=False)
 import sys
 sys.path.insert(0,str(Path(__file__).parent));from normalize_jinmei_patch_colors import normalize
 normalize(O/(prefix+'_neutral.glb'))
(O/'检查/repair_report.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2));print('EYE_AND_Q_WAIST_REPAIR_STAGED',reports,flush=True)
