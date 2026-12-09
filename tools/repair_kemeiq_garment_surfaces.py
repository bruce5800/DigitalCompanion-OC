"""Separate legacy coplanar garment backs without changing outer vertices or motion.
Back shell is 0.4 mm inward in native metre space; duplicate skin/morph data.
Input must be the legacy doubled-topology USD, never an already repaired file.
"""
from pathlib import Path
import argparse, hashlib, json, shutil
import numpy as np
from pxr import Usd, UsdGeom, UsdSkel, Vt, Sdf
GARMENTS = ('Body_Clothing', 'Skirt_Decor', 'Head_Ornaments')
OFFSET = 0.0004

def separate_back_shell(mesh, offset=OFFSET):
    prim = mesh.GetPrim()
    assert not prim.GetAttribute('companion:garmentBackShellOffset').HasAuthoredValueOpinion(), 'Already repaired'
    points = np.array(mesh.GetPointsAttr().Get(), dtype=np.float32)
    normals = np.array(mesh.GetNormalsAttr().Get(), dtype=np.float32)
    assert mesh.GetNormalsInterpolation() == 'vertex' and points.shape == normals.shape
    ix = np.array(mesh.GetFaceVertexIndicesAttr().Get(), dtype=np.int32).reshape(-1, 3)
    half = len(ix)//2
    assert len(ix)%2 == 0 and np.array_equal(ix[half:], ix[:half, ::-1]), 'Expected exact legacy reversed faces'
    n = len(points)
    unit = normals/np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
    back = points-unit*offset
    mesh.GetPointsAttr().Set(Vt.Vec3fArray.FromNumpy(np.concatenate((points, back))))
    mesh.GetNormalsAttr().Set(Vt.Vec3fArray.FromNumpy(np.concatenate((normals, -normals))))
    ix[half:] += n
    mesh.GetFaceVertexIndicesAttr().Set(Vt.IntArray.FromNumpy(ix.ravel()))
    pv = UsdGeom.PrimvarsAPI(mesh).GetPrimvar('st')
    assert not pv.IsIndexed() and pv.GetInterpolation() == 'vertex'
    uv = np.array(pv.Get()); assert len(uv) == n
    pv.Set(Vt.Vec2fArray.FromNumpy(np.concatenate((uv, uv))))
    binding = UsdSkel.BindingAPI(prim)
    for pv, typ in [(binding.GetJointIndicesPrimvar(), Vt.IntArray), (binding.GetJointWeightsPrimvar(), Vt.FloatArray)]:
        v=np.array(pv.Get()); assert len(v)==n*pv.GetElementSize()
        pv.Set(typ.FromNumpy(np.concatenate((v,v))))
    for path in binding.GetBlendShapeTargetsRel().GetTargets():
        shape=UsdSkel.BlendShape(prim.GetStage().GetPrimAtPath(path))
        assert not shape.GetInbetweens(), 'Unsupported inbetweens'
        offsets=np.array(shape.GetOffsetsAttr().Get(), dtype=np.float32)
        ids=np.array(shape.GetPointIndicesAttr().Get(),dtype=np.int32)
        assert len(ids)==len(offsets)
        shape.GetPointIndicesAttr().Set(Vt.IntArray.FromNumpy(np.concatenate((ids,ids+n))))
        shape.GetOffsetsAttr().Set(Vt.Vec3fArray.FromNumpy(np.concatenate((offsets,offsets))))
        normal_offsets=shape.GetNormalOffsetsAttr().Get()
        if normal_offsets:
            v=np.array(normal_offsets);shape.GetNormalOffsetsAttr().Set(Vt.Vec3fArray.FromNumpy(np.concatenate((v,-v))))
    all_points=np.concatenate((points,back))
    mesh.GetExtentAttr().Set(Vt.Vec3fArray.FromNumpy(np.stack((all_points.min(0),all_points.max(0)))))
    mesh.GetDoubleSidedAttr().Set(False)
    prim.CreateAttribute('companion:garmentBackShellOffset',Sdf.ValueTypeNames.Float).Set(offset)
    return dict(mesh=prim.GetName(),outer_vertices=n,faces=len(ix),inner_offset_m=offset,outer_points_unchanged=True)

def repair(source, output, report):
    shutil.copytree(source,output)
    stage=Usd.Stage.Open(str(output/'kemeiq_idle.usdc'))
    rows=[separate_back_shell(UsdGeom.Mesh.Get(stage,'/root/Armature/'+name)) for name in GARMENTS]
    stage.GetRootLayer().Save()
    report.write_text(json.dumps(dict(source=str(source),output=str(output),meshes=rows,animation_layers_unchanged=all((f.read_bytes()==(output/f.name).read_bytes()) for f in source.glob('*.usdc') if f.name!='kemeiq_idle.usdc')),ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--report',type=Path,required=True);a=p.parse_args();repair(a.source,a.output,a.report)
