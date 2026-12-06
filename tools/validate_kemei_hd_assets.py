"""Validate exported high-definition Kemei stages, skin and App facial semantics."""
import argparse,json
from pathlib import Path
import numpy as np
from pxr import Usd,UsdGeom,UsdSkel,UsdShade
CLIPS={'idle','happy','head_nod_yes','look_around','sad_idle','shaking_head_no','sitting_idle','talking','thankful','thinking','walking','waving'}
def validate(root,clips):
 report=[]
 for clip in sorted(clips):
  path=root/f'kemei_{clip}.usdc';stage=Usd.Stage.Open(str(path));assert stage and stage.GetDefaultPrim();assert stage.GetTimeCodesPerSecond()==30
  meshes=[UsdGeom.Mesh(p) for p in stage.Traverse() if p.IsA(UsdGeom.Mesh)];assert meshes
  shapes=set();points=faces=0
  for mesh in meshes:
   ps=np.array(mesh.GetPointsAttr().Get());ix=np.array(mesh.GetFaceVertexIndicesAttr().Get());assert np.isfinite(ps).all() and ix.min()>=0 and ix.max()<len(ps)
   points+=len(ps);faces+=len(ix)//3;b=UsdSkel.BindingAPI(mesh.GetPrim());ji=b.GetJointIndicesPrimvar();w=b.GetJointWeightsPrimvar();weights=np.array(w.Get()).reshape(-1,w.GetElementSize());assert np.isfinite(weights).all() and np.allclose(weights.sum(1),1,atol=1e-5);assert len(weights)==len(ps)
   for name in b.GetBlendShapesAttr().Get() or []:shapes.add(str(name))
  assert {'viseme_a','viseme_i','viseme_u','viseme_e','viseme_o','expr_blink','expr_wink','expr_wink_r'}<=shapes
  skel=UsdSkel.Skeleton.Get(stage,'/root/Armature/Skeleton');joints=skel.GetJointsAttr().Get();assert UsdSkel.Topology(joints).Validate()[0];anim=UsdSkel.Animation.Get(stage,'/root/Armature/Skeleton/Anim');count=None
  for attr in [anim.GetRotationsAttr(),anim.GetTranslationsAttr(),anim.GetScalesAttr()]:
   times=attr.GetTimeSamples();assert times and times[0]==0 and times[-1]==stage.GetEndTimeCode();assert count is None or count==len(times);count=len(times)
   for t in times:
    value=attr.Get(t);assert len(value)==len(joints)
    if attr.GetName()=='rotations':a=np.array([[q.GetReal(),*q.GetImaginary()] for q in value]);assert np.allclose(np.linalg.norm(a,axis=1),1,atol=2e-4)
    else:a=np.array(value)
    assert np.isfinite(a).all(),(clip,attr.GetName(),t)
    if attr.GetName()=='scales':assert abs(a).max()<3,(clip,'unstable scale',t,abs(a).max())
    if attr.GetName()=='translations':assert abs(a).max()<10,(clip,'unstable position',t)
  for pr in stage.Traverse():
   if pr.IsA(UsdShade.Shader):
    inp=UsdShade.Shader(pr).GetInput('file')
    if inp:
     asset=inp.Get();assert asset.resolvedPath and Path(asset.resolvedPath).is_file(),str(asset)
  report.append({'clip':clip,'samples':count,'duration':stage.GetEndTimeCode()/30,'joints':len(joints),'points':points,'triangles':faces,'facial_targets':sorted(shapes),'valid':True});print('PASS',clip,count,len(joints),points,flush=True)
 return report
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('assets',type=Path);p.add_argument('--clips',nargs='+');p.add_argument('--report',type=Path,required=True);a=p.parse_args();a.report.write_text(json.dumps(validate(a.assets,set(a.clips) if a.clips else CLIPS),indent=2))
