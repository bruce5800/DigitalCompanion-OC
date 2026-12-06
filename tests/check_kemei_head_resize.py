"""Ensure the head proportion pass changes only Head rest/animated scale and root scale."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from pxr import Usd, UsdGeom, UsdSkel

p = argparse.ArgumentParser()
p.add_argument('before', type=Path)
p.add_argument('after', type=Path)
p.add_argument('--factor', type=float, default=1.30)
p.add_argument('--from-factor', type=float, default=1.0)
p.add_argument('--report', type=Path, required=True)
a = p.parse_args()
checks = []
for path in sorted(a.before.glob('kemei_*.usdc')):
    old = Usd.Stage.Open(str(path))
    new = Usd.Stage.Open(str(a.after / path.name))
    skel_path = '/root/Armature/Skeleton'
    old_skel, new_skel = [UsdSkel.Skeleton.Get(s, skel_path) for s in [old, new]]
    names = list(map(str, old_skel.GetJointsAttr().Get()))
    head, = [i for i, n in enumerate(names) if n.split('/')[-1] == 'mixamorig_Head']
    assert list(map(str, new_skel.GetJointsAttr().Get())) == names
    assert old_skel.GetBindTransformsAttr().Get() == new_skel.GetBindTransformsAttr().Get()
    rest = np.array(old_skel.GetRestTransformsAttr().Get())
    expected = rest.copy()
    expected[head, :3, :3] *= a.factor / a.from_factor
    assert np.allclose(np.array(new_skel.GetRestTransformsAttr().Get()), expected, atol=1e-9)
    for key, value in old.GetRootLayer().customLayerData.items():
        if key != 'kemei_head_factor':
            assert new.GetRootLayer().customLayerData[key] == value
    assert old.GetEndTimeCode() == new.GetEndTimeCode()
    old_anim, new_anim = [UsdSkel.Animation.Get(s, skel_path + '/Anim') for s in [old, new]]
    for getter in ['GetRotationsAttr', 'GetTranslationsAttr']:
        oa, na = getattr(old_anim, getter)(), getattr(new_anim, getter)()
        assert oa.GetTimeSamples() == na.GetTimeSamples()
        for t in oa.GetTimeSamples():
            assert oa.Get(t) == na.Get(t), (path.name, getter, t)
    oa, na = old_anim.GetScalesAttr(), new_anim.GetScalesAttr()
    assert oa.GetTimeSamples() == na.GetTimeSamples()
    for t in oa.GetTimeSamples():
        expected = np.array(oa.Get(t), dtype=np.float32)
        expected[head] = expected[head] / float(np.float16(a.from_factor)) * a.factor
        expected = expected.astype(np.float16)
        assert np.array_equal(np.array(na.Get(t)), expected)
    for prim in old.Traverse():
        if not (prim.IsA(UsdGeom.Mesh) or prim.IsA(UsdSkel.BlendShape)):
            continue
        after_prim = new.GetPrimAtPath(prim.GetPath())
        for attr in prim.GetAttributes():
            assert attr.Get() == after_prim.GetAttribute(attr.GetName()).Get(), (path.name, str(attr.GetPath()))
    checks.append({'clip': path.stem, 'body_motion_unchanged': True,
                   'bind_transforms_unchanged': True, 'mesh_and_facial_targets_unchanged': True})
    print('PASS', path.stem, flush=True)
assert len(checks) == 12
for image in a.before.glob('*.png'):
    assert hashlib.sha256(image.read_bytes()).digest() == hashlib.sha256((a.after / image.name).read_bytes()).digest()
a.report.write_text(json.dumps({'clips': checks, 'textures_unchanged': True, 'factor': a.factor, 'from_factor': a.from_factor}, indent=2))
