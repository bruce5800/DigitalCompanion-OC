from pathlib import Path
import argparse,json,numpy as np
from pxr import Usd,UsdGeom,UsdSkel,UsdUtils,UsdShade
CLIPS=['idle','happy','head_nod_yes','look_around','sad_idle','shaking_head_no','sitting_idle','talking','thankful','thinking','walking','waving']
def validate(root):
 reports=[];assert len(list(root.glob('*.usdc')))==12
 for clip in CLIPS:
  path=root/f'xiaochaiq_{clip}.usdc';stage=Usd.Stage.Open(str(path));assert stage and UsdGeom.GetStageUpAxis(stage)=='Y' and UsdGeom.GetStageMetersPerUnit(stage)==1;assert stage.GetTimeCodesPerSecond()==30
  inset=stage.GetDefaultPrim().GetAttribute('companion:shoulderInset').Get();direct=stage.GetDefaultPrim().GetAttribute('companion:shoulderStructure').Get()=='direct-arm-joint-v006';assert direct or (inset is not None and abs(inset-.018)<1e-7), 'Shoulder refinement missing'
  skeleton=UsdSkel.Skeleton(stage.GetPrimAtPath('/root/Armature/Skeleton'))
  joint_names=list(skeleton.GetJointsAttr().Get());bind=np.array(skeleton.GetBindTransformsAttr().Get())
  # The outer shoulder joint is the upper-arm head, not the inner clavicle root.
  shoulders=[next(i for i,n in enumerate(joint_names) if str(n).split('/')[-1].endswith(side+'Arm')) for side in ['Left','Right']]
  assert abs(bind[shoulders[0],3,0]-bind[shoulders[1],3,0]-(.17 if direct else .254))<2e-5, 'Shoulder bind width incorrect'
  if clip!='idle':assert stage.GetRootLayer().subLayerPaths==['./xiaochaiq_idle.usdc']
  assert not stage.GetPrimAtPath('/root/Armature/Neck_InnerSeal'), 'Oversized neck repair must not ship'
  assert stage.GetPrimAtPath('/root/Armature/Torso'), 'Original torso/collar must remain'
  assert not stage.GetPrimAtPath('/root/Armature/Head_InnerSeal'), 'Protruding jaw repair must not ship'
  eye=stage.GetPrimAtPath('/root/Armature/EyeSocket_Backfill/left_sclera');assert eye, 'Left eye white repair missing'
  assert len(UsdGeom.Subset(eye).GetIndicesAttr().Get())==26
  assert str(UsdShade.MaterialBindingAPI(eye).ComputeBoundMaterial()[0].GetPath())=='/root/_materials/Left_Sclera_LocalRepair'
  socket=UsdGeom.Mesh(stage.GetPrimAtPath('/root/Armature/EyeSocket_Backfill'))
  centers=np.array(socket.GetPointsAttr().Get())[np.array(socket.GetFaceVertexIndicesAttr().Get()).reshape(-1,3)].mean(1)
  expected=np.flatnonzero((centers[:,0]>0)&(centers[:,1]<.678))
  assert np.array_equal(np.array(UsdGeom.Subset(eye).GetIndicesAttr().Get()),expected), 'Repair must stay inside left eye white'
  anim=UsdSkel.Animation(stage.GetPrimAtPath('/root/Armature/Skeleton/Anim'));joints=anim.GetJointsAttr().Get();assert len(joints)==77;times=anim.GetRotationsAttr().GetTimeSamples();assert len(times)>1 and times[0]==0 and times[-1]==stage.GetEndTimeCode();assert list(anim.GetBlendShapesAttr().Get())==['corrective_seated_skirt']
  corrective=1. if clip=='sitting_idle' else 0.
  for t in [0,stage.GetEndTimeCode()/2,stage.GetEndTimeCode()]:
   assert list(anim.GetBlendShapeWeightsAttr().Get(t))==[corrective]
   for a in [anim.GetTranslationsAttr(),anim.GetScalesAttr(),anim.GetRotationsAttr()]:assert np.isfinite(np.array(a.Get(t))).all()
  mesh_count=0;face_names=set();facial_meshes=[]
  for p in stage.Traverse():
   if p.IsA(UsdGeom.Mesh):
    mesh_count+=1;mesh=UsdGeom.Mesh(p);points=np.array(mesh.GetPointsAttr().Get());ix=np.array(mesh.GetFaceVertexIndicesAttr().Get());assert np.isfinite(points).all() and ix.max()<len(points);binding=UsdSkel.BindingAPI(p);w=np.array(binding.GetJointWeightsPrimvar().Get());size=binding.GetJointWeightsPrimvar().GetElementSize();assert abs(w.reshape(-1,size).sum(1)-1).max()<2e-4
    names=list(binding.GetBlendShapesAttr().Get() or []);face_names.update(n for n in names if n.startswith(('viseme_','expr_')))
    if any(n.startswith(('viseme_','expr_')) for n in names):facial_meshes.append(p.GetName())
  assert mesh_count==19, 'Only the neck and jaw repair shells should be excluded'
  assert len(face_names)==13 and len(facial_meshes)==4,(face_names,facial_meshes)
  blink_targets=0
  for prim in stage.Traverse():
   if prim.IsA(UsdSkel.BlendShape) and prim.GetName() in ['expr_blink','expr_wink','expr_wink_r']:
    blink_targets+=1
    assert np.max(np.abs(np.array(prim.GetAttribute('offsets').Get())))==0, 'Unapproved eyelid target active'
  assert blink_targets==9, blink_targets
  layers,assets,unresolved=UsdUtils.ComputeAllDependencies(str(path));assert not unresolved,unresolved
  assert all(str(f).startswith(str(root.resolve())) for f in [Path(l.realPath) for l in layers if l.realPath]),'External layers'
  reports.append({'clip':clip,'samples':len(times),'meshes':mesh_count,'facial_meshes':facial_meshes,'garment_corrective':corrective,'end':stage.GetEndTimeCode(),'unresolved':list(unresolved)})
 return {'directory':str(root),'total_bytes':sum(p.stat().st_size for p in root.iterdir() if p.is_file()),'clips':reports}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--assets',type=Path,required=True);p.add_argument('--report',type=Path,required=True);args=p.parse_args();report=validate(args.assets);args.report.write_text(json.dumps(report,indent=2)+'\n');print('PASS: 12 thin USD clips, 77 joints, 4 facial parts, independent seated corrective, local dependencies')
