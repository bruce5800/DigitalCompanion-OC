"""Retarget sampled FBX world rotations into independent, shared-mesh USD clips.

Reads each shipped bind skeleton and idle physics pose without modifying either.
Arms get a temporary source T-reference; helper bones preserve local transforms.
Horizontal root travel is removed. Every frame is grounded using skinned vertices.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.linalg import polar
from scipy.spatial.transform import Rotation
from pxr import Gf, Sdf, Usd, UsdGeom, UsdSkel, Vt

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "Packages/RealityKitContent/Sources/RealityKitContent"


def key(name):
    return str(name).split("/")[-1].replace("mixamorig_", "").replace("mixamorig:", "")


def rotation(matrix):
    return Rotation.from_matrix(polar(matrix[:3, :3])[0])


def fk(locals_, parents, base):
    result = []
    for i, local in enumerate(locals_):
        result.append((result[parents[i]] if parents[i] >= 0 else base) @ local)
    return result


def matrices(translations, rotations, scales):
    result = np.tile(np.eye(4), (len(translations), 1, 1))
    result[:, :3, :3] = Rotation.from_quat(rotations).as_matrix() * scales[:, None, :]
    result[:, :3, 3] = translations
    return result


def build(persona, source):
    idle = ASSETS / persona / f"{persona}_idle.usdc"
    before = hashlib.sha256(idle.read_bytes()).hexdigest()
    base_stage = Usd.Stage.Open(str(idle))
    skeleton = next(UsdSkel.Skeleton(p) for p in base_stage.Traverse() if p.IsA(UsdSkel.Skeleton))
    joints = list(skeleton.GetJointsAttr().Get())
    lookup = {str(name): i for i, name in enumerate(joints)}
    named = {key(name): i for i, name in enumerate(joints)}
    parents = [lookup.get(str(name).rsplit("/", 1)[0], -1) if "/" in str(name) else -1 for name in joints]
    cache = UsdSkel.Cache()
    for prim in base_stage.Traverse():
        if prim.IsA(UsdSkel.Root):
            cache.Populate(UsdSkel.Root(prim), Usd.PrimDefaultPredicate)
    query = cache.GetSkelQuery(skeleton)
    base = np.array(UsdGeom.XformCache(15).GetLocalToWorldTransform(skeleton.GetPrim())).T
    rest_local = [np.array(m).T for m in skeleton.GetRestTransformsAttr().Get()]
    rest = fk(rest_local, parents, base)
    rest_rot = [rotation(m) for m in rest]
    rest_pos = np.array([m[:3, 3] for m in rest])
    local = query.ComputeJointLocalTransforms(15)
    trans, rot, scales = UsdSkel.DecomposeTransforms(local)
    idle_t = np.array(trans, dtype=float)
    idle_r = [Rotation.from_quat([*q.GetImaginary(), q.GetReal()]) for q in rot]
    scales = np.array(scales, dtype=float)
    source_rest = {name: np.array(p) for name, p in source["restPositions"].items()}
    reference = []
    aim = {side + bone: side + child for side in ("Left", "Right")
           for bone, child in (("Arm", "ForeArm"), ("ForeArm", "Hand"))}
    for j, name in enumerate(joints):
        parent = parents[j]
        delta = reference[parent] * rest_rot[parent].inv() if parent >= 0 else Rotation.identity()
        q = delta * rest_rot[j]
        semantic = key(name)
        if semantic in aim:
            child = aim[semantic]
            direction = delta.apply(rest_pos[named[child]] - rest_pos[j])
            want = source_rest[child] - source_rest[semantic]
            q = Rotation.align_vectors([want / np.linalg.norm(want)],
                                       [direction / np.linalg.norm(direction)])[0] * q
        reference.append(q)

    all_t, all_r = [], []
    for frame in source["frames"]:
        world_rot, local_rot = [], []
        for j, name in enumerate(joints):
            parent = parents[j]
            parent_rot = world_rot[parent] if parent >= 0 else rotation(base)
            semantic = key(name)
            if semantic in frame["rotations"]:
                q = Rotation.from_quat(frame["rotations"][semantic]) * reference[j]
                local_rot.append((parent_rot.inv() * q).as_quat())
            else:
                q = parent_rot * idle_r[j]
                local_rot.append(idle_r[j].as_quat())
            world_rot.append(q)
        all_t.append(idle_t.copy())
        all_r.append(local_rot)
    all_t, all_r = np.array(all_t), np.array(all_r)
    # Keep quaternion interpolation on the shortest arc.
    for f in range(1, len(all_r)):
        flip = np.sum(all_r[f - 1] * all_r[f], axis=1) < 0
        all_r[f, flip] *= -1
    out = idle.with_name(f"{persona}_carrying.usdc")
    stage = Usd.Stage.CreateNew(str(out))
    stage.GetRootLayer().subLayerPaths = ["./" + idle.name]
    stage.SetTimeCodesPerSecond(source["fps"])
    stage.SetFramesPerSecond(source["fps"])
    stage.SetStartTimeCode(0)
    stage.SetEndTimeCode(len(all_r) - 1)
    stage.SetDefaultPrim(stage.GetPrimAtPath(base_stage.GetDefaultPrim().GetPath()))
    animation_path = UsdSkel.BindingAPI(skeleton).GetAnimationSourceRel().GetTargets()[0]
    animation = UsdSkel.Animation.Define(stage, animation_path)
    animation.CreateJointsAttr(joints)
    ta, ra, sa = animation.CreateTranslationsAttr(), animation.CreateRotationsAttr(), animation.CreateScalesAttr()
    scale_values = Vt.Vec3hArray([Gf.Vec3h(*p) for p in scales])
    for f in range(len(all_r)):
        ta.Set(Vt.Vec3fArray.FromNumpy(all_t[f].astype(np.float32)), f)
        ra.Set(Vt.QuatfArray([Gf.Quatf(float(q[3]), Gf.Vec3f(*q[:3])) for q in all_r[f]]), f)
        sa.Set(scale_values, f)

    # All meshes are inherited, including the repaired lashes and current materials.
    posed_cache = UsdSkel.Cache()
    for prim in stage.Traverse():
        if prim.IsA(UsdSkel.Root):
            posed_cache.Populate(UsdSkel.Root(prim), Usd.PrimDefaultPredicate)
    skins = []
    xforms = UsdGeom.XformCache()
    for prim in stage.Traverse():
        if not prim.IsA(UsdGeom.Mesh):
            continue
        skin = posed_cache.GetSkinningQuery(prim)
        if skin:
            mesh = UsdGeom.Mesh(prim)
            skins.append((skin, mesh, posed_cache.GetSkelQuery(UsdSkel.BindingAPI(prim).GetInheritedSkeleton()),
                          np.array(xforms.GetLocalToWorldTransform(prim))))
    corrections = []
    for f in range(len(all_r)):
        low = float("inf")
        for skin, mesh, skel_query, matrix in skins:
            points = mesh.GetPointsAttr().Get()
            assert skin.ComputeSkinnedPoints(skel_query.ComputeSkinningTransforms(f), points, f)
            ys = np.array(points) @ matrix[:3, 1] + matrix[3, 1]
            low = min(low, float(ys.min()))
        world = fk(matrices(all_t[f], all_r[f], scales), parents, base)
        hip = named["Hips"]
        parent = world[parents[hip]] if parents[hip] >= 0 else base
        all_t[f, hip] += np.linalg.solve(parent[:3, :3], [0, -low, 0])
        ta.Set(Vt.Vec3fArray.FromNumpy(all_t[f].astype(np.float32)), f)
        corrections.append(-low)
    sample = min(15, len(all_r) - 1)
    world = fk(matrices(all_t[sample], all_r[sample], scales), parents, base)
    wrists = (world[named["LeftHand"]][:3, 3] + world[named["RightHand"]][:3, 3]) / 2
    stage.GetRootLayer().customLayerData = {"sourceMotion": "Carrying.fbx", "inPlace": True,
                                            "sampleForStore": sample, "fps": source["fps"]}
    stage.GetRootLayer().Save()
    assert hashlib.sha256(idle.read_bytes()).hexdigest() == before, "Original idle asset changed"
    result = {"persona": persona, "clip": str(out.relative_to(ROOT)), "frames": len(all_r),
              "duration": source["duration"], "mappedJoints": len(set(named) & set(source_rest)),
              "joints": len(joints), "sampleFrame": sample, "wrists": wrists.tolist(),
              "floorCorrectionRange": [min(corrections), max(corrections)], "idleSHA256": before}
    print("IMPORTED", persona, result["frames"], "frames; wrists", wrists.round(4), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    args = parser.parse_args()
    source = json.loads(args.samples.read_text())
    results = [build(name, source) for name in ("shenmei", "kemei", "xiaochai", "jinmei")]
    report = {"sourceMotion": source["source"], "sourceSHA256": hashlib.sha256(Path(source["source"]).read_bytes()).hexdigest(),
              "fps": source["fps"], "duration": source["duration"], "characters": results}
    (Path(__file__).parent / "carrying-import-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    lines = ["#if DEBUG", "import simd", "enum StoreCarryingPoseData {", "static let sampleTime: Double = 0.5",
             "static let wrists: [String: SIMD3<Float>] = ["]
    for result in results:
        lines.append('"' + result["persona"] + '": [' + ", ".join(f"{v:.9f}" for v in result["wrists"]) + "],")
    lines += ["]", "}", "#endif"]
    (ROOT / "DigitalCompanion/StoreCarryingPoseData.swift").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
