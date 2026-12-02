#!/usr/bin/env python3
"""Validate the complete chibi Shenmei thin-layer set (requires OpenUSD + NumPy).

python3 tools/validate_shenmeiq_assets.py [--report /tmp/shenmeiq-validation.json]
"""
from pathlib import Path
import argparse
import hashlib
import json

import numpy as np
from pxr import Usd, UsdGeom, UsdSkel, UsdShade, UsdUtils

ROOT = Path(__file__).resolve().parents[1]
CLIPS = (
    'idle', 'happy', 'head_nod_yes', 'look_around', 'sad_idle', 'shaking_head_no',
    'sitting_idle', 'talking', 'thankful', 'thinking', 'walking', 'waving',
)


def validate(directory):
    assert directory.is_dir(), directory
    expected = {f'shenmeiq_{clip}.usdc' for clip in CLIPS}
    expected |= {f'shenmeiq_{i:02d}.png' for i in range(6)}
    assert {p.name for p in directory.iterdir()} == expected, 'Incomplete or unexpected resource files'
    reports = []
    bind_transforms = None
    for clip in CLIPS:
        path = directory / f'shenmeiq_{clip}.usdc'
        stage = Usd.Stage.Open(str(path))
        assert stage and stage.GetDefaultPrim(), path
        assert UsdGeom.GetStageMetersPerUnit(stage) == 1
        assert UsdGeom.GetStageUpAxis(stage) == UsdGeom.Tokens.y
        assert stage.GetTimeCodesPerSecond() == 30 and stage.GetFramesPerSecond() == 30
        assert stage.GetStartTimeCode() == 0 and stage.GetEndTimeCode() > 0
        if clip == 'idle':
            assert not stage.GetRootLayer().subLayerPaths
        else:
            assert list(stage.GetRootLayer().subLayerPaths) == ['./shenmeiq_idle.usdc']
        _, _, unresolved = UsdUtils.ComputeAllDependencies(str(path))
        assert not unresolved, (clip, unresolved)
        skeletons, animations, meshes, morphs, textures = [], [], [], [], []
        for prim in stage.Traverse():
            if prim.IsA(UsdSkel.Skeleton):
                skeletons.append(UsdSkel.Skeleton(prim))
            if prim.IsA(UsdSkel.Animation):
                animations.append(UsdSkel.Animation(prim))
            if prim.IsA(UsdGeom.Mesh):
                mesh = UsdGeom.Mesh(prim)
                meshes.append(mesh)
                binding = UsdSkel.BindingAPI(prim)
                assert binding.GetSkeletonRel().GetTargets()
                indices = np.asarray(binding.GetJointIndicesPrimvar().Get())
                weights = np.asarray(binding.GetJointWeightsPrimvar().Get())
                width = binding.GetJointWeightsPrimvar().GetElementSize()
                assert np.isfinite(weights).all() and indices.min() >= 0 and indices.max() < 146
                assert np.allclose(weights.reshape(-1, width).sum(1), 1, atol=2e-4)
                morphs.extend(binding.GetBlendShapesAttr().Get() or [])
            if prim.IsA(UsdShade.Material):
                assert UsdShade.Material(prim).ComputeSurfaceSource()[0], prim.GetPath()
            if prim.IsA(UsdShade.Shader):
                shader = UsdShade.Shader(prim)
                if shader.GetShaderId() == 'UsdUVTexture':
                    asset = shader.GetInput('file').Get()
                    assert asset.resolvedPath and Path(asset.resolvedPath).is_file(), asset
                    assert Path(asset.resolvedPath).resolve().parent == directory.resolve()
                    textures.append(asset.path)
        assert len(skeletons) == len(animations) == 1
        assert len(skeletons[0].GetJointsAttr().Get()) == 146
        transforms = skeletons[0].GetBindTransformsAttr().Get()
        if bind_transforms is None:
            bind_transforms = transforms
        assert transforms == bind_transforms, 'Shared skin bind pose changed'
        assert (len(meshes), len(morphs), len(textures)) == (6, 17, 6)
        assert {'viseme_a', 'viseme_i', 'viseme_u', 'viseme_e', 'viseme_o',
                'expr_blink', 'expr_smile', 'expr_wink', 'expr_sad', 'expr_angry'} <= set(morphs)
        animation = animations[0]
        assert animation.GetJointsAttr().Get() == skeletons[0].GetJointsAttr().Get()
        assert not animation.GetBlendShapeWeightsAttr().HasAuthoredValueOpinion()
        assert not animation.GetBlendShapesAttr().HasAuthoredValueOpinion()
        times = animation.GetRotationsAttr().GetTimeSamples()
        assert len(times) > 1 and times[0] == 0 and times[-1] == stage.GetEndTimeCode()
        assert any(animation.GetRotationsAttr().Get(t) != animation.GetRotationsAttr().Get(0)
                   for t in times[1:]), 'Static clip'
        checker = UsdUtils.ComplianceChecker(arkit=True, skipVariants=False, verbose=False)
        checker.CheckCompliance(str(path))
        assert not checker.GetErrors() and not checker.GetFailedChecks(), (
            clip, checker.GetErrors(), checker.GetFailedChecks())
        reports.append({
            'clip': clip, 'file': path.name, 'bytes': path.stat().st_size,
            'duration': stage.GetEndTimeCode() / 30, 'samples': len(times),
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'joint_count': 146, 'morph_count': 17, 'texture_count': 6,
            'warnings': checker.GetWarnings(),
        })
    return {
        'prefix': 'shenmeiq', 'clip_count': len(reports), 'clips': reports,
        'texture_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in sorted(directory.glob('*.png'))},
        'size_bytes': sum(p.stat().st_size for p in directory.iterdir()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=ROOT / 'Packages/RealityKitContent/Sources/RealityKitContent/shenmeiq')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    report = validate(args.assets)
    text = json.dumps(report, ensure_ascii=False, indent=2) + '\n'
    if args.report:
        args.report.write_text(text)
    print(text, end='')


if __name__ == '__main__':
    main()
