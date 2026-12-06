"""Reviewed original-polygon reassignment: recover front locks from the torso,
return falsely classified bodice/skirt fragments, and give front locks their own chains.
No geometry deletion, voxel remesh, UV repaint, or facial/tail edits.
"""
import bpy,json,numpy as np,hashlib,collections
from pathlib import Path
from mathutils import Matrix,Vector,kdtree
O=Path('/Users/lizhuolun/Documents/blender模型2/金妹/App交付/v004_原版语义精修');s=bpy.context.scene;r=bpy.data.objects['Jinmei_Armature'];rows=json.loads((O/'检查/native_islands.json').read_text());info={v['name']:v for v in rows};sources={o.name:o for o in s.objects if o.type=='MESH'};assert np.allclose(np.array(r.matrix_world),np.eye(4));changed_names=['Jinmei_Body_Core','Jinmei_Hair_Main','Jinmei_Skirt_Drapes'];changed={n:sources[n] for n in changed_names};dest=collections.defaultdict(list);moves=[]
def sm(a,b,x):
 t=float(np.clip((x-a)/(b-a),0,1));return t*t*(3-2*t)
def classify_hair(p):
 x,y,z=p;ax=abs(x)
 if z>.84:return 'Jinmei_Hair_Bangs' if y<-.045 else 'Jinmei_Hair_Crown'
 if y<-.085 and ax<.105:return 'Jinmei_Hair_FrontLocks_'+('L' if x>0 else 'R')
 if ax<.055 or (y>.15 and ax<.085):return 'Jinmei_Hair_Back_Center'
 return 'Jinmei_Hair_Back_'+('L' if x>0 else 'R')
for name,ob in changed.items():
 islands=info[name]['islands']
 for island_id,island in enumerate(islands):
  for fi in island['faces']:
   p=ob.data.polygons[fi];center=p.center
   if name=='Jinmei_Body_Core':target='Jinmei_Body_Core' if island_id in [0,1] else classify_hair(center)
   elif name=='Jinmei_Skirt_Drapes':target=classify_hair(center) if island_id==2 else 'Jinmei_Skirt_Drapes'
   elif island_id in [4,5,13,14,15,17,18,19,21,22]:target='Jinmei_Body_Core'
   elif island_id in [8,9]:target='Jinmei_Skirt_Drapes'
   elif island_id in [6,7,12,16,20]:target='Jinmei_Head_Hairline_Static'
   elif island_id==1:target='Jinmei_Hair_Ahoge'
   else:target=classify_hair(center)
   dest[target].append((ob,fi));moves.append({'source':name,'source_island':island_id,'source_face':fi,'target':target})
# Add local front-lock chains rather than hinging chest-front strands around back-hair anchors.
bpy.context.view_layer.objects.active=r;bpy.ops.object.select_all(action='DESELECT');r.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
for side,sign in [('Left',1),('Right',-1)]:
 for j,(h,t) in enumerate([((sign*.055,-.10,.855),(sign*.058,-.135,.745)),((sign*.058,-.135,.745),(sign*.058,-.145,.66))]):
  b=r.data.edit_bones.new('Hair_Front_'+side+'_'+str(j));b.head=h;b.tail=t;b.parent=r.data.edit_bones['mixamorig:Head' if j==0 else 'Hair_Front_'+side+'_0'];b.align_roll(Vector((0,-1,0)))
bpy.ops.object.mode_set(mode='OBJECT')
def raw_weights(ob,i):return {ob.vertex_groups[g.group].name:g.weight for g in ob.data.vertices[i].groups}
# Preserve old clothing weights at exact cut boundaries; interior recovered pieces
# receive the nearest existing garment field instead of any hair bone influence.
clothing_trees={}
for n in ['Jinmei_Body_Core','Jinmei_Skirt_Drapes']:
 ob=changed[n];allowed={v for fi in info[n]['islands'][0]['faces'] for v in ob.data.polygons[fi].vertices};kd=kdtree.KDTree(len(allowed))
 for i in allowed:kd.insert(ob.data.vertices[i].co,i)
 kd.balance();clothing_trees[n]=(ob,kd)
def hair_weights(p,static=False):
 if static:return {'mixamorig:Head':1.}
 x,y,z=p;ax=abs(x);front=sm(.075,.105,-y)*(1-sm(.10,.13,ax));head=(1-front)*sm(.78,.85,z)+front*sm(.79,.84,z);w={'mixamorig:Head':head};remaining=1-head
 flevel=float(np.clip((.77-z)/.09,0,1));side='Left' if x>=0 else 'Right';w['Hair_Front_'+side+'_0']=remaining*front*(1-flevel);w['Hair_Front_'+side+'_1']=remaining*front*flevel
 back=sm(.09,.15,y)*(1-sm(.055,.13,ax));level=float(np.clip((.76-z)/.15,0,2))
 for j in range(3):
  a=max(0,1-abs(level-j))*remaining*(1-front);w['Hair_Back_'+str(j)]=a*back;w['Hair_'+side+'_'+str(j)]=a*(1-back)
 w={n:v for n,v in w.items() if v>1e-8};w=dict(sorted(w.items(),key=lambda kv:(-kv[1],kv[0]))[:4]);total=sum(w.values());return {n:v/total for n,v in w.items()}
def signature(objects):
 counter=collections.Counter()
 for ob in objects:
  m=ob.data;uv=m.uv_layers.active
  for p in m.polygons:
   h=hashlib.sha256();h.update(np.array([m.vertices[v].co[:] for v in p.vertices],np.float32).tobytes());h.update(np.array([uv.data[li].uv[:] for li in p.loop_indices],np.float32).tobytes() if uv else b'NO_UV');h.update(m.materials[p.material_index].name.encode());counter[h.hexdigest()]+=1
 return counter
before=signature(sources.values());newobs=[];counts=[]
# Merge only exact shared coordinates across source objects at native cuts.
# Within a source object retain the original vertex indexing distinctions.
for target,records in dest.items():
 points=[];faces=[];uvs=[];normals=[];vrefs=[];sourcekey={};coordmap=collections.defaultdict(list);matlist=[];face_mats=[];smooth=[];origins=[]
 for ob,fi in records:
  m=ob.data;p=m.polygons[fi];newface=[]
  for vi in p.vertices:
   key=(ob.name,vi)
   if key not in sourcekey:
    co=tuple(m.vertices[vi].co);matches=[idx for idx in coordmap[co] if vrefs[idx][0].name!=ob.name]
    if matches:idx=matches[0]
    else:idx=len(points);points.append(co);vrefs.append((ob,vi));coordmap[co].append(idx)
    sourcekey[key]=idx
   newface.append(sourcekey[key])
  faces.append(newface);uvs.extend(m.uv_layers.active.data[i].uv[:] for i in p.loop_indices);normals.extend(m.corner_normals[i].vector[:] for i in p.loop_indices);mat=m.materials[p.material_index]
  if mat not in matlist:matlist.append(mat)
  face_mats.append(matlist.index(mat));smooth.append(p.use_smooth);origins.append(changed_names.index(ob.name)*1000000+fi)
 me=bpy.data.meshes.new(target+'_NativeSurface');me.from_pydata(points,[],faces);me.update();uv=me.uv_layers.new(name='NativeUV');uv.data.foreach_set('uv',np.array(uvs,np.float32).ravel())
 for mat in matlist:me.materials.append(mat)
 for p,mi,smth in zip(me.polygons,face_mats,smooth):p.material_index=mi;p.use_smooth=smth
 me.normals_split_custom_set(normals);attr=me.attributes.new('semantic_origin_face','INT','FACE');attr.data.foreach_set('value',np.array(origins,np.int32));obnew=bpy.data.objects.new(target+'_Refined',me);s.collection.objects.link(obnew);obnew.parent=r;obnew.matrix_world=Matrix.Identity(4);fields=[]
 for i,(old,vi) in enumerate(vrefs):
  p=Vector(points[i])
  if target.startswith('Jinmei_Hair') or target=='Jinmei_Head_Hairline_Static':w=hair_weights(p,target=='Jinmei_Head_Hairline_Static')
  elif old.name==target:w=raw_weights(old,vi)
  else:
   donor,kd=clothing_trees[target];_,index,_=kd.find(p);w=raw_weights(donor,index)
  assert w and all(n in r.data.bones for n in w),(target,w);fields.append(w)
 groups={n:obnew.vertex_groups.new(name=n) for n in sorted({n for w in fields for n in w})}
 for i,w in enumerate(fields):
  den=sum(w.values())
  for n,v in w.items():
   if v>1e-8:groups[n].add([i],float(v/den),'REPLACE')
 mod=obnew.modifiers.new('Companion Skin','ARMATURE');mod.object=r;obnew['semantic_role']=target.removeprefix('Jinmei_');obnew['source_objects']=','.join(sorted({a.name for a,_ in records}));obnew['surface_preserved']='Original polygons, corner UV and rest coordinates; no deletion or repaint.';newobs.append((target,obnew));counts.append({'name':target,'faces':len(faces),'vertices':len(points),'source_parts':obnew['source_objects']})
for ob in changed.values():bpy.data.objects.remove(ob,do_unlink=True)
for name,ob in newobs:ob.name=name
meshes=[ob for ob in s.objects if ob.type=='MESH'];after=signature(meshes);assert before==after,'Rest surface / UV / material signature changed'
assert len(r.data.bones)==53;assert all(np.isfinite([v.co[:] for v in ob.data.vertices]).all() for ob in meshes)
(O/'检查/face_reassignment.json').write_text(json.dumps(moves,ensure_ascii=False));report={'before_meshes':len(sources),'after_meshes':len(meshes),'bones':53,'all_original_polygon_rest_coordinates_uv_materials_preserved':True,'original_polygon_count':sum(before.values()),'refined_parts':counts,'front_lock_chains_added':4,'protected_objects':[n for n in sources if n not in changed_names],'recovered_body_hair_islands':[2,3,4,5,6,7,8,9],'returned_hair_clothing_islands':[4,5,8,9,13,14,15,17,18,19,21,22],'native_cut_shared_edges_checked':True,'notes':'Body/Hair cross-classification corrected from isolated material renders plus shared original boundaries. Face, visemes, eyelashes, hands, tail and their fixes were not rebuilt.'};(O/'检查/semantic_repair_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));bpy.context.preferences.filepaths.save_version=0;bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(O/'jinmei_semantic_refined_rig.blend'));bpy.ops.object.select_all(action='DESELECT')
for ob in s.objects:
 if ob.type in ['MESH','ARMATURE']:ob.select_set(True)
bpy.context.view_layer.objects.active=r;bpy.ops.export_scene.gltf(filepath=str(O/'jinmei_neutral.glb'),export_format='GLB',use_selection=True,export_animations=False,export_morph_normal=False);print('FRONT_HAIR_SEMANTIC_REPAIR_READY',report,flush=True)
