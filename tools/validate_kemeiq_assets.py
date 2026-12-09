from pathlib import Path
import argparse,json,numpy as np
from pxr import Usd,UsdGeom,UsdSkel,UsdUtils
CLIPS=['idle','happy','head_nod_yes','look_around','sad_idle','shaking_head_no','sitting_idle','talking','thankful','thinking','walking','waving']
def validate(root):
 reports=[];assert len(list(root.glob('*.usdc')))==12
 for clip in CLIPS:
  path=root/f'kemeiq_{clip}.usdc';stage=Usd.Stage.Open(str(path));assert stage and UsdGeom.GetStageUpAxis(stage)=='Y' and UsdGeom.GetStageMetersPerUnit(stage)==1;assert stage.GetTimeCodesPerSecond()==30
  if clip!='idle':assert stage.GetRootLayer().subLayerPaths==['./kemeiq_idle.usdc']
  anim=UsdSkel.Animation(stage.GetPrimAtPath('/root/Armature/Skeleton/Anim'));joints=anim.GetJointsAttr().Get();assert len(joints)==66;times=anim.GetRotationsAttr().GetTimeSamples();assert len(times)>1 and times[0]==0 and times[-1]==stage.GetEndTimeCode();assert list(anim.GetBlendShapesAttr().Get())==['corrective_seated_skirt']
  corrective=1. if clip=='sitting_idle' else 0.
  for t in [0,stage.GetEndTimeCode()/2,stage.GetEndTimeCode()]:
   assert list(anim.GetBlendShapeWeightsAttr().Get(t))==[corrective]
   for a in [anim.GetTranslationsAttr(),anim.GetScalesAttr()]:assert np.isfinite(np.array(a.Get(t))).all()
  mesh_count=0;face_names=set();facial_meshes=[]
  for p in stage.Traverse():
   if p.IsA(UsdGeom.Mesh):
    mesh_count+=1;mesh=UsdGeom.Mesh(p);points=np.array(mesh.GetPointsAttr().Get());ix=np.array(mesh.GetFaceVertexIndicesAttr().Get());assert np.isfinite(points).all() and ix.max()<len(points);binding=UsdSkel.BindingAPI(p);w=np.array(binding.GetJointWeightsPrimvar().Get());size=binding.GetJointWeightsPrimvar().GetElementSize();assert abs(w.reshape(-1,size).sum(1)-1).max()<2e-4
    if p.GetName() in ['Body_Clothing','Skirt_Decor','Head_Ornaments']:
     offset=p.GetAttribute('companion:garmentBackShellOffset').Get();assert offset is not None and abs(offset-.0004)<1e-8, 'Missing garment surface separation'
     n=len(points)//2;tri=ix.reshape(-1,3);half=len(tri)//2
     assert np.array_equal(tri[half:]-n,tri[:half,::-1])
     normals=np.array(mesh.GetNormalsAttr().Get());assert np.array_equal(normals[n:],-normals[:n])
     assert np.allclose(np.linalg.norm(points[n:]-points[:n],axis=1),offset,atol=1e-7)
     for target in binding.GetBlendShapeTargetsRel().GetTargets():
      shape=UsdSkel.BlendShape(stage.GetPrimAtPath(target));ids=np.array(shape.GetPointIndicesAttr().Get());v=np.array(shape.GetOffsetsAttr().Get());h=len(ids)//2
      assert np.array_equal(ids[h:]-n,ids[:h]) and np.array_equal(v[h:],v[:h]), 'Back shell corrective missing'
    names=list(binding.GetBlendShapesAttr().Get() or []);face_names.update(n for n in names if n.startswith(('viseme_','expr_')))
    if any(n.startswith(('viseme_','expr_')) for n in names):facial_meshes.append(p.GetName())
  assert len(face_names)==13 and len(facial_meshes)==3,(face_names,facial_meshes)
  layers,assets,unresolved=UsdUtils.ComputeAllDependencies(str(path));assert not unresolved,unresolved
  assert all(str(f).startswith(str(root.resolve())) for f in [Path(l.realPath) for l in layers if l.realPath]),'External layers'
  reports.append({'clip':clip,'samples':len(times),'meshes':mesh_count,'facial_meshes':facial_meshes,'garment_corrective':corrective,'end':stage.GetEndTimeCode(),'unresolved':list(unresolved)})
 return {'directory':str(root),'total_bytes':sum(p.stat().st_size for p in root.iterdir() if p.is_file()),'clips':reports}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--assets',type=Path,required=True);p.add_argument('--report',type=Path,required=True);args=p.parse_args();report=validate(args.assets);args.report.write_text(json.dumps(report,indent=2)+'\n');print('PASS: 12 thin USD clips, 66 joints, 3 facial parts, independent seated corrective, local dependencies')
