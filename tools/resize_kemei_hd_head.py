"""Resize the HD Kemei head subtree without changing topology, face targets or clips.
Uses the animated Head joint so eyes/hair/accessories and all facial morphs stay aligned.
Input is immutable; output must be a new complete asset directory.
"""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
from pxr import Gf, Usd, UsdGeom, UsdSkel, Vt

SKEL = '/root/Armature/Skeleton'
ANIM = SKEL + '/Anim'


def rest_bounds(stage):
    skeleton = UsdSkel.Skeleton.Get(stage, SKEL)
    names = list(map(str, skeleton.GetJointsAttr().Get()))
    local = np.array(skeleton.GetRestTransformsAttr().Get()).transpose(0, 2, 1)
    bind = np.array(skeleton.GetBindTransformsAttr().Get()).transpose(0, 2, 1)
    world = local.copy()
    for i, name in enumerate(names):
        if '/' in name:
            world[i] = world[names.index(name.rsplit('/', 1)[0])] @ world[i]
    skin = world @ np.linalg.inv(bind)
    points = {}
    for prim in stage.Traverse():
        if not prim.IsA(UsdGeom.Mesh):
            continue
        mesh = UsdGeom.Mesh(prim)
        ps = np.array(mesh.GetPointsAttr().Get())
        binding = UsdSkel.BindingAPI(prim)
        weight_var = binding.GetJointWeightsPrimvar()
        weights = np.array(weight_var.Get()).reshape(-1, weight_var.GetElementSize())
        joints = np.array(binding.GetJointIndicesPrimvar().Get()).reshape(weights.shape)
        transforms = np.einsum('nk,nkij->nij', weights, skin[joints])
        points[prim.GetName()] = np.einsum('nij,nj->ni', transforms[:, :3, :3], ps) + transforms[:, :3, 3]
    all_points = np.concatenate(list(points.values()))
    lo, hi = all_points.min(0), all_points.max(0)
    # Face is a distinct source material; hair top defines the visible crown.
    chin = points['Part_00'][:, 1].min()
    crown = max(points[n][:, 1].max() for n in ['Part_05', 'Part_06'])
    return {'height': float(hi[1] - lo[1]), 'chin_y': float(chin),
            'crown_y': float(crown), 'head_height': float(crown - chin),
            'heads_tall': float((hi[1] - lo[1]) / (crown - chin))}


def resize(source, output, factor, replace_existing=False):
    if not 1 < factor < 1.6:
        raise ValueError('Expected a restrained head enlargement between 1 and 1.6')
    original = Usd.Stage.Open(str(source / 'kemei_idle.usdc'))
    previous_factor = float(original.GetRootLayer().customLayerData.get('kemei_head_factor', 1.0))
    if previous_factor != 1.0 and not replace_existing:
        raise ValueError('Already resized: pass --replace-existing to set an absolute target, not multiply again')
    ratio = factor / previous_factor
    shutil.copytree(source, output)
    idle = Usd.Stage.Open(str(output / 'kemei_idle.usdc'))
    layer = idle.GetRootLayer()
    before = rest_bounds(idle)
    skeleton = UsdSkel.Skeleton.Get(idle, SKEL)
    joints = list(map(str, skeleton.GetJointsAttr().Get()))
    head, = [i for i, name in enumerate(joints) if name.split('/')[-1] == 'mixamorig_Head']
    rest = np.array(skeleton.GetRestTransformsAttr().Get()).transpose(0, 2, 1).copy()
    rest[head, :3, :3] *= ratio
    skeleton.GetRestTransformsAttr().Set(Vt.Matrix4dArray.FromNumpy(rest.transpose(0, 2, 1)))
    after = rest_bounds(idle)
    ops = UsdGeom.Xform(idle.GetDefaultPrim()).GetOrderedXformOps()
    assert len(ops) == 1 and ops[0].GetOpType() == UsdGeom.XformOp.TypeScale
    old_scale = float(ops[0].Get()[0])
    # Body proportions change only through the requested head scale. Maintain
    # the App's established 1 m neutral asset height / 1.55 display multiplier.
    new_scale = 1.0 / after['height']
    ops[0].Set(Gf.Vec3f(new_scale))
    data = dict(layer.customLayerData)
    data['kemei_head_factor'] = factor
    layer.customLayerData = data
    layer.Save()
    clips = []
    for path in sorted(output.glob('kemei_*.usdc')):
        stage = Usd.Stage.Open(str(path))
        animation = UsdSkel.Animation.Get(stage, ANIM)
        attr = animation.GetScalesAttr()
        times = attr.GetTimeSamples()
        for time in times:
            scales = np.array(attr.Get(time), dtype=np.float32)
            scales[head] = scales[head] / float(np.float16(previous_factor)) * factor
            attr.Set(Vt.Vec3hArray.FromNumpy(scales.astype(np.float16)), time)
        assert np.allclose(np.array(attr.Get(times[0]))[head], factor, atol=0.001)
        stage.GetRootLayer().Save()
        clips.append(path.name)
    assert len(clips) == 12
    report = {'source': str(source), 'output': str(output), 'head_factor': factor, 'previous_head_factor': previous_factor,
              'relative_head_multiplier': ratio,
              'before': before, 'after': after, 'root_scale_before': old_scale,
              'root_scale_after': new_scale, 'neutral_height_after_m': after['height'] * new_scale,
              'clips': clips, 'source_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                                for p in source.glob('kemei_*.usdc')}}
    (output.parent / 'head_resize_report.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--factor', type=float, default=1.30)
    parser.add_argument('--replace-existing', action='store_true', help='Set an absolute factor on an already resized asset set')
    args = parser.parse_args()
    resize(args.source, args.output, args.factor, args.replace_existing)
