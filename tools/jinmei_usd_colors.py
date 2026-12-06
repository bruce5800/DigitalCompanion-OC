"""Bake nontextured vertex colors to per-triangle UV tiles for RealityKit.
USD float3 primvar readers are not reliably translated to RealityKit materials.
"""
import math
import numpy as np
from PIL import Image
from pxr import UsdGeom,UsdShade,Sdf,Vt,Gf

def bake(mesh,stage,colors,material_ids,output):
 if not material_ids:return
 ix=np.array(mesh.GetFaceVertexIndicesAttr().Get(),np.int32).reshape(-1,3);uv=UsdGeom.PrimvarsAPI(mesh).GetPrimvar('st');old=np.array(uv.Get());st=old[ix].copy();face_mats=np.zeros(len(ix),np.int32)
 subsets=UsdGeom.Subset.GetAllGeomSubsets(UsdGeom.Imageable(mesh.GetPrim()))
 if subsets:
  for sub in subsets:
   rel=UsdShade.MaterialBindingAPI(sub.GetPrim()).GetDirectBindingRel().GetTargets();mi=int(str(rel[0]).split('mat_')[-1]);face_mats[np.array(sub.GetIndicesAttr().Get(),int)]=mi
 else:face_mats[:]=next(iter(material_ids))
 for mi in material_ids:
  ids=np.flatnonzero(face_mats==mi);cols=math.ceil(math.sqrt(len(ids)));size=cols*8;pixels=np.zeros((size,size,3),np.uint8)
  for tile,face in enumerate(ids):
   tx,ty=(tile%cols)*8,(tile//cols)*8;c=colors[ix[face]]
   for y in range(8):
    for x in range(8):
     b=max(0,(x-1)/5);d=max(0,(y-1)/5);total=max(1,b+d);b/=total;d/=total;linear=c[0]*(1-b-d)+c[1]*b+c[2]*d;rgb=np.where(linear<=.0031308,12.92*linear,1.055*np.maximum(linear,0)**(1/2.4)-.055);pixels[size-1-(ty+y),tx+x]=np.clip(rgb*255,0,255).astype(np.uint8)
   st[face]=np.array([(tx+1.5,ty+1.5),(tx+6.5,ty+1.5),(tx+1.5,ty+6.5)])/size
  filename=f'{mesh.GetPrim().GetName()}_color_{mi}.png';Image.fromarray(pixels).save(output/filename);base=f'/root/_materials/mat_{mi:02d}';surface=UsdShade.Shader(stage.GetPrimAtPath(base+'/Surface'));tex=UsdShade.Shader.Define(stage,base+'/BakedVertexColor');tex.CreateIdAttr('UsdUVTexture');tex.CreateInput('file',Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath('./'+filename));tex.CreateInput('sourceColorSpace',Sdf.ValueTypeNames.Token).Set('sRGB');reader=UsdShade.Shader.Define(stage,base+'/BakedColorUV');reader.CreateIdAttr('UsdPrimvarReader_float2');reader.CreateInput('varname',Sdf.ValueTypeNames.String).Set('st');tex.CreateInput('st',Sdf.ValueTypeNames.Float2).ConnectToSource(reader.CreateOutput('result',Sdf.ValueTypeNames.Float2));target='emissiveColor' if surface.GetInput('useSpecularWorkflow') and surface.GetInput('useSpecularWorkflow').Get()==1 else 'diffuseColor';surface.GetInput(target).ConnectToSource(tex.CreateOutput('rgb',Sdf.ValueTypeNames.Float3))
 uv.SetInterpolation(UsdGeom.Tokens.faceVarying);uv.Set(Vt.Vec2fArray.FromNumpy(st.reshape(-1,2)))
