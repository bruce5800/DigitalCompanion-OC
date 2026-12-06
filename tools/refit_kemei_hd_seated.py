"""Reuse the established seated-skirt guide for the new PMX's native skirt weights.
Only overrides seated bind-space points/normals; idle and other clips stay shared.
"""
import argparse,importlib.util,json
from pathlib import Path
import numpy as np
from pxr import Usd,UsdGeom,Vt
BASE=Path('/Users/lizhuolun/Desktop/DigitalCompanion/tools/blend_pipeline/refine_seated_skirts.py');spec=importlib.util.spec_from_file_location('refit',BASE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def main(a):
 stage=Usd.Stage.Open(str(a.assets/'kemei_sitting_idle.usdc'));info=json.loads(a.source.read_text());inv={v:k for k,v in info['bone_renames'].items()};names,pose,skin=m.skeleton_data(stage)
 names=[('Skirt_'+str(i) if any(k in inv.get(n,'').lower() for k in ['qun','裙']) else n) for i,n in enumerate(names)]
 # Work in the same normalized metre-space as the previous approved model.
 scale=float(UsdGeom.Xform(stage.GetDefaultPrim()).GetOrderedXformOps()[0].Get()[0]);pose[:,:,:3,3]*=scale;skin[:,:,:3,3]*=scale
 m.PROFILES['kemei']=('unused',0.,0.,.665,.091,.98,.40,.018);reports=[]
 for label in ['Part_02','Part_03','Part_04']:
  mesh=UsdGeom.Mesh.Get(stage,'/root/Armature/'+label);xyz,j,w=m.mesh_data(mesh);out,changed,orig,target=m.drape('kemei',xyz*scale,j,w,names,pose,skin);out/=scale;mesh.GetPointsAttr().Set(Vt.Vec3fArray.FromNumpy(out.astype(np.float32)));mesh.GetExtentAttr().Set(Vt.Vec3fArray.FromNumpy(np.stack((out.min(0),out.max(0))).astype(np.float32)))
  ix=np.array(mesh.GetFaceVertexIndicesAttr().Get()).reshape(-1,3);p=out[ix];n=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]);ns=np.zeros_like(out)
  for k in range(3):np.add.at(ns,ix[:,k],n)
  ns/=np.maximum(1e-12,np.linalg.norm(ns,axis=1))[:,None];mesh.GetNormalsAttr().Set(Vt.Vec3fArray.FromNumpy(ns.astype(np.float32)));reports.append({'mesh':label,'changed_vertices':int(changed.sum()),'max_offset_m':float(np.linalg.norm((out-xyz)*scale,axis=1).max())})
 stage.GetRootLayer().Save();a.report.write_text(json.dumps(reports,indent=2));print(reports)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--assets',type=Path,required=True);p.add_argument('--source',type=Path,required=True);p.add_argument('--report',type=Path,required=True);main(p.parse_args())
