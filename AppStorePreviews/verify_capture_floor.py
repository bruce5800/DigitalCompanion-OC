#!/usr/bin/env python3
"""Read-only check of screenshot idle-pose floor offsets (requires usd-core)."""
from pathlib import Path
import re

from pxr import Usd, UsdGeom, UsdSkel

ROOT = Path(__file__).resolve().parents[1]
source = (ROOT / "DigitalCompanion/ImmersiveView.swift").read_text()
table = source.split("let posedMinimumY:", 1)[1].split("]", 2)[1]
offsets = {name: float(value) for name, value in re.findall(r'"(\w+)":\s*(-?[\d.]+)', table)}
assert len(offsets) == 8, offsets

for name, expected in offsets.items():
    stage = Usd.Stage.Open(str(ROOT / "Packages/RealityKitContent/Sources/RealityKitContent"
                              / name / f"{name}_idle.usdc"))
    cache = UsdSkel.Cache()
    for prim in stage.Traverse():
        if prim.IsA(UsdSkel.Root):
            cache.Populate(UsdSkel.Root(prim), Usd.PrimDefaultPredicate)
    time = Usd.TimeCode(stage.GetTimeCodesPerSecond() * 0.5)
    transforms = UsdGeom.XformCache(time)
    minimum = float("inf")
    for prim in stage.Traverse():
        if not prim.IsA(UsdGeom.Mesh):
            continue
        skin = cache.GetSkinningQuery(prim)
        if not skin:
            continue
        skeleton = cache.GetSkelQuery(UsdSkel.BindingAPI(prim).GetInheritedSkeleton())
        points = UsdGeom.Mesh(prim).GetPointsAttr().Get()
        assert skin.ComputeSkinnedPoints(skeleton.ComputeSkinningTransforms(time), points, time)
        matrix = transforms.GetLocalToWorldTransform(prim)
        minimum = min(minimum, min(matrix.Transform(point)[1] for point in points))
    assert abs(minimum - expected) < 1e-6, (name, "Recalibrate floor offset", minimum, expected)
    print(f"PASS {name}: posed minimum={minimum:.9f} m; corrected feet at y=0")
