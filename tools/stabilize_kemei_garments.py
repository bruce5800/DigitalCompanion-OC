"""Offline stable-first garment pass. Does not alter body/head/hair/facial motion.
Smooth periodic SO(3) residuals, budget long-chain amplitudes, rigidly attach
flower/bow chains to nearby dress panels, and retain the seated midpoint fit.
"""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation
from pxr import Gf, Usd, UsdGeom, UsdSkel, Vt

SKEL = '/root/Armature/Skeleton'
ANIM = SKEL + '/Anim'


def skeleton(stage, mapping):
    sk = UsdSkel.Skeleton.Get(stage, SKEL)
    paths = list(map(str, sk.GetJointsAttr().Get()))
    original = [mapping.get(p.split('/')[-1], p.split('/')[-1]) for p in paths]
    parents = np.array([paths.index(p.rsplit('/', 1)[0]) if '/' in p else -1 for p in paths])
    rest = np.array(sk.GetRestTransformsAttr().Get()).transpose(0, 2, 1)
    bind = np.array(sk.GetBindTransformsAttr().Get()).transpose(0, 2, 1)
    return original, parents, rest, bind


def motion(stage):
    anim = UsdSkel.Animation.Get(stage, ANIM)
    times = anim.GetRotationsAttr().GetTimeSamples()
    q = np.array([np.array(anim.GetRotationsAttr().Get(t)) for t in times])
    t = np.array([np.array(anim.GetTranslationsAttr().Get(t)) for t in times])
    s = np.array([np.array(anim.GetScalesAttr().Get(t)) for t in times])
    return anim, times, q, t, s


def world_matrices(q, t, s, parents):
    frames, joints = q.shape[:2]
    world = np.broadcast_to(np.eye(4), (frames, joints, 4, 4)).copy()
    world[:, :, :3, :3] = Rotation.from_quat(q.reshape(-1, 4)).as_matrix().reshape(frames, joints, 3, 3) * s[:, :, None, :]
    world[:, :, :3, 3] = t
    for j, parent in enumerate(parents):
        if parent >= 0:
            world[:, j] = world[:, parent] @ world[:, j]
    return world


def periodic_residual(q, rest, amplitude_degrees):
    # Existing residuals are < 5 degrees: a rest-relative rotation-vector
    # chart is far from the pi singularity, unlike averaging raw quaternions.
    base = Rotation.from_matrix(rest[:3, :3])
    residual = (base.inv() * Rotation.from_quat(q)).as_rotvec()
    assert np.linalg.norm(residual, axis=1).max() < np.deg2rad(15)
    # Last sample is the cycle endpoint; treat the first N-1 as one period.
    values = gaussian_filter1d(residual[:-1], 3.0, axis=0, mode='wrap')
    length = np.linalg.norm(values, axis=1)
    limit = np.deg2rad(amplitude_degrees)
    values *= (limit * np.tanh(length / limit) / np.maximum(length, 1e-12))[:, None]
    values = gaussian_filter1d(values, 2.0, axis=0, mode='wrap')
    values = np.concatenate((values, values[:1]), axis=0)
    result = (base * Rotation.from_rotvec(values)).as_quat()
    for frame in range(1, len(result)):
        if np.dot(result[frame-1], result[frame]) < 0:
            result[frame] *= -1
    return result


def angular_metrics(q, indices):
    values = q[:, indices].astype(np.float64)
    values = values / np.linalg.norm(values, axis=2, keepdims=True)
    step = np.rad2deg(2 * np.arccos(np.clip(abs((values[1:] * values[:-1]).sum(-1)), 0, 1)))
    seam = np.rad2deg(2 * np.arccos(np.clip(abs((values[0] * values[-1]).sum(-1)), 0, 1)))
    return {'max_step_degrees': float(step.max()), 'p95_step_degrees': float(np.percentile(step, 95)),
            'max_seam_degrees': float(seam.max())}


def mesh_arrays(mesh):
    points = np.array(mesh.GetPointsAttr().Get(), dtype=float)
    binding = UsdSkel.BindingAPI(mesh.GetPrim())
    weights = binding.GetJointWeightsPrimvar()
    w = np.array(weights.Get()).reshape(-1, weights.GetElementSize())
    j = np.array(binding.GetJointIndicesPrimvar().Get()).reshape(w.shape)
    return points, j, w


def skin_points(points, j, w, skin):
    transform = np.einsum('vk,vkij->vij', w, skin[j])
    return np.einsum('vij,vj->vi', transform[:, :3, :3], points) + transform[:, :3, 3]


def mesh_jitter(stage, world, bind, carrier):
    scale = float(UsdGeom.Xform(stage.GetDefaultPrim()).GetOrderedXformOps()[0].Get()[0])
    results = {}
    for name in ['Part_02', 'Part_04', 'Part_10']:
        mesh = UsdGeom.Mesh.Get(stage, '/root/Armature/' + name)
        points, j, w = mesh_arrays(mesh)
        count = min(1000, len(points))
        ids = np.linspace(0, len(points)-1, count, dtype=int)
        points, j, w = points[ids], j[ids], w[ids]
        samples = []
        ibind = np.linalg.inv(bind)
        for pose in world:
            position = skin_points(points, j, w, pose @ ibind)
            # Remove the animated carrier frame; measure residual garment
            # motion, not intentional torso turning / translation.
            inv = np.linalg.inv(pose[carrier])
            samples.append((position @ inv[:3, :3].T + inv[:3, 3]) * scale)
        samples = np.array(samples)
        acceleration = np.diff(samples, n=2, axis=0) * 30**2
        results[name] = {'relative_acceleration_rms_m_s2': float(np.sqrt(np.mean(acceleration**2))),
                         'relative_acceleration_p95_m_s2': float(np.percentile(np.linalg.norm(acceleration, axis=2), 95))}
    return results


def retain_seated_fit(stage, old_world, new_world, bind):
    frame = len(old_world) // 2
    old_skin = old_world[frame] @ np.linalg.inv(bind)
    new_skin = new_world[frame] @ np.linalg.inv(bind)
    reports = []
    for name in ['Part_02', 'Part_03', 'Part_04']:
        mesh = UsdGeom.Mesh.Get(stage, '/root/Armature/' + name)
        points, j, w = mesh_arrays(mesh)
        target = skin_points(points, j, w, old_skin)
        transform = np.einsum('vk,vkij->vij', w, new_skin[j])
        updated = np.linalg.solve(transform[:, :3, :3], (target-transform[:, :3, 3])[:, :, None])[:, :, 0]
        assert np.isfinite(updated).all()
        residual = np.linalg.norm(skin_points(updated, j, w, new_skin) - target, axis=1).max()
        assert residual < 1e-6
        mesh.GetPointsAttr().Set(Vt.Vec3fArray.FromNumpy(updated.astype(np.float32)))
        mesh.GetExtentAttr().Set(Vt.Vec3fArray.FromNumpy(np.stack((updated.min(0), updated.max(0))).astype(np.float32)))
        ix = np.array(mesh.GetFaceVertexIndicesAttr().Get()).reshape(-1, 3)
        triangles = updated[ix]
        face_normal = np.cross(triangles[:, 1]-triangles[:, 0], triangles[:, 2]-triangles[:, 0])
        normals = np.zeros_like(updated)
        for corner in range(3):
            np.add.at(normals, ix[:, corner], face_normal)
        normals /= np.maximum(np.linalg.norm(normals, axis=1), 1e-12)[:, None]
        mesh.GetNormalsAttr().Set(Vt.Vec3fArray.FromNumpy(normals.astype(np.float32)))
        reports.append({'mesh': name, 'midpoint_fit_max_error_raw_m': float(residual)})
    return reports


def stabilize(args):
    source = args.source.resolve()
    info = json.loads(args.mapping.read_text())
    inverse = {v: k for k, v in info['bone_renames'].items()}
    # Check the approved proportion marker before creating any output.
    baseline = Usd.Stage.Open(str(source / 'kemei_idle.usdc'))
    assert 1.0 < float(baseline.GetRootLayer().customLayerData['kemei_head_factor']) < 1.6
    assert 'kemei_garment_stability_version' not in baseline.GetRootLayer().customLayerData, 'Use the pre-stability source; do not apply twice'
    shutil.copytree(source, args.output)
    report = {'source': str(source), 'source_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                                       for p in source.iterdir() if p.is_file()}, 'clips': []}
    for path in sorted(args.output.glob('kemei_*.usdc')):
        stage = Usd.Stage.Open(str(path))
        names, parents, rest, bind = skeleton(stage, inverse)
        anim, times, old_q, old_t, scales = motion(stage)
        q, t = old_q.copy(), old_t.copy()
        selected = [i for i, name in enumerate(names) if any(key in name.lower() for key in ['qun', '裙', 'yaoshi', 'xiongshi'])]
        grid = [i for i, name in enumerate(names) if re.fullmatch(r'qun_\d+_\d+', name)]
        assert len(grid) == 252 and len(selected) == 360
        carrier = names.index('上半身')
        old_world = world_matrices(old_q, old_t, scales, parents)
        before = angular_metrics(old_q, selected)
        before_jitter = mesh_jitter(stage, old_world, bind, carrier)
        modes = {}
        for j in selected:
            name = names[j]
            if j in grid:
                q[:, j] = periodic_residual(old_q[:, j], rest[j], .20)
                modes[name] = 'dress_panel_periodic_0.20deg_per_segment'
            elif name.startswith('qun pian'):
                q[:, j] = periodic_residual(old_q[:, j], rest[j], .12)
                modes[name] = 'small_panel_periodic_0.12deg_per_segment'
            elif re.fullmatch(r'qunshi C(1[7-9]|20)', name):
                q[:, j] = periodic_residual(old_q[:, j], rest[j], .10)
                modes[name] = 'tassel_tip_periodic_0.10deg_per_segment'
            else:
                q[:, j] = Rotation.from_matrix(rest[j, :3, :3]).as_quat()
                modes[name] = 'rigid_relative_to_attachment'
        world = world_matrices(q, t, scales, parents)
        attachments = []
        for side in ['L', 'R']:
            root = names.index('QUNhua_' + side + '1')
            flower = names.index('QUNhua_' + side + '16')
            anchor = min(grid, key=lambda j: np.linalg.norm(bind[j, :3, 3]-bind[flower, :3, 3]))
            desired = world[:, anchor] @ np.linalg.inv(bind[anchor]) @ bind[root]
            local = np.linalg.solve(world[:, parents[root]], desired)
            q[:, root] = Rotation.from_matrix(local[:, :3, :3]).as_quat()
            t[:, root] = local[:, :3, 3]
            attachments.append({'chain': names[root], 'dress_anchor': names[anchor]})
        world = world_matrices(q, t, scales, parents)
        after = angular_metrics(q, selected)
        assert after['max_step_degrees'] < .35, after
        # All locally animated garment/tassel curves are truly periodic. The
        # flower root additionally follows the preserved body/panel carrier.
        cyclic = [j for j in selected if not names[j] in ['QUNhua_L1', 'QUNhua_R1']]
        assert angular_metrics(q, cyclic)['max_seam_degrees'] < .01
        seated = retain_seated_fit(stage, old_world, world, bind) if path.stem == 'kemei_sitting_idle' else []
        for frame, time in enumerate(times):
            anim.GetRotationsAttr().Set(Vt.QuatfArray.FromNumpy(q[frame].astype(np.float32)), time)
            anim.GetTranslationsAttr().Set(Vt.Vec3fArray.FromNumpy(t[frame].astype(np.float32)), time)
        data = dict(stage.GetRootLayer().customLayerData)
        data['kemei_garment_stability_version'] = 1
        stage.GetRootLayer().customLayerData = data
        stage.GetRootLayer().Save()
        after_jitter = mesh_jitter(stage, world, bind, carrier)
        untouched = np.array([i for i in range(len(names)) if i not in selected])
        assert np.array_equal(old_q[:, untouched], q[:, untouched])
        assert np.array_equal(old_t[:, untouched], t[:, untouched])
        row = {'clip': path.stem, 'selected_bones': len(selected), 'before': before, 'after': after,
               'before_mesh_motion': before_jitter, 'after_mesh_motion': after_jitter,
               'attachments': attachments, 'seated_fit': seated, 'body_head_hair_motion_unchanged': True,
               'body_loop_seam_not_modified': True}
        report['clips'].append(row)
        print('STABILIZED', path.stem, before, '->', after, flush=True)
    assert len(report['clips']) == 12
    report['policy'] = modes
    (args.output.parent / 'stability_report.json').write_text(json.dumps(report, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--mapping', type=Path, required=True)
    stabilize(parser.parse_args())
