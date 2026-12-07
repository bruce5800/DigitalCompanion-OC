"""Check that the left-lash repair only changes material assignment, not animation/mesh."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from pxr import Usd, UsdGeom, UsdSkel, UsdShade, Sdf

p=argparse.ArgumentParser();p.add_argument('before',type=Path);p.add_argument('after',type=Path);p.add_argument('--report',type=Path,required=True);a=p.parse_args()
checks=[]
for path in sorted(a.before.glob('shenmei_*.usdc')):
    old,new=[Usd.Stage.Open(str(d/path.name)) for d in [a.before,a.after]]
    for prim in old.Traverse():
        if not any(prim.IsA(schema) for schema in [UsdGeom.Mesh,UsdSkel.BlendShape,UsdSkel.Skeleton,UsdSkel.Animation]):continue
        other=new.GetPrimAtPath(prim.GetPath());assert other
        for attr in prim.GetAttributes():
            target=other.GetAttribute(attr.GetName());assert attr.Get()==target.Get(),str(attr.GetPath())
            assert attr.GetTimeSamples()==target.GetTimeSamples()
            for t in attr.GetTimeSamples():assert attr.Get(t)==target.Get(t),(str(attr.GetPath()),t)
        for relation in prim.GetRelationships():assert relation.GetTargets()==other.GetRelationship(relation.GetName()).GetTargets()
    for prim in old.Traverse():
        if prim.IsA(UsdGeom.Subset):
            assert prim.GetAttribute('indices').Get()==new.GetPrimAtPath(prim.GetPath()).GetAttribute('indices').Get()
    patch=UsdGeom.Mesh.Get(new,'/root/Armature/LeftUpperLashRepair');assert patch
    points=np.array(patch.GetPointsAttr().Get());ix=np.array(patch.GetFaceVertexIndicesAttr().Get()).reshape(-1,3)
    assert len(points)==1032 and len(ix)==1792
    assert np.isfinite(points).all() and points[:,0].min()>.005 and points[:,0].max()<.04
    assert points[:,1].min()>.87 and points[:,1].max()<.885
    binding=UsdSkel.BindingAPI(patch.GetPrim());weights=binding.GetJointWeightsPrimvar();w=np.array(weights.Get()).reshape(-1,weights.GetElementSize());assert np.allclose(w.sum(1),1,atol=1e-6)
    assert binding.GetSkeletonRel().GetTargets()==[Sdf.Path('/root/Armature/Skeleton')]
    shapes=list(map(str,binding.GetBlendShapesAttr().Get()));assert 'expr_blink' in shapes and 'expr_wink' in shapes
    mat=UsdShade.MaterialBindingAPI(patch.GetPrim()).ComputeBoundMaterial()[0];assert str(mat.GetPath())=='/root/_materials/ShenmeiLeftUpperLash'
    if path.name!='shenmei_idle.usdc':assert path.read_bytes()==(a.after/path.name).read_bytes()
    checks.append({'clip':path.stem,'geometry_uv_normals_weights_morphs_skeleton_animation_unchanged':True,'other_eye_unmodified':True,'added_lash_faces':len(ix)})
    print('PASS',path.stem,flush=True)
assert len(checks)==12
for path in a.before.iterdir():
    if path.is_file() and path.suffix in ['.png','.jpg','.jpeg']:assert hashlib.sha256(path.read_bytes()).digest()==hashlib.sha256((a.after/path.name).read_bytes()).digest()
a.report.write_text(json.dumps({'clips':checks,'textures_unchanged':True,'only_anchor_usdc_changed':True},indent=2))
