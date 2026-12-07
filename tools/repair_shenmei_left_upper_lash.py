"""Restore the narrow upper-lash band on the character's left eye (viewer right).
Adds a narrow surface conformed to the visible skin shell and interpolates its
existing skinning/morph targets. All original geometry and textures are preserved.
"""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import ConvexHull
from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade, UsdSkel, Vt


def repair(source, output, width):
    source_stage = Usd.Stage.Open(str(source / 'shenmei_idle.usdc'))
    if source_stage.GetPrimAtPath('/root/Armature/LeftUpperLashRepair'):
        raise ValueError('Already repaired: use the original backup, not an existing patched set')
    shutil.copytree(source, output)
    stage = Usd.Stage.Open(str(output / 'shenmei_idle.usdc'))
    mesh = UsdGeom.Mesh.Get(stage, '/root/Armature/Body')
    points = np.array(mesh.GetPointsAttr().Get())
    triangles = np.array(mesh.GetFaceVertexIndicesAttr().Get()).reshape(-1, 3)
    skin_subset = UsdGeom.Subset.Get(stage, '/root/Armature/Body/material_11')
    skin_faces = np.array(skin_subset.GetIndicesAttr().Get())
    tri = triangles[skin_faces]
    rows = np.concatenate((tri[:,0], tri[:,1], tri[:,2]))
    cols = np.concatenate((tri[:,1], tri[:,2], tri[:,0]))
    _, labels = connected_components(coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(len(points),len(points))), directed=False)
    lids, rims = [], []
    for label in np.unique(labels[np.unique(tri)]):
        faces = skin_faces[labels[triangles[skin_faces,0]] == label]
        vertices = np.unique(triangles[faces])
        p = points[vertices]
        lo, hi = p.min(0), p.max(0)
        if not (lo[0] > .005 and hi[0] < .037 and lo[2] > .060): continue
        if 350 < len(vertices) < 450 and lo[1] < .866 and hi[1] > .884:
            lids.append((faces, vertices))
        if 200 < len(vertices) < 350 and .878 < hi[1] < .881:
            rims.append((faces, vertices))
    assert len(lids) == len(rims) == 1, (len(lids),len(rims))
    lid_faces, _ = lids[0]
    rim_points = np.unique(points[rims[0][1], :2], axis=0)
    hull = rim_points[ConvexHull(rim_points).vertices]
    left = hull[np.argmin(hull[:,0])]; right = hull[np.argmax(hull[:,0])]
    baseline = left[1] + (hull[:,0]-left[0])/(right[0]-left[0])*(right[1]-left[1])
    upper = hull[hull[:,1] >= baseline-1e-7]
    upper = upper[np.argsort(upper[:,0])]
    xs = np.unique(upper[:,0]); ys = np.array([upper[upper[:,0]==x,1].max() for x in xs])
    curve = PchipInterpolator(xs, ys)
    # Build a smooth narrow ribbon, rather than coloring whole coarse skin
    # triangles (which would produce blocky protrusions along the lash edge).
    rows_per_column = 8
    surface_lift = .0004
    sample_x = np.linspace(xs[0]+.00015, xs[-1]-.00015, 129)
    u = (sample_x-xs[0])/(xs[-1]-xs[0])
    thickness = .00008 + (width-.00008)*np.maximum(0,np.sin(np.pi*u))**.75
    xy=[]
    for x,thick in zip(sample_x,thickness):
        lower=float(curve(x))+.00002
        xy.extend((x,lower+v*thick) for v in np.linspace(0,1,rows_per_column))
    xy=np.asarray(xy)
    surface=points[triangles[skin_faces]]
    e1=surface[:,1,:2]-surface[:,0,:2];e2=surface[:,2,:2]-surface[:,0,:2]
    det=e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0];valid=abs(det)>1e-12
    source_triangles=[];barycentric=[];lifted=[]
    for query in xy:
        d=query-surface[:,0,:2]
        u=np.divide(d[:,0]*e2[:,1]-d[:,1]*e2[:,0],det,out=np.zeros(len(det)),where=valid)
        v=np.divide(e1[:,0]*d[:,1]-e1[:,1]*d[:,0],det,out=np.zeros(len(det)),where=valid)
        inside=valid&(u>=-1e-5)&(v>=-1e-5)&(u+v<=1+1e-5)
        z=surface[:,0,2]+u*(surface[:,1,2]-surface[:,0,2])+v*(surface[:,2,2]-surface[:,0,2]);z[~inside]=-1e9
        hit=int(np.argmax(z));assert z[hit]>.04
        source_triangles.append(triangles[skin_faces[hit]])
        barycentric.append([1-u[hit]-v[hit],u[hit],v[hit]])
        lifted.append([query[0],query[1],z[hit]+surface_lift])
    source_triangles=np.array(source_triangles);barycentric=np.array(barycentric);lifted=np.array(lifted)
    face_ids=[]
    for i in range(len(sample_x)-1):
        for row in range(rows_per_column-1):
            a0=i*rows_per_column+row;b0=(i+1)*rows_per_column+row
            face_ids.extend(([a0,b0,b0+1],[a0,b0+1,a0+1]))
    face_ids=np.array(face_ids,dtype=np.int32)
    patch=UsdGeom.Mesh.Define(stage,'/root/Armature/LeftUpperLashRepair')
    patch.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(lifted.astype(np.float32)))
    patch.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(face_ids.ravel()))
    patch.CreateFaceVertexCountsAttr(Vt.IntArray.FromNumpy(np.full(len(face_ids),3,dtype=np.int32)))
    patch.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none);patch.CreateDoubleSidedAttr(True)
    patch.CreateExtentAttr(Vt.Vec3fArray.FromNumpy(np.stack((lifted.min(0),lifted.max(0))).astype(np.float32)))
    old_normals=np.array(mesh.GetNormalsAttr().Get());normals=np.einsum('ni,nij->nj',barycentric,old_normals[source_triangles]);normals/=np.maximum(np.linalg.norm(normals,axis=1),1e-12)[:,None]
    patch.CreateNormalsAttr(Vt.Vec3fArray.FromNumpy(normals.astype(np.float32)));patch.SetNormalsInterpolation(UsdGeom.Tokens.vertex)
    source_uv=np.array(UsdGeom.PrimvarsAPI(mesh).GetPrimvar('st').Get());uv=np.einsum('ni,nij->nj',barycentric,source_uv[source_triangles]);UsdGeom.PrimvarsAPI(patch).CreatePrimvar('st',Sdf.ValueTypeNames.TexCoord2fArray,UsdGeom.Tokens.vertex).Set(Vt.Vec2fArray.FromNumpy(uv.astype(np.float32)))
    source_bind=UsdSkel.BindingAPI(mesh.GetPrim());bind=UsdSkel.BindingAPI.Apply(patch.GetPrim());bind.CreateSkeletonRel().SetTargets(source_bind.GetSkeletonRel().GetTargets());bind.CreateGeomBindTransformAttr(source_bind.GetGeomBindTransformAttr().Get())
    weights_var=source_bind.GetJointWeightsPrimvar();weights=np.array(weights_var.Get()).reshape(-1,weights_var.GetElementSize());joints=np.array(source_bind.GetJointIndicesPrimvar().Get()).reshape(weights.shape);influences=[]
    for vids,amount in zip(source_triangles,barycentric):
        values={}
        for vertex,factor in zip(vids,amount):
            for joint,weight in zip(joints[vertex],weights[vertex]):values[int(joint)]=values.get(int(joint),0.)+float(weight*factor)
        values={j:max(0,w) for j,w in values.items() if w>1e-8};total=sum(values.values());assert total>.99;influences.append([(j,w/total) for j,w in sorted(values.items())])
    count=max(map(len,influences));ji=np.zeros((len(lifted),count),np.int32);ww=np.zeros((len(lifted),count),np.float32)
    for i,values in enumerate(influences):
        for k,(joint,weight) in enumerate(values):ji[i,k]=joint;ww[i,k]=weight
    bind.CreateJointIndicesPrimvar(False,count).Set(Vt.IntArray.FromNumpy(ji.ravel()));bind.CreateJointWeightsPrimvar(False,count).Set(Vt.FloatArray.FromNumpy(ww.ravel()))
    shape_names=[];shape_paths=[]
    for name,path in zip(source_bind.GetBlendShapesAttr().Get(),source_bind.GetBlendShapeTargetsRel().GetTargets()):
        old=UsdSkel.BlendShape.Get(stage,path);all_offsets=np.zeros_like(points);values=np.array(old.GetOffsetsAttr().Get());ids=old.GetPointIndicesAttr().Get()
        if ids is None:all_offsets=values
        else:all_offsets[np.array(ids,dtype=int)]=values
        offsets=np.einsum('ni,nij->nj',barycentric,all_offsets[source_triangles]);nonzero=np.flatnonzero(np.linalg.norm(offsets,axis=1)>1e-9)
        if not len(nonzero):continue
        shape=UsdSkel.BlendShape.Define(stage,str(patch.GetPath())+'/'+str(name));shape.CreatePointIndicesAttr(Vt.IntArray.FromNumpy(nonzero.astype(np.int32)));shape.CreateOffsetsAttr(Vt.Vec3fArray.FromNumpy(offsets[nonzero].astype(np.float32)));shape_names.append(str(name));shape_paths.append(shape.GetPath())
    assert 'expr_blink' in shape_names and 'expr_wink' in shape_names
    bind.CreateBlendShapesAttr(shape_names);bind.CreateBlendShapeTargetsRel().SetTargets(shape_paths)
    material = UsdShade.Material.Define(stage, '/root/_materials/ShenmeiLeftUpperLash')
    material.GetPrim().SetDisplayName('Shenmei left upper lash — restored dark band')
    shader = UsdShade.Shader.Define(stage, str(material.GetPath())+'/Surface')
    shader.CreateIdAttr('UsdPreviewSurface')
    shader.CreateInput('diffuseColor',Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(.003,.002,.004))
    shader.CreateInput('emissiveColor',Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(0))
    shader.CreateInput('metallic',Sdf.ValueTypeNames.Float).Set(0)
    shader.CreateInput('roughness',Sdf.ValueTypeNames.Float).Set(.95)
    shader.CreateInput('useSpecularWorkflow',Sdf.ValueTypeNames.Int).Set(1)
    shader.CreateInput('specularColor',Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(0))
    shader.CreateInput('opacity',Sdf.ValueTypeNames.Float).Set(1)
    material.CreateSurfaceOutput().ConnectToSource(shader.CreateOutput('surface',Sdf.ValueTypeNames.Token))
    UsdShade.MaterialBindingAPI.Apply(patch.GetPrim()).Bind(material)
    stage.GetRootLayer().Save()
    report = {'source':str(source.resolve()),'output':str(output.resolve()),'eye':'character left / viewer right',
              'repair':'Smooth lash ribbon conformed just in front of the occluding skin shell',
              'added_mesh':str(patch.GetPath()),'added_vertices':len(lifted),'added_triangles':len(face_ids),
              'surface_lift_raw_m':surface_lift,'width_raw_m':width,'morphs':shape_names,
              'original_geometry_uv_normals_morphs_weights_skeleton_and_animation_unchanged':True,
              'textures_unchanged':True,'source_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in source.iterdir() if p.is_file()}}
    (output.parent/'lash_repair_report.json').write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k not in ['source_sha256','faces']},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--width',type=float,default=.0014);a=p.parse_args();repair(a.source,a.output,a.width)
