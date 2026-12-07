"""Check the imported Carrying clips without editing their source assets."""
import hashlib
import json
from pathlib import Path

import numpy as np
from pxr import Usd, UsdGeom, UsdSkel

ROOT = Path(__file__).resolve().parents[1]
report = json.loads((Path(__file__).parent / "carrying-import-report.json").read_text())
assert hashlib.sha256(Path(report["sourceMotion"]).read_bytes()).hexdigest() == report["sourceSHA256"]
for character in report["characters"]:
    path = ROOT / character["clip"]
    name = character["persona"]
    idle = path.with_name(name + "_idle.usdc")
    assert hashlib.sha256(idle.read_bytes()).hexdigest() == character["idleSHA256"]
    stage = Usd.Stage.Open(str(path))
    assert stage.GetTimeCodesPerSecond() == 30 and stage.GetEndTimeCode() == 300
    assert stage.GetRootLayer().subLayerPaths == ["./" + idle.name]
    def verify_specs(spec):
        assert spec.typeName != "Mesh", "The motion layer must not duplicate/change geometry"
        for child in spec.nameChildren:
            verify_specs(child)
    for spec in stage.GetRootLayer().rootPrims:
        verify_specs(spec)
    skeleton = next(UsdSkel.Skeleton(p) for p in stage.Traverse() if p.IsA(UsdSkel.Skeleton))
    animation = UsdSkel.Animation.Get(stage, UsdSkel.BindingAPI(skeleton).GetAnimationSourceRel().GetTargets()[0])
    for attribute in (animation.GetTranslationsAttr(), animation.GetRotationsAttr(), animation.GetScalesAttr()):
        assert len(attribute.GetTimeSamples()) == 301
    cache = UsdSkel.Cache()
    for prim in stage.Traverse():
        if prim.IsA(UsdSkel.Root):
            cache.Populate(UsdSkel.Root(prim), Usd.PrimDefaultPredicate)
    for frame in (0, 15, 150, 300):
        quaternions = np.array([[*q.GetImaginary(), q.GetReal()] for q in animation.GetRotationsAttr().Get(frame)])
        assert np.isfinite(quaternions).all() and np.allclose(np.linalg.norm(quaternions, axis=1), 1, atol=1e-5)
        low = float("inf")
        transforms = UsdGeom.XformCache(frame)
        for prim in stage.Traverse():
            if not prim.IsA(UsdGeom.Mesh):
                continue
            skin = cache.GetSkinningQuery(prim)
            if not skin:
                continue
            query = cache.GetSkelQuery(UsdSkel.BindingAPI(prim).GetInheritedSkeleton())
            points = UsdGeom.Mesh(prim).GetPointsAttr().Get()
            assert skin.ComputeSkinnedPoints(query.ComputeSkinningTransforms(frame), points, frame)
            matrix = np.array(transforms.GetLocalToWorldTransform(prim))
            low = min(low, float((np.array(points) @ matrix[:3, 1] + matrix[3, 1]).min()))
        assert abs(low) < 2e-5, (name, frame, "floor", low)
    print(f"PASS {name}: 301 frames / 10 s; shared original geometry; normalized quaternions; floor at y=0")
print("PASS: source FBX and all four original idle assets remain unchanged.")
