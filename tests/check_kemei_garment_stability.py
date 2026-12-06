"""Scope, temporal continuity, rigid attachments and leg-envelope regression tests."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from pxr import Usd, UsdGeom, UsdSkel
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from stabilize_kemei_garments import skeleton, motion, world_matrices, angular_metrics, mesh_arrays, skin_points

p = argparse.ArgumentParser()
p.add_argument('before', type=Path)
p.add_argument('after', type=Path)
p.add_argument('--mapping', type=Path, required=True)
p.add_argument('--report', type=Path, required=True)
a = p.parse_args()
info = json.loads(a.mapping.read_text())
mapping = {v: k for k, v in info['bone_renames'].items()}
quality = json.loads((a.after.parent / 'stability_report.json').read_text())
rows = []


def leg_envelopes(stage, names, bind):
    body = UsdGeom.Mesh.Get(stage, '/root/Armature/Part_09')
    points, j, w = mesh_arrays(body)
    result = []
    for side in ['L', 'R']:
        for bone, child in [('足D', 'ひざD'), ('ひざD', '足首D')]:
            index, end = names.index(bone+'.'+side), names.index(child+'.'+side)
            start, stop = bind[index, :3, 3], bind[end, :3, 3]
            vector = stop-start
            at = (points-start) @ vector / (vector @ vector)
            weight = (w*(j==index)).sum(1)
            select = (weight>.7) & (at>.15) & (at<.85)
            assert select.sum() > 10
            dist = np.linalg.norm(points[select] - (start+at[select, None]*vector), axis=1)
            radius = float(np.percentile(dist, 90))
            result.append((index, end, radius))
    return result


def deep_contacts(stage, world, bind, envelopes):
    meshes = []
    for name in ['Part_02', 'Part_03', 'Part_04']:
        points, j, w = mesh_arrays(UsdGeom.Mesh.Get(stage, '/root/Armature/'+name))
        ids = np.linspace(0, len(points)-1, min(len(points), 3500), dtype=int)
        meshes.append((points[ids], j[ids], w[ids]))
    count, max_depth = 0, 0.0
    for frame in sorted(set(np.linspace(0, len(world)-1, 7, dtype=int))):
        skin = world[frame] @ np.linalg.inv(bind)
        points = np.concatenate([skin_points(ps, j, w, skin) for ps, j, w in meshes])
        for start, end, radius in envelopes:
            start, stop = world[frame, start, :3, 3], world[frame, end, :3, 3]
            vector = stop-start
            at = (points-start) @ vector / (vector @ vector)
            dist = np.linalg.norm(points-(start+at[:, None]*vector), axis=1)
            depth = .85*radius-dist
            selected = (at>.10) & (at<.90) & (depth>0)
            count += int(selected.sum())
            if selected.any(): max_depth = max(max_depth, float(depth[selected].max()))
    return {'sampled_deep_contacts': count, 'max_proxy_penetration_raw_m': max_depth}


for path in sorted(a.before.glob('kemei_*.usdc')):
    old, new = [Usd.Stage.Open(str(d/path.name)) for d in [a.before, a.after]]
    names, parents, rest, bind = skeleton(old, mapping)
    selected = [j for j, n in enumerate(names) if any(k in n.lower() for k in ['qun','裙','yaoshi','xiongshi'])]
    protected = [j for j in range(len(names)) if j not in selected]
    roots = [names.index('QUNhua_'+side+'1') for side in ['L','R']]
    cyclic = [j for j in selected if j not in roots]
    oa, otimes, oq, ot, os = motion(old)
    na, ntimes, nq, nt, ns = motion(new)
    assert otimes == ntimes and old.GetEndTimeCode() == new.GetEndTimeCode()
    assert np.array_equal(oq[:, protected], nq[:, protected])
    assert np.array_equal(ot[:, [j for j in range(len(names)) if j not in roots]], nt[:, [j for j in range(len(names)) if j not in roots]])
    assert np.array_equal(os, ns), 'Head ratio / body scales changed'
    for getter in ['GetBindTransformsAttr','GetRestTransformsAttr','GetJointsAttr']:
        assert getattr(UsdSkel.Skeleton.Get(old,'/root/Armature/Skeleton'),getter)().Get() == getattr(UsdSkel.Skeleton.Get(new,'/root/Armature/Skeleton'),getter)().Get()
    assert UsdGeom.Xform(old.GetDefaultPrim()).GetOrderedXformOps()[0].Get() == UsdGeom.Xform(new.GetDefaultPrim()).GetOrderedXformOps()[0].Get()
    assert new.GetRootLayer().customLayerData.get('kemei_head_factor',1.3) == old.GetRootLayer().customLayerData.get('kemei_head_factor',1.3)
    for prim in old.Traverse():
        if not (prim.IsA(UsdGeom.Mesh) or prim.IsA(UsdSkel.BlendShape)): continue
        other = new.GetPrimAtPath(prim.GetPath())
        allowed = path.stem=='kemei_sitting_idle' and prim.GetName() in ['Part_02','Part_03','Part_04']
        for attr in prim.GetAttributes():
            if allowed and attr.GetName() in ['points','normals','extent']: continue
            assert attr.Get() == other.GetAttribute(attr.GetName()).Get(), (path.name,str(attr.GetPath()))
    before = angular_metrics(oq, selected)
    after = angular_metrics(nq, selected)
    assert after['max_step_degrees'] < .35
    assert angular_metrics(nq,cyclic)['max_seam_degrees'] < .001
    values = nq[:, cyclic].astype(float)
    delta = (Rotation.from_quat(values[1:].reshape(-1,4))*Rotation.from_quat(values[:-1].reshape(-1,4)).inv()).as_rotvec().reshape(len(values)-1,len(cyclic),3)
    seam_velocity_gap = float(np.rad2deg(np.linalg.norm(delta[0]-delta[-1],axis=1)).max())
    assert seam_velocity_gap < .10
    flower_children = [j for j,n in enumerate(names) if n.startswith('QUNhua_') and j not in roots]
    for j in flower_children:
        angle=(Rotation.from_matrix(rest[j,:3,:3]).inv()*Rotation.from_quat(nq[:,j])).magnitude()
        assert angle.max() < 1e-5, 'Flower/bow still flexes independently'
    old_world=world_matrices(oq,ot,os,parents);new_world=world_matrices(nq,nt,ns,parents)
    envelopes=leg_envelopes(old,names,bind)
    old_contacts=deep_contacts(old,old_world,bind,envelopes);new_contacts=deep_contacts(new,new_world,bind,envelopes)
    # Proxy, not triangle self-collision: flag meaningful new deep contacts.
    assert new_contacts['sampled_deep_contacts'] <= old_contacts['sampled_deep_contacts']*1.20+15, (path.name,old_contacts,new_contacts)
    row={'clip':path.stem,'before':before,'after':after,'seam_velocity_gap_degrees_per_frame':seam_velocity_gap,'before_leg_proxy':old_contacts,'after_leg_proxy':new_contacts,'body_head_hair_and_face_unchanged':True,'rigid_flower_chains':True}
    rows.append(row)
    for original in quality['clips']:
        if original['clip']==path.stem:original['before']=before;original['after']=after
    print('PASS',path.stem,'step',round(before['max_step_degrees'],3),'->',round(after['max_step_degrees'],3),'leg proxy',old_contacts['sampled_deep_contacts'],'->',new_contacts['sampled_deep_contacts'],flush=True)
assert len(rows)==12
for image in a.before.glob('*.png'):
    assert hashlib.sha256(image.read_bytes()).digest()==hashlib.sha256((a.after/image.name).read_bytes()).digest()
a.report.write_text(json.dumps({'clips':rows,'textures_unchanged':True,'leg_test_is_proxy_not_full_self_collision':True},indent=2))
(a.after.parent/'stability_report.json').write_text(json.dumps(quality,indent=2))
