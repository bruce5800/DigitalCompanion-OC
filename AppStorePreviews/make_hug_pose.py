"""Generate DEBUG-only local arm rotations with two-bone IK from idle t=0.5 s.
Reads shipped USD assets without modifying them; seated Q hips align to the cradle.
Requires usd-core, numpy and scipy.
"""
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation as R
from scipy.linalg import polar
from pxr import Usd,UsdGeom,UsdSkel
root=Path(__file__).resolve().parents[1];assets=root/'Packages/RealityKitContent/Sources/RealityKitContent'
lines=['#if DEBUG','import RealityKit','import simd','enum StoreHugPoseData {','static let rotations: [String: [String: SIMD4<Float>]] = ['];hipdata={}
for name in ['shenmei','kemei','xiaochai','jinmei']:
 s=Usd.Stage.Open(str(assets/name/(name+'_idle.usdc')));c=UsdSkel.Cache()
 for p in s.Traverse():
  if p.IsA(UsdSkel.Root):c.Populate(UsdSkel.Root(p),Usd.PrimDefaultPredicate)
 sk=next(UsdSkel.Skeleton(p) for p in s.Traverse() if p.IsA(UsdSkel.Skeleton));sq=c.GetSkelQuery(sk);j=list(sk.GetJointsAttr().Get());lookup={str(x):i for i,x in enumerate(j)};leaf={str(x).split('/')[-1]:i for i,x in enumerate(j)};parents=[lookup.get(str(x).rsplit('/',1)[0],-1) if '/' in str(x) else -1 for x in j]
 L=[np.array(x).T.copy() for x in sq.ComputeJointLocalTransforms(15)];base=np.array(UsdGeom.XformCache(15).GetLocalToWorldTransform(sk.GetPrim())).T
 def fk():
  out=[]
  for i,l in enumerate(L):out.append((out[parents[i]] if parents[i]>=0 else base)@l)
  return out
 def rotation(m):return polar(m[:3,:3])[0]
 def aim(i,child,target):
  w=fk();a=w[child][:3,3]-w[i][:3,3];b=target-w[i][:3,3];a/=np.linalg.norm(a);b/=np.linalg.norm(b);delta=R.align_vectors([b],[a])[0].as_matrix();desired=delta@rotation(w[i]);parent=rotation(w[parents[i]]) if parents[i]>=0 else rotation(base);scale=np.linalg.norm(L[i][:3,:3],axis=0);L[i][:3,:3]=parent.T@desired@np.diag(scale)
 changes=[]
 for side,sign in [('Left',1),('Right',-1)]:
  a=leaf['mixamorig_'+side+'Arm'];e=leaf['mixamorig_'+side+'ForeArm'];h=leaf['mixamorig_'+side+'Hand'];w=fk();S=w[a][:3,3];E=w[e][:3,3];H=w[h][:3,3];la=np.linalg.norm(E-S);lb=np.linalg.norm(H-E)
  target=np.array([sign*.075,.615,.185]);d=target-S;dist=np.linalg.norm(d);dist=min(dist,(la+lb)*.97);direction=d/np.linalg.norm(d);target=S+direction*dist;along=(la*la-lb*lb+dist*dist)/(2*dist);height=np.sqrt(max(0,la*la-along*along));bend=np.array([sign,0,-.15]);bend-=direction*np.dot(bend,direction);bend/=np.linalg.norm(bend);elbow=S+direction*along+bend*height
  aim(a,e,elbow);aim(e,h,target);assert np.linalg.norm(fk()[h][:3,3]-target)<1e-5;changes.extend([a,e]);print(name,side,'wrist',fk()[h][:3,3].round(3),'target',target.round(3))
 lines.append('"'+name+'": [')
 for i in changes:
  q=R.from_matrix(rotation(L[i])).as_quat();lines.append('"'+str(j[i]).split('/')[-1]+'": ['+', '.join(f'{x:.9f}' for x in q)+'],')
 lines.append('],')
 qname=name+'q';s=Usd.Stage.Open(str(assets/qname/(qname+'_sitting_idle.usdc')));c=UsdSkel.Cache()
 for p in s.Traverse():
  if p.IsA(UsdSkel.Root):c.Populate(UsdSkel.Root(p),Usd.PrimDefaultPredicate)
 sk=next(UsdSkel.Skeleton(p) for p in s.Traverse() if p.IsA(UsdSkel.Skeleton));sq=c.GetSkelQuery(sk);joint=list(sk.GetJointsAttr().Get());i=next(i for i,x in enumerate(joint) if str(x).split('/')[-1].lower() in ['hips','mixamorig_hips']);world=UsdGeom.XformCache(15).GetLocalToWorldTransform(sk.GetPrim());hipdata[name]=world.Transform(sq.ComputeJointSkelTransforms(15)[i].ExtractTranslation())
lines.extend([']','static let chibiHips: [String: SIMD3<Float>] = ['])
for name,v in hipdata.items():lines.append('"'+name+'": ['+', '.join(f'{x:.9f}' for x in v)+'],')
lines.extend([']','}','#endif'])
(root/'DigitalCompanion/StoreHugPoseData.swift').write_text('\n'.join(lines)+'\n')
