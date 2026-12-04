"""Correct the existing left lateral eye backing, without changing geometry."""
import numpy as np
from pxr import UsdGeom,UsdShade,Sdf,Vt,Gf
MESH='/root/Armature/EyeSocket_Backfill'
MATERIAL='/root/_materials/Left_Sclera_LocalRepair'
COLOR=(.82,.79,.82)
def repair_left_sclera(stage):
 mesh=UsdGeom.Mesh(stage.GetPrimAtPath(MESH));assert mesh
 points=np.array(mesh.GetPointsAttr().Get());indices=np.array(mesh.GetFaceVertexIndicesAttr().Get()).reshape(-1,3);centers=points[indices].mean(1);mask=(centers[:,0]>0)&(centers[:,1]<.678);ids=np.flatnonzero(mask).astype(np.int32);rest=np.flatnonzero(~mask).astype(np.int32);assert len(ids)==26 and len(rest)==33
 binding=UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim());original=binding.ComputeBoundMaterial()[0]
 if not original or original.GetPath()==Sdf.Path(MATERIAL):
  original=next((UsdShade.MaterialBindingAPI(sub.GetPrim()).ComputeBoundMaterial()[0] for sub in UsdGeom.Subset.GetAllGeomSubsets(UsdGeom.Imageable(mesh.GetPrim())) if UsdShade.MaterialBindingAPI(sub.GetPrim()).ComputeBoundMaterial()[0].GetPrim().GetDisplayName().startswith('EyeSocket_Skin')),None)
 assert original and original.GetPath()!=Sdf.Path(MATERIAL)
 for sub in list(UsdGeom.Subset.GetAllGeomSubsets(UsdGeom.Imageable(mesh.GetPrim()))):
  if sub.GetFamilyNameAttr().Get()=='materialBind':stage.RemovePrim(sub.GetPath())
 binding.Bind(original)
 material=UsdShade.Material.Define(stage,MATERIAL);shader=UsdShade.Shader.Define(stage,MATERIAL+'/Surface');shader.CreateIdAttr('UsdPreviewSurface');shader.CreateInput('diffuseColor',Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*COLOR));shader.CreateInput('roughness',Sdf.ValueTypeNames.Float).Set(.85);shader.CreateInput('metallic',Sdf.ValueTypeNames.Float).Set(0);shader.CreateInput('opacity',Sdf.ValueTypeNames.Float).Set(1);material.CreateSurfaceOutput().ConnectToSource(shader.CreateOutput('surface',Sdf.ValueTypeNames.Token))
 if stage.GetPrimAtPath(MESH+'/original_right_socket'):stage.RemovePrim(MESH+'/original_right_socket')
 for name,faces,mat in [('left_sclera',ids,material),('original_socket',rest,original)]:
  sub=binding.CreateMaterialBindSubset(name,Vt.IntArray.FromNumpy(faces));UsdShade.MaterialBindingAPI.Apply(sub.GetPrim()).Bind(mat)
 binding.SetMaterialBindSubsetsFamilyType(UsdGeom.Tokens.partition)
 return {'mesh':MESH,'material':MATERIAL,'left_faces':ids.tolist(),'original_socket_faces':rest.tolist(),'geometry_changed':False}
