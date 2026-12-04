"""Narrow clavicle branches in a shared USD set, with matching skin/bind/motion updates."""
from pathlib import Path
import numpy as np
from pxr import Usd,UsdGeom,UsdSkel,Sdf,Vt
INSET=.018
SKEL='/root/Armature/Skeleton'
ANIM=SKEL+'/Anim'
def narrow_usd_shoulders(directory):
 directory=Path(directory);stage=Usd.Stage.Open(str(directory/'xiaochaiq_idle.usdc'));root=stage.GetDefaultPrim();assert not root.GetAttribute('companion:shoulderInset').HasAuthoredValueOpinion(),'Already narrowed'
 sk=UsdSkel.Skeleton(stage.GetPrimAtPath(SKEL));names=list(sk.GetJointsAttr().Get());parents=list(UsdSkel.Topology(names).GetParentIndices());bind=np.array(sk.GetBindTransformsAttr().Get());rest=np.array(sk.GetRestTransformsAttr().Get());new_bind=bind.copy();new_rest=rest.copy();shift=np.zeros((len(names),3));roots=[];translation_deltas={}
 for side,dx in [('Left',-INSET),('Right',INSET)]:
  i=next(i for i,n in enumerate(names) if str(n).split('/')[-1].endswith(side+'Shoulder'));path=str(names[i]);branch=[j for j,n in enumerate(names) if str(n)==path or str(n).startswith(path+'/')];shift[branch,0]=dx;new_bind[branch,3,0]+=dx;parent=parents[i];assert parent>=0
  expected=bind[i]@np.linalg.inv(bind[parent]);assert np.allclose(expected,rest[i],atol=2e-5),'Unexpected rest/bind space'
  local=new_bind[i]@np.linalg.inv(bind[parent]);new_rest[i,3,:3]=local[3,:3];translation_deltas[i]=new_rest[i,3,:3]-rest[i,3,:3];roots.append(i)
 moved=[]
 for p in stage.Traverse():
  if not p.IsA(UsdGeom.Mesh):continue
  mesh=UsdGeom.Mesh(p);binding=UsdSkel.BindingAPI(p);weights=binding.GetJointWeightsPrimvar();indices=binding.GetJointIndicesPrimvar()
  if not weights or not indices:continue
  n=weights.GetElementSize();w=np.array(weights.Get()).reshape(-1,n);ix=np.array(indices.Get()).reshape(-1,n);delta=(shift[ix]*w[:,:,None]).sum(1)
  if np.max(abs(delta),initial=0)<1e-8:continue
  assert not binding.GetBlendShapesAttr().Get(),'Unexpected morphable arm mesh'
  pts=np.array(mesh.GetPointsAttr().Get(),np.float32);pts+=delta.astype(np.float32);mesh.GetPointsAttr().Set(Vt.Vec3fArray.FromNumpy(pts));mesh.GetExtentAttr().Set(Vt.Vec3fArray.FromNumpy(np.stack([pts.min(0),pts.max(0)])));moved.append(p.GetName())
 assert set(moved)=={'Torso','Sleeves','Hand_Left','Hand_Right'},moved
 sk.GetBindTransformsAttr().Set(Vt.Matrix4dArray.FromNumpy(new_bind));sk.GetRestTransformsAttr().Set(Vt.Matrix4dArray.FromNumpy(new_rest));root.CreateAttribute('companion:shoulderInset',Sdf.ValueTypeNames.Float,custom=True).Set(INSET);stage.GetRootLayer().Save()
 clips=[]
 for path in sorted(directory.glob('xiaochaiq_*.usdc')):
  s=Usd.Stage.Open(str(path));attr=UsdSkel.Animation(s.GetPrimAtPath(ANIM)).GetTranslationsAttr();times=attr.GetTimeSamples();assert times
  for t in times:
   values=np.array(attr.Get(t),np.float32)
   for i,d in translation_deltas.items():values[i]+=d.astype(np.float32)
   attr.Set(Vt.Vec3fArray.FromNumpy(values),t)
  s.GetRootLayer().Save();clips.append({'file':path.name,'samples':len(times)})
 assert len(clips)==12
 return {'inset_each_side_m':INSET,'shoulder_root_indices':roots,'shifted_joint_count':int(np.count_nonzero(shift[:,0])),'affected_meshes':moved,'rotation_scale_and_finger_curves_unchanged':True,'updated_translation_channels_per_clip':2,'clips':clips}
