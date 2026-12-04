"""Assemble 12 baked GLBs into a shared RealityKit USD set; no facial animation baked.
Requires the existing GLB/USD converter (--converter) plus OpenUSD/NumPy/SciPy.
The seated garment corrective stays animated and must not be zeroed by facial writes.
"""
from pathlib import Path
import argparse,importlib.util,json,numpy as np
from scipy.spatial.transform import Rotation,Slerp
from pxr import Usd,UsdGeom,UsdSkel,UsdShade,Sdf,Vt,Gf
from repair_xiaochaiq_sclera import repair_left_sclera
from refine_xiaochaiq_shoulders import narrow_usd_shoulders
CLIPS={'idle','happy','head_nod_yes','look_around','sad_idle','shaking_head_no','sitting_idle','talking','thankful','thinking','walking','waving'}
def sample(src,animation,prefixes):
 joints=src.joints;indices={n:i for i,n in enumerate(joints)};channels={};end=0.
 for c in animation['channels']:
  node,path=c['target']['node'],c['target']['path']
  if path=='weights':continue
  if node not in indices:raise ValueError('Non-joint motion channel')
  sam=animation['samplers'][c['sampler']];time=src.acc(sam['input']).ravel().astype(float);values=src.acc(sam['output']);kind=sam.get('interpolation','LINEAR');assert kind in ['LINEAR','STEP'];channels[node,path]=(time,values,kind);end=max(end,float(time[-1]))
 count=round(end*30)+1;times=np.arange(count)/30;assert abs(times[-1]-end)<1e-4
 arrays=[]
 for node in joints:
  n=src.nodes[node];sampled={}
  for prop,default in [('rotation',[0,0,0,1]),('translation',[0,0,0]),('scale',[1,1,1])]:
   if (node,prop) not in channels:data=np.tile(n.get(prop,default),(count,1))
   else:
    t,v,kind=channels[node,prop]
    if len(t)==1:data=np.tile(v[0],(count,1))
    elif kind=='STEP':data=v[np.clip(np.searchsorted(t,times,side='right')-1,0,len(t)-1)]
    elif prop=='rotation':data=Slerp(t,Rotation.from_quat(v))(np.clip(times,t[0],t[-1])).as_quat()
    else:data=np.column_stack([np.interp(times,t,v[:,i]) for i in range(v.shape[1])])
   sampled[prop]=data
  q,t,s=(sampled[k] for k in ['rotation','translation','scale'])
  if node in prefixes:
   m=prefixes[node];norm=np.linalg.norm(m[:3,:3],axis=0);assert np.ptp(norm)<1e-5;q=(Rotation.from_matrix(m[:3,:3]/norm)*Rotation.from_quat(q)).as_quat();t=t@m[:3,:3].T+m[:3,3];s=s*norm[0]
  q=q/np.linalg.norm(q,axis=1,keepdims=True)
  for i in range(1,count):
   if np.dot(q[i-1],q[i])<0:q[i]*=-1
  arrays.append((q,t,s))
 return tuple(np.stack([a[i] for a in arrays],axis=1) for i in range(3))
def reverse_faces(mesh,duplicate_vertices=False):
 """RealityKit skin consolidation may ignore doubleSided on thin cards."""
 ix=np.array(mesh.GetFaceVertexIndicesAttr().Get(),np.int32).reshape(-1,3);F=len(ix);N=len(mesh.GetPointsAttr().Get());extra=ix[:,::-1]+(N if duplicate_vertices else 0)
 if duplicate_vertices:
  binding=UsdSkel.BindingAPI(mesh.GetPrim())
  for target in binding.GetBlendShapeTargetsRel().GetTargets():
   shape=UsdSkel.BlendShape(mesh.GetPrim().GetStage().GetPrimAtPath(target));ids=np.array(shape.GetPointIndicesAttr().Get(),np.int32);offsets=np.array(shape.GetOffsetsAttr().Get(),np.float32)
   shape.GetPointIndicesAttr().Set(Vt.IntArray.FromNumpy(np.concatenate((ids,ids+N))))
   shape.GetOffsetsAttr().Set(Vt.Vec3fArray.FromNumpy(np.concatenate((offsets,offsets))))
   normal=shape.GetNormalOffsetsAttr()
   if normal.HasAuthoredValueOpinion():
    ns=np.array(normal.Get(),np.float32);normal.Set(Vt.Vec3fArray.FromNumpy(np.concatenate((ns,-ns))))
  ps=np.array(mesh.GetPointsAttr().Get());ns=np.array(mesh.GetNormalsAttr().Get());mesh.GetPointsAttr().Set(Vt.Vec3fArray.FromNumpy(np.concatenate((ps,ps))));mesh.GetNormalsAttr().Set(Vt.Vec3fArray.FromNumpy(np.concatenate((ns,-ns))))
  pv=UsdGeom.PrimvarsAPI(mesh).GetPrimvar('st');uv=np.array(pv.Get());pv.Set(Vt.Vec2fArray.FromNumpy(np.concatenate((uv,uv))))
  b=UsdSkel.BindingAPI(mesh.GetPrim())
  for pv,typ in [(b.GetJointIndicesPrimvar(),Vt.IntArray),(b.GetJointWeightsPrimvar(),Vt.FloatArray)]:
   values=np.array(pv.Get());pv.Set(typ.FromNumpy(np.concatenate((values,values))))
 mesh.GetFaceVertexIndicesAttr().Set(Vt.IntArray.FromNumpy(np.concatenate((ix.ravel(),extra.ravel()))));mesh.GetFaceVertexCountsAttr().Set(Vt.IntArray.FromNumpy(np.full(F*2,3,dtype=np.int32)));mesh.GetDoubleSidedAttr().Set(False)
 for sub in UsdGeom.Subset.GetAllGeomSubsets(UsdGeom.Imageable(mesh.GetPrim())):
  ids=np.array(sub.GetIndicesAttr().Get(),np.int32);sub.GetIndicesAttr().Set(Vt.IntArray.FromNumpy(np.concatenate((ids,ids+F))))
def build(args):
 spec=importlib.util.spec_from_file_location('converter',args.converter);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);sources={}
 for path in args.inputs:
  g=m.GLB(path);assert len(g.g['animations'])==1;name=g.g['animations'][0]['name'];assert name not in sources;sources[name]=g
 assert set(sources)==CLIPS,set(sources)^CLIPS;src=sources['idle'];names,prefixes,rest=m.skel_info(src);out=args.output;out.mkdir(parents=True,exist_ok=True);assert not any(out.iterdir()),'Output must be empty';anchor='xiaochaiq_idle.usdc';stage=Usd.Stage.CreateNew(str(out/anchor));root=UsdGeom.Xform.Define(stage,'/root');stage.SetDefaultPrim(root.GetPrim());UsdSkel.Root.Define(stage,'/root/Armature');skel=UsdSkel.Skeleton.Define(stage,m.SKELETON);skel.CreateJointsAttr(names);skel.CreateRestTransformsAttr(Vt.Matrix4dArray.FromNumpy(rest.transpose(0,2,1)));skel.CreateBindTransformsAttr(Vt.Matrix4dArray.FromNumpy(np.linalg.inv(src.acc(src.skin['inverseBindMatrices']).reshape(-1,4,4).astype(float))));UsdSkel.BindingAPI.Apply(skel.GetPrim()).CreateAnimationSourceRel().SetTargets([Sdf.Path(m.ANIM)])
 mats=m.build_materials(stage,src,'xiaochaiq',out);groups=m.mesh_groups(src,'xiaochaiq')
 # Motion-set seam repair added an oversized shell over the original high collar.
 # Both seam-repair shells protrude at low angles; keep the original face/collar.
 groups.pop('Neck_InnerSeal',None)
 groups.pop('Head_InnerSeal',None)
 for label,parts in groups.items():
  mesh=m.build_mesh(stage,src,parts,label,mats)
  if label in ['Hair_Main','Hair_FrontLocks','Hair_Loose']:reverse_faces(mesh,True)
  elif label in ['Skirt','Sleeves','Head_Decor','Torso','Mouth_Interior','XiaochaiQ_Tail_Source','XiaochaiQ_Wing_L','XiaochaiQ_Wing_R','XiaochaiQ_Wing_L_Root','XiaochaiQ_Wing_R_Root']:reverse_faces(mesh,True)
 repair_left_sclera(stage)
 # Native direct-joint files have intentionally zeroed closed-eye shapes.
 # Preserve the semantic schema even though the converter omits zero deltas.
 for label in ['Head_Face','Eye_Surface','EyeSocket_Backfill']:
  prim=stage.GetPrimAtPath('/root/Armature/'+label);binding=UsdSkel.BindingAPI(prim);bn=list(binding.GetBlendShapesAttr().Get() or []);bp=list(binding.GetBlendShapeTargetsRel().GetTargets())
  for name in ['expr_blink','expr_wink','expr_wink_r']:
   if name in bn:continue
   shape=UsdSkel.BlendShape.Define(stage,prim.GetPath().AppendChild(name));shape.CreatePointIndicesAttr([0]);shape.CreateOffsetsAttr([Gf.Vec3f(0)]);bn.append(name);bp.append(shape.GetPath())
  binding.CreateBlendShapesAttr(bn);binding.CreateBlendShapeTargetsRel().SetTargets(bp)
 # Unapproved eyelid motion is excluded from this fallback App release.
 for prim in list(stage.Traverse()):
  if prim.IsA(UsdSkel.BlendShape) and prim.GetName() in {'expr_blink','expr_wink','expr_wink_r'}:
   prim.GetAttribute('offsets').Set(Vt.Vec3fArray([Gf.Vec3f(0)] * len(prim.GetAttribute('offsets').Get())))
   normal=prim.GetAttribute('normalOffsets')
   if normal and normal.HasAuthoredValueOpinion():normal.Set(Vt.Vec3fArray([Gf.Vec3f(0)] * len(normal.Get())))
 report=[]
 for clip,g in sorted(sources.items(),key=lambda v:v[0]!='idle'):
  j,p,r=m.skel_info(g);assert j==names and np.allclose(r,rest,atol=2e-6);rot,trans,scale=sample(g,g.g['animations'][0],p)
  if clip=='idle':target=stage;anim=UsdSkel.Animation.Define(target,m.ANIM);anim.CreateJointsAttr(names)
  else:
   layer=Sdf.Layer.CreateNew(str(out/f'xiaochaiq_{clip}.usdc'));layer.subLayerPaths=['./'+anchor];target=Usd.Stage.Open(layer);anim=UsdSkel.Animation(target.OverridePrim(m.ANIM))
  m.metadata(target,len(rot)-1,30);m.write_motion(anim,rot,trans,scale)
  # Only the garment corrective is animated. Face/visemes/blink belong to the App.
  anim.CreateBlendShapesAttr(['corrective_seated_skirt']);values=Vt.FloatArray([1. if clip=='sitting_idle' else 0.]);attr=anim.CreateBlendShapeWeightsAttr();attr.Set(values,0);attr.Set(values,len(rot)-1)
  target.GetRootLayer().Save();assert list(attr.Get((len(rot)-1)/2))==list(values)
  report.append({'clip':clip,'samples':len(rot),'joints':len(j),'garment_corrective':float(values[0])});print('USD_DONE',clip,len(rot),flush=True)
 if args.shoulder_mode=='direct-joint':
  root.GetPrim().CreateAttribute('companion:shoulderStructure',Sdf.ValueTypeNames.String,custom=True).Set('direct-arm-joint-v006')
  root.GetPrim().CreateAttribute('companion:upperArmPivotX',Sdf.ValueTypeNames.Float,custom=True).Set(.085);stage.GetRootLayer().Save();shoulder_report={'mode':'direct-joint','upper_arm_pivot_abs_x_m':.085,'source_geometry_and_animations_already_adapted':True}
 else:shoulder_report=narrow_usd_shoulders(out)
 args.report.write_text(json.dumps({'shoulder_refinement':shoulder_report,'assets':str(out),'clips':report,'meshes':list(groups),'facial_animation_baked':False},indent=2)+'\n')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--converter',type=Path,required=True);p.add_argument('--inputs',type=Path,nargs='+',required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--report',type=Path,required=True);p.add_argument('--shoulder-mode',choices=['legacy-inset','direct-joint'],default='legacy-inset');build(p.parse_args())
