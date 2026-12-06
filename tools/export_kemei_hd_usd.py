"""Assemble independent baked GLBs as a shared RealityKit USDC set, retaining PBR."""
import argparse,importlib.util,json,hashlib
from pathlib import Path
import numpy as np
from PIL import Image
from io import BytesIO
from scipy.spatial.transform import Rotation
from pxr import Usd,UsdGeom,UsdSkel,UsdShade,Sdf,Vt,Gf
from export_kemeiq_assets import sample,reverse_faces,CLIPS
BASE=Path('/Users/lizhuolun/Desktop/DigitalCompanion/tools/blend_pipeline/export_character_usdc_set.py')
spec=importlib.util.spec_from_file_location('converter',BASE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def compact_skin(src):
 # Remove MMD solver-only leaves after baking. Keep every weighted joint
 # and its complete ancestor chain; mesh weights and final poses are exact.
 old=list(src.joints);oldset=set(old);used=set();joint_accessors=set()
 for mesh in src.g['meshes']:
  for prim in mesh['primitives']:
   a=prim['attributes']
   for key,accessor in a.items():
    if not key.startswith('JOINTS_'):continue
    joint_accessors.add(accessor);ji=src.acc(accessor).astype(int);w=src.acc(a[key.replace('JOINTS_','WEIGHTS_')]);used.update(old[i] for i in np.unique(ji[w>0]))
 for node in list(used):
  while src.parents.get(node) in oldset:node=src.parents[node];used.add(node)
 keep=[i for i,node in enumerate(old) if node in used];remap=np.zeros(len(old),dtype=np.int32);remap[keep]=np.arange(len(keep));original=src.acc;ibm=src.skin['inverseBindMatrices']
 def acc(i):
  values=original(i)
  if i==ibm:return values[keep]
  if i in joint_accessors:return remap[values.astype(int)]
  return values
 src.acc=acc;src.joints=[old[i] for i in keep];src.skin['joints']=src.joints
 for anim in src.g['animations']:anim['channels']=[c for c in anim['channels'] if c['target']['node'] in used or c['target']['path']=='weights']
 return len(old),len(keep)
def pbr_maps(stage,src,out):
 images=[f'kemei_tex_{i:02d}.'+{'image/png':'png','image/jpeg':'jpg'}[im['mimeType']] for i,im in enumerate(src.g['images'])]
 for i,mat in enumerate(src.g['materials']):
  base=f'/root/_materials/mat_{i:02d}';shader=UsdShade.Shader.Get(stage,base+'/Surface');p=mat.get('pbrMetallicRoughness',{})
  def tex(info,label,space='raw',scale=None,bias=None):
   source=src.g['textures'][info['index']]['source'];t=UsdShade.Shader.Define(stage,base+'/'+label);t.CreateIdAttr('UsdUVTexture');t.CreateInput('file',Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath('./'+images[source]));t.CreateInput('sourceColorSpace',Sdf.ValueTypeNames.Token).Set(space)
   t.CreateInput('st',Sdf.ValueTypeNames.Float2).ConnectToSource(UsdShade.Shader.Get(stage,base+'/Primvar').CreateOutput('result',Sdf.ValueTypeNames.Float2))
   if scale:t.CreateInput('scale',Sdf.ValueTypeNames.Float4).Set(Gf.Vec4f(*scale))
   if bias:t.CreateInput('bias',Sdf.ValueTypeNames.Float4).Set(Gf.Vec4f(*bias))
   return t
  if 'metallicRoughnessTexture' in p:
   info=p['metallicRoughnessTexture'];im=src.g['images'][src.g['textures'][info['index']]['source']];pixels=np.array(Image.open(BytesIO(src.view_data(im['bufferView']))).convert('RGB'))
   # RealityKit does not consistently honour g/b scalar texture outputs.
   for key,ch in [('roughness',1),('metallic',2)]:
    name=f'kemei_mat_{i:02d}_{key}.png';Image.fromarray(pixels[:,:,ch]).save(out/name);t=UsdShade.Shader.Define(stage,base+'/'+key);t.CreateIdAttr('UsdUVTexture');t.CreateInput('file',Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath('./'+name));t.CreateInput('sourceColorSpace',Sdf.ValueTypeNames.Token).Set('raw');t.CreateInput('st',Sdf.ValueTypeNames.Float2).ConnectToSource(UsdShade.Shader.Get(stage,base+'/Primvar').CreateOutput('result',Sdf.ValueTypeNames.Float2));shader.CreateInput(key,Sdf.ValueTypeNames.Float).ConnectToSource(t.CreateOutput('r',Sdf.ValueTypeNames.Float))
  if 'normalTexture' in mat:
   t=tex(mat['normalTexture'],'Normal',scale=(2,2,2,1),bias=(-1,-1,-1,0));shader.CreateInput('normal',Sdf.ValueTypeNames.Normal3f).ConnectToSource(t.CreateOutput('rgb',Sdf.ValueTypeNames.Float3))
  if 'emissiveTexture' in mat:
   factor=mat.get('emissiveFactor',[1,1,1]);strength=mat.get('extensions',{}).get('KHR_materials_emissive_strength',{}).get('emissiveStrength',1);t=tex(mat['emissiveTexture'],'Emission','sRGB',scale=tuple(v*strength for v in factor)+(1,));shader.CreateInput('emissiveColor',Sdf.ValueTypeNames.Color3f).ConnectToSource(t.CreateOutput('rgb',Sdf.ValueTypeNames.Float3))
def deduplicate_textures(stage,out):
 canonical={};used=set()
 for prim in stage.Traverse():
  if not prim.IsA(UsdShade.Shader):continue
  inp=UsdShade.Shader(prim).GetInput('file')
  if not inp:continue
  old=Path(inp.Get().path).name;path=out/old;assert path.is_file();digest=hashlib.sha256(path.read_bytes()).hexdigest();name=canonical.setdefault(digest,old);inp.Set(Sdf.AssetPath('./'+name));used.add(name)
 for path in out.glob('kemei_*.png'):
  if path.name not in used:path.unlink() # Only this run's generated staging files.
 return len(used)
def calibrate_arm_reference(src,rot):
 # Rokoko REST transfers source T-pose deltas onto this PMX's A-pose.
 # Build a temporary T reference without changing bind matrices or mesh.
 # This is the same reference compensation used by retarget_mixamo_named_glb.
 parents=[src.joints.index(src.parents[j]) if src.parents.get(j) in src.joints else -1 for j in src.joints];lookup={src.nodes[node]['name']:j for j,node in enumerate(src.joints)};rest=[Rotation.from_matrix(src.world(node)[:3,:3]) for node in src.joints];reference=[];aim={}
 for side,sign in [('Left',1),('Right',-1)]:
  aim[lookup['mixamorig_'+side+'Arm']]=(lookup['mixamorig_'+side+'ForeArm'],sign)
  aim[lookup['mixamorig_'+side+'ForeArm']]=(lookup['mixamorig_'+side+'Hand'],sign)
 for j,node in enumerate(src.joints):
  p=parents[j];delta=reference[p]*rest[p].inv() if p>=0 else Rotation.identity();q=delta*rest[j]
  if j in aim:
   child,sign=aim[j];direction=delta.apply(src.world(src.joints[child])[:3,3]-src.world(node)[:3,3]);direction/=np.linalg.norm(direction);want=np.array([sign,0.,0.]);axis=np.cross(direction,want);norm=np.linalg.norm(axis)
   if norm>1e-9:q=Rotation.from_rotvec(axis/norm*np.arctan2(norm,np.dot(direction,want)))*q
  reference.append(q)
 original=[];updated=[]
 for j,node in enumerate(src.joints):
  p=parents[j];local=Rotation.from_quat(rot[:,j]);world=original[p]*local if p>=0 else local;original.append(world);name=src.nodes[node]['name'];mapped=name.startswith(('mixamorig_LeftArm','mixamorig_RightArm','mixamorig_LeftForeArm','mixamorig_RightForeArm','mixamorig_LeftHand','mixamorig_RightHand'))
  newworld=world*rest[j].inv()*reference[j] if mapped else (updated[p]*local if p>=0 else local);updated.append(newworld);rot[:,j]=(updated[p].inv()*newworld if p>=0 else newworld).as_quat()
def stabilize_secondary(src,rot,trans,scale,info,prefixes):
 # MMD COPY_LOCATION/STRETCH helpers can pull a strand back to standing-world
 # anchors on a lowered seated head. Preserve authored local segment lengths.
 physical=set(info['physics_bones']);inv={v:k for k,v in info['bone_renames'].items()};changed=0
 for j,node in enumerate(src.joints):
  name=src.nodes[node]['name']
  if name not in physical:continue
  assert node not in prefixes
  n=src.nodes[node];trans[:,j]=n.get('translation',[0,0,0]);scale[:,j]=n.get('scale',[1,1,1]);rest=Rotation.from_quat(n.get('rotation',[0,0,0,1]));delta=(rest.inv()*Rotation.from_quat(rot[:,j])).as_rotvec();angle=np.linalg.norm(delta,axis=1);original=inv.get(name,'');limit=np.deg2rad(12 if any(k in original for k in ['fa','hair','发']) else 5);delta*=np.minimum(1,limit/np.maximum(angle,1e-9))[:,None];rot[:,j]=(rest*Rotation.from_rotvec(delta)).as_quat();changed+=1
 return changed
def ground(src,rot,trans,scale):
 from scipy.spatial.transform import Rotation
 # Ground actual boot vertices, not ankle heads; retain horizontal motion.
 boots=[]
 for mesh in src.g['meshes']:
  for prim in mesh['primitives']:
   if '鞋子' not in src.g['materials'][prim['material']]['name']:continue
   a=prim['attributes'];ps=src.acc(a['POSITION']);ji,w=m.skin_array(src,a);boots.append((np.column_stack((ps,np.ones(len(ps)))),ji,w))
 assert boots,'Boot material not found'
 parents=[src.joints.index(src.parents[j]) if src.parents.get(j) in src.joints else -1 for j in src.joints];roots=np.flatnonzero(np.array(parents)<0);ibm=src.acc(src.skin['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1);corrections=[]
 for f in range(len(rot)):
  world=np.tile(np.eye(4),(len(src.joints),1,1));world[:,:3,:3]=Rotation.from_quat(rot[f]).as_matrix()*scale[f,:,None,:];world[:,:3,3]=trans[f]
  for j,parent in enumerate(parents):
   if parent>=0:world[j]=world[parent]@world[j]
  skin=world@ibm;low=min(np.einsum('nki,nk->ni',np.einsum('nkij,nj->nki',skin[ji],ps),w)[:,1].min() for ps,ji,w in boots);trans[f,roots,1]-=low;corrections.append(float(-low))
 return [min(corrections),max(corrections)]
def build(args):
 paths=sorted(args.input.glob('*.glb'));sources={}
 for path in paths:
  if path.stem not in (set(args.clips) if args.clips else CLIPS):continue
  src=m.GLB(path);assert len(src.g['animations'])==1;src.g['animations'][0]['name']=path.stem;compact_skin(src);sources[path.stem]=src
 expected=set(args.clips) if args.clips else CLIPS;assert set(sources)==expected,(set(sources),expected)
 src=sources['idle'];info=json.loads((args.input/'source.json').read_text());names,prefixes,rest=m.skel_info(src);out=args.output;out.mkdir(parents=True,exist_ok=False);anchor='kemei_idle.usdc';stage=Usd.Stage.CreateNew(str(out/anchor));root=UsdGeom.Xform.Define(stage,'/root');stage.SetDefaultPrim(root.GetPrim());UsdSkel.Root.Define(stage,'/root/Armature');skel=UsdSkel.Skeleton.Define(stage,m.SKELETON);skel.CreateJointsAttr(names);skel.CreateRestTransformsAttr(Vt.Matrix4dArray.FromNumpy(rest.transpose(0,2,1)));skel.CreateBindTransformsAttr(Vt.Matrix4dArray.FromNumpy(np.linalg.inv(src.acc(src.skin['inverseBindMatrices']).reshape(-1,4,4).astype(float))));UsdSkel.BindingAPI.Apply(skel.GetPrim()).CreateAnimationSourceRel().SetTargets([Sdf.Path(m.ANIM)])
 positions=np.concatenate([src.acc(part[0]['attributes']['POSITION']) for parts in m.mesh_groups(src,'kemei').values() for part in parts]);height=float(np.ptp(positions[:,1]));root.AddScaleOp().Set(Gf.Vec3f(1/height));
 
 for g in sources.values():
  for mat in g.g['materials']:mat['alphaMode']='MASK';mat['alphaCutoff']=.5
 mats=m.build_materials(stage,src,'kemei',out);pbr_maps(stage,src,out);texture_count=deduplicate_textures(stage,out);groups={}
 for node in src.nodes:
  if 'mesh' not in node:continue
  mesh=src.g['meshes'][node['mesh']];morph=mesh.get('extras',{}).get('targetNames',[])
  for prim in mesh['primitives']:
   i=prim['material'];label=f'Part_{i:02d}';groups.setdefault(label,[]).append((prim,morph,True))
 for label,parts in groups.items():
  mesh=m.build_mesh(stage,src,parts,label,mats)
  # Thin garment/hair backs need separate vertices and opposite normals.
  # Never add opposite windings sharing face vertices (normal cancellation).
  if label in {'Part_02','Part_03','Part_04','Part_05','Part_06','Part_07','Part_10'}:
   reverse_faces(mesh,True)
  else:mesh.GetDoubleSidedAttr().Set(True)
 report=[]
 for clip,g in sorted(sources.items(),key=lambda v:v[0]!='idle'):
  j,p,r=m.skel_info(g);assert j==names and np.allclose(r,rest,atol=3e-5),clip
  # Each independent exporter may reorder accessors; compare actual rest geometry.
  for a,b in zip(g.g['meshes'],src.g['meshes']):
   assert len(a['primitives'])==len(b['primitives'])
   for pa,pb in zip(a['primitives'],b['primitives']):
    for key in ['POSITION','NORMAL','JOINTS_0','WEIGHTS_0','TEXCOORD_0']:assert np.allclose(g.acc(pa['attributes'][key]),src.acc(pb['attributes'][key]),atol=1e-6),(clip,key)
  rot,trans,scale=sample(g,g.g['animations'][0],p);calibrate_arm_reference(g,rot);stabilize_secondary(g,rot,trans,scale,info,p);floor_correction=ground(g,rot,trans,scale)
  if clip=='idle':target=stage;anim=UsdSkel.Animation.Define(target,m.ANIM);anim.CreateJointsAttr(names)
  else:
   layer=Sdf.Layer.CreateNew(str(out/f'kemei_{clip}.usdc'));layer.subLayerPaths=['./'+anchor];target=Usd.Stage.Open(layer);anim=UsdSkel.Animation(target.OverridePrim(m.ANIM))
  assert np.isfinite(rot).all() and np.isfinite(trans).all() and np.isfinite(scale).all();assert abs(scale).max()<3
  m.metadata(target,len(rot)-1,30);m.write_motion(anim,rot,trans,scale);target.GetRootLayer().Save();report.append({'clip':clip,'samples':len(rot),'duration':(len(rot)-1)/30,'joints':len(j),'floor_correction':floor_correction});print('USD_DONE',clip,len(rot),flush=True)
 (out.parent/'export_report.json').write_text(json.dumps({'source':str(args.input),'clips':report,'meshes':list(groups),'materials':len(mats),'textures':texture_count,'facial_animation_baked':False,'pbr_maps_retained':True,'skeleton_compacted':True,'arm_reference':'native A-pose compensated to source T-reference','secondary_segment_lengths_preserved':True,'secondary_rotation_limits_degrees':{'hair':12,'other':5}},indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--clips',nargs='+');build(p.parse_args())
