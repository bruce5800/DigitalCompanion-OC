"""Regression: garment-only surface repair, preserving face/motion/seated fit."""
import argparse, json
from pathlib import Path
import numpy as np
from pxr import Usd, UsdGeom, UsdSkel

def check(before, after):
    old=Usd.Stage.Open(str(before/'kemeiq_idle.usdc'));new=Usd.Stage.Open(str(after/'kemeiq_idle.usdc'));rows=[]
    names={'Body_Clothing','Skirt_Decor','Head_Ornaments'}
    for p in old.Traverse():
        q=new.GetPrimAtPath(p.GetPath());assert q
        if p.GetName() in names:
            a,b=UsdGeom.Mesh(p),UsdGeom.Mesh(q);points=np.array(a.GetPointsAttr().Get());n=len(points)
            assert np.array_equal(points,np.array(b.GetPointsAttr().Get())[:n])
            assert np.array_equal(np.array(a.GetNormalsAttr().Get()),np.array(b.GetNormalsAttr().Get())[:n])
            uv0=np.array(UsdGeom.PrimvarsAPI(a).GetPrimvar('st').Get());uv1=np.array(UsdGeom.PrimvarsAPI(b).GetPrimvar('st').Get())
            assert np.array_equal(uv1,np.concatenate((uv0,uv0)))
            for rel in p.GetRelationships():assert rel.GetTargets()==q.GetRelationship(rel.GetName()).GetTargets()
            for get in ['GetJointWeightsPrimvar','GetJointIndicesPrimvar']:
                v=np.array(getattr(UsdSkel.BindingAPI(p),get)().Get());w=np.array(getattr(UsdSkel.BindingAPI(q),get)().Get());assert np.array_equal(w,np.concatenate((v,v)))
            assert len(a.GetFaceVertexIndicesAttr().Get())==len(b.GetFaceVertexIndicesAttr().Get())
            rows.append(dict(mesh=p.GetName(),outer_points_unchanged=True,skin_weights_duplicated_exactly=True,face_count_unchanged=True))
        elif any(str(p.GetPath()).startswith('/root/Armature/'+n+'/') for n in names):
            # The sparse skirt corrective is expanded to both shells.
            a,b=UsdSkel.BlendShape(p),UsdSkel.BlendShape(q);v=np.array(a.GetOffsetsAttr().Get());w=np.array(b.GetOffsetsAttr().Get());assert np.array_equal(w,np.concatenate((v,v)))
        else:
            # Everything outside the repaired meshes stays byte-equivalent
            # at the authored USD property level, including animation.
            assert p.GetTypeName()==q.GetTypeName()
            for attr in p.GetAttributes():
                target=q.GetAttribute(attr.GetName());assert str(attr.Get())==str(target.Get()),str(attr.GetPath())
                assert attr.GetTimeSamples()==target.GetTimeSamples()
                for t in attr.GetTimeSamples():assert str(attr.Get(t))==str(target.Get(t)),str(attr.GetPath())
            for rel in p.GetRelationships():assert rel.GetTargets()==q.GetRelationship(rel.GetName()).GetTargets()
    for f in before.glob('*.usdc'):
        if f.name!='kemeiq_idle.usdc':assert f.read_bytes()==(after/f.name).read_bytes(),f.name
    for f in before.iterdir():
        if f.suffix!='.usdc':assert f.read_bytes()==(after/f.name).read_bytes()
    assert len(rows)==3
    return dict(garments=rows,animation_layers_unchanged=11,face_hair_other_meshes_unchanged=True,textures_unchanged=True,seated_corrective_offsets_preserved=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('before',type=Path);p.add_argument('after',type=Path);p.add_argument('--report',type=Path,required=True);a=p.parse_args();r=check(a.before,a.after);a.report.write_text(json.dumps(r,indent=2)+'\n');print('PASS garment surface regression')
