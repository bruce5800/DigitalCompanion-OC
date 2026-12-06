"""Convert staged Jinmei GLBs to App-style shared USDC sets. Never installs into App.
Retains perioral/tail COLOR_0 via baked RGB atlases, supported by RealityKit.
"""
import importlib.util,json,sys,hashlib
from pathlib import Path
import numpy as np
from pxr import UsdGeom,UsdShade,Sdf,Vt
BASE=Path('/Users/lizhuolun/Desktop/DigitalCompanion/tools/blend_pipeline/export_character_usdc_set.py')
spec=importlib.util.spec_from_file_location('converter',BASE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
ROOT=Path('/Users/lizhuolun/Documents/blender模型2/金妹/App交付/v001')
MAP={'blink':'expr_blink','blinkLeft':'expr_wink','blinkRight':'expr_wink_r','aa':'viseme_a','ih':'viseme_i','ou':'viseme_u','ee':'viseme_e','oh':'viseme_o','happyMouth':'expr_smile'}
original=m.build_mesh
def build_mesh(stage,src,parts,label,mats):
 mesh=original(stage,src,parts,label,mats);colors=[];colored_materials=set()
 for prim,names,ds in parts:
  attr=prim['attributes'];N=src.g['accessors'][attr['POSITION']]['count'];c=src.acc(attr['COLOR_0'])[:,:3] if 'COLOR_0' in attr else np.ones((N,3));colors.append(c)
  if np.max(abs(c-1))>1e-6:colored_materials.add(prim['material'])
 values=np.concatenate(colors).astype(np.float32)
 if parts[0][2] and any(k in label for k in ['Hair','Skirt','Sleeve','Cuff','Bun','Ear']):
  from export_xiaochaiq_assets import reverse_faces
  reverse_faces(mesh,True);values=np.concatenate((values,values))
 from jinmei_usd_colors import bake
 bake(mesh,stage,values,colored_materials,CURRENT_OUTPUT)
 return mesh
m.build_mesh=build_mesh
def main():
 global ROOT,CURRENT_OUTPUT
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=ROOT);p.add_argument('--prefix',nargs='+',choices=['jinmei','jinmeiq'],default=['jinmei','jinmeiq']);args=p.parse_args();ROOT=args.root
 for prefix in args.prefix:
  path=ROOT/'物理'/f'{prefix}_physics.glb';src=m.GLB(path);src.expressions=MAP
  # Blender emission-only materials are valid glTF but the generic converter
  # only understands base/unlit shading. Translate without touching source GLB.
  for mat in src.g['materials']:
   if mat.get('name')=='Jinmei_DeviceTail_Patch':mat.setdefault('extensions',{})['KHR_materials_unlit']={}
   pbr=mat.setdefault('pbrMetallicRoughness',{})
   if pbr.get('baseColorFactor')==[0,0,0,1] and 'emissiveFactor' in mat:
    pbr['baseColorFactor']=mat['emissiveFactor']+[1];mat.setdefault('extensions',{})['KHR_materials_unlit']={}
    if 'emissiveTexture' in mat:pbr['baseColorTexture']=mat['emissiveTexture']
  out=ROOT/'USD候选'/prefix;CURRENT_OUTPUT=out;out.parent.mkdir(exist_ok=True);m.build_set(src,prefix,out)
  (out/'staging_manifest.json').write_text(json.dumps({'prefix':prefix,'source':str(path),'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'converter_sha256':hashlib.sha256(BASE.read_bytes()).hexdigest(),'expression_mapping':MAP,'clips':sorted(m.CLIPS),'vertex_color_preserved':True,'app_installed':False,'app_ready':False,'requires_visual_review':['Q automatic body weights','seated garment contact','hair and tail collisions','RealityKit material/blendshape playback']},indent=2))

if __name__=='__main__':main()
